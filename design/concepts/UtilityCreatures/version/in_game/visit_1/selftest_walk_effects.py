#!/usr/bin/env python3
"""Check the walk stops before the valid stations if either refusal fails."""
import contextlib
import io
import json
import unittest
from unittest.mock import Mock, patch

import walk_effects as walk


class WalkEffectsTest(unittest.TestCase):
    def run_walk(self, *, feller="False", digger="False", active="False", remaining="0"):
        feller_kind, digger_kind = "RM_UtilityFeller", "RM_UtilityDigger"
        pawns = [
            {"kindDef": kind, "id": kind + str(nid), "x": 0, "z": 0}
            for nid, kind in ((1, feller_kind), (2, digger_kind))
        ]
        idle = {"gizmo": "True", "activeCmd": "False", "remCells": "0"}
        queued = dict(idle, activeCmd=active, remCells=remaining)
        validation = Mock(
            SPECIES=(feller_kind, digger_kind),
            READY=[],
            **{
                "_call.return_value": {"pawns": pawns},
                "_drag.side_effect": [
                    {"accepted": value} for value in (feller, digger, "True", "True")
                ],
                "_state.side_effect": [idle, idle, idle, queued, idle, idle],
                "_advance.return_value": 250,
            },
        )
        bridge = Mock()
        bridge.resolve_endpoint.return_value = ("localhost", 1, None)
        output = io.StringIO()
        with patch.object(walk, "V", validation), patch.object(walk, "rbc", bridge):
            with contextlib.redirect_stdout(output):
                code = walk.main()
        return code, json.loads(output.getvalue()), validation

    def test_bad_refusal_stops_before_valid_drags(self):
        for fault in (
            {"feller": "True"},
            {"digger": "True", "active": "True", "remaining": "2"},
            {"active": "True"},
            {"remaining": "2"},
        ):
            with self.subTest(fault=fault):
                code, evidence, validation = self.run_walk(**fault)
                self.assertNotEqual(code, 0)
                self.assertIn("after_refusals", evidence)
                self.assertEqual(validation._drag.call_count, 2)
                validation._ready.assert_not_called()
                validation._advance.assert_not_called()

    def test_clean_refusals_allow_valid_drags(self):
        code, evidence, validation = self.run_walk()
        self.assertEqual(code, 0)
        self.assertEqual(validation._drag.call_count, 4)
        self.assertEqual(len(evidence["steps"]), 1)


if __name__ == "__main__":
    unittest.main()
