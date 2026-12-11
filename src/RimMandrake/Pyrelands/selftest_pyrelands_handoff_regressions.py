#!/usr/bin/env python3
"""Offline regression checks for the Ignition handoff repair."""
import contextlib
import sys
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent
UTILS = HERE.parent / "Utils"
for _p in (str(HERE), str(UTILS), str(UTILS / "modcheck")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import ignition_handoff_live as live  # noqa: E402
import validation as V  # noqa: E402

SRC = HERE / "Source"


def _parse_rect(rect_s):
    x, z, w, h = (int(v) for v in rect_s.split(","))
    return x, z, w, h


def _in_rect(rect, x, z):
    rx, rz, w, h = rect
    return rx <= x < rx + w and rz <= z < rz + h


class _FakeSession:
    def __init__(self, fake_t):
        self.t = fake_t
        self.tracked = []

    def track(self, kind, pid, **kw):
        self.tracked.append((kind, pid, kw))

    def call(self, tool, **kw):
        return self.t.bridge_call(tool, **kw)


class _FakeT:
    """Faithful minimal bridge for one_ash_one_smoke_harm:
    - jawa/make_empty_room models GenDebug.ClearArea(r, map), which vanishes pawns inside r (no corpse),
      reproducing HARNESS_REPAIR_CAUSE_04403525 (J20261207T100741Z-90bd6a.a1).
    - jawa/destroy_batch skips pawns (like JawaBench).
    - jawa/build_batch + jawa/set_roof_batch never vanish pawns.
    """

    def __init__(self, size=(250, 250), colonists=None, geysers=None, fail_build=False, fail_roof=False,
                 fail_list_pawns=False, truncated_pawns=0, fail_list_things=False,
                 vanish_outdoor_during_smoke=False, refuse_outdoor_undraft=False):
        self.size = size
        self.upstream_failed = False
        self._why = None
        self.anchor = None
        self.notes = []
        self.gen = {}
        self.calls = []
        self.weather = "Clear"
        self.ash_depth = 0.0
        self.walls = set()
        self.doors = set()
        self.roofs = set()
        self.geysers = list(geysers or ())
        self.fail_build = fail_build
        self.fail_roof = fail_roof
        self.fail_list_pawns = fail_list_pawns
        self.truncated_pawns = truncated_pawns
        self.fail_list_things = fail_list_things
        self.vanish_outdoor_during_smoke = vanish_outdoor_during_smoke
        self.refuse_outdoor_undraft = refuse_outdoor_undraft
        self._next_id = 81907
        self.pawns = {}
        for pid, (px, pz) in (colonists or {}).items():
            self.pawns[pid] = {
                "id": pid, "x": px, "z": pz, "isPlayer": True, "dead": False,
                "downed": False, "drafted": False, "health": {"hediffs": []},
            }
        self.session = _FakeSession(self)

    def _record(self, label, data):
        self.notes.append((label, data))

    def _sheltered(self, x, z):
        if (x, z) not in self.roofs:
            return False
        barrier = self.walls | self.doors
        # Check enclosed in a 7x7 ring around (x, z)
        return all((x - 3, cz) in barrier and (x + 3, cz) in barrier for cz in range(z - 3, z + 4)) and all(
            (cx, z - 3) in barrier and (cx, z + 3) in barrier for cx in range(x - 3, x + 4)
        )

    def vitals_snapshot(self):
        return {
            pid: {
                "dead": p["dead"],
                "downed": p["downed"],
                "food": 1.0,
                "mental": None,
                "hediffs": list(p["health"]["hediffs"]),
            }
            for pid, p in self.pawns.items()
            if p.get("isPlayer")
        }

    def bridge_call(self, tool, **kw):
        self.calls.append((tool, dict(kw)))
        if tool == "jawa/map_info":
            return {"success": True, "sizeX": self.size[0], "sizeZ": self.size[1]}
        if tool == "jawa/static_call":
            m = kw.get("method")
            if m == "ClearAsh":
                self.ash_depth = 0.0
                return {"success": True, "result": "0"}
            if m == "ProbeAsh":
                return {
                    "success": True,
                    "result": "cells=%d;ashed=2397;deep=146;depthSum=%.3f;max=10.252;sandGridMax=0.000;weather=%s"
                    % (self.size[0] * self.size[1], self.ash_depth, self.weather),
                }
        if tool == "jawa/weather_set":
            if kw.get("weather"):
                self.weather = kw["weather"]
            return {"success": True}
        if tool == "jawa/get_defs":
            return {
                "success": True,
                "defs": [
                    {"defName": live.IGN_SMOKE_HEDIFF, "found": True},
                    {"defName": live.RETIRED_SMOKE_HEDIFF, "found": False},
                ],
            }
        if tool == "jawa/map_fire":
            return {"success": True, "firesExtinguished": 0}
        if tool == "jawa/destroy_batch":
            # Real jawa/destroy_batch skips pawns and undestroyable things (like SteamGeyser).
            return {"success": True, "pawnsSkipped": 0}
        if tool == "jawa/set_roof_batch":
            ops = kw.get("ops", "")
            for part in ops.split(";"):
                if not part:
                    continue
                rdef, coords = part.split(":", 1)
                rx, rz, w, h = _parse_rect(coords)
                for cx in range(rx, rx + w):
                    for cz in range(rz, rz + h):
                        if rdef == "None":
                            self.roofs.discard((cx, cz))
                        elif not self.fail_roof:
                            self.roofs.add((cx, cz))
            if self.fail_roof and not ops.startswith("None:"):
                return {"success": True, "cellsChanged": 0, "cellsFailedVerify": 5, "cellsOutOfBounds": 0}
            return {"success": True, "cellsChanged": 49, "cellsFailedVerify": 0, "cellsOutOfBounds": 0}
        if tool == "jawa/set_terrain":
            return {"success": True}
        if tool == "jawa/export_things":
            rect = _parse_rect(kw["rect"])
            left = [{"def": "SteamGeyser", "x": gx, "z": gz} for gx, gz in self.geysers if _in_rect(rect, gx, gz)]
            return {"success": True, "things": left}
        if tool == "jawa/get_terrain_batch":
            return {"success": True, "ops": "%s:%s" % (V.SOIL, kw["rect"])}
        if tool == "rimworld/get_cells_info":
            rx, rz, w, h = kw["x"], kw["z"], kw["width"], kw["height"]
            cells = [{"x": cx, "z": cz, "roof": "RoofConstructed" if (cx, cz) in self.roofs else None}
                     for cx in range(rx, rx + w) for cz in range(rz, rz + h)]
            return {"success": True, "cells": cells}
        if tool == "jawa/make_empty_room":
            # Faithful model of JawaBenchDebugGems1.cs:232 GenDebug.ClearArea(r, map):
            # destroys every Thing in r with DestroyMode.Vanish, including pawns (no corpse left).
            rect = _parse_rect(kw["rect"])
            for pid in [k for k, p in self.pawns.items() if _in_rect(rect, p["x"], p["z"])]:
                del self.pawns[pid]
            rx, rz, w, h = rect
            door = (rx + w - 1, rz + h // 2)
            for cx in range(rx, rx + w):
                for cz in range(rz, rz + h):
                    self.roofs.add((cx, cz))
                    if cx in (rx, rx + w - 1) or cz in (rz, rz + h - 1):
                        (self.doors if (cx, cz) == door else self.walls).add((cx, cz))
            return {"success": True, "cellsWalled": 24, "cellsFloored": 49}
        if tool == "jawa/build_batch":
            ops = [o.strip() for o in kw.get("ops", "").split(";") if o.strip()]
            for o in ops:
                kind, coords = o.split(":", 1)
                cx, cz = (int(v) for v in coords.split(",")[:2])
                if kind == "Door":
                    self.doors.add((cx, cz))
                else:
                    self.walls.add((cx, cz))
            survived = len(ops) - 1 if self.fail_build else len(ops)
            return {"success": True, "placed": len(ops), "survived": survived, "failedCount": 0, "failed": []}
        if tool == "jawa/spawn_pawn":
            pid = "Human%d" % self._next_id
            self._next_id += 1
            self.pawns[pid] = {
                "id": pid, "x": kw["x"], "z": kw["z"], "isPlayer": True, "dead": False,
                "downed": False, "drafted": False, "health": {"hediffs": []},
            }
            return {"success": True, "pawns": [{"id": pid}]}
        if tool == "jawa/set_draft":
            p = self.pawns.get(kw["pawnId"])
            if p is None:
                return {"success": False, "error": "No pawn %r" % (kw.get("pawnId"),)}
            if self.refuse_outdoor_undraft and p["id"] == "Human81907" and kw["drafted"] is False:
                return {"success": False, "error": "undraft refused"}
            p["drafted"] = bool(kw.get("drafted"))
            return {"success": True}
        if tool == "jawa/list_pawns":
            if self.fail_list_pawns:
                return {"success": False, "error": "bridge unavailable"}
            return {
                "success": True,
                "pawns": [dict(p) for p in self.pawns.values()],
                "returned": len(self.pawns),
                "truncated": self.truncated_pawns,
            }
        if tool == "jawa/list_things":
            if self.fail_list_things:
                return {"success": False, "error": "bridge unavailable"}
            d = kw.get("defName")
            if d == "SteamGeyser":
                rows = [{"id": "G%d" % i, "def": "SteamGeyser", "x": gx, "z": gz}
                        for i, (gx, gz) in enumerate(self.geysers)]
                return {"success": True, "things": rows, "countMatched": len(rows), "truncated": 0, "scanned": 62500}
            return {"success": True, "things": [], "countMatched": 0, "truncated": 0, "scanned": 62500}
        return {"success": True}


class _FakeV:
    """Thin adapter exposing validation.py helpers on top of _FakeT without touching live settings/files."""

    SOIL = V.SOIL
    RUIN_NOT_A_RUIN = V.RUIN_NOT_A_RUIN
    _Unmeasured = V._Unmeasured

    def __init__(self, gen):
        self._GEN = gen

    def _teardown(self, **kw):
        return lambda fn: fn

    def _independent(self, t):
        t.upstream_failed = False

    @contextlib.contextmanager
    def _comp(self, t, name, **kw):
        yield t

    def _live(self, t):
        return not t.upstream_failed

    def _note(self, t, label, data):
        t._record(label, data)

    def _ok(self, r, what):
        return V._ok(r, what)

    def _fail(self, why):
        V._fail(why)

    def _unmeasured(self, t, why):
        V._unmeasured(t, why)

    def _isolate(self, t):
        pass

    def _extinguish(self, t):
        t.bridge_call("jawa/map_fire", action="extinguish", rect="0,0,%d,%d" % t.size)

    def _map_size(self, t):
        r = t.bridge_call("jawa/map_info") or {}
        return r.get("sizeX", 250), r.get("sizeZ", 250)

    def _pad(self, t, xz):
        t.anchor = xz

    def _rs(self, r):
        return V._rs(r)

    def _sky(self, t, weather):
        t.bridge_call("jawa/weather_set", weather=weather, lockWeather=True)

    def _wait(self, t, ticks):
        if t.weather == live.ASHFALL_WEATHER:
            t.ash_depth = 1144.388
        elif t.weather == live.SMOKE_WEATHER:
            for pid, p in list(t.pawns.items()):
                if not t._sheltered(p["x"], p["z"]):
                    if t.vanish_outdoor_during_smoke and p.get("drafted"):
                        del t.pawns[pid]
                        continue
                    p["health"]["hediffs"].append({"def": live.IGN_SMOKE_HEDIFF, "severity": 0.25})

    def _open_ground(self, t, rect, margin=0, soil=None):
        x, z, w, h = rect
        big = (x - margin, z - margin, w + 2 * margin, h + 2 * margin)
        t.bridge_call("jawa/destroy_batch", rects=V._rs(big), categories="All")
        t.bridge_call("jawa/set_roof_batch", ops="None:%s" % V._rs(big))
        ex = t.bridge_call("jawa/export_things", rect=V._rs(big), includePawns=False, includeItems=True, limit=5000)
        left = [th["def"] for th in (ex or {}).get("things") or []]
        if left:
            V._unmeasured(t, "SITE: %s could not be made open ground: %r" % (V._rs(big), left))

    def _spawn_colonist(self, t, x, z):
        r = t.bridge_call("jawa/spawn_pawn", kindDef="Colonist", x=x, z=z, faction="player", count=1)
        pid = r["pawns"][0]["id"]
        t.session.track("pawn", pid, x=x, z=z)
        return pid

    def _pawn_row(self, t, pid, rect=None, health=False):
        return t.pawns.get(pid)

    def _session_call(self, t, tool, **kw):
        return V._session_call(t, tool, **kw)


class _FakeSuite:
    def __init__(self):
        self.chains = {}

    def chain(self, name):
        def deco(fn):
            self.chains[name] = fn
            return fn
        return deco


def _run_smoke_chain(t):
    suite = _FakeSuite()
    live.register(suite, _FakeV(t.gen))
    pre = t.vitals_snapshot()
    suite.chains["one_ash_one_smoke_harm"](t)
    post = t.vitals_snapshot()
    return V.vitals_damage(pre, post)


class HandoffRegressions(unittest.TestCase):
    def test_polluted_probe_uses_the_live_fertility_cap(self):
        source = (SRC / "PyrelandsAshField.cs").read_text()
        probe = source.split("public static string ProbeCell", 1)[1].split("public static string ProbeRect", 1)[0]
        self.assertIn("EffectiveFertilityCap(m, c)", probe)
        self.assertIn("EffectiveFertilityCap(___map, loc)", source)

    def test_quickgrass_upwind_survives_ember_grass_downwind(self):
        source = (SRC / "PyrelandsFireFront.cs").read_text()
        candidates = source.split("private List<IntVec3> CollectUpwindEdgeCandidates()", 1)[1].split("private bool TryRunRite", 1)[0]
        self.assertIn("candidates.Add(c);", candidates)
        self.assertNotIn("return ember.Count > 0", candidates)

    def test_foreign_map_with_forced_sand_keeps_its_grid(self):
        source = (SRC / "PyrelandsIgnitionBridge.cs").read_text()
        migrate = source.split("public static int MigrateSavedSandGridAsh", 1)[1].split("foreach (IntVec3", 1)[0]
        self.assertIn('if (map.Biome?.defName != "RM_Pyrelands") return 0;', migrate)

    def test_smoke_switch_describes_normal_weather_rolls(self):
        source = (SRC / "RM_PyrelandsMod.cs").read_text()
        self.assertIn("Off: choking smoke is removed from the Pyrelands' normal weather rolls.", source)

    def test_scheduled_front_requires_correct_letter_and_new_downwind_fire(self):
        cell = (5, 20)
        fires = [(5, 20), (6, 20)]
        self.assertTrue(live.front_evidence(cell, cell, 0, fires))
        self.assertFalse(live.front_evidence(cell, None, 0, fires))
        self.assertFalse(live.front_evidence(cell, (7, 20), 0, fires))
        self.assertFalse(live.front_evidence(cell, cell, 0, [cell]))
        self.assertFalse(live.front_evidence(cell, cell, 0, [cell, (4, 20)]))

    def test_weather_smoke_requires_outdoor_harm_and_spares_shelter(self):
        smoke = live.IGN_SMOKE_HEDIFF
        self.assertTrue(live.smoke_evidence({smoke}, set()))
        self.assertFalse(live.smoke_evidence({smoke}, {smoke}))
        self.assertFalse(live.smoke_evidence(set(), {smoke}))
        self.assertFalse(live.smoke_evidence({smoke, live.RETIRED_SMOKE_HEDIFF}, set()))

    def test_one_ash_one_smoke_harm_preserves_centre_colonists(self):
        """HARNESS_REPAIR_CAUSE_04403525 (J20261207T100741Z-90bd6a.a1): staging the smoke shelter at
        (mw//2, mh//2) with jawa/make_empty_room ran GenDebug.ClearArea over the colony centre and
        vanished colonist Human75828 without a corpse."""
        t = _FakeT(colonists={
            "Human75828": (125, 125),
            "Human75831": (122, 172),
            "Human75834": (126, 132),
        })
        damage = _run_smoke_chain(t)
        self.assertEqual(damage, [], "centre colonist was damaged/vanished: %r" % (damage,))
        self.assertIn("Human75828", t.pawns)
        tools = [tool for tool, _ in t.calls]
        self.assertNotIn("jawa/make_empty_room", tools)
        self.assertIn("jawa/build_batch", tools)
        self.assertIn("jawa/set_roof_batch", tools)
        self.assertEqual(len(t.walls), 23)
        self.assertEqual(len(t.doors), 1)
        self.assertEqual(len(t.roofs), 49)

    def test_one_ash_one_smoke_harm_avoids_colonist_and_geyser_on_default_pad(self):
        px, pz = live.PAD_SMOKE_HANDOFF
        t = _FakeT(
            colonists={"Human75828": (px, pz), "Human75831": (125, 125)},
            geysers=[(px + 5, pz)],
        )
        damage = _run_smoke_chain(t)
        self.assertEqual(damage, [])
        self.assertIsNotNone(t.anchor)
        geo = live.smoke_shelter_geometry(t.anchor)
        self.assertFalse(_in_rect(geo["clear"], px, pz))
        self.assertFalse(_in_rect(geo["clear"], px + 5, pz))

    def test_one_ash_one_smoke_harm_avoids_geyser_without_a_pawn_on_pad(self):
        px, pz = live.PAD_SMOKE_HANDOFF
        t = _FakeT(geysers=[(px + 5, pz)])
        self.assertEqual(_run_smoke_chain(t), [])
        x, z, w, h = live.smoke_shelter_geometry(t.anchor)["clear"]
        reach = live.AVOID_REACH
        self.assertFalse(_in_rect((x - reach, z - reach, w + 2 * reach, h + 2 * reach), px + 5, pz))

    def test_smoke_shelter_geometry_and_pick_smoke_pad(self):
        geo = live.smoke_shelter_geometry((160, 160))
        self.assertEqual(len(geo["walls"]), 23)
        rx, rz, rw, rh = geo["room"]
        dx, dz = geo["door"]
        self.assertTrue((dx in (rx, rx + rw - 1)) ^ (dz in (rz, rz + rh - 1)), "door must be non-corner edge")
        self.assertTrue(_in_rect(geo["room"], *geo["sheltered"]))
        self.assertFalse(_in_rect(geo["room"], *geo["outdoor"]))
        self.assertTrue(_in_rect(geo["clear"], *geo["outdoor"]))
        self.assertEqual(live.pick_smoke_pad((250, 250), []), live.PAD_SMOKE_HANDOFF)
        shifted = live.pick_smoke_pad((250, 250), [live.PAD_SMOKE_HANDOFF])
        self.assertIsNotNone(shifted)
        self.assertNotEqual(shifted, live.PAD_SMOKE_HANDOFF)
        self.assertIsNone(live.pick_smoke_pad((15, 15), []))

    def test_one_ash_one_smoke_harm_unmeasured_on_blocked_map_or_partial_build(self):
        with self.assertRaises(V._Unmeasured):
            _run_smoke_chain(_FakeT(size=(15, 15)))
        with self.assertRaises(V._Unmeasured):
            _run_smoke_chain(_FakeT(fail_build=True))
        with self.assertRaises(V._Unmeasured):
            _run_smoke_chain(_FakeT(fail_roof=True))

    def test_one_ash_one_smoke_harm_unmeasured_on_unreadable_pad_scan(self):
        with self.assertRaises(V._Unmeasured):
            _run_smoke_chain(_FakeT(fail_list_pawns=True))
        # Real jawa/list_pawns returns truncated as an integer count (JawaBenchTerrainTools.cs:1316),
        # never bool True; a non-zero integer count must still refuse as UNMEASURED.
        with self.assertRaises(V._Unmeasured):
            _run_smoke_chain(_FakeT(truncated_pawns=5))
        with self.assertRaises(V._Unmeasured):
            _run_smoke_chain(_FakeT(fail_list_things=True))

    def test_one_ash_one_smoke_harm_finally_undrafts_survivor_and_preserves_verdict(self):
        """If the first smoke subject disappears before read_subjects(), finally must preserve the
        _Unmeasured verdict and still undraft the surviving sheltered subject."""
        t = _FakeT(vanish_outdoor_during_smoke=True)
        with self.assertRaises(V._Unmeasured):
            _run_smoke_chain(t)
        self.assertFalse(t.gen.get("teardown_bad"))
        survivors = [p for p in t.pawns.values() if p["isPlayer"]]
        self.assertEqual(len(survivors), 1)
        self.assertFalse(survivors[0]["drafted"], "surviving sheltered subject remained drafted after cleanup")

    def test_one_ash_one_smoke_harm_reports_refused_undraft_to_teardown(self):
        t = _FakeT(refuse_outdoor_undraft=True)
        self.assertEqual(_run_smoke_chain(t), [])
        self.assertTrue(t.pawns["Human81907"]["drafted"])
        self.assertFalse(t.pawns["Human81908"]["drafted"])
        failures = t.gen.get("teardown_bad", [])
        self.assertEqual(len(failures), 1)
        self.assertIn("Human81907", failures[0])
        self.assertIn("undraft refused", failures[0])


if __name__ == "__main__":
    unittest.main()
