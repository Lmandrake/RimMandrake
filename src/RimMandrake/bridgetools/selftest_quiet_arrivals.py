#!/usr/bin/env python3
"""Exercise the live proof's lease verdict with bridge replies and no game."""
import contextlib
import io
import unittest
from unittest.mock import patch

import prove_quiet_arrivals as proof


class LeaseVerdict(unittest.TestCase):
    def test_only_the_requested_lease_passes(self):
        for seconds, expected in ((30 * 60, 1), (239 * 60, 0), (240 * 60, 0), (480 * 60, 1)):
            with self.subTest(seconds=seconds):
                armed = False

                def reply(game, tool, **args):
                    nonlocal armed
                    if tool == "rimworld/get_ui_state":
                        return {"programState": "Playing"}
                    if tool == "jawa/calm_profile":
                        action = args["action"]
                        if action == "arm":
                            armed = True
                            return {"success": True, "secondsLeft": seconds}
                        if action == "leave":
                            armed = False
                            return {"success": True}
                        return {"breaches": {"rows": [
                            {"kind": "incident_held", "what": name + " held"} for name in proof.ARRIVALS
                        ]}}
                    self.assertEqual(tool, "jawa/fire_incident")
                    fired = not armed or args["incidentDef"] == proof.THREAT
                    return {"canFireNow": True, "fired": fired}

                output = io.StringIO()
                with patch.object(proof, "call", reply), contextlib.redirect_stdout(output):
                    result = proof.main([])
                self.assertEqual(result, expected, output.getvalue())


if __name__ == "__main__":
    unittest.main()
