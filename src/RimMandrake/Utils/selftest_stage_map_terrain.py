#!/usr/bin/env python3
"""Selftest: stage_map.empty_map paints its one terrain with clearOverlays=True
(RIMMANDRAKE_FIX_STAGE_MAKE_WHEN_TERRAIN_DOES_NOT_READ_BACK_ON_NEW_TILE). TerrainAt reads floodwater/thin ice (tempGrid) and
Substructure (foundation) before the top grid, so a bare paint leaves those cells showing and set_terrain_batch refuses
(ArchSmall, 2026-11-25, tile 113515: 619 of 10000 cells did not read back). A fake client; no game, no bridge."""
import os
import json
import re
import subprocess
import sys
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage_map  # noqa: E402


class Fake:
    def __init__(self, game_info=None, maps=None, tiles=None):
        self.calls = []
        self.game_info = game_info
        self.maps = maps if maps is not None else [{"mapId": 0, "tile": 30, "biome": "AridShrubland"}]
        self.tiles = tiles or {}

    def call(self, tool, args, check=False):
        self.calls.append((tool, dict(args)))
        if tool == "rimworld/get_game_info" and self.game_info is not None:
            return self.game_info() if callable(self.game_info) else dict(self.game_info)
        if tool == "jawa/set_current_map" and args.get("mapId") == -987654:
            return {"success": False, "loadedMaps": list(self.maps)}
        if tool == "jawa/world_tile_get":
            m = re.fullmatch(r"(\d+)-(\d+)", str(args.get("range", "")))
            if not m or int(m.group(1)) > int(m.group(2)):
                return {"success": False, "error": "bad range %r" % args.get("range")}
            lo, hi = int(m.group(1)), int(m.group(2))
            return {"success": True, "tiles": [dict(v, tile=t) for t, v in sorted(self.tiles.items()) if lo <= t <= hi]}
        if tool == "jawa/tile_settleable":
            ids = [int(x) for x in str(args.get("tiles", "")).split(",") if x]
            return {"success": True, "tiles": [{"tile": t, "settleable": bool(self.tiles.get(t, {}).get("settleable"))}
                                               for t in ids]}
        if tool == "jawa/list_pawns":
            return {"success": True, "pawns": []}
        if tool == "jawa/set_terrain_batch":
            return {"success": True, "readBack": {"rows": 100, "ok": True}}
        if tool == "jawa/static_call":
            return {"success": True, "result": "0"}
        return {"success": True}


def check_empty_map():
    c = Fake()
    stage_map.empty_map(c, 100, 100, lambda s: None)
    paints = [a for t, a in c.calls if t == "jawa/set_terrain_batch"]
    if len(paints) != 1:
        return "want one set_terrain_batch call, got %d" % len(paints)
    if paints[0].get("clearOverlays") is not True:
        return "empty_map's set_terrain_batch has no clearOverlays=True: %r" % paints[0]
    if paints[0].get("ops") != "%s:0,0,100,100" % stage_map.TERRAIN:
        return "the paint covers the wrong cells: %r" % paints[0]
    return None


def check_empty_map_despawns_undestroyables():
    """jawa/clear_area destroys only def.destroyable things, so a steam geyser stays on the empty stage; a staged plant
    on its cell is lost on reload and the scene reads UNKNOWN_THING (Ignition dn_steady_front, keeper SITTING_Ignition_3,
    Plant_Grass64063 at (39,0,97) on SteamGeyser49171, 2026-12-14). empty_map despawns them once, on the whole map."""
    c = Fake()
    stage_map.empty_map(c, 100, 100, lambda s: None)
    sc = [a for t, a in c.calls if t == "jawa/static_call"]
    want = dict(type=stage_map.UNDESTROYABLES[0], method=stage_map.UNDESTROYABLES[1], args="current")
    if sc != [want]:
        return "want one static_call %r, got %r" % (want, sc)
    tools = [t for t, _ in c.calls]
    if tools.index("jawa/static_call") < max(i for i, t in enumerate(tools) if t == "jawa/clear_area"):
        return "the undestroyables were despawned before the last clear_area"

    def answering(reply):
        class F(Fake):
            def call(self, tool, args, check=False):
                if tool == "jawa/static_call":
                    self.calls.append((tool, dict(args)))
                    return dict(reply)
                return Fake.call(self, tool, args, check)
        return F()
    said = []
    stage_map.empty_map(answering({"success": False, "error": "Type not found: " + stage_map.UNDESTROYABLES[0]}),
                        100, 100, said.append)
    if not any("undestroyables KEPT" in line for line in said):
        return "a companion without the helper was not said: %r" % said
    try:
        stage_map.empty_map(answering({"success": False, "error": "NullReferenceException"}), 100, 100, lambda s: None)
    except stage_map.Stop:
        return None
    return "empty_map accepted a failed despawn of undestroyables"


def check_empty_map_refuses_failed_unfog():
    class FogFailure(Fake):
        def call(self, tool, args, check=False):
            if tool == "jawa/set_fog" and args.get("action") == "unfogAll":
                return {"success": False, "error": "The operation did not finish within 60000 ms."}
            return super().call(tool, args, check)

    try:
        stage_map.empty_map(FogFailure(), 100, 100, lambda s: None)
    except stage_map.Stop as e:
        if e.code == 1 and "unfogAll" in e.why and "60000 ms" in e.why:
            return None
        return "unfog failure was not reported as a refusal: %s" % e
    return "empty_map accepted an unfog failure"


