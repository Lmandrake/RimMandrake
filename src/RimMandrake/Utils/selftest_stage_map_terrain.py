#!/usr/bin/env python3
"""Selftest: stage_map.empty_map paints its one terrain with clearOverlays=True
(RIMMANDRAKE_FIX_STAGE_MAKE_WHEN_TERRAIN_DOES_NOT_READ_BACK_ON_NEW_TILE). TerrainAt reads floodwater/thin ice (tempGrid) and
Substructure (foundation) before the top grid, so a bare paint leaves those cells showing and set_terrain_batch refuses
(ArchSmall, 2026-11-25, tile 113515: 619 of 10000 cells did not read back). A fake client; no game, no bridge."""
import os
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
    try:
        got = stage_map.pick_tile(c, 30)
    except stage_map.Stop as e:
        got = ("Stop", e.code, e.why)
    ranges = [a.get("range") for t, a in c.calls if t == "jawa/world_tile_get"]
    bad = [r for r in ranges if not re.fullmatch(r"\d+-\d+", str(r)) or int(r.split("-")[0]) > int(r.split("-")[1])]
    if bad:
        return "pick_tile sent malformed tile ranges: %r" % (bad[:4],)
    if got != 50:
        return "pick_tile near tile 0 did not find settleable tile 50 above home: got %r (ranges %r)" % (got, ranges[:6])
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
    if (5, 5) not in covered or (115, 115) not in covered:
        return "green room clear left map corners uncleared"
    if not any(t == "jawa/set_fog" and a.get("action") == "unfogAll" for t, a in c.calls):
        return "provision did not unfog the green room"
    return None


def main():
    checks = [
        ("empty_map paints with clearOverlays", check_empty_map),
        ("empty_map refuses failed unfog", check_empty_map_refuses_failed_unfog),
        ("large empty maps have complete disjoint chunks", check_large_empty_map_uses_complete_disjoint_chunks),
        ("provision clears green room hazards outside colonists", check_provision_clears_green_room_hazards_outside_colonists),
        ("late generation finalizes only a confirmed map", check_generation_timeout_recovers_only_a_confirmed_map),
        ("slow generation keeps its result", check_slow_generation_gets_the_sdk_operation_window),
        ("wrong size and failed finalize refuse", check_generation_rejects_wrong_size_and_failed_finalize),
        ("outer unquotes shlex-quoted game_instance env lines", check_outer_unquotes_env),
        ("pick_tile clamps at 0 and searches above home when needed", check_pick_tile_near_zero),
        ("make treats unreadable game_info as exit 2 and stuck menu as exit 1", check_unreadable_game_info_exits_two),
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
