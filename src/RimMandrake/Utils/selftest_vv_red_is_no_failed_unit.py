#!/usr/bin/env python3
"""selftest_vv_red_is_no_failed_unit.py -- a red verdict of the vv matrix clock is a test red, never a failed unit.

Page: design/specs/2026-11-28-vv-red-is-no-failed-unit/boundary.md. Item OPS_TIMER_REPAIR_PRXC_XKGA (class guard).
On 2026-11-28 03:31 PST rm-vv-matrix.service exited 1 on a measured `VERDICT: FAIL` (an AUTHORED source-regex test sat
red 2.6 h between two commits). systemd marked the unit failed, ops_watch read timers.failed_units = 1, and the
TIMER_FAILED alarm reopened the timer-repair item and sent a timer fixer to a code red. The nightly sweep's unit ends
0 on a red night for the same reason. Each case runs the real vv_matrix_clock.main with a planted matrix output and
the real ops_watch reader on the reading it wrote. No build, no dotnet, no systemd.
"""
import atexit
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

FIXTURE_ROOT = Path(__file__).resolve().parents[1] / "rimflow/fixtures/settings"

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
FAILS = []
_TMPDIRS = []


def _mkdtemp(prefix):
    d = tempfile.mkdtemp(prefix=prefix)
    _TMPDIRS.append(d)
    return d


atexit.register(lambda: [shutil.rmtree(d, ignore_errors=True) for d in _TMPDIRS])


def check(name, cond, detail=""):
    print(("PASS  " if cond else "FAIL  ") + name + ("" if cond else "  %s" % str(detail)[:400]))
    if not cond:
        FAILS.append(name)


FAIL_OUT = ("== summary ==\nresults: D:\\x\nVERDICT: FAIL\n"
            "  AUTHORED suite through the probe is not clean: ['WaterLook_walls_draw_one_sheet']\n")
PASS_OUT = "== summary ==\nresults: D:\\x\nVERDICT: PASS\n"
LAWS_OK = "laws proven: 5 of 5 families red under their planted break\n"
LAWS_BAD = "laws proven: 4 of 5 families red under their planted break (L3 stayed green)\n"


def clock(matrix, prove=None, argv=()):
    """-> (exit, reading or None). matrix and prove are (rc, output) for the planted runs."""
    import vv_matrix_clock as C
    d = _mkdtemp("selftest_vv_red_")
    reading = os.path.join(d, "last.json")
    real = (C.run, C.reading_path)
    C.run = lambda cmd, timeout: (prove if cmd[-1] == "prove" else matrix)
    C.reading_path = lambda: reading
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            code = C.main(list(argv))
    finally:
        C.run, C.reading_path = real
    try:
        with open(reading, encoding="utf-8") as f:
            return code, json.load(f), reading
    except (OSError, ValueError):
        return code, None, reading


def point(reading):
    """-> ops_watch's testing.vv_matrix_red point for the reading at this path, or the error that stopped it."""
    import vv_matrix_clock as C
    import ops_watch as OW
    real = C.reading_path
    C.reading_path = lambda: reading
    try:
        return OW.vv_matrix_reading().get("testing.vv_matrix_red")
    except Exception as e:  # noqa: BLE001  the pre-fix ops_watch has no reader: a red, not a crash
        return {"error": "%s: %s" % (type(e).__name__, e)}
    finally:
        C.reading_path = real


def t_a_red_verdict_ends_the_unit_0():
    code, rd, _ = clock((1, FAIL_OUT))
    check("a-red-verdict-ends-the-unit-0: a measured matrix FAIL exits 0 and the reading says FAIL",
          code == 0 and rd is not None and rd["matrix_verdict"] == "FAIL", (code, rd and rd["matrix_verdict"]))
    code2, rd2, _ = clock((0, PASS_OUT), (1, LAWS_BAD), ["--prove"])
    check("a-red-verdict-ends-the-unit-0: a law proof that printed its line exits 0, its rc kept in the reading",
          code2 == 0 and rd2 is not None and rd2["prove_rc"] == 1, (code2, rd2 and rd2.get("prove_rc")))