def check_outer_unquotes_env():
    captured = {}

    def fake_run(cmd, **kw):
        if len(cmd) >= 3 and cmd[1].endswith("game_instance.py") and cmd[2] == "env":
            out = ("export RM_GAME_USERDATA='D:\\ClaudeWork\\rimmandrake\\instances\\b\\data'\n"
                   "export RM_GAME_A_LOGDIR='/mnt/c/Fake Root/Ludeon Studios/RimWorld'\n")
            return subprocess.CompletedProcess(cmd, 0, out, "")
        if cmd[0] == "wslpath":
            return subprocess.CompletedProcess(cmd, 0, r"C:\repo\stage_map.py" + "\n", "")
        captured["env"] = dict(kw.get("env") or {})
        return subprocess.CompletedProcess(cmd, 0, "", "")

    with patch.object(stage_map.subprocess, "run", side_effect=fake_run):
        rc = stage_map.outer(["census", "ArchSmall"])
    env = captured.get("env") or {}
    if rc != 0:
        return "outer returned %d" % rc
    if env.get("RM_GAME_USERDATA") != r"D:\ClaudeWork\rimmandrake\instances\b\data":
        return "RM_GAME_USERDATA kept shell quotes: %r" % env.get("RM_GAME_USERDATA")
    if env.get("RM_GAME_A_LOGDIR") != "/mnt/c/Fake Root/Ludeon Studios/RimWorld":
        return "RM_GAME_A_LOGDIR kept shell quotes: %r" % env.get("RM_GAME_A_LOGDIR")
    return None


def check_pick_tile_near_zero():
    c = Fake(maps=[{"mapId": 0, "tile": 30}], tiles={50: {"hilliness": "Flat", "settleable": True}})
    got = stage_map._pick_near(c, 30, {30})
    ranges = [a.get("range") for t, a in c.calls if t == "jawa/world_tile_get"]
    bad = [r for r in ranges if not re.fullmatch(r"\d+-\d+", str(r)) or int(r.split("-")[0]) > int(r.split("-")[1])]
    if bad:
        return "_pick_near sent malformed tile ranges: %r" % (bad[:4],)
    if got != 50:
        return "_pick_near near tile 0 did not find settleable tile 50 above home: got %r (ranges %r)" % (got, ranges[:6])
    return None


def check_unreadable_game_info_exits_two():
    c = Fake(game_info={"success": False, "error": "bridge read failed"})
    with patch.object(stage_map, "connect", return_value=c), patch.object(stage_map.time, "sleep", lambda _s: None):
        rc = stage_map.inner(["make", "ArchBig"])
    started = [t for t, _a in c.calls if t == "rimworld/start_debug_game_ready"]
    if rc != 2 or started:
        return "unreadable get_game_info should exit 2 with no quicktest start, got rc=%d started=%r" % (rc, started)
    c2 = Fake(game_info={"success": True, "state": {"programState": "Playing"}},
              maps=[{"mapId": 0, "tile": 30}, {"mapId": 1, "tile": 40}])
    with patch.object(stage_map, "connect", return_value=c2), patch.object(stage_map.time, "sleep", lambda _s: None):
        rc2 = stage_map.inner(["make", "ArchBig"])
    if rc2 != 1:
        return "stuck go_to_main_menu should refuse with exit 1, got rc=%d" % rc2
    return None


def check_generation_timeout_recovers_only_a_confirmed_map():
    for present in (True, False):
        class Late(Fake):
            def call(self, tool, args, check=False):
                self.calls.append((tool, dict(args)))
                if tool == 'jawa/world_tile_map_generate':
                    count = sum(t == tool for t, _ in self.calls)
                    if count == 1:
                        if present: self.maps.append(dict(mapId=1, tile=90, sizeX=464, sizeZ=464))
                        return dict(success=False, error='The operation did not finish within 60000 ms.')
                    return dict(success=True, wasAlreadyGenerated=True, mapSize=dict(x=464, z=464))
                if tool == 'jawa/set_current_map': return dict(success=False, loadedMaps=self.maps)
                return dict(success=True)
        c = Late()
        try:
            got = stage_map.generate_settlement(c, 90, 464, lambda s: None)
            if not present or not got.get('wasAlreadyGenerated'): return 'unconfirmed generation was retried'
        except stage_map.Stop:
            if present: return 'confirmed late map could not be finalized'
        count = sum(t == 'jawa/world_tile_map_generate' for t, _ in c.calls)
        if count != (2 if present else 1): return 'generation reissued without a confirmed tile'
    return None


def check_generation_rejects_wrong_size_and_failed_finalize():
    for result in (dict(success=True, mapSize=dict(x=100,z=100)),
                   dict(success=True, mapSize=dict(x=464,z=464), mapFinalize=dict(failedSteps=1))):
        class Wrong:
            def call(self, *args, **kwargs): return result
        try: stage_map.generate_settlement(Wrong(), 90, 464, lambda s: None)
        except stage_map.Stop: continue
        return 'a wrong size or failed finalization passed'
    return None


