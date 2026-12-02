#!/usr/bin/env python3
"""selftest_scratch_reap_lock_wait.py — a dry run held by hand never costs the hourly apply run its slot
(LIVE_RESTORE_RM_SCRATCH_REAP).

The failure (Archmagi, 2026-11-27): a helper ran two dry runs of scratch_reap.py by hand, 6:47 to 6:54 PM and 6:59 to
7:05 PM PST. The 7:03 PM timer run of rm-scratch-reap.service found run.lock held, printed "another reaper run holds the
lock" and exited 0. A dry run writes no last_run.json, so the reading aged from the 6:24 PM run until the 8:00 PM run
ended, past the 2 h line of three live promises.

Proves, each against the real scratch_reap.py in an isolated state dir:
(1) an apply run that finds a dry run holding the lock waits, and runs and writes last_run.json when the dry run ends;
(2) an apply run that finds another apply run holding the lock stands down at once and writes nothing;
(3) a dry run that finds any run holding the lock stands down at once;
(4) a holder that names no mode (an older reaper, or the moment before the holder writes its name) is read as an apply
    run: the contender stands down, as before;
(5) the holder names its mode and pid in run.lock, a contender's open does not erase that name, and the name is gone
    when the holder ends;
(6) of two apply runs that both wait out one dry run, the first runs and the second stands down when it gets the lock:
    an apply run wrote last_run.json while it waited (polish line of 2026-11-28).
Page: design/specs/2026-11-27-reap-apply-waits-out-dry-run/boundary.md (each check names its promise)."""
import fcntl
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
F = []
QUICK_S = 120       # hang guard only: an empty-fixture run takes about 2 s; a stand-down takes under 1 s


def ck(c, w):
    print(("PASS " if c else "FAIL ") + w)
    if not c:
        F.append(w)


def fixture(t: Path) -> dict:
    for d in ("roots", "corpus", "state", "mirrors", "transcripts", "archive", "tmp"):
        (t / d).mkdir(exist_ok=True)
    return dict(os.environ, SCRATCH_REAP_ROOTS=str(t / "roots"), SCRATCH_REAP_SCAN=str(t / "roots"),
                SCRATCH_REAP_CORPUS=str(t / "corpus"), SCRATCH_REAP_STATE=str(t / "state"),
                SCRATCH_REAP_MIRRORS=str(t / "mirrors"), SCRATCH_REAP_TRANSCRIPTS=str(t / "transcripts"),
                SCRATCH_REAP_RM_SCRATCH="/nonexistent", SCRATCH_REAP_TMP=str(t / "tmp"),
                LEFTOVERS_ARCHIVE_ROOT=str(t / "archive"), SCRATCH_REAP_UNIT="rm-scratch-reap-selftest.service")


def reaper(env, *args):
    # Narrow /proc scanning to empty: this selftest proves lock-wait semantics, not host /proc visibility.
    code = (
        "import sys; sys.path.insert(0, sys.argv[1]); "
        "import scratch_reap as R; R.proc_entries = lambda: []; "
        "sys.exit(R.main(sys.argv[2:]))"
    )
    return subprocess.Popen([sys.executable, "-c", code, str(HERE), *args], env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)


def hold(state: Path, name: str):
    """Take run.lock as another run would, and write `name` into it (an empty name: an unnamed holder)."""
    fd = os.open(state / "run.lock", os.O_RDWR | os.O_CREAT, 0o664)
    lk = os.fdopen(fd, "r+")
    fcntl.flock(lk, fcntl.LOCK_EX)
    lk.seek(0)
    lk.truncate()
    lk.write(name)
    lk.flush()
    return lk


