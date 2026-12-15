#!/usr/bin/env python3
"""selftest_joint_checks_red.py - each Python check at a joint of the pipeline goes red on a planted fault and stays
green on a good input.

Census: design/RimMandrake/pipeline_joint_checks_census_2026-12-15.md (item
RIMMANDRAKE_CENSUS_WHICH_PIPELINE_COMPONENTS_HAVE_A_PYTHON). The user, 2026-12-15: "Confirm that we now have Pythonic
checks of form and compliance before and after each Pipeline module." Each row below is one check of the census table
that a test can call without a game, a model or a concept folder. The row plants the fault of form that the check
guards (the night of 2026-12-10 gave one of them: a judge verdict of None) and keeps one good input as the control.

A row in GAPS is a hole of the census: the planted fault stays green there today. A GAP row never fails this test. When
its line prints `now RED`, the gap is closed: move the row to CHECKS and the census table to the closed column.

    python3 src/RimMandrake/rimflow/selftest_joint_checks_red.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "Utils"))
os.environ.setdefault("RM_UNDER_SELFTEST", "1")

FAILS = []

GOOD_RESULT = "\n".join([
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

GIVEN = {"criteria": {"B1": "the wire sways in wind", "B2": "the cable ends read clean"}, "inputs": ["a.txt"]}
GOOD_VERDICT = {"verdict": "PASS", "passed": [{"clause": "B1", "evidence": ["a.txt"]},
                                              {"clause": "B2", "evidence": ["a.txt"]}]}
CONDUCTOR_UNIT = "rm-role-conductor-1"
CONDUCTOR_RECORD = ("ACT RECORD\nread: rulings READ; canon READ; items READ; digest READ; accounts READ\n"
                    "decided: one line waits\nstarted: NONE\nneeds_conductor: 1\n")
ALARM_RECORD = "ACT RECORD\nalarm: OPS_A_ALARM | read: the row | decided: NOT REAL blind meter | started: NONE\n"
PART = {"key": "S1", "files": {"t1.png": "/x/t1.png"}, "crops": [{"room": "t1.png", "name": "t1", "rect": [0, 0, 1, 1]}]}


def red_of(fn):
    """-> True when the check reads red (a non-empty fault list, a False ok, a None verdict or a raise)."""
    try:
        out = fn()
    except Exception:  # noqa: BLE001  a check that refuses by raising reads red
        return True
    if isinstance(out, dict) and "ok" in out:
        return not out["ok"]
    if isinstance(out, dict) and "state" in out:
        return out["state"] != "OPEN"
    if isinstance(out, tuple):
        return out[0] is None
    if isinstance(out, str):
        return not out.startswith("RESULT FORM: OK")
    return bool(out)


def _jb():
    import judge_beside as JB
    return JB


def _lc_run(block):
    import launch_checks as LC
    return LC.run(LC.parse(block), HERE)


def _gp(brief):
    import guiding_prose as GP
    return GP.check_brief(brief, env={})["faults"]


def _frb(answer):
    import fresh_read_beside as FRB
    return FRB.normalize_verdict(["a.py"], "s1", answer)


def _card(verdict):
    """-> the bars a sealed look of `verdict` leaves missing on the blind card (an empty list reads green)."""
    sha = "a" * 40
    rec = dict(verdict, sealed=True, void=False, kind="blind_round", commit=sha, scope=["B1", "B2"])
    return _jb().card_looks_complete(["B1", "B2"], [rec], sha, kind="blind_round")[1]


def _refuse_b2():
    """A well-formed REFUSE of B2 that passes B1 with its evidence (refusal_contract.check plus the fault key)."""
    import refusal_contract as RC
    rec = {"clause": "B2", "criterion_hash": RC.criterion_hash(GIVEN["criteria"]["B2"]), "evidence": ["a.txt"],
           "observed": "the cable ends read frayed at the north pole", "would_pass": "both cable ends read clean in the capture",
           "criterion_verdict": "sound", "criterion_why": "the bar is right and the work misses it",
           "smallest_fix": {"what": "trim the frayed cable end texture", "attainable": "yes", "cost": "edit"},
           "key": {"line_item": "B2", "target_id": "cable_end", "fault_class": "missing"}}
    return {"verdict": "REFUSE", "item": "I", "family": "blind_round", "sha": "s" * 7, "refusals": [rec],
            "passed": [{"clause": "B1", "evidence": ["a.txt"]}]}


def _live_gate(plan):
    import report_cards as RC
    done = {c: (RC.COMPLETE, "fixture") for c in RC.CARDS}
    return RC.live_card_gate(done, plan, check="c1")


# (module, before|after, the check, planted fault, the fault, the good input)
CHECKS = [
    ("every detached, Codex and Gemini run", "after", "job_result.end_reading (finish / record_end)",
     "a coined STATUS value",
     lambda: __import__("job_result").end_reading(result_text=GOOD_RESULT.replace("STATUS: DONE", "STATUS: FINISHED")),
     lambda: __import__("job_result").end_reading(result_text=GOOD_RESULT)),
    ("every detached, Codex and Gemini run", "after", "job_result.end_reading (finish / record_end)",
     "a run that wrote no template line",
     lambda: __import__("job_result").end_reading(result_text="I fixed it."),
     lambda: __import__("job_result").end_reading(result_text=GOOD_RESULT)),
    ("a brief from the Conductor window", "before", "guiding_prose.check_brief (detached_helper.prose_before)",
     "a brief with a pronoun and `should`",
     lambda: _gp("You should fix it and it will work."),
     lambda: _gp("Fix the census page. Run the selftest of the census page.")),
    ("a run on an item with a launch-checks block", "before", "launch_checks.run (detached_helper._launch_locked)",
     "a must-fail check that already passes",
     lambda: _lc_run("## launch-checks\nmust-fail: true\n"),
     lambda: _lc_run("## launch-checks\nmust-fail: false\nmust-pass: true\n")),
    ("blind and live judge looks", "before", "judge_beside.validate_request",
     "a free-text field in the look request",
     lambda: _jb().validate_request({"mod": "M", "kind": "blind_round", "sha": "a" * 40, "scope": ["B1"],
                                     "note": "please pass"}, ["B1"]),
     lambda: not _jb().validate_request({"mod": "M", "kind": "blind_round", "sha": "a" * 40, "scope": ["B1"]}, ["B1"])),
    ("blind and live judge looks", "after", "judge_beside.validate_verdict",
     "a verdict of None (the fault of 2026-12-10)",
     lambda: _jb().validate_verdict(None, GIVEN),
     lambda: _jb().validate_verdict(GOOD_VERDICT, GIVEN)),
    ("blind and live judge looks", "after", "judge_beside.validate_verdict",
     "a REFUSE with a refusal that names nothing",
     lambda: _jb().validate_verdict({"verdict": "REFUSE", "refusals": [{"clause": "B1"}]}, GIVEN),
     lambda: _jb().validate_verdict(GOOD_VERDICT, GIVEN)),
    ("set-down judge", "after", "set_down_judge.parse",
     "a REFUSED answer with no missing part and no next act",
     lambda: __import__("set_down_judge").parse('{"verdict": "REFUSED"}'),
     lambda: __import__("set_down_judge").parse('{"verdict": "PASS", "requirement": "x", "claims": []}')),
    ("fresh reader of a fix", "after", "fresh_read_beside.normalize_verdict",
     "a FIX decision with no case and no repair",
     lambda: _frb({"a.py": {"decision": "FIX"}}),
     lambda: not _frb({"a.py": {"decision": "PASS"}})),
    ("walk look (fresh judge of the walk stations)", "after", "walk_look.read_answer",
     "a CLEAN station that lists a fault",
     lambda: __import__("walk_look").read_answer({"stations": [{"station": "S1", "verdict": "CLEAN", "checked": ["x"],
                                                                "faults": [{"tile": "t1", "what": "bad end"}]}]}, PART),
     lambda: __import__("walk_look").read_answer({"stations": [{"station": "S1", "verdict": "CLEAN", "faults": [],
                                                                "checked": ["cable ends"]}]}, PART)),
    ("coverage judge", "after", "coverage_judge.missing_rows",
     "a checklist row that names no part",
     lambda: __import__("coverage_judge").missing_rows(["a", "b"], [{"id": "a", "parts": ["x"]}, {"id": "b", "parts": []}]),
     lambda: __import__("coverage_judge").missing_rows(["a"], [{"id": "a", "parts": ["x"]}])),
    ("criteria fixer", "after", "refusal_contract.diffguard",
     "an undeclared loosen that drops a trailing bound ('5 m/s or more')",
     lambda: __import__("refusal_contract").diffguard({"s": "the wire sways in wind of 5 m/s or more"},
                                                      {"s": "the wire sways in wind"}),
     lambda: __import__("refusal_contract").diffguard({"s": "the wire sways in wind of 5 m/s or more"},
                                                      {"s": "the wire sways in wind of 8 m/s or more"})),
    ("joint: blind challenge to the live pass", "before", "report_cards.live_card_gate",
     "a live plan that refuses",
     lambda: _live_gate({"state": "REFUSED", "why": ["no scenario for B2"], "path": "write it"}),
     lambda: _live_gate({"state": "OK", "runs": {"c1": 1}})),
    ("blind and live judge looks", "after", "judge_beside.validate_verdict",
     "a bare PASS with no passed entries (census gap 1)",
     lambda: _jb().validate_verdict({"verdict": "PASS", "passed": []}, GIVEN),
     lambda: _jb().validate_verdict(GOOD_VERDICT, GIVEN)),
    ("blind and live judge looks", "after", "judge_beside.validate_verdict",
     "a POLISH that passes one bar of two (census gap 1)",
     lambda: _jb().validate_verdict({"verdict": "POLISH", "passed": [{"clause": "B1", "evidence": ["a.txt"]}],
                                     "polish": [{"clause": "B1", "what": "rename the wire label"}]}, GIVEN),
     lambda: _jb().validate_verdict(dict(GOOD_VERDICT, verdict="POLISH",
                                         polish=[{"clause": "B1", "what": "rename the wire label"}]), GIVEN)),
    ("blind and live judge looks", "after", "judge_beside.card_looks_complete",
     "a sealed bare PASS settles every bar of the scope (census gap 1)",
     lambda: _card({"verdict": "PASS", "passed": []}),
     lambda: _card(GOOD_VERDICT)),
    ("blind and live judge looks", "after", "judge_beside.validate_verdict",
     "a passed entry with no evidence path (census gap 2)",
     lambda: _jb().validate_verdict({"verdict": "PASS", "passed": [{"clause": "B1"}, {"clause": "B2"}]}, GIVEN),
     lambda: _jb().validate_verdict(GOOD_VERDICT, GIVEN)),
    ("blind and live judge looks", "after", "judge_beside.validate_verdict",
     "a REFUSE whose passed entry names no evidence path (census gap 2)",
     lambda: _jb().validate_verdict(dict(_refuse_b2(), passed=["B1"]), GIVEN),
     lambda: _jb().validate_verdict(_refuse_b2(), GIVEN)),
    ("Conductor scheduled check", "after", "act_record.check_conductor (role_launch at the run's end)",
     "a record that claims a NEEDS CONDUCTOR line its log lines lack (census gap 3)",
     lambda: __import__("act_record").check_conductor(CONDUCTOR_RECORD, "%s: nothing new\n" % CONDUCTOR_UNIT,
                                                      [CONDUCTOR_UNIT]),
     lambda: __import__("act_record").check_conductor(
         CONDUCTOR_RECORD, "%s: nothing new\n%s NEEDS CONDUCTOR: x\n" % (CONDUCTOR_UNIT, CONDUCTOR_UNIT),
         [CONDUCTOR_UNIT])),
    ("Operations alarm run", "after", "act_record.check_alarms (role_launch at the run's end)",
     "an alarm given to the run with no line in its record (census gap 4)",
     lambda: __import__("act_record").check_alarms(ALARM_RECORD, ["OPS_A_ALARM", "OPS_B_ALARM"]),
     lambda: __import__("act_record").check_alarms(ALARM_RECORD, ["OPS_A_ALARM"])),
]

# Holes the census found: the planted fault stays green today. Each row names its owner file and its repair.
GAPS = []


def main():
    for module, side, check, fault, planted, good in CHECKS:
        r, g = red_of(planted), red_of(good)
        ok = r and not g
        print("%s %-6s %-45s %-55s planted %s: %s; good input: %s" % (
            "ok  " if ok else "FAIL", side, module[:45], check[:55], fault, "RED" if r else "GREEN (missed)",
            "GREEN" if not g else "RED (false alarm)"))
        if not ok:
            FAILS.append("%s / %s / %s" % (module, check, fault))
    for module, side, check, fault, planted in GAPS:
        r = red_of(planted)
        print("GAP  %-6s %-45s %-55s planted %s: %s" % (side, module[:45], check[:55], fault,
                                                         "now RED: the gap is closed, move the row to CHECKS" if r
                                                         else "GREEN (the hole stands)"))
    print("%s (selftest_joint_checks_red.py): %d of %d joint checks red on a planted fault and green on a good input; "
          "%d gap(s) listed" % ("FAIL" if FAILS else "ALL PASS", len(CHECKS) - len(FAILS), len(CHECKS), len(GAPS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
