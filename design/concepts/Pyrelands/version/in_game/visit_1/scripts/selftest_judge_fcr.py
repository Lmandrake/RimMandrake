#!/usr/bin/env python3
"""Check the blind judge prompt without sending captures to a model."""
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


class JudgePromptTest(unittest.TestCase):
    def test_day_end_sequence_does_not_claim_the_front_reached_the_edge(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            script = root / "design/concepts/Pyrelands/version/in_game/visit_1/scripts/judge_fcr.py"
            script.parent.mkdir(parents=True)
            shutil.copyfile(Path(__file__).with_name("judge_fcr.py"), script)
            # A full day can end with the front still inside the map.
            captures = [f"fcr_h{hour:02}.png" for hour in (1, 2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 22, 24)]
            for capture in captures:
                (root / capture).write_bytes(b"unused by the stub judge")

            with patch.object(sys, "argv", [str(script), "day_end", tmp, *captures]), patch(
                "subprocess.run", return_value=subprocess.CompletedProcess([], 0, "", "")
            ) as consult:
                runpy.run_path(str(script), run_name="__main__")

            command = consult.call_args.args[0]
            context = command[-1].split("Judge only what you see.", 1)[0]
            self.assertEqual(
                context,
                "Images 1 to 13 in order. These captures come from one RimWorld map, in chronological order. ",
            )


if __name__ == "__main__":
    unittest.main()
