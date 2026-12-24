#!/usr/bin/env python3
"""Exercise the live proof's lease verdict with bridge replies and no game."""
import contextlib
import io
import subprocess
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

    def test_a_call_that_wsl_lost_is_made_again_and_an_answered_one_never(self):
        def run_of(*replies):
            left = list(replies)
            return left, lambda *_a, **_k: subprocess.CompletedProcess([], *left.pop(0))
        lost = (1, "", "WSL (1 - ) ERROR: UtilAcceptVsock:281: accept4 failed 110")
        with patch.object(proof, "LOST_WAIT_S", 0, create=True):
            for replies, unused, want in (((lost, (0, '{"success": true}', "")), 0, {"success": True}),
                                          (((1, '{"success": false}', lost[2]), (0, '{"success": true}', "")), 1, {"success": False}),
                                          (((1, "", "bridge error"), (0, '{"success": true}', "")), 1, {"_error": "jawa/x rc 1: bridge error"})):
                left, run = run_of(*replies)
                with self.subTest(want=want), patch.object(proof.subprocess, "run", run):
                    self.assertEqual(proof.call("Steve1", "jawa/x"), want)
                    self.assertEqual(len(left), unused)


if __name__ == "__main__":
    unittest.main()
