#!/usr/bin/env python3
"""selftest_need_line_names_real_stop.py - a Needs Conductor line says what the check read (list_dispatch._need).

Item RIMMANDRAKE_FIX_NEEDS_CONDUCTOR_LINE_SAYS_CHECK_FAILS_WHEN_IT_PASSES; page design/specs/2026-11-23-list-dispatch/
boundary.md, promise a-stop-names-the-outcome-the-reason-and-the-smallest-act. The class: `_need` wrote "its outcome
check ... still fails" for every item with a check, whatever the check read. Two real cases from the Conductor log of
2026-12-04 (17:30Z and 18:50Z): two items whose check HOLDS and whose close a guard refused were told as "still fails".
Offline, pure: `_need` only. Seen red on the parent (each holds case read "still fails").
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
sys.dont_write_bytecode = True
os.environ["RM_UNDER_SELFTEST"] = "1"
import list_dispatch as LD  # noqa: E402

FAILS = []


def chk(cond, what):
    print(("PASS " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


# The two real cases (log lines 2026-12-04T17:30:14Z and 18:50:15Z), as the tick held them: verdict holds.
REAL = [
    ("OPS_WORKER_CLONE_POOL_RESTORE_HMOQ_PBAL",
     {"effect": "cmd:python3 design/specs/2026-11-27-codex-lane/acceptance/killed_unit_clone_freed_accept.py",
      "verdict": "holds", "out": "HOLDS t_a_killed_units_clone_is_freed"},
     "close-fix run rm-detached-bench-ops-worker-clone-pool-restore-hmoq-pbal-1796098939 ended and `rimflow close` "
     "still refuses (a guard): close refused (a guard): guard src/RimMandrake/rimflow/selftest_codex_lane.py at "
     "7355e4a9a7 is not the test shown failing"),
    ("OPS_SCRATCH_DIRT_MEASURE_AT_END_YOGQ",
     {"effect": "cmd:python3 src/RimMandrake/Utils/selftest_scratch_reap_preserve_enomem.py --at origin/main",
      "verdict": "holds", "out": "PASS a-short-enomem-is-retried: one ENOMEM, then the archive lands"},
     "close-fix run rm-detached-bench-ops-scratch-dirt-measure-at-end-yogq-1796243684 ended and `rimflow close` "
     "still refuses (a guard): close refused (a guard): guard this fix died 9 time(s)"),
]


def t_a_holding_check_is_not_told_as_failing():
    for iid, it, why in REAL:
        n = LD._need(iid, it, why, "read the notes")
        o = n["outcome"]
        chk("still fails" not in o, "%s: a check that holds is not told as 'still fails' (%s)" % (iid, o[:120]))
        chk("holds" in o and "close" in o and "refused" in o,
            "%s: the line says the check holds and that the close was refused (%s)" % (iid, o[:160]))


def t_a_failing_check_keeps_todays_line():
    it = {"effect": "cmd:python3 x.py", "verdict": "fails", "out": "FAIL t_x"}
    o = LD._need("SOME_ITEM", it, "2 Work runs ended", "read")["outcome"]
    chk(o == "SOME_ITEM: its outcome check cmd:python3 x.py still fails (FAIL t_x)", "a failing check keeps today's line")
    it = {"effect": "cmd:python3 x.py", "out": "FAIL t_x"}     # no verdict known: today's line (the item came from facts)
    o = LD._need("SOME_ITEM", it, "w", "read")["outcome"]
    chk("still fails" in o, "an item with no verdict read keeps today's line")


def t_an_unmeasured_check_says_unmeasured():
    it = {"effect": "cmd:python3 x.py", "verdict": "unmeasured", "out": "the check was not run"}
    o = LD._need("SOME_ITEM", it, "w", "read")["outcome"]
    chk("unmeasured" in o and "still fails" not in o, "an unmeasured check is told as unmeasured (%s)" % o[:120])


def t_no_check_keeps_its_line():
    o = LD._need("SOME_ITEM", {}, "w", "read")["outcome"]
    chk("neither an outcome check nor a route" in o, "an item with no check keeps its line")


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("t_") and callable(fn):
            fn()
    print("selftest_need_line_names_real_stop: %s" % ("FAIL %d" % len(FAILS) if FAILS else "PASS"))
    sys.exit(1 if FAILS else 0)
