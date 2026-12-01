"""Timed persistent transport + mock game.

TimedTransport wraps ONE RimBridge socket (opened once, reused for every call),
records per-call wall time, and offers call_many(): send N requests back-to-back,
then collect N responses by id. Pipelining is OPT-IN (pipeline=True) and buys NOTHING:
MEASURED 2026-10-21 by pipecheck.py (full list, 3 live runs) it is correct (30/30 replies,
all stable fields match serial) but runs at 16.6 ms/call exactly like serial, speedup
0.98-1.00 -- the bridge answers one request per frame. With it off, call_many is a plain
loop on the same socket (still no spawn/reconnect cost); that is the fast path.

MockTransport + MockGame implement the same `.call/.list_tools/.call_many` surface
over an in-memory game, so preflight/bars/selftests run with the game down.
The mock encodes the response shapes this package ASSUMES (see MockGame); they are
modelled on skills/rimbridge and rimdrive.session reads and are unproven against the
live bridge until the first live preflight.
"""
import json
import os
import sys
import time
import uuid

_UTILS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _UTILS not in sys.path:
    sys.path.insert(0, _UTILS)


class CallLog(object):
    def __init__(self):
        self.rows = []          # (tool, ms, ok)

    def add(self, tool, ms, ok):
        self.rows.append((tool, ms, ok))

    def summary(self):
        ms = sorted(r[1] for r in self.rows)
        by = {}
        for t, m, ok in self.rows:
            d = by.setdefault(t, {"n": 0, "ms": 0.0, "err": 0})
            d["n"] += 1
            d["ms"] += m
            d["err"] += 0 if ok else 1
        n = len(ms)
        return {"n": n, "total_ms": round(sum(ms), 3),
                "mean_ms": round(sum(ms) / n, 4) if n else 0,
                "p50_ms": round(ms[n // 2], 4) if n else 0,
                "p95_ms": round(ms[min(n - 1, int(n * .95))], 4) if n else 0,
                "by_tool": {k: {"n": v["n"], "mean_ms": round(v["ms"] / v["n"], 4),
                                "errors": v["err"]} for k, v in by.items()}}


class TimedTransport(object):
    """Wrap a RimBridge (or anything with .call/.list_tools)."""

    def __init__(self, rb, pipeline=False, log=None):
        self.rb = rb
        self.pipeline = pipeline
        self.log = CallLog() if log is None else log

    def __enter__(self):
        self.rb.__enter__()
        return self

    def __exit__(self, *a):
        return self.rb.__exit__(*a)

    def list_tools(self):
        return self.rb.list_tools()

    def call(self, tool, params=None, check=True):
        t0 = time.perf_counter()
        ok = False
        params = dict(params or {})
        if tool == "rimworld/step_game_ticks":
            # the tool gives up after ~10 s (~316 ticks) unless told otherwise, and reports a clean stop
            params.setdefault("timeoutMs", 120000)
        try:
            r = self.rb.call(tool, params, check)
            ok = True
            return r
        finally:
            self.log.add(tool, (time.perf_counter() - t0) * 1000.0, ok)

    def call_many(self, calls):
        """calls: [(tool, params)] -> [result | Exception]. Order preserved."""
        # A mutating call never rides the pipeline: rb.call is where its evidence and INDETERMINATE marker are
        # written (BRIDGE_CALL_EVIDENCE_WIRE_LOST_REPLY_UNKNOWN), so only all-read-only batches are pipelined.
        mutating = any(not self.rb.looks_read_only(t, p) for t, p in calls) if hasattr(self.rb, "looks_read_only") \
            else True
        if not (self.pipeline and hasattr(self.rb, "_send")) or mutating:
            out = []
            for tool, params in calls:
                try:
                    out.append(self.call(tool, params))
                except Exception as ex:   # reported per-call, never swallowed
                    out.append(ex)
            return out
        from rimbridge_client import GABP_VERSION, _retired, RetiredToolError, RimBridgeError, RimBridgeTransportError
        # Validate the WHOLE batch before the first send: a refusal after some requests are on the wire leaves their
        # replies unread, and the next rb.call dies on "unexpected response id" (the stream desyncs).
        for index, (tool, params) in enumerate(calls):
            try:
                why = _retired(tool)
                if why is not None:
                    raise RetiredToolError("%s is RETIRED: %s" % (tool, why))
                self.rb.check_params(tool, params)
            except (RimBridgeError, ValueError) as ex:
                return [ex if i == index else RuntimeError("batch was refused before sending: %s" % tool)
                        for i in range(len(calls))]
        t0 = time.perf_counter()
        ids = []
        got = {}
        failure = None
        abandoned = getattr(self.rb, "abandoned", None)
        if abandoned is None:
            abandoned = self.rb.abandoned = set()
        # BRIDGE_DEADLINES_UNIFY_ONE_ABSOLUTE_POLICY: the batch has ONE absolute deadline (each call's timeout, summed:
        # the bridge serialises them), so events arriving between replies cannot stretch it the way per-read timeouts did
        import load_policy
        if getattr(self.rb, "timeout", None) is not None:
            self.rb._deadline = load_policy.Deadline(self.rb.timeout * len(calls))
            self.rb._events_at_send = len(self.rb.events)
        try:
            for tool, params in calls:
                rid = str(uuid.uuid4())
                ids.append(rid)
                self.rb._send({"v": GABP_VERSION, "id": rid, "type": "request",
                               "method": "tools/call",
                               "params": {"name": tool, "arguments": params or {}}})
            pending = set(ids)
            while pending:
                msg = self.rb._recv_raw()
                if msg.get("type") == "event":
                    self.rb.events.append(msg)
                    continue
                rid = msg.get("id")
                if rid in abandoned:
                    abandoned.discard(rid)
                    continue
                if rid not in pending:
                    if hasattr(self.rb, "close"):
                        self.rb.close()
                    raise RimBridgeTransportError("unexpected response id %r in batch" % rid)
                got[rid] = msg
                pending.remove(rid)
        except (RimBridgeError, OSError) as ex:
            # The next read discards late answers for the IDs that this batch gave up on.
            abandoned.update(r for r in ids if r not in got)
            failure = ex
        finally:
            self.rb._deadline = None
        per = (time.perf_counter() - t0) * 1000.0 / max(1, len(calls))
        out = []
        for index, (tool, _) in enumerate(calls):
            m = got.get(ids[index]) if index < len(ids) else None
            if m is None:
                out.append(failure or RuntimeError("no response for %s" % tool))
                self.log.add(tool, per, False)
            elif m.get("error"):
                e = m["error"]
                out.append(RuntimeError("%s failed: %s" % (
                    tool, e.get("message") if isinstance(e, dict) else e)))
                self.log.add(tool, per, False)
            else:
                out.append(m.get("result"))
                self.log.add(tool, per, True)
        return out


# ---------------------------------------------------------------- the mock

class MockGame(object):
    """In-memory game answering the calls preflight/bars/rimdrive make.

    `faults` injects the failure classes preflight must catch:
      zombie (get_game_info lacks ticksGame), modal (a window open),
      running (not paused), pause_lies (pause_game succeeds, ticks keep moving), dev_off, god_off,
      dirty (stray thing/pawn in the test area), unfrozen (never advances ticks).
    """
    TOOLS = ["rimbridge/ping", "rimbridge/get_bridge_status", "rimworld/get_game_info",
             "rimworld/pause_game", "rimworld/set_god_mode", "rimworld/get_ui_state",
             "rimworld/get_cell_info", "jawa/map_info", "jawa/list_pawns",
             "jawa/list_things", "jawa/destroy_batch", "jawa/damage",
             "jawa/spawn_thing", "jawa/time_clock",
             "jawa/set_terrain_batch", "jawa/get_terrain_batch", "jawa/set_fog", "jawa/set_roof_batch",
             "jawa/get_roof_batch", "jawa/weather_set", "jawa/weather_get", "jawa/time_set_ticks",
             "jawa/spawn_batch", "jawa/spawn_pawn", "jawa/log_autoopen_suppress", "jawa/map_commit", "jawa/pawn_health", "jawa/pawn_need",
             "jawa/set_pawn_skill", "jawa/set_draft", "jawa/set_work_priority", "jawa/paint_area",
             "jawa/mod_settings_field", "jawa/dlc_status", "jawa/thing_stats", "jawa/clear_ui",
             "jawa/window_list_close", "jawa/get_defs", "jawa/pawn_force_mental_break", "jawa/pawn_get", "jawa/pawn_force_incapacitate",
             "jawa/ordered_job", "rimworld/step_game_ticks", "rimworld/screenshot_cell_rect",
             "rimworld/get_camera_state", "rimworld/jump_camera_to_cell", "rimworld/take_screenshot",
             "jawa/running_mods"]

    # mod settings that are not a "True" bool, as the game prints their shipped default (Graffiti's RM_GraffitiSettings)
    NON_BOOL_DEFAULTS = {"paintIntervalTicks": "250", "raiderPressureMode": "0", "raiderPressurePush": "1.5"}

    def __init__(self, faults=(), mods=("ludeon.rimworld",), sizex=200, sizez=200):
        self.faults = set(faults)
        self.ticks = 1000
        self.paused = "running" not in self.faults
        self.dev = "dev_off" not in self.faults
        self.god = "god_off" not in self.faults
        self.windows = ["Dialog_NodeTree"] if "modal" in self.faults else []
        self.size = (sizex, sizez)
        self.things = {}                       # (x,z) -> [defName]
        self.next_id = 1
        self.pawns = []
        if "dirty" in self.faults:
            self.things[(100, 100)] = ["Wall"]
        self.mods = list(mods)
        self.terrain = {}                      # (x,z) -> terrain def
        self.weather = "Rain"
        self.hour = 6
        self.settings = {}                     # field -> str
        self.stuff = {}

    def _tick(self):
        if not self.paused and "unfrozen" not in self.faults:
            self.ticks += 60
        if "pause_lies" in self.faults:
            self.ticks += 60

    ext = None      # optional per-mod extension: ext(game, tool, params) -> result, or None to fall through

    def handle(self, tool, p):
        p = p or {}
        self._tick()
        if self.ext is not None:
            r = self.ext(self, tool, p)
            if r is not None:
                return r
        if tool == "rimbridge/ping":
            return {"success": True, "pong": True}
        if tool == "rimbridge/get_bridge_status":
            return {"success": True, "state": {"paused": self.paused, "timeSpeed": 0 if self.paused else 1}}
        if tool == "rimworld/get_game_info":
            if "zombie" in self.faults:
                return {"success": True}             # loaded-looking, no tick counter
            return {"success": True, "ticksGame": self.ticks,
                    "devModeEnabled": self.dev, "godMode": self.god}
        if tool == "rimworld/pause_game":
            self.paused = bool(p.get("pause"))
            return {"success": True, "paused": self.paused}
        if tool == "rimworld/set_god_mode":
            self.god = bool(p.get("enabled"))
            return {"success": True}
        if tool == "rimworld/get_ui_state":
            return {"success": True, "floatMenuOpen": False,
                    "windows": [{"type": "Verse.ImmediateWindow"}] + [{"type": w} for w in self.windows]}
        if tool == "jawa/map_info":
            return {"success": True, "sizeX": self.size[0], "sizeZ": self.size[1]}
        if tool == "jawa/time_clock":
            return {"success": True, "ticksGame": self.ticks, "hour": self.hour}
        if tool == "rimworld/get_cell_info":
            x, z = p["x"], p["z"]
            if not (0 <= x < self.size[0] and 0 <= z < self.size[1]):
                return {"success": False, "message": "out of bounds"}
            return {"success": True, "cell": {"things": [{"defName": d} for d in self.things.get((x, z), [])]}}
        if tool == "jawa/list_pawns":
            if p.get("rect"):    # the live tool filters by rect
                x, z, w, h = [int(v) for v in str(p["rect"]).split(",")]
                return {"success": True, "pawns": [q for q in self.pawns if q.get("x") is not None
                                                   and x <= q["x"] < x + w and z <= q["z"] < z + h]}
            return {"success": True, "pawns": list(self.pawns)}
        if tool == "jawa/list_things":
            x, z, w, h = [int(v) for v in str(p["rect"]).split(",")]
            want = {d.strip() for d in str(p.get("defName") or "").split(",") if d.strip()}
            out = [{"defName": d, "def": d, "id": "%s#%d_%d" % (d, cx, cz), "x": cx, "z": cz, "position": {"x": cx, "z": cz}}
                   for (cx, cz), ds in self.things.items()
                   if x <= cx < x + w and z <= cz < z + h for d in ds if not want or d in want]
            return {"success": True, "things": out, "isCompleteList": True}
        if tool == "jawa/set_terrain_batch":
            for op in str(p["ops"]).split(";"):
                name, rect = op.split(":")
                x, z, w, h = [int(v) for v in rect.split(",")]
                for cx in range(x, x + w):
                    for cz in range(z, z + h):
                        self.terrain[(cx, cz)] = name
            return {"success": True}
        if tool == "jawa/get_terrain_batch":
            x, z, w, h = [int(v) for v in str(p["rects"]).split(",")]
            return {"success": True, "cells": [self.terrain.get((cx, cz), "Soil")
                                               for cx in range(x, x + w) for cz in range(z, z + h)]}
        if tool in ("jawa/log_autoopen_suppress", "jawa/map_commit"):
            return {"success": True}
        if tool == "jawa/pawn_force_mental_break":
            for q in self.pawns:
                if q["id"] == p.get("pawn"):
                    q["painting"] = True
                    return {"success": True, "started": True,
                            "mentalStateAfter": "RM_GraffitiPaintingSpreeState"}
            return {"success": False, "message": "no such pawn"}
        if tool == "jawa/pawn_get":
            return {"success": True, "job": "RM_PaintGraffitiJob"}
        if tool == "jawa/ordered_job":
            q = next((q for q in self.pawns if q["id"] == p.get("pawnId")), None)
            if q is None:
                return {"success": False}
            self._paint(q["x"], q["z"])
            return {"success": True, "accepted": True, "nowRunningRequested": True}
        if tool == "rimworld/step_game_ticks":
            n = int(p.get("ticks") or 0)
            self.ticks += n
            for q in self.pawns:
                if q.get("painting"):
                    for _ in range(max(1, n // 250)):
                        self._paint(q["x"], q["z"])
            return {"success": True}
        if tool in ("jawa/set_fog", "jawa/set_roof_batch", "jawa/set_draft", "jawa/set_work_priority",
                    "jawa/paint_area", "jawa/pawn_health", "jawa/pawn_need", "jawa/set_pawn_skill",
                    "jawa/clear_ui", "jawa/window_list_close",
                    "rimworld/jump_camera_to_cell"):
            return {"success": True}
        if tool == "jawa/get_roof_batch":
            return {"success": True, "roofedCells": 0}
        if tool == "jawa/weather_set":
            self.weather = p.get("weather")
            return {"success": True}
        if tool == "jawa/weather_get":
            return {"success": True, "weather": self.weather}
        if tool == "jawa/time_set_ticks":
            self.hour = (self.hour + (int(p["ticks"]) - self.ticks) / 2500.0) % 24
            self.ticks = int(p["ticks"])
            return {"success": True}
        if tool == "jawa/spawn_batch":
            for op in str(p["ops"]).split(";"):
                name, xy = op.split(":")
                x, z = [int(v) for v in xy.split(",")[:2]]
                self.things.setdefault((x, z), []).append(name)
            return {"success": True}
        if tool == "jawa/spawn_pawn":
            pid = "Pawn%d" % self._id()
            self.pawns.append({"id": pid, "x": p.get("x"), "z": p.get("z"), "painting": False})
            return {"success": True, "pawns": [{"id": pid}]}
        if tool == "jawa/mod_settings_field":
            key = p["field"]
            if p.get("action") == "set":
                self.settings[key] = p["value"]
            return {"success": True, "value": self.settings.get(key, self.NON_BOOL_DEFAULTS.get(key, "True"))}
        if tool == "jawa/running_mods":
            return {"success": True, "count": len(self.mods), "packageIds": list(self.mods)}
        if tool == "jawa/dlc_status":
            return {"success": True, "dlcs": ["Royalty", "Ideology", "Biotech", "Anomaly", "Odyssey"]}
        if tool == "jawa/thing_stats":
            return {"success": True, "things": [{"id": p["thing"], "stats": [
                {"defName": p.get("stats"),
                "value": -15.0 if str(p["thing"]).startswith("RM_Graffiti_Vandal") else -3.0}]}]}
        if tool == "jawa/get_defs":
            return {"success": True, "foundCount": 1, "notFound": []}
        if tool == "rimworld/screenshot_cell_rect":
            return self._cell_rect_shot(p)
        if tool == "rimworld/get_camera_state":
            return {"success": True, "rootSize": 12.0}
        if tool == "jawa/spawn_thing":
            self.things.setdefault((p["x"], p["z"]), []).append(p["defName"])
            return {"success": True, "id": self._id()}
        if tool == "jawa/destroy_batch":
            x, z, w, h = [int(v) for v in str(p["rects"]).split(",")]
            cats = str(p.get("categories") or "Plant")
            if "Pawn" in cats:    # live: refused; and no category ever removes a pawn
                return {"success": False, "message": "destroy_batch never removes pawns (DESTROY_BATCH_NEVER_KILLS_PAWNS_1)"}
            if cats in ("All", "Filth", "Building"):
                for k in [k for k in self.things if x <= k[0] < x + w and z <= k[1] < z + h]:
                    del self.things[k]
            return {"success": True}
        if tool == "jawa/pawn_force_incapacitate":
            before = len(self.pawns)
            self.pawns = [q for q in self.pawns if q.get("id") != p.get("pawn")]
            return {"success": len(self.pawns) < before or p.get("action") != "kill"}
        if tool == "jawa/damage":
            self.pawns = [q for q in self.pawns if q.get("id") != p.get("thingId")]
            return {"success": True}
        raise RuntimeError("mock: unknown tool %s" % tool)

    MARKS = ["RM_Graffiti_Vandal", "RM_Graffiti_Tag_A", "RM_Graffiti_Tag_B", "RM_Graffiti_ThrowUp_A",
             "RM_Graffiti_Scratches", "RM_Graffiti_TallyMarks", "RM_Graffiti_WarningGlyph"]

    _SHOT_K, _SCREEN = 472.8, (2304, 985)       # live 2026-11-05: px per cell = 472.8 / rootSize, 2304x985 screen
    _shot_dir = None

    def _cell_rect_shot(self, p):
        """As the live tool answers (D:\\ClaudeWork\\rimmandrake\\testpilot_GRAFFITI_NORTHSTAR_GREEN_FULL_1\\g19\\zt_*.txt): the
        crop's clipRect at the applied zoom (the current rootSize 24 when none is asked), fullyVisible, the camera's viewRect, and
        a real PNG of that size, so modcheck/play_zoom.py can calibrate and stitch against the mock."""
        import tempfile
        root = float(p.get("rootSize") or 24.0)
        ppc = self._SHOT_K / root
        pad = int(p.get("paddingCells") or 0)
        w, h = int(p.get("width") or 1) + 2 * pad, int(p.get("height") or 1) + 2 * pad
        vw, vh = self._SCREEN[0] / ppc, self._SCREEN[1] / ppc
        cw, ch = max(1, int(round(w * ppc))), max(1, int(round(h * ppc)))
        if MockGame._shot_dir is None:
            MockGame._shot_dir = tempfile.mkdtemp(prefix="ns_mock_shots_")
        path = os.path.join(MockGame._shot_dir, "%s__cell_rect.png" % (p.get("fileName") or uuid.uuid4().hex[:8]))
        try:
            from PIL import Image
            Image.new("RGB", (cw, ch), (90, 90, 90)).save(path)
        except Exception:              # noqa: BLE001 - no PIL: the path stays absent, as a lost shot would be
            pass
        return {"success": True, "path": path, "clipRect": {"x": 0, "y": 0, "width": cw, "height": ch},
                "paddedRect": {"x": int(p.get("x", 0)) - pad, "z": int(p.get("z", 0)) - pad, "width": w, "height": h},
                "fullyVisible": w <= vw and h <= vh, "appliedRootSize": root,
                "cameraDuringCapture": {"rootSize": root, "viewRect": {"width": int(vw), "height": int(vh)}}}

    def _paint(self, px, pz):
        """Mock of JobDriver_PaintGraffiti: a mark on the floor cell cardinal to the nearest wall."""
        walls = [k for k, ds in self.things.items() if "Wall" in ds and abs(k[0] - px) <= 12 and abs(k[1] - pz) <= 12]
        if not walls:
            return
        wx, wz = min(walls, key=lambda k: abs(k[0] - px) + abs(k[1] - pz))
        for cz in (wz + 1, wz - 1):
            if "Wall" not in self.things.get((wx, cz), []):
                self.painted = getattr(self, "painted", 0) + 1
                self.things.setdefault((wx, cz), []).append(self.MARKS[self.painted % len(self.MARKS)])
                return

    def _id(self):
        self.next_id += 1
        return self.next_id


class MockTransport(object):
    """Same surface as TimedTransport, over a MockGame. Times calls too."""

    def __init__(self, game=None, latency_ms=0.0):
        self.game = game or MockGame()
        self.latency = latency_ms / 1000.0
        self.log = CallLog()
        self.pipeline = False

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def list_tools(self):
        return [{"name": n} for n in self.game.TOOLS]

    def call(self, tool, params=None, check=True):
        t0 = time.perf_counter()
        ok = False
        try:
            if self.latency:
                time.sleep(self.latency)
            r = self.game.handle(tool, params)
            ok = True
            return r
        finally:
            self.log.add(tool, (time.perf_counter() - t0) * 1000.0, ok)

    def call_many(self, calls):
        out = []
        for tool, params in calls:
            try:
                out.append(self.call(tool, params))
            except Exception as ex:
                out.append(ex)
        return out
