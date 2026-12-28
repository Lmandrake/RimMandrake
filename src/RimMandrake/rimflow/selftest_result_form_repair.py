#!/usr/bin/env python3
"""selftest_result_form_repair.py - a run whose RESULT is faulty in form is resumed once, for the form only.

Promise a_faulty_result_form_resumes_the_run_once_for_form_only, design/specs/2026-12-07-one-decider/
job_result_boundary.md (the Conductor's decision on census gap 6, direct line
RIMMANDRAKE_BUILD_THE_CONDUCTOR_S_DECISION_ON_CENSUS_GAP_6). It runs the REAL `detached_helper.finish` on fake run
ends (selftest_detached_end_record's fixtures: a temp state dir, log, journal and clone) with the step unit's start
replaced by a recorder, and the REAL `result_form_repair.run` with the launch replaced by a recorder. Never touches
the live journal, log, ledger or systemd.

    python3 src/RimMandrake/rimflow/selftest_result_form_repair.py
"""
import json
import multiprocessing
import os
import sys
from unittest.mock import patch

os.environ["RM_UNDER_SELFTEST"] = "1"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import selftest_detached_end_record as E  # noqa: E402  (finish on a fake end; its fixtures)

T, DH, TMP, check, FAILS = E.T, E.DH, E.TMP, E.check, E.FAILS
import result_form_repair as RFR  # noqa: E402

GOOD = "\n".join([
    "RESULT: RIMMANDRAKE_CENSUS_FIXTURE",
    "STATUS: DONE",
    "SUMMARY: The census page lists every pipeline module.",
    "LANDED: none",
    "ACCEPTANCE: python3 a.py | RED at before the change | GREEN at abc1234",
    "UNIT: a.py::t_one | The checker goes red on a planted fault. | RED FIRST: yes",
    "STAYS GREEN: a.py::t_two | A complete record stays green.",
    "PROMISE PAGE: none",
    "CHANGED: none",
    "SWITCH: none",
    "LIVE: none",
    "NOT SEEN LIVE: none",
    "UNTESTED: none",
    "DIFFERENT FROM THE TICKET: none",
    "FRESH READ: NOT RUN: no code changed",
    "IF IT BREAKS: none",
    "NEXT: none",
]) + "\n"
BAD = GOOD.replace("STATUS: DONE", "STATUS: FINISHED")
SID = "0f3c2a9e-1b2c-4d5e-8f90-123456789abc"
PROJECTS = os.path.join(TMP, "projects")


def finish_with(case, report, kicks, rec_over=None, direct=True, env=None, state="done"):
    """finish on one fake end whose last message is `report`; kick records the record it would start the step for."""
    with patch.object(RFR, "kick", lambda rec, runner=None: kicks.append(dict(rec)) or RFR.HEAD + "step started"):
        r, log, wakes, unit, steps = E.end(case, state=state, direct=direct, rec_over=rec_over, env=env,
                                           result_json={"result": report, "session_id": SID,
                                                        "usage": {"input_tokens": 1, "output_tokens": 1}})
    return DH.read_record(unit), log, unit, steps or []


def t_decide_reads_only_a_faulty_form_of_a_run_that_ended_by_itself():
    ok = "RESULT FORM: OK (the run's last message)"
    bad = "RESULT FORM: 1 fault (the run's last message): MALFORMED STATUS; repair: python3 x"
    nr = "RESULT FORM: NOT READ: no result file and no last message holds a template line"
    check(RFR.decide({}, "success (exit 0)", ok, []) is None, "an OK form plans nothing")
    check(RFR.decide({}, "success (exit 0)", nr, []) is None, "a form NOT READ plans nothing (no form to repair)")
    p = RFR.decide({}, "success (exit 0)", bad, ["MALFORMED STATUS: x"])
    check(p and p["act"] == "resume" and p["faults"] == ["MALFORMED STATUS: x"], "a faulty form of a run that ended "
          "by itself is resumed, with its whole fault list (%s)" % p)
    p = RFR.decide({"form_repair_of": "rm-a"}, "success (exit 0)", bad, ["x"])
    check(p and p["act"] == "none" and p.get("second") and "rm-a" in p["why"], "a form repair's own faulty form is "
          "the second: logged, not resumed (%s)" % p)
    for st, kw, what in (("failed (exit-code exited 1)", {}, "a failed run"), ("killed: pipe stop", {}, "a killed run"),
                         ("success (exit 0)", {"capped": True}, "a spend stop"),
                         ("success (exit 0)", {"restart": "launched before the boot"}, "a machine restart")):
        p = RFR.decide({}, st, bad, ["x"], **kw)
        check(p and p["act"] == "none", "%s is not resumed for its form (%s)" % (what, p))


