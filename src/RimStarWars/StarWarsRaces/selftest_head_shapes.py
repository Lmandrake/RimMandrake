#!/usr/bin/env python3
"""selftest_head_shapes.py: each head of ours says what a hat must know of it, and each open hat of ours keeps to that.

    ~/.venvs/rwgfx/bin/python3 src/RimStarWars/StarWarsRaces/selftest_head_shapes.py [-v]

The owner, Dec 28 2026: "The white chin-strap cap hovers over gammorrean and rakatan such that their mouths are obscured... the chin should be one place to focus on
where it must attach properly. It is also on side profile going through the gammorrean's face". Points are those of the 512 canvas on which a hat lies on a head."""
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent; SRC = HERE.parents[1]; ARM = HERE.parent / "Armoury"
sys.path.insert(0, str(SRC / "RimMandrake/Utils/clothes"))
import hats                                                    # noqa: E402
import refit                                                   # noqa: E402

VIEWS = ("south", "east", "north")
CHINLESS = ("", "OnPaintedBodies/", "OnHighBrows/"); CHINS = ("OnManChins/", "OnManChins/OnPaintedBodies/")
STRAPPED = (hats.STRAP, *hats.BARS)
MASKS = {"guy762_HelmetMilitary_rebel", "guy762_MalgusMask", "guy762_MalgusHood", "guy762_SithHood_masked", "guy762_Hat_onderon", "guy762_Headwrap_masked",
         "guy762_RebelEngiCap", "guy762_JawaHood"}


def groups(): return [(op.findtext("xpath"), op.find("value/li")) for op in ET.parse(HERE / "Patches/RSW_HeadShapes.xml").getroot()]


def clauses(xpath):
    return re.fullmatch(r"Defs/HeadTypeDef\[(.*)\]", xpath)[1].split(" or ")


def takes(xpath, name):
    """What the xpath of the patch says of a def name; it holds only names joined by `or`."""
    hit = False
    for t in clauses(xpath):
        whole, part = re.fullmatch(r'defName="(\w+)"', t), re.fullmatch(r'contains\(defName,"(\w+)"\)', t)
        if not (whole or part): raise ValueError(t)
        hit |= name == whole[1] if whole else part[1] in name
    return hit


def heads():
    out = {}
    for f in sorted((HERE / "Defs").rglob("*.xml")):
        for d in ET.parse(f).getroot().iter("HeadTypeDef"):
            path = d.findtext("graphicPath")
            if d.findtext("defName") and path: out[d.findtext("defName")] = path
    return out


def alpha(root, path):
    f = root / "Textures" / f"{path}.png"
    return np.asarray(Image.open(f).convert("RGBA").resize((512, 512), Image.LANCZOS))[..., 3] > 128 if f.exists() else None


def hat(where, name, v): return alpha(ARM, f"{'RM_PaintedClothes/' + where if where else ''}SWApparel/{name}_{v}")


class Shapes(unittest.TestCase):
    def test_every_head_stands_in_exactly_one_group(self):
        ours = {n: p for n, p in heads().items() if alpha(HERE, p + "_south") is not None}; self.assertGreater(len(ours), 100)
        wrong = {n: k for n in ours if (k := sum(takes(x, n) for x, _ in groups())) != 1}; self.assertEqual(wrong, {})

    def test_every_group_is_about_a_head_that_exists(self):
        names = heads()
        for x, _ in groups():
            for clause in clauses(x):
                self.assertTrue(any(takes(f"Defs/HeadTypeDef[{clause}]", n) for n in names), clause)

    def test_a_partial_name_cannot_satisfy_an_exact_selector(self):
        xpath = 'Defs/HeadTypeDef[defName="RSW_Rakatan" or defName="RSW_Rakat"]'
        with patch(__name__ + ".groups", return_value=[(xpath, None)]), \
             patch(__name__ + ".heads", return_value={"RSW_Rakatan": "head"}):
            with self.assertRaisesRegex(AssertionError, 'defName="RSW_Rakat"'):
                self.test_every_group_is_about_a_head_that_exists()

    def test_the_peoples_of_the_owners_words(self):
        said = {n: {e.tag for e in li if e.text == "true"} for x, li in groups() for n in heads() if takes(x, n)}
        self.assertIn("noHats", said["RSW_Rakatan"])
        for n in [n for n in said if "Gamorrean" in n]: self.assertIn("highBrows", said[n]); self.assertNotIn("manlikeChin", said[n])
        for n, marks in said.items(): self.assertFalse({"manlikeChin", "noMasks"} <= marks, n)

    def test_the_rakatan_neck_carries_his_head(self):
        """The visible neck of the lean body is 30 of 512 wide from the side under a jaw of 100. Drawn as wide as the painted thin person of the mod Faces it carries the head. Only he asks for it."""
        asks = {n: (float(li.findtext("bodyFront", "1")), float(li.findtext("bodySide", "1"))) for x, li in groups() for n in heads() if takes(x, n)}
        self.assertEqual({n for n, w in asks.items() if w != (1, 1)}, {"RSW_Rakatan"})
        for w in asks["RSW_Rakatan"]: self.assertTrue(1.25 <= w <= 1.4, w)

    def test_the_neck_lies_in_the_shade_of_the_jaw(self):
        """The skin of the lean body was a third brighter than the jaw above it, so the neck of a Rakatan looked like another colour. The neck shows at 238 to 252 of the body."""
        bright = lambda path, rows: (lambda a: a[rows][..., 0][a[rows][..., 1] > 250].mean())(np.asarray(Image.open(HERE / "Textures/RimMandrakeSW" / f"{path}.png").convert("LA")).astype(float))
        for v in VIEWS[:2]:
            jaw, neck = bright(f"OR/Things/Pawn/Humanlike/Heads/Rakatan/Normal_{v}", slice(330, 356)), bright(f"SWX/Pawn/BodyType/Gaunt_{v}", slice(238, 253))
            self.assertTrue(.8 <= neck / jaw <= 1.12, f"{v}: neck {neck:.0f}, jaw {jaw:.0f}")