def t_an_apply_run_waits_out_a_dry_run():
    with tempfile.TemporaryDirectory(prefix="selftest_reap_lockwait_") as td:
        t = Path(td)
        env = fixture(t)
        # Plant an older last_run.json (as production always has): waiting out a dry run must not stand down for it.
        last_run = t / "state" / "last_run.json"
        last_run.write_text('{"old": true}\n')
        stale_t = time.time() - 3600
        os.utime(last_run, (stale_t, stale_t))
        p = None
        try:
            with hold(t / "state", "dry 4242\n"):
                p = reaper(env, "--apply")
                time.sleep(3)
                waited = p.poll() is None and json.loads(last_run.read_text()).get("old") is True
            try:
                out, _ = p.communicate(timeout=QUICK_S)
            except subprocess.TimeoutExpired:
                p.kill()
                out, _ = p.communicate()
            try:
                rec = json.loads(last_run.read_text())
            except (OSError, ValueError):
                rec = {}
            ck(waited, "an-apply-run-waits-out-a-dry-run: while a dry run holds the lock, the apply run waits "
                       "(rc %r, out %r)" % (p.returncode, out[-300:]))
            ck(p.returncode == 0 and rec.get("apply") is True and "old" not in rec,
               "an-apply-run-waits-out-a-dry-run: when the dry run ends, the apply run runs and writes a fresh "
               "last_run.json (rc %r, out %r)" % (p.returncode, out[-300:]))
        finally:
            if p is not None and p.poll() is None:
                p.kill()
                p.communicate()


def stands_down(name: str, *args) -> tuple[bool, str]:
    with tempfile.TemporaryDirectory(prefix="selftest_reap_lockwait_") as td:
        t = Path(td)
        env = fixture(t)
        with hold(t / "state", name):
            p = reaper(env, *args)
            try:
                out, _ = p.communicate(timeout=QUICK_S)
                ok = p.returncode == 0 and "holds the lock" in out and not (t / "state" / "last_run.json").exists() \
                    and not (t / "state" / "last_dry_run.json").exists()
            except subprocess.TimeoutExpired:
                p.kill()
                out, _ = p.communicate()
                ok = False
        return ok, out[-300:]


def t_an_apply_run_stands_down_for_an_apply_run():
    ok, out = stands_down("apply 4242\n", "--apply")
    ck(ok, "an-apply-run-stands-down-for-an-apply-run: it exits 0 at once and writes no record (%r)" % out)


def t_a_dry_run_stands_down_for_any_run():
    for name in ("apply 4242\n", "dry 4242\n"):
        ok, out = stands_down(name)
        ck(ok, "a-dry-run-stands-down-for-any-run: held by %r, the dry run exits 0 at once (%r)" % (name.strip(), out))


def t_an_unnamed_holder_reads_as_an_apply_run():
    ok, out = stands_down("", "--apply")
    ck(ok, "an-unnamed-holder-reads-as-an-apply-run: the apply run stands down, as before (%r)" % out)


def t_the_holder_names_itself_until_it_ends():
    sys.path.insert(0, str(HERE))
    with tempfile.TemporaryDirectory(prefix="selftest_reap_lockwait_") as td:
        t = Path(td)
        env = fixture(t)
        with patch.dict(os.environ, env):
            import scratch_reap as R
            lk = R.take_lock(t / "state", apply=False)
            try:
                ck(lk is not None and (t / "state" / "run.lock").read_text() == "dry %d\n" % os.getpid(),
                   "the-holder-names-itself-until-it-ends: a dry holder writes 'dry <pid>' (%r)"
                   % (t / "state" / "run.lock").read_text())
                p = reaper(env)                 # a contender: it must stand down and leave the name in place
                try:
                    p.communicate(timeout=QUICK_S)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.communicate()
                ck((t / "state" / "run.lock").read_text() == "dry %d\n" % os.getpid(),
                   "the-holder-names-itself-until-it-ends: a contender's open leaves the holder's name in place")
            finally:
                if lk is not None:
                    R.release_lock(lk)
            ck((t / "state" / "run.lock").read_text() == "",
               "the-holder-names-itself-until-it-ends: the name is gone when the holder ends")
            # the apply holder's name is what makes a second apply run stand down: one named "dry" would have it wait the
            # whole run (1.5-2.3 h) and then reap again
            lk = R.take_lock(t / "state", apply=True)
            try:
                named = (t / "state" / "run.lock").read_text()
            finally:
                if lk is not None:
                    R.release_lock(lk)
            ck(lk is not None and named == "apply %d\n" % os.getpid(),
               "the-holder-names-itself-until-it-ends: an apply holder writes 'apply <pid>' (%r)" % named)


