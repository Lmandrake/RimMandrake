#!/usr/bin/env python3
"""selftest_scratch_reap_seat_tmp.py — scratch_reap's seat TMPDIR backstop
(design/specs/2026-12-17-reap-seat-tmp-backstop/boundary.md; RIMMANDRAKE_CENSUS_WHAT_HOLDS_THE_ARCHMAGI_ROOT_DISK_FLAG).

Every path is a fixture tree: a reap root named .seat-tmp with a seat dir BENCH under it, and an empty tmp root, so the
real /tmp and ~/.seat-tmp are never judged. The reaper's /proc scan is narrowed to this test's process tree, as in
selftest_scratch_reap_tmp.py (whose own_tree and NARROWED this test borrows).
"""
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
FAILS = []
IDLE = 8            # seconds: the test's idle line; a "young" entry is written after the wait


def ok(cond, what):
    print(("PASS " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def t_the_line_is_72_hours(f):
    s = f["s"]
    ok(s.seat_tmp_idle_s() == 72 * 3600, "the-line-is-72-hours: the seat line is 72 h unless the env names "
                                         "another (%s)" % s.seat_tmp_idle_s())
    os.environ["SCRATCH_REAP_SEAT_TMP_IDLE_HOURS"] = "2"
    try:
        ok(s.seat_tmp_idle_s() == 2 * 3600, "the-line-is-72-hours: SCRATCH_REAP_SEAT_TMP_IDLE_HOURS overrides "
                                            "the seat line (%s)" % s.seat_tmp_idle_s())
    finally:
        os.environ.pop("SCRATCH_REAP_SEAT_TMP_IDLE_HOURS", None)


def t_a_seat_root_is_swept(f):
    s = f["s"]
    ok(s.seat_tmp_roots() == f["seat_roots"],
       "a-seat-root-is-swept: each <SEAT> dir under a .seat-tmp or seat-tmp root is a root, and nothing under another root "
       "or a non-dir under .seat-tmp (%s)" % s.seat_tmp_roots())


def run_sweeps(f):
    """Make the entries, wait out the test's idle line, then one dry sweep and one --apply run of the whole reap."""
    s, t, bench = f["s"], f["t"], f["bench"]
    os.environ["SCRATCH_REAP_SEAT_TMP_IDLE_HOURS"] = str(IDLE / 3600)
    (bench / "rl_live_abc12345" / "sub").mkdir(parents=True)
    (bench / "rl_live_abc12345" / "sub" / "control.db").write_bytes(b"d" * 4096)
    (bench / "loose.txt").write_text("x" * 100)
    (bench / "claude-1000" / "proj" / "sess").mkdir(parents=True)
    (bench / "claude-1000" / "proj" / "sess" / "out").write_text("task output")
    (bench / "selftest_fixture_x").mkdir()
    (bench / "clone" / ".git").mkdir(parents=True)
    (bench / "saves").mkdir()
    (bench / "saves" / "a.rws").write_text("<savegame/>")
    (bench / "used").mkdir()
    (bench / "freshinside" / "deep").mkdir(parents=True)
    for extra in f["extras"]:
        (extra / "old.txt").write_text("x")
    time.sleep(IDLE + 0.5)
    (bench / "freshinside" / "deep" / "new").write_text("now")
    f["procs"].append(subprocess.Popen(["sleep", "300"], cwd=str(bench / "used")))
    time.sleep(0.3)
    f["dry"], f["rows"] = s.sweep_tmp(s.Ctx(time.time()), False, 0, root=bench, idle_s=s.seat_tmp_idle_s())
    f["picked"] = {Path(r["path"]).name for r in f["rows"]}
    f["rc"] = subprocess.run([sys.executable, "-c", t.NARROWED % str(Path(s.__file__).parent), "--apply"],
                             capture_output=True, text=True, timeout=600, env=dict(os.environ))
    f["left"] = set(os.listdir(bench))


def t_an_idle_loose_entry_goes(f):
    ok(f["picked"] == {"rl_live_abc12345", "loose.txt"},
       "an-idle-loose-entry-goes: a dry run picks exactly the idle loose dir and file (%s %s)" % (
           sorted(f["picked"]), f["dry"]["errors"][:2]))
    ok(f["rows"] and all(r["kind"] == "seat-tmp" for r in f["rows"]), "an-idle-loose-entry-goes: its rows read kind seat-tmp")
    rc = f["rc"]
    ok(rc.returncode == 0 and not ({"rl_live_abc12345", "loose.txt"} & f["left"]),
       "an-idle-loose-entry-goes: the apply run exits 0 and removes them (left %s; rc %d %s)" % (
           sorted(f["left"]), rc.returncode, (rc.stdout + rc.stderr)[-400:]))


def t_the_session_tree_and_fixtures_stay(f):
    ok("claude-1000" not in f["picked"] and "selftest_fixture_x" not in f["picked"] and f["dry"]["skipped"] >= 2
       and "claude-1000" in f["left"] and "selftest_fixture_x" in f["left"],
       "the-session-tree-and-fixtures-stay: claude-<uid> and a selftest_ dir are skipped (%s)" % f["dry"])


def t_work_and_held_entries_stay(f):
    d = f["dry"]
    ok(d["work"] == 2 and d["held"] == 1 and d["young"] == 1,
       "work-and-held-entries-stay: a clone and a save are work, a dir a process works in is held, a dir with a "
       "fresh file inside is young (%s)" % d)
    ok({"clone", "saves", "used", "freshinside"} <= f["left"],
       "work-and-held-entries-stay: the clone, the save, the used and the young dir stay after --apply (%s)"
       % sorted(f["left"]))


def t_the_run_records_the_seat_sweep(f):
    td, bench, empty_seat = f["td"], f["bench"], f["empty_seat"]
    rec = json.loads((td / "state" / "last_run.json").read_text())
    st = rec.get("seat_tmp") or {}
    removed_in = st.get("removed_in") or []
    ok(st.get("removed") == 22 and st.get("roots") == 22 and len(removed_in) == 20
       and str(bench) in removed_in and str(empty_seat) not in removed_in,
       "the-run-records-the-seat-sweep: last_run.json counts all 22 roots, names up to 20 roots that lost entries "
       "(skipping an empty root), and counts the 22 removals (%s)" % st)
    mans = list((td / "archive").rglob("*.manifest.json"))
    seat_rows = [r for r in json.loads(mans[0].read_text()) if r["kind"] == "seat-tmp"] if mans else []
    seat_paths = {r["path"] for r in seat_rows}
    ok(len(seat_rows) == 22 and {str(bench / "rl_live_abc12345"), str(bench / "loose.txt")} <= seat_paths,
       "the-run-records-the-seat-sweep: the manifest lists the 22 seat-tmp removals including BENCH's dir and file")


def main():
    td = Path(tempfile.mkdtemp(prefix="selftest_scratch_reap_seat_tmp_"))
    roots, seat_root, tmp = td / "roots", td / ".seat-tmp", td / "tmp"
    bench, empty_seat = seat_root / "BENCH", seat_root / "EMPTY_SEAT"
    fast_root = td / "rmbig" / "seat-tmp"        # Guardian: SEAT_TMP_ROOT of testcentre_env.sh, on the fast disk
    extras = [seat_root / f"SEAT_{i:02d}" for i in range(1, 20)] + [fast_root / "BENCH"]
    for d in (roots / "OTHER", bench, empty_seat, *extras, tmp, td / "transcripts", td / "archive"):
        d.mkdir(parents=True)
    (seat_root / "not_a_dir").write_text("loose file directly under .seat-tmp")
    os.environ.pop("SCRATCH_REAP_SEAT_TMP_IDLE_HOURS", None)
    os.environ.update(SCRATCH_REAP_ROOTS=os.pathsep.join([str(roots), str(seat_root), str(fast_root)]), SCRATCH_REAP_TMP=str(tmp),
                      SCRATCH_REAP_SCAN=os.pathsep.join([str(roots), str(seat_root)]),
                      SCRATCH_REAP_CORPUS=str(td / "corpus"), SCRATCH_REAP_STATE=str(td / "state"),
                      SCRATCH_REAP_TRANSCRIPTS=str(td / "transcripts"), SCRATCH_REAP_MIRRORS=str(td / "nomirror"),
                      SCRATCH_REAP_RM_SCRATCH="/nonexistent", LEFTOVERS_ARCHIVE_ROOT=str(td / "archive"),
                      RM_RUN_TMP_ROOT=str(td / "runs"))
    os.environ.pop("SCRATCH_REAP_UNIT", None)
    import scratch_reap as s
    import selftest_scratch_reap_tmp as t
    s.proc_entries = t.own_tree
    f = {"s": s, "t": t, "td": td, "bench": bench, "empty_seat": empty_seat, "extras": extras,
         "seat_roots": sorted([bench, empty_seat, *extras]), "procs": []}
    try:
        t_the_line_is_72_hours(f)
        t_a_seat_root_is_swept(f)
        run_sweeps(f)
        t_an_idle_loose_entry_goes(f)
        t_the_session_tree_and_fixtures_stay(f)
        t_work_and_held_entries_stay(f)
        t_the_run_records_the_seat_sweep(f)
    finally:
        for p in f["procs"]:
            p.kill()
            p.wait()
        subprocess.run(["rm", "-rf", str(td)])
    print("%d FAIL" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
