#!/usr/bin/env python3
"""junk_placed_census.py - every object that a map placer of the campaign mod list can lay, who lays it, whose def it is and
whether its picture is ours.                            (RIMMANDRAKE_REPLACE_ALL_EARTH_JUNK_WITH_STAR_WARS_WRECKS)

junk_spawn_census.py answers a narrower question (which junk do the vanilla surface scatter steps lay after our cut);
this one reads EVERY placer: gen steps, prefabs, layout rooms and layouts (ancient complexes, dungeon rooms, orbital
sites), room parts, tile mutators, roads, site parts, KCSG structure templates, gravship layouts, our own rimplace
templates, and the C# of the base game and of each mod.

Its source is a RimDefDump capture of the whole campaign list: the defs as the running game holds them, after every
patch of every mod. So a mod that adds an object to a vanilla table is seen, which a read of the mods' XML would miss.

    python3 junk_placed_census.py --dump <capture dir> [--code <decompiled Assembly-CSharp dir>] [--dlls <names.json>]
                                  [--live <things.json>] [--write]
    python3 junk_placed_census.py --show            print the committed census as a table
    python3 junk_placed_census.py --undecided       print each placed object that junk_roster.json does not decide

--dump   default: the newest capture under the live game's DefDump\\captures that holds the campaign list (200+ mods).
--code   the decompiled base game, read for ThingDefOf names inside the classes that place things.
--dlls   {package: [names]} that a scan of the mods' DLLs found. A name in a DLL proves that the code knows the object,
         not that it places it, so such a row is filed as COULD NOT READ, never as "not placed".
--live   {"map": {defName: count}} read from real maps. An object seen there with no placer known is a row too.
--write  writes design/Jawa/worldbuilding/junk/junk_placed_census.json, the committed record that the self test reads.

Answers are kept apart: `placers` = read; `could_not_read` = the code names it and nobody read what the code does with it;
an object in neither is not placed as far as the read sources go, and is not listed.
Exit 0 ok, 2 an instrument is blind (a probe object was not found), 3 no usable dump.
"""
import argparse
import collections
import glob
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
JUNK = os.path.join(REPO, "design", "Jawa", "worldbuilding", "junk")
OUT = os.path.join(JUNK, "junk_placed_census.json")
ROSTER = os.path.join(JUNK, "junk_roster.json")
CAMPAIGN_MODS = 200     # a capture of a small test list has under 100 mods; the campaign list has over 300

# Def types that lay things on a map, or name what another placer lays.
PLACERS = {
    "GenStepDef", "PrefabDef", "LayoutRoomDef", "LayoutDef", "StructureLayoutDef", "RoomPartDef", "TileMutatorDef", "RoadDef",
    "SitePartDef", "SketchResolverDef", "RuleDef", "ScatterableDef", "ObjectSpawnsDef", "SettlementLayoutDef", "TiledStructureDef",
    "GeneratedLocationDef", "FFF_StructureDef", "FFF_CompoundStructureDef", "FFF_FeatureDef", "FFF_SettlementDef", "PlaceDef",
    "ComplexThreatDef", "IncidentDef", "ScenarioDef", "MonolithLevelDef", "MapGeneratorDef", "BiomeDef", "LandmarkDef",
    "WorldObjectDef", "ShipLayoutDefV2", "StartingGravshipDef", "GravshipRaidTemplateDef", "ConfigurableSpawnerDef",
    "TransportShipDef", "OrbitalDebrisDef", "Fortified.Structures.StructureLayoutDef", "StructureSetDef",
    "InhabitedPlaceDef", "RM_WreckListDef", "RM_PreciousCaveDef", "RM_DeepGiftTableDef", "RM_LotteryTableDef",
    "RM_PlacerPoolDef", "RM_WM_PlacementDef", "RM_ClaimCrewProfileDef", "RM_BorehulkRestorationDef",
}
# Fields that hold the name of another DEF KIND which can equal an object's name (a GenStepDef and a ThingDef are both
# called AncientPipelineSection), or that only talk about an object.
NOT_A_THING = re.compile(r"/genStep$|/(genSteps|preventGenSteps|extraGenSteps|preventsGenSteps|mutators?|mutatorChances|landmark|"
                         r"requiredMemes|sitePart|def/\$type|fileName|descriptionHyperlinks|letterHyperlinks|"
                         r"ignoreThings?|avoidThings?|biomes?|conditionDef|gameCondition)(/|$)")