def check_large_empty_map_uses_complete_disjoint_chunks():
    c = Fake()
    stage_map.empty_map(c, 214, 164, lambda s: None)
    paints = [a for t,a in c.calls if t=='jawa/set_terrain_batch']
    clears = [a for t,a in c.calls if t=='jawa/clear_area']
    covered = set()
    for a in paints:
        x,z,w,h=map(int,a['ops'].split(':')[1].split(','))
        if w*h>10000:return 'one call still exceeds the measured 100x100 operation'
        cells={(i,j) for i in range(x,x+w) for j in range(z,z+h)}
        if covered & cells:return 'chunks overlap'
        covered |= cells
    if covered != {(x,z) for x in range(214) for z in range(164)}:return 'chunks leave holes'
    clear_rects = sorted(a["rect"] for a in clears)
    paint_rects = sorted(a["ops"].split(":", 1)[1] for a in paints)
    if clear_rects != paint_rects:
        return "clear rectangles do not match paint rectangles"
    if any(a.get("dryRun") is not False for a in clears):
        return "a clear did not request actual destruction"
    return None


def check_slow_generation_gets_the_sdk_operation_window():
    class Slow:
        def call(self, tool, args, check=False):
            if args.get('_rimBridgeTimeoutMs',60000)<150000:
                return dict(success=False,error='The operation did not finish within 60000 ms.')
            return dict(success=True,mapSize=dict(x=464,z=464))
    try:stage_map.generate_settlement(Slow(),90,464,lambda s: None)
    except stage_map.Stop as e:return 'measured 150-second generation still loses its result: '+str(e)
    return None


def check_provision_clears_green_room_hazards_outside_colonists():
    class GreenRoom(Fake):
        def call(self, tool, args, check=False):
            self.calls.append((tool, dict(args)))
            if tool == "jawa/map_info":
                return {"success": True, "mapId": 0, "sizeX": 120, "sizeZ": 120}
            if tool == "jawa/pawn_census":
                return {"success": True, "pawns": [
                    {"id": "Col1", "isColonist": True, "x": 60, "z": 60},
                    {"id": "Col2", "isColonist": True, "x": 64, "z": 62},
                ]}
            if tool == "jawa/list_pawns":
                return {"success": True, "pawns": [
                    {"id": "Col1"}, {"id": "Col2"}, {"id": "Warg99"},
                ]}
            if tool == "jawa/set_terrain_batch":
                return {"success": True, "readBack": {"rows": 100, "ok": True}}
            return {"success": True}

    c = GreenRoom()
    stage_map.provision(c, lambda s: None)
    vanished = [a["pawn"] for t, a in c.calls if t == "jawa/pawn_force_incapacitate"]
    if vanished != ["Warg99"]:
        return "provision did not vanish only non-colonist pawns: %r" % (vanished,)
    clears = [a for t, a in c.calls if t == "jawa/clear_area"]
    if not clears:
        return "provision did not clear the green room outside the colonists"
    covered = set()
    for a in clears:
        x, z, w, h = map(int, a["rect"].split(","))
        if w * h > 10000:
            return "green room clear chunk exceeds 100x100: %r" % (a,)
        cells = {(i, j) for i in range(x, x + w) for j in range(z, z + h)}
        if (60, 60) in cells or (64, 62) in cells:
            return "green room clear touched a colonist cell: %r" % (a,)
        if covered & cells:
            return "green room clear chunks overlap"
        covered |= cells
    # Every cell outside the colonists' keep box must be cleared so no Ancient Danger remains.
    keep = {(x, z) for x in range(58, 64 + stage_map.MEAL_STACKS + 2) for z in range(58, 65)}
    expected = {(x, z) for x in range(120) for z in range(120)} - keep
    if covered != expected:
        return "green room clear missed %d cells and cleared %d extra cells" % (
            len(expected - covered), len(covered - expected))
    if not any(t == "jawa/set_fog" and a.get("action") == "unfogAll" for t, a in c.calls):
        return "provision did not unfog the green room"
    return None


