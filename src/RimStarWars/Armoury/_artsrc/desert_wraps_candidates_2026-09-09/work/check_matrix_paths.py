#!/usr/bin/env python3
"""check_matrix_paths.py - DESERT_WRAPS_ART_COMMISSION_1: every texture that the game resolves for the desert
wraps and the devolved-nomad heads is tracked in git.

What it reads (and nothing else):
- src/RimStarWars/Armoury/Defs/ThingDefs/RSW_DesertWraps.xml: each <wornGraphicPath> and <texPath>.
  RimWorld appends _<BodyType>_<facing> to a worn path (west is east mirrored), so each worn path owes
  5 body types x 3 facings.
- src/RimStarWars/StarWarsRaces/Defs/HeadTypeDefs/DesertWraps_DevolvedNomadHeads.xml: each <graphicPath>,
  which owes _south, _north, _east.

Exit 0: every owed file is in `git ls-files` (the tracked set is what ./publish and the deploy ship).
Exit 1: it prints each missing path.
Exit 2: could not look (a def file missing or unparseable, or git failed) - never read as a pass.

--body-types lets a planted-fault run ask for a body type that has no art (the red run:
`--body-types Male,Female,Fat,Hulk,Thin,Child` must exit 1).
"""
import argparse
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[6]
WRAPS = ROOT / "src/RimStarWars/Armoury/Defs/ThingDefs/RSW_DesertWraps.xml"
HEADS = ROOT / "src/RimStarWars/StarWarsRaces/Defs/HeadTypeDefs/DesertWraps_DevolvedNomadHeads.xml"
WRAP_TEX = "src/RimStarWars/Armoury/Textures/"
HEAD_TEX = "src/RimStarWars/StarWarsRaces/Textures/"
FACINGS = ("south", "north", "east")


def owed(body_types):
    out = []
    w = ET.parse(WRAPS).getroot()
    for td in w.iter("ThingDef"):
        if td.get("Abstract") == "True":
            continue
        tex = td.findtext("graphicData/texPath")
        worn = td.findtext("apparel/wornGraphicPath")
        if tex:
            out.append(WRAP_TEX + tex + ".png")
        if worn:
            out += [WRAP_TEX + "%s_%s_%s.png" % (worn, b, f) for b in body_types for f in FACINGS]
    h = ET.parse(HEADS).getroot()
    for hd in h.iter("HeadTypeDef"):
        gp = hd.findtext("graphicPath")
        if gp:
            out += [HEAD_TEX + "%s_%s.png" % (gp, f) for f in FACINGS]
    return sorted(set(out))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--body-types", default="Male,Female,Fat,Hulk,Thin")
    a = ap.parse_args()
    body_types = [b.strip() for b in a.body_types.split(",") if b.strip()]
    if not body_types:
        print("COULD NOT LOOK: --body-types must name at least one body type")
        return 2
    try:
        need = owed(body_types)
        tracked = set(subprocess.run(["git", "-C", str(ROOT), "ls-files", "src/RimStarWars/Armoury/Textures",
                                      "src/RimStarWars/StarWarsRaces/Textures"], check=True,
                                     capture_output=True, text=True).stdout.splitlines())
    except (OSError, ET.ParseError, subprocess.CalledProcessError) as e:
        print("COULD NOT LOOK: %s" % e)
        return 2
    if not need:
        print("COULD NOT LOOK: the defs name no texture path")
        return 2
    missing = [p for p in need if p not in tracked]
    for p in missing:
        print("MISSING %s" % p)
    print("%s: %d owed, %d missing" % ("FAIL" if missing else "PASS", len(need), len(missing)))
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
