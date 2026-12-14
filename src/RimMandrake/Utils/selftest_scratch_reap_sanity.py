#!/usr/bin/env python3
"""selftest_scratch_reap_sanity.py -- the cleaner speaks at both ends of a run, and the Dispatcher's watch hears it.

No dispatcher runs here: the alarm is collected from signal_watch.step, so nothing can reach the real Conductor log."""
import json
import os
import shutil
import sys
import tempfile
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "rimflow")]
import scratch_reap as R  # noqa: E402
import signal_watch as SW  # noqa: E402
R.CTIME_COUNTS = False   # utime ages a fixture's mtime only; the content reading is what the counter now shares with the reaper

FAILS = []
OLD = 3 * 86400


def check(ok, what):
    print(("PASS " if ok else "FAIL ") + what)
    if not ok:
        FAILS.append(what)


POOL = {"pool_clones": 1, "pool_clones_cap": 10, "pool_gb": 1.0, "pool_floor_margin_gb": 200.0}
LOOSE = dict.fromkeys(("rm_scratch_clones", "rm_scratch_left", "rm_scratch_gb", "selftest_stale", "session_dirs", "session_stale", "refused", "refused_gb",
                       "oldest_h", "root_disk_pct"), 1e9)


def limits(path: Path, **start):
    begin = {k: v for k, v in {**LOOSE, **start}.items() if k != "rm_scratch_left"}   # only a judged run knows what it left
    path.write_text(json.dumps({"_why": "test", "start": begin, "end": {**LOOSE, **start}}))


def stale_fixture(root: Path, name="selftest_a"):
    d = root / "S" / name
    d.mkdir(parents=True)
    os.utime(d, (time.time() - OLD, time.time() - OLD))


def heard(sd: Path):
    """What the Dispatcher's watch raises from what is on disk now."""
    acts = []
    obs = {"paused": None, "signals": {"units": lambda: ([], []), "alarms": lambda: {},
                                       "flags": lambda: {"flags": [], "at": "9"},
                                       "sanity": lambda: SW.read_sanity({"sanity_file": str(sd / "sanity.json")})}}
    SW.step({"signal_watch": {"enabled": True, "ops_dir": "/nonexistent"}}, {}, obs, 9.0, lambda **a: acts.append(a),
            str, lambda s: float(s))
    return sorted(a["kind"] for a in acts)


def borrower_retry():
    """drvfs answers ENOMEM under load: a retry that reads clears the hold, one that does not keeps it."""
    real_walk, real_sleep, real_roots = R.Borrows._walk, R.time.sleep, R.scan_roots
    bad = "find: \u2018/x/Defs\u2019: Cannot allocate memory"
    try:
        R.time.sleep = lambda s: None
        R.scan_roots = lambda: [Path("/")]
        seen = []
        def once(tops):
            seen.append(tops)
            return (1, b"", [bad]) if len(seen) == 1 else (0, b"", [])
        R.Borrows._walk = staticmethod(once)
        check(R.Borrows().hold == [] and seen[1] == ["/x/Defs"], "a directory that reads on retry holds nothing")
        R.Borrows._walk = staticmethod(lambda tops: (1, b"", [bad]))
        check(R.Borrows().hold == [bad], "a directory that never reads still holds every deletion")
    finally:
        R.Borrows._walk, R.time.sleep, R.scan_roots = staticmethod(real_walk), real_sleep, real_roots


def main():
    borrower_retry()
    td = Path(tempfile.mkdtemp(prefix="selftest_sanity_"))
    try:
        return _run_sanity(td)
    finally:
        shutil.rmtree(td, ignore_errors=True)


