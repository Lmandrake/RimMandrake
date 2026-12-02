#!/usr/bin/env python3
"""Offline selftest for prove_middenshell_home.py, no live game.

Verifies:
  1. Happy path: waits for new mapId after Regenerate Current Map, confirms RM_Wastes,
     reads real 20x20 footprint via jawa/inspect_string (not nonexistent list_things 'size'),
     tracks the same shell id across samples, confirms movement, and exits 0.
  2. Missing shell (spawned=False) exits 1, never 0.
  3. Stationary shell (moved=False) exits 1, never 0.
  4. Shell culled before the end (alive_at_end=False) exits 1, never 0.
  5. Wrong footprint (not 20x20) exits 1, never 0.
  6. Wrong biome after regen exits 2 (UNMEASURED), never 0 or 1.
  7. Failed jawa/list_things read exits 2 (UNMEASURED), never 0.
"""
import contextlib
import io
import os
import runpy
import sys
import tempfile
import types
import unittest.mock as mock

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = os.path.join(HERE, "prove_middenshell_home.py")


class FakeBridge:
    def __init__(self, *, regen_delay_polls=0, regen_biome=None, spawned=True,
                 moves=True, alive_at_end=True, footprint="20x20", fail_list=False):
        self.tile = 12
        self.map_id = 5
        self.biome = "TemperateForest"
        self.painted_biome = None
        self.regen_delay_polls = regen_delay_polls
        self.regen_pending = 0
        self.regen_biome = regen_biome
        self.spawned = spawned
        self.moves = moves
        self.alive_at_end = alive_at_end
        self.footprint = footprint
        self.fail_list = fail_list
        self.list_reads = 0
        self.paused = True
        self.inspect_calls = 0

    def _maybe_finish_regen(self):
        if self.regen_pending > 0:
            self.regen_pending -= 1
            if self.regen_pending == 0:
                self.map_id += 1
                self.biome = self.regen_biome if self.regen_biome is not None else (self.painted_biome or self.biome)

    def call(self, tool, params=None):
        p = dict(params or {})
        if tool == "jawa/map_info":
            self._maybe_finish_regen()
            return {"success": True, "tile": self.tile, "mapId": self.map_id, "mapBiome": self.biome}
        if tool == "jawa/world_tile_set":
            self.painted_biome = p.get("biome")
            return {"success": True}
        if tool == "jawa/world_commit":
            return {"success": True}
        if tool == "rimworld/execute_debug_action":
            if self.regen_delay_polls > 0:
                self.regen_pending = self.regen_delay_polls + 1
            else:
                self.map_id += 1
                self.biome = self.regen_biome if self.regen_biome is not None else (self.painted_biome or self.biome)
            return {"success": True}
        if tool == "rimworld/get_ui_state":
            return {"programState": "Playing"}
        if tool == "rimworld/get_game_info":
            return {"mapCount": 1}
        if tool == "rimbridge/get_bridge_status":
            return {"state": {"automationReady": True, "longEventPending": False}}
        if tool == "jawa/fire_incident":
            return {"success": True}
        if tool == "jawa/list_things":
            if self.fail_list:
                return {"success": False, "error": "bridge failure"}
            self.list_reads += 1
            if not self.spawned:
                return {"success": True, "things": []}
            if not self.alive_at_end and self.list_reads >= 4:
                return {"success": True, "things": []}
            x = 50 + (self.list_reads if self.moves else 0)
            # Matches real JawaBenchTerrainTools.ThingListRow (no 'size' field).
            return {"success": True, "things": [{
                "id": "RM_Middenshell1", "def": "RM_Middenshell",
                "x": x, "z": 60, "rot": 0, "hitPoints": 2000,
            }]}
        if tool == "jawa/inspect_string":
            self.inspect_calls += 1
            return {"success": True, "text": "Middenshell\nFootprint: %s\nCrawling" % self.footprint}
        if tool == "rimworld/set_time_speed":
            return {"success": True}
        if tool == "rimworld/pause_game":
            self.paused = bool(p.get("pause"))
            return {"success": True}
        raise AssertionError("unexpected bridge tool: %s %r" % (tool, p))


