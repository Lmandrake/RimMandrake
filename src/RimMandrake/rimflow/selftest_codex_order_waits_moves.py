#!/usr/bin/env python3
"""Exercise check-first routing without sending a job or writing the live ledger."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ["RM_UNDER_SELFTEST"] = "1"

import codex_lane as CL

NOW = 1796285424
ITEM = "RIMMANDRAKE_REPAIR_WORKSHOP_CHECK_TEST_FIRST"
NO_SELFTEST = "path-has:result.md::measured"


def ticket(**changes):
    return dict({"state": "proposed", "provider": "codex", "needs": "offline",
                 "effect": NO_SELFTEST, "verdict": "fails", "title": "Repair the check",
                 "home": "pipeline:tools"}, **changes)


class CheckFirst(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.environ = patch.dict(os.environ, RM_LIST_DISPATCH_DIR=self.directory.name)
        self.environ.start()
        self.addCleanup(self.environ.stop)
        self.cfg = {"codex_lane": {"enabled": True, "whole_first": False}, "hosts": {}}
        self.state = {}
        self.sent = []
        self.returned = []
        self.provider_rc = 0

    def launch(self, iid, job):
        self.assertEqual(iid, ITEM)
        self.sent.append(json.loads((Path(job) / "job.json").read_text()))
        return 0, "started", "codex-unit"

    def change_order(self, iid, reason):
        self.returned.append((iid, reason))
        return self.provider_rc, "ledger unavailable" if self.provider_rc else ""

    def step(self, item, *, apply=True, share="OK", paused=None, runs=None):
        facts = {"items": {ITEM: item}, "runs": runs if runs is not None else {},
                 "paused": paused, "load": 1, "cores": 14}
        fx = {"codex_launch": self.launch, "codex_alive": lambda unit: True,
              "codex_advice": lambda: {"state": share}, "codex_notice": lambda: None,
              "codex_return_to_claude": self.change_order, "gemini_available": lambda: False}
        return CL.step(self.cfg, self.state, facts, NOW, fx, apply, (True, ""))

    def test_the_lane_sends_the_whole_item_with_a_check_first(self):
        for item in (ticket(), ticket(effect=None, verdict=None, shape_due=True)):
            with self.subTest(item=item):
                self.state.clear()
                self.sent.clear()
                facts, rows = self.step(item)
                self.assertEqual(rows[0]["decision"], "codex_sent", rows)
                self.assertNotIn(ITEM, facts["items"])
                [job] = self.sent
                self.assertTrue(job["whole"])
                self.assertEqual(job["effect"], item["effect"])
                prompt = CL.codex_prompt(job, "/clone", "/job").lower()
                self.assertIn("write", job["brief"].lower())
                self.assertIn("check first", prompt)
                self.assertIn("fail", prompt)
                self.assertIn("./publish", prompt)
                self.step(item)
                self.assertEqual(len(self.sent), 1)

    def test_the_lane_returns_incompatible_work_with_a_note(self):
        fresh = ticket(title="Fresh read of a fix: tool.py at abcdef1",
                       effect="cmd:python3 src/RimMandrake/rimflow/fresh_reader.py holds abcdef1 tool.py")
        mod = ticket(mod="Ignition", mod_work={"mod": "Ignition"}, home="mod:Ignition", verdict=None)
        for item in (ticket(needs="owner"), fresh, mod):
            with self.subTest(item=item):
                self.state.clear()
                self.returned.clear()
                _, dry = self.step(item, apply=False)
                self.assertEqual(dry[0]["decision"], "would_return_to_claude")
                self.assertFalse(self.returned)
                _, rows = self.step(item)
                self.assertEqual(rows[0]["decision"], "codex_returned_to_claude", rows)
                [(iid, reason)] = self.returned
                self.assertEqual(iid, ITEM)
                self.assertIn("Claude", reason)
                self.assertIn("fresh" if item is fresh else "check", reason)
                remaining, _ = self.step(dict(item, provider="claude"))
                self.assertIn(ITEM, remaining["items"])
                self.assertEqual(len(self.returned), 1)
        self.assertFalse(self.sent)

        self.state.clear()
        self.returned.clear()
        self.step(ticket())
        record = self.state["codex_lane"]["items"][ITEM]
        (Path(record["job"]) / "result.json").write_text(json.dumps({"state": "whole_returned", "why": "left open"}))
        _, rows = self.step(ticket())
        self.assertEqual(rows[0]["decision"], "codex_returned_to_claude", rows)
        self.assertEqual(len(self.sent), 1)

        self.state.clear()
        self.returned.clear()
        self.provider_rc = 2
        _, rows = self.step(ticket(needs="owner"))
        self.assertEqual(rows[0]["decision"], "codex_return_retry", rows)
        self.assertIn("ledger unavailable", rows[0]["why"])
        self.provider_rc = 0
        _, rows = self.step(ticket(needs="owner"))
        self.assertEqual(rows[0]["decision"], "codex_returned_to_claude", rows)
        self.assertEqual(len(self.returned), 2)

    def test_the_form_repair_respects_launch_gates(self):
        for item in (ticket(held="owner hold"), ticket(off="pipe off"), ticket(off_unreadable="blind"),
                     ticket(blocked=True), ticket(claimed="live lease"), ticket(verdict="holds"),
                     ticket(verdict="unmeasured"), ticket(provider=None), ticket(provider="gemini")):
            self.step(item)
        self.step(ticket(), paused="paused")
        self.step(ticket(), runs={ITEM: {"live": ["another unit"]}})
        self.step(ticket(), share="LINE")
        _, rows = self.step(ticket(waits_on=["OPEN_BLOCKER"]))
        self.assertEqual(rows[0]["decision"], "codex_parked", rows)
        self.assertIn("OPEN_BLOCKER", rows[0]["why"])
        _, rows = self.step(ticket(needs="owner", verdict="unmeasured", blocked=True,
                                   blocked_reason="interactive sudo requires its owner"))
        self.assertEqual(rows[0]["decision"], "codex_parked", rows)
        self.assertIn("interactive sudo", rows[0]["why"])
        self.assertFalse(self.sent)
        self.assertFalse(self.returned)

        review = ticket(title="Blind review of new pipeline machinery at abcdef1",
                        effect=CL.REVIEW_CHECK + "tool.py")
        with patch("new_machinery_review.is_review", return_value=True):
            self.step(review)
        [job] = self.sent
        self.assertEqual(job["kind"], "review")
        self.assertFalse(job["whole"])

        self.state.clear()
        self.step(ticket())
        job_dir = self.state["codex_lane"]["items"][ITEM]["job"]
        result = CL.work(job_dir, {
            "gate": lambda: 0,
            "hand_facts": lambda *_: {"items": {ITEM: ticket(provider="claude")}, "runs": {}},
            "clone": lambda *_: self.fail("pickup cloned a ticket now ordered to Claude"),
        })
        self.assertTrue(result.get("refused"), result)
        self.assertIn("ordered to claude", result["why"])


def run_case(method):
    result = unittest.TextTestRunner(verbosity=2).run(CheckFirst(method))
    assert result.wasSuccessful()


def t_the_lane_sends_the_whole_item_with_a_check_first():
    run_case("test_the_lane_sends_the_whole_item_with_a_check_first")


def t_the_lane_returns_incompatible_work_with_a_note():
    run_case("test_the_lane_returns_incompatible_work_with_a_note")


def t_the_form_repair_respects_launch_gates():
    run_case("test_the_form_repair_respects_launch_gates")


def main():
    t_the_lane_sends_the_whole_item_with_a_check_first()
    t_the_lane_returns_incompatible_work_with_a_note()
    t_the_form_repair_respects_launch_gates()


if __name__ == "__main__":
    main()