class StormWorld(Fake):
    """A world whose tiles under `storm` give a fresh map a lightning storm that never ends (the class
    RimWorld.GameCondition_Flashstorm under a mod's def name); every map also carries a harmless standing condition."""
    def __init__(self, storm, tiles, count=8000, unread=False):
        Fake.__init__(self, maps=[{"mapId": 0, "tile": 30, "biome": "AridShrubland"}], tiles=tiles)
        self.storm, self.count, self.unread, self.cur, self.next_id = set(storm), count, unread, 0, 1

    def call(self, tool, args, check=False):
        if tool in ("jawa/world_tile_get", "jawa/tile_settleable", "rimworld/get_game_info", "jawa/list_pawns",
                    "jawa/set_terrain_batch", "jawa/static_call"):
            r = Fake.call(self, tool, args, check)
            if tool == "jawa/world_tile_get":
                r["tilesCount"] = self.count
            return r
        self.calls.append((tool, dict(args)))
        if tool == "jawa/world_tile_map_generate":
            self.maps.append({"mapId": self.next_id, "tile": args["tile"], "biome": "X"})
            self.next_id += 1
            return {"success": True, "mapSize": {"x": args["sizeX"], "z": args["sizeZ"]}}
        if tool == "jawa/set_current_map":
            if args.get("mapId") == -987654:
                return {"success": False, "loadedMaps": list(self.maps)}
            self.cur = args.get("mapId")
            return {"success": True}
        if tool == "jawa/map_info":
            m = next(m for m in self.maps if m["mapId"] == self.cur)
            return {"success": True, "mapId": m["mapId"], "tile": m["tile"], "sizeX": 43, "sizeZ": 43}
        if tool == "jawa/weather_get":
            if self.unread:
                return {"success": False, "message": "the bridge did not answer"}
            tile = next(m for m in self.maps if m["mapId"] == self.cur)["tile"]
            conds = [{"def": "Harmless_Lock", "affectsThisMap": True, "permanent": True}]
            if tile in self.storm:
                conds.insert(0, {"def": "Mod_StandingFront", "affectsThisMap": True, "permanent": True})
            return {"success": True, "conditions": conds,
                    "weather": {"current": "Clear", "last": "Clear", "rainRate": 0.0, "snowRate": 0.0}}
        if tool == "jawa/read_paths":
            vals = []
            for rd in json.loads(args["reads"]):
                if rd["of"] == "game" and rd["path"] == "maps.Count":
                    vals.append({"state": "ok", "v": float(len(self.maps))})
                elif rd["of"] == "game" and rd["path"].startswith("maps["):
                    vals.append({"state": "ok", "v": float(self.maps[int(rd["path"][5:rd["path"].index("]")])]["tile"])})
                elif rd["of"] == "def:GameConditionDef/Mod_StandingFront":
                    vals.append({"state": "ok", "v": "RimWorld.GameCondition_Flashstorm"})
                elif rd["of"].startswith("def:GameConditionDef/"):
                    vals.append({"state": "ok", "v": "Some.Mod.GameCondition_Lock"})
                else:
                    vals.append({"state": "error", "why": "unknown read %r" % (rd,)})
            return {"success": True, "values": vals}
        if tool == "jawa/map_drop":
            self.maps.pop(int(args["mapIndex"]))
            return {"success": True}
        if tool == "jawa/safe_advance":
            return {"success": True, "executed": int(args.get("ticks") or 0), "state": "done"}
        return {"success": True}


def check_stage_leaves_a_tile_under_a_standing_storm():
    """Danger: a stage on a tile with a lightning storm that never ends is struck every few hundred ticks; each strike
    leaves fire and filth, so the range's null run reads SITE and a scene can lose its cast (DirectSun rehearsal,
    ArchSmall, 2026-12-13: tile 90022, RM_WS_TerminatorFront, nine Filth_Ash in a 250-tick null run)."""
    flat = {"hilliness": "Flat", "settleable": True}
    # the tile beside the green room stands under the storm; a far tile does not
    c = StormWorld(storm={50}, tiles={50: dict(flat), 1040: dict(flat)})
    try:
        tile, g, row = stage_map.settle_stage(c, 30, 43, lambda s: None)
    except stage_map.Stop as e:
        return "no stage was made although a quiet tile exists: Stop(%s) %s" % (e.code, e.why)
    if tile != 1040 or row.get("tile") != 1040:
        return "the stage stands on tile %r, not on the quiet tile 1040" % (tile,)
    left = sorted(m["tile"] for m in c.maps)
    if left != [30, 1040]:
        return "the loaded maps are %r: the storm tile's map must be dropped and the green room kept" % (left,)
    drops = [a for t, a in c.calls if t == "jawa/map_drop"]
    if len(drops) != 1 or drops[0].get("mapIndex") != 1 or drops[0].get("notifyPlayer") is not False:
        return "the storm map was not dropped once, by its index, without a letter: %r" % (drops,)
    if c.cur != row.get("mapId"):
        return "the kept stage map is not the current map"
    # a harmless standing condition alone drops nothing
    c = StormWorld(storm=set(), tiles={50: dict(flat)})
    tile, g, row = stage_map.settle_stage(c, 30, 43, lambda s: None)
    if tile != 50 or any(t == "jawa/map_drop" for t, a in c.calls):
        return "a tile with only a harmless standing condition was left (tile %r)" % (tile,)
    # every tile under the storm: the make stops with a reason and leaves no storm map loaded
    every = {30 + k * 1000 + 10: dict(flat) for k in range(8)}
    c = StormWorld(storm=set(every), tiles=every)
    try:
        stage_map.settle_stage(c, 30, 43, lambda s: None)
        return "a stage was made although every tile stands under the storm"
    except stage_map.Stop as e:
        if e.code != 1 or "Mod_StandingFront" not in e.why:
            return "the stop does not name the storm condition: Stop(%s) %s" % (e.code, e.why)
    if sorted(m["tile"] for m in c.maps) != [30]:
        return "a storm map stayed loaded after the stop: %r" % (c.maps,)
    # conditions that cannot be read are never read as 'quiet'
    c = StormWorld(storm=set(), tiles={50: dict(flat)}, unread=True)
    try:
        stage_map.settle_stage(c, 30, 43, lambda s: None)
        return "unreadable conditions were read as a quiet tile"
    except stage_map.Stop as e:
        if e.code != 2:
            return "unreadable conditions gave Stop(%s), not 2 (could not look)" % e.code
    return None


