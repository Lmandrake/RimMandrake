#!/usr/bin/env python3
"""Every plant of ours drawn 3 cells wide or wider is signed up with Huge Things. Defs and patches only: no picture, no game.

    python3 src/RimMandrake/HugeThings/selftest_huge_plants_signed_up.py      -> "N/N PASS", exit 0

The owner, 2026-12-29: 'Huge Things "reserves" the space around a plant to prevent a sea of massive things one square each nested
together ... yes we should go and sign up all the big plants everywhere.' A plant without RM_HugePlantExtension reserves nothing, so a
new biome plant that nobody signs up brings the sea back. Red when, in any mod of src/:
  * a plant drawn >= HUGE_MIN_WIDTH cells wide carries no extension, or carries it twice (the game reads one of them, not both);
  * its extension was measured at another size than the def has now, or its spacing numbers are not those of huge_plant_room.json;
  * a patch signs up a plant that is not that wide, or that no mod defines;
  * its drawSize.x or maxMeshCount is not 1 (the picture cannot be measured: put the width into visualSizeRange).
REPAIR for each: python3 src/RimMandrake/HugeThings/measure_huge_plant_masks.py --mod <Mod>
"""
import copy
import glob
import json
import os
import re
import sys
import tempfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import large_plant_census as census  # noqa: E402
import measure_huge_plant_masks as tool  # noqa: E402

if not os.path.isdir(census.DATA):
    tool._game.append(census.Mod(HERE))      # no game here: the parents of the game add no width to a plant of ours


def signed(folders):
    """[(mod, defName, li)]: each extension row that a patch or a def of src/ writes."""
    out = []
    for mod, folder in folders.items():
        for p in glob.glob(os.path.join(folder, "Patches", "**", "*.xml"), recursive=True):
            for op in ET.parse(p).getroot().iter("match"):
                lis = [li for li in op.iter("li") if census.EXT in (li.get("Class") or "")]
                names = re.findall(r'defName\s*=\s*["\']([^"\']+)', op.findtext("xpath") or "")
                out += [(mod, n, li) for li in lis for n in names]
        for p in glob.glob(os.path.join(folder, "Defs", "**", "*.xml"), recursive=True):
            for d in ET.parse(p).getroot().iter("ThingDef"):
                out += [(mod, d.findtext("defName"), li) for li in d.findall("modExtensions/li") if census.EXT in (li.get("Class") or "")]
    return out


def problems(plants, rows, room):
    """plants: {mod: [plant]} drawn wide enough; rows: signed(); room: huge_plant_room.json."""
    out, wide, by = [], {p["def"]: (m, p) for m, ps in plants.items() for p in ps}, {}
    for mod, name, li in rows:
        by.setdefault(name, []).append((mod, li))
    fix = "REPAIR: %s --mod %s"
    for name, (mod, p) in sorted(wide.items()):
        side = p["drawSizeX"] * p["visual"][1]
        repair = fix % (tool.TOOL_CMD, mod)
        if p["drawSizeX"] != 1.0 or p["maxMeshCount"] != 1:
            out.append("%s %s: drawSize.x %s, maxMeshCount %s; both must be 1, the width goes into visualSizeRange" % (mod, name, p["drawSizeX"], p["maxMeshCount"]))
        found = by.get(name, [])
        if len(found) != 1:
            out.append("%s %s, drawn %.4g cells wide, carries RM_HugePlantExtension %d times, not once. %s" % (mod, name, side, len(found), repair))
            continue
        li = found[0][1]
        if abs(float(li.findtext("measuredSize") or 0) - side) > 0.001:
            out.append("%s %s is drawn %.4g wide and was measured at %s. %s" % (mod, name, side, li.findtext("measuredSize"), repair))
        want = {k: str(v).lower() if isinstance(v, bool) else tool._fmt(v) for k, v in tool.room_of(mod, name, side, room).items()}
        have = {k: li.findtext(k) for k in tool.ROOM_KEYS if li.find(k) is not None}
        if want != have:
            out.append("%s %s: the patch says %r, huge_plant_room.json says %r. %s" % (mod, name, have, want, repair))
    for name, found in sorted(by.items()):
        if name not in wide and all(m != "HugeThingsTestRaces" for m, _li in found):
            out.append("%s signs up %s, which src/ does not draw %.4g cells wide" % (found[0][0], name, tool.HUGE_MIN_WIDTH))
    return out


def inline_extension_faults():
    with tempfile.TemporaryDirectory() as folder:
        defs = os.path.join(folder, "Defs")
        os.mkdir(defs)
        with open(os.path.join(defs, "Plant.xml"), "w", encoding="utf-8") as f:
            f.write('<Defs><ThingDef><defName>InlineGiant</defName><plant><visualSizeRange>1~7</visualSizeRange></plant>'
                    '<modExtensions><li Class="RimMandrake.HugeThings.RM_HugePlantExtension"><measuredSize>7</measuredSize>'
                    '</li></modExtensions></ThingDef></Defs>')
        folders = {"InlineMod": folder}
        plants = {"InlineMod": tool.big_plants(folder, {"InlineMod": census.Mod(folder)}, include_inline=True)}
        return problems(plants, signed(folders), {})


def main():
    # The test-only mod supplies hand-written footprints for live probes.
    folders = {mod: folder for mod, folder in tool.mod_folders().items() if mod != "HugeThingsTestRaces"}
    src = {m: census.Mod(d) for m, d in folders.items()}
    plants = {m: tool.big_plants(d, src, include_inline=True) for m, d in folders.items()}
    rows, room = signed(folders), json.load(open(tool.ROOM_JSON, encoding="utf-8"))
    total = sum(map(len, plants.values()))
    checks = [("every plant of ours drawn 3+ cells wide is signed up", problems(plants, rows, room))]

    # the check must see: a biome with many, a patch-sized Rot plant, a plant of the Star Wars tier
    seen = {p["def"] for ps in plants.values() for p in ps}
    checks.append(("the sweep sees the known giants", sorted({"RM_Greatbole", "RM_AgariluxPrime", "RM_GiantAgariTox", "RSW_Plant_HydenockTree_Wild"} - seen)))

    # planted faults: each must turn the check red, and say which plant
    def red(name, p=None, r=None, j=None):
        got = problems(p or plants, r if r is not None else rows, j or room)
        return [] if any("RM_GiantAgariTox" in g for g in got) and len(got) == 1 else ["%s: %r" % (name, got[:3])]
    agari = [x for x in rows if x[1] == "RM_GiantAgariTox"]
    grown = copy.deepcopy(plants)
    next(p for p in grown["Cauldron"] if p["def"] == "RM_GiantAgariTox")["visual"] = (6.0, 12.0)
    gone = {m: [p for p in ps if p["def"] != "RM_GiantAgariTox"] for m, ps in plants.items()}
    respaced = dict(room, Cauldron={"RM_GiantAgariTox": {"spacing": 0.123}})
    checks.append(("planted faults turn it red", red("left out", r=[x for x in rows if x not in agari]) + red("twice", r=rows + agari)
                   + red("resized", p=grown) + red("no longer wide", p=gone) + red("respaced", j=respaced)))

    checks.append(("a valid inline extension counts", inline_extension_faults()))

    bad = 0
    for name, faults in checks:
        print("%s %s" % ("FAIL" if faults else "PASS", name))
        for f in faults:
            print("     " + f)
        bad += bool(faults)
    print("%d/%d %s (%d plants in %d mods)" % (len(checks) - bad, len(checks), "FAIL" if bad else "PASS", total, sum(map(bool, plants.values()))))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