class Hats(unittest.TestCase):
    """The mouth of a head lies at 300 to 350, its chin at 358; the middle of the face is x 210 to 302 from the front, from x 262 on from the side."""

    def test_a_helmet_for_a_head_without_a_mans_chin_leaves_the_mouth_free(self):
        for name in STRAPPED:
            for where in CHINLESS:
                front, side = (hat(where, name, v) for v in VIEWS[:2])
                if front is not None:
                    self.assertEqual(front[300:, 210:302].sum(), 0, f"{where}{name}: over the mouth")
                if side is not None:
                    self.assertEqual(side[300:, 268:].sum(), 0, f"{where}{name}: over the mouth from the side")

    def test_the_strap_lies_under_the_chin_and_not_over_the_mouth(self):
        for where in CHINS:
            front, side = (hat(where, hats.STRAP, v) for v in VIEWS[:2])
            self.assertEqual(front[290:344, 230:283].sum(), 0, where); self.assertGreater(front[352:372, 250:262].sum(), 60, where)
            self.assertEqual(side[290:344, 290:].sum(), 0, where); self.assertGreater(side[350:372, 292:306].sum(), 40, where)

    def test_the_cloth_of_the_engineers_cap_goes_under_the_chin(self):
        """It lay over the mouth and left the chin bare; from behind two holes in it looked out like eyes."""
        front, side, back = (hat("OnPaintedBodies/", "RebelEngineer/hat", v) for v in VIEWS)
        self.assertEqual(front[300:328, 230:283].sum(), 0); self.assertGreater(front[352:366, 236:276].sum(), 300)
        self.assertEqual(side[300:325, 320:].sum(), 0); self.assertGreater(side[352:372, 300:336].sum(), 300)
        self.assertGreater(back[200:320, 200:312].mean(), .99)

    def test_no_strap_shows_from_behind(self):
        for where in CHINS: self.assertEqual(hat(where, hats.STRAP, "north")[310:].sum(), 0, where)

    def test_a_shell_sits_on_the_skull(self):
        """It hovers when a strip of air lies between skull and shell; it cuts through when much of the skull stands out behind or above it."""
        for path, places in (("RimMandrakeSW/Heads/Gamorrean/Gamorrean_Head", ("OnHighBrows/", "")),):
            for name in (*STRAPPED, *(c for c in hats.CAPS if c != "Headbands/bandana")):      # a headband leaves the crown bare
                for v in VIEWS:
                    skull = alpha(HERE, f"{path}_{v}"); on = next(h for w in places if (h := hat(w, name, v)) is not None); brow = 190
                    cover = (skull & on)[:brow].sum() / skull[:brow].sum(); self.assertGreater(cover, .80, f"{name} {v}: {cover:.2f} of the skull above the brows is under it")
                    columns = np.flatnonzero(skull[:brow].any(0) & on.any(0)); low = on.shape[0] - 1 - np.argmax(on[::-1], 0); top = np.argmax(skull, 0)
                    self.assertLess((low[columns] < top[columns]).mean(), .05, f"{name} {v}: air between hat and skull")

    def test_a_cap_leaves_the_eyes_of_the_highest_brow_free(self):
        """A Gamorrean's eyes lie at 210 to 222, 26 to 62 from the middle."""
        for name in hats.CAPS:
            on = hat("OnHighBrows/", name, "south"); self.assertEqual((on[215:235, 194:230] | on[215:235, 282:318]).sum(), 0, f"{name}: over the eyes")

    def test_the_masks_that_leave_no_room_for_a_snout_are_marked(self):
        marked = {d.findtext("defName") for f in (ARM / "Defs").rglob("*.xml") for d in ET.parse(f).getroot() for x in d.findall("modExtensions/li") if x.get("Class", "").endswith(".OverTheMouth")}
        self.assertEqual(marked, MASKS)


