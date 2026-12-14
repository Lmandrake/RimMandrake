#!/usr/bin/env python3
"""Regression cases for the walk's switch masks, extension-cord art, and launch warning."""
import importlib.util
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

import stations_030 as stations

MOD = Path(__file__).resolve().parents[1]


def load(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class WalkArtAndLaunch(unittest.TestCase):
    def test_warning_requires_the_one_snapping_pole(self):
        class Bridge:
            def ap(self, command):
                return {}

            def call(self, tool, **kwargs):
                return {}

            def probe(self, command):
                return {}

        head = "Overhead wires from the ship to these anchors on the ground will snap at take-off\n"
        cases = [
            ("  - Power mast at (67, 60)\n  - Power mast at (84, 70)", "FAIL"),
            ("  - Power mast at (67, 70)\n  - Power mast at (84, 70)", "FAIL"),
            ("  - Power mast at (67, 70)", "PASS"),
        ]
        for body, expected in cases:
            with self.subTest(body=body), patch.object(stations, "launch_text", return_value=(head + body, {})), patch.object(stations, "row") as row:
                stations.read(Bridge(), "")
                row.assert_any_call("39_launch_names_ground_pole", expected, {"text": (head + body)[-500:]})

    def test_north_stub_extension_is_removed(self):
        masks = load(MOD / "art_source/switch_stub_masks_2026-11-16/make_switch_masks.py")
        rel = masks.LOOKS["Industrial"]
        on, off = (
            np.array(Image.open(Path(masks.TEX) / (rel + suffix + ".png")).convert("RGBA"))
            for suffix in ("", "_Off")
        )
        cuts = masks.cuts(on[:, :, 3])
        # Extend the north stub of the OFF art along its own axis.
        north = np.nonzero(off[:, 64, 3] > 20)[0][0]
        off[north - 3:north, 63:66] = off[north, 64]
        out = masks.masked(off, masks.E | masks.W, cuts, ref=on)
        self.assertFalse(out[north - 3:north, 63:66, 3].any())
        for name, region in (
            ("body", np.s_[60:68, 60:68]),
            ("west stub", np.s_[54:74, :cuts[masks.W] + 1]),
            ("east stub", np.s_[54:74, cuts[masks.E]:]),
        ):
            opaque = off[region][:, :, 3] > 20
            self.assertTrue(opaque.any(), f"fixture has no opaque {name} pixels")
            self.assertTrue((out[region][:, :, 3][opaque] > 20).all(), f"mask removes opaque {name} pixels")

    def test_green_junction_copied_into_blue_is_stale(self):
        recolor = load(MOD.parent / "Utils/mockups/messy_conduit/recolor_extcord_pieces.py")
        with tempfile.TemporaryDirectory() as tmp:
            ext = Path(tmp) / "ExtCord"
            shutil.copytree(recolor.EXT, ext)
            shutil.copyfile(ext / "Green/Junction_X.png", ext / "Blue/Junction_X.png")
            with patch.object(recolor, "EXT", str(ext)):
                self.assertEqual(recolor.main(["--check"]), 1)

    def test_modern_switch_has_no_dark_outer_cord_stubs(self):
        tex = MOD / "Textures/RimMandrake/GimmeSomeSlack/Styles/Modern"
        for name in ("PowerSwitch.png", "PowerSwitch_Off.png", "PowerSwitch_p5.png", "PowerSwitch_Off_p5.png"):
            im = np.array(Image.open(tex / name).convert("RGBA"))
            # Outside the white/grey cable glands (x < 19, x > 107 on horizontal; y < 20, y > 106 on vertical),
            # no opaque dark-grey cord tail pixels may remain to clash with coloured Modern cords.
            outer_h = np.concatenate([im[54:74, :19, 3], im[54:74, 108:, 3]], axis=1)
            outer_v = np.concatenate([im[:20, 54:74, 3], im[107:, 54:74, 3]], axis=0)
            self.assertFalse((outer_h > 20).any(), f"{name} still has horizontal dark cord stub outside gland")
            self.assertFalse((outer_v > 20).any(), f"{name} still has vertical dark cord stub outside gland")
            # Kept east/west cable glands themselves stay intact
            self.assertTrue((im[60:68, 22:32, 3] > 200).all(), f"{name} lost its west cable gland")
            self.assertTrue((im[60:68, 96:105, 3] > 200).all(), f"{name} lost its east cable gland")

    def test_scrapper_masts_have_no_dirt_disc_under_base(self):
        tex = MOD / "Textures/RimMandrake/GimmeSomeSlack/Aerial/Styles/Scrapper"
        specs = [
            # (filename, bottom_dirt_y, outer_left_x, outer_right_x, outer_y0, front_gap_box, collar_box)
            ("AerialMast.png", 503, 66, 190, 485, (499, 512, 115, 142), (470, 490, 115, 140)),
            ("AerialLampMast.png", 499, 74, 181, 480, (496, 512, 115, 140), (465, 485, 115, 138)),
        ]
        for name, bot_y, lx, rx, oy0, (gy0, gy1, gx0, gx1), (cy0, cy1, cx0, cx1) in specs:
            im = np.array(Image.open(tex / name).convert("RGBA"))
            self.assertFalse((im[bot_y:, :, 3] > 10).any(), f"{name} still has dirt disc below y={bot_y}")
            self.assertFalse((im[oy0:, :lx, 3] > 10).any(), f"{name} still has west dirt/pebble fringe x<{lx}")
            self.assertFalse((im[oy0:, rx:, 3] > 10).any(), f"{name} still has east dirt/pebble fringe x>={rx}")
            self.assertFalse((im[gy0:gy1, gx0:gx1, 3] > 10).any(), f"{name} still has front dirt below collar")
            self.assertTrue((im[cy0:cy1, cx0:cx1, 3] > 200).all(), f"{name} lost its iron collar base")


if __name__ == "__main__":
    unittest.main()
