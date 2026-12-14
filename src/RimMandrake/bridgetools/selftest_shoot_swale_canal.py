#!/usr/bin/env python3
"""Offline selftest for shoot_swale_canal.py against an exact 4-connected model of
RM_MapComponent_Excavation.TrySetBodyWaterM (jawa/flowworks_excavation_drive).

Verifies:
  1. The dry, half-filled, and full segments are separate dug bodies so TrySetBodyWaterM
     leaves dry at 0.0 m, half at 0.5 m, and full at 1.0 m (a connected channel floods all
     three to 1.0 m).
  2. Regen waits for a new mapId (not the pre-regen map) and aborts UNMEASURED (exit 2)
     if the regenerated map is not RM_FloodedCanyon.
  3. Excavation drive failures exit non-zero instead of silently returning 0.
"""
import contextlib
import io
import os
import runpy
import sys
import types
import unittest.mock as mock

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = os.path.join(HERE, "shoot_swale_canal.py")


class FakeBridge:
    def __init__(self, *, regen_delay_polls=0, regen_biome=None, fail_drive=False, fail_clear=False, fail_shot=None):
        self.tile = 77
        self.map_id = 10
        self.biome = "TemperateForest"
        self.painted_biome = None
        self.regen_pending = 0
        self.regen_delay_polls = regen_delay_polls
        self.regen_biome = regen_biome
        self.fail_drive = fail_drive
        self.fail_clear = fail_clear
        self.fail_shot = fail_shot
        self.clears = []
        self.depth = {}     # (x, z) -> int notches
        self.water_m = {}   # (x, z) -> float metres
        self.shots = {}     # fileName -> params
        self.calls = []

    def _maybe_finish_regen(self):
        if self.regen_pending > 0:
            self.regen_pending -= 1
            if self.regen_pending == 0:
                self.map_id += 1
                self.biome = self.regen_biome if self.regen_biome is not None else (self.painted_biome or self.biome)

    def _set_body_water(self, seed, metres):
        if self.depth.get(seed, 0) == 0:
            return 0, 0
        body = [seed]
        seen = {seed}
        deepest = 0
        k = 0
        while k < len(body):
            cx, cz = body[k]
            k += 1
            deepest = max(deepest, self.depth[(cx, cz)])
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nb = (cx + dx, cz + dz)
                if self.depth.get(nb, 0) > 0 and nb not in seen:
                    seen.add(nb)
                    body.append(nb)
        for c in body:
            d = self.depth[c]
            local = max(0.0, min(d * 0.5, metres - (deepest - d) * 0.5))
            self.water_m[c] = round(local, 4)
        return len(body), len(body)

    def call(self, tool, params=None):
        p = dict(params or {})
        self.calls.append((tool, p))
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
        if tool == "jawa/clear_area":
            self.clears.append(p)
            if self.fail_clear:
                return {"success": False, "error": "planted failure"}
            if p.get("dryRun", True) is not False:   # the companion's clear_area is a dry run unless dryRun=False
                return {"success": True, "dryRun": True, "wouldDestroy": 12}
            return {"success": True, "dryRun": False, "destroyedCount": 12}
        if tool == "jawa/flowworks_excavation_drive":
            if self.fail_drive:
                return {"success": False, "error": "planted failure"}
            c = (p["x"], p["z"])
            self.depth[c] = self.depth.get(c, 0) + int(p.get("deepenLevels", 0))
            self.water_m.setdefault(c, 0.0)
            w = float(p.get("setBodyWaterM", -1.0))
            body_cells = 0
            if w >= 0:
                _, body_cells = self._set_body_water(c, w)
            return {"success": True, "depth": self.depth[c], "waterM": self.water_m[c], "bodyCells": body_cells}
        if tool == "jawa/canal_cell_report":
            return {"success": True, "cell": {"x": p["x"], "z": p["z"]}, "terrain": "Soil"}
        if tool == "rimworld/step_game_ticks":
            return {"success": True}
        if tool == "rimworld/screenshot_cell_rect":
            if p["fileName"] == self.fail_shot:
                return {"success": False, "message": "capture refused"}
            self.shots[p["fileName"]] = p
            return {"success": True, "path": "/fake/%s.png" % p["fileName"]}
        raise AssertionError("unexpected bridge tool: %s %r" % (tool, p))


