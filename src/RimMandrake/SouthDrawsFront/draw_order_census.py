#!/usr/bin/env python3
"""draw_order_census.py -- every plant and animal drawn larger than 1 cell, and whether South Draws Front orders it. No AI, no game.

Owner, 2026-12-22: "Make sure for all plants and animals in our entire game with size > 1 that they are set to be in proper
sorted order so south draws before north for overlap purposes".

    python3 src/RimMandrake/SouthDrawsFront/draw_order_census.py                 our source mods + the vanilla Defs (about 1 min)
    python3 src/RimMandrake/SouthDrawsFront/draw_order_census.py --full          the owner's whole mod list (15 to 30 min over /mnt/c)
    python3 src/RimMandrake/SouthDrawsFront/draw_order_census.py --quick         our source alone, a few seconds (the ./publish check):
                                                                                no def of ours sets a layer or a drawer that the sort
                                                                                does not reach, whatever its size
    ... --mods DIR          also read the mods under DIR (a HanSolo run's mod/ folder); they win over the source of the same id
    ... --json out.json --all (every row, not only the unreached ones)

Inheritance and Patches/ are resolved by the engine of Utils/plant_draw_layers.py and Utils/art_size_audit.py.
  plant   any ThingDef with a `plant` node: max(drawSize) x visualSizeRange's larger end
  animal  any ThingDef with a `race` whose intelligence is Animal: the largest drawSize of any life stage of any PawnKindDef of the race
The rule is read from Source/SouthDrawsFrontKernel.cs (Orders), so a change of the C# changes this answer.
Exit 0 every large plant and animal is reached, 1 at least one is not, 2 could not look (no vanilla Defs, an unread file).
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
KERNEL = os.path.join(HERE, "Source", "SouthDrawsFrontKernel.cs")

LARGE = 1.0          # cells: "size > 1"
PAWN_LAYER = "Pawn"


class CouldNotLook(Exception):
    pass


def kernel_constants(text=None):
    """The numbers SouthDrawsFrontKernel.Orders decides with."""
    if text is None:
        try:
            with open(KERNEL, encoding="utf-8") as f:
                text = f.read()
        except OSError as e:
            raise CouldNotLook("%s: %s" % (KERNEL, e))
    out = {}
    for n in ("PlantMinLayer", "CommonLayer", "BuildingMinLayer", "LargePlantMinLayer", "LargePlantMaxLayer", "LargeSize"):
        m = re.search(r"public const (?:int|float) %s\s*=\s*(-?[0-9.]+)f?;" % n, text)
        out[n] = float(m.group(1)) if m else None
    return out


def plant_reached(layer, cells, drawer, k):
    """-> None when the sort orders this plant, else why not. The Python twin of SouthDrawsFrontKernel.Orders for a plant
    (selftest_south_draws_front.py holds the two together on every layer)."""
    if drawer in ("None", "RealtimeOnly"):
        return "drawerType %s: the map mesh never prints it" % drawer
    if k["PlantMinLayer"] <= layer <= k["CommonLayer"]:
        return None
    if k["LargePlantMinLayer"] is not None and cells > k["LargeSize"] and k["LargePlantMinLayer"] <= layer <= k["LargePlantMaxLayer"]:
        return None
    return "altitude layer %d is outside the layers the sort orders" % layer


def animal_reached(layer_name, drawer):
    if layer_name != PAWN_LAYER:
        return "race altitudeLayer %s: not the band the pawn sort fills" % layer_name
    return None


def source_mods(extra=()):
    """The mods of this clone (every folder with an About.xml), the vanilla Defs, and the mods under `extra`."""
    import plant_draw_layers as PDL
    import rimworld_loadset as LS
    from game_paths import GAME_DATA
    data = LS.discover_mods([GAME_DATA])
    if "ludeon.rimworld" not in data:
        raise CouldNotLook("no vanilla Defs under %s: a plant's inherited layer cannot be read" % GAME_DATA)
    ours = LS.discover_mods(PDL.REPO_TIERS)
    over = LS.discover_mods([os.path.abspath(x) for x in extra]) if extra else {}
    ours.update(over)
    index = dict(data)
    index.update({k: v for k, v in ours.items() if k.startswith("mandrake.")})
    active = set(index)
    mods = []
    for pid, rec in list(data.items()) + sorted((k, v) for k, v in ours.items() if k.startswith("mandrake.")):
        m = dict(rec)
        m["contentDirs"] = LS.resolve_load_folders(rec["folder"], "1.6", active)
        m["fromRepo"] = pid.startswith("mandrake.")
        mods.append(m)
    mods.sort(key=lambda m: (not m["packageId"].startswith("ludeon."), m["packageId"] != "ludeon.rimworld"))
    # Baroque Biomes lists its members' folders; here every member is its own source folder, so the shell adds nothing twice
    return mods, active, {m["name"] for m in mods}


def rows_of(root):
    import art_size_audit as ASA
    import plant_draw_layers as PDL
    T, K = ASA.Resolver(root, "ThingDef"), ASA.Resolver(root, "PawnKindDef")
    kinds = {}
    for k in K.by_def.values():
        race = K.text(k, "race")
        if race:
            kinds.setdefault(race, []).append(k)
    out = []
    for dn, e in sorted(T.by_def.items()):
        layer = T.text(e, "altitudeLayer") or PDL.DEFAULT_ALT
        row = {"defName": dn, "package": e.get("_pkg") or "", "layer": layer, "drawer": T.text(e, "drawerType") or "MapMeshOnly",
               "thingClass": T.text(e, "thingClass") or ""}
        if T.field(e, "plant") is not None:
            ds = PDL._vec(T.text(e, "graphicData/drawSize")) or [1.0]
            vsr = PDL._vec(T.text(e, "plant/visualSizeRange")) or [0.9, 1.1]
            row.update(kind="plant", cells=round(max(ds) * max(vsr), 3))
        elif T.field(e, "race") is not None and (T.text(e, "race/intelligence") or "Animal") == "Animal":
            best = 0.0
            for k in kinds.get(dn, []):
                stages = K.field(k, "lifeStages")
                for li in (stages if stages is not None else ()):
                    if li.tag != "li":
                        continue
                    for g in ("bodyGraphicData", "femaleGraphicData"):
                        n = li.find(g)
                        if n is not None:
                            best = max(best, *(PDL._vec(PDL._txt(n, "drawSize")) or [1.0]))
            row.update(kind="animal", cells=round(best, 3), layer=T.text(e, "altitudeLayer") or PDL.DEFAULT_ALT)
        else:
            continue
        out.append(row)
    return out


def judge(rows, k=None):
    """-> the large rows, each with `why` (None: ordered)."""
    import plant_draw_layers as PDL
    k = k or kernel_constants()
    big = []
    for r in rows:
        if not r["cells"] or r["cells"] <= LARGE:
            continue
        r = dict(r)
        if r["kind"] == "plant":
            i = PDL.ALT.get(r["layer"])
            r["why"] = "unknown altitudeLayer %s" % r["layer"] if i is None else plant_reached(i, r["cells"], r["drawer"], k)
        else:
            r["why"] = animal_reached(r["layer"], r["drawer"])
        big.append(r)
    return big


def census(full=False, extra=()):
    import art_size_audit as ASA
    import plant_draw_layers as PDL
    if full:
        mods, missing, _version, active, names = PDL.load_set()
        if missing:
            raise CouldNotLook("the full list names mods this machine lacks: %s" % ", ".join(sorted(map(str, missing))[:8]))
    else:
        mods, active, names = source_mods(extra)
    root, nfiles = ASA.build_doc(mods, active)
    pt = PDL.Patcher(root, active, names)
    for m in mods:
        for p in PDL._rel_files(m, "Patches"):
            pt.run_file(p)
    rows = rows_of(root)
    if sum(r["kind"] == "plant" for r in rows) < 100 or sum(r["kind"] == "animal" for r in rows) < 40:
        raise CouldNotLook("only %d plants and animals read from %d files: a source folder is missing" % (len(rows), nfiles))
    return rows, {"mods": len(mods), "defFiles": nfiles, "patchOps": pt.ops, "xpathErrors": pt.xpath_errors}


def quick(src=None):
    """-> (defs read, faults). The sort reaches every large plant on LargePlantMinLayer..LargePlantMaxLayer that the map mesh
    prints, and every animal on the Pawn layer, so only a def of ours that sets another layer or drawer can fall out. Sizes are
    not read: a small plant on such a layer is named too (none is, 2026-12-22)."""
    import xml.etree.ElementTree as ET
    import plant_draw_layers as PDL
    src = src or os.path.join(REPO, "src")
    k = kernel_constants()
    defs, parents, faults = [], {}, []
    for tier in ("RimMandrake", "RimStarWars", "RimUtinni"):
        for top, dirs, files in os.walk(os.path.join(src, tier)):
            dirs[:] = [d for d in dirs if d not in ("bin", "obj", "Source", "Textures", "Sounds", "Assemblies")]
            parts = set(os.path.relpath(top, src).split(os.sep))
            if not parts & {"Defs", "Patches"}:
                continue
            for n in files:
                if not n.endswith(".xml"):
                    continue
                p = os.path.join(top, n)
                try:
                    root = ET.parse(p).getroot()
                except (OSError, ET.ParseError) as e:
                    raise CouldNotLook("%s: %s" % (p, e))
                for e in root.iter("ThingDef"):
                    defs.append((p, e))
                    if e.get("Name"):
                        parents[e.get("Name")] = e

    def kind(e, depth=0):
        if e.find("plant") is not None:
            return "plant"
        if e.find("race") is not None:
            return "animal"
        up = e.get("ParentName") or ""
        if up in parents and depth < 20 and parents[up] is not e:
            return kind(parents[up], depth + 1)
        return "plant" if re.search(r"Plant|Tree|Bush|Mushroom", up) else "animal" if re.search(r"Animal", up) else None
    for p, e in defs:
        layer, drawer = (e.findtext("altitudeLayer") or "").strip(), (e.findtext("drawerType") or "").strip()
        if not layer and not drawer:
            continue
        what, why = kind(e), None
        if what == "plant":
            why = plant_reached(PDL.ALT.get(layer or "LowPlant", 99), 2.0, drawer or "MapMeshOnly", k)
        elif what == "animal" and layer:
            why = animal_reached(layer, drawer)
        if why:
            faults.append("%s %s (%s): %s" % (what, e.findtext("defName") or e.get("Name"), os.path.relpath(p, src), why))
    if len(defs) < 500:
        raise CouldNotLook("only %d ThingDefs under %s: a source folder is missing" % (len(defs), src))
    return len(defs), faults


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--mods", action="append", default=[])
    ap.add_argument("--json")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args(argv)
    if a.quick:
        try:
            n, faults = quick()
        except CouldNotLook as e:
            print("COULD NOT LOOK: %s" % e)
            return 2
        for x in faults:
            print("FAIL: " + x)
        print("%s: %d ThingDefs of ours, %d outside the sort" % ("FAIL" if faults else "PASS", n, len(faults)))
        return 1 if faults else 0
    try:
        rows, st = census(a.full, a.mods)
        big = judge(rows)
    except CouldNotLook as e:
        print("COULD NOT LOOK: %s" % e)
        return 2
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump({"rows": rows, "large": big, "stats": st}, f, indent=1)
    out = [r for r in big if r["why"]]
    for r in (big if a.all else out):
        print("%-8s %-7s %-38s %-28s %-16s %6.2f  %s" % ("ok" if not r["why"] else "MISSED", r["kind"], r["defName"],
                                                         r["package"], r["layer"], r["cells"], r["why"] or ""))
    for kind in ("plant", "animal"):
        for who, test in (("ours", True), ("others", False)):
            s = [r for r in big if r["kind"] == kind and r["package"].startswith("mandrake.") == test]
            print("%s, %s: %d drawn larger than %g cell, %d not ordered" % (kind, who, len(s), LARGE, sum(bool(r["why"]) for r in s)))
    print("read: %s" % json.dumps(st))
    return 1 if out else 0


if __name__ == "__main__":
    sys.exit(main())
