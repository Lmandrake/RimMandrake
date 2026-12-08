#!/usr/bin/env python3
"""Store changes alter judge decisions without a publish or a Python reload."""
from contextlib import ExitStack
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import control as C
import control_settings as S
import coverage_judge as CJ
import judge_beside as JB


class SteeringJudges(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="steering-judges-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.env = patch.dict(os.environ, RM_CONTROL_DB=str(self.root / "control.db"),
                              RM_UNDER_SELFTEST="1", RM_REFUSAL_DIR=str(self.root / "refusals"),
                              RM_OPS_WATCH_DIR=str(self.root / "ops"))
        self.env.start()
        self.addCleanup(self.env.stop)
        C.init(os.environ["RM_CONTROL_DB"])

    def set(self, name, value):
        S.set_values({name: value}, "selftest changes the judge decision")

    @staticmethod
    def rounds(n, *, verdict="not_covered", tokens=1, **kw):
        return {"coverage_rounds": [dict(judge="j%d" % i, at="2026-11-19T%02d:00:00Z" % i,
                                         verdict=verdict, tokens=tokens, **kw) for i in range(n)]}

    def test_coverage_not_covered(self):
        state = self.rounds(1)
        self.set("coverage.not_covered", 1)
        self.assertIn("not_covered", CJ.stop_reason(state))
        self.set("coverage.not_covered", 3)
        self.assertIsNone(CJ.stop_reason(state))

    def test_coverage_runs(self):
        state = self.rounds(1, verdict="malformed")
        self.set("coverage.runs", 1)
        self.assertIn("judge runs", CJ.stop_reason(state))
        self.set("coverage.runs", 3)
        self.assertIsNone(CJ.stop_reason(state))

    def test_judge_malformed_limit(self):
        import refusal_contract as RC
        state = self.rounds(1, verdict="malformed")
        self.set("judge.malformed_limit", 1)
        self.assertIn("malformed verdicts", CJ.stop_reason(state))
        self.set("judge.malformed_limit", 3)
        self.assertIsNone(CJ.stop_reason(state))
        bad = {"item": "ITEM_MALFORMED_STORE", "family": "code_review"}
        with patch.object(RC, "status", return_value="CALIBRATED"), \
                patch.object(RC, "alarm", side_effect=lambda *a, **kw: {"key": a[0], "why": a[1]}):
            self.set("judge.malformed_limit", 1)
            r1 = RC.submit(bad)
            self.assertEqual(len(r1["alarms"]), 1)
            self.set("judge.malformed_limit", 3)
            bad2 = {"item": "ITEM_MALFORMED_STORE_2", "family": "code_review"}
            self.assertEqual(RC.submit(bad2)["alarms"], [])
            self.assertEqual(RC.submit(bad2)["alarms"], [])
            self.assertEqual(len(RC.submit(bad2)["alarms"]), 1)

    def test_coverage_faults(self):
        state = self.rounds(1, verdict=None, error="failed call", error_kind="system")
        self.set("coverage.faults", 1)
        self.assertIn("system cause", CJ.stop_reason(state))
        self.set("coverage.faults", 3)
        self.assertIsNone(CJ.stop_reason(state))

    def test_coverage_spend_tokens(self):
        state = self.rounds(1, tokens=20)
        self.set("coverage.spend_tokens", 10)
        self.assertIn("spend", CJ.stop_reason(state))
        self.set("coverage.spend_tokens", 30)
        self.assertIsNone(CJ.stop_reason(state))

    def test_coverage_prompt_follows_configured_stops(self):
        import selftest_coverage_refusal_record as fixtures
        d = fixtures.concept(str(self.root))
        for limit in (4, 6):
            self.set("coverage.runs", limit)
            self.set("coverage.not_covered", limit)
            text = CJ.prompt(d, str(self.root), ids=["inv_throw", "leaf_wall"])
            self.assertIn("one full inspection", text)
            self.assertIn("Later looks check only the repairs", text)
            self.assertNotIn("after it judging stops", " ".join(text.split()))
            self.assertIn("./pipe settings coverage.not_covered", text)
            self.assertIsNone(CJ.stop_reason(self.rounds(limit - 1)))
            self.assertIn("not_covered", CJ.stop_reason(self.rounds(limit)))

    def test_coverage_row_reasks(self):
        import selftest_coverage_refusal_record as fixtures
        for limit in (0, 1):
            self.set("coverage.row_reasks", limit)
            root = self.root / ("rows-%d" % limit)
            calls = []
            d = fixtures.concept(str(root))
            answers = [fixtures.answer("not_covered", [fixtures.bad_gap()])] * (limit + 2)
            with patch.object(CJ, "delta_plan", return_value=None), \
                    patch.object(CJ.CT, "coverage_problem", return_value="no coverage signature"), \
                    patch.object(CJ.CT, "sign", return_value=[]), \
                    patch.object(CJ.DS, "exam_errors", return_value=[]), \
                    patch.object(CJ.DS, "owner_away", return_value=(False, "selftest attended")), \
                    patch.object(CJ.RC, "status", return_value="CALIBRATED"):
                rec, _msg = CJ.run(d, str(root), fixtures.script(answers, calls))
            self.assertEqual(len(rec.get("rows_reasked") or []), limit)
            self.assertEqual(len(calls), limit + 1)

    def run_look(self, runner):
        stack = ExitStack()
        self.addCleanup(stack.close)
        manifest = {"files": [], "room": str(self.root)}
        stack.enter_context(patch.object(JB, "build_room", return_value=manifest))
        stack.enter_context(patch.object(JB, "build_packet", return_value={}))
        stack.enter_context(patch.object(JB, "look_given", return_value={}))
        stack.enter_context(patch.object(JB, "normalize_and_classify_verdict", side_effect=lambda v, **kw: (v, [])))
        stack.enter_context(patch.object(JB, "expand_folder_evidence", return_value=[]))
        stack.enter_context(patch.object(JB, "validate_verdict", return_value=[]))
        stack.enter_context(patch.object(JB, "seal_verdict", side_effect=lambda root, mod, rec, **kw: rec))
        return JB.run_look(str(self.root), {"mod": "Foo", "kind": "code_fix", "sha": "a" * 40},
                           str(self.root), ["B1"], "roles/code_review.md", {"B1": "works"}, runner)

    def test_judge_fault_retakes(self):
        for limit in (0, 2):
            self.set("judge.fault_retakes", limit)
            calls = []
            out = self.run_look(lambda **kw: (calls.append(kw) or {"blindness_refused": "broken preparation"}))
            self.assertTrue(out["void"])
            self.assertEqual(len(calls), limit + 1)
            self.assertEqual(out["attempts"], limit + 1)

    def test_judge_room_repairs(self):
        for limit in (0, 2):
            self.set("judge.room_repairs", limit)
            calls = []
            answer = {"verdict_obj": {"verdict": "COULD NOT LOOK", "could_not_look": [{"why": "missing file"}]}}
            with patch.object(JB, "repair_room", return_value={"added": ["Kernel.cs"]}):
                out = self.run_look(lambda **kw: (calls.append(kw) or answer))
            self.assertEqual(len(calls), limit + 1)
            self.assertEqual(len(out["repaired_room_files"]), limit)

    def test_judge_bar_refusals(self):
        refusal = {"clause": "B1", "observed": "returns wrong number on input", "criterion_verdict": "sound",
                   "key": {"line_item": "B1", "target_id": "case", "fault_class": "wrong value"}}
        for limit in (1, 4):
            self.set("judge.bar_refusals", limit)
            neutral = []
            out = JB.run_judge_loop(str(self.root), "Foo", "blind_round", "a" * 40, ["B1"], str(self.root),
                                    "roles/code_review.md", {"B1": "works"},
                                    lambda **kw: {"verdict": "REFUSE", "actor": "judge", "writer": "JUDGE.J1",
                                                  "refusals": [refusal]},
                                    neutral_fixer_fn=lambda *a: (neutral.append(a) or {"criterion_verdict": "flawed"}),
                                    prior_bar_refusals={"B1": limit - 1})
            self.assertEqual(len(neutral), 1)
            self.assertEqual(len(out["alarms"]), 1)
        self.set("judge.bar_refusals", 4)
        neutral = []
        verdicts = iter([
            {"verdict": "REFUSE", "actor": "judge", "writer": "JUDGE.J1", "refusals": [refusal]},
            {"verdict": "PASS", "actor": "judge", "writer": "JUDGE.J2"},
        ])
        fixer = str(self.root / "fixer")
        out = JB.run_judge_loop(str(self.root), "Foo", "blind_round", "a" * 40, ["B1"], str(self.root / "room"),
                                "roles/code_review.md", {"B1": "works"},
                                lambda **kw: next(verdicts),
                                mod_fixer_fn=lambda *a, **kw: {
                                    "published_from": fixer, "commit": "b" * 40,
                                    "red_on_judged": True, "green_on_fix": True, "files": [],
                                },
                                neutral_fixer_fn=lambda *a: (neutral.append(a) or {"criterion_verdict": "flawed"}),
                                fixer_clone=fixer,
                                prior_bar_refusals={"B1": 2})
        self.assertEqual(neutral, [])
        self.assertEqual(out["alarms"], [])

    def test_judge_fixer_context_tokens(self):
        self.set("judge.fixer_context_tokens", 10)
        self.assertTrue(JB.needs_fresh_fixer(20))
        self.set("judge.fixer_context_tokens", 30)
        self.assertFalse(JB.needs_fresh_fixer(20))

    def test_judge_dead_forks(self):
        for limit in (0, 2):
            self.set("judge.dead_forks", limit)
            calls = []
            out = JB.run_judge_loop(str(self.root), "Foo", "blind_round", "a" * 40, ["B1"], str(self.root),
                                    "roles/code_review.md", {"B1": "works"},
                                    lambda **kw: (calls.append(kw) or {"dead": True, "why": "process died"}))
            self.assertEqual(len(calls), limit + 1)
            self.assertEqual(out["rounds"], 0)
            self.assertTrue(out["needs_conductor"])


if __name__ == "__main__":
    unittest.main()
