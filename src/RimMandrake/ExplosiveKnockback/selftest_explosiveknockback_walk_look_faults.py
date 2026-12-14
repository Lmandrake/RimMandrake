"""Offline tests for ExplosiveKnockback walk_look arrival 2 staging, art, flyer visuals, and walk_stage.json fixes.

Covers the faults from design/concepts/ExplosiveKnockback/version/walk_brief/walk_look_arrival_2.json (runs 1 and 2):
  1. Station 5 (in the air at the save): THROW_DX == 1 (3-cell throw), stepping the flyer to mid-flight
     (ticksFlightTime // 2), facing the throw direction (PawnFlyer.MakeFlyer postfix + RotationTracker hold),
     and suppressing the mid-air standing sun-shadow prism (PawnRenderer.DrawShadowInternal prefix) so only
     PawnFlyer's soft round ground shadow draws.
  2. Station 1 (live): LOOK states that vanilla CompExplosive timers show no on-map timer, bar, or fuse while paused.
  3. Station 2 (AFTER): LOOK / TEST NOW distinguish ExplosiveKnockback's crater from Ignition's grey Filth_Ash soot
     around the HE shell crater; walk_build.py settles AFTER blasts >= 2580 ticks (43 Ignition air steps) so no
     lingering Ignition blast smoke haze remains beside the settled crater.
  4. Station 2 (AFTER) craters: every RM_KnockbackBlastCrater_*Wide def (3Wide..20Wide) uses the unified 1024x1024
     CraterLarge art family with zero pure-white hot-spark pixels (R>235 & G>235 & B>235 in opaque pixels);
     scorch defs keep the Scorch folder.
  5. Station 7 (START): LOOK matches THROW_DX == 1 ("one cell east").
  6. walk_stage.json bumps `save` off prior walk saves so walk_stage.py rebuilds the walk save and passes load_config.
"""
import json
import os
import re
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
PAWN_FLYER_PATCHES = HERE / "Source" / "RM_PawnFlyerPatches.cs"
# Ignition RM_BlastAftermathKernel (LingerSteps=10, AirStepTicks=60) + RM_PlumeKernel (keep=0.946, DiluteFloor=0.0005):
# all puffs of a radius-2.9 HE blast drop out at air step 43 (2580 ticks).
IGNITION_BLAST_SMOKE_CLEAR_TICKS = 2580


class MidAirBridge:
    """Fake LiveBridge tracking RM_PawnFlyer_Knockback ticksFlying and AFTER-blast settle ticks."""

    def __init__(self, flight_time=18):
        self.flight_time = flight_time
        self.flight = False
        self.ticks_flying = 0
        self.wounds = []
        self.blasts = 0
        self.saved = False
        self.spawned_colonists = []
        self.saved_ticks_flying = None
        self.total_ticks = 0
        self.first_after_blast_tick = None
        self.last_after_blast_tick = None
        self.save_tick = None

    def ticks(self, count):
        self.total_ticks += count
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
            if self.blasts == 1:
                self.first_after_blast_tick = self.total_ticks
            if self.blasts <= 3:
                self.last_after_blast_tick = self.total_ticks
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
            self.save_tick = self.total_ticks
        return {"success": True}


