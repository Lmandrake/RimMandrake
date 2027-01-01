#!/usr/bin/env python3
"""selftest_scratch_reap_walk_threads.py — the borrower walk reads many directories at once, and a machine that names its
own reap roots still sweeps the dead runs' TMPDIRs (RIMMANDRAKE_GUARDIAN_S_SCRATCH_REAPER_RUNS_FOR_HOURS_FIND).

Measured on Guardian 2026-12-31: the walk was 3,366 s of a 3,381 s run, one directory at a time on a hard disk; 16
readers read the same kind of tree 5 times as fast (21 against 108 ms a directory).

Proves: on a slow disk the walk has more than one read in flight, and on a fast one it reads on its own thread; it finds the same borrowers as before (an alternates file of a clone,
of a bare repo, a `.git` file; nothing in a clone's work tree) and still reports a directory it cannot read; a real
--apply run with SCRATCH_REAP_ROOTS set sweeps the run root that lies inside those roots, and none outside them."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

FAILS = []


def ok(cond, what):
    print(("PASS " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def put(p: Path, text: str = ""):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def walk_reads_at_once(base: Path):
    os.environ["SCRATCH_REAP_STATE"] = str(base / "state")
    import scratch_reap as s
    top = base / "tree"
    for i in range(12):
        for j in range(3):
            (top / f"d{i}" / f"e{j}").mkdir(parents=True)
    put(top / "d0" / "e0" / "clone" / ".git" / "objects" / "info" / "alternates", "/lender/objects\n")
    put(top / "d0" / "e0" / "clone" / "src" / "objects" / "info" / "alternates", "not a borrower: a work tree file\n")
    put(top / "d1" / "bare.git" / "objects" / "info" / "alternates", "/lender/objects\n")
    put(top / "d2" / "linked" / ".git", "gitdir: /lender/.git/worktrees/x\n")
    shut = top / "d3" / "shut"
    shut.mkdir()
    os.chmod(shut, 0)
    real, lock, now_in, most = os.scandir, threading.Lock(), [0], [0]

    def slow(p):
        with lock:
            now_in[0] += 1
            most[0] = max(most[0], now_in[0])
        try:
            time.sleep(0.02)
            return real(p)
        finally:
            with lock:
                now_in[0] -= 1

    os.scandir = slow
    try:
        rc, out, errs = s.Borrows._walk([str(top)])
    finally:
        os.scandir = real
        os.chmod(shut, 0o700)
    got = sorted(os.path.relpath(os.fsdecode(h), top) for h in out.split(b"\0") if h)
    want = sorted(["d0/e0/clone/.git/objects/info/alternates", "d1/bare.git/objects/info/alternates", "d2/linked/.git"])
    ok(got == want, "the walk finds exactly the borrowers (%r)" % got)
    if os.geteuid() != 0:
        ok(rc == 1 and len(errs) == 1 and str(shut) in errs[0] and "Permission denied" in errs[0],
           "a directory it cannot read is still reported, in find's words (%r)" % errs)
    ok(most[0] >= 4, "the walk has several reads in flight at once (most: %d)" % most[0])


def fast_disk_reads_on_one_thread(base: Path):
    """Reads that do not wait for the disk must not be handed between threads: on Archmagi 16 readers made the walk
    85 s and 163 s of processor, against 20 s and 18 s on one (2026-12-31)."""
    import scratch_reap as s
    top = base / "quick"
    for i in range(20):
        for j in range(5):
            (top / f"d{i}" / f"e{j}").mkdir(parents=True)
    put(top / "d7" / "e1" / "bare.git" / "objects" / "info" / "alternates", "/lender/objects\n")
    real, readers = os.scandir, []

    def seen(p):
        readers.append(threading.get_ident())
        return real(p)

    os.scandir = seen
    try:
        _rc, out, errs = s.Borrows._walk([str(top)])
    finally:
        os.scandir = real
    ok(len(readers) > 100 and set(readers) == {threading.get_ident()},
       "a fast disk is read by the walk's own thread (%d reads, %d threads)" % (len(readers), len(set(readers))))
    ok(out.count(b"\0") == 1 and not errs, "and finds the borrower")


def apply_run(base: Path, roots: Path) -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith(("SCRATCH_REAP_", "RM_RUN_TMP"))}
    state = base / ("state-" + roots.name)
    (base / "empty").mkdir(exist_ok=True)
    env.update(SCRATCH_REAP_ROOTS=str(roots), SCRATCH_REAP_SCAN=str(roots), SCRATCH_REAP_CORPUS=str(base / "empty"),
               SCRATCH_REAP_MIRRORS=str(base / "empty"), SCRATCH_REAP_STATE=str(state), SCRATCH_REAP_TMP="",
               SCRATCH_REAP_TRANSCRIPTS=str(base / "empty"), SCRATCH_REAP_DISK_PATH=str(base),
               LEFTOVERS_ARCHIVE_ROOT=str(base / "archive"), SEAT_TMP_ROOT=str(base / "seat-tmp"),
               RM_UNDER_SELFTEST="1")
    r = subprocess.run([sys.executable, str(HERE / "scratch_reap.py"), "--apply"], env=env, capture_output=True,
                       text=True, timeout=600)
    try:
        return json.loads((state / "last_run.json").read_text())
    except (OSError, ValueError):
        print((r.stdout + r.stderr)[-2000:])
        return {}


def run_root_is_swept(base: Path):
    runs = base / "seat-tmp" / "runs"
    (runs / "pid-999999999-1-dead").mkdir(parents=True)
    other = base / "seat"  # a string prefix of seat-tmp: a containment check by characters would sweep through it
    other.mkdir()
    # a dead pid's pin goes with no grace wait: it shows that the sweep removed something, not only that it was called
    pin = runs / ".reaping-999999999-gone"
    (pin / "x").mkdir(parents=True)
    rec = apply_run(base, base / "seat-tmp")
    ok((rec.get("run_tmp") or {}).get("root") == str(runs),
       "a run with its own roots sweeps the run root inside them (%r)" % rec.get("run_tmp"))
    ok(not pin.exists(), "and removes a dead run's dir there (%r)" % rec.get("run_tmp"))
    (pin / "x").mkdir(parents=True, exist_ok=True)
    rec = apply_run(base, other)
    ok(rec.get("run_tmp") == {}, "and touches no run root outside them (%r)" % rec.get("run_tmp"))
    ok(pin.exists(), "a dead run's dir outside them stays")


def main():
    base = Path(tempfile.mkdtemp(prefix="selftest_reap_walk_"))
    try:
        walk_reads_at_once(base)
        fast_disk_reads_on_one_thread(base)
        run_root_is_swept(base)
    finally:
        shutil.rmtree(base, ignore_errors=True)
    print("%d failed" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
