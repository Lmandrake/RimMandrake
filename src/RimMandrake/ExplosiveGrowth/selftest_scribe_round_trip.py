"""Exercise the live save comparison offline, including a charge pass during reload."""
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from unittest.mock import Mock, patch

import validation as V
from modcheck import TestContext


class ScribeRoundTrip(unittest.TestCase):
    def verdict(self, tick_a, tick_b, charging=2, xml_changed=False):
        before = dict(soaked=29, suppressed=21, charging=1, ruptures=0, ashRestarts=0)
        reports = [{"head": before}, {"head": dict(before, charging=charging)}]
        nodes = [(ET.Element("li", state="a"), tick_a),
                 (ET.Element("li", state="b" if xml_changed else "a"), tick_b)]
        counts = dict(soakUntil=(29, 29), suppressedUntil=(21, 21), charges=(1, 1))
        after_counts = dict(counts, charges=(charging, charging)) if xml_changed else counts
        ctx = TestContext(Mock(), anchor=(100, 100))
        broker = Mock()
        broker.QuietSite.return_value.problems = []
        broker.QuietSite.return_value.modals.return_value = {"handled": []}
        with tempfile.TemporaryDirectory() as saves:
            core = Mock(SAVES=saves)
            core._wait_playing.return_value = (True, {})
            with patch.dict(sys.modules, validation_core=core, helpers=Mock(), quiet_site=broker), \
                    patch.object(V, "_prep"), patch.object(V, "_arm_charge"), patch.object(V, "_act"), \
                    patch.object(V, "_report", side_effect=reports), patch.object(V, "_save_now"), \
                    patch.object(V, "_scribe_node", side_effect=nodes), \
                    patch.object(V, "_scribe_counts", side_effect=[counts, after_counts]):
                V.scribe_round_trip.__wrapped__(ctx)
        return ctx.components[-1].verdict

    def test_report_change_requires_comparable_ticks(self):
        self.assertEqual(self.verdict(3999, 4000, xml_changed=True), "UNMEASURED")
        for ticks in ((3999, 4000), (None, 4000), (3999, None), (None, None)):
            with self.subTest(ticks=ticks):
                self.assertEqual(self.verdict(*ticks), "UNMEASURED")
        self.assertEqual(self.verdict(4000, 4000), "FAIL")

    def test_xml_change_and_identity(self):
        self.assertEqual(self.verdict(3999, 4000, charging=1, xml_changed=True), "UNMEASURED")
        self.assertEqual(self.verdict(4000, 4000, charging=1, xml_changed=True), "FAIL")
        self.assertEqual(self.verdict(3999, 4000, charging=1), "PASS")


if __name__ == "__main__":
    unittest.main()