# worn at the face, the brow or the throat and open behind: the head beside them is right
NO_SHELL = {"Sith/marauder/neck", "Headbands/bandana", "RSW_SealedMask", "RSW_TinkersLenses", "RSW_WeldingMask", "RSW_ManyEyes", "RSW_ScrapMask", "AirwireHeadset", "Blindfold", "ClothMask", "Dreadmask", "EltexSkullcap",
            "GasMask", "SlaveCollar", "SliceCapA", "SpikedApex", "Spikemask", "TwistedMask", "Veil", "VisageMaskA", "VisageMaskB", "VisageMaskC"}


def mod_hats_for_broad_head(mod):
    from selftest_every_garment_picture import merged
    big = lambda f: Image.open(f).convert("RGBA").resize((512, 512), Image.LANCZOS)
    def pick(ours, plain, path):
        at = next((d for d in (ours / "OnHighBrows", ours / "OnPaintedBodies", plain) if (d / f"{path}_south.png").exists()), None)
        return at and {v: big(at / f"{path}_{v}.png") for v in VIEWS if (at / f"{path}_{v}.png").exists()}
    things = [d for f in sorted((mod / "Defs").rglob("*.xml")) for d in ET.parse(f).getroot().iter("ThingDef")]
    parents = {d.get("Name"): d for d in things if d.get("Name")}
    def inherited(d):
        parent = parents.get(d.get("ParentName"))
        return merged(inherited(parent), d) if parent is not None else d
    for raw in things:
        if (raw.get("Abstract") or "").lower() == "true": continue
        d = inherited(raw)
        paths = [x.text for x in [d.find("apparel/wornGraphicPath")] + d.findall("apparel/wornGraphicPaths/li") if x is not None and x.text]
        marks = " ".join(x.get("Class", "") for x in d.findall("modExtensions/li")); layers = {x.text for x in d.findall("apparel/layers/li")}
        if not re.search("ClosedHelmet|OverTheMouth|MadeForTheRakatan", marks) and layers & {"Overhead", "EyeCover"}:
            for path in paths:
                if ims := pick(mod / "Textures/RM_PaintedClothes", mod / "Textures", path): yield path, ims


def worn_by_a_broad_head():
    """(name, pictures) of every hat that a Gamorrean may wear, as RM_Heads.cs picks them: ours, and the game's in the mod Painted Clothes."""
    big = lambda f: Image.open(f).convert("RGBA").resize((512, 512), Image.LANCZOS)
    def pick(ours, plain, path):
        at = next((d for d in (ours / "OnHighBrows", ours / "OnPaintedBodies", plain) if (d / f"{path}_south.png").exists()), None)
        return at and {v: big(at / f"{path}_{v}.png") for v in VIEWS if (at / f"{path}_{v}.png").exists()}
    for mod in (ARM, HERE.parent / "Garments"):
        yield from mod_hats_for_broad_head(mod)
    game = SRC / "RimMandrake/PaintedClothes/Textures/RM_PaintedClothes"
    for f in sorted((game / "Things").rglob("*_south.png")):
        path = f.relative_to(game).as_posix()[:-len("_south.png")]
        if not re.search("Pack|Artifact|WeaponSpecial|_(Male|Female|Thin|Fat|Hulk|Child)$", path): yield path, pick(game, game, path)