def _run_sanity(td: Path):
    root, sd, lim = td / ".seat-tmp", td / "state", td / "limits.json"
    root.mkdir()
    sd.mkdir()
    os.environ.update(SCRATCH_REAP_ROOTS=str(root), SCRATCH_REAP_SCAN=str(root), SCRATCH_REAP_STATE=str(sd),
                      SCRATCH_REAP_SANITY=str(lim), SCRATCH_REAP_RM_SCRATCH=str(td / "rm_scratch"),
                      SCRATCH_REAP_CORPUS=str(td / "corpus"), SCRATCH_REAP_TRANSCRIPTS=str(td / "transcripts"),
                      LEFTOVERS_ARCHIVE_ROOT=str(td / "archive"), SCRATCH_REAP_PROTECTED=str(td / "held"),
                      SCRATCH_REAP_TMP="", RM_RUN_TMP_ROOT="")
    (td / "archive").mkdir()
    R.pool_measures = lambda: dict(POOL)
    R.free_gb = lambda path="/": 500.0
    # judge_all and apply_rows are stubbed below, so the live /proc snapshot decides nothing here; read on a busy host it
    # cost ~4 s a run locally and pushed the walled box past its 240 s timeout (2026-11-06)
    R.proc_entries = lambda: []
    real_start, real_end, real_ctx = R.sanity_start, R.sanity_end, R.Ctx

    # dirty start, and the run then dies: the alarm is on disk already
    stale_fixture(root)
    # the counter reads what the reaper reads: an epoch-stamped dir holding a fresh file is young, not 498211 h old
    fx = root / "S" / "selftest_epoch_fx"
    fx.mkdir()
    (fx / "f").write_text("fresh")
    os.utime(fx, (0, 0))
    check((R.fixture_age_h(fx, time.time()) or 1e9) < 1, "a fixture dir with fresh contents is young by content, not by dir mtime")
    limits(lim, selftest_stale=0)

    def dies(now):
        raise RuntimeError("killed after the reading")
    R.Ctx = dies
    try:
        R.main(["--apply"])
        check(False, "the dying run raises")
    except RuntimeError:
        pass
    R.Ctx = real_ctx
    rec = json.loads((sd / "sanity.json").read_text())
    measures = rec["start"]["measures"]
    check(measures["selftest_dirs"] == 2 and measures["selftest_stale"] == 1,
          "the sanity counter sees both fixtures and counts only the one without fresh contents as stale")
    check("selftest_stale 1 over 0" in rec["start"]["problems"], "dirty start: the problem is recorded before any work")
    check(any("the run died" in p for p in rec["end"]["problems"]), "a run that dies says so at its end")
    check(heard(sd) == ["scratch:sanity:end", "scratch:sanity:start"], "the Dispatcher's watch hears a dead run's start")

    # a full run, dirty at both ends (the line of 0 refusals, with a refused row): the two mutants must go quiet
    real_apply = R.apply_rows
    refused = {"verdict": "REFUSE", "bytes": 5 * 10 ** 9, "age_h": 40.0, "why": ["/x/y: a rebase-merge is in progress"],
               "kind": "clone", "path": "/x/y"}
    real_judge = R.judge_all
    R.judge_all = lambda ctx: [dict(refused)]
    R.apply_rows = lambda rows, ctx, max_s, failures, started: (0, 0)
    limits(lim, refused=0)
    (sd / "last_run.json").write_text(json.dumps({"counts": {"REFUSE": 3}, "refused_bytes": 0}))

    def run_heard():
        (sd / "sanity.json").unlink(missing_ok=True)
        (sd / "last_run.json").write_text(json.dumps({"counts": {"REFUSE": 3}, "refused_bytes": 0}))
        check(R.main(["--apply"]) == 0, "a run with only refusals exits 0")
        return heard(sd)

    check(run_heard() == ["scratch:sanity:end", "scratch:sanity:start"], "dirty at both ends: two alarms")
    endrec = json.loads((sd / "sanity.json").read_text())["end"]
    end, residual = endrec["problems"], endrec.get("residual") or []
    check("refused 1 over 0" in end and any(p.startswith("1 refused, ") and "rebase-merge" in p for p in residual),
          "residual end: the dirt is raised with its reason")
    check(end == ["refused 1 over 0"], "the reasons are context, not more problems: one line over reads as one, not two")
    R.sanity_start = lambda sd, now: {}
    check(run_heard() == ["scratch:sanity:end"], "mutant: no start reading, no start alarm (this check is the red)")
    R.sanity_start, R.sanity_end = real_start, lambda sd, now, rows, rec: None
    check(run_heard() == ["scratch:sanity:start"], "mutant: no end reading, no end alarm (this check is the red)")
    R.sanity_end = real_end

    # the 2026-11-05 07:16Z live end, under the SHIPPED limits: 467 young session dirs (eight workers) and five refusals
    # with real reasons are what a finished run may honestly leave, so the end is quiet (OPS_SCRATCH_DIRT_MEASURE_AT_END_YOGQ)
    lim.write_text((HERE / "scratch_reap_sanity.json").read_text())
    young = [{"verdict": "YOUNG", "bytes": 10 ** 6, "age_h": 2.0, "why": ["young"], "kind": "session", "path": f"/s/{i}"}
             for i in range(467)]
    real_refusals = [dict(refused, bytes=b, why=[w]) for b, w in (
        (3.2e9, "/a/b: 3.2 GB of loose files, over the 512.0 MB preserve cap"),
        (7.0e8, "/a/c: 699.7 MB of loose files, over the 512.0 MB preserve cap"),
        (5.0e8, "/a/d: BENCH.jsonl names it"), (7.5e7, "/a/e: BENCH.jsonl names it"), (7.5e7, "/a/f: BENCH.jsonl names it"))]
    sess_root = root / "W" / "claude-1000" / "proj"
    for _ in range(467):
        (sess_root / str(uuid.uuid4())).mkdir(parents=True)
    R.judge_all = lambda ctx: [dict(r) for r in young + real_refusals]
    run_heard()
    endrec = json.loads((sd / "sanity.json").read_text())["end"]
    check(endrec["problems"] == [] and endrec["measures"]["refused"] == 5,
          "the live 07:16Z end (467 young sessions, 5 reasoned refusals) is not dirt under the shipped limits: %s"
          % endrec["problems"])
    check(endrec["measures"]["session_dirs"] == 467, "the session dirs are seen (the instrument can see): %s" % endrec["measures"]["session_dirs"])
    shutil.rmtree(root / "W")

    # the 2026-11-06 14:01Z live end, under the SHIPPED limits: 17 clones in rm/scratch/BENCH, every one a YOUNG row (a
    # live session's work packages, hours old). Young work is what a run may honestly leave, so the end is quiet; the
    # count stays a reading (ops_watch's clones-outside-the-pool rule reads it). A clone the run LEFT still alarms.
    names = [f"wp{i:02d}" for i in range(1, 16)] + ["review2", "wpdisp"]
    for n in names:
        (td / "rm_scratch" / "BENCH" / n / ".git" / "objects").mkdir(parents=True)
    young_clones = [{"verdict": "YOUNG", "bytes": 3 * 10 ** 8, "age_h": 3.0, "why": [], "kind": "clone",
                     "path": str(td / "rm_scratch" / "BENCH" / n)} for n in names]
    R.judge_all = lambda ctx: [dict(r) for r in young_clones]
    run_heard()
    endrec = json.loads((sd / "sanity.json").read_text())["end"]
    check(endrec["problems"] == [], "the live 14:01Z end (17 young rm/scratch clones) is not dirt under the shipped limits: %s"
          % endrec["problems"])
    check(endrec["measures"]["rm_scratch_clones"] == 17,
          "the rm/scratch clones are still read at the end (the instrument can see): %s" % endrec["measures"].get("rm_scratch_clones"))
    left = dict(young_clones[0], verdict="REFUSE", why=["/x: a rebase-merge is in progress"])
    R.judge_all = lambda ctx: [left] + [dict(r) for r in young_clones[1:]]
    limits(lim, rm_scratch_left=0)
    run_heard()
    endrec = json.loads((sd / "sanity.json").read_text())["end"]
    check(endrec["problems"] == ["rm_scratch_left 1 over 0"],
          "a clone the run left in rm/scratch is still dirt at the end: %s" % endrec["problems"])
    shutil.rmtree(td / "rm_scratch")

    # clean at both ends: silent
    R.judge_all = lambda ctx: []
    limits(lim)
    check(run_heard() == [], "a clean state is silent at both ends")
    check(json.loads((sd / "last_run.json").read_text()).get("oldest_h") is not None, "the record carries its oldest item")

    # the pool's cap and floor are readings here; ops_watch disk.pool_breach decides them
    # (selftest_scratch_reap_sanity_dangers.py pool_belongs_to_pool_breach)
    R.pool_measures = lambda: dict(POOL, pool_clones=11)
    m = R.measure(time.time(), [], {})
    check(m["pool_clones"] == 11 and not any(p.startswith("pool_") for p in R.judge_sanity("start", m)),
          "the pool count is read into the record and judged by no cleaner line")
    R.pool_measures = lambda: dict(POOL)
    (td / "rm_scratch" / "BENCH" / "c" / ".git" / "objects").mkdir(parents=True)
    limits(lim, rm_scratch_clones=0)
    check("rm_scratch_clones 1 over 0" in R.judge_sanity("start", R.measure(time.time(), [], {})),
          "rm/scratch is counted, which the pool cap cannot see")
    lim.write_text("not json")
    R.sanity_start(sd, time.time())
    check(any("blind" in p for p in json.loads((sd / "sanity.json").read_text())["start"]["problems"]),
          "a bad limits file is said aloud, and the run goes on")
    R.judge_all = real_judge
    R.apply_rows = real_apply

    shipped = json.loads((HERE / "scratch_reap_sanity.json").read_text())
    check(shipped.get("_why") and set(shipped["start"]) <= set(LOOSE) and set(shipped["end"]) <= set(LOOSE),
          "the shipped limits say why and name only real readings")
    print(f"selftest_scratch_reap_sanity: {'FAIL' if FAILS else 'PASS'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
