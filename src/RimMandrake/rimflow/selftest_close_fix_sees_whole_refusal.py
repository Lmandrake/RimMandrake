#!/usr/bin/env python3
"""selftest_close_fix_sees_whole_refusal.py - the close-fix run reads the whole refusal and the true-reading route.

Item RIMMANDRAKE_BUILD_CONDUCTOR_REBUILD_STEPS_FOUR_A_SIX_AND_SEVEN (step 6, the second cause); page
design/specs/2026-11-23-list-dispatch/boundary.md, promise a-close-fix-run-is-told-every-route-to-close. The class: the
close-fix brief named only the guard route. Two real cases of 2026-12-04, both alarms:
OPS_SCRATCH_DIRT_MEASURE_AT_END_YOGQ (log 18:50Z; its refusal names the true-reading close, but nothing told the run that
the close needs the alarm's clear reading, which came at 19:31Z) and OPS_WORKER_CLONE_POOL_RESTORE_HMOQ_PBAL (log 17:30Z;
a stale guard's refusal, which never names the true-reading close). Both close-fix runs ended refused, and the Conductor
closed by hand. The whole-refusal rows stay as a guard: a theory that the kept refusal was cut at 600 characters was
falsified (both real refusals fit). Offline, pure. Seen red on the parent.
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
import list_effect as LE  # noqa: E402
import model  # noqa: E402

FAILS = []


def chk(cond, what):
    print(("PASS " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


class _It:
    def __init__(self, iid, deaths):
        self.id, self.deaths = iid, deaths


A = "OPS_SCRATCH_DIRT_MEASURE_AT_END_YOGQ"
B = "OPS_WORKER_CLONE_POOL_RESTORE_HMOQ_PBAL"
# the close's own words, as `rimflow close` prints them (model.guard_why; cli._guard_refusals' stale-guard line)
SAID = {
    A: "close refused (a guard): close: %s has not earned its close at 076d1d4282: guard %s" % (
        A, model.guard_why(_It(A, 9))),
    B: "close refused (a guard): close: %s has not earned its close at 7355e4a9a7: guard "
       "src/RimMandrake/rimflow/selftest_codex_lane.py at 7355e4a9a7 is not the test shown failing (or is not committed "
       "there, nor at a pass recorded on top of it since the red; the red version grown by added lines only counts): "
       "show the new one red with `rimflow guard %s`" % (B, B),
}
# the parent kept _one(said, 600) in both lanes
KEEP_D = getattr(LD, "refusal_kept", lambda s: LD._one(s, 600))
KEEP_E = getattr(LE, "refusal_kept", lambda s: LE._one(s, 600))


def brief(iid, why):
    return LD.CLOSE_FIX % {"why": why, "item": iid}


def t_the_kept_refusal_is_whole():
    for iid, said in SAID.items():
        for lane, keep in (("list_dispatch", KEEP_D), ("list_effect", KEEP_E)):
            kept = keep(said)
            chk(kept.endswith(said.split()[-1]) and "…" not in kept,
                "%s (%s): the kept refusal is whole (%d of %d characters)" % (iid, lane, len(kept), len(said)))


def t_the_close_fix_brief_names_the_true_reading_route():
    for iid, said in SAID.items():
        b = brief(iid, KEEP_D(said))
        chk("--ring-class true-reading" in b, "%s: the close-fix brief names the true-reading close" % iid)
        chk("cleared at" in b, "%s: the brief names the clear reading that the true-reading close needs" % iid)
        chk("rimflow guard %s" % iid in b, "%s: the brief keeps the guard route" % iid)


def t_a_huge_refusal_is_still_bounded():
    kept = KEEP_D("x " * 50000)
    chk(len(kept) <= 8000, "a refusal of 100,000 characters is kept bounded (%d)" % len(kept))


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("t_") and callable(fn):
            fn()
    print("selftest_close_fix_sees_whole_refusal: %s" % ("FAIL %d" % len(FAILS) if FAILS else "PASS"))
    sys.exit(1 if FAILS else 0)