def t_a_faulty_form_starts_one_step_and_says_it():
    kicks = []
    rec, log, unit, steps = finish_with("formresume", BAD, kicks)
    p = rec.get("form_repair") or {}
    check(p.get("act") == "resume" and any("MALFORMED STATUS" in f for f in p.get("faults") or []),
          "the record carries the plan and the whole fault list (%s)" % p)
    check(len(kicks) == 1 and kicks[0].get("unit") == unit and kicks[0].get("form_repair", {}).get("act") == "resume",
          "finish starts the step once, after the plan is on the record (%d kicks)" % len(kicks))
    check(RFR.HEAD + "resumes" in log, "the Conductor's line says the form repair (%r)" % log[-300:])
    check(any(s.startswith(RFR.HEAD + "step") for s in steps) and DH.DIRECT_NO_CONTINUE not in steps,
          "the steps name the step start, not 'no new run' (%s)" % steps[-3:])


def t_an_ok_form_starts_nothing():
    kicks = []
    rec, log, unit, steps = finish_with("formok", GOOD, kicks)
    check(not kicks and not rec.get("form_repair"), "an OK form starts no step and plans nothing (%s)" % rec.get("form_repair"))
    check(RFR.HEAD not in log, "no FORM REPAIR words on the line of an OK form")


def t_a_form_whose_faults_are_all_wording_starts_nothing():
    wording = GOOD.replace("SUMMARY: The census page", "SUMMARY: You should read the census page. The census page")
    kicks = []
    rec, log, unit, steps = finish_with("formwording", wording, kicks)
    p = rec.get("form_repair") or {}
    check(not kicks and p.get("act") == "none" and not p.get("second") and "LANGUAGE" in str(p.get("faults")),
          "a RESULT whose only fault is wording starts no run (%s, %d kicks)" % (p, len(kicks)))
    check("RESULT FORM: 1 fault" in log and "not resumed" in log, "the fault stays said on the line (%r)" % log[-400:])
    kicks = []
    rec, log, unit, steps = finish_with("formmixed", wording.replace("STATUS: DONE", "STATUS: FINISHED"), kicks)
    check(len(kicks) == 1, "a missing fact beside a wording fault still resumes (%d kicks)" % len(kicks))


def t_the_second_faulty_form_is_logged_and_not_resumed():
    kicks = []
    rec, log, unit, steps = finish_with("formsecond", BAD, kicks, rec_over={"form_repair_of": "rm-detached-first"})
    p = rec.get("form_repair") or {}
    check(not kicks, "a second faulty form starts no step (%d kicks)" % len(kicks))
    check(p.get("act") == "none" and p.get("second"), "the record says the second faulty form (%s)" % p)
    check("not resumed" in log and "rm-detached-first" in log and "RESULT FORM: 1 fault" in log,
          "the Conductor's line logs it with its faults (%r)" % log[-400:])


def t_a_failed_run_with_a_faulty_form_is_not_resumed():
    kicks = []
    rec, log, unit, steps = finish_with("formfailed", BAD, kicks, direct=False, state="open",
                                        env={"SERVICE_RESULT": "exit-code", "EXIT_CODE": "exited", "EXIT_STATUS": "1"})
    check(not kicks and (rec.get("form_repair") or {}).get("act") == "none",
          "a failed run is not resumed for its form (%s)" % rec.get("form_repair"))


def t_a_run_its_continuation_carries_on_is_not_resumed_for_form():
    import left_open_continue as LOC
    kicks = []
    with patch.object(LOC, "at_finish", lambda *a, **k: ({"act": "continue", "why": "work left"}, "continue kicked x")):
        rec, log, unit, steps = finish_with("formcontinued", BAD, kicks, direct=False, state="open")
    p = rec.get("form_repair") or {}
    check(not kicks and p.get("act") == "none" and "continuation" in p.get("why", ""),
          "a continuation carries the work on: no form repair (%s, %d kicks)" % (p, len(kicks)))
    kicks = []
    with patch.object(LOC, "at_finish", lambda *a, **k: ({"act": "none", "why": "done"}, "continue: none (done)")):
        rec, log, unit, steps = finish_with("formnocontinue", BAD, kicks, direct=False, state="open")
    check(len(kicks) == 1, "no continuation: the form repair starts (%d kicks)" % len(kicks))


def t_a_form_repair_run_files_no_remainder_and_starts_no_continuation():
    import left_open_continue as LOC
    kicks, called = [], []
    with patch.object(LOC, "at_finish", lambda *a, **k: called.append(1) or ({"act": "continue"}, "kicked")):
        rec, log, unit, steps = finish_with("formrepairend", GOOD, kicks, direct=False, state="open",
                                            rec_over={"form_repair_of": "rm-detached-first"})
    check(not called and not kicks, "a form repair run starts no left-open continuation and no form repair (%s)" % steps)


def _transcript():
    d = os.path.join(PROJECTS, "-some-clone")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, SID + ".jsonl"), "w") as f:
        f.write(json.dumps({"type": "user", "sessionId": SID}) + "\n")


