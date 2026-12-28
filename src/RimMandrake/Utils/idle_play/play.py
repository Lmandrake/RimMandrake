#!/usr/bin/env python3
"""play.py: one play of one mod list on one headless game: a fed colony on one biome, some days at top speed, a raid, one of each
thing that the mods bring, a save and a load. Every reading of it goes into one dictionary, the row of the table.

The colony cannot starve or freeze to death by itself (the companion's time exception), it is named, and no autosave falls due: a play
that ends so says nothing about a mod.
"""
import glob
import json
import os
import re
import time
import xml.etree.ElementTree as ET

import game as G

DAY = 60000
SIZE = 200
CHUNK = 15000                       # ticks between two readings of the log: the game keeps 200 messages (Verse.Log's queue)
STOPS = "modal_stuck"               # what ends a stretch early. A death is the game's life: new colonists come at the day's start
CREW = 5
LAST = 45000                        # ticks of the last day: the client counts every tick to its line of 10 days, the timing's too
NO_GAME = "NO NEW GAME"
STARTS = 8                          # tries of a new game: a fault that stops half of the starts stops all eight in 1 of 256
START_MS = 60000                    # the first look at a start: its exception came 3 s after it (2026-12-27), and a slow start is waited for
MAX_DAYS = 10                       # one colony plays no more (the user, 2026-12-25: "NEVER do a long wait like that.")
# The headless game draws nothing and says so; those lines are the machine's and no mod's.
STUB = re.compile(r"Stub! You may not|Brutal Graphics|is not supported yet; affected draws|probably needs a StaticConstructorOnStartup|"
                  r"\(id only\) did not load any content")
OURS_NOT = re.compile(r"^(Verse|RimWorld|UnityEngine|Unity|System|HarmonyLib|Waylith|RimWorldWaylith|MonoMod|Mono|JawaBench\w*|"
                      r"RimBridge\w*|Lib|LudeonTK|Steamworks|KTrie|DelaunatorSharp)\b")
STUFF = {"Metallic": "Steel", "Stony": "BlocksGranite", "Woody": "WoodLog", "Fabric": "Cloth", "Leathery": "Leather_Plain"}


# budget: danger=a bridge that died in a call holds the game for good; longest=240 s (a whole ten-day play of WeepingStones alone, NomadH3
# 2026-12-27, so no call of it took longer). One number for each call that works long: a map, a save, a quarter day
LONG_S = 2600
LONG_MS = (LONG_S - 100) * 1000     # the companion's own limit in the same call, so that its word comes back first


def signature(text):
    """One message without its numbers, its ids and the name of the thing that ticked, so that the same fault on another day is the same
    line. A failed tick says nothing of its place, so the method where it failed stands in the line."""
    line = next((x for x in str(text).splitlines() if x.strip()), "").strip()
    m = re.match(r"Exception ticking .+ \(at (?=\()", line)
    if m:
        line = "Exception ticking a thing (at " + line[m.end():]
        at = re.search(r"^ +at ([\w.+`<>]+)", str(text), re.M)
        line = "%s in %s: %s" % (line.partition(" (at ")[0], at.group(1) if at else "?", line.partition(")): ")[2] or line)
    line = re.sub(r"\b[0-9a-f]{8,}\b", "#", line)
    return re.sub(r"\d+(\.\d+)?", "#", line)[:220]


def frames(stack):
    """-> the methods of mods in one stack, nearest first (a patch reads by the class that holds it)."""
    out = []
    for x in stack.splitlines():
        m = re.match(r"\s*(?:at\s+)?([A-Za-z_][\w.+`<>]*[.:]+[\w.<>`|]+)\s*\(", x)
        if m and not OURS_NOT.match(m.group(1)) and m.group(1) not in out:
            out.append(m.group(1))
    return out[:6]


