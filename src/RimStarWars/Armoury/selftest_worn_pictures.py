#!/usr/bin/env python3
"""selftest_worn_pictures.py: what the Armoury's clothes, helmets and weapons need so that they sit well on every person (seen wrong in the game, Dec 27 2026).

Run bare: python3 src/RimStarWars/Armoury/selftest_worn_pictures.py [pictures]   (exit 0 = clean)

Each check can go red: a garment with an open armhole, a shelf or a bare belly is found
by the same programs that repaired them (Utils/clothes/refit.py), which must find nothing more to do; an item gated on a mod that our lists no longer hold
is in no game, and the game logs nothing about it. That no picture is missing: Utils/clothes/selftest_every_garment_picture.py, for all our mods.
"""
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
RSW = HERE.parent
sys.path.insert(0, str(RSW.parent / "RimMandrake/Utils/clothes"))
import fit                                                     # noqa: E402
import hats                                                    # noqa: E402
from selftest_every_garment_picture import merged
import refit                                                   # noqa: E402

TEX = HERE / "Textures"
BODIES, VIEWS = ("Male", "Female", "Thin", "Fat", "Hulk"), ("south", "east", "north")
CLOSED = "RimMandrake.PaintedClothes.ClosedHelmet"


def defs(mod):
    for f in sorted((RSW / mod / "Defs").rglob("*.xml")):
        for d in ET.parse(f).getroot(): yield f, d


def rim(path):
    """The middle grey of the outer five points of a picture: a black line reads below 25."""
    a = np.asarray(Image.open(path).convert("RGBA").resize((512, 512), Image.LANCZOS)); on = a[..., 3] > 200
    return float(np.median(a[..., :3].mean(2)[on & ~refit.N.binary_erosion(on, iterations=5)]))


class WornPictures(unittest.TestCase):
    def test_no_open_armhole_shelf_or_bare_belly_is_left(self):
        for find in (refit.armholes, refit.belly, refit.snug, refit.gaunt, refit.collar_tip): self.assertEqual([p for _, p, _ in find()], [], find.__name__)

    def test_caps_sit_above_the_eyes_of_the_painted_heads(self):
        for c in hats.CAPS:
            game, ours = (refit.get("Armoury", f"{base}SWApparel/{c}_south") for base in ("", refit.ARM[1])); self.assertIsNotNone(fit.lift(game, 150), c)
            up = fit.lift(ours, 150); self.assertTrue(up is None or np.abs(up - np.arange(refit.S)).max() < 12, f"{c} still lies over the eyes")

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

    def test_a_cloak_lies_on_the_shoulders(self):
        """The long cloaks stood up beside the jaw like two humps. Between the head (its cheeks are 100 points from the middle) and the end of the shoulder the cloth is near the skin."""
        for name in refit.CLOAKS:
            for b in BODIES:
                for faces in (False, True):
                    p = f"{refit.ARM[1] if faces else ''}SWApparel/CharacterOutfits/Immortalus_SithLords/Capes/{name}/apparel_{b}_south"
                    if not refit.there("Armoury", p): continue
                    cloth, skin = np.asarray(refit.get("Armoury", p))[..., 3] > 128, refit.body_mask(b, "south", faces); wide = np.flatnonzero(skin.sum(0) > 0); near, far = 75, int((wide[-1] - wide[0]) / 2) - 25
                    for x in [256 + s * k for s in (-1, 1) for k in range(near, far)]: self.assertGreater(np.argmax(cloth[:, x]), np.argmax(skin[:, x]) - 45, f"{p} at {x}")

    def test_a_long_cloak_covers_the_chest_and_goes_in_under_the_jaw(self):
        """The owner, Dec 30 2026, of the torn cloak on a Gamorrean: "should be lifted up to hide more of his chest and allow his head to be over the cloak".
        From the side no trunk stands before the cloth, and at the back half of the jaw no gap is left between the head and the cloth."""
        seen = 0
        for f in sorted(TEX.glob("**/Capes/*/apparel_*_east.png")):
            if f.parent.name not in refit.CLOAKS: continue
            faces, b = refit.ARM[1].strip("/") in str(f), f.stem.split("_")[1]; cloth = Image.open(f).convert("RGBA").resize((512, 512), Image.LANCZOS); seen += 1
            self.assertLess(refit.bare_front(cloth, b, faces), 400, f"{f}: chest or belly stands before it")
            if faces and b == "Hulk": continue                                               # his neck is long and bare
            jaw, back = refit.under_the_jaw(b); on = np.asarray(cloth)[..., 3] > 128; front = np.flatnonzero(on.any(0))[-1] - 12
            cols = range(back + 40, min(front - 36, back + 100), 6)
            self.assertTrue(cols, f"{f}: cloak ends before the jaw")
            for x in cols:
                self.assertTrue(on[:, x].any(), f"{f}: bare column under the jaw at {x}")
                self.assertLess(np.argmax(on[:, x]), jaw[x] + 8, f"{f}: the neck shows under the jaw at {x}")
            self.assertGreater(np.argmax(on[:, front]), jaw[front] - 40, f"{f}: the front edge runs up to the mouth like a board")
        self.assertGreater(seen, 20); self.assertEqual([p for _, p, _ in refit.eltex_robe()], [])

    def test_the_front_of_a_long_cloak_is_no_straight_line(self):
        """The film of Dec 30 2026: from the side every long cloak ended before the chest in one straight upright line, as if the picture was cut off there."""
        n = 0
        for name in refit.CLOAKS:
            for f in sorted(TEX.glob(f"**/Immortalus_SithLords/Capes/{name}/apparel_*_east.png")):
                on = np.asarray(Image.open(f).convert("RGBA").resize((512, 512), Image.LANCZOS))[..., 3] > 128; front = np.where(on.any(1), 511 - np.argmax(on[:, ::-1], 1), 0); rows = np.flatnonzero(on.any(1)); n += 1
                self.assertGreater(front.max() - np.median(front[rows[-1] - 40:rows[-1] - 8]), 9, f)
                thin = on & ~refit.N.binary_opening(on, np.ones((5, 1))); self.assertLess(thin[rows[0]:rows[0] + 30].sum(1).max(), 24, f"{f}: a thin line at the neckline")
        self.assertGreater(n, 20)

    def test_the_engineers_cap_covers_the_ears_between_cap_and_cloth(self):
        """The film of Dec 30 2026: hair and ears looked out where the cloth is tied below the cap."""
        for root in "OnPaintedBodies", "OnHighBrows":
            for v in "south", "north":
                on = np.asarray(refit.get("Armoury", f"RM_PaintedClothes/{root}/SWApparel/RebelEngineer/hat_{v}"))[..., 3] > 128
                for y in range(240, 290): xs = np.flatnonzero(on[y]); self.assertGreater(min(256 - xs[0], xs[-1] - 256), 82, (root, v, y))

    def test_no_repainted_weapon_and_no_gaunt_body_has_the_black_line(self):
        for f in [TEX / f"{w}.png" for w in refit.WEAPONS] + [RSW / "StarWarsRaces/Textures" / f"{refit.GAUNT}_{v}.png" for v in VIEWS]: self.assertGreater(rim(f), 25, f.name)