def check_make_records_the_proof_of_a_storm_free_tile():
    """The stage record carries the storm classes its tile was checked against: range_live.stage_has_room reuses no empty
    stage without it (selftest_scene_range.py::test_empty_stage_with_no_proof_of_a_storm_free_tile_is_not_reused)."""
    import scene_world
    from unittest.mock import Mock
    flat = {"hilliness": "Flat", "settleable": True}
    c = StormWorld(storm={50}, tiles={50: dict(flat), 1040: dict(flat)})
    c.game_info = {"success": True, "state": {"programState": "Playing"}}
    world = Mock()
    world.stage_made.return_value = "stage.json"
    with patch.object(scene_world, "RealWorld", return_value=world), patch.object(stage_map, "provision"):
        try:
            rc = stage_map.make(c, "settlement", 43, "RM_T_EMPTY", lambda s: None)
        except stage_map.Stop as e:
            return "the make stopped: Stop(%s) %s" % (e.code, e.why)
    if rc != 0 or world.stage_made.call_count != 1:
        return "the make did not write one stage record (rc %r, %d writes)" % (rc, world.stage_made.call_count)
    name, text = world.stage_made.call_args[0]
    rec = json.loads(text)
    if name != "RM_T_EMPTY" or rec.get("no_standing_storm") != list(stage_map.STORM_CLASSES):
        return "the stage record carries no proof of a storm-free tile: %r" % (rec,)
    if rec.get("settled_clear_sky") is not True or any(rec.get(k) != v for k, v in stage_map.stage_proof().items()):
        return "the stage record carries no proof of a settled clear sky: %r" % (rec,)
    if rec.get("kind") != "settlement" or rec.get("size") != [43, 43]:
        return "the stage record lost its kind or size: %r" % (rec,)
    saves = [a for tl, a in c.calls if tl == "rimworld/save_game"]
    if len(saves) != 1 or next(m for m in c.maps if m["mapId"] == c.cur)["tile"] != 1040:
        return "the save was not written once with the quiet tile's map current"
    return None


class RainSky(Fake):
    """A stage map on which it rains or snows. A mod answers the end of precipitation once, some ticks after the rate
    reaches 0 (ExplosiveGrowth leaves puddles): `left` holds what then lies on the map until a clear removes it."""
    def __init__(self, raining=True, dries=True, snowing=False, unread=False):
        Fake.__init__(self)
        self.rain = 0.8 if raining else 0.0
        self.snow = 0.8 if snowing else 0.0
        self.locked, self.dries, self.unread, self.clock, self.dry_since, self.left = False, dries, unread, 0, None, 0
        self.weather = "Rain" if raining else ("SnowHard" if snowing else "Clear")

    def call(self, tool, args, check=False):
        self.calls.append((tool, dict(args)))
        if tool == "jawa/weather_get":
            if self.unread:
                return {"success": False, "message": "the bridge did not answer"}
            conds = [{"def": "WeatherController", "permanent": True}] if self.locked else []
            return {"success": True, "weather": {"current": self.weather, "last": self.weather, "rainRate": self.rain, "snowRate": self.snow},
                    "conditions": conds}
        if tool == "jawa/weather_set":
            if args.get("unlock"):
                self.ending = True     # the real lock expires on the next tick, not while the game is paused
            elif args.get("lockWeather"):
                self.locked, self.weather = True, args.get("weather")
            return {"success": True}
        if tool == "jawa/safe_advance":
            n = int(args["ticks"])
            self.clock += n
            if getattr(self, "ending", False):
                self.locked, self.ending = False, False
            if self.locked and self.weather == "Clear" and self.dries and (self.rain > 0 or self.snow > 0):
                self.rain, self.snow, self.dry_since = 0.0, 0.0, self.clock
            if self.dry_since is not None and self.clock - self.dry_since >= 250 and self.left == 0 and not getattr(self, "answered", False):
                self.left, self.answered = 17, True
            return {"success": True, "executed": n, "state": "done"}
        if tool == "jawa/clear_area":
            self.left = 0
            return {"success": True}
        return {"success": True}


