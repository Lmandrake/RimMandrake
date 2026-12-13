"""Regression checks for the paired-portal art tools and deck-strip fault plants."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image, ImageDraw

import selftest_flowworks_deck_strips as strips

ART = Path(__file__).resolve().parent / "art_source"
sys.path.insert(0, str(ART / "PairedPortals"))
import check as portals
import conform


class PairedPortals(unittest.TestCase):
    def test_opening_rejects_flared_solid_post(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            im = Image.new("RGBA", (129, 1006))
            draw = ImageDraw.Draw(im)
            draw.rectangle((54, 50, 74, 1005), fill="white")
            draw.polygon(((54, 805), (74, 805), (103, 1005), (24, 1005)), fill="white")
            im.save(root / "scrapper.png")
            with patch.dict(portals.ASSETS, {"scrapper": portals.ASSETS["scrapper"]}, clear=True):
                self.assertEqual(portals.check(root, candidates=True), ["scrapper"])

    def test_conform_rejects_deep_saddle_before_saving(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "generation.json").write_text(json.dumps({"assets": {}}))
            for folder in ("before", "raw"):
                (root / folder).mkdir()
            im = Image.new("RGBA", (129, 1006))
            draw = ImageDraw.Draw(im)
            draw.rectangle((0, 0, 12, 1005), fill="white")
            draw.rectangle((116, 0, 128, 1005), fill="white")
            draw.rectangle((12, 101, 116, 110), fill="white")
            for folder in ("before", "raw"):
                im.save(root / folder / "scrapper.png")

            with patch.object(conform, "HERE", root), patch.dict(
                conform.ASSETS, {"scrapper": portals.ASSETS["scrapper"]}, clear=True
            ):
                with self.assertRaisesRegex(ValueError, r"scrapper.*cable seat"):
                    conform.main()
            self.assertFalse((root / "candidates" / "scrapper.png").exists())

    def test_canfail_detects_missing_geometry_failure(self):
        check = strips.check

        def drop_geometry_failure(*args, **kwargs):
            return [failure for failure in check(*args, **kwargs) if ": sagLow is " not in failure]

        with patch.object(sys, "argv", ["deck_strips", "--canfail"]):
            self.assertEqual(strips.main(), 0)
            with patch.object(strips, "check", drop_geometry_failure):
                self.assertEqual(strips.main(), 1)


if __name__ == "__main__":
    unittest.main()