def run_script(bridge):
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
    class _Buf(io.StringIO):
        def reconfigure(self, **_kw):
            pass

    buf = _Buf()
    rc = 0
    saved_rb = sys.modules.get("rimbridge_client")
    sys.modules["rimbridge_client"] = fake_rb
    try:
        with mock.patch("time.sleep", lambda _s: None), contextlib.redirect_stdout(buf):
            try:
                runpy.run_path(TARGET, run_name="__main__")
            except SystemExit as e:
                code = e.code
                rc = 0 if code is None else (code if isinstance(code, int) else 1)
    finally:
        if saved_rb is None:
            sys.modules.pop("rimbridge_client", None)
        else:
            sys.modules["rimbridge_client"] = saved_rb
    return rc, buf.getvalue()


def cells_in_rect(shot):
    x0, z0, w, h = shot["x"], shot["z"], shot["width"], shot["height"]
    return {(x, z) for x in range(x0, x0 + w) for z in range(z0, z0 + h)}


def main():
    fails = []

    def check(name, ok, detail=""):
        print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
        if not ok:
            fails.append(name)

    # 1. Happy path with delayed map regen: segments stay separated and keep 0.0 / 0.5 / 1.0 m.
    b = FakeBridge(regen_delay_polls=2)
    rc, out = run_script(b)
    check("happy path exits 0", rc == 0, "rc=%s out=%r" % (rc, out[-300:]))
    check("waited for new mapId before digging", b.map_id == 11 and b.biome == "RM_FloodedCanyon",
          "map_id=%s biome=%s" % (b.map_id, b.biome))
    check("all four reference screenshots taken",
          {"swale_all", "swale_dry", "swale_half", "swale_full"}.issubset(b.shots),
          sorted(b.shots))
    for seg_name, want_m in (("swale_dry", 0.0), ("swale_half", 0.5), ("swale_full", 1.0)):
        shot = b.shots.get(seg_name)
        dug = [c for c in (cells_in_rect(shot) if shot else ()) if b.depth.get(c, 0) > 0]
        levels = sorted({b.water_m[c] for c in dug})
        check("%s dug cells all at %.1fm" % (seg_name, want_m),
              bool(dug) and levels == [want_m],
              "dug=%d waterM=%s" % (len(dug), levels))

    # 2. Wrong biome after regen must abort UNMEASURED (exit 2), not silently shoot.
    b_wrong = FakeBridge(regen_biome="TemperateForest")
    rc_w, out_w = run_script(b_wrong)
    check("wrong biome after regen exits 2 (UNMEASURED)", rc_w == 2 and not b_wrong.shots,
          "rc=%s shots=%s out=%r" % (rc_w, list(b_wrong.shots), out_w[-200:]))

    # 3. Excavation failure must exit non-zero (1).
    b_fail = FakeBridge(fail_drive=True)
    rc_f, out_f = run_script(b_fail)
    check("excavation drive failure exits 1", rc_f == 1, "rc=%s out=%r" % (rc_f, out_f[-200:]))

    # 4. The site is cleared for real: clear_area is a dry run unless dryRun=False (bridge review 2026-12-13,
    #    swale-clear-area-is-dry-run), so the happy path must have passed dryRun=False.
    check("clear_area destroys (dryRun=False)", [c.get("dryRun") for c in b.clears] == [False], b.clears)

    # 5. A clear that fails leaves an uncleared site: UNMEASURED (exit 2), no screenshot.
    b_clear = FakeBridge(fail_clear=True)
    rc_c, out_c = run_script(b_clear)
    check("clear_area failure exits 2 (UNMEASURED)", rc_c == 2 and not b_clear.shots and "UNMEASURED" in out_c,
          "rc=%s shots=%s out=%r" % (rc_c, list(b_clear.shots), out_c[-200:]))

    b_shot = FakeBridge(fail_shot="swale_full")
    rc_s, out_s = run_script(b_shot)
    check("a refused screenshot exits nonzero", rc_s != 0, out_s[-200:])

    print("%d failure(s)" % len(fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
