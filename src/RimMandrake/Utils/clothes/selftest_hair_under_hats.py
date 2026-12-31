#!/usr/bin/env python3
"""selftest_hair_under_hats.py: big hair is pressed under every hat and helmet, ours and the game's.

    python3 src/RimMandrake/Utils/clothes/selftest_hair_under_hats.py     exit 0 = clean

The owner, Dec 30 2026: "Large hairstyles need a way to get "pressed under" hats and helmets, it's the only way they can really be worn as shown in the engineer's cap."
Runs the program of the game itself (PaintedClothes/Source/RM_HairPress.cs, by hair_under_hats.py) on every painted hat and helmet with four hairstyles painted here
(a round cloud, long hair, a crop, curls) and, where they are on this machine, with those of the mod Faces and of the game. It measures the pictures with its own eyes, not with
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
    """Four hairstyles as big as they come, on the canvas of a head."""
    out = {}
    for name in ("cloud", "long", "crop", "curled"):
        for v in VIEWS:
            im = Image.new("RGBA", (512, 512)); d = ImageDraw.Draw(im); hair, face = (200, 200, 200, 255), (0, 0, 0, 0); at = 12 if v == "east" else 0
            if name == "cloud": d.ellipse((96 - at, 80, 416 - at, 340), fill=hair)
            if name == "long": d.ellipse((126 - at, 120, 386 - at, 330), fill=hair); d.polygon([(130 - at, 230), (110 - at, 440), ((230 if v == "east" else 402), 440), ((250 if v == "east" else 382), 230)], fill=hair)
            if name == "crop": d.ellipse((158, 146, 354, 320), fill=hair)
            if name == "curled": d.ellipse((126 - at, 110, 386 - at, 440), fill=hair)
            if v == "south": d.rounded_rectangle((180, 205, 332, 512), 40, fill=face)
            if v == "east": d.ellipse((290, 190, 560, 420), fill=face) if name == "curled" else d.rounded_rectangle((262, 215, 512, 512), 40, fill=face)
            if name == "crop": d.rectangle((0, 250, 512, 512), fill=face)
            im.save(Path(folder) / f"{name}_{v}.png")
        out[name] = str(Path(folder) / name)
    return out


def rakatan_hair(): return {f.stem[:-6]: str(f)[:-10] for f in sorted((H.SRC / "RimStarWars/StarWarsRaces/Textures/RimMandrakeSW/Hair").glob("*_south.png"))}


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


def covers_crown(hat, v):
    """Whether the shell covers most of the crown of the head (so HairPress must press hair instead of returning None)."""
    return (hat & HEAD[v])[:200].sum() > .5 * HEAD[v][:200].sum()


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
            if hair is None:
                if not covers_crown(self.shell[p, v], v): continue
                hair = alpha(f"{self.hairs[n]}_{v}.png")
            if (out := outside(hair, self.shell[p, v], v)) > 160: wrong[p.split("/")[-2] + "/" + p.split("/")[-1], n, v] = out
        self.assertEqual(wrong, {}, "\n".join(f"{k}: {n}" for k, n in wrong.items()))

    def test_the_measure_sees_hair_that_nobody_pressed(self):
        hat = next(p for p in self.hats if "RebelEngineer" in p); self.assertGreater(outside(alpha(self.hairs["cloud"] + "_south.png"), self.shell[hat, "south"], "south"), 3000)

    def test_below_the_rim_it_hangs_close(self):
        """No farther from the middle than 112 of 256, the width of a shell; the cloud reached 160 and the long hair 146."""
        for (p, n, v), hair in self.made.items():
            if hair is None:
                if not covers_crown(self.shell[p, v], v): continue
                hair = alpha(f"{self.hairs[n]}_{v}.png")
            hang = hair & ~self.shell[p, v]; far = X[hang[300:].sum(0) > 6]; self.assertLess(far.max(initial=0), 113, (p, n, v))

    def test_long_hair_keeps_its_length_and_covers_the_skull_from_behind(self):
        for part in "CowboyHat", "BowlerHat", "Republic/officer/hat", "SimpleHelmet":
            p = next(p for p in self.hats if part in p)
            for v in VIEWS: hair = self.made[p, "long", v]; self.assertGreater(np.flatnonzero(hair.any(1))[-1], 425, (p, v))
            bald = alpha(H.HERE / "people/man_bald_north.png") & ~self.shell[p, "north"] & ~self.made[p, "long", "north"]; self.assertLess(bald[:330].sum(), 500, p)

    def test_the_front_edge_from_the_side_is_no_ruler_line(self):
        """The film of Dec 30 2026: round hair ended below the cowboy hat in a square cut. The curls before the ear were cut off at the middle of the head, and the hair out of a closed helmet at the neck."""
        def upright(hair, hat):
            show = hair & ~hat; edge = np.where(show.any(1), 511 - np.argmax(show[:, ::-1], 1), -1); best = run = 0
            for a, b in zip(edge[:-1], edge[1:]): run = run + 1 if a >= 0 and a == b else 0; best = max(best, run)
            return best
        self.assertGreater(upright(np.arange(512)[None] < np.full((512, 1), 256), np.zeros((512, 512), bool)), 400)
        for part in "CowboyHat", "RebelEngineer", "PowerArmorHelmet", "MechcommanderHelmet":
            p = next(p for p in self.hats if part in p)
            for n in ("curled", "Loose", "Cloud"):
                if n in self.hairs: self.assertLess(upright(self.made[p, n, "east"], self.shell[p, "east"]), 40, (p, n))

    def test_no_ground_cuts_the_hair_through_below_a_hat(self):
        """The engineer's cap cut the braid and the long hair through with a line of ground right below its cloth, seen from the side."""
        y = np.arange(512)[:, None]; p = next(p for p in self.hats if "RebelEngineer" in p); hat = self.shell[p, "east"]; under = np.maximum.accumulate(hat, 0); last = y - np.maximum.accumulate(np.where(hat, y, -999), 0)
        for n in ("long", "curled", "Braid", "Loose"):
            if n not in self.hairs: continue
            hair = self.made[p, n, "east"]; first = np.minimum.accumulate(np.where(hair & ~hat, y, 999)[::-1], 0)[::-1] - y
            gap = ~hair & ~hat & under & (first < 30) & (last < 30) & alpha(f"{self.hairs[n]}_east.png"); self.assertLess(gap.sum(), 100, n)

    def test_the_hair_has_no_flat_corner_beside_a_brim(self):
        """Beside the cowboy hat, whose brim curves up, the round hair stood in two square corners with ground between them and the brim."""
        def flat(hair, hat):
            top = np.where((hair & ~hat).any(0), np.argmax(hair & ~hat, 0), -1); best = run = 0
            for x in range(1, 512): run = run + 1 if 0 < top[x] < 300 and top[x] == top[x - 1] and not hat[top[x] - 3:top[x], x].any() else 0; best = max(best, run)
            return best
        p = next(p for p in self.hats if "CowboyHat" in p)
        for n in ("cloud", "curled", "Cloud"):
            for v in ("south", "north"):
                if n in self.hairs: self.assertLess(flat(self.made[p, n, v], self.shell[p, v]), 6, (n, v))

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

    def test_headgear_for_a_head_of_another_shape_takes_all_hair_in(self):
        """The Rakatan: a cone on a long neck. What came out below the hem of their hood hung on the gold collar like a black fringe (the film of Dec 30 2026)."""
        gear = H.hats(own=True); hairs = rakatan_hair(); self.assertGreater(len(gear), 3); self.assertGreater(len(hairs), 2); jobs = [(p, n, v) for p in gear for n in hairs for v in VIEWS]
        for (p, n, v), im in zip(jobs, H.pressed([(hairs[n], [gear[p][0][v]], v, 2 + gear[p][1]) for p, n, v in jobs])): self.assertIsNotNone(im, (p, n, v)); self.assertEqual((im[..., 3] > 0).sum(), 0, (p, n, v))

    def test_hair_goes_into_a_collar_and_does_not_come_out_below_it(self):
        """The film of Dec 30 2026: long hair went down behind the tall collar and hung out under its bottom edge."""
        from rakatan import on_body
        hairs = rakatan_hair(); root = H.SRC / "RimStarWars/Garments/Textures/Things/Pawn/Humanlike/Apparel"; jobs = [(c, n, v) for c in ("RSW_RakatanTallCollar", "RSW_RakatanCowl") for n in hairs for v in ("east", "north")]; before = 0
        cloth = lambda c, v: root / c / f"{c}_Thin_{v}.png"
        for (c, n, v), im in zip(jobs, H.pressed([(hairs[n], [cloth(c, v)], v, 4 if (c, v) == ("RSW_RakatanCowl", "east") else 5) for c, n, v in jobs])):
            on = np.asarray(on_body(Image.open(cloth(c, v)).convert("RGBA"), v))[..., 3][:512, :512] > 128; whole, left = alpha(f"{hairs[n]}_{v}.png"), im[..., 3] > 128; below = np.maximum.accumulate(on, 0) & ~on
            before += (whole & below).sum(); self.assertLess((left & below).sum(), 40, (c, n, v)); self.assertGreater(left.sum(), .3 * whole.sum(), (c, n, v))
            xs = np.flatnonzero(on.any(0)); top = np.argmax(on, 0); self.assertLess(left[top[xs[0]] + 6:, :xs[0]].sum() + left[top[xs[-1]] + 6:, xs[-1] + 1:].sum(), 40, (c, n, v, "beside it"))
        self.assertGreater(before, 5000)

    def test_no_skin_shows_between_the_hair_and_the_cowl_from_the_side(self):
        """The film of Dec 30 2026: a thin wedge of skin showed between the mane and the cowl. The cowl lies under the head from the side, so the hair goes on down over the skull."""
        import rakatan
        cowl = H.SRC / "RimStarWars/Garments/Textures/Things/Pawn/Humanlike/Apparel/RSW_RakatanCowl/RSW_RakatanCowl_Thin_east.png"; head = rakatan.masks("east")["head"][:512]
        hairs = rakatan_hair(); names = sorted(hairs)
        for n, im in zip(names, H.pressed([(hairs[n], [cowl], "east", 4) for n in names])):
            self.assertLess((alpha(f"{hairs[n]}_east.png") & ~(im[..., 3] > 128) & head).sum(), 40, n)


if __name__ == "__main__": unittest.main()