def check_stage_sky_is_settled_clear_before_the_empty():
    """Danger: the range forces Clear at the start of its null run; on a stage where it rained, a mod answers the end of
    the rain inside the null window and the null run reads SITE (DirectSun rehearsal, ArchSmall, 2026-12-13, tile 24694:
    'new thing: RM_Filth_RainPuddle' x17, ExplosiveGrowth's LeavePuddles). The make ends the rain itself and lets the clock
    run past the answer, then empties the map and saves it unlocked."""
    c = RainSky()
    try:
        stage_map.dry_sky(c, lambda s: None)
    except stage_map.Stop as e:
        return "the rain was not ended: Stop(%s) %s" % (e.code, e.why)
    if c.rain != 0.0 or c.weather != "Clear":
        return "the sky is not dry and clear after dry_sky (rain %s, weather %s)" % (c.rain, c.weather)
    if c.left != 17:
        return "the clock did not run past the mod's answer to the end of the rain (ran %d ticks, dry since %s)" % (c.clock, c.dry_since)
    if c.locked or any(cd.get("def") == "WeatherController" for cd in c.call("jawa/weather_get", {}).get("conditions")):
        return "the weather lock was left on the stage: it would be saved into the fixture"
    # snowing sky is also forced Clear, settled dry, and unlocked; snow that never dries stops and still unlocks
    c = RainSky(raining=False, snowing=True)
    try:
        stage_map.dry_sky(c, lambda s: None)
    except stage_map.Stop as e:
        return "the snow was not ended: Stop(%s) %s" % (e.code, e.why)
    if c.snow != 0.0 or c.weather != "Clear" or c.left != 17 or c.locked:
        return "a snowing sky was not settled clear and unlocked (snow %s, weather %s, left %s, locked %s)" % (
            c.snow, c.weather, c.left, c.locked)
    c = RainSky(raining=False, snowing=True, dries=False)
    try:
        stage_map.dry_sky(c, lambda s: None)
        return "a snowing sky that never dried passed"
    except stage_map.Stop as e:
        if e.code != 1:
            return "a snowing sky that never dried gave Stop(%s), not 1" % e.code
    if c.locked:
        return "the lock stayed on after the snow stop"
    # an unreadable sky is never read as clear and dry
    c = RainSky(unread=True)
    try:
        stage_map.dry_sky(c, lambda s: None)
        return "an unreadable sky was read as clear and dry"
    except stage_map.Stop as e:
        if e.code != 2:
            return "an unreadable sky gave Stop(%s), not 2 (could not look)" % e.code
    # a clear, dry sky costs no tick
    c = RainSky(raining=False)
    stage_map.dry_sky(c, lambda s: None)
    if any(tl in ("jawa/safe_advance", "jawa/weather_set") for tl, a in c.calls):
        return "a clear, dry sky was changed or the clock ran under it"
    # a sky that never dries stops the make and still takes its lock off
    c = RainSky(dries=False)
    try:
        stage_map.dry_sky(c, lambda s: None)
        return "a sky that never dried passed"
    except stage_map.Stop as e:
        if e.code != 1:
            return "a sky that never dried gave Stop(%s), not 1" % e.code
    if c.locked:
        return "the lock stayed on after the stop"
    # the make dries the sky before it empties the stage, so what the end of the rain left is cleared
    import scene_world
    from unittest.mock import Mock
    order = []
    flat = {"hilliness": "Flat", "settleable": True}
    w = StormWorld(storm=set(), tiles={50: dict(flat)})
    w.game_info = {"success": True, "state": {"programState": "Playing"}}
    world = Mock()
    world.stage_made.return_value = "stage.json"
    with patch.object(scene_world, "RealWorld", return_value=world), patch.object(stage_map, "provision"), \
         patch.object(stage_map, "dry_sky", side_effect=lambda c2, say: order.append("dry")), \
         patch.object(stage_map, "empty_map", side_effect=lambda c2, sx, sz, say: order.append("empty") or []):
        stage_map.make(w, "settlement", 43, "RM_T_EMPTY", lambda s: None)
    if order != ["dry", "empty"]:
        return "the make's order is %r, not the sky dried and then the stage emptied" % (order,)
    return None


def check_empty_map_clears_snow_and_sand():
    """Danger: fresh settlement stages generated on cold/snowy biomes (RM_TheRot, ArchSmall 2026-12-14) kept
    38,187 non-zero snowGrid cells (0.35..0.55) with 0.00 bare-soil holes where mapgen ruins stood, hiding items,
    grass, and Filth_Ash while painting stray dark streaks and hollow rings across walk stations."""
    c = Fake()
    stage_map.empty_map(c, 214, 164, lambda s: None)
    paints = [a for t, a in c.calls if t == "jawa/set_terrain_batch"]
    paint_rects = sorted(a["ops"].split(":", 1)[1] for a in paints)
    for kind in ("snow", "sand"):
        buildup = [a for t, a in c.calls if t == "jawa/set_weather_buildup" and a.get("kind") == kind]
        if sorted(a.get("rect", "") for a in buildup) != paint_rects:
            return "%s clear rectangles %r do not match paint rectangles %r" % (kind, [a.get("rect") for a in buildup], paint_rects)
        if any(a.get("mode") != "set" or float(a.get("depth", 1.0)) != 0.0 for a in buildup):
            return "%s clear did not set depth=0.0 in mode=set: %r" % (kind, buildup[:2])

    class SnowFail(Fake):
        def call(self, tool, args, check=False):
            if tool == "jawa/set_weather_buildup" and args.get("kind") == "snow":
                return {"success": False, "error": "snow grid write failed"}
            return super().call(tool, args, check)

    try:
        stage_map.empty_map(SnowFail(), 100, 100, lambda s: None)
        return "empty_map accepted a failed snow clear"
    except stage_map.Stop as e:
        if e.code != 1 or "snow" not in e.why.lower():
            return "snow clear failure was not reported as a refusal: %s" % e

    class NoOdyssey(Fake):
        def call(self, tool, args, check=False):
            if tool == "jawa/set_weather_buildup" and args.get("kind") == "sand":
                return {"success": False, "message": "Sand requires Odyssey, which is not active."}
            return super().call(tool, args, check)

    try:
        stage_map.empty_map(NoOdyssey(), 100, 100, lambda s: None)
    except stage_map.Stop as e:
        return "empty_map refused when Odyssey is inactive: %s" % e

    class SandTimeout(Fake):
        def call(self, tool, args, check=False):
            if tool == "jawa/set_weather_buildup" and args.get("kind") == "sand":
                return {"success": False, "error": "The operation did not finish within 60000 ms."}
            return super().call(tool, args, check)

    try:
        stage_map.empty_map(SandTimeout(), 100, 100, lambda s: None)
        return "empty_map accepted a non-Odyssey sand clear failure"
    except stage_map.Stop as e:
        if e.code != 1 or "sand" not in e.why.lower():
            return "sand clear timeout was not reported as a refusal: %s" % e
    return None


