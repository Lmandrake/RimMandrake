#!/usr/bin/env python3
"""selftest_garments.py: the promises of RimStarWars: Garments that need no game. Exit 0 = kept, 1 = broken.

  1. Each garment of the table in DESIGN.md is a def, and each def is in the table.
  2. Each garment has its picture on the ground and its worn pictures: three sides, for each of the five bodies or for the head.
     The garments of the body, the lenses and the masks have the second set for the painted people of the mod Faces.
  3. A mask stands for every side of a garment or for none, and a garment that takes the colour of its stuff has one on the ground.
  4. Any hat goes with any mask or lenses; the two closed helmets go with neither (the rule of ApparelUtility.CanWearTogether).
  5. A garment that is worn over a coat shares no place with a coat; every garment has its own name as a tag.
  6. Both closed helmets have the same list of heads that do not fit, and each gene on it is one of ours or of the game.
"""
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEX = HERE / "Textures"
fails = []


def check(name, ok, detail=""):
    print(("ok    " if ok else "FAIL  ") + name + ("" if ok else "  " + str(detail)[:500]))
    if not ok: fails.append(name)


entries = [d for f in (HERE / "Defs/ThingDefs_Apparel").glob("*.xml") for d in ET.parse(f).getroot() if f.name != "RSW_Garments_Rakatan.xml"]     # those: selftest_rakatan_garments.py
defs = {d.findtext("defName"): d for d in entries}
check("each garment has a unique defName", len(defs) == len(entries))
of = lambda d, tag: {li.text for li in d.find("apparel/" + tag)}
layers, groups = ({n: of(d, t) for n, d in defs.items()} for t in ("layers", "bodyPartGroups"))
table = set(re.findall(r"^\| [^|]+\| `(RSW_\w+)` \|", (HERE / "DESIGN.md").read_text(), re.M))
check("the table of the design and the defs name the same %d garments" % len(defs), len(defs) == 22 and table == set(defs), table ^ set(defs))

missing, masks, dye = [], [], []
for n, d in defs.items():
    path = d.findtext("apparel/wornGraphicPath"); eyes = layers[n] == {"EyeCover"}; head = eyes or "Overhead" in layers[n]
    if not (TEX / (d.findtext("graphicData/texPath") + ".png")).exists(): missing.append(n + " on the ground")
    for b in ([""] if head else ["_Male", "_Female", "_Thin", "_Fat", "_Hulk"]):
        second = eyes or b in ("_Female", "_Thin", "_Hulk")
        for root in [TEX] + ([TEX / "RM_PaintedClothes/OnPaintedBodies"] if second else []):
            files = [root / f"{path}{b}_{s}.png" for s in ("south", "east", "north")]
            missing += [str(f.relative_to(TEX)) for f in files if not f.exists()]
            if len({f.with_name(f.stem + "m.png").exists() for f in files}) > 1: masks.append(path + b)
            if d.find("costStuffCount") is not None and not files[0].with_name(files[0].stem + "m.png").exists(): dye.append(f"{n}{b} worn")
    if d.find("costStuffCount") is not None and not (TEX / (d.findtext("graphicData/texPath") + "_m.png")).exists(): dye.append(n)
check("every picture is there", not missing, missing[:8]); check("a mask for every side or for none", not masks, masks[:8]); check("what the stuff dyes has a mask, on the ground and worn", not dye, dye)

closed = {n for n, d in defs.items() if groups[n] == {"FullHead"}}
hats = {n for n in defs if layers[n] == {"Overhead"}}; faces = {n for n in defs if layers[n] == {"EyeCover"}}
inside = {"FullHead": {"FullHead", "UpperHead", "Eyes", "Mouth"}, "UpperHead": {"UpperHead"}}
together = lambda a, b: not (layers[a] & layers[b]) or not (set().union(*(inside.get(g, {g}) for g in groups[a])) & set().union(*(inside.get(g, {g}) for g in groups[b])))
check("two helmets close the head, two hats and five masks leave each other room", (len(closed), len(hats), len(faces)) == (2, 2, 5) and all(together(h, f) for h in hats for f in faces), (closed, hats, faces))
check("a closed helmet goes with no hat and no mask", not any(together(c, o) for c in closed for o in hats | faces))
coats = {n for n in defs if "Shell" in layers[n]}; over = {n for n in defs if "RSW_OverShoulders" in layers[n]}
check("what goes over a coat goes over every coat", len(over) == 3 and all(together(c, o) for c in coats for o in over), over)
check("every garment has its own name as a tag", all(n in of(d, "tags") for n, d in defs.items()))

nowhere = [n for n, d in defs.items() if d.get("ParentName") != "HatMakeableBase" and d.find("thingCategories/li") is None]      # the base of hats names a category, the base of clothes does not
check("every garment is in an item category: without one, no shelf takes it and colonists take it off", not nowhere, nowhere)

rule = {n: [li.text for li in d.iter("headsThatDoNotFit") for li in li] for n, d in defs.items() if d.find("modExtensions/li/headsThatDoNotFit") is not None}
ours = set(re.findall(r"<defName>(\w+)</defName>", "".join(f.read_text() for f in (HERE.parent / "StarWarsRaces/Defs/GeneDefs").rglob("*.xml")))) | {"Headbone_Human", "Headbone_MiniHorns", "Headbone_CenterHorn"}
lists = list(rule.values())
check("the closed helmets have one list of heads", set(rule) == closed and lists[0] == lists[1] and len(set(lists[0])) == len(lists[0]))
check("a closed helmet hides hair, beard, eyes and ears", all(of(defs[n], "renderSkipFlags") == {"Hair", "Beard", "Eyes", "RSW_Ears"} for n in closed))
check("each gene of the list exists", not set(lists[0]) - ours, sorted(set(lists[0]) - ours))
print("%d fault(s)" % len(fails)); sys.exit(1 if fails else 0)
