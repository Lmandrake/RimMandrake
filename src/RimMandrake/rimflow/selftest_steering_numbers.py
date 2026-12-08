#!/usr/bin/env python3
"""The numeric-instruction check catches changed values and leaves unrelated prose alone."""
import os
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
