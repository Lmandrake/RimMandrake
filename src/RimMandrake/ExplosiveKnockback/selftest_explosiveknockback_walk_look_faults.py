"""Offline tests for ExplosiveKnockback walk_look arrival 2 staging and walk_stage.json fixes.

Covers the staging and walk-config faults from design/concepts/ExplosiveKnockback/version/walk_brief/walk_look_arrival_2.json:
  1. Station 5 (in the air at the save): THROW_DX == 1 (3-cell throw instead of 1-cell) and stepping the flyer to
     mid-flight (ticksFlightTime // 2) so the thrown colonist is clear of the standing colonist and lifted at apex.
  2. Station 1 (live): LOOK states that vanilla CompExplosive timers show no on-map timer, bar, or fuse while paused.
  3. Station 2 (AFTER): LOOK / TEST NOW distinguish ExplosiveKnockback's crater from Ignition's grey Filth_Ash soot
     around the HE shell crater (and note why the antigrain warhead's BombSuper blast currently has none).
  4. Station 7 (START): LOOK matches THROW_DX == 1 ("one cell east").
  5. walk_stage.json bumps `save` off EK_0.3.0_WALK_REBUILT_20261213_193944 so walk_stage.py rebuilds the walk save
     and still passes walk_stage.load_config.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
UTILS = REPO / "src" / "RimMandrake" / "Utils"
for _p in (str(HERE), str(UTILS), str(UTILS / "modcheck")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import reviewmap  # noqa: E402
import walk_build  # noqa: E402
import walk_stage  # noqa: E402

WALK_STAGE_JSON = REPO / "design" / "concepts" / "ExplosiveKnockback" / "version" / "walk_stage.json"


class MidAirBridge:
    """Fake LiveBridge tracking RM_PawnFlyer_Knockback ticksFlying across B.ticks(n) calls."""

    def __init__(self, flight_time=18):
        self.flight_time = flight_time
        self.flight = False
        self.ticks_flying = 0
        self.wounds = []
        self.blasts = 0
        self.saved = False
        self.spawned_colonists = []
        self.saved_ticks_flying = None

    def ticks(self, count):
        if self.flight:
            self.ticks_flying += count
            if self.ticks_flying >= self.flight_time:
                self.flight = False
                self.wounds = [{"def": "Bruise", "severity": 3}]

    def call(self, tool, **args):
        if tool == "jawa/map_info":
            return {"mapBiome": "AridShrubland", "sizeX": 250, "sizeZ": 250}
        if tool == "rimworld/spawn_thing":
            return {"thingId": "Thing_shell"}
        if tool == "jawa/spawn_pawn":
            self.wounds = []
            self.spawned_colonists.append((args.get("x"), args.get("z")))
            return {"pawns": [{"id": "colonist_%d" % len(self.spawned_colonists)}]}
        if tool == "jawa/pawn_get":
            return {"pawns": [{"hediffs": self.wounds}]}
        if tool == "jawa/damage":
            self.blasts += 1
            if self.blasts > 2:
                self.flight = True
                self.ticks_flying = 0
        if tool == "jawa/list_things":
            if args.get("defName") == walk_build.FLYER and self.flight:
                return {"things": [{"id": "RM_PawnFlyer_Knockback1"}]}
            if args.get("rect") in ("17,19,11,11", "36,12,25,25"):
                return {"things": [{"defName": walk_build.SCAR}]}
        if tool == "jawa/read_paths":
            path = args.get("path")
            if path in ("destCell", "DestinationPos"):
                return {"values": [{"state": "ok", "v": {"x": 88, "z": 24}}]}
            if path == "ticksFlying":
                return {"values": [{"state": "ok", "v": self.ticks_flying}]}
            if path == "ticksFlightTime":
                return {"values": [{"state": "ok", "v": self.flight_time}]}
        if tool == "jawa/review_sign" and args.get("action") == "place":
            return {"success": True, "count": 7, "refused": []}
        if tool == "rimworld/save_game":
            self.saved = True
            self.saved_ticks_flying = self.ticks_flying
        return {"success": True}


class WalkLookFaultsTest(unittest.TestCase):
    def _run_build(self, flight_time=18):
        bridge = MidAirBridge(flight_time=flight_time)
        labels = SimpleNamespace(
            label_cells=Mock(return_value={}),
            sign_name=lambda name, label: name,
            record=Mock(return_value={}),
        )
        modules = {"look_changed_labels": labels, "stage_review": SimpleNamespace(daylight=Mock())}
        with tempfile.TemporaryDirectory() as out:
            with patch.dict(sys.modules, modules), \
                    patch.object(reviewmap, "LiveBridge", return_value=bridge), \
                    patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "ready")), \
                    patch("builtins.print"):
                rc = walk_build.main([out])
            report = json.loads((Path(out) / "walk_build.json").read_text())
        return rc, bridge, report

    def test_throw_dx_is_one_cell_for_three_cell_flight(self):
        self.assertEqual(walk_build.THROW_DX, 1)
        cfg = json.loads(WALK_STAGE_JSON.read_text(encoding="utf-8"))
        st7 = next(s for s in cfg["stations"] if s["number"] == 7)
        self.assertIn("one cell east", st7["look"].lower())
        self.assertNotIn("two cells east", st7["look"].lower())

    def test_in_air_station_steps_to_mid_arc_and_stays_airborne(self):
        rc, bridge, report = self._run_build(flight_time=18)
        self.assertEqual(rc, 0)
        self.assertTrue(bridge.saved)
        self.assertTrue(bridge.flight, "flyer must still be in the air at save")
        self.assertEqual(bridge.saved_ticks_flying, 9, "expected midpoint (9/18), got %r" % bridge.saved_ticks_flying)
        t_air = next(step["T1 IN AIR"] for step in report["steps"] if "T1 IN AIR" in step)
        self.assertEqual(t_air.get("ticks_flying"), 9)
        self.assertEqual(t_air.get("ticks_flight_time"), 18)

    def test_short_flight_keeps_landing_margin(self):
        rc, bridge, _report = self._run_build(flight_time=5)
        self.assertEqual(rc, 0)
        self.assertTrue(bridge.flight, "short flight must not over-step into landing")
        self.assertLess(bridge.saved_ticks_flying, 5)

    def test_station1_look_clarifies_silent_countdown(self):
        cfg = json.loads(WALK_STAGE_JSON.read_text(encoding="utf-8"))
        st1 = next(s for s in cfg["stations"] if s["number"] == 1)
        look = st1["look"].lower()
        self.assertIn("no on-map", look)
        self.assertIn("paused", look)

    def test_station2_distinguishes_crater_from_ignition_ash(self):
        cfg = json.loads(WALK_STAGE_JSON.read_text(encoding="utf-8"))
        st2 = next(s for s in cfg["stations"] if s["number"] == 2)
        combined = (st2["look"] + " " + st2["test_now"]).lower()
        self.assertIn("ash", combined)
        self.assertIn("ignition", combined)
        self.assertIn("bombsuper", combined)

    def test_walk_stage_save_bumped_and_config_valid(self):
        cfg = walk_stage.load_config("ExplosiveKnockback", path=str(WALK_STAGE_JSON), root=str(REPO))
        self.assertNotEqual(cfg["save"], "EK_0.3.0_WALK_REBUILT_20261213_193944")
        self.assertEqual(len(cfg["stations"]), 7)

    def test_large_crater_defs_use_high_res_dedicated_art(self):
        import xml.etree.ElementTree as ET
        from PIL import Image
        scars_xml = HERE / "Defs" / "ThingDefs" / "RM_KnockbackBlast_Scars.xml"
        tex_root = HERE / "Textures"
        defs = {td.findtext("defName"): td for td in ET.parse(scars_xml).getroot().iter("ThingDef")}
        for name in ("RM_KnockbackBlastCrater_14Wide", "RM_KnockbackBlastCrater_20Wide"):
            tp = defs[name].findtext("graphicData/texPath").strip()
            self.assertEqual(tp, "Things/Filth/RM_KnockbackBlast/CraterLarge",
                             "%s should use dedicated high-res CraterLarge art, got %r" % (name, tp))
            if tex_root.is_dir():
                pngs = sorted((tex_root / tp).glob("*.png"))
                self.assertGreaterEqual(len(pngs), 3, "%s: expected >=3 CraterLarge variants, got %d" % (name, len(pngs)))
                for p in pngs:
                    with Image.open(p) as im:
                        w, h = im.size
                    self.assertGreaterEqual(min(w, h), 1024, "%s: %s is %dx%d, want >=1024x1024" % (name, p.name, w, h))
        # Stays green: small craters (3..10Wide) keep the original Crater folder
        for name in ("RM_KnockbackBlastCrater_3Wide", "RM_KnockbackBlastCrater_7Wide"):
            self.assertEqual(defs[name].findtext("graphicData/texPath").strip(), "Things/Filth/RM_KnockbackBlast/Crater")


if __name__ == "__main__":
    unittest.main()
