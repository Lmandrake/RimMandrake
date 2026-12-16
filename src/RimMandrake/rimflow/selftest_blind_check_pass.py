#!/usr/bin/env python3
"""Blind checks get one hunt; repair validation reads the original case. No game or model."""
import json
import shutil
import sys
import tempfile
from unittest.mock import patch
from types import SimpleNamespace

from selftest_report_cards import JB, MOD, _TMP, _loop_ref


def table():
    return {"bars": [
        {"id": "logic", "proves_at": "4-5", "decides": ["T_LOGIC"]},
        {"id": "live", "proves_at": "6", "decides": ["T_GUARD", "sc_live"],
         "offline_decides": ["T_GUARD"]}],
        "tests": {"T_LOGIC": {"stage": "4-5"}, "T_GUARD": {"stage": "4-5"},
                  "sc_live": {"stage": "6"}}}


def t_live_decided_guards_read_later_stage():
    got = JB.round_checks(table(), ["live"])
    assert got == {"live": {"judged_in_this_look": [], "a_later_card": ["T_GUARD", "sc_live"]}}, got
    # Lane 1 must return before any tree read, room build or model launch for game-only scope.
    with patch.object(JB, "_mod_source_entries", side_effect=AssertionError("live guard was hunted")):
        rows = JB.read_lane_one("unused", MOD, "a" * 40, table(), ["live"], {"live": "visible"},
                                "unused", None, _TMP)
        assert len(rows) == 1 and rows[0]["kind"] == "not_kernel" and rows[0]["bars"] == ["live"], rows
    # A deferred guard must not turn into an open exit demanding another hunt.
    root = tempfile.mkdtemp(dir=_TMP)
    scope = {"in": ["live"], "out": ["logic"], "previous": None, "could_not_look": []}
    receipt = {"reruns": [], "faults": [], "tests_edited": [], "planted_results": []}
    with patch("maturation.round_scope", return_value=scope):
        result = JB.verify_cycle_evidence(root, MOD, 1, "a" * 40, table(), rows, receipt)
    assert result["cycle"] == 1, result


def lane_one(repairs=()):
    seen = []

    def build(root, commit, mod, kind, room, scope, **kw):
        assert scope == ["logic"] and kw["bars"] == {"logic": "logic words"}, (scope, kw)
        return {"files": ["scope_bars.json"]}

    def judge(argv, room, env, prompt, runner, **kw):
        seen.append(prompt)
        return {"transcript": "fake", "result": json.dumps({"lane1_rows": [
            {"id": "logic_probe", "bars": ["logic"], "kind": "kernel", "verdict": "PASS"}]})}

    with patch.object(JB, "_mod_source_entries", return_value=[]), \
            patch("maturation._kernel_files", return_value=[]), patch.object(JB, "build_room", build), \
            patch.object(JB, "_judge_process", judge), patch.object(JB, "check_look_transcript_in_room", return_value=[]):
        rows = JB.read_lane_one(_TMP, MOD, "a" * 40, table(), ["logic", "live"],
                                {"logic": "logic words", "live": "live words"}, "opus", None, _TMP,
                                blind_repairs=repairs)
    assert len(rows) == 2 and rows[-1]["bars"] == ["live"], rows
    return seen[0]


def t_pure_logic_keeps_the_full_round():
    assert JB.round_checks(table(), ["logic"]) == {
        "logic": {"judged_in_this_look": ["T_LOGIC"], "a_later_card": []}}
    assert "Write and run small black-box probes" in lane_one()
    legacy = table()
    del legacy["tests"]["T_LOGIC"]["stage"]
    assert JB.round_checks(legacy, ["logic"])["logic"]["judged_in_this_look"] == ["T_LOGIC"]


