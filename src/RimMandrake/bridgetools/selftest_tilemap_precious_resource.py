#!/usr/bin/env python3
"""selftest_tilemap_precious_resource.py - jawa/world_tile_map_generate sets a space map parent's preciousResource
BEFORE generation (RIMMANDRAKE_PROVE_DOONIUM_PHRIKITE_ON_THEIR_OWN_MAPS_FOREST_SAYS_ZERO).

Odyssey's GenStep_Asteroid.SpawnOres places ONE ore per map: ((SpaceMapParent)map.ParentHolder).preciousResource, else a
random entry of mineableCounts (1.6 decompile). A parent made by GetOrGenerateMap has none, so an asteroid map's ore was a
dice roll and no live row could ask for doonium. The fix makes the parent itself, with the resource set before
Find.WorldObjects.Add (ResourceAsteroidMapParent.SpawnSetup reads it), and refuses what cannot carry one.

The behaviour needs a running game (Armoury's doonium_on_asteroid_map chain); this pins the SOURCE shape offline.
Mutation probes prove each check can fail.
"""
import re
import sys
from pathlib import Path

EXISTING_MAP_GUARD = r'if\s*\(\s*existing\s*!=\s*null\s*\)\s*return\s+Fail\("A map already stands at tile'
SRC = Path(__file__).resolve().parent / "JawaBench.BridgeTools" / "JawaBenchSocietyTools.cs"


def method_body(text):
    start = text.index("public static async Task<object> WorldTileMapGenerate(")
    end = text.find("[Tool(", start)
    return text[start:end if end > 0 else len(text)]


def problems(body):
    out = []
    sig = body[: body.index("{")]
    if not re.search(r'string\s+preciousResource\s*=\s*""', sig):
        return ["no 'preciousResource' parameter defaulting to empty"]
    gen = body.find("GetOrGenerateMapUtility.GetOrGenerateMap(")
    dry = body.find("if (dryRun)")
    if gen < 0 or dry < 0:
        return out + ["GetOrGenerateMap call or dryRun branch not found"]
    head = body[:dry]
    for needle, why in (("building.mineableThing == null", "a def that is not a mineable is not refused"),
                        ("typeof(SpaceMapParent).IsAssignableFrom", "a parent class that is not a SpaceMapParent is not refused")):
        if needle not in head:
            out.append(why + " before the dryRun return")
    if not re.search(EXISTING_MAP_GUARD, head):
        out.append("a tile that already carries a map is not refused before the dryRun return")
    pre = body[dry:gen]
    m_set = pre.find("sp.preciousResource = preciousDef;")
    m_add = pre.find("Find.WorldObjects.Add(sp)")
    if m_set < 0 or m_add < 0:
        out.append("the parent is not made with its preciousResource before GetOrGenerateMap")
    elif m_set > m_add:
        out.append("preciousResource is set AFTER Find.WorldObjects.Add (SpawnSetup reads it)")
    if "else sp.preciousResource = preciousDef;" not in pre:
        out.append("a standing space parent does not get the preciousResource")
    if not re.search(r"preciousResource = map\.Parent is SpaceMapParent", body[gen:]):
        out.append("the result does not read preciousResource back from the generated map's parent")
    return out


def main():
    body = method_body(SRC.read_text(encoding="utf-8"))
    bad = problems(body)
    for p in bad:
        print("FAIL", p)
    mutations = {
        "param_dropped": body.replace('string preciousResource = ""', 'string preciousResourceX = ""'),
        "set_after_add": body.replace("sp.preciousResource = preciousDef;   // before Add",
                                      "// moved").replace("Find.WorldObjects.Add(sp);",
                                                          "Find.WorldObjects.Add(sp); sp.preciousResource = preciousDef;"),
        "mineable_check_dropped": body.replace("building.mineableThing == null", "false"),
        "class_check_dropped": body.replace("typeof(SpaceMapParent).IsAssignableFrom", "true || X"),
        "existing_map_allowed": re.sub(EXISTING_MAP_GUARD,
                                       'if (false) return Fail("A map already stands at tile', body),
        "standing_parent_ignored": body.replace("else sp.preciousResource = preciousDef;", ""),
        "no_readback": body.replace("preciousResource = map.Parent is SpaceMapParent", "preciousResource = null && x is"),
    }
    for name, m in mutations.items():
        if m == body or not problems(m):
            print("FAIL probe", name, "not detected")
            bad.append(name)
    if bad:
        return 1
    print("PASS world_tile_map_generate sets preciousResource on the space parent before generation; %d probes caught"
          % len(mutations))
    return 0


if __name__ == "__main__":
    sys.exit(main())