# Classes of the base game that lay things. Other classes that name an object only test for it.
CODE_PLACER = re.compile(r"^(GenStep_|RoomContents|RoomPart|SketchResolver_|SymbolResolver_|LayoutWorker|TileMutatorWorker|"
                         r"SitePartWorker_|ComplexThreatWorker_|QuestNode_|QuestPart_|IncidentWorker_|LayoutSketch|StructureGen|"
                         r"RoomLayoutGenerator|ScenPart_|AncientComplex|ShipLandingBeacon|BaseGen|SketchGen|MechClusterGenerator|"
                         r"OrbitalDebris|LandmarkWorker|RoadDefGenStep_|PrefabUtility|MapGenUtility|VoidAwakening)")
OURS = "mandrake."


def fields(x):
    return x.get("fields") or {}


def load(dump, t):
    p = os.path.join(dump, "defs", t + ".json")
    if not os.path.isfile(p):
        return None
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)["defs"]


def objects(dump):
    """{defName: row} of every building (and rubble chunk) that is not a plant, a blueprint, a frame or living rock."""
    out = {}
    for x in load(dump, "ThingDef") or []:
        f, i = fields(x), x.get("is") or {}
        chunk = f.get("category") == "Item" and x["defName"].startswith("Chunk")
        if (f.get("category") != "Building" and not chunk) or i.get("blueprint") or i.get("frame") or i.get("plant"):
            continue
        b = f.get("building") or {}
        if b.get("isNaturalRock") or b.get("mineableThing"):
            continue
        g = f.get("graphicData") or {}
        s = f.get("size") or {}
        d = g.get("drawSize") or {}
        out[x["defName"]] = {
            "label": x.get("label"), "mod": x.get("packageId") or "made by code at start",
            "picture": g.get("texPath"), "graphic": (g.get("graphicClass") or "").rsplit(".", 1)[-1],
            "size": [s.get("x", 1), s.get("z", 1)], "drawSize": [d.get("x", 1), d.get("y", 1)],
            "rotatable": bool(f.get("rotatable")), "player_builds": bool(f.get("designationCategory")),
            "linked": bool(g.get("linkType") and g.get("linkType") != "None"),
        }
    return out


def walk(o, path, names, hit):
    if isinstance(o, str):
        if o in names and not NOT_A_THING.search(path):
            hit(o)
    elif isinstance(o, dict):
        for k, v in o.items():
            if k in names and not NOT_A_THING.search(path + "/"):
                hit(k)
            if k not in ("defName", "label", "description", "modContentPack", "fileName"):
                walk(v, path + "/" + k, names, hit)
    elif isinstance(o, list):
        for v in o:
            walk(v, path, names, hit)


def def_placers(dump, objs, placed, blind):
    symbols = {}
    for x in load(dump, "SymbolDef") or []:
        f = fields(x)
        t = f.get("thingDef") or f.get("thing")
        if isinstance(t, str) and t in objs:
            symbols[x["defName"]] = t
    for t in sorted(PLACERS):
        defs = load(dump, t)
        if defs is None:
            continue                                      # this list has no def of that type
        for x in defs:
            who = "%s:%s" % (t, x["defName"])
            got = set()
            walk(fields(x), "", objs, got.add)
            if t == "StructureLayoutDef":                 # KCSG: rows of comma-separated symbol names
                flat = json.dumps([fields(x).get("layouts"), fields(x).get("_layouts")])
                for tok in set(re.split(r'[,"\[\]\s]+', flat)):
                    if tok in symbols:
                        got.add(symbols[tok])
                    elif tok in objs:
                        got.add(tok)
            for d in got:
                placed[d].add((who, x.get("packageId") or "?"))


def code_placers(code, objs, placed, mentions):
    rx = re.compile(r"\bThingDefOf\.(\w+)|\"(\w{4,})\"")
    n = 0
    for p in glob.glob(os.path.join(code, "**", "*.cs"), recursive=True):
        cls = os.path.basename(p)[:-3]
        if cls.endswith("DefOf") or cls.startswith(("DebugOutputs", "DebugTools", "BackCompat", "Autotests")):
            continue
        n += 1
        with open(p, encoding="utf-8", errors="replace") as fh:
            names = {a or b for a, b in rx.findall(fh.read())} & objs.keys()
        for d in names:
            if CODE_PLACER.match(cls):
                placed[d].add(("code:" + cls, "ludeon.rimworld"))
            else:
                mentions[d].add("code:" + cls)
    return n


