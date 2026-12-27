#!/usr/bin/env python3
"""selftest_hose_art.py: one hose has one width, on the ground, on the drum and in every picture sheet.

Danger guarded: the user's fault of 2026-12-27, a sheet and a reel that drew the hose at widths of their own (0.17 and 0.065 cell)
while the game draws 0.18. No game, no network.
"""
import os
import runpy
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "PitPipes")]
import hose_game as hg  # noqa: E402
import wound  # noqa: E402

FACES = ("side", "north", "south")


def strip(rows):
    """A strand picture whose hose is white on the given rows and absent elsewhere."""
    t = np.zeros((64, 256, 4), np.float32)
    t[rows[0]:rows[1] + 1] = 255
    return t


class OneHose(unittest.TestCase):
    def test_the_laid_hose_is_drawn_at_the_games_own_width(self):
        for full, rows, want in ((False, (2, 60), .18), (True, (1, 62), .23)):
            with mock.patch.object(hg, "load", return_value=strip(rows)):
                q, _, _ = hg.ribbon([(x, 0) for x in np.linspace(0, 3, 200)], hg.load(""), hg.visible(full) / hg.rules()["PlumpBand" if full else "FlatBand"], 200)
            self.assertAlmostEqual(q[:, 300, 3].sum() / 255 / 200, want, delta=.006)

    def test_a_turn_on_the_drum_is_as_wide_as_the_laid_hose(self):
        t = strip((2, 60))
        span = np.linspace(0, 100, 4001)
        with mock.patch.object(hg, "load", return_value=t):
            q = wound.lay_turns("Scrapper", t, span, np.zeros_like(span), 1, 400, 50)
        self.assertAlmostEqual((q[:, 0] > 60).mean() * 100 / wound.PX, hg.visible(False), delta=.006)

    def test_a_missing_width_constant_is_named_and_never_guessed(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(d + "/Source/Hose")
            Path(d, "Source/Hose/HoseMath.cs").write_text("public const double FlatVisible = 0.18;", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "PlumpExtra"):
                hg.rules(d)

    def test_width_reads_both_operands_with_csharp_suffixes(self):
        source = Path(hg.MOD, "Source/Hose/HoseMath.cs").read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as d:
            path = Path(d, "Source/Hose/HoseMath.cs")
            path.parent.mkdir(parents=True)
            declaration = "FlatVisible = "
            before, found, after = source.partition(declaration)
            self.assertTrue(found)
            path.write_text(before + found + "0.18f / 2f," + after.split(",", 1)[1], encoding="utf-8")
            self.assertAlmostEqual(hg.visible(False, d), .09)

    def test_strand_command_creates_its_output_directory(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d, "fresh-output")
            script = str(HERE / "wound.py")
            with mock.patch.object(sys, "argv", [script, str(out), "--strand"]):
                runpy.run_path(script, run_name="__main__")
            with Image.open(out / "Strand_Flat.png") as image:
                self.assertEqual(image.size, (256, 64))

    def test_only_the_drum_of_a_reel_picture_changes(self):
        x0, y0, x1, y1 = wound.WIN
        for look in hg.LOOKS:
            for laid in (False, True):
                for face in FACES:
                    name = wound.picture(look, laid, face)
                    with self.subTest(look=look, name=name):
                        old = hg.load(os.path.join(hg.art_dir(look), name + ".png"))
                        new = hg.load(os.path.join(HERE, "pieces", "" if look == "Scrapper" else "Styles/" + look, name + ".png"))
                        self.assertEqual(new.shape, (256, 256, 4))
                        diff = np.abs(np.where(old[..., 3:] > 0, old, 0) - np.where(new[..., 3:] > 0, new, 0)).max(2) > 0
                        diff[y0:y1, x0:x1] = False
                        self.assertFalse(diff.any())
                        box = [Image.fromarray((a[..., 3] > 128).astype(np.uint8)).getbbox() for a in (old, new)]
                        self.assertEqual(*box)

    def test_the_wound_scrapper_hose_has_the_colour_of_the_laid_one(self):
        """Holds before and after the pictures are installed: the reel of 0.4.2 was wound with pale canvas (73 levels brighter)."""
        t = wound.strand("Scrapper")
        want = t[t[..., 3] > 200][:, :3].mean()
        x0, x1, y0, y1 = (int(v) for v in wound.STORED_SIDE["Scrapper"])
        a = hg.load(HERE / "pieces/Reel_PumpHookup.png")[y0 + 10:(y0 + y1) // 2, x0 + 4:x1 - 4, :3]
        self.assertLess(abs(a.mean() - want), 20)

    def test_a_sleeve_keeps_the_canvas_and_band_of_the_wrap_it_replaces(self):
        for look in hg.LOOKS:
            a = hg.load(os.path.join(HERE, "pieces", "" if look == "Scrapper" else "Styles/" + look, "Binding.png"))[..., 3] > 128
            self.assertEqual(a.shape, (40, 82))
            self.assertEqual(int(a.sum(0).max()), 38)
            self.assertFalse(a[:, :82 - wound.SLEEVE].any(), look + ": the sleeve covers hose that must stay in view")
            self.assertTrue(a[20, 82 - wound.SLEEVE + 2:81].all(), look + ": the hose's cut end would show through the sleeve")

    def test_the_sheet_of_pipe_joins_takes_its_hose_from_the_games_rules(self):
        class Drawn(Exception):
            """Ends the sheet at its hose: the rest of the sheet is not what this test decides."""

        def hose(s, look, path, full):
            self.assertIs(full, True)
            raise Drawn
        with tempfile.TemporaryDirectory() as d, mock.patch.object(sys, "argv", ["joins.py", "new", d + "/o.png"]), \
                mock.patch.object(hg.Scene, "hose", hose), self.assertRaises(Drawn):
            runpy.run_path(str(HERE.parent / "PitPipes/joins.py"))


if __name__ == "__main__":
    unittest.main()
