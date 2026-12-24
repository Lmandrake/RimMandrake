#!/usr/bin/env python3
"""selftest_ancient_shrines_by_ruling.py -- RIMMANDRAKE_REBIND_THE_ANCIENT_SHRINE_PATCH_TO_THE_RM_BIOME.

The harm: a biome is renamed, the shrine patch keeps the old name, and the land silently gets vanilla's full-rate
ancient dangers against the user's ruling of 2026-09-10. Proves, offline:
  1. every row of the ruling's table (its ANCIENT column, read from the page itself) names a live BiomeDef in LANDS;
  2. each of those biomes, after this mod's shrine patches, is CLOSED, RARE or OPEN as its row says. The step list is
     built as Verse.MapGenerator.GenerateMap builds it: the map generator's steps (ScatterShrines), plus the biome's
     extraGenSteps, minus its preventGenSteps. So a RARE land that still runs the stock step reads BOTH, and is red;
  3. with no biome mod loaded, and with any one biome alone, each operation succeeds and touches nothing else;
  4. RUT_ScatterShrinesRare exists, is a GenStep_ScatterShrines, and is rarer than vanilla's 0.12-0.25;
  5. the instrument sees: with no patch, and with one name taken out of the patch, the same check goes red.
What it cannot show: a shrine on a real map. That needs a game.

    python3 src/RimUtinni/UtinniPatches/selftest_ancient_shrines_by_ruling.py
"""
import copy
import glob
import os
import sys

from lxml import etree

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
from selftest_xenotype_patches_guarded import apply_op  # noqa: E402  the PatchOperation interpreter

RULING = os.path.join(REPO, "design", "Jawa", "worldbuilding", "mechanoid_biome_presence_draft.md")
DOCTRINE = os.path.join(HERE, "Patches", "AncientDangerGenSteps_AmbientDoctrine.xml")
RARE_DEF = os.path.join(HERE, "Defs", "MapGeneration", "RUT_ScatterShrinesRare.xml")
STOCK, RARE = "ScatterShrines", "RUT_ScatterShrinesRare"

# The first name in a row's def cell (less its old RUT_ mark) -> the BiomeDefs that carry that land now. The names come from
# design/RimMandrake/biome_mod_architecture.md section 2 and infrastructure/state/facts/biome_paint_list.md.
LANDS = {
    "AB_MechanoidIntrusion": ["RM_RustCathedral"],
    "AB_PropaneLakes": ["RUT_Umbra"],
    "PropaneLake": ["RM_TheChill"],
    "Scarlands": ["RM_Warscar", "Scarlands"],
    "the Forge": ["RM_TheForge", "LavaField"],
    "TheScald": ["RM_TheScald"],
    "Wasteland": ["RM_Wastes"],
    "AB_TarPits": ["RM_TheSump"],
    "ZBiome_DesertOasis": ["RM_WeepingStones"],
    "ZBiome_Badlands": ["RM_FloodedCanyon"],
    "Desert": ["RM_LongShade", "Desert"],
    "ExtremeDesert": ["RM_Stillsand", "ExtremeDesert"],
    "BiomeGRimond": ["RM_BlueDesert"],
    "PoisonForest": ["RM_Cauldron"],
    "BiomeCypreJungle": ["RM_Greentide"],
    "AB_MycoticJungle": ["RM_TheRot"],
    "AB_GelatinousSuperorganism": ["RM_GelatinousSlime"],
    "AB_OcularForest": ["RM_Contagion"],
    "AB_FeraliskInfestedJungle": ["RM_Webwork"],
    "AB_MiasmicMangrove": ["RM_Miasma"],
    "ZBiome_Grasslands": ["RM_Pyrelands"],
    "SleepingIce": ["RM_SleepingIce"],
    "AB_RockyCrags": ["RM_Abyss"],
    "AridShrubland": ["RM_LeaningScrub", "AridShrubland"],
    "COMIGO_GreaterSwamp_Tropical": ["RM_FeverWood"],
    "TwilightSea": ["RM_TwilightSea"],
    "GreySea": ["RM_GreySea"],
}
# Core and Odyssey defs, always loaded, as bare stubs. None names a shrine step of its own (read in the game's Data).
VANILLA = ("Desert", "ExtremeDesert", "AridShrubland", "Scarlands", "LavaField")

FAILS = []


def check(name, cond, detail=""):
    print("%s  %s %s" % ("ok  " if cond else "FAIL", name, "" if cond else detail))
    if not cond:
        FAILS.append(name)


def ruling_rows(text):
    """-> {land: CLOSED|RARE|OPEN} from the ANCIENT column of the page's own table."""
    rows = {}
    body = text.split("## The table", 1)[1].split("\n## ", 1)[0]
    for line in body.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 6 or cells[0].startswith(("def (", "---")):
            continue
        land = cells[0].split(":")[0].split("(")[0].strip().strip("`")
        land = land[4:] if land.startswith("RUT_") else land
        word = cells[3].replace("*", "").upper()
        rows[land] = ("CLOSED" if word.startswith("DENY") else "RARE" if word.startswith("RARE")
                      else "OPEN" if word.startswith(("ALLOW", "RULED ALLOW", "RULED-ADJACENT")) else "UNREAD " + word)
    return rows