def t_two_waiting_apply_runs_reap_once():
    with tempfile.TemporaryDirectory(prefix="selftest_reap_lockwait_") as td:
        t = Path(td)
        env = fixture(t)
        ps = []
        try:
            with hold(t / "state", "dry 4242\n"):
                ps = [reaper(env, "--apply"), reaper(env, "--apply")]
                time.sleep(3)
            outs = []
            for p in ps:
                try:
                    outs.append(p.communicate(timeout=QUICK_S)[0])
                except subprocess.TimeoutExpired:
                    p.kill()
                    outs.append(p.communicate()[0])
            ran = sum(1 for o in outs if "apply run ran while this one waited" not in o)
            ck(all(p.returncode == 0 for p in ps) and ran == 1,
               "two-waiting-apply-runs-reap-once: one runs, the other stands down after its wait (rc %r, tails %r)"
               % ([p.returncode for p in ps], [o[-200:] for o in outs]))
        finally:
            for p in ps:
                if p.poll() is None:
                    p.kill()
                    p.communicate()


def t_waiting_apply_runs_after_failed_apply():
    # Observe entry to the blocking flock. The first apply holder then dies with its mode still in run.lock.
    child = """
import fcntl
import os
import sys
from pathlib import Path

sys.path.insert(0, sys.argv[1])
import scratch_reap as R

state = Path(os.environ["SCRATCH_REAP_STATE"])
flock = fcntl.flock
take_lock = R.take_lock

def observed_flock(lock, operation):
    if operation == fcntl.LOCK_EX:
        (state / ("waiting-" + str(os.getpid()))).touch()
    return flock(lock, operation)

def fail_first(state_dir, apply):
    lock = take_lock(state_dir, apply)
    if lock is not None and not (state / "last_run.json").exists():
        try:
            (state / "failed-apply").mkdir()
        except FileExistsError:
            pass
        else:
            os._exit(17)
    return lock

fcntl.flock = observed_flock
R.proc_entries = lambda: []
R.take_lock = fail_first
sys.exit(R.main(["--apply"]))
"""
    with tempfile.TemporaryDirectory(prefix="selftest_reap_lockwait_") as td:
        t = Path(td)
        env = fixture(t)
        state = t / "state"
        ps = []
        outs = []
        try:
            with hold(state, "dry 4242\n"):
                for _ in range(2):
                    ps.append(subprocess.Popen([sys.executable, "-c", child, str(HERE)], env=env,
                                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True))
                deadline = time.monotonic() + QUICK_S
                while not all((state / ("waiting-%d" % p.pid)).exists() for p in ps):
                    if any(p.poll() is not None for p in ps) or time.monotonic() >= deadline:
                        ck(False, "two-waiting-apply-runs-reap-once: both contenders enter the dry-run wait")
                        return
                    time.sleep(0.02)
            for p in ps:
                outs.append(p.communicate(timeout=QUICK_S)[0])
            codes = sorted(p.returncode for p in ps)
            ck(codes == [0, 17] and (state / "last_run.json").exists(),
               "two-waiting-apply-runs-reap-once: after a waiting apply dies before publishing, the other writes "
               "last_run.json (codes %r, tails %r)" % (codes, [o[-300:] for o in outs]))
        finally:
            for p in ps:
                if p.poll() is None:
                    p.kill()
                p.communicate()


def main() -> int:
    t_an_apply_run_waits_out_a_dry_run()
    t_an_apply_run_stands_down_for_an_apply_run()
    t_a_dry_run_stands_down_for_any_run()
    t_an_unnamed_holder_reads_as_an_apply_run()
    t_two_waiting_apply_runs_reap_once()
    t_waiting_apply_runs_after_failed_apply()
    try:
        t_the_holder_names_itself_until_it_ends()
    except AttributeError as e:             # the parent has no take_lock: a red, not a crash
        ck(False, "the-holder-names-itself-until-it-ends: scratch_reap has take_lock and release_lock (%s)" % e)
    print("%d FAIL" % len(F) if F else "ALL PASS")
    return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
