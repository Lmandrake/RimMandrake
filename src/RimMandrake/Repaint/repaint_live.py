#!/usr/bin/env python3
"""repaint_live.py: every repainted thing of the mod Repaint on one labelled map of a running game, with a picture of each board.

    repaint_live.py plan                                          the boards, offline: how many things on each
    repaint_live.py prove --game ArchSmall --out DIR              the picture that the game takes at our path, for the base game and each expansion
    repaint_live.py stage --game ArchSmall --out DIR [--save NAME] [--boards WORD]
                                                                  a new map with every board, its pictures, and the review save
    repaint_live.py pawns --game ArchSmall --out DIR              a new map with every repainted machine, entity and hair on pawns, from three sides, and its pictures

Needs the game up on the mod's small list and its bridge lock held by the caller (game_lock.py). The map is new and paused. With --save, things that
would act when the game runs (a hive, a pit, a monolith) do not stand on the map; take their pictures without --save. Run with ~/.venvs/rwgfx/bin/python3.
Page: design/specs/2026-12-30-vanilla-repaint/boundary.md.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
UTILS = HERE.parent / "Utils"
sys.path[:0] = [str(UTILS / "repaint"), str(UTILS / "art"), str(UTILS), str(HERE.parent / "SouthDrawsFront")]

BOARD = (46, 25)            # cells of one board; at 44 pixels a cell its picture is 2024 x 1100
STEP = (48, 27)
PPC = 44
ROW_OF_BOARDS = 5           # 5 x 48 cells fit a map of 250
SHAPE = {"wood": "WoodLog", "steel": "Steel", "marble": "BlocksMarble", "cloth": "Cloth", "leather": "Leather_Plain"}
STUFFS = {"Woody": ["wood"], "Metallic": ["steel"], "Stony": ["marble"], "Fabric": ["cloth"], "Leathery": ["leather"]}
RISKY = re.compile(r"Hive|AtmosphericHeater|PitGate|PitBurrow|CaveExit|PocketMapExit|LairEntrance|Monolith|MechCapsule|CryptosleepPod|Building_Trap|MechRelay|NoxiousHaze|Crater|Fleshmass|FleshSack|"
                   r"SunBlocker|Spewer|Emanator|Suppressor|Droner|SmokeSpewer|WeatherController|EMIDynamo|ClimateAdjuster|Defoliator|MechAssembler|MechDropBeacon|ActivatorCountdown|"
                   r"ActivatorProximity|Toxifier|Harbinger|Unnatural|Obelisk|ElectricInferno|Grav(Engine|Core)|AncientHatch|VoidNode|Nociosphere|CommsConsoleAncient|BurningPowerCell|BroadshieldProjector", re.I)
NOT_ALONE = re.compile(r"^(Fire|Blueprint|Frame|Mote|Skyfaller)|Bridge$|^PowerConduit$|_Broken_?$|Bullet_|Proj_", re.I)


def texts(d, tag: str) -> list[str]:
    return [(x.text or "").strip() for x in d.findall(tag)]


def group_of(f: dict, d) -> str:
    cat, desig = f["cat"], f["desig"]
    if cat == "Building" and desig in ("Furniture", "Joy"):
        return "Furniture"
    if cat == "Building" and desig in ("Production",):
        return "Production"
    if cat == "Building" and desig in ("Power", "Temperature"):
        return "Power and temperature"
    if cat == "Building" and desig in ("Biotech", "Ideology", "Anomaly", "Odyssey"):
        return "Buildings of " + desig
    if cat == "Building" and desig:
        return "Defence, structure and other buildings"
    if cat == "Building":
        return "Ruins and found things of " + f["pack"]
    if cat == "Item":
        if d.find("ingestible") is not None:
            return "Food and drugs"
        if f["weapon"] or d.findall("weaponTags/li") or d.findall("weaponClasses/li"):
            return "Weapons"
        return "Items"
    return {"Plant": "Plants", "Filth": "Dirt and traces on the ground", "Style": "Styles of Ideology", "ground": "Floors and ground"}[cat]


ORDER = ["Furniture", "Production", "Power and temperature", "Defence, structure and other buildings", "Buildings of Biotech", "Buildings of Ideology", "Buildings of Anomaly",
         "Buildings of Odyssey", "Ruins and found things of Core", "Ruins and found things of Royalty", "Ruins and found things of Ideology", "Ruins and found things of Biotech",
         "Ruins and found things of Anomaly", "Ruins and found things of Odyssey", "Food and drugs", "Items", "Weapons", "Plants", "Dirt and traces on the ground",
         "Floors and ground", "Styles of Ideology", "Mechanoids and drones", "Mechanoids, old and worn out", "Entities and insects"]
SIDES = ((2, "south"), (1, "east"), (0, "north"))
HAIR_COLOURS = ("0.55,0.35,0.20", "0.20,0.17,0.15", "0.85,0.70,0.45", "0.62,0.25,0.12", "0.75,0.75,0.72")


def in_mod() -> set[str]:
    return {re.sub(r"^.*?/Textures/", "", str(p))[:-4].lower() for p in HERE.rglob("Textures/**/*.png")}


def things() -> list[dict]:
    """One row for each repainted thing that can stand on a map: its def, the copies to place and the room it takes."""
    import vanilla_repaint as V       # puts the census of the game's pictures on the path
    import census

    have = in_mod()
    if not have:
        raise SystemExit("COULD NOT LOOK: no picture stands in the mod (scratch_clone.py shape . --media src/RimMandrake/Repaint)")
    defs = {}
    for _pack, d in census.load_defs({"ThingDef", "TerrainDef"}):
        defs[d.tag, d.findtext("defName")] = d
    styled = {}
    for _pack, d in census.load_defs({"StyleCategoryDef"}):
        for li in d.findall("thingDefStyles/li"):
            styled.setdefault(li.findtext("styleDef"), li.findtext("thingDef"))
    out = []
    for f in V.read_census():
        if f["cat"] not in ("Building", "Item", "Plant", "Filth", "Style", "ground") or not f["pics"] or not all(p["key"].lower() in have for p in f["pics"]):
            continue
        name = f["names"][0]
        base = styled.get(name) if f["cat"] == "Style" else name
        d = defs.get(("TerrainDef" if f["cat"] == "ground" else "ThingDef", base))
        if d is None or NOT_ALONE.search(name):
            continue
        size = [int(v) for v in re.findall(r"\d+", d.findtext("size") or "")] or [1, 1]
        sides = {k.rsplit("_", 1)[-1] for k in (p["key"].lower() for p in f["pics"])} & {"north", "south", "east", "west"}
        turns = [r for r, s in ((2, "south"), (1, "east"), (0, "north"), (3, "west")) if s in sides] or [None]
        if sides and "south" not in sides:
            turns = [2] + turns
        if (d.findtext("rotatable") or "true").strip().lower() == "false":
            turns = [None]
        cats = [c for x in texts(d, "stuffCategories/li") for c in STUFFS.get(x, [])]
        limit = int(d.findtext("stackLimit") or 1)
        row = dict(name=name, base=base, cat=f["cat"], label=f["label"] or name, group=group_of(f, d), wall=(d.findtext("building/isAttachment") or "").lower() == "true", risky=bool(RISKY.search(name + " " + f["cls"]) or any(e.tag in ("conditionDef", "conditionToCause") for e in d.iter())), size=size, pack=f["pack"], copies=[],
                   marsh="WaterMarshy" in texts(d, "plant/wildTerrainTags/li"))
        draw = [max(float(size[0]), f["draw"][0]) + 2 * row["wall"], max(float(size[1]), f["draw"][1]) + 2 * row["wall"]]
        if f["cat"] == "ground":
            row.update(copies=[dict(w=4, h=4)])
        elif f["cat"] == "Item" and limit > 1:
            row["copies"] = [dict(n=n, w=1, h=1, stuff=None) for n in dict.fromkeys((1, max(1, limit // 2), limit))]
        elif f["cat"] in ("Plant", "Filth"):
            big = math.ceil(max(1.0, (f["grown"] or 1.0) * f["draw"][0]))
            row["copies"] = [dict(w=big, h=big) for _ in range(min(3, len(f["pics"])))]
        else:
            for i, stuff in enumerate(cats or [None]):
                for r in turns if i == 0 else turns[:1]:
                    w, h = (draw[1], draw[0]) if r in (1, 3) and f["cat"] != "Item" else draw
                    row["copies"].append(dict(rot=r, stuff=SHAPE.get(stuff), w=max(1, math.ceil(w)), h=max(1, math.ceil(h))))
            if len(row["copies"]) == 1 and "Random" in f["gc"]:
                row["copies"] = row["copies"] * min(3, len(f["pics"]))
        out.append(row)
    return out


def age_of_look(path: str, looks: list[str], ages: list[float]) -> float:
    """The age in years at which a pawn kind shows this look: the game gives each age of the race the look of the same number."""
    n = [x.lower() for x in looks].index(path)
    return ages[min(n, len(ages) - 1)] + (.5 if n + 1 >= len(ages) or ages[n + 1] - ages[n] > 1 else (ages[n + 1] - ages[n]) / 2)


def pawns() -> tuple[list[dict], list[dict]]:
    """One row for each repainted machine and entity (three pawns, one for each side), and one for each repainted hair and beard."""
    import vanilla_repaint as V
    import census
    have, defs = in_mod(), {}
    for _pack, d in census.load_defs({"ThingDef", "PawnKindDef", "HairDef", "BeardDef"}):
        defs[d.tag, d.findtext("defName")] = d
    rows, hairs = [], []
    for f in V.read_census():
        if f["cat"] not in ("Machine", "Entity", "Hair") or not f["pics"] or not all(p["key"].lower() in have for p in f["pics"]):
            continue
        name = f["names"][0]
        if f["cat"] == "Hair":
            kind = next((k for k in ("hair", "beard") if (k.title() + "Def", name) in defs), None)
            if kind:
                hairs.append(dict(name=name, kind=kind, label=defs[kind.title() + "Def", name].findtext("label") or name))
            continue
        kind = defs["PawnKindDef", name]
        race = defs["ThingDef", kind.findtext("race")]
        looks = texts(kind, "lifeStages/li/bodyGraphicData/texPath")
        ages = [float(x.findtext("minAge") or 0) for x in race.findall("race/lifeStageAges/li")] or [0.0]
        old = f["label"].endswith("old and worn out")
        size = max(1, math.ceil(max(f["draw"])))
        rows.append(dict(name=name, base=name, label=f["label"].split(",")[0], group="Entities and insects" if f["cat"] == "Entity" else "Mechanoids, old and worn out" if old else "Mechanoids and drones",
                         age=age_of_look(f["path"], looks, ages), copies=[dict(w=size, h=size, rot=r) for r, _ in SIDES]))
    return rows, sorted(hairs, key=lambda h: (h["kind"], h["label"]))


def tall(line: list[dict]) -> int:
    return max(c["h"] for c in line) + 1          # one free cell over a line


def blocks(copies: list[dict]) -> list[list[list[dict]]]:
    """A row's copies in lines that each fit across a board, the lines in blocks that each fit up one."""
    lines, out = [], []
    for c in copies:
        if not lines or sum(x["w"] + 1 for x in lines[-1]) + c["w"] + 1 > BOARD[0] - 1:
            lines.append([])
        lines[-1].append(c)
    for line in lines:
        if not out or sum(map(tall, out[-1])) + tall(line) + 1 > BOARD[1]:
            out.append([])
        out[-1].append(line)
    return out