def biome_defs():
    """-> {defName: element} for each concrete BiomeDef in our mods, plus the vanilla stubs."""
    out = {}
    for path in glob.glob(os.path.join(REPO, "src", "Rim*", "*", "Defs", "**", "*.xml"), recursive=True):
        with open(path, "rb") as fh:
            raw = fh.read()
        if b"<BiomeDef" not in raw:
            continue
        for el in etree.fromstring(raw).iter("BiomeDef"):
            if el.findtext("defName"):
                out[el.findtext("defName").strip()] = el
    for name in VANILLA:
        el = etree.Element("BiomeDef")
        etree.SubElement(el, "defName").text = name
        out[name] = el
    return out


def doc_of(elements):
    root = etree.Element("Defs")
    for el in elements:
        root.append(copy.deepcopy(el))
    return etree.ElementTree(root)


def operations(paths, edit=None):
    ops = []
    for path in paths:
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        ops += etree.fromstring((edit(text) if edit else text).encode("utf-8")).findall("Operation")
    return ops


def patch(doc, ops):
    """Apply every operation. -> how many failed (each is a red line in the game's log)."""
    return sum(not apply_op(op, doc, ("RimMandrake: Baroque Biomes",)) for op in ops)


def state(doc, name):
    el = doc.xpath('/Defs/BiomeDef[defName="%s"]' % name)[0]
    names = lambda tag: [(li.text or "").strip() for li in el.findall(tag + "/li")]  # noqa: E731
    steps = set([STOCK] + names("extraGenSteps")) - set(names("preventGenSteps"))
    if (el.findtext("isWaterBiome") or "").strip().lower() == "true":
        return "CLOSED"             # allowInWaterBiome is false on both steps
    return {(True, True): "BOTH", (True, False): "OPEN", (False, True): "RARE", (False, False): "CLOSED"}[
        (STOCK in steps, RARE in steps)]


def wrong_lands(doc, rows):
    """-> ["RM_X: ruled CLOSED, patched OPEN"]. A water biome is refused by the engine, whatever its row says."""
    bad = []
    for land, ruled in rows.items():
        for name in LANDS.get(land, ()):
            if not doc.xpath('/Defs/BiomeDef[defName="%s"]' % name):
                continue            # reported by the live-name check
            got = state(doc, name)
            water = doc.xpath('/Defs/BiomeDef[defName="%s"][isWaterBiome="true"]' % name)
            if got != ruled and not water:
                bad.append("%s: ruled %s, patched %s" % (name, ruled, got))
    return bad


def main():
    with open(RULING, encoding="utf-8") as fh:
        rows = ruling_rows(fh.read())
    check("the ruling's table is read whole: 27 lands, each with a verdict",
          len(rows) == 27 and not [v for v in rows.values() if v.startswith("UNREAD")], rows)
    check("each row of the table has its land here, and no more", set(rows) == set(LANDS), set(rows) ^ set(LANDS))
    defs = biome_defs()
    gone = sorted(n for names in LANDS.values() for n in names if n not in defs)
    check("each land's live name is a BiomeDef in src or in the game", not gone, gone)

    paths = []
    for path in sorted(glob.glob(os.path.join(HERE, "Patches", "*.xml"))):
        with open(path, encoding="utf-8") as fh:
            if STOCK in fh.read():
                paths.append(path)
    check("the doctrine patch is among this mod's shrine patches", DOCTRINE in paths, paths)
    ops = operations(paths)

    doc = doc_of(defs.values())
    failed = patch(doc, ops)
    check("every land loaded: no operation fails", failed == 0, failed)
    bad = wrong_lands(doc, rows)
    check("every land is closed, rare or open as ruled", not bad, "\n      " + "\n      ".join(bad))

    empty = doc_of([])
    failed = patch(empty, ops)
    check("no biome mod loaded: a silent no-op", failed == 0 and len(empty.getroot()) == 0, "%d failed" % failed)
    noisy, spill = [], []
    for name in sorted({n for names in LANDS.values() for n in names} & set(defs)):
        alone = doc_of([defs[name]])
        if patch(alone, ops):
            noisy.append(name)
        if state(alone, name) != state(doc, name):
            spill.append(name)
    check("any one biome alone: no operation fails", not noisy, noisy)
    check("any one biome alone gets the same rule as in the full list", not spill, spill)

    rare = [d for d in etree.parse(RARE_DEF).getroot() if d.tag == "GenStepDef" and d.findtext("defName") == RARE]
    step = rare[0].find("genStep") if rare else None
    check("the rare step is a shrine step, rarer than vanilla's",
          step is not None and step.get("Class") == "GenStep_ScatterShrines"
          and 0 < float(step.findtext("countPer10kCellsRange/min")) < 0.12
          and 0 < float(step.findtext("countPer10kCellsRange/max")) < 0.25)

    bad = wrong_lands(doc_of(defs.values()), rows)
    check("break: with no patch, a closed land and a rare land read OPEN",
          "RM_TheRot: ruled CLOSED, patched OPEN" in bad and "RM_Stillsand: ruled RARE, patched OPEN" in bad, bad)
    for name in ("RM_TheRot", "RM_Stillsand"):
        cut = doc_of(defs.values())
        patch(cut, operations(paths, lambda s, n=name: s.replace('defName="%s"' % n, 'defName="Retired"')))
        got = wrong_lands(cut, rows)
        check("break: %s taken out of the patch is the one red" % name,
              len(got) == 1 and got[0].startswith(name + ":"), got)

    print("selftest_ancient_shrines_by_ruling: %s" % ("FAIL %d" % len(FAILS) if FAILS else "PASS"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
