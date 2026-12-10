#!/usr/bin/env python3
"""Test how the tip check reopens an ejected item's ticket."""
import os
import subprocess
import unittest
from unittest import mock

import tip_eject as TE


class ReopenTest(unittest.TestCase):
    def test_live_refusal_prevents_note(self):
        def run(argv, **kwargs):
            if argv[2] == "live":
                return subprocess.CompletedProcess(argv, 1, "", "fixture: live refused")
            return subprocess.CompletedProcess(argv, 0, "noted", "")

        say = mock.Mock()
        with mock.patch.dict(os.environ, {"RM_UNDER_SELFTEST": ""}), \
                mock.patch.object(TE.P, "holds_the_door", return_value=True), \
                mock.patch.object(TE.P, "kept_root", return_value="/fixture"), \
                mock.patch.object(TE.subprocess, "run", side_effect=run) as cli:
            why = TE.reopen("/fixture", "RIMMANDRAKE_FIX_THE_BREAK", "done", "fixture red", say=say)

        self.assertEqual([call.args[0][2] for call in cli.call_args_list], ["live"])
        self.assertIn("live refused", why or "")
        say.assert_not_called()


if __name__ == "__main__":
    unittest.main()
