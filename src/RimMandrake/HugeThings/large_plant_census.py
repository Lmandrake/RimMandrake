#!/usr/bin/env python3
"""large_plant_census.py: for each biome, the plants drawn larger than one cell, and how a click finds each of them. No AI.

    python3 src/RimMandrake/HugeThings/large_plant_census.py [--runs ~/hansolo/runs] [--data <game>/Data] [--names]

A biome is a mod folder that holds a BiomeDef: in src/, and in the newest build of each HanSolo run (runs/<Mod>-<stamp>/mod/),
which counts instead of src/ when both are there. Its plants are the plant defs of that folder and every plant named in
the wildPlants of its BiomeDefs. Drawn side = graphicData.drawSize.x * plant.visualSizeRange.max, through each def's parents, in
this folder, the run's other mods, src/ and the game's Data. The two answers for a plant larger than a cell:
  opted in    it carries RM_HugePlantExtension (in its def, or by a patch): measured by measure_huge_plant_masks.py, solid trunk
  not         Huge Things finds a click on its picture by itself (Source/LargePlantClicks.cs), and nothing of it is solid
A plant whose size could not be read is counted in its own column, never as small. Rows added by a patch of another mod are not seen."""
import argparse
import glob
import os
import re
import sys
import xml.etree.ElementTree as ET

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
DATA = next((d for d in ("/mnt/c/Program Files (x86)/Steam/steamapps/common/RimWorld/Data", "/mnt/d/SteamLibrary/steamapps/common/RimWorld/Data")
             if os.path.isdir(d)), "/mnt/c/Program Files (x86)/Steam/steamapps/common/RimWorld/Data")
VANILLA_RANGE = (0.9, 1.1)      # PlantProperties.visualSizeRange (1.6 and 1.7)
EXT = "RM_HugePlantExtension"


def roots(folder):
    for base, _d, files in os.walk(folder):
        parts = os.path.relpath(base, folder).split(os.sep)
        kind = "Defs" if "Defs" in parts else "Patches" if "Patches" in parts else None
        if kind and not {"Source", "obj", "bin"} & set(parts):
            for f in files:
                if f.endswith(".xml"):
                    try:
                        yield kind, ET.parse(os.path.join(base, f)).getroot()
                    except ET.ParseError as e:
                        print("COULD NOT READ %s: %s" % (os.path.join(base, f), e), file=sys.stderr)


class Mod:
    def __init__(self, folder):
        self.folder, self.things, self.names, self.biomes, self.patched = folder, {}, {}, [], set()
        for kind, root in roots(folder):
            if kind == "Patches":
                for op in root.iter():
                    x = op.findtext("xpath")
                    if x and any(EXT in (li.get("Class") or "") for li in op.iter("li")):
                        self.patched |= set(re.findall(r'defName\s*=\s*["\']([^"\']+)', x))
                continue
            for d in root:
                if d.tag == "ThingDef":
                    if d.get("Name"):
                        self.names[d.get("Name")] = d
                    if d.findtext("defName"):
                        self.things[d.findtext("defName").strip()] = d
                elif d.tag == "BiomeDef":
                    self.biomes.append(d)


def chain(d, mods):
    seen = 0
    while d is not None and seen < 20:
        yield d
        p = d.get("ParentName")
        d = next((m.names[p] for m in mods if p in m.names), None) if p else None
        seen += 1


def first(d, mods, path):
    for c in chain(d, mods):
        el = c.find(path)
        if el is not None:
            txt = " ".join(t.strip() for t in el.itertext() if t.strip())
            if txt:
                return txt
    return None


def numbers(s):
    return [float(x) for x in re.findall(r"-?\d*\.?\d+", s or "")]