def our_placers(objs, placed):
    """Our rimplace templates (THING lines) and our placer defs are read from the repo: the deployed copy may be older."""
    files = glob.glob(os.path.join(REPO, "src", "*", "*", "Templates", "*.txt"))
    for p in files:
        with open(p, encoding="utf-8", errors="replace") as fh:
            for ln in fh:
                if ln.startswith("THING\t"):
                    d = ln.split("\t")[1].strip()
                    if d in objs:
                        placed[d].add(("template:" + os.path.basename(p)[:-4], "ours"))
    rx = re.compile(r"\"(\w{4,})\"|ThingDefOf\.(\w+)")
    for p in glob.glob(os.path.join(REPO, "src", "Rim*", "*", "Source", "**", "*.cs"), recursive=True):
        with open(p, encoding="utf-8", errors="replace") as fh:
            for d in {a or b for a, b in rx.findall(fh.read())}:
                if d in objs and not our_def(d, objs[d]["mod"]):
                    yield d, "ours:%s/%s" % (os.path.relpath(p, REPO).split(os.sep)[2], os.path.basename(p)[:-3])


def our_def(name, mod):
    """A def of ours: from a mod of ours, or made by our code at start (the dump names no mod for those)."""
    return mod.startswith(OURS) or name.startswith(("RM_", "RSW_", "RUT_"))


def overlay(objs):
    """Put the repo's own junk patches over the captured defs: the capture holds the copy that was installed that day (the
    capture of 2026-12-27 held a copy of 2026-11-03, with no walker art and none of the new names)."""
    rx = re.compile(r'/Defs/ThingDef\[defName="(\w+)"\]/(graphicData/texPath|graphicData/graphicClass|label)$')
    keys = {"graphicData/texPath": "picture", "graphicData/graphicClass": "graphic", "label": "label"}
    for p in sorted(glob.glob(os.path.join(HERE, "Patches", "AncientJunk_*.xml"))):
        for e in ET.parse(p).getroot().iter():
            m = rx.match((e.findtext("xpath") or "").strip())
            if m and e.find("value") is not None and len(e.find("value")) and m.group(1) in objs:
                objs[m.group(1)][keys[m.group(2)]] = e.find("value")[0].text.strip()
            whole = re.match(r'/Defs/ThingDef\[defName="(\w+)"\]$', (e.findtext("xpath") or "").strip())
            if whole and e.find("value/graphicData") is not None and whole.group(1) in objs:   # the roster reskin adds it whole
                g = e.find("value/graphicData")
                objs[whole.group(1)].update(picture=g.findtext("texPath"), graphic=g.findtext("graphicClass"))


def ours_path(tex):
    """Whose picture the game draws: ours when one of our texture folders answers the def's texPath."""
    return bool(tex) and tex in our_textures()


def our_textures(cache=[]):
    """Each texPath that the repo's pictures answer: the picture itself, its folder, and its name without a _south suffix. git lists them, so a slim clone with no media answers the same."""
    if not cache:
        import subprocess
        ls = subprocess.run(["git", "-C", REPO, "ls-files", "--cached", "--others", "--exclude-standard", "src/*/Textures/*.png"], capture_output=True, text=True, check=True)
        got = set()
        for p in ls.stdout.splitlines():
            t = p.split("/Textures/", 1)[1][:-4]
            got |= {t, os.path.dirname(t), re.sub(r"_[A-Za-z]+$", "", t)}
        cache.append(got)
    return cache[0]


def needs_decision(row):
    """An object owes a decision when its picture is not ours and the player does not build with it."""
    return not row["ours"] and not row["player_builds"]


def newest_campaign_dump():
    sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
    import game_paths
    for c in sorted(glob.glob(os.path.join(game_paths.CAPTURES, "*")), reverse=True):
        try:
            with open(os.path.join(c, "manifest.json"), encoding="utf-8") as fh:
                m = json.load(fh)
        except (OSError, ValueError):
            continue
        if len(m.get("mods") or []) >= CAMPAIGN_MODS and m.get("mode") == "all":
            return c
    return None