def loop(validator, scope=("B1",)):
    room = tempfile.mkdtemp(dir=_TMP)
    clone = tempfile.mkdtemp(dir=_TMP)
    fixed = []
    original = _loop_ref("B1", "T_B1:original_case", "missing", observed="original planted fault stayed green")

    def fixer(**kw):
        fixed.append(kw)
        return {"commit": "b" * 40, "published_from": clone, "changed_files": ["Tests.cs"],
                "test_id": "selftest_original.py", "test_command": [sys.executable, "selftest_original.py", "--original"],
                "red_on_judged": True, "green_on_fix": True}

    def judge(packet, round_no, **kw):
        if round_no == 1:
            return {"verdict": "REFUSE", "refusals": [original]}
        return validator(packet, original)

    result = JB.run_judge_loop(_TMP, MOD, "blind_round", "a" * 40, list(scope), room, "judge.md",
                               {b: "works" for b in scope}, judge, mod_fixer_fn=fixer, fixer_clone=clone,
                               check_ids={"T_B1": "Tests.cs"})
    return result, fixed


def t_repaired_checks_validate_the_original_case():
    def validator(packet, original):
        repairs = packet.get("blind_repairs")
        assert repairs and repairs[0]["refusals"][0]["observed"] == original["observed"], repairs
        assert "smallest_fix" not in repairs[0]["refusals"][0], repairs
        assert repairs[0]["test_id"] == "selftest_original.py", repairs
        assert repairs[0].get("test_command") == [sys.executable, "selftest_original.py", "--original"], repairs
        return {"verdict": "PASS"}
    result, fixed = loop(validator)
    assert result["passed"] == ["B1"] and len(fixed) == 1, result
    prompt = lane_one([{"clauses": ["logic"], "refusals": [{"observed": "original_case_failed"}]}])
    assert "original_case_failed" in prompt and "Do not write new probes" in prompt, prompt


def t_failed_validation_does_not_start_another_hunt():
    result, fixed = loop(lambda packet, original: {"verdict": "REFUSE", "refusals": [original]})
    assert len(fixed) == 1 and "B1" in result["stopped"], (len(fixed), result)
    # One shared check cannot acquire a new hunt by naming another bar or its file.
    def shared(packet, original):
        ref = _loop_ref("B2", "Tests.cs", "missing", observed="same check on another bar")
        return {"verdict": "REFUSE", "passed": [{"clause": "B1"}], "refusals": [ref]}
    result, fixed = loop(shared, scope=("B1", "B2"))
    assert len(fixed) == 1 and result["passed"] == ["B1"] and "B2" in result["stopped"], result


def t_cycle_carries_repair_cases_to_the_fresh_look():
    repairs = [{"clauses": ["logic"], "refusals": [{"clause": "logic", "observed": "the original case"}],
                "test_id": "selftest_original.py"}]
    seen = []

    def remediation(root, mod, kind, commit, model, runner, inspect, **kw):
        return inspect(commit, None, _TMP, ["logic"], blind_repairs=repairs)

    def look(*args, **kw):
        seen.append(kw["look_options"]["blind_repairs"])
        return {"verdict": "PASS"}

    with patch.object(JB, "run_card_remediation", remediation), patch.object(JB, "look", look), \
            patch.object(JB, "card_launch_runner", return_value=SimpleNamespace(finalize_spend=lambda: None)), \
            patch("maturation.blind_facts", return_value={"owed": "cycle", "cycle": 1}), \
            patch.object(JB, "_git", return_value=b""), patch.object(JB, "read_sealed_verdicts", return_value=[]):
        JB.run_cycle(_TMP, MOD, "a" * 40, "unused", 1, None, None,
                     take=lambda name: (_TMP, None), publish=lambda *a: None)
    assert seen == [repairs], seen


def main():
    failures = 0
    try:
        for test in (t_live_decided_guards_read_later_stage, t_pure_logic_keeps_the_full_round,
                     t_repaired_checks_validate_the_original_case, t_failed_validation_does_not_start_another_hunt,
                     t_cycle_carries_repair_cases_to_the_fresh_look):
            try:
                test()
                print("PASS", test.__name__)
            except Exception as exc:
                failures += 1
                print("FAIL", test.__name__, type(exc).__name__, str(exc))
    finally:
        shutil.rmtree(_TMP, ignore_errors=True)
    print("%s: %d failed" % ("FAIL" if failures else "PASS", failures))
    return bool(failures)


if __name__ == "__main__":
    sys.exit(main())
