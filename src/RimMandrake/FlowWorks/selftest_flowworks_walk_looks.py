#!/usr/bin/env python3
"""Regression checks for the offline walk pick sheet and its fountain art."""
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np
from PIL import Image

ART = Path(__file__).resolve().parent / "art_source"
sys.path.insert(0, str(ART / "WalkLooks_20261212"))
import fountain_options as fountain
import jet
import scene_options as scene
import sheet


class WalkLooksChecks(unittest.TestCase):
    def test_ripple_fill_samples_only_source_water(self):
        lum = np.ones((16, 1))
        source = np.zeros_like(lum, dtype=bool)
        source[[12, 15], 0] = True
        lum[[12, 15], 0] = [0.25, 0.5]
        hole = np.zeros_like(source)
        hole[10, 0] = True
        self.assertEqual(jet._ripple_fill(lum, hole, source)[10, 0], 0.5)

    def test_tar_proposal_shows_footprint_in_each_orientation(self):
        # A visible neutral picture is required to measure its foot; a fully transparent
        # mock has no art bounds. Inspect the yellow footprint independently of board spacing.
        art = Image.new("RGBA", (320, 320), (80, 80, 80, 255))
        with patch.object(scene, "ground", side_effect=lambda w, h: Image.new("RGBA", (w, h))), \
                patch.object(scene, "machine", return_value=art), patch.object(scene, "load", return_value=art), \
                patch.object(scene, "board", side_effect=lambda items: items[0][1]), \
                patch.object(scene, "stack", side_effect=lambda rows: rows):
            rows = scene.tar()
        proposals = rows[1::2]
        self.assertEqual(len(proposals), 3)
        for proposed in proposals:
            pixels = np.asarray(proposed).astype(int)
            marks = (pixels[..., 0] > pixels[..., 1]+6) & (pixels[..., 1] > pixels[..., 2]+14)
            occupied = np.flatnonzero(marks.any(axis=0))
            groups = np.split(occupied, np.flatnonzero(np.diff(occupied)>1)+1)
            self.assertEqual(len(groups), 4)
            for i, columns in enumerate(groups):
                with self.subTest(facing=i):
                    ys, _ = np.nonzero(marks[:, columns[0]:columns[-1]+1])
                    expected = (320, 160) if i % 2 == 0 else (160, 320)
                    self.assertEqual((len(columns), int(ys.max()-ys.min()+1)), expected)

    def test_double_supply_crest_fits_at_every_phase(self):
        look = fountain.Look.__new__(fountain.Look)
        look.key = "A"
        look.pool = Mock()
        art = Image.new("RGBA", (40, 120), (255, 255, 255, 255))
        look.el = dict.fromkeys(("fall", "column", "spill", "splash"), art)
        dry = Image.new("RGBA", (256, 384))
        with patch.object(fountain.Image, "open", return_value=dry):
            for t in (0.125, 0.375):
                with self.subTest(t=t):
                    frame = look.frame("A", 2.0, t)
                    self.assertGreater(frame.height, 384 * fountain.S)
                    center = np.asarray(frame)[:, 128 * fountain.S]
                    drawn = np.flatnonzero(np.any(center != fountain.GROUND, axis=1))
                    self.assertGreater(drawn.size, 0)
                    self.assertGreater(drawn[0], 0)
            self.assertEqual(look.frame("A", 1.0, 0).size, (768, 1152))

    def test_pick_sheet_names_the_actual_supply(self):
        self.assertIn("At 45% supply", sheet.page())
        self.assertNotIn("At half supply", sheet.page())


if __name__ == "__main__":
    unittest.main()
