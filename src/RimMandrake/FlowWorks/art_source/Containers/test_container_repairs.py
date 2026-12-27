"""Offline regressions for cutting, painting, repainting and checking containers."""
import contextlib
import io
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

import cut
from selftest_containers import faults


class ContainerRepairs(unittest.TestCase):
    def test_cut_preserves_wide_bucket_and_empty_handle(self):
        full = np.zeros((cut.CELL, cut.CELL, 4))
        full[106:406, 76:436] = (.6, .6, .6, 1)
        empty = full.copy()
        empty[230:250, 436:466] = (.6, .6, .6, 1)
        dirty = empty.copy()
        full[140:180, 136:376, :3] = (1, 0, 1)
        dirty[290:320, 200:240, :3] = (1, 0, 1)
        states = dict(zip(cut.STATES, (full, empty, dirty)))
        cells = {("Modern", state): image for state, image in states.items()}
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with patch.object(cut, "HERE", root), patch.object(cut, "LOOKS", ["Modern"]), patch.object(cut, "cells", return_value=cells):
                cut.cut("bucket_wood")
            for state in cut.STATES:
                with self.subTest(state=state):
                    path = root / "pictures/Modern" / f"RM_Bucket_Wood_{state}.png"
                    with Image.open(path) as image:
                        left, top, right, bottom = image.getbbox()
                        self.assertGreater(min(left, top, cut.OUT - right, cut.OUT - bottom), 0)

    def test_paint_reports_helper_failure_to_caller(self):
        args = ["paint.py", "bottle_metal", "bucket_wood"]
        results = [subprocess.CompletedProcess([], code, "", "") for code in (1, 0)]
        with patch.object(sys, "argv", args), patch.object(subprocess, "run", side_effect=results) as helper:
            with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as exit_info:
                runpy.run_path(str(Path(__file__).with_name("paint.py")), run_name="__main__")
        self.assertNotEqual(exit_info.exception.code, 0)
        self.assertEqual(helper.call_count, 2)

    def test_repaint_refuses_column_without_a_replacement(self):
        args = ["repaint.py", "bottle_glass:0,2"]
        with patch.object(sys, "argv", args), patch.object(subprocess, "run") as helper:
            helper.return_value = subprocess.CompletedProcess([], 1, "", "")
            with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(SystemExit) as exit_info:
                    runpy.run_path(str(Path(__file__).with_name("repaint.py")), run_name="__main__")
        self.assertNotEqual(exit_info.exception.code, 0)
        helper.assert_not_called()

    def test_checker_reports_wrong_dimensions_and_other_state_faults(self):
        picture = np.zeros((cut.OUT, cut.OUT, 4))
        picture[32:-32, 32:-32, 3] = 1
        mask = np.zeros((cut.OUT, cut.OUT, 3))
        mask[..., 1] = 1
        dirty = mask.copy()
        dirty[80:88, 80:88] = (1, 0, 0)
        got = {"Full": (picture, mask[:128, :128]), "Empty": (picture, mask), "Dirty": (picture, dirty)}
        result = faults("bottle_metal", "Modern", got)
        self.assertTrue(any("Full is not 256 px" in fault for fault in result), result)
        self.assertTrue(any("dirt covers" in fault for fault in result), result)


if __name__ == "__main__":
    unittest.main()
