#!/usr/bin/env python3
"""selftest_worn_pictures.py: what the Armoury's clothes, helmets and weapons need so that they sit well on every person (seen wrong in the game, Dec 27 2026).

Run bare: python3 src/RimStarWars/Armoury/selftest_worn_pictures.py [pictures]   (exit 0 = clean)

Each check can go red: an item without a picture for one body is a red cross on that person; a garment with an open armhole, a shelf or a bare belly is found
by the same programs that repaired them (Utils/clothes/refit.py), which must find nothing more to do; an item gated on a mod that our lists no longer hold
is in no game, and the game logs nothing about it.
"""
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
RSW = HERE.parent
sys.path.insert(0, str(RSW.parent / "RimMandrake/Utils/clothes"))
import refit                                                   # noqa: E402

TEX = HERE / "Textures"
BODIES, VIEWS = ("Male", "Female", "Thin", "Fat", "Hulk"), ("south", "east", "north")
# These packs use shared directional art across all body types.
SHARED_BODY_ART = {
    "SWApparel/Accessories/backpacks/backpack_small",
    "SWApparel/Accessories/backpacks/backpack_scorch",
    "SWApparel/Accessories/backpacks/backpack_big",
    "SWApparel/Accessories/backpacks/Rebel/backpack",
    "SWApparel/Accessories/backpacks/Rebel/bedrollbackpack",
    "SWApparel/Jetpacks/jetpack_light",
    "SWApparel/Jetpacks/jetpack_heavy",
    "SWApparel/Jetpacks/jetpack_mid",
}
CLOSED = "RimMandrake.PaintedClothes.ClosedHelmet"


def defs(mod):
    for f in sorted((RSW / mod / "Defs").rglob("*.xml")):
        for d in ET.parse(f).getroot(): yield f, d


def rim(path):
    """The middle grey of the outer five points of a picture: a black line reads below 25."""
    a = np.asarray(Image.open(path).convert("RGBA").resize((512, 512), Image.LANCZOS)); on = a[..., 3] > 200
    return float(np.median(a[..., :3].mean(2)[on & ~refit.N.binary_erosion(on, iterations=5)]))


class WornPictures(unittest.TestCase):
    def test_every_garment_has_a_picture_for_every_body_and_side(self):
        missing, seen = [], 0
        for _, d in defs("Armoury"):
            if d.tag != "ThingDef" or d.find("apparel") is None: continue
            path = d.findtext("apparel/wornGraphicPath"); layers = {x.text for x in d.findall("apparel/layers/li")}
            if not path or layers & {"Overhead", "EyeCover", "Belt"}: continue
            if path in SHARED_BODY_ART: continue
            seen += 1
            missing.extend(
                f"{path}_{body}_{view}" for body in BODIES for view in VIEWS[:2]
                if not (TEX / f"{path}_{body}_{view}.png").exists()
            )
        # without a back view the game shows the front from behind: right for a cross belt
        self.assertGreater(seen, 50); self.assertEqual(missing, [])

    def test_no_open_armhole_shelf_or_bare_belly_is_left(self):
        for find in (refit.armholes, refit.belly, refit.snug, refit.gaunt): self.assertEqual([p for _, p, _ in find()], [], find.__name__)

    def test_caps_sit_above_the_eyes_of_the_painted_heads(self):
        for c in refit.CAPS:
            game, ours = (refit.get("Armoury", f"{base}SWApparel/{c}_south") for base in ("", refit.ARM[1])); self.assertIsNotNone(refit.lift(game, 150), c)
            up = refit.lift(ours, 150); self.assertTrue(up is None or np.abs(up - np.arange(refit.S)).max() < 12, f"{c} still lies over the eyes")

    def test_her_sides_do_not_show_beside_clothes_cut_for_the_games_woman(self):
        """Painted Clothes draws the painted woman wider; a garment without a cut of its own for her must be drawn wide enough to cover her. Points of 512 x 512."""
        code = (RSW.parent / "RimMandrake/PaintedClothes/Source/RM_Figure.cs").read_text(); k = {n: float(re.search(rf"\b{n} = ([\d.]+)f", code)[1]) for n in ("WomanFront", "WomanSide", "CutForHerFront", "CutForHerSide")}
        seen = 0; X = np.arange(refit.S)[None]; wide = lambda m, by: m[:, np.clip(np.round(256 + (X[0] - 256) / by), 0, refit.S - 1).astype(int)]
        for f in sorted(TEX.glob("SWApparel/**/*_Female_south.png")):
            base = str(f.relative_to(TEX))[:-len("_south.png")]
            if (TEX / refit.ARM[1] / f"{base}_south.png").exists(): continue                   # this one has a cut for her
            for v in VIEWS:
                side = "Side" if v == "east" else "Front"; cloth = wide(np.asarray(refit.get("Armoury", f"{base}_{v}"))[..., 3] > 128, k["CutForHer" + side]); her = wide(refit.body_mask("Female", v, True), k["Woman" + side])
                full = cloth.sum(1) > 150; first, last = np.argmax(cloth, 1)[:, None], refit.S - 1 - np.argmax(cloth[:, ::-1], 1)[:, None]; seen += 1
                self.assertLess((her & ((X < first) | (X > last)))[full].sum(), 450, f"{base}_{v}: her sides show beside it")
        self.assertGreater(seen, 100)

    def test_no_repainted_weapon_and_no_gaunt_body_has_the_black_line(self):
        for f in [TEX / f"{w}.png" for w in refit.WEAPONS] + [RSW / "StarWarsRaces/Textures" / f"{refit.GAUNT}_{v}.png" for v in VIEWS]: self.assertGreater(rim(f), 25, f.name)


class Items(unittest.TestCase):
    def test_closed_helmets_say_so_and_cover_the_whole_head(self):
        found = {}
        for mod in ("Armoury", "Garments"):
            for _, d in defs(mod):
                for x in d.findall("modExtensions/li"):
                    if x.get("Class") == CLOSED:
                        self.assertEqual(x.get("MayRequire"), "mandrake.rm.paintedclothes", d.findtext("defName")); found[d.findtext("defName")] = {g.text for g in d.findall("apparel/bodyPartGroups/li")}
        self.assertEqual(len(found), 19); self.assertLessEqual({"RSW_SwoopCowl", "RSW_BrainLinkHelmet"}, set(found))
        self.assertEqual([k for k, v in found.items() if "FullHead" not in v], [])

    def test_no_item_waits_for_the_mod_that_our_races_replaced(self):
        for f, d in defs("Armoury"): self.assertNotIn("guy762.StarWarsXenotypes", d.get("MayRequire", ""), f"{d.findtext('defName')} in {f.name} is in no game")

    def test_a_gamorrean_enforcer_can_be_given_a_gamorrean_axe(self):
        kind = next(d for _, d in defs("StarWarsPatches") if d.tag == "PawnKindDef" and "HC_gamorreanaxe" in ET.tostring(d, "unicode")); wants = {x.text for x in kind.findall("weaponTags/li")}
        self.assertTrue([d for _, d in defs("Armoury") if wants & {x.text for x in d.findall("weaponTags/li")}], wants)

    def test_hats_named_as_made_for_the_gamorrean_exist(self):
        rule = ET.parse(RSW / "StarWarsRaces/Patches/RSW_Gamorrean_HatsSitHigher.xml").getroot(); names = {x.text for x in rule.iter("li") if x.get("MayRequire") == "mandrake.rsw.armoury"}
        self.assertTrue(names); self.assertLessEqual(names, {d.findtext("defName") for _, d in defs("Armoury")})


if __name__ == "__main__": unittest.main()
