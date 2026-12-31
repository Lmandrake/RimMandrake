#!/usr/bin/env python3
"""selftest_hair_under_hats.py: big hair is pressed under every hat and helmet, ours and the game's.

    python3 src/RimMandrake/Utils/clothes/selftest_hair_under_hats.py     exit 0 = clean

The owner, Dec 30 2026: "Large hairstyles need a way to get "pressed under" hats and helmets, it's the only way they can really be worn as shown in the engineer's cap."
Runs the program of the game itself (PaintedClothes/Source/RM_HairPress.cs, by hair_under_hats.py) on every painted hat and helmet with three hairstyles painted here
(a round cloud, long hair, a crop) and, where they are on this machine, with those of the mod Faces and of the game. It measures the pictures with its own eyes, not with
the numbers of the program: where hair stands beside or above a shell, how close it hangs below it, what is left of it."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hair_under_hats as H                                    # noqa: E402

M, VIEWS = 256, H.VIEWS
X = np.abs(np.arange(512) - M + .5)


def painted(folder):
    """Three hairstyles as big as they come, on the canvas of a head."""
    out = {}
    for name in ("cloud", "long", "crop"):
        for v in VIEWS:
            im = Image.new("RGBA", (512, 512)); d = ImageDraw.Draw(im); hair, face = (200, 200, 200, 255), (0, 0, 0, 0); at = 12 if v == "east" else 0
            if name == "cloud": d.ellipse((96 - at, 80, 416 - at, 340), fill=hair)
            if name == "long": d.ellipse((126 - at, 120, 386 - at, 330), fill=hair); d.polygon([(130 - at, 230), (110 - at, 440), ((230 if v == "east" else 402), 440), ((250 if v == "east" else 382), 230)], fill=hair)
            if name == "crop": d.ellipse((158, 146, 354, 320), fill=hair)
            if v == "south": d.rounded_rectangle((180, 205, 332, 512), 40, fill=face)
            if v == "east": d.rounded_rectangle((262, 215, 512, 512), 40, fill=face)
            if name == "crop": d.rectangle((0, 250, 512, 512), fill=face)
            im.save(Path(folder) / f"{name}_{v}.png")
        out[name] = str(Path(folder) / name)
    return out


def alpha(f): return np.asarray(Image.open(f).convert("RGBA").resize((512, 512), Image.LANCZOS))[..., 3] > 128


def grown(on, by):
    from scipy import ndimage
    return ndimage.binary_dilation(on, iterations=by)


HEAD = {v: grown(alpha(H.HERE / f"people/man_bald_{v}.png"), 9) for v in VIEWS}           # hair may lie on the skull


def outside(hair, hat, v):
    """Points of hair in plain sight beside or above the shell: in a row of the shell or over it, not on the skull and not below a brim."""
    rows = np.flatnonzero(hat[:, 256 - 60:256 + 60].sum(1) > 60); show = hair & ~hat & ~HEAD[v] & ~np.maximum.accumulate(hat, 0); rim = rows[-1]
    side = np.zeros(512, bool); cover = [hat[:, 160:188].mean(1) >= .5, hat[:, 324:352].mean(1) >= .5]; n = 0
    for s, on in enumerate(cover):
        half = np.arange(512) < M if s == 0 else np.arange(512) >= M
        last = np.flatnonzero(on)[-1] if on.any() else rows[0]; n += int((show & half)[:min(last, rim) + 1].sum())
    return n


class HairUnderHats(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(); cls.hairs = painted(cls.tmp.name); real = H.hairs()
        cls.hairs |= {n: b for n, b in real.items() if n in ("Long", "Loose", "Cloud", "Braid", "Tail", "Bun", "Locs", "game Afro", "game Princess", "game Curly")}
        cls.hats = H.hats(); cls.jobs = [(p, n, v) for p in cls.hats for n in cls.hairs for v in VIEWS]
        made = H.pressed([(cls.hairs[n], [cls.hats[p][0][v]], v, cls.hats[p][1]) for p, n, v in cls.jobs]); cls.made = dict(zip(cls.jobs, [None if im is None else im[..., 3] > 128 for im in made]))
        cls.shell = {(p, v): alpha(cls.hats[p][0][v]) for p in cls.hats for v in VIEWS}

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def test_nothing_stands_beside_or_above_a_shell(self):
        self.assertGreater(len(self.hats), 70); wrong = {}
        for (p, n, v), hair in self.made.items():
            if hair is not None and (out := outside(hair, self.shell[p, v], v)) > 160: wrong[p.split("/")[-2] + "/" + p.split("/")[-1], n, v] = out
        self.assertEqual(wrong, {}, "\n".join(f"{k}: {n}" for k, n in wrong.items()))

    def test_the_measure_sees_hair_that_nobody_pressed(self):
        hat = next(p for p in self.hats if "RebelEngineer" in p); self.assertGreater(outside(alpha(self.hairs["cloud"] + "_south.png"), self.shell[hat, "south"], "south"), 3000)

    def test_below_the_rim_it_hangs_close(self):
        """No farther from the middle than 112 of 256, the width of a shell; the cloud reached 160 and the long hair 146."""
        for (p, n, v), hair in self.made.items():
            if hair is None: continue
            hang = hair & ~self.shell[p, v]; far = X[hang[300:].sum(0) > 6]; self.assertLess(far.max(initial=0), 113, (p, n, v))

    def test_long_hair_keeps_its_length_and_covers_the_skull_from_behind(self):
        for part in "CowboyHat", "BowlerHat", "Republic/officer/hat", "SimpleHelmet":
            p = next(p for p in self.hats if part in p)
            for v in VIEWS: hair = self.made[p, "long", v]; self.assertGreater(np.flatnonzero(hair.any(1))[-1], 425, (p, v))
            bald = alpha(H.HERE / "people/man_bald_north.png") & ~self.shell[p, "north"] & ~self.made[p, "long", "north"]; self.assertLess(bald[:330].sum(), 500, p)

    def test_a_closed_helmet_lets_only_long_hair_out_at_the_nape(self):
        closed = [p for p, (_, c) in self.hats.items() if c]; self.assertGreater(len(closed), 15); nape = 0
        for p in closed:
            for n in ("cloud", "long", "crop"):
                made = [self.made[p, n, v] for v in VIEWS]
                for v, m in zip(VIEWS, made): self.assertIsNotNone(m, (p, n, v))
                self.assertEqual(made[0].sum(), 0, (p, n, "front")); self.assertEqual(made[1][:, 256:].sum(), 0, (p, n, "before the neck"))
                if n != "long": self.assertLess((made[2] & ~self.shell[p, "north"] & ~HEAD["north"]).sum() + (made[1] & ~self.shell[p, "east"] & ~HEAD["east"]).sum(), 200, (p, n))
            nape += (self.made[p, "long", "north"] & ~self.shell[p, "north"]).sum() > 1500
        self.assertGreater(nape, 12)

    def test_no_closed_helmet_makes_a_person_bald(self):
        """Seen Dec 30 2026 in the running game: under the recon helmet, whose shell ends above the nape, the back of the skull of a woman with a cloud of hair was bare skin."""
        shown = 0
        for p in (p for p, (_, c) in self.hats.items() if c):
            for v, back in ("north", slice(None)), ("east", slice(0, 225)):
                free = alpha(H.HERE / f"people/man_bald_{v}.png")[:300, back] & ~self.shell[p, v][:300, back]; shown += free.sum()
                self.assertLess((free & ~self.made[p, "cloud", v][:300, back]).sum(), 350, (p, v))
        self.assertGreater(shown, 2000)

    def test_a_short_crop_leaves_nothing_under_a_deep_hat(self):
        for part in "Tuque", "jawa/hood", "SimpleHelmet", "Republic/trooper/Helmet":
            p = next(p for p in self.hats if part in p); self.assertLess((self.made[p, "crop", "north"] & ~self.shell[p, "north"]).sum(), 60, p)

    def test_headgear_that_leaves_the_crown_bare_presses_nothing(self):
        p = next(p for p in self.hats if "SliceCapA" in p); self.assertTrue(all(self.made[p, "cloud", v] is None for v in VIEWS))

    def test_a_head_of_another_shape_keeps_its_hair_at_the_edge_of_the_shell(self):
        """The Rakatan: a cone. With the measures of a round skull black hair stood beside their war helm, and under the breather it lay in the middle of the cheek."""
        gear = H.hats(own=True); hairs = {f.stem[:-6]: str(f)[:-10] for f in sorted((H.SRC / "RimStarWars/StarWarsRaces/Textures/RimMandrakeSW/Hair").glob("*_south.png"))}
        if not gear: self.skipTest("no headgear is made for one head only")
        self.assertGreater(len(gear), 3); self.assertGreater(len(hairs), 2); jobs = [(p, n, v) for p in gear for n in hairs for v in VIEWS]
        made = dict(zip(jobs, H.pressed([(hairs[n], [gear[p][0][v]], v, 2 + gear[p][1]) for p, n, v in jobs]))); hung = 0
        for (p, n, v), im in made.items():
            self.assertIsNotNone(im, (p, n, v)); hair, hat = im[..., 3] > 128, alpha(gear[p][0][v]); low = np.maximum.accumulate(hat, 0)
            crown = np.flatnonzero(hat[:, 226:286].any(1))[0]; self.assertEqual(hair[:max(0, crown - 2)].sum(), 0, (p, n, v, "over the top"))
            if gear[p][1]: self.assertLess((hair & ~low).sum(), 60, (p, n, v)); continue
            if v == "south": self.assertEqual(hair.sum(), 0, (p, n, "beside the chin two cut strips hung in the air")); continue
            beside = hair & ~low; rows = np.flatnonzero(hat[:, :226].any(1) & hat[:, 286:].any(1)); self.assertLess(beside[crown:crown + 40].sum(), 60, (p, n, v, len(rows)))
            hung += (hair & ~hat).sum() > 3000
        self.assertGreater(hung, 8)


if __name__ == "__main__": unittest.main()
