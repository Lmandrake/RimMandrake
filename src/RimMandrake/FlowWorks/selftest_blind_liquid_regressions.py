#!/usr/bin/env python3
"""Check Verse-bound fill, monitor and save wiring in the shipping source."""

import re
import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parent / "Source"
HOSE = SOURCE / "Hose" / "CompHoseReel.cs"


def source(path):
    return re.sub(r"//[^\n]*", "", (SOURCE / path).read_text())


def method(text, signature):
    start = text.index("{", text.index(signature))
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[start + 1:i]
    raise AssertionError(signature)


class LiquidRegressions(unittest.TestCase):
    def test_fill_room_and_plan_use_tank_acceptance(self):
        net = source("Machinery/RM_LiquidNet.cs")
        self.assertIn(" FillCandidates(", net)
        fill = method(net, " FillCandidates(")
        self.assertRegex(fill, r"CanAccept\(liquid, 1\)")
        for name in (" FillPlan(", " Room("):
            self.assertIn("FillCandidates(origin, liquid, except)", method(net, name))

    def test_panel_uses_committed_pump_flow_by_liquid(self):
        pump = source("LiquidTypes/Building_LiquidPump.cs")
        monitor = source("Machinery/RM_NetworkMonitor.cs")
        stamp = method(pump, "void Stamp(")
        self.assertIn("flowByLiquid[liquid.defName]", stamp)
        self.assertIn("Stamp(take, l)", method(pump, "private string TryDraw("))
        self.assertIn("Stamp(units, poured)", method(pump, "private string TryPour("))
        panel = method(monitor, " BuildModelFor(")
        self.assertIn("pump.RecentFlowByLiquid", panel)
        self.assertIn("model.InFlowByLiquid", panel)
        self.assertIn("model.OutFlowByLiquid", panel)

    def test_hose_choice_scribed_and_consumed(self):
        def check(hose):
            self.assertIn('Scribe_Defs.Look(ref chosenLiquid, "rmOutflowLiquid")',
                          method(hose, "void PostExposeData("))
            self.assertIn("picked => chosenLiquid = picked", method(hose, " CompGetGizmosExtra("))
            net = source("Machinery/RM_LiquidNet.cs")
            self.assertIn("reel.chosenLiquid?.defName, liquid?.defName", net)

        hose = source(HOSE)
        check(hose)
        with self.assertRaises(AssertionError):
            check(hose.replace('Scribe_Defs.Look(ref chosenLiquid, "rmOutflowLiquid");', ''))


if __name__ == "__main__":
    unittest.main()
