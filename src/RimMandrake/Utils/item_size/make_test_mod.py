#!/usr/bin/env python3
"""make_test_mod.py: a throwaway mod that holds seven items of our art at seven drawn sizes, for the size test.

    python3 src/RimMandrake/Utils/item_size/make_test_mod.py <folder of a game's Mods>

It writes <Mods>/RM_ItemSizeTest and ships nowhere. The longest visible side of each picture fills its canvas, so a def's
drawSize IS the longest visible side of the item in squares. 1 foot = 0.2003 square: a person is drawn 1.15 squares for 1.75 m.
Page: design/RimMandrake/item_true_size_rule.md.
"""
import argparse
import shutil
from pathlib import Path

from PIL import Image

REPO = Path(__file__).resolve().parents[4]
FOOT = 1.15 / 1.75 * 0.3048
FEET = (0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0)
ITEMS = {  # name: (picture, shader)
    "Knife": ("src/RimStarWars/Armoury/Textures/Things/Weapons/Vibroblade.png", None),
    "Pistol": ("src/RimStarWars/Armoury/Textures/Things/Weapons/DC-17_Blaster_Pistol.png", None),
    "Hammer": ("src/RimMandrake/Repaint/Royalty/Textures/Things/Item/Equipment/WeaponMelee/ZeusHammer.png", None),
    "Plate": ("src/RimMandrake/Repaint/Textures/Things/Item/Meal/Simple/Simple_a.png", None),
    "Box": ("src/RimMandrake/Repaint/Odyssey/Textures/Things/Building/Ancient/OpenableContainers/ComponentBox_Close.png", None),
    "Glow": ("src/RimStarWars/Armoury/Textures/Things/Item/Resource/Crystal/Synthetic/crystal_1.png", "TransparentPostLight"),
    "Grub": ("src/RimMandrake/Contagion/Textures/Things/Pawn/Animal/RM_SparkleechGrub/RM_SparkleechGrub_east.png", None),
}


def def_name(item: str, feet: float) -> str:
    return "RMTest_%s_%03d" % (item, round(feet * 100))


def trimmed(path: Path, side: int = 256) -> Image.Image:
    """The picture cut to what is visible (alpha over 20), on a square whose side is its longest visible side."""
    a = Image.open(path).convert("RGBA")
    a = a.crop(a.getchannel("A").point(lambda v: 255 if v > 20 else 0).getbbox())
    n = max(a.size)
    sq = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    sq.paste(a, ((n - a.width) // 2, (n - a.height) // 2))
    return sq.convert("RGBa").resize((side, side), Image.LANCZOS).convert("RGBA")


def write(mods: Path) -> Path:
    root = mods / "RM_ItemSizeTest"
    if root.exists():
        shutil.rmtree(root)
    (root / "About").mkdir(parents=True)
    (root / "Defs").mkdir()
    tex = root / "Textures" / "RMTest"
    tex.mkdir(parents=True)
    (root / "About" / "About.xml").write_text(
        "<?xml version=\"1.0\" encoding=\"utf-8\"?>\n<ModMetaData><name>Item size test (throwaway)</name><author>Mandrake</author>"
        "<packageId>mandrake.rmtest.itemsize</packageId><supportedVersions><li>1.6</li><li>1.7</li></supportedVersions>"
        "<description>Seven items at seven sizes, for one measurement.</description></ModMetaData>\n")
    defs = []
    for item, (pic, shader) in ITEMS.items():
        trimmed(REPO / pic).save(tex / (item + ".png"))
        for feet in FEET:
            defs.append(
                "<ThingDef ParentName=\"ResourceBase\"><defName>%s</defName><label>test item</label><description>A test item.</description>"
                "<graphicData><texPath>RMTest/%s</texPath><graphicClass>Graphic_Single</graphicClass>%s<drawSize>%.4f</drawSize></graphicData>"
                "<statBases><MarketValue>1</MarketValue><Mass>1</Mass></statBases></ThingDef>"
                % (def_name(item, feet), item, "<shaderType>%s</shaderType>" % shader if shader else "", feet * FOOT))
    (root / "Defs" / "Items.xml").write_text("<?xml version=\"1.0\" encoding=\"utf-8\"?>\n<Defs>\n" + "\n".join(defs) + "\n</Defs>\n")
    return root


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mods", type=Path, help="the Mods folder of the game that the test mod is written into")
    print(write(ap.parse_args().mods))
