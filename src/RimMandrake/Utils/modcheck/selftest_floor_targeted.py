#!/usr/bin/env python3
"""selftest_floor_targeted.py - an uncovered must-show line refuses the FULL run, never a targeted one.

RIMMANDRAKE_RUN_TARGETED_CHECKS_PAST_UNBUILT_MUST_SHOW_LINES. On 2026-11-19 7:31 PM PST FlowWorks's north star was
re-validated with four new must-show lines for bars still being built (82e59b2d76). From then on every modcheck run
of FlowWorks was refused, targeted ones included ("validated must-show lines no component claims"), and
testq-sweep.service failed every night (first 2026-11-20 01:31 PST). A targeted run tests what is built; it never
writes the full-suite status entry and never greens the mod, so the uncovered lines stay fatal where they decide:
the full run. An orphaned `shows=` (a typo) still refuses every run.

  python3 selftest_floor_targeted.py      exit 0 when every check passes

No game, queue or git write: fakes stand in.
"""
from contextlib import ExitStack, nullcontext
from pathlib import Path
import tempfile
from unittest.mock import patch
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "testq"))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))

import runner  # noqa: E402
import suite as suite_mod  # noqa: E402

FAILS = []


def ok(cond, msg, detail=""):
    print("%s  %s%s" % ("PASS" if cond else "FAIL", msg, "" if cond else "  [%s]" % (detail,)))
    if not cond:
        FAILS.append(msg)


UNCOVERED = {"bar": ["a", "b"], "uncovered": ["b"], "orphans": []}
ORPHAN = {"bar": ["a"], "uncovered": [], "orphans": ["typo"]}


def t_refusal():
    ok("b" in runner.refusal(UNCOVERED), "a full run with an uncovered line is refused")
    try:
        why = runner.refusal(UNCOVERED, targeted=True)
    except TypeError as ex:
        why = "TypeError: %s" % ex
    ok(why == "", "a targeted run with an uncovered line is not refused", why)
    try:
        why = runner.refusal(ORPHAN, targeted=True)
    except TypeError as ex:
        why = ""
    ok("typo" in why, "an orphaned shows= refuses a targeted run too", why)


class _Past(Exception):
    pass


def _suite():
    s = suite_mod.Suite("Demo")

    @s.chain("c0")
    def _c0(t):
        with t.component("c0", beyond_toggle=True, shows=["a"]):
            t.screenshot()
    return s


def t_run_suite():
    real = (runner.northstar_for, runner.visual_floor, runner._default_anchor)
    runner.northstar_for = lambda mod: ("walk.md", {"state": "VALIDATED"})
    runner.visual_floor = lambda s, ns: dict(UNCOVERED)

    def past(*a, **k):
        raise _Past()
    runner._default_anchor = past
    try:
        s = _suite()
        out = runner.run_suite(s, None, mod="Demo", floor_suite=s)
        ok(isinstance(out, dict) and out.get("refused"), "run_suite refuses the full suite", out)
        try:
            out = runner.run_suite(s, None, mod="Demo", floor_suite=s, targeted=True)
            got = "returned %r" % (out.get("refused") if isinstance(out, dict) else out,)
        except _Past:
            got = "past the floor"
        except TypeError as ex:
            got = "TypeError: %s" % ex
        ok(got == "past the floor", "run_suite runs a targeted selection past the floor", got)
    finally:
        runner.northstar_for, runner.visual_floor, runner._default_anchor = real


def t_live_flowworks_preview():
    """The real input: a targeted FlowWorks preview on the repo as it stands (red on 03fb15bf28: REFUSED)."""
    cli = os.path.join(HERE, "cli.py")
    r = subprocess.run([sys.executable, cli, "run", "FlowWorks", "--chains", "pit_exposure", "--preview"],
                       capture_output=True, text=True, timeout=120, cwd=REPO)
    ok(r.returncode == 0 and "REFUSED" not in r.stdout, "a targeted FlowWorks preview is not refused",
       (r.returncode, r.stdout[-300:]))


def t_completed_targeted_run_preserves_full_status():
    import drivers
    import gate
    import rimdrive
    import status

    suite = _suite()
    with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
        ledger = Path(tmp) / "status.json"
        stack.enter_context(patch.object(status, "LOG_PATH", str(ledger)))
        stack.enter_context(patch.object(status, "LOCK_PATH", str(ledger) + ".lock"))
        stack.enter_context(patch.object(status, "mod_hash", return_value="fixture"))
        status.save({"FlowWorks": {"status": "RED", "run_id": "prior-full-run"}})
        before = ledger.read_bytes()
        for name, result in {
            "keep_modlist": True,
            "prepare_live_list": ([], None),
            "find_mod_dir": tmp,
            "load_validation": suite,
            "northstar_for": ("walk.md", {"state": "VALIDATED"}),
            "visual_floor": UNCOVERED,
            "ensure_playing_map": None,
            "mod_package_id": "fixture.flowworks",
            "keep_want": [],
            "verify_loaded_list": [],
            "ensure_test_profile": None,
            "run_suite": {"chains": [], "all_green": True, "findings": []},
            "write_sheet": "fixture",
            "emit_verify": {},
        }.items():
            stack.enter_context(patch.object(runner, name, return_value=result))
        stack.enter_context(patch.object(drivers, "run", return_value=[]))
        stack.enter_context(patch.object(gate, "mode", return_value=gate.OFF))
        stack.enter_context(patch.object(rimdrive, "Session", return_value=nullcontext()))
        result = runner.run([("FlowWorks", "FIXTURE")], targets={"FlowWorks": {"chains": ["c0"]}})
        ok(result["FlowWorks"]["all_green"] and result["FlowWorks"]["targeted"]["chains"] == ["c0"],
           "targeted run completes with a green selection")
        ok(ledger.read_bytes() == before, "completed targeted run preserves the full-suite status")


def main():
    for t in (t_refusal, t_run_suite, t_completed_targeted_run_preserves_full_status, t_live_flowworks_preview):
        t()
    print("selftest_floor_targeted: %s (%d failed)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