def plants_of(mod, mods):
    out = {}
    for name, d in mod.things.items():
        if d.get("Abstract", "").lower() != "true" and any(c.find("plant") is not None for c in chain(d, mods)):
            out[name] = d
    for b in mod.biomes:
        for row in b.findall("wildPlants/*"):
            name = (row.findtext("plant") or "").strip() if row.tag == "li" else row.tag
            if name:
                out.setdefault(name, next((m.things[name] for m in mods if name in m.things), None))
    return out


def judge(name, d, mods):
    """-> (side in cells or None, 'opted in' | 'not')"""
    if d is None:
        return None, None
    size, rng = numbers(first(d, mods, "graphicData/drawSize")), numbers(first(d, mods, "plant/visualSizeRange"))
    side = (size[0] if size else 1.0) * (max(rng) if rng else VANILLA_RANGE[1])
    if any(name in m.patched for m in mods) or any(EXT in (li.get("Class") or "") for c in chain(d, mods) for li in c.findall("modExtensions/li")):
        return side, "opted in"
    return side, "not"


def builds(runs):
    """-> {mod: (folder, where)}: src/, then the newest builder run (never a review's copy) over it."""
    out = {}
    for d in sorted(glob.glob(os.path.join(REPO, "src", "Rim*", "*"))):
        out[os.path.basename(d)] = (d, "src")
    for d in sorted(glob.glob(os.path.join(runs, "*-2*", "mod", "*")), key=lambda p: p.split(os.sep)[-3].split("-")[-1]):
        run, mod = d.split(os.sep)[-3], os.path.basename(d)
        if run.split("-")[0] in (mod, "Warscar" if mod == "Scarlands" else mod):
            out[mod] = (d, run)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--runs", default=os.path.expanduser("~/hansolo/runs"))
    ap.add_argument("--data", default=DATA)
    ap.add_argument("--names", action="store_true", help="name each plant of two cells or more that no mod opted in")
    a = ap.parse_args()
    if not os.path.isdir(a.data):
        sys.exit("COULD NOT LOOK: no game Data at %s" % a.data)
    game = [Mod(d) for d in sorted(glob.glob(os.path.join(a.data, "*")))]
    src = {m: Mod(d) for m, (d, w) in builds("/nonexistent").items()}
    print("| biome mod | build read | plants | larger than 1 cell | of these 2 cells or more | largest | opted in | not opted in | size not read |")
    print("|---|---|---|---|---|---|---|---|---|")
    total, named = [0] * 6, []
    for mod, (folder, where) in sorted(builds(a.runs).items()):
        m = Mod(folder) if where != "src" else src[mod]
        if not m.biomes:
            continue
        near = [m] + ([Mod(d) for d in sorted(glob.glob(os.path.join(folder, "..", "*"))) if os.path.basename(d) != mod] if where != "src" else [])
        mods = near + [x for n, x in src.items() if n != mod] + game
        rows = {n: judge(n, d, mods) for n, d in plants_of(m, mods).items()}
        if not rows:
            continue
        large = {n: v for n, v in rows.items() if v[0] is not None and v[0] > 1.0001}
        way = [sum(v[1] == w for v in large.values()) for w in ("opted in", "not")]
        cols = [len(rows), len(large), sum(v[0] >= 2 for v in large.values())] + way + [sum(v[0] is None for v in rows.values())]
        total = [x + y for x, y in zip(total, cols)]
        big = max(large, key=lambda n: large[n][0]) if large else None
        print("| %s | %s | %d | %d | %d | %s | %d | %d | %d |" % (mod, where, *cols[:3], "%s, %.1f" % (big, large[big][0]) if big else "none", *cols[3:]))
        named += ["%s: %s" % (mod, ", ".join("%s %.1f" % (n, v[0]) for n, v in sorted(large.items(), key=lambda kv: -kv[1][0])
                                         if v[0] >= 2 and v[1] != "opted in"))]
    print("| all | | %d | %d | %d | | %d | %d | %d |" % tuple(total))
    if a.names:
        print("\n" + "\n".join(x for x in named if not x.endswith(": ")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