class ABroadHead(unittest.TestCase):
    """The owner, Dec 30 2026: "Gamorran head still leaks out from the red fleet helmet front view". His jaw is as wide as his ears, and a helmet for a man is narrower at the jaw."""

    def test_no_shell_lets_the_head_look_out_beside_or_above_it(self):
        seen, wrong = 0, {}
        for path, ims in worn_by_a_broad_head():
            if any(path.endswith(n) or n in path for n in NO_SHELL): continue
            seen += 1; out = {v: n for v, n in hats.leak(ims).items() if n >= hats.ENOUGH}
            if out: wrong[path] = out
        self.assertGreater(seen, 50); self.assertEqual(wrong, {})

    def test_the_measure_sees_the_old_helmet(self):
        """The helmet of the owner's picture, before its new cut: hundreds of points of cheek, jaw and ear stood beside it."""
        jaw = hats.open_jaw(*hats.BARS["Republic/trooper/Helmet"]); self.assertGreater(hats.leak(jaw)["south"], 400); self.assertGreater(hats.leak(jaw)["north"], 200)
        self.assertLess(max(hats.leak(hats.on_broad(jaw)).values()), hats.ENOUGH)

    def test_a_helmet_that_shuts_the_head_in_covers_the_ears(self):
        """The film of Dec 30 2026: a strip of ear and cheek stood out beside the marine helmet. UNMEASURED where the mod Faces has no copy."""
        if hats.any_man("south") is None: self.skipTest("UNMEASURED: no painted heads on this machine")
        for p in hats.GLASS:
            if not refit.there(refit.GAME, f"RM_PaintedClothes/{refit.SLIM}/{p}_south"): continue
            ims = {v: refit.get(refit.GAME, f"RM_PaintedClothes/{refit.SLIM}/{p}_{v}") for v in ("south", "north")}; self.assertLess(max(hats.leak(ims, hats.any_man).values()), hats.ENOUGH, p)

    def test_no_single_woman_or_man_shows_an_ear_beside_a_closed_helmet(self):
        """Film of Dec 30 2026: the helmet covered what one in five painted heads cover, and one woman's ears still stood out beside it. UNMEASURED where the mod Faces has no copy."""
        import numpy as np
        heads = {(f.parent.name, v): np.asarray(Image.open(f).convert("RGBA").resize((512, 512), Image.LANCZOS))[..., 3] > 128 for v in ("south", "north")
                 for f in sorted(hats.PEOPLE.glob(f"*/head_{v}.png")) if f.parent.name[:-1] in ("Man", "Woman")}
        if not heads: self.skipTest("UNMEASURED: no painted heads on this machine")
        row = np.arange(512); wrong = {}
        for p in hats.GLASS:
            if not refit.there(refit.GAME, f"RM_PaintedClothes/{refit.SLIM}/{p}_south"): continue
            for v in ("south", "north"):
                on = np.asarray(refit.get(refit.GAME, f"RM_PaintedClothes/{refit.SLIM}/{p}_{v}"))[..., 3] > 128
                for (who, view), head in heads.items():
                    if view != v: continue
                    out = sum(int(np.where((row >= 240) & (row <= 330) & (b > 0), np.clip(b - np.maximum(a, 0) - 1, 0, None), 0).sum()) for a, b in zip(hats.sides(on, v), hats.sides(head, v)))
                    if out >= 5: wrong[p.split("/")[-1], v, who] = out
        self.assertEqual(wrong, {})

    def test_a_picture_for_a_broad_head_leaves_the_eyes_free(self):
        for path in hats.BARS: on = hat("OnHighBrows/", path, "south"); self.assertEqual((on[212:235, 200:230] | on[212:235, 282:312]).sum() if "LightBattle" not in path else 0, 0, path)

    def test_inherited_and_multi_path_hats_are_checked_for_broad_heads(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            mod = Path(tmp)
            (mod / "Defs").mkdir(); (mod / "Textures").mkdir()
            (mod / "Defs/hats.xml").write_text("""<Defs>
                <ThingDef Name="HatBase" Abstract="True"><apparel><layers><li>Overhead</li></layers></apparel></ThingDef>
                <ThingDef ParentName="HatBase"><defName>InheritedMultiPathHat</defName><apparel><wornGraphicPaths><li>NarrowHat</li></wornGraphicPaths></apparel></ThingDef>
            </Defs>""")
            for v, im in hats.open_jaw(*hats.BARS["Republic/trooper/Helmet"]).items(): im.save(mod / "Textures" / f"NarrowHat_{v}.png")
            found = dict(mod_hats_for_broad_head(mod))
            self.assertIn("NarrowHat", found)
            self.assertGreaterEqual(max(hats.leak(found["NarrowHat"]).values()), hats.ENOUGH)


if __name__ == "__main__": unittest.main()