def check_provision_and_empty_map_clear_hidden_hostiles_threats_and_conditions():
    """Danger: quicktest map 0 holds ancient casket sleepers (held, dormant), fogged fleshbeasts via lord, insect
    hives/glowpods/eggsacs, and standing foreign conditions (e.g. Odyssey's WindyGameCondition from WindyMutator,
    Ignition walk_look_arrival_1 Run 9 on ArchSmall 2026-12-16) that jawa/list_pawns misses and that
    jawa/game_condition(action=end) only expires on the next game tick (never while paused). Both provision (map 0)
    and empty_map (stage map) must sweep hidden hostiles before unfogging, sweep hidden + awake hostiles and threat
    structures after unfogging, and end standing conditions + advance ticks to expire them + re-pause."""
    class DirtyGreenRoom(Fake):
        def __init__(self, conds=None, pawns=None):
            super().__init__()
            self.active = list(conds) if conds is not None else [
                {"def": "WindyGameCondition", "scope": "map", "affectsThisMap": True, "permanent": True},
                {"def": "HeatWave", "scope": "world", "affectsThisMap": True, "permanent": False},
                {"def": "OtherMapOnly", "scope": "map", "affectsThisMap": False, "permanent": True},
            ]
            self.pawns = list(pawns) if pawns is not None else [{"id": "Col1"}]
            self.ending = set()
            self.paused = True

        def call(self, tool, args, check=False):
            if tool == "jawa/map_info":
                self.calls.append((tool, dict(args)))
                return {"success": True, "mapId": 0, "sizeX": 120, "sizeZ": 120}
            if tool == "jawa/pawn_census":
                self.calls.append((tool, dict(args)))
                return {"success": True, "pawns": [{"id": "Col1", "isColonist": True, "x": 60, "z": 60}]}
            if tool == "jawa/list_pawns":
                self.calls.append((tool, dict(args)))
                return {"success": True, "pawns": list(self.pawns)}
            if tool == "jawa/weather_get":
                self.calls.append((tool, dict(args)))
                return {"success": True, "conditions": list(self.active)}
            if tool == "jawa/game_condition" and args.get("action") == "end":
                self.calls.append((tool, dict(args)))
                # RimWorld sets Duration=TicksPassed; the condition stays in ActiveConditions until a tick runs.
                want_scope = "world" if args.get("worldWide") else "map"
                cdef = args.get("condition")
                hit = any(c["def"] == cdef and c.get("scope", "map") == want_scope for c in self.active)
                if not hit:
                    return {"success": False, "message": "not active on %s" % want_scope}
                self.ending.add((cdef, want_scope))
                return {"success": True, "endsNextTick": True}
            if tool == "jawa/safe_advance":
                self.calls.append((tool, dict(args)))
                n = int(args.get("ticks") or 0)
                if n > 0:
                    self.paused = False
                    self.active = [c for c in self.active if (c["def"], c.get("scope", "map")) not in self.ending]
                    self.ending.clear()
                return {"success": True, "executed": n, "state": "done"}
            if tool == "rimworld/pause_game":
                self.calls.append((tool, dict(args)))
                self.paused = bool(args.get("pause", True))
                return {"success": True}
            return super().call(tool, args, check)

    g = DirtyGreenRoom()
    stage_map.provision(g, lambda s: None)
    unfog_idx = next((i for i, (t, a) in enumerate(g.calls) if t == "jawa/set_fog" and a.get("action") == "unfogAll"), None)
    if unfog_idx is None:
        return "provision did not call unfogAll"
    hidden_before = [i for i, (t, a) in enumerate(g.calls)
                     if t == "jawa/kill_hostiles" and a.get("hiddenOnly") is True and a.get("destroyCorpses") is True
                     and a.get("mapId") == 0 and i < unfog_idx]
    if not hidden_before:
        return "provision did not sweep hidden hostiles on map 0 before unfogAll"
    hidden_after = [i for i, (t, a) in enumerate(g.calls)
                    if t == "jawa/kill_hostiles" and a.get("hiddenOnly") is True and a.get("destroyCorpses") is True
                    and a.get("mapId") == 0 and i > unfog_idx]
    awake_after = [i for i, (t, a) in enumerate(g.calls)
                   if t == "jawa/kill_hostiles" and a.get("hiddenOnly") is False and a.get("destroyCorpses") is True
                   and a.get("mapId") == 0 and i > unfog_idx]
    if not hidden_after or not awake_after:
        return "provision did not sweep hidden and awake hostiles on map 0 after unfogAll"
    threats_after = [i for i, (t, a) in enumerate(g.calls)
                     if t == "jawa/quiet_site" and a.get("action") == "apply" and a.get("clearThreats") is True
                     and i > unfog_idx]
    if not threats_after:
        return "provision did not clear threat structures on map 0 after unfogAll"
    end_calls = [(a.get("condition"), bool(a.get("worldWide"))) for t, a in g.calls
                 if t == "jawa/game_condition" and a.get("action") == "end"]
    if sorted(end_calls) != [("HeatWave", True), ("WindyGameCondition", False)]:
        return "provision did not end map-0 and world conditions with matching scope: got %r" % (end_calls,)
    remaining = [c["def"] for c in g.active if c.get("affectsThisMap") is not False]
    if remaining:
        return "provision left active map-0 conditions un-expired (no tick ran after end): %r" % (remaining,)
    if not g.paused:
        return "provision did not re-pause the game after ticking to expire conditions"

    # Guard (stays green): a green room with no active conditions costs zero ticks.
    g_clean = DirtyGreenRoom(conds=[])
    stage_map.provision(g_clean, lambda s: None)
    if any(t == "jawa/safe_advance" for t, _ in g_clean.calls):
        return "provision advanced the clock when map 0 had no active conditions"

    # Stage map (map 1): empty_map must also end and expire standing map-1 conditions (e.g. WindyMutator on stage tile).
    e = DirtyGreenRoom(conds=[{"def": "WindyGameCondition", "scope": "map", "affectsThisMap": True, "permanent": True}],
                       pawns=[])
    stage_map.empty_map(e, 100, 100, lambda s: None)
    e_unfog = next((i for i, (t, a) in enumerate(e.calls) if t == "jawa/set_fog" and a.get("action") == "unfogAll"), None)
    if e_unfog is None:
        return "empty_map did not call unfogAll"
    if not any(t == "jawa/kill_hostiles" and a.get("hiddenOnly") is True and i < e_unfog for i, (t, a) in enumerate(e.calls)):
        return "empty_map did not sweep hidden hostiles before unfogAll"
    if not any(t == "jawa/kill_hostiles" and a.get("hiddenOnly") is True and i > e_unfog for i, (t, a) in enumerate(e.calls)):
        return "empty_map did not sweep hidden hostiles after unfogAll"
    if not any(t == "jawa/kill_hostiles" and a.get("hiddenOnly") is False and i > e_unfog for i, (t, a) in enumerate(e.calls)):
        return "empty_map did not sweep awake hostiles after unfogAll"
    if not any(t == "jawa/quiet_site" and a.get("action") == "apply" and a.get("clearThreats") is True and i > e_unfog
               for i, (t, a) in enumerate(e.calls)):
        return "empty_map did not clear threat structures after unfogAll"
    if e.active or not e.paused:
        return "empty_map did not expire stage-map WindyGameCondition and re-pause: active=%r paused=%r" % (e.active, e.paused)

    # Guard (stays green): empty_map with no active conditions costs zero ticks.
    e_clean = Fake()
    stage_map.empty_map(e_clean, 100, 100, lambda s: None)
    if any(t == "jawa/safe_advance" for t, _ in e_clean.calls):
        return "empty_map advanced the clock when stage map had no active conditions"
    return None