class WalkLookFaultsTest(unittest.TestCase):
    def _run_build(self, flight_time=18):
        bridge = MidAirBridge(flight_time=flight_time)
        labels = SimpleNamespace(
            label_cells=Mock(return_value={}),
            sign_name=lambda name, label: name,
            record=Mock(return_value={}),
        )
        daylight = Mock()
        modules = {"look_changed_labels": labels, "stage_review": SimpleNamespace(daylight=daylight)}
        with tempfile.TemporaryDirectory() as out:
            with patch.dict(sys.modules, modules), \
                    patch.object(reviewmap, "LiveBridge", return_value=bridge), \
                    patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "ready")), \
                    patch("builtins.print"):
                rc = walk_build.main([out])
            report = json.loads((Path(out) / "walk_build.json").read_text())
        self._last_daylight = daylight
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

    def test_after_blasts_settle_past_ignition_smoke_dispersion(self):
        rc, bridge, _report = self._run_build(flight_time=18)
        self.assertEqual(rc, 0)
        self.assertIsNotNone(bridge.last_after_blast_tick)
        settled = bridge.save_tick - bridge.last_after_blast_tick
        self.assertGreaterEqual(
            settled, IGNITION_BLAST_SMOKE_CLEAR_TICKS,
            "AFTER blasts settled only %d ticks before save; Ignition blast smoke puffs need >= %d ticks to clear"
            % (settled, IGNITION_BLAST_SMOKE_CLEAR_TICKS),
        )
        # Daylight setup must cover the full settle duration before the save.
        self.assertTrue(self._last_daylight.called)
        ticks_after = self._last_daylight.call_args.kwargs.get("ticks_after", 0)
        self.assertGreaterEqual(
            ticks_after, bridge.save_tick,
            "SR.daylight ticks_after=%d does not cover total build ticks=%d" % (ticks_after, bridge.save_tick),
        )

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
        self.assertNotIn(cfg["save"], ("EK_0.3.0_WALK_REBUILT_20261213_193944", "EK_0.3.0_WALK_REBUILT_20261214"))
        self.assertEqual(len(cfg["stations"]), 7)

    def test_all_crater_defs_share_clean_high_res_art_without_white_sparks(self):
        import xml.etree.ElementTree as ET
        import numpy as np
        from PIL import Image

        scars_xml = HERE / "Defs" / "ThingDefs" / "RM_KnockbackBlast_Scars.xml"
        tex_root = HERE / "Textures"
        defs = {td.findtext("defName"): td for td in ET.parse(scars_xml).getroot().iter("ThingDef")}
        crater_names = [
            "RM_KnockbackBlastCrater_3Wide",
            "RM_KnockbackBlastCrater_5Wide",
            "RM_KnockbackBlastCrater_7Wide",
            "RM_KnockbackBlastCrater_10Wide",
            "RM_KnockbackBlastCrater_14Wide",
            "RM_KnockbackBlastCrater_20Wide",
        ]
        seen_paths = set()
        for name in crater_names:
            tp = defs[name].findtext("graphicData/texPath").strip()
            seen_paths.add(tp)
            self.assertEqual(
                tp, "Things/Filth/RM_KnockbackBlast/CraterLarge",
                "%s must share the unified high-res CraterLarge family, got %r" % (name, tp),
            )
            pngs = sorted((tex_root / tp).glob("*.png"))
            self.assertGreaterEqual(len(pngs), 3, "%s: expected >=3 CraterLarge variants, got %d" % (name, len(pngs)))
            for p in pngs:
                with Image.open(p) as im:
                    w, h = im.size
                    arr = np.asarray(im.convert("RGBA"))
                self.assertGreaterEqual(min(w, h), 1024, "%s: %s is %dx%d, want >=1024x1024" % (name, p.name, w, h))
                opaque = arr[..., 3] > 128
                rgb = arr[opaque, :3]
                white_sparks = int(((rgb[:, 0] > 235) & (rgb[:, 1] > 235) & (rgb[:, 2] > 235)).sum())
                self.assertEqual(
                    white_sparks, 0,
                    "%s: %s has %d pure-white spark pixels inside opaque crater pixels" % (name, p.name, white_sparks),
                )
        self.assertEqual(len(seen_paths), 1, "all crater defs must use one unified art family")
        # Stays green: scorch defs keep the Scorch folder
        for name in ("RM_KnockbackBlastScorch_3Wide", "RM_KnockbackBlastScorch_7Wide", "RM_KnockbackBlastScorch_20Wide"):
            self.assertEqual(defs[name].findtext("graphicData/texPath").strip(), "Things/Filth/RM_KnockbackBlast/Scorch")

    def test_pawn_flyer_faces_throw_direction_and_holds_it_in_flight(self):
        src = PAWN_FLYER_PATCHES.read_text(encoding="utf-8")
        # MakeFlyer postfix turns both flying pawn and flyer toward destCell, scoped to RM_PawnFlyer_Knockback.
        self.assertRegex(
            src,
            r'\[HarmonyPatch\(typeof\(PawnFlyer\),\s*(?:nameof\(PawnFlyer\.MakeFlyer\)|"MakeFlyer")\)\]',
            "expected HarmonyPatch on PawnFlyer.MakeFlyer to face thrown pawns along their flight direction",
        )
        m_face = re.search(
            r'\[HarmonyPatch\(typeof\(PawnFlyer\),\s*(?:nameof\(PawnFlyer\.MakeFlyer\)|"MakeFlyer")\)\]'
            r'\s*public static class (\w+)\s*\{(.*?)\n    \}',
            src,
            re.S,
        )
        self.assertIsNotNone(m_face, "could not locate MakeFlyer facing patch class body")
        body = m_face.group(2)
        self.assertIn("RM_KnockbackDefOf.RM_PawnFlyer_Knockback", body)
        self.assertIn("pawn.Rotation", body)
        self.assertIn("__result.Rotation", body)
        self.assertIn("Rot4.East", body)
        self.assertIn("Rot4.West", body)
        self.assertIn("Rot4.North", body)
        self.assertIn("Rot4.South", body)
        # RotationTracker prefix holds the flight facing while inside RM_PawnFlyer_Knockback.
        self.assertRegex(
            src,
            r'\[HarmonyPatch\(typeof\(Pawn_RotationTracker\),\s*(?:nameof\(Pawn_RotationTracker\.UpdateRotation\)|"UpdateRotation")\)\]',
            "expected HarmonyPatch on Pawn_RotationTracker.UpdateRotation to keep throw facing in flight",
        )

    def test_pawn_flyer_suppresses_midair_standing_shadow_only_for_knockback_flyer(self):
        src = PAWN_FLYER_PATCHES.read_text(encoding="utf-8")
        m_sh = re.search(
            r'\[HarmonyPatch\(typeof\(PawnRenderer\),\s*"DrawShadowInternal"\)\]'
            r'\s*public static class (\w+)\s*\{(.*?)\n    \}',
            src,
            re.S,
        )
        self.assertIsNotNone(
            m_sh,
            "expected HarmonyPatch on PawnRenderer.DrawShadowInternal to suppress mid-air Graphic_Shadow streak",
        )
        body = m_sh.group(2)
        self.assertIn("ParentHolder is PawnFlyer", body)
        self.assertIn("RM_KnockbackDefOf.RM_PawnFlyer_Knockback", body)
        self.assertIn("public static bool Prefix", body)


if __name__ == "__main__":
    unittest.main()