def boards(rows: list[dict]) -> list[dict]:
    """The rows on boards of BOARD cells, group by group, tall things first, each on the first shelf with room. One free cell stands round each room."""
    out = []
    for g in ORDER:
        mine = []           # the boards of this group: dict(rows, shelves=[[z, high, x]])
        for r in sorted((r for r in rows if r["group"] == g), key=lambda r: (-max(c["h"] for c in r["copies"]), r["name"])):
            for block in blocks(r["copies"]):
                lw = max(sum(c["w"] + 1 for c in line) for line in block)
                high = sum(map(tall, block)) + 1          # one row of cells under it for the name
                wide = min(max(lw, math.ceil(len(r["label"]) * 0.17) + 1), BOARD[0] - 1)
                spot = next(((b, s) for b in mine for s in b["shelves"] if s[1] >= high and s[2] + wide <= BOARD[0]), None)
                if spot is None:
                    b = next((b for b in mine if sum(s[1] for s in b["shelves"]) + high <= BOARD[1]), None)
                    if b is None:
                        b = dict(group=g, rows=[], shelves=[])
                        mine.append(b)
                    spot = b, [sum(s[1] for s in b["shelves"]), high, 1]
                    b["shelves"].append(spot[1])
                b, s = spot
                z, at = BOARD[1] - s[0] - s[1] + 1, []
                up = z
                for line in block:
                    x = s[2]
                    for c in line:
                        at.append(dict(c, x=x, z=up))
                        x += c["w"] + 1
                    up += tall(line)
                b["rows"].append(dict(r, copies=at, lx=s[2], lz=z - 1, lw=lw))
                s[2] += wide
        for n, b in enumerate(mine):
            b["title"] = g + (" %d of %d" % (n + 1, len(mine)) if len(mine) > 1 else "")
        out += mine
    for n, b in enumerate(out):
        b["at"] = (4 + (n % ROW_OF_BOARDS) * STEP[0], 4 + (n // ROW_OF_BOARDS) * STEP[1])
    return out


def centre(x: int, z: int, size: list[int], rot: int | None) -> tuple[int, int]:
    """The cell to spawn at, so that the thing's own cells start at x, z (GenAdj.OccupiedRect turned about)."""
    w, h = size if rot in (None, 0, 2) else size[::-1]
    dx = 1 if rot in (2, 3) and w % 2 == 0 else 0
    dz = 1 if rot in (1, 2) and h % 2 == 0 else 0
    return x + (w - 1) // 2 + dx, z + (h - 1) // 2 + dz


def win(p) -> str:
    return subprocess.run(["wslpath", "-w", str(p)], capture_output=True, text=True, check=True, timeout=30).stdout.strip()


def many(ops: list[str], n: int = 120):
    for i in range(0, len(ops), n):
        yield ";".join(ops[i:i + n])


def middle_of_day(light: list[float]) -> int | None:
    """The hour in the middle of the longest bright stretch of the 24 hourly readings, which run in a ring; None: no hour is bright."""
    bright = [v is not None and v > .95 * max(x or 0 for x in light) and v > .3 for v in light]
    if not any(bright) or all(bright):
        return 0 if any(bright) else None
    runs = [(n, h) for h in range(24) if bright[h] and not bright[h - 1] for n in [next(k for k in range(1, 25) if not bright[(h + k) % 24])]]
    n, h = max(runs)
    return (h + n // 2) % 24


def at_noon(g, say) -> None:
    """The map in the light that the save has when he opens it: a new game starts at dawn, which colours every thing orange. With the mod and without it the light is the same."""
    g.call("jawa/fixed_sun", action="mode", mode="planet")
    start, light = g.call("jawa/time_clock")["ticksGame"], []
    for hour in range(24):
        g.call("jawa/time_set_ticks", ticks=start + 2500 * hour, timeException=True)
        light.append(g.call("jawa/fixed_sun", action="status")["maps"][0].get("glowNow"))
    noon = middle_of_day(light)
    say("light by the hour: %s; the brightest hour is %s" % (light, noon))
    g.call("jawa/time_set_ticks", ticks=start + 2500 * (noon or 0), timeException=True)


def keep(g, name: str, say) -> None:
    g.call("jawa/kill_hostiles")
    g.call("jawa/calm_profile", action="leave", driver="repaint_live")
    g.call("rimworld/pause_game", pause=True)
    say("save: %s" % brief(g.call("rimworld/save_game", saveName=name, _timeout=280)))


def new_map(g, whole: str, say) -> bool:
    """A new paused map, empty and in fixed light in the rect `whole`."""
    if g.call("jawa/map_info").get("success"):          # the new map starts from the main menu only
        g.call("rimworld/go_to_main_menu", _timeout=280)
        time.sleep(20)           # wait-for: the menu after the old map is gone
    r = g.call("rimworld/start_debug_game_ready", _timeout=280)
    for _ in range(60):
        info = g.call("jawa/map_info")
        if info.get("success"):
            break
        time.sleep(5)            # wait-for: the next look at whether the new map is there
    else:
        say("UNMEASURED: no map: %s" % json.dumps(r)[:300])
        return False
    g.call("rimworld/pause_game", pause=True)
    say("map: %s" % json.dumps(info)[:300])
    say("calm: %s" % json.dumps(g.call("jawa/calm_profile", action="arm", driver="repaint_live", minutes=120, spec='{"clear": true}'))[:200])
    g.call("jawa/kill_hostiles")
    g.call("jawa/first_exception", action="arm", label="repaint boards")
    g.call("jawa/set_roof_batch", ops="None:" + whole, _timeout=280)
    g.call("jawa/clear_area", rect=whole, dryRun=False, _timeout=280)
    say("steam geysers and other things that cannot be destroyed, taken off the map: %s" % g.call(
        "jawa/static_call", type="JawaBench.BridgeTools.JawaBenchStageUndestroyables", method="DespawnUndestroyables", args="current").get("result"))
    g.call("jawa/set_terrain_batch", ops="Soil:" + whole, clearOverlays=True, _timeout=280)
    g.call("jawa/set_fog", action="unfogAll")
    at_noon(g, say)
    return True


def whole_of(bs: list[dict]) -> str:
    return "2,2,%d,%d" % (min(max(b["at"][0] for b in bs) + STEP[0], 246), min(max(b["at"][1] for b in bs) + STEP[1], 246))


def stage(g, bs: list[dict], out: Path, save: str | None) -> int:
    said = []

    def say(s):
        said.append(s)
        print(s, flush=True)
    whole = whole_of(bs)
    if not new_map(g, whole, say):
        return 2
    ground, under, walls, plants, builds, items, labels = [], [], [], [], defaultdict(list), defaultdict(list), []
    for b in bs:
        ox, oz = b["at"]
        floor = {"Plants": "SoilRich", "Floors and ground": "Soil"}.get(b["group"], "Concrete")
        ground.append("%s:%d,%d,%d,%d" % (floor, ox, oz, *BOARD))
        labels.append("%d|%d|%s||#ffffff|medium" % (ox + BOARD[0] // 2, oz + BOARD[1], b["title"]))
        for r in b["rows"]:
            labels.append("%d|%d|%s||#ffd27f|tiny" % (ox + r["lx"] + r["lw"] // 2, oz + r["lz"], r["label"][:34]))
            for c in r["copies"]:
                x, z = ox + c["x"], oz + c["z"]
                if r["base"] == "Substructure":
                    under.append("%s:%d,%d,4,4" % (r["base"], x, z))
                elif r["cat"] == "ground":
                    ground.append("%s:%d,%d,4,4" % (r["base"], x, z))
                elif r["cat"] == "Plant":
                    if r["marsh"]:        # a water plant grows on no other ground
                        ground.append("Marsh:%d,%d,%d,1" % (x, z, c["w"]))
                    plants.append("%s:%d,%d" % (r["base"], x + c["w"] // 2, z))
                elif r["cat"] in ("Item", "Filth"):
                    items[c.get("stuff")].append("%s:%d,%d,%d" % (r["base"], x + (c["w"] - 1) // 2, z + (c["h"] - 1) // 2, c.get("n", 1)))
                else:
                    pad = ((c["w"] - (r["size"][::-1] if c["rot"] in (1, 3) else r["size"])[0]) // 2, (c["h"] - (r["size"][::-1] if c["rot"] in (1, 3) else r["size"])[1]) // 2)
                    cx, cz = centre(x + pad[0], z + pad[1], r["size"], c["rot"])
                    if r["wall"]:         # a wall lamp hangs on the wall that it looks away from; without one the game throws in each frame
                        walls.append("Wall:%d,%d" % (cx + (0, 1, 0, -1)[c["rot"] or 0], cz + (1, 0, -1, 0)[c["rot"] or 0]))
                    builds[c["stuff"], r["name"] if r["cat"] == "Style" else None].append("%s:%d,%d,%d" % (r["base"], cx, cz, c["rot"] or 0))
    for ops in many(ground):
        say("ground: %s" % brief(g.call("jawa/set_terrain_batch", ops=ops, clearOverlays=True, _timeout=280)))
    for ops in many(under):
        say("foundation: %s" % brief(g.call("jawa/set_terrain_batch", ops=ops, layer="foundation", _timeout=280)))
    for ops in many(walls):
        say("walls: %s" % brief(g.call("jawa/build_batch", ops=ops, stuff="BlocksMarble", readBack=0, _timeout=280)))
    for turn in range(3):        # an archotech ruin grows plants round itself and a flesh sack drops slime: what they keep out comes in after a clearing
        again = defaultdict(list)
        for (stuff, style), ops in sorted(builds.items(), key=str):
            for o in many(ops):
                a = dict(ops=o, faction="player", quality="Normal", readBack=0, refuseIfDisplaces=True)
                a.update({k: v for k, v in (("stuff", stuff), ("style", style)) if v})
                r = g.call("jawa/build_batch", _timeout=280, **a)
                say("build %s %s: %s" % (stuff or "", style or "", brief(r)))
                again[stuff, style] += [f["op"] for f in r.get("failed") or [] if "refuseIfDisplaces" in f["why"]]
        g.call("jawa/destroy_batch", rects=whole, categories="Plant,Filth", _timeout=280)
        builds = {k: v for k, v in again.items() if v}
        if not builds:
            break
    for stuff, ops in items.items():
        for o in many(ops):
            say("items %s: %s" % (stuff or "", brief(g.call("jawa/spawn_batch", _timeout=280, ops=o, **({"stuff": stuff} if stuff else {})))))
    for o in many(plants):
        r = g.call("jawa/set_plants", ops=o, growth=1.0, clearFirst=False, _timeout=280)
        dirty = {(c["x"], c["z"]) for c in r.get("rejectedCells") or [] if "polluted" in c["reason"]}
        for x, z in dirty:
            g.call("jawa/set_pollution", rect="%d,%d,1,1" % (x, z))
        if dirty:
            say("plants on polluted ground: %s" % brief(g.call("jawa/set_plants", ops=";".join(q for q in o.split(";") if tuple(map(int, q.split(":")[1].split(","))) in dirty), growth=1.0, clearFirst=False, _timeout=280)))
        say("plants: %s" % brief(r))
    say("commit: %s" % brief(g.call("jawa/map_commit", _timeout=280)))
    g.call("jawa/review_label", action="clear")
    for i in range(0, len(labels), 120):
        g.call("jawa/review_label", action="add", tag="repaint", ops="\n".join(labels[i:i + 120]))
    pictures(g, bs, out, say)
    say("first exception: %s" % json.dumps(g.call("jawa/first_exception", action="read"))[:3000])
    if save:
        keep(g, save, say)
    (out / "stage_log.txt").write_text("\n".join(said) + "\n")
    return 0


HAIR_AT = (6, 200, 20, 4)           # the first pawn's cell x, z; how many stand in a line; the cells between two


def stage_pawns(g, out: Path) -> int:
    """The machines and entities on boards, each from three sides, and one sheet with every hair and beard on a person from three sides."""
    from PIL import Image, ImageDraw, ImageFont
    said = []

    def say(s):
        said.append(s)
        print(s, flush=True)
    rows, hairs = pawns()
    bs = boards(rows)
    x0, z0, line, gap = HAIR_AT
    if max(b["at"][1] for b in bs) + STEP[1] > z0 - gap * (len(hairs) // line):
        raise SystemExit("the boards and the people do not fit one map")
    if not new_map(g, "2,2,246,246", say):
        return 2
    g.call("jawa/set_terrain_batch", ops="Concrete:2,2,246,246", clearOverlays=True, _timeout=280)
    for b in bs:
        ops = ["id=%d_%d|kind=pawn|x=%d|z=%d|def=%s|rot=%d|faction=player" % (n, c["rot"], b["at"][0] + c["x"] + c["w"] // 2, b["at"][1] + c["z"] + c["h"] // 2, r["name"], c["rot"])
               for n, r in enumerate(b["rows"]) for c in r["copies"]]         # by number: one kind stands three times on a board, once for each of its ages
        got = g.call("jawa/artboard_stage", phase="subjects", ops="\n".join(ops), killHostiles=False, _timeout=280).get("ops") or []
        say("%s: %d of %d pawns stand; not: %s" % (b["title"], sum(bool(o.get("ok")) for o in got), len(ops), json.dumps([(o.get("id"), o.get("error")) for o in got if not o.get("ok")])[:600]))
        for o in got:
            if o.get("ok"):
                r = g.call("jawa/set_pawn_age", pawn=o["thingId"], biologicalYears=b["rows"][int(o["id"].split("_")[0])]["age"], allowBackwards=True)
                if not r.get("success"):
                    say("age of %s: %s" % (o["id"], json.dumps(r)[:200]))
        for turn, side in SIDES:             # a birthday turns a pawn about
            who = ",".join(o["thingId"] for o in got if o.get("ok") and o["id"].endswith("_%d" % turn))
            if who:
                g.call("jawa/set_pawn_rotation", pawnId=who, dir=side)
    pictures(g, bs, out, say)
    ops = ["id=%s|kind=pawn|x=%d|z=%d|def=Colonist|rot=2|faction=player" % (h["name"], x0 + gap * (n % line), z0 - gap * (n // line)) for n, h in enumerate(hairs)]
    got = {o["id"]: o for o in g.call("jawa/artboard_stage", phase="subjects", ops="\n".join(ops), killHostiles=False, _timeout=280).get("ops") or [] if o.get("ok")}
    say("people: %d of %d stand" % (len(got), len(hairs)))
    for n, h in enumerate(hairs):
        if h["name"] not in got:
            continue
        who = got[h["name"]]["thingId"]
        style = dict(hair=h["name"], beard="NoBeard") if h["kind"] == "hair" else dict(hair="Shaved", beard=h["name"])
        for tool, a in (("jawa/pawn_gear", dict(pawn=who, action="clear", clearWhat="apparel")), ("jawa/pawn_gear", dict(pawn=who, action="wear", **{"def": "Apparel_BasicShirt"})),
                        ("jawa/set_pawn_style", dict(pawnId=who, hairColor=HAIR_COLOURS[n % len(HAIR_COLOURS)], bodyType="Male", **style))):
            r = g.call(tool, **a)
            if not r.get("success"):
                say("%s %s: %s" % (tool, h["name"], json.dumps(r)[:250]))
    ppc, lines, shots = 80, (len(hairs) + line - 1) // line, {}
    for _turn, side in SIDES:
        g.call("jawa/set_pawn_rotation", pawnId=",".join(o["thingId"] for o in got.values()), dir=side)
        raw = out / ("raw_hair_%s.png" % side)
        for k in range(lines):
            r = g.call("jawa/artboard_capture", x=x0 - 1, z=z0 - gap * k - 1, w=gap * line, h=3, ppc=ppc, frames=6, path=win(out) + "\\" + raw.name, _timeout=120)
            if not raw.is_file():
                say("NO PICTURE of the hair, line %d, %s: %s" % (k, side, json.dumps(r)[:300]))
                continue
            shots[k, side] = Image.open(raw).convert("RGB").copy()
            raw.unlink()
    font, big, cols, cw, ch = ImageFont.truetype("DejaVuSans.ttf", 13), ImageFont.truetype("DejaVuSans.ttf", 24), 7, 3 * 92 + 8, 156
    per = cols * 7
    for page in range((len(hairs) + per - 1) // per):
        part = list(enumerate(hairs))[page * per:(page + 1) * per]
        title = "Hair and beards on people %d of %d" % (page + 1, (len(hairs) + per - 1) // per)
        im = Image.new("RGB", (cols * cw, 36 + ch * ((len(part) + cols - 1) // cols)), (24, 24, 24))
        d = ImageDraw.Draw(im)
        d.text((10, 3), title, fill="white", font=big)
        for i, (n, h) in enumerate(part):
            x, y = (i % cols) * cw, 36 + (i // cols) * ch
            for j, (_turn, side) in enumerate(SIDES):
                shot = shots.get((n // line, side))
                if shot:
                    mid = int((1.5 + gap * (n % line)) * ppc)
                    im.paste(shot.crop((mid - 58, 44, mid + 58, 210)).resize((92, 132), Image.LANCZOS), (x + j * 92, y + 20))
            d.text((x + 4, y + 2), h["label"] + (" (beard)" if h["kind"] == "beard" else ""), fill="white", font=font)
        im.save(out / ("%02d_%s.png" % (len(bs) + page, re.sub(r"\W+", "_", title).lower())))
    say("first exception: %s" % json.dumps(g.call("jawa/first_exception", action="read"))[:3000])
    (out / "stage_log_pawns.txt").write_text("\n".join(said) + "\n")
    return 0


def folders() -> dict[str, int]:
    """{def: how many pictures its folder has in the game} for each repainted thing that draws a folder of pictures."""
    import vanilla_repaint as V
    have = in_mod()
    turned = lambda k: re.sub(r"_(north|south|east|west)$", "", k)          # a rusted car: 5 cars, each from 3 sides, are 5 graphics
    return {f["names"][0]: len({turned(p["key"].lower()) for p in f["pics"]}) for f in V.read_census() if f["cat"] in ("Building", "Item", "Plant") and f["gc"] in ("Graphic_StackCount", "Graphic_MealVariants", "Graphic_Random")
            and len(f["pics"]) > 1 and all(p["key"].lower() in have and "/" in p["key"][len(f["path"]):] for p in f["pics"])}


def count_faults(said: str, want: dict[str, int]) -> list[str]:
    """What is wrong in the answer of OnePictureOnce.Count: a thing that draws more or fewer pictures than its folder has names, or that gave no count."""
    got = dict(x.split("=", 1) for x in said.split())
    out = []
    for name, n in want.items():
        drawn = got.get(name, "none").split("/")[0]
        if drawn != str(n):
            out.append("%s: the folder has %d pictures, the game draws %s" % (name, n, drawn))
    return out


def held_faults(said: str) -> list[str]:
    """What is wrong in the answer of HeldPictures.Report: a button or a material that still holds the picture that the game took before the mods were loaded."""
    m = re.match(r"renewed fields=(\d+) materials=(\d+) left=(\d+)(.*)", said)
    if not m:
        return ["no answer about the pictures that the game holds from its start: %r" % said[:200]]
    if m[1] == m[2] == "0":
        return ["nothing was renewed at the start; the game takes at least the button Draft before the mods are loaded"]
    return ["still the game's own picture: " + x for x in m[4].split()]


def prove(g, out: Path, each: int = 14) -> int:
    """For the base game and each expansion: the game writes out the picture it holds at our path; that picture must be ours and not its own."""
    import numpy as np
    import random
    import repaint_mod as M
    import vanilla_repaint as V
    from PIL import Image
    by, bad, rows = defaultdict(list), 0, []
    for f in V.read_census():
        for p in f["pics"]:
            rel, pack = M.rel_of(p["file"]), M.pack_of(p["file"])
            mine = HERE / M.PACKS.get(pack, "?") / "Textures" / rel
            if pack in M.PACKS and mine.is_file():
                by[pack].append((f["cat"], rel, mine, p["file"]))
    room = out / "taken"
    room.mkdir(exist_ok=True)
    pick = random.Random(7)
    for pack in M.PACKS:
        cats = defaultdict(list)
        for x in by[pack]:
            cats[x[0]].append(x)
        chosen = []
        while len(chosen) < min(each, len(by[pack])):
            for c in sorted(cats):
                if cats[c] and len(chosen) < each:
                    chosen.append(cats[c].pop(pick.randrange(len(cats[c]))))
        for _cat, rel, mine, theirs in chosen:
            dst = room / (pack + "_" + rel.replace("/", "_"))
            dst.unlink(missing_ok=True)          # one that an earlier run left is no proof of this one
            r = g.call("jawa/texture_export", texPath=rel[:-4], path=win(room) + "\\" + dst.name, overwrite=True)
            if not dst.is_file():
                rows.append("COULD NOT LOOK  %s  %s: %s" % (pack, rel, json.dumps(r)[:200]))
                bad += 1
                continue
            flat = []
            for p in (dst, mine, theirs):
                a = np.asarray(Image.open(p).convert("RGBA").resize((128, 128), Image.BOX)).astype(float)
                flat.append(a[..., :3] * a[..., 3:] / 255)
            ours, game = abs(flat[0] - flat[1]).mean(), abs(flat[0] - flat[2]).mean()
            good = Image.open(dst).size == Image.open(mine).size and ours < 4 and ours < game
            bad += not good
            rows.append("%s  %s  %s  from ours %.2f, from the game's own %.2f, %s" % ("TAKEN    " if good else "NOT TAKEN", pack, rel, ours, game, r.get("format")))
    want = folders()
    if not by or not want:
        print("COULD NOT LOOK: no picture stands in the mod (a deploy takes the media out of a slim clone: scratch_clone.py shape . --media src/RimMandrake/Repaint)")
        return 2
    names, said = list(want), ""
    for i in range(0, len(names), 60):
        r = g.call("jawa/static_call", type="RimMandrake.Repaint.OnePictureOnce", method="Count", args=" ".join(names[i:i + 60]))
        said += " " + str(r.get("result", "")).strip().strip('"')
    wrong = count_faults(said, want)
    rows += ["", "folders of pictures: %d things, %d wrong" % (len(want), len(wrong))] + wrong + ["def=drawn/found: " + said.strip()]
    held = str(g.call("jawa/static_call", type="RimMandrake.Repaint.HeldPictures", method="Report", args="").get("result", "")).strip().strip('"')
    old = held_faults(held)
    rows += ["", "pictures that the game held before the mods were loaded: %s" % held[:200]] + old
    mem = g.call("jawa/texture_memory", packageIds="mandrake.rm.repaint", limit=3)
    rows += ["", "video memory: %s" % json.dumps({k: v for m in mem.get("mods", []) for k, v in m.items() if k != "top"}), "all textures: %s" % json.dumps(mem.get("totals"))]
    (out / "taken.txt").write_text("\n".join(rows) + "\n")
    print("\n".join(rows))
    return 1 if bad or wrong or old else 0


def brief(r: dict) -> str:
    keep = {k: v for k, v in r.items() if k in ("success", "placed", "survived", "spawned", "failed", "planted", "rejected", "cellsFailedVerify", "error", "message", "rejectedCells",
                                                "errors", "destroyed", "destroyedCount", "failures", "path", "saveName") and v not in (None, [], 0, "")}
    return json.dumps(keep)[:1500]


def pictures(g, bs: list[dict], out: Path, say) -> None:
    from PIL import Image, ImageDraw, ImageFont
    font, big = (ImageFont.truetype("DejaVuSans.ttf", s) for s in (14, 24))
    for n, b in enumerate(bs):
        raw = out / ("raw_%02d.png" % n)
        r = g.call("jawa/artboard_capture", x=b["at"][0], z=b["at"][1], w=BOARD[0], h=BOARD[1], ppc=PPC, frames=6, path=win(out) + "\\" + raw.name, _timeout=120)
        if not raw.is_file():
            say("NO PICTURE of %s: %s" % (b["title"], json.dumps(r)[:300]))
            continue
        im = Image.open(raw).convert("RGB")
        d = ImageDraw.Draw(im)
        for row in b["rows"]:
            d.text((row["lx"] * PPC + 4, im.height - (row["lz"] + 1) * PPC + 12), row["label"], fill="white", font=font, stroke_width=3, stroke_fill="black")
        top = Image.new("RGB", (im.width, im.height + 36), (24, 24, 24))
        top.paste(im, (0, 36))
        ImageDraw.Draw(top).text((10, 3), b["title"], fill="white", font=big)
        top.save(out / ("%02d_%s.png" % (n, re.sub(r"\W+", "_", b["title"]).lower())))
        raw.unlink()
    say("pictures: %d boards in %s" % (len(bs), out))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("act", choices=("plan", "prove", "stage", "pawns"))
    ap.add_argument("--game")
    ap.add_argument("--out")
    ap.add_argument("--save")
    ap.add_argument("--boards", help="only the boards whose title holds this word")
    a = ap.parse_args()
    if a.act == "plan":
        rows = things()
        bs = boards(rows)
        for b in bs:
            print("%-52s %3d things %3d copies at %s" % (b["title"], len(b["rows"]), sum(len(r["copies"]) for r in b["rows"]), b["at"]))
        print("%d things, %d boards, the last ends at z = %d" % (len(rows), len(bs), max(b["at"][1] for b in bs) + BOARD[1]))
        print("leave before the save: " + ", ".join(r["name"] for r in rows if r["risky"]))
        return 0
    if not a.game or not a.out:
        ap.error("%s needs --game and --out" % a.act)
    from stage_draw_order_live import Game
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    g = Game(a.game)
    if a.act == "prove":
        return prove(g, out)
    if a.act == "pawns":
        return stage_pawns(g, out)
    bs = boards(things())
    if a.boards:
        bs = [b for b in bs if a.boards.lower() in b["title"].lower()]
    if a.save:
        for b in bs:
            b["rows"] = [r for r in b["rows"] if not r["risky"]]
    return stage(g, bs, out, a.save)


if __name__ == "__main__":
    sys.exit(main())
