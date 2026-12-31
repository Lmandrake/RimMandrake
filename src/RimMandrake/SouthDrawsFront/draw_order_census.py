#!/usr/bin/env python3
"""draw_order_census.py -- every kind of thing in the game, and whether South Draws Front orders it. No AI, no game.

Owner, 2026-12-31: "Can we simply set this to true for ALL objects in the game, that south means above always, forever?"

    python3 src/RimMandrake/SouthDrawsFront/draw_order_census.py                 our source mods + the vanilla Defs (about 4 min)
    python3 src/RimMandrake/SouthDrawsFront/draw_order_census.py --full          the owner's whole mod list (15 to 30 min over /mnt/c)
    python3 src/RimMandrake/SouthDrawsFront/draw_order_census.py --quick         our source alone, a few seconds (the ./publish check)
    ... --mods DIR          also read the mods under DIR (a HanSolo run's mod/ folder); they win over the source of the same id
    ... --json out.json     every row with its verdict       ... --all   print every row, not only the unreached ones

Every ThingDef, of any size, gets one of three verdicts:
  ordered    it stands in the band of South Draws Front (SouthDrawsFront/Source/Band.cs, KindOf; plants: the kernel's OrdersPlant)
  left out   a kind that is no standing object (LEFT_OUT_BY_CATEGORY, LEFT_OUT_BY_NODE, the ground's layers), or a def of ours
             that LEFT_OUT_BY_NAME names; each with its reason
  UNREACHED  neither: things farther north may draw over it, or it over things farther south
A building or item of ours on a floor layer whose picture is higher than its cells looks like a standing thing, so it needs a name too.
Inheritance and Patches/ are resolved by the engine of Utils/plant_draw_layers.py and Utils/art_size_audit.py.
Exit 0 no kind is unreached (without --full: none of ours or vanilla's), 1 at least one is, 2 could not look.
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

# ---- what is left out, and why (README.md, "What is not in the order", says the same in prose) ----
LEFT_OUT_BY_CATEGORY = {
    "Mote": "floats in the air (one on a building or in a pawn's hands goes to the row of that)",
    "Projectile": "in the air",
    "Gas": "a cloud over everything",
}
LEFT_OUT_BY_NODE = {
    "projectile": "in the air",
    "skyfaller": "falls from the sky",
    "pawnFlyer": "in the air",
}
ON_THE_GROUND = "lies flat on the ground: everything stands on it"
NO_PICTURE = "draws nothing"
PLAN = "a plan of a building, not an object"
CANOPY = "a roof over people's heads: who walks under it must be under it"
VENT = "a hole in the ground with its rim, seen from above: people walk over it"
LEFT_OUT_BY_NAME = {
    # over people's heads on purpose
    "RM_DecoyShadeTarp": CANOPY, "RM_ShadeTent": CANOPY, "RM_LureAwning": CANOPY,
    "RM_Skylight": "a shaft of light that falls through the roof, not an object",
    "RM_ForcedAncientAirlock": "the frame of a hull airlock that people walk through: it must lie over them",
    "RM_ForcedAncientAirlock_Large": "the frame of a hull airlock that people walk through: it must lie over them",
    "guy762_SWGravshipOverlay_DynamicFreighter": "the hull of a whole ship laid over its rooms while it is looked at from outside",
    "guy762_SWGravshipOverlay_KT400Freighter": "the hull of a whole ship laid over its rooms while it is looked at from outside",
    "RM_ReactionPool": "the clock of a pool with its own sign for the player; the pool itself is drawn on the floor",
    "RM_ThingFlyer_Knockback": "a thing thrown through the air by a blast",
    # on a floor layer, with a picture larger than their cells
    "RM_BreachCrack": "a crack in the ice: a flat picture", "RM_CauldronVent": VENT, "RM_ScaldVent": VENT,
    "RM_LongShadeCleanPatch": "swept ground: a flat picture", "RM_SoorrakNest": "a platform of bone on the ground: the pair stands on it",
    "RSW_DeadSarlaccHusk": "a pit in the ground, seen from above", "RSW_SarlaccPit": "a pit in the ground, seen from above",
    "RSW_SarlaccPitGreat": "a pit in the ground, seen from above", "RSW_SarlaccPitColossal": "a pit in the ground, seen from above",
}
LEFT_OUT_OF_VANILLA = {"SolarPinhole": "a small sun that hangs in the air over its cell"}
GROUND_TOP = 10     # SmallWire: the last layer under LowPlant
SKY_FROM = 26       # Blueprint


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


def judge_one(row, k):
    """-> (verdict, why). The Python twin of Band.KindOf and SouthDrawsFrontKernel.OrdersPlant."""
    import plant_draw_layers as PDL
    if row["drawer"] == "None":
        return "left out", NO_PICTURE
    i = PDL.ALT.get(row["layer"])
    if i is None:
        return "UNREACHED", "unknown altitudeLayer %s" % row["layer"]
    if "plant" in row["nodes"]:
        why = plant_reached(i, row["cells"], k)
        if why and i < k["PlantMinLayer"]:
            return "left out", "a mat of one cell or less: " + ON_THE_GROUND
        return ("UNREACHED", why) if why else ("ordered", "")
    if row["category"] in LEFT_OUT_BY_CATEGORY:
        return "left out", LEFT_OUT_BY_CATEGORY[row["category"]]
    for n in LEFT_OUT_BY_NODE:
        if n in row["nodes"]:
            return "left out", LEFT_OUT_BY_NODE[n]
    if k["PlantMinLayer"] <= i < SKY_FROM:
        return "ordered", ""
    if row["defName"] in LEFT_OUT_BY_NAME:
        return "left out", LEFT_OUT_BY_NAME[row["defName"]]
    if row["defName"] in LEFT_OUT_OF_VANILLA:
        return "left out", LEFT_OUT_OF_VANILLA[row["defName"]]
    if i <= GROUND_TOP:
        w, h = row["size"], row["picture"]
        if row["package"].startswith("mandrake.") and row["category"] in ("Building", "Item") and h[1] > w[1] + 0.5:
            return "UNREACHED", ("its picture (%g cells high on %g) looks like a standing thing, and layer %s is the ground: everything draws over "
                                 "it. Give it the Building layer, or name it in LEFT_OUT_BY_NAME" % (h[1], w[1], row["layer"]))
        return "left out", ON_THE_GROUND
    return "UNREACHED", "altitude layer %s is over the band: it draws over everything south of it" % row["layer"]


def plant_reached(layer, cells, k):
    """-> None when the sort orders this plant, else why not. The Python twin of SouthDrawsFrontKernel.OrdersPlant."""
    if k["PlantMinLayer"] <= layer <= (k["LargePlantMaxLayer"] or k["CommonLayer"]):
        return None
    if k["LargePlantMinLayer"] is not None and cells > k["LargeSize"] and k["LargePlantMinLayer"] <= layer <= k["LargePlantMaxLayer"]:
        return None
    return "altitude layer %d is outside the layers the sort orders" % layer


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


NODES = ("plant", "race") + tuple(LEFT_OUT_BY_NODE)


def rows_of(root):
    import art_size_audit as ASA
    import plant_draw_layers as PDL
    T = ASA.Resolver(root, "ThingDef")
    out = []
    for dn, e in sorted(T.by_def.items()):
        ds = (PDL._vec(T.text(e, "graphicData/drawSize")) or [1.0]) * 2
        size = (PDL._vec(T.text(e, "size")) or [1.0]) * 2
        row = {"defName": dn, "package": e.get("_pkg") or "", "layer": T.text(e, "altitudeLayer") or PDL.DEFAULT_ALT,
               "drawer": T.text(e, "drawerType") or "MapMeshOnly", "category": T.text(e, "category") or "",
               "thingClass": T.text(e, "thingClass") or "", "nodes": [n for n in NODES if T.field(e, n) is not None],
               "size": size[:2], "picture": ds[:2], "cells": max(ds[:2])}
        if "plant" in row["nodes"]:
            row["cells"] = round(max(ds[:2]) * max(PDL._vec(T.text(e, "plant/visualSizeRange")) or [0.9, 1.1]), 3)
        out.append(row)
    return out


def judge(rows, k=None):
    """-> the rows, each with `verdict` and `why`."""
    k = k or kernel_constants()
    out = []
    for r in rows:
        verdict, why = judge_one(r, k)
        out.append(dict(r, verdict=verdict, why=why))
    return out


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
    if len(rows) < 1500 or sum("race" in r["nodes"] for r in rows) < 100:
        raise CouldNotLook("only %d kinds read from %d files: a source folder is missing" % (len(rows), nfiles))
    return rows, {"mods": len(mods), "defFiles": nfiles, "patchOps": pt.ops, "xpathErrors": pt.xpath_errors}


# A vanilla parent that quick() does not read: what its name says of the kind.
PARENT_SAYS = (("Mote", re.compile(r"Mote")), ("skyfaller", re.compile(r"Skyfaller|Incoming|Leaving")), ("Projectile", re.compile(r"Projectile|Bullet|Grenade")),
               ("pawnFlyer", re.compile(r"PawnFlyer")), ("Gas", re.compile(r"^(Base)?Gas|GasBase")), ("Filth", re.compile(r"Filth")),
               ("plant", re.compile(r"Plant|Tree|Bush|Mushroom")), ("race", re.compile(r"Animal|Pawn|Humanlike|Mechanoid|Entity")))


def quick(src=None):
    """-> (defs read, faults). Our own source without the vanilla Defs: a def is judged when it, or a parent of ours, names an
    altitude layer (a def that names none has its vanilla parent's, and the full census reads those)."""
    import xml.etree.ElementTree as ET
    import plant_draw_layers as PDL
    real = src is None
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

    def chain(e):
        out = [e]
        while len(out) < 20 and out[-1].get("ParentName") in parents and parents[out[-1].get("ParentName")] not in out:
            out.append(parents[out[-1].get("ParentName")])
        return out
    seen = set()
    for p, e in defs:
        up = chain(e)
        name = (e.findtext("defName") or "").strip()

        def text(path):
            return next((t.strip() for t in (x.findtext(path) for x in up) if t and t.strip()), "")
        layer, drawer = text("altitudeLayer"), text("drawerType")
        if e.get("Abstract", "").lower() == "true" and not layer or not layer:
            continue
        base = up[-1].get("ParentName") or ""
        says = next((what for what, rx in PARENT_SAYS if rx.search(base)), "")
        category = text("category") or (says if says[:1].isupper() else "") or ("Mote" if "Mote" in text("thingClass") else "")
        nodes = [n for n in NODES if any(x.find(n) is not None for x in up)] + ([says] if says[:1].islower() else [])
        if category == "Plant" and "plant" not in nodes:
            nodes.append("plant")
        size, ds = (PDL._vec(text("size")) or [1.0]) * 2, (PDL._vec(text("graphicData/drawSize")) or [1.0]) * 2
        verdict, why = judge_one({"defName": name or e.get("Name"), "package": "mandrake.", "layer": layer, "drawer": drawer or "MapMeshOnly", "category": category,
                                  "nodes": nodes, "size": size[:2], "picture": ds[:2], "cells": 2.0}, k)
        if name in LEFT_OUT_BY_NAME and why == LEFT_OUT_BY_NAME[name]:
            seen.add(name)
        if verdict == "UNREACHED":
            faults.append("%s (%s): %s" % (name or e.get("Name"), os.path.relpath(p, src), why))
    if len(defs) < 500:
        raise CouldNotLook("only %d ThingDefs under %s: a source folder is missing" % (len(defs), src))
    if real:
        faults += ["%s is on the list of what is left out, but no longer needs it (gone, or on another layer): take it off" % n
                   for n in sorted(set(LEFT_OUT_BY_NAME) - seen)]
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
        rows = judge(rows)
    except CouldNotLook as e:
        print("COULD NOT LOOK: %s" % e)
        return 2
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump({"rows": rows, "stats": st}, f, indent=1)
    out = [r for r in rows if r["verdict"] == "UNREACHED"]
    for r in (rows if a.all else out):
        print("%-9s %-10s %-44s %-28s %-16s %6.2f  %s" % (r["verdict"], r["category"], r["defName"], r["package"], r["layer"], r["cells"], r["why"]))
    for who, test in (("ours", True), ("others", False)):
        mine = [r for r in rows if r["package"].startswith("mandrake.") == test]
        why = {}
        for r in mine:
            if r["verdict"] == "left out":
                why[r["why"]] = why.get(r["why"], 0) + 1
        print("%s: %d kinds, %d ordered, %d left out, %d UNREACHED" % (who, len(mine), sum(r["verdict"] == "ordered" for r in mine), sum(why.values()),
                                                                       sum(r["verdict"] == "UNREACHED" for r in mine)))
        for w, n in sorted(why.items(), key=lambda x: -x[1]):
            print("    left out %5d  %s" % (n, w))
    print("read: %s" % json.dumps(st))
    return 1 if out else 0


if __name__ == "__main__":
    sys.exit(main())