class Items(unittest.TestCase):
    def test_no_hat_is_drawn_twice(self):
        """A hat with a drawing part of the mod Big and Small was drawn once by that part, always with the first picture, and once by the game with the picture for this head."""
        things = [d for _, d in defs("Armoury") if d.tag == "ThingDef"]
        parents = {d.get("Name"): d for d in things if d.get("Name")}

        def inherited(d):
            parent = parents.get(d.get("ParentName"))
            return merged(inherited(parent), d) if parent is not None else d

        twice = []
        for raw in things:
            if (raw.get("Abstract") or "").lower() == "true":
                continue
            d = inherited(raw)
            layers = {x.text for x in d.findall("apparel/layers/li")}
            if layers & {"Overhead", "EyeCover"} and d.find("apparel/renderNodeProperties") is not None:
                twice.append(d.findtext("defName"))
        self.assertEqual(twice, [])

    def test_a_hat_with_an_inherited_draw_node_is_found(self):
        defs_xml = ET.fromstring("""<Defs>
            <ThingDef Name="HelmetBase" Abstract="True">
                <apparel><renderNodeProperties><li /></renderNodeProperties></apparel>
            </ThingDef>
            <ThingDef ParentName="HelmetBase">
                <defName>FixtureHelmet</defName>
                <apparel><layers><li>Overhead</li></layers></apparel>
            </ThingDef>
        </Defs>""")
        with patch(__name__ + ".defs", return_value=[(Path("fixture.xml"), d) for d in defs_xml]):
            with self.assertRaisesRegex(AssertionError, "FixtureHelmet"):
                self.test_no_hat_is_drawn_twice()

    def test_a_cloak_hangs_behind_the_head(self):
        """The game draws an outer garment over the head from behind; a cloak then hid the neck and half the skull of everybody with a low head."""
        found = [d for _, d in defs("Armoury") if "/Capes/" in (d.findtext("apparel/wornGraphicPath") or "")]; self.assertGreaterEqual(len(found), 4)
        self.assertEqual([d.findtext("defName") for d in found if d.findtext("apparel/shellRenderedBehindHead") != "true"], [])

    def test_closed_helmets_say_so_and_cover_the_whole_head(self):
        found = {}
        for mod in ("Armoury", "Garments"):
            for _, d in defs(mod):
                for x in d.findall("modExtensions/li"):
                    if x.get("Class") == CLOSED:
                        self.assertEqual(x.get("MayRequire"), "mandrake.rm.paintedclothes", d.findtext("defName")); found[d.findtext("defName")] = {g.text for g in d.findall("apparel/bodyPartGroups/li")}
        self.assertEqual(len(found), 20); self.assertLessEqual({"RSW_SwoopCowl", "RSW_BrainLinkHelmet"}, set(found))
        self.assertEqual([k for k, v in found.items() if "FullHead" not in v], [])

    def test_no_item_waits_for_the_mod_that_our_races_replaced(self):
        for f, d in defs("Armoury"): self.assertNotIn("guy762.StarWarsXenotypes", d.get("MayRequire", ""), f"{d.findtext('defName')} in {f.name} is in no game")

    def test_a_gamorrean_enforcer_can_be_given_a_gamorrean_axe(self):
        kind = next(d for _, d in defs("StarWarsPatches") if d.tag == "PawnKindDef" and "HC_gamorreanaxe" in ET.tostring(d, "unicode")); wants = {x.text for x in kind.findall("weaponTags/li")}
        self.assertTrue([d for _, d in defs("Armoury") if wants & {x.text for x in d.findall("weaponTags/li")}], wants)

    def test_hats_named_as_made_for_the_gamorrean_exist(self):
        rule = ET.parse(RSW / "StarWarsRaces/Patches/RSW_HeadShapes.xml").getroot(); names = {x.text for x in rule.iter("li") if x.get("MayRequire") == "mandrake.rsw.armoury"}
        self.assertTrue(names); self.assertLessEqual(names, {d.findtext("defName") for _, d in defs("Armoury")})


if __name__ == "__main__": unittest.main()