def t_no_answer_still_fails_the_unit():
    code3, rd3, _ = clock((0, "build log only\n"))
    check("no-answer-still-fails-the-unit: a matrix with no VERDICT line that exited 0 exits 3", code3 == 3, code3)
    code_unm0, _, _ = clock((0, "== summary ==\nVERDICT: UNMEASURED\n"))
    check("no-answer-still-fails-the-unit: a non-PASS/FAIL VERDICT (UNMEASURED) that exited 0 exits 3, never 0",
          code_unm0 == 3, code_unm0)
    code_unm2, _, _ = clock((2, "== summary ==\nVERDICT: UNMEASURED\n"))
    check("no-answer-still-fails-the-unit: a non-PASS/FAIL VERDICT (UNMEASURED) keeps its non-zero exit code",
          code_unm2 == 2, code_unm2)
    code4, rd4, _ = clock((124, "timed out after 21600s\n"))
    check("no-answer-still-fails-the-unit: a timed-out matrix exits with its own code, 124", code4 == 124, code4)
    code5, rd5, _ = clock((0, PASS_OUT), (2, "Traceback\n"), ["--prove"])
    check("no-answer-still-fails-the-unit: a law proof with no line exits with its own code", code5 == 2, code5)


def t_the_red_reaches_its_own_alarm():
    _, _, path = clock((1, FAIL_OUT))
    p = point(path)
    check("the-red-reaches-its-own-alarm: a FAIL reading reads testing.vv_matrix_red = 1, its reason in said",
          isinstance(p, dict) and p.get("m") == "MEASURED" and p.get("v") == 1
          and "AUTHORED suite" in str((p.get("x") or {}).get("said")), p)
    _, _, okpath = clock((0, PASS_OUT))
    p2 = point(okpath)
    check("the-red-reaches-its-own-alarm: a PASS reading reads 0", isinstance(p2, dict) and p2.get("v") == 0, p2)
    _, _, oklaw = clock((0, PASS_OUT), (0, LAWS_OK), ["--prove"])
    p2_law = point(oklaw)
    check("the-red-reaches-its-own-alarm: a PASS reading with passing law proof reads 0",
          isinstance(p2_law, dict) and p2_law.get("m") == "MEASURED" and p2_law.get("v") == 0, p2_law)
    _, _, badlaw = clock((0, PASS_OUT), (1, LAWS_BAD), ["--prove"])
    p3 = point(badlaw)
    check("the-red-reaches-its-own-alarm: a law proof short of its families reads 1", isinstance(p3, dict) and p3.get("v") == 1, p3)
    _, _, crashlaw = clock((0, PASS_OUT), (2, "Traceback\n"), ["--prove"])
    p3_unm = point(crashlaw)
    check("the-red-reaches-its-own-alarm: a law proof with no line reads UNMEASURED, never 0",
          isinstance(p3_unm, dict) and p3_unm.get("m") == "UNMEASURED", p3_unm)
    _, _, unm = clock((0, "build log only\n"))
    p4 = point(unm)
    check("the-red-reaches-its-own-alarm: an UNMEASURED reading holds the alarm (UNMEASURED, never 0)",
          isinstance(p4, dict) and p4.get("m") == "UNMEASURED", p4)
    p5 = point(os.path.join(_mkdtemp("selftest_vv_red_none_"), "last.json"))
    check("the-red-reaches-its-own-alarm: no reading at all is UNMEASURED", isinstance(p5, dict) and p5.get("m") == "UNMEASURED", p5)
    torn = os.path.join(_mkdtemp("selftest_vv_red_torn_"), "last.json")
    with open(torn, "w", encoding="utf-8") as f:
        f.write('{"matrix_verdict": "FA')
    p6 = point(torn)
    check("the-red-reaches-its-own-alarm: a torn reading is UNMEASURED", isinstance(p6, dict) and p6.get("m") == "UNMEASURED", p6)
    with open(str(FIXTURE_ROOT / "Utils/ops_watch_rules.json"), encoding="utf-8") as f:
        rules = json.load(f)
    rows = [r for r in rules.get("targets") or [] if isinstance(r, dict) and r.get("key") == "testing.vv_matrix_red"]
    check("the-red-reaches-its-own-alarm: an alarm rule files testing.vv_matrix_red under its own item, not OPS_TIMER_REPAIR",
          len(rows) == 1 and rows[0].get("alarm") is True and rows[0].get("name") not in (None, "OPS_TIMER_REPAIR"), rows)


def main():
    for t in (t_a_red_verdict_ends_the_unit_0, t_no_answer_still_fails_the_unit, t_the_red_reaches_its_own_alarm):
        try:
            t()
        except Exception as e:  # noqa: BLE001  one test's error is its FAIL, the others still run
            check(t.__name__, False, "%s: %s" % (type(e).__name__, e))
    print("vv red is no failed unit: %d failed" % len(FAILS) if FAILS else "vv red is no failed unit: all passed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