MESSAGE = re.compile(r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d+ +(INFO|WARN|ERROR) \[\w+\] ", re.M)


def file_messages(text):
    """-> [(kind, text, 1, stack)] of the errors and warnings in a headless game's log file: each message starts with its time and level,
    and its stack follows, indented by four."""
    out, marks = [], list(MESSAGE.finditer(text))
    for m, nxt in zip(marks, [x.start() for x in marks[1:]] + [len(text)]):
        if m.group(1) != "INFO":
            body, _, stack = text[m.end():nxt].partition("\n    at ")
            out.append(({"WARN": "Warning", "ERROR": "Error"}[m.group(1)], body.strip(), 1, (body[:1200] + "\n    at " + stack)[:6000]))
    return out


def of_the_bridge(stack):
    """True when a call of the bridge raised it. A tick that the bridge drives also has the bridge at the foot of its stack, so a message
    out of a tick, or one with a mod's method in it, stays the mods'."""
    return bool(re.search(r"JawaBench\.|RimBridgeServer\.", stack)) and "DoSingleTick" not in stack and not frames(stack)


class Log:
    """The game's messages since the last look: errors and warnings by signature, each with its count, its days and its first stack."""

    def __init__(self, g):
        self.g, self.at, self.seen = g, 0, {}
        self.start_errors = []

    def look(self, day):
        """-> how many errors are new to this play. Reads the queue, then empties it and lifts the game's own cap on messages."""
        r = self.g.call("jawa/drain_log", limit=400, errorsOnly=True)
        if not r.get("success"):
            raise G.Fault("COULD NOT LOOK at the log: %s" % str(r)[:200])
        self.g.sc("Verse.Log", "Clear")
        self.g.sc("Verse.Log", "ResetMessageCount")
        text, path = "", self.g.log()
        if os.path.isfile(path):
            with open(path, "rb") as fh:
                size = os.path.getsize(path)
                fh.seek(self.at if self.at <= size else 0)
                text = fh.read().decode("utf-8", "replace")
                self.at = fh.tell()
        # The game's queue holds 200 messages, and a long list says more than that while it loads: the start is read from the log file.
        told = file_messages(text) if day == "start" and text else [
            (str(m.get("type")), str(m.get("text") or ""), int(m.get("repeats") or 1), None) for m in r.get("messages") or []]
        new = 0
        for kind, body, times, stack in told:
            if kind not in ("Error", "Warning") or STUB.search(body):
                continue
            if day == "start of a game" and kind == "Error" and body.startswith("Exception from asynchronous event"):
                self.start_errors.append(body[:1500])
            key = kind + " " + signature(body)
            row = self.seen.get(key)
            if row is None:
                new += kind == "Error"
                if stack is None:
                    i = text.find(body[:300])
                    stack = "\n".join(text[i:i + 6000].splitlines()[:60]) if i >= 0 else ""
                    stack = (stack or body).split("\n\n")[0]
                row = self.seen[key] = {"kind": kind, "sig": signature(body), "ours": of_the_bridge(stack), "text": body[:1500], "count": 0,
                                        "days": [], "stack": stack[:3500], "frames": frames(stack or body)}
            row["count"] += times
            if day not in row["days"]:
                row["days"].append(day)
        return new

    def rows(self):
        return sorted(self.seen.values(), key=lambda r: (r["kind"] != "Error", -r["count"]))


# -------------------------------------------------------------------- what a mod brings
def brings(folder):
    """-> {"PawnKindDef": [...], "ThingDef": [...]} that the folder's Defs name; a file that does not parse is named under "bad"."""
    out = {"PawnKindDef": [], "ThingDef": [], "bad": []}
    for f in sorted(glob.glob(os.path.join(folder, "**", "Defs", "**", "*.xml"), recursive=True)):
        try:
            root = ET.parse(f).getroot()
        except (ET.ParseError, OSError) as e:
            out["bad"].append("%s: %s" % (os.path.relpath(f, folder), e))
            continue
        for d in root:
            n = d.findtext("defName")
            if isinstance(d.tag, str) and d.tag in out and n and str(d.get("Abstract")).lower() != "true":
                out[d.tag].append(n.strip())
    return out


# -------------------------------------------------------------------- the site and the colony
def fresh(g, log):
    """A new debug game, paused at its first ticks -> why each earlier start failed, []. `start_debug_game_ready` waits its whole time when a
    game is still loaded, so the old one goes first. A mod's fault may stop only some starts (the first colonists are drawn by
    chance), so an exception of the start gets STARTS tries."""
    failed = []

    if g.call("rimworld/get_game_info", _timeout=LONG_S).get("status") == "game_loaded":
        g.call("rimworld/go_to_main_menu", _timeout=LONG_S)
    while True:
        before = len(log.start_errors)
        r = g.call("rimworld/start_debug_game_ready", _timeout=LONG_S, readiness="playable", timeoutMs=START_MS, pauseIfNeeded=True)
        for _ in range(LONG_S // 5):
            if r.get("success") or g.call("rimworld/get_game_info", _timeout=LONG_S).get("status") == "game_loaded":
                return failed
            log.look("start of a game")
            if len(log.start_errors) > before:
                failed.append(log.start_errors[-1])
                break
            time.sleep(5)
        else:
            raise G.Fault("no new game: %s" % json.dumps(r)[:400])
        if len(failed) >= STARTS:
            return failed


def ok(r, what):
    if not (isinstance(r, dict) and r.get("success")):
        raise G.Fault("%s: %s" % (what, json.dumps(r)[:400]))
    return r


def site(g, biome, temp=18, rain=1200, size=SIZE):
    """A colony of the player's on a new map of `biome`, and the debug start's own colony gone -> {"map", "tile"}."""
    home = 0
    for _ in range(24):             # right after the start the first map is not there yet: the tile reads 0
        home = g.call("jawa/map_info").get("tile", 0) or 0
        if home > 0:
            break
        time.sleep(2)
    if home <= 0:
        raise G.Fault("the debug start gave no map")
    tile = None
    for t in range(home + 40, home + 1200, 7):
        row = (g.call("jawa/world_tile_get", tiles=str(t)).get("tiles") or [{}])[0]
        if row.get("waterCovered") or row.get("biome") in (None, "Ocean", "Lake", "SeaIce"):
            continue
        s = g.call("jawa/tile_settleable", tiles=str(t))
        if '"settleable": true' in json.dumps(s) or s.get("settleableCount") == 1:
            tile = t
            break
    if tile is None:
        raise G.Fault("no tile near the first colony can be settled")
    ok(g.call("jawa/world_tile_set", tiles=str(tile), biome=biome, temperature=float(temp), rainfall=float(rain), elevation=257.0,
              hilliness="Flat", swampiness=0.0, readBack=1), "the tile did not take the biome %s" % biome)
    g.call("jawa/world_mutators_set", action="clear", tiles=str(tile))
    g.call("jawa/world_commit")
    ok(g.call("jawa/colony_found", tile=tile, faction="Player"), "no colony on tile %s" % tile)
    g.sc("Verse.Prefs", "set_AutosaveIntervalDays", "10000")
    g.call("jawa/name_colony")
    r = ok(g.call("jawa/world_tile_map_generate", _timeout=LONG_S, tile=tile, sizeX=size, sizeZ=size), "the map of %s did not generate" % biome)
    mid = r.get("mapId")
    ok(g.call("jawa/set_current_map", mapId=mid), "the new map is not current")
    at = [o.get("id") for o in (g.call("jawa/world_objects_get", tiles=str(home), limit=5).get("objects") or []) if o.get("id") is not None]
    gone = g.call("jawa/settlement_remove", _timeout=LONG_S, settlementId=at[0], force=True, dryRun=False) if at else {"no settlement on": home}
    return {"map": mid, "tile": tile, "firstColonyGone": bool(gone.get("success")), "note": None if gone.get("success") else str(gone)[:300]}


def settle(g, size=SIZE):
    """A stone house with beds, food for twice the days, medicine, wood and arms, and five colonists -> what of it stands."""
    c = size // 2
    note = {}
    g.call("jawa/set_terrain_batch", ops="Soil:%d,%d,40,40" % (c - 20, c - 20))
    g.call("jawa/clear_area", _timeout=LONG_S, rect="%d,%d,40,40" % (c - 20, c - 20), dryRun=False)
    r = g.call("jawa/make_empty_room", rect="%d,%d,13,11" % (c - 6, c - 5), stuffDef="BlocksGranite", floorDef="Concrete")
    note["room"] = bool(r.get("success"))
    beds = ";".join("Bed:%d,%d" % (c - 4 + 2 * i, c + 2) for i in range(5))
    g.call("jawa/spawn_batch", ops=beds, stuff="WoodLog")
    food = ";".join("MealSurvivalPack:%d,%d,10" % (c - 5 + i % 11, c - 4 + i // 11) for i in range(22))
    r = g.call("jawa/spawn_batch", ops=food + ";MedicineIndustrial:%d,%d,25;WoodLog:%d,%d,75;WoodLog:%d,%d,75;Steel:%d,%d,75;ComponentIndustrial:%d,%d,20"
               % (c - 5, c - 1, c - 4, c - 1, c - 3, c - 1, c - 2, c - 1, c - 1, c - 1))
    note["stores"] = r.get("success")
    if not r.get("success"):
        note["storesSaid"] = json.dumps(r)[:300]
    note["colonists"] = crew(g, CREW, size)
    return note


def crew(g, n, size=SIZE):
    """n armed colonists in the house -> how many came."""
    c = size // 2
    r = ok(g.call("jawa/spawn_pawn", kindDef="Colonist", x=c, z=c, faction="PlayerColony", count=n), "no colonists")
    came = r.get("pawns") or r.get("spawned") or []
    for p in came if isinstance(came, list) else ():
        g.call("jawa/pawn_gear", action="equip", pawn=(p.get("id") or p.get("thingId")) if isinstance(p, dict) else p,
               **{"def": "Gun_BoltActionRifle"})
    return r.get("count") or (len(came) if isinstance(came, list) else came)


def advance(g, ticks):
    """-> the companion's own reading of the stretch."""
    r = g.call("jawa/safe_advance", _timeout=LONG_S, ticks=ticks, timeException=True, stopOn=STOPS, timeoutMs=LONG_MS)
    if not isinstance(r, dict) or "executed" not in r:
        raise G.Fault("the game did not go on: %s" % str(r)[:300])
    return r


def heap(g):
    r = g.call("jawa/heap_census", _timeout=LONG_S, action="floor")
    return {k: r.get(k) for k in ("usedMB", "oldGamesAlive", "oldMapsAlive")}


def pawns(g):
    r = g.call("jawa/pawn_census", limit=500)
    ps = r.get("pawns") or []
    return {"all": r.get("totalSelected"), "colonists": sum(1 for p in ps if p.get("isColonist") and not p.get("dead")),
            "downed": sum(1 for p in ps if p.get("isColonist") and p.get("downed")),
            "jobs": sorted({(p.get("job") or {}).get("def") or "none" for p in ps if p.get("isColonist")})}


def parade(g, folders, size=SIZE, most=40, turn=0):
    """One of each creature and each building that the mods under test bring, away from the house -> what came and what did not. When they
    bring more than `most` of a sort, a play takes every n-th of them and `turn` says which: three plays see three different samples."""
    kinds, things = [], []
    for f in folders:
        b = brings(f)
        kinds += b["PawnKindDef"]
        things += b["ThingDef"]
    note = {"kinds": len(kinds), "things": len(things), "refused": []}
    got = []
    for i in range(0, len(things), 150):
        r = g.call("jawa/get_defs", _timeout=LONG_S, defs=";".join("ThingDef/" + t for t in things[i:i + 150]), fields="category,stuffCategories")
        got += r.get("defs") or []
        note["missing"] = (note.get("missing") or []) + list(r.get("notFound") or [])
    stuff = {d["defName"]: STUFF.get(((d.get("fields") or {}).get("stuffCategories") or [None])[0]) for d in got if d.get("found", True)}
    build = [d["defName"] for d in got if d.get("found", True) and str((d.get("fields") or {}).get("category")) == "Building"]
    items = [d["defName"] for d in got if d.get("found", True) and str((d.get("fields") or {}).get("category")) == "Item"]
    def some(xs):
        n = -(-len(xs) // most) or 1
        return xs[turn % n::n][:most]
    build, items = some(build), some(items)
    c = size // 2
    spots = [(c - 60 + 9 * (i % 8), c - 75 + 9 * (i // 8)) for i in range(most)]
    came = 0
    for name, (x, z) in zip(build, spots):
        r = g.call("jawa/spawn_batch", _timeout=LONG_S, ops="%s:%d,%d" % (name, x, z), **({"stuff": stuff[name]} if stuff.get(name) else {}))
        came += bool(r.get("success"))
        if not r.get("success"):
            note["refused"].append(name)
    note["buildings"] = came
    for kind in sorted({stuff.get(n) or "" for n in items}):
        g.call("jawa/spawn_batch", _timeout=LONG_S, ops=";".join("%s:%d,%d" % (n, c - 10 + i % 20, c - 12 - i // 20)
                                                              for i, n in enumerate(items) if (stuff.get(n) or "") == kind),
               **({"stuff": kind} if kind else {}))
    note["items"] = len(items)
    came = 0
    for i, k in enumerate(some(kinds)):
        r = g.call("jawa/spawn_pawn", _timeout=LONG_S, kindDef=k, x=c + 25 + 4 * (i % 8), z=c + 25 + 4 * (i // 8), count=1)
        came += bool(r.get("success"))
        if not r.get("success"):
            note["refused"].append(k)
    note["creatures"] = came
    note["refused"] = note["refused"][:40]
    return note


def timing(g):
    """-> the costliest things, map parts and game parts of 1,000 ticks, in ms a tick. These timers count the ticks that the game plays by
    itself, so it runs at full speed for them."""
    out = {}
    try:
        g.call("rimworld/set_time_speed", speed="Ultrafast")
        for name, tool, rows, who in (("things", "jawa/thing_tick_timing", "defs", "def"), ("mapParts", "jawa/map_comp_timing", "components", "type"),
                                      ("gameParts", "jawa/game_comp_timing", "components", "type")):
            r = g.call(tool, _timeout=LONG_S, ticks=1000, top=10)
            out[name] = ([[x.get(who), x.get("packageId"), x.get("msPerTick"), x.get("maxMs")] for x in r.get(rows) or []]
                         if r.get("success") else "COULD NOT LOOK: %s" % str(r)[:200])
    finally:
        g.call("rimworld/set_time_speed", speed="Paused")
    return out


# -------------------------------------------------------------------- one play
def play(g, biome, days=MAX_DAYS, row=None, **how):
    """The game stands at its main menu with the list loaded -> the row's readings, in `row` as they come: a play that a fault cuts short
    keeps what it read."""
    if days > MAX_DAYS:
        raise ValueError("one colony plays at most %d days" % MAX_DAYS)
    log = Log(g)
    row = {} if row is None else row
    row.update(biome=biome, days=0, daily=[], did={}, ended=None)
    try:
        log.look("start")
        row["messages"] = log.rows()
        failed = fresh(g, log)
        if failed:
            row["did"]["failedStarts"] = [" ".join(x.split())[:500] for x in failed]
        if len(failed) >= STARTS:
            row["ended"] = "%s: %s" % (NO_GAME, " ".join(failed[-1].split())[:500])        # the list's own fault, not the machine's
            return row
        return days_of(g, biome, days, log, row, **how)
    finally:
        row["messages"] = log.rows()


def days_of(g, biome, days, log, row, folders=(), raid=4, show=6, save=8, temp=18, turn=0, say=print, stop=lambda: False):
    """The colony and its days. `stop` is asked at each day's end: true gives the game back, and the row says that it was stopped (no
    reading of the whole)."""
    row["site"] = site(g, biome, temp)
    row["colony"] = settle(g)
    log.look("map")
    row["heapStart"] = heap(g)
    for day in range(1, days + 1):
        t0, left, ms, worst, stops = time.time(), LAST if day == MAX_DAYS else DAY, 0.0, 0.0, []
        have = pawns(g)["colonists"]
        if day > 1 and have < 3:
            row["did"].setdefault("newColonists", []).append({"day": day, "alive": have, "came": crew(g, CREW - have)})
        if day == raid:
            r = g.call("jawa/fire_raid", _timeout=LONG_S, points=350, arrivalMode="EdgeWalkIn", strategy="ImmediateAttack", dryRun=False)
            row["did"]["raid"] = {"day": day, "came": r.get("pawnsArrivedTotal"), "said": None if r.get("success") else str(r)[:300]}
        if day == show and folders:
            row["did"]["parade"] = dict(parade(g, folders, turn=turn), day=day)
        if day == save:
            row["did"]["save"] = save_load(g, log, day)
        ran = 0
        while left > 0:
            r = advance(g, min(CHUNK, left))
            n = int(r.get("executed") or 0)
            ran += n
            left -= n
            ms += float(r.get("stepMs") or 0)
            worst = max(worst, float(r.get("maxFrameMs") or 0))
            log.look(day)
            if r.get("state") != "done":
                stops.append({"tick": r.get("tickTo"), "why": r.get("stopBy") or r.get("state"), "what": json.dumps(r.get("triggers"))[:300]})
                if n == 0 and len(stops) > 8:
                    row["ended"] = "the game stood still on day %d: %s" % (day, json.dumps(stops[-1])[:300])
                    break
        p = pawns(g)
        row["daily"].append({"day": day, "ticks": ran, "msPerTick": round(ms / ran, 4) if ran else None, "worstFrameMs": round(worst, 1),
                             "wallS": round(time.time() - t0, 1), "heapMB": heap(g)["usedMB"], "pawns": p, "stops": stops[:5]})
        row["days"] = round(row["days"] + ran / DAY, 2)
        say("day %d: %s ms a tick, %s MB, %s pawns, %d colonists, %d kinds of error" % (
            day, row["daily"][-1]["msPerTick"], row["daily"][-1]["heapMB"], p["all"], p["colonists"],
            sum(1 for r in log.seen.values() if r["kind"] == "Error")))
        if row["ended"]:
            break
        if stop():
            row["ended"] = "GIVEN BACK on day %d: another run waits for this game" % day
            break
    if not row["ended"]:
        row["timing"] = timing(g)
        row["ended"] = "whole"
    log.look("end")
    return row


def save_size(g, name):
    """-> bytes, None when nobody can say. The bridge opens every save of the folder to list them, and 126 of them took it over 2 minutes
    (SteveH1, 2026-12-27); so the disk is asked first, and the bridge only for a game whose saves stand on the laptop."""
    p = os.path.join(g.data, "Saves", name + ".rws")
    if not g.far:
        return os.path.getsize(p) if os.path.isfile(p) else None
    return next((x.get("sizeBytes") for x in g.call("rimworld/list_saves", _timeout=LONG_S).get("saves") or [] if x.get("name") == name), None)


def save_load(g, log, day):
    before = pawns(g)
    name = "idle_play"
    ok(g.call("rimworld/save_game", _timeout=LONG_S, saveName=name), "the game did not save")
    size = save_size(g, name)
    log.look(str(day) + " save")
    t = time.time()
    ok(g.call("rimworld/load_game_ready", _timeout=LONG_S, saveName=name, readiness="playable", timeoutMs=LONG_MS, pauseIfNeeded=True,
              ignoreModCompatibility=True), "the save did not load")
    log.look(str(day) + " load")
    after = pawns(g)
    return {"day": day, "saveMB": round(size / 1e6, 1) if size else None, "loadS": round(time.time() - t, 1), "pawnsBefore": before["all"],
            "pawnsAfter": after["all"], "colonistsBefore": before["colonists"], "colonistsAfter": after["colonists"], "heap": heap(g)}