def run_script(bridge, log_path):
    fake_rb = types.ModuleType("rimbridge_client")
    fake_rb.resolve_endpoint = lambda: ("127.0.0.1", 0, "tok")

    class _Client:
        def __init__(self, **kw):
            pass

        def connect(self):
            pass

        def call(self, t, p=None):
            return bridge.call(t, p)

    fake_rb.RimBridge = _Client

    fake_gp = types.ModuleType("game_paths")
    fake_gp.PLAYER_LOG = log_path

    class _Buf(io.StringIO):
        def reconfigure(self, **_kw):
            pass

    buf = _Buf()
    rc = 0
    saved_rb = sys.modules.get("rimbridge_client")
    saved_gp = sys.modules.get("game_paths")
    sys.modules["rimbridge_client"] = fake_rb
    sys.modules["game_paths"] = fake_gp
    try:
        with mock.patch("time.sleep", lambda _s: None), contextlib.redirect_stdout(buf):
            try:
                runpy.run_path(TARGET, run_name="__main__")
            except SystemExit as e:
                code = e.code
                rc = 0 if code is None else (code if isinstance(code, int) else 1)
            except OSError as e:
                rc = -1
                buf.write("OSError: %s\n" % e)
    finally:
        if saved_rb is None:
            sys.modules.pop("rimbridge_client", None)
        else:
            sys.modules["rimbridge_client"] = saved_rb
        if saved_gp is None:
            sys.modules.pop("game_paths", None)
        else:
            sys.modules["game_paths"] = saved_gp
    return rc, buf.getvalue()


def main():
    fails = []

    def check(name, ok, detail=""):
        print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
        if not ok:
            fails.append(name)

    with tempfile.TemporaryDirectory() as td:
        log_path = os.path.join(td, "Player.log")
        with open(log_path, "w", encoding="utf-8") as fh:
            fh.write("startup line\n")

        b_ok = FakeBridge(regen_delay_polls=2)
        rc, out = run_script(b_ok, log_path)
        check("happy path exits 0", rc == 0, "rc=%s out=%r" % (rc, out[-300:]))
        check("waited for new mapId", b_ok.map_id == 6 and b_ok.biome == "RM_Wastes",
              "map_id=%s biome=%s" % (b_ok.map_id, b_ok.biome))
        check("read footprint via jawa/inspect_string", b_ok.inspect_calls >= 2,
              "inspect_calls=%d" % b_ok.inspect_calls)
        check("game left paused at end", b_ok.paused is True, "paused=%s" % b_ok.paused)

        rc_ns, out_ns = run_script(FakeBridge(spawned=False), log_path)
        check("not spawned exits 1", rc_ns == 1, "rc=%s out=%r" % (rc_ns, out_ns[-200:]))

        rc_st, out_st = run_script(FakeBridge(moves=False), log_path)
        check("stationary shell exits 1", rc_st == 1, "rc=%s out=%r" % (rc_st, out_st[-200:]))

        rc_cu, out_cu = run_script(FakeBridge(alive_at_end=False), log_path)
        check("culled shell exits 1", rc_cu == 1, "rc=%s out=%r" % (rc_cu, out_cu[-200:]))

        rc_fp, out_fp = run_script(FakeBridge(footprint="5x5"), log_path)
        check("wrong footprint (5x5) exits 1", rc_fp == 1, "rc=%s out=%r" % (rc_fp, out_fp[-200:]))

        rc_wb, out_wb = run_script(FakeBridge(regen_biome="TemperateForest"), log_path)
        check("wrong biome exits 2 (UNMEASURED)", rc_wb == 2, "rc=%s out=%r" % (rc_wb, out_wb[-200:]))

        rc_fl, out_fl = run_script(FakeBridge(fail_list=True), log_path)
        check("failed list_things exits 2 (UNMEASURED)", rc_fl == 2, "rc=%s out=%r" % (rc_fl, out_fl[-200:]))

    print("%d failure(s)" % len(fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