def census(dump, code, dlls, live):
    with open(os.path.join(dump, "manifest.json"), encoding="utf-8") as fh:
        man = json.load(fh)
    objs = objects(dump)
    overlay(objs)
    placed, mentions = collections.defaultdict(set), collections.defaultdict(set)
    def_placers(dump, objs, placed, None)
    for d, who in our_placers(objs, placed):
        mentions[d].add(who)
    ncode = code_placers(code, objs, placed, mentions) if code else 0
    for pid, names in (dlls or {}).items():
        for d in names:
            if d in objs and objs[d]["mod"] != pid and not pid.startswith("ludeon."):
                mentions[d].add("dll:" + pid)
    seen = collections.defaultdict(dict)
    for m, counts in (live or {}).items():
        for d, n in counts.items():
            if d in objs:
                seen[d][m] = n
    rows = {}
    for d in sorted(set(placed) | set(seen)):
        r = objs[d]
        rows[d] = dict(r, ours=ours_path(r["picture"]), our_def=our_def(d, r["mod"]), placers=sorted({w for w, _p in placed.get(d, ())}),
                       placer_mods=sorted({p for _w, p in placed.get(d, ())}),
                       named_in_our_code=sorted(w for w in mentions.get(d, ()) if w.startswith("ours:")),
                       could_not_read=sorted(w for w in mentions.get(d, ()) if w.startswith("dll:")),
                       seen_on_maps=seen.get(d, {}))
    unread = {d: sorted(w for w in mentions[d] if w.startswith("dll:"))
              for d in sorted(mentions) if d not in rows and not objs[d]["player_builds"]
              and not our_def(d, objs[d]["mod"]) and any(w.startswith("dll:") for w in mentions[d])}
    return {
        "schema": 1,
        "made_by": "src/RimStarWars/StarWarsPatches/junk_placed_census.py --write",
        "source": {"capture": man["capturedUtc"], "game": man["gameVersion"], "mods": len(man["mods"]),
                   "base_game_classes_read": ncode or "COULD NOT READ: no --code",
                   "mod_dlls_scanned_for_names": len(dlls) if dlls else "COULD NOT READ: no --dlls",
                   "maps_read": sorted(live or {}) or "none"},
        "objects": rows,
        "could_not_read": unread,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dump")
    ap.add_argument("--code")
    ap.add_argument("--dlls")
    ap.add_argument("--live")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--undecided", action="store_true")
    a = ap.parse_args(argv)
    if a.show or a.undecided:
        with open(OUT, encoding="utf-8") as fh:
            c = json.load(fh)
    else:
        dump = a.dump or newest_campaign_dump()
        if not dump:
            print("junk_placed_census: NO DUMP of the campaign list (%d+ mods) on this machine; give --dump" % CAMPAIGN_MODS,
                  file=sys.stderr)
            return 3
        rd = lambda p: json.load(open(p, encoding="utf-8")) if p else None
        c = census(dump, a.code, rd(a.dlls), rd(a.live))
        # the instrument must see one object of each kind of placer before its silence means anything
        probes = {"AncientTank": "GenStepDef:AncientJunkClusters", "AncientSystemRack": "PrefabDef:"}
        if a.code:
            probes["AncientSecurityTurret"] = "code:GenStep_ScatterAncientTurret"
        blind = [d for d, w in probes.items() if not any(p.startswith(w) for p in c["objects"].get(d, {}).get("placers", []))]
        if blind:
            print("junk_placed_census: BLIND: probe object(s) not seen: %s" % blind, file=sys.stderr)
            return 2
        if a.write:
            with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
                json.dump(c, fh, indent=1, ensure_ascii=False)
                fh.write("\n")
    rows = c["objects"]
    if a.undecided:
        with open(ROSTER, encoding="utf-8") as fh:
            done = {d for g in json.load(fh).get("decisions", []) for d in g["defs"]}
        rows = {d: r for d, r in rows.items() if needs_decision(r) and d not in done}
    for d, r in rows.items():
        print("%-42s %-34s %-28s %-8s %s" % (d, (r["label"] or "")[:34], r["mod"][:28],
              "OURS" if r["ours"] else "BUILT" if r["player_builds"] else "theirs",
              "; ".join(r["placers"][:4]) or "SEEN ON A MAP, NO PLACER READ"))
    all_rows = c["objects"].values()
    print("%d placed objects: %d with our picture, %d the player also builds, %d neither; %d more are named by a mod's code "
          "that nobody read (COULD NOT READ)" % (len(c["objects"]), sum(r["ours"] for r in all_rows),
          sum(r["player_builds"] and not r["ours"] for r in all_rows),
          sum(not r["player_builds"] and not r["ours"] for r in all_rows), len(c["could_not_read"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
