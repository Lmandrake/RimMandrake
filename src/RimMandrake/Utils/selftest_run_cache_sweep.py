#!/usr/bin/env python3
"""A selftest run that is killed leaves its run-cache-<pid> dir behind, and nothing else removes it
(RIMMANDRAKE_CENSUS_WHAT_HOLDS_THE_ARCHMAGI_ROOT_DISK_FLAG).

The instance: on 2026-12-17, ~/.local/state/rm-selftests held 180 run-cache-<pid> dirs (19 GB, oldest 2026-10-08), every
pid dead. run_cache removes its own dir only when its run ends normally; scratch_reap does not look in that folder.

The promise: an outer runner, on start, removes the run-cache-<pid> dirs whose pid is not running and in which nothing
has changed for RUN_CACHE_LEAK_AGE_S. It never removes a dir whose pid runs, a young dir, its own dir, or anything that
is not a run-cache-<pid> dir. Page: design/specs/2026-12-17-run-cache-leak-sweep/boundary.md.

    selftest_run_cache_sweep.py        fixtures only (a temp state dir); touches no real cache
"""
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_selftests as RS  # noqa: E402

FAILS = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  -- %s" % (detail,)))
    if not ok:
        FAILS.append(name)


def make(state, name, age_s, payload=b"x" * 1000):
    d = state / name
    (d / "trace" / "1-1").mkdir(parents=True)
    f = d / "trace" / "1-1" / "out.txt"
    f.write_bytes(payload)
    old = time.time() - age_s
    for p in (f, f.parent, f.parent.parent, d):
        os.utime(p, (old, old))
    return d


def sweep_fixture(state):
    """Six dirs, one sweep with pid 900003 standing in for a running process -> (dirs, removed rows)."""
    day = RS.RUN_CACHE_LEAK_AGE_S
    d = {"dead_old": make(state, "run-cache-900001", day + 3600), "dead_young": make(state, "run-cache-900002", 600),
         "live_old": make(state, "run-cache-900003", day + 3600), "mine": make(state, "run-cache-900004", day + 3600),
         "other": make(state, "known_results", day + 3600), "odd": make(state, "run-cache-notapid", day + 3600),
         # dead and old, but its newest file is young: a runner in another pid namespace still writes it
         "dead_fresh_inside": make(state, "run-cache-900005", day + 3600)}
    # overwrite existing file so parent dir mtimes stay old: checks file mtimes, not just dir mtimes
    (d["dead_fresh_inside"] / "trace" / "1-1" / "out.txt").write_bytes(b"y")
    return d, RS.sweep_dead_run_caches(state, mine=d["mine"], alive=lambda pid: pid == 900003)


def t_a_dead_old_cache_goes(state):
    check("a-dead-old-cache-goes: the leak age line is 24 h",
          RS.RUN_CACHE_LEAK_AGE_S == 24 * 3600, RS.RUN_CACHE_LEAK_AGE_S)
    d, removed = sweep_fixture(state)
    names = sorted(n for n, _ in removed)
    check("a-dead-old-cache-goes: the dead, old run-cache dir goes",
          not d["dead_old"].exists() and names == ["run-cache-900001"], names)
    check("a-dead-old-cache-goes: its bytes are counted", removed and removed[0][1] >= 1000, removed)
    check("a-dead-old-cache-goes: pid_alive reads this process as running and an impossible pid as not",
          RS.pid_alive(os.getpid()) and not RS.pid_alive(2 ** 22 + 7))


def t_a_live_young_or_own_cache_stays(state):
    d, _ = sweep_fixture(state)
    check("a-live-young-or-own-cache-stays: a dead but young dir stays", d["dead_young"].exists())
    check("a-live-young-or-own-cache-stays: a dir whose pid runs stays, however old", d["live_old"].exists())
    check("a-live-young-or-own-cache-stays: the runner's own dir stays", d["mine"].exists())
    check("a-live-young-or-own-cache-stays: a dead dir with a young file inside stays", d["dead_fresh_inside"].exists())


def t_only_run_cache_dirs_are_judged(state):
    d, _ = sweep_fixture(state)
    check("only-run-cache-dirs-are-judged: a dir that is not run-cache-<pid> stays", d["other"].exists() and d["odd"].exists())


def t_the_outer_runner_sweeps_at_start(state):
    day = RS.RUN_CACHE_LEAK_AGE_S
    leaked = make(state, "run-cache-900006", day + 3600)
    saved_state, saved_env = RS.STATE_DIR, os.environ.pop("RM_SELFTEST_CACHE_DIR", None)
    RS.STATE_DIR = state
    try:
        with RS.run_cache() as rc:
            check("the-outer-runner-sweeps-at-start: an outer runner's start sweeps a leaked dir", not leaked.exists())
            check("the-outer-runner-sweeps-at-start: the runner's own dir exists during the run",
                  rc.mine is not None and rc.mine.is_dir())
        leaked2 = make(state, "run-cache-900007", day + 3600)
        os.environ["RM_SELFTEST_CACHE_DIR"] = str(state / "parent")
        with RS.run_cache():
            check("the-outer-runner-sweeps-at-start: a nested runner sweeps nothing", leaked2.exists())
    finally:
        RS.STATE_DIR = saved_state
        os.environ.pop("RM_SELFTEST_CACHE_DIR", None)
        if saved_env is not None:
            os.environ["RM_SELFTEST_CACHE_DIR"] = saved_env


def main():
    for t in (t_a_dead_old_cache_goes, t_a_live_young_or_own_cache_stays, t_only_run_cache_dirs_are_judged,
              t_the_outer_runner_sweeps_at_start):
        with tempfile.TemporaryDirectory(prefix="selftest_run_cache_sweep_") as tmp:
            t(Path(tmp))
    print("FAILED: %d" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
