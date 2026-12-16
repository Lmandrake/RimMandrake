#!/usr/bin/env python3
"""The numeric-instruction check catches changed values and leaves unrelated prose alone."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import steering_numbers as N


class SteeringNumbers(unittest.TestCase):
    def test_brief_numbers_have_one_home(self):
        for text in ("The user is away after 20 minutes; say AFK.",
                     "The user is away after thirty minutes; say AFK."):
            self.assertTrue(N.text_faults(text), text)
        for count in ("2", "second", "fourth", "17"):
            self.assertTrue(N.text_faults(f"Stop at the {count} `not_covered`."))
        self.assertTrue(N.config_faults("list_dispatch.json", {"kind_bundles": {"N_MECH": {"value": 81}}}, ()))
        self.assertFalse(N.config_faults("list_dispatch.json", {"kind_bundles": {"N_MECH": {"store_setting": "ticket_lane.kind_bundles.N_MECH"}}}, ()))
        self.assertTrue(N.text_faults("coverage.runs = 91", ("coverage.runs",)))
        self.assertTrue(N.text_faults("Read python3 src/RimMandrake/rimflow/control_settings.py settings coverage.runs"))
        self.assertTrue(N.source_faults("GEMINI_TRIES = 83", ("GEMINI_TRIES",)))
        self.assertTrue(N.source_faults('GEMINI_TRIES = S.setting("ticket_lane.gemini_tries")', ("GEMINI_TRIES",)))
        self.assertFalse(N.text_faults("Read ./pipe settings coverage.runs before the next launch."))

    def test_declaration_patterns_built_once_per_set(self):
        # Waste read 145: the publish check built 381 setting patterns again on each of 1,306 role lines.
        names = tuple(f"probe.setting_{i}" for i in range(10))
        text = "\n".join(["plain prose line"] * 49 + ["probe.setting_3 = 7"])
        real = N.re.escape
        calls = []
        with patch.object(N.re, "escape", side_effect=lambda v: calls.append(v) or real(v)):
            first = N.text_faults(text, names)
            second = N.text_faults(text, names)
        self.assertEqual(first, [(50, "probe.setting_3")])
        self.assertEqual(second, first)
        self.assertLessEqual(len(calls), len(names), len(calls))

    def test_check_tree_and_guiding_switch(self):
        self.assertFalse(N.CHECK_GUIDING_DOCUMENTS)
        with TemporaryDirectory(prefix="steering-check-") as tmp:
            root = Path(tmp)
            rim = root / "src/RimMandrake/rimflow"
            (rim / "roles").mkdir(parents=True)
            role = rim / "roles/sample.md"
            role.write_text("Read ./pipe settings slot_allocator.presence.afk_min.\n", encoding="utf-8")
            for rel in N.GUIDING_DOCUMENTS:
                p = root / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text("Guiding doc.\n", encoding="utf-8")
            (root / "CLAUDE.md").write_text("The user is away after 20 minutes; say AFK.\n", encoding="utf-8")
            for name in list(N.CONSTANTS) + ["report_cards.py"]:
                (rim / name).write_text("VALUE = 1\n", encoding="utf-8")
            for name in ("modledger.json", "list_dispatch.json", "dispatcher_schedule.json", "testing_policy.json"):
                (rim / name).write_text("{}\n", encoding="utf-8")

            self.assertEqual(N.check(root), [])
            guiding_faults = N.check(root, guiding=True)
            self.assertTrue(any("CLAUDE.md" in f for f in guiding_faults), guiding_faults)

            role.write_text("The user is away after 20 minutes; say AFK.\n", encoding="utf-8")
            self.assertTrue(any("sample.md" in f for f in N.check(root)))
            role.write_text("Read ./pipe settings slot_allocator.presence.afk_min.\n", encoding="utf-8")

            role.write_text("# Sample\nThe second not_covered verdict stops judging\n", encoding="utf-8")
            faults = N.check(root)
            self.assertTrue(any(fault.startswith("src/RimMandrake/rimflow/roles/sample.md:2:")
                                for fault in faults), faults)
            role.write_text("Read ./pipe settings coverage.not_covered before judging.\n", encoding="utf-8")
            self.assertEqual(N.check(root), [])

            (rim / "codex_lane.py").write_text("GEMINI_TRIES = 2\n", encoding="utf-8")
            self.assertTrue(any("codex_lane.py" in f and "GEMINI_TRIES" in f for f in N.check(root)))
            (rim / "codex_lane.py").write_text(
                'BRIEF = "You are a worker. The user is away after 20 minutes; say AFK."\n', encoding="utf-8")
            self.assertTrue(any("codex_lane.py" in f and "owner away duration" in f for f in N.check(root)))
            (rim / "codex_lane.py").write_text("VALUE = 1\n", encoding="utf-8")

            (rim / "modledger.json").write_text('{"holder_context_ceiling_tokens": 400000}\n', encoding="utf-8")
            self.assertTrue(any("modledger.json" in f for f in N.check(root)))
            (rim / "modledger.json").write_text("{}\n", encoding="utf-8")

            (rim / "list_dispatch.json").write_text('{"alarm_load_per_core": 2}\n', encoding="utf-8")
            self.assertTrue(any("list_dispatch.json" in f for f in N.check(root, configs=True)))
            self.assertEqual(N.check(root, configs=False), [])

    def test_technical_numbers_stay_versioned(self):
        self.assertFalse(N.text_faults("The lock retry waits 20 seconds. Schema version 3 has 4 fields."))
        self.assertFalse(N.text_faults("> Historical: the user was away after 20 minutes; AFK was the reading."))
        self.assertFalse(N.text_faults("Read ./pipe settings context.holder_max_tokens. A packet has 80 files."))

    def test_coverage_briefs_point_to_store(self):
        import coverage_judge as CJ

        with patch.object(CJ.CT, "concept_rel", return_value="design/concepts/Probe"):
            full = CJ.prompt(".", ".", round_no=1)
            delta = CJ.delta_prompt(".", ".", {
                "claims": [], "claimed_gaps": [], "changed": [], "carried": [], "ids": [],
            }, 2)
        for brief in (full, delta):
            self.assertIn("./pipe settings coverage.not_covered", brief)
            self.assertIn("./pipe settings coverage.row_reasks", brief)
            self.assertNotIn("The second not_covered verdict stops judging", brief)
            self.assertNotIn("control_settings.py settings coverage.", brief)

    def test_launchers_point_to_store(self):
        import detached_helper as DH
        import whole_jobs as WJ
        import role_launch as RL
        with patch.object(DH, "slim_line", return_value=""), patch.object(DH, "card_footer", return_value=""), \
                patch.object(DH, "item_history", return_value=""), patch.object(DH, "command_lines", return_value=""):
            self.assertIn("./pipe settings <setting-name>", DH.direct_message("work", "ITEM", "BENCH", "."))
            self.assertIn("./pipe settings <setting-name>", DH.brief_message("work", "ITEM", "BENCH", "."))
        packet = dict(item="ITEM", title="work", effect="cmd:test", brief="work", provider="codex")
        self.assertIn("./pipe settings <setting-name>", WJ.job_prompt(packet))
        with patch.object(RL, "inline_instructions", return_value=("", None)), \
                patch.object(RL, "_door_lines", return_value=[]):
            text = RL.prompt(dict(name="Tester", instructions="roles/test.md", seat="BENCH", clone="."),
                             "manual", "work", {}, None, None, None, "test-unit")
        self.assertIn("./pipe settings <setting-name>", text)


def t_store_change_reaches_next_call():
    from selftest_steering_judges import SteeringJudges
    from selftest_steering_context import SteeringContext
    from selftest_steering_rest import SteeringRest
    from selftest_steering_retries import SteeringRetries
    from selftest_steering_testq import SteeringTestq
    from selftest_steering_presence import SteeringPresence
    suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromTestCase(cls) for cls in (
        SteeringJudges, SteeringContext, SteeringRest, SteeringRetries, SteeringTestq, SteeringPresence))
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    assert result.wasSuccessful(), "store_change_reaches_next_call"


def t_brief_numbers_have_one_home():
    SteeringNumbers("test_brief_numbers_have_one_home").test_brief_numbers_have_one_home()
    SteeringNumbers("test_declaration_patterns_built_once_per_set").test_declaration_patterns_built_once_per_set()
    SteeringNumbers("test_check_tree_and_guiding_switch").test_check_tree_and_guiding_switch()
    SteeringNumbers("test_coverage_briefs_point_to_store").test_coverage_briefs_point_to_store()
    SteeringNumbers("test_launchers_point_to_store").test_launchers_point_to_store()
    # Production source JSON is checked by the standalone publish check; the unit controls above use fixtures.
    faults = N.check(os.environ.get("RM_STEERING_CHECK_ROOT", N.ROOT), configs=False)
    assert not faults, "brief_numbers_have_one_home: " + "\n".join(faults)


def t_technical_numbers_stay_versioned():
    SteeringNumbers("test_technical_numbers_stay_versioned").test_technical_numbers_stay_versioned()


def main():
    t_store_change_reaches_next_call()
    t_brief_numbers_have_one_home()
    t_technical_numbers_stay_versioned()
    print("PASS steering-number promises")


if __name__ == "__main__":
    main()