def t_the_step_resumes_the_session_once_with_the_faults_and_the_repair():
    kicks = []
    rec, log, unit, steps = finish_with("formstep", BAD, kicks)
    _transcript()
    calls = []

    def launch(seat, item, brief, model, max_s, budget, **kw):
        calls.append(dict(kw, seat=seat, item=item, brief=brief, model=model))
        return 0, "DETACHED rm-detached-form-repaired-1 started"
    open(os.environ["RM_CONDUCTOR_LOG"], "w").close()
    x = RFR.run(unit, launch_fn=launch, projects=PROJECTS)
    check(x["act"] == "resumed" and len(calls) == 1, "the step launches once (%s)" % x)
    c = calls[0] if calls else {}
    check(c.get("resume_session") == SID, "it resumes the run's own session (%s)" % c.get("resume_session"))
    check((c.get("extra") or {}).get("form_repair_of") == unit and (c.get("extra") or {}).get("direct"),
          "the resumed run is marked as the form repair and keeps its direct line (%s)" % c.get("extra"))
    b = c.get("brief") or ""
    check("MALFORMED STATUS" in b and "REPAIR: " + RFR.REPAIR in b and "form of your RESULT only" in b
          and "Change no code" in b, "the brief holds the faults, the REPAIR command and the form-only rule")
    with open(os.environ["RM_CONDUCTOR_LOG"]) as f:
        said = f.read()
    check("rm-detached-form-repaired-1" in said and SID in said, "the Conductor's line names the resume (%r)" % said[-200:])
    again = RFR.run(unit, launch_fn=launch, projects=PROJECTS)
    check(again["act"] == "none" and len(calls) == 1, "a second step changes nothing: once only (%s)" % again)


def t_overlapping_steps_launch_only_once():
    _, _, unit, _ = finish_with("formoverlap", BAD, [])
    _transcript()
    ctx = multiprocessing.get_context("fork")
    claiming, release = ctx.Event(), ctx.Event()
    launches = ctx.Value("i", 0)
    write = DH.write_record

    def launch(*args, **kwargs):
        with launches.get_lock():
            launches.value += 1
        return 0, "DETACHED rm-detached-overlap started"

    def pause_claim(rec, root):
        if rec["form_repair"].get("claim"):
            claiming.set()
            if not release.wait(10):
                raise RuntimeError("second step did not return during the claim")
        write(rec, root)

    def first_step():
        with patch.object(DH, "write_record", pause_claim):
            result = RFR.run(unit, launch_fn=launch, projects=PROJECTS)
            if result["act"] != "resumed":
                raise AssertionError(result)

    first = ctx.Process(target=first_step)
    first.start()
    try:
        if not claiming.wait(10):
            raise RuntimeError("first step did not reach its claim")
        second = RFR.run(unit, launch_fn=launch, projects=PROJECTS)
    finally:
        release.set()
        first.join(10)
        if first.is_alive():
            first.kill()
            first.join()
    check(first.exitcode == 0 and second["act"] == "none" and launches.value == 1,
          "overlapping steps launch once (first exit %s, second %s, launches %d)"
          % (first.exitcode, second["act"], launches.value))


def t_the_step_with_no_transcript_resumes_nothing_and_says_it():
    kicks = []
    rec, log, unit, steps = finish_with("formnotranscript", BAD, kicks)
    calls = []
    open(os.environ["RM_CONDUCTOR_LOG"], "w").close()
    x = RFR.run(unit, launch_fn=lambda *a, **k: calls.append(1) or (0, "DETACHED x"),
                projects=os.path.join(TMP, "no-projects"))
    with open(os.environ["RM_CONDUCTOR_LOG"]) as f:
        said = f.read()
    check(x["act"] == "refused" and not calls and "NOT resumed" in said and "transcript" in said,
          "no transcript: no launch and the refusal on the Conductor's line (%s)" % x)
    saved = DH.read_record(unit)["form_repair"].get("refused") or {}
    check("no transcript" in saved.get("why", ""),
          "no transcript: the refusal cause persists on the run record (%s)" % saved)


def t_the_step_unit_goes_through_control_in_its_own_family():
    import control as C
    check(RFR.FAMILY in C.FAMILIES, "control knows the family %s (`pipe off family:%s` stops it)" % (RFR.FAMILY, RFR.FAMILY))
    rec = {"unit": "rm-detached-x", "item": "X", "seat": "BENCH", "state": TMP, "clone": T.CLONE}
    argv = RFR.step_argv(rec)
    check("--" in argv and argv[-3:] == ["run", "--unit", "rm-detached-x"] and "--no-block" in argv,
          "the step runs `result_form_repair.py run --unit` in its own unit (%s)" % argv[-4:])
    got = []
    with patch.object(C, "launch_unit", lambda args, spec, **k: got.append(dict(spec)) or T.R(0, "")):
        out = RFR.kick(rec)
    check(got and got[0]["unit"] == "rm-detached-x" + RFR.STEP_SUFFIX and got[0]["family"] == RFR.FAMILY,
          "kick starts the unit <unit>-form through control.launch_unit in its family (%s)" % out)


TESTS = [v for k, v in sorted(globals().items()) if k.startswith("t_") and callable(v)]


def main():
    E.set_writer("live")
    for t in TESTS:
        try:
            t()
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            check(False, "%s raised %s: %s" % (t.__name__, type(e).__name__, e))
    print("%s (selftest_result_form_repair.py): %d failure(s)" % ("FAIL" if FAILS else "ALL PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