def main():
    checks = [
        ("empty_map paints with clearOverlays", check_empty_map),
        ("empty_map clears snow and sand across all chunks", check_empty_map_clears_snow_and_sand),
        ("empty_map refuses failed unfog", check_empty_map_refuses_failed_unfog),
        ("large empty maps have complete disjoint chunks", check_large_empty_map_uses_complete_disjoint_chunks),
        ("provision clears green room hazards outside colonists", check_provision_clears_green_room_hazards_outside_colonists),
        ("late generation finalizes only a confirmed map", check_generation_timeout_recovers_only_a_confirmed_map),
        ("slow generation keeps its result", check_slow_generation_gets_the_sdk_operation_window),
        ("wrong size and failed finalize refuse", check_generation_rejects_wrong_size_and_failed_finalize),
        ("outer unquotes shlex-quoted game_instance env lines", check_outer_unquotes_env),
        ("_pick_near clamps at 0 and searches above home when needed", check_pick_tile_near_zero),
        ("the stage leaves a tile under a storm that never ends", check_stage_leaves_a_tile_under_a_standing_storm),
        ("the make records the proof of a storm-free tile", check_make_records_the_proof_of_a_storm_free_tile),
        ("the stage sky is settled clear before the empty", check_stage_sky_is_settled_clear_before_the_empty),
        ("make treats unreadable game_info as exit 2 and stuck menu as exit 1", check_unreadable_game_info_exits_two),
        ("empty_map despawns undestroyables (steam geysers) once, after the clears", check_empty_map_despawns_undestroyables),
        ("provision and empty_map clear hidden hostiles, threats and conditions", check_provision_and_empty_map_clear_hidden_hostiles_threats_and_conditions),
    ]
    bad = 0
    for name, fn in checks:
        why = fn()
        if why:
            print("FAIL: %s: %s" % (name, why))
            bad += 1
        else:
            print("PASS: %s" % name)
    if bad:
        print("FAIL selftest_stage_map_terrain: %d of %d failed" % (bad, len(checks)))
        return 1
    print("PASS selftest_stage_map_terrain: %d of %d" % (len(checks), len(checks)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
