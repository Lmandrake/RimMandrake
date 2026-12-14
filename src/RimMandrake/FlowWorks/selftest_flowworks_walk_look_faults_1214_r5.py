#!/usr/bin/env python3
"""Offline selftest for RIMMANDRAKE_FIX_FLOWWORKS_WALK_LOOK_FAULTS_BEFORE_RUN_FIVE (2026-12-14).

Verifies every FlowWorks C#, XML, PNG, walk_map.py, and walk_stage.json fix made for walk_look arrival 4 run five:
  1. Pit relief: diagonal mitre & wall foot creases, darker shaded side walls, and recessed drain-mouth bank cheeks (St 1, 3, 5, 6, 7, 31, 78, 86).
  2. Pit outlines: boundary-centered edge strips, north-edge drop gap closure, and drowned vs rim outline/lip layering (St 1 t51, t73, t97).
  3. Pit clear water: per-vertex drowned-wall clarity gradient, 5m+ deep water darkening, crisp 45-deg corner bevel above water, and underwater corner-face sunlight cap (St 1 t34, t43, t50, t62; St 26, 28).
  4. Sheet water damp ground: renderQueue above Collar (2440) and stepped whole-square quads for Cause.Damp while keeping feathered quads for active spills (St 27, 28).
  5. Drawbridge edge-on frame & pulleys: narrower edge-on BeamTop so both posts read as matching pair, and larger high-contrast pulley wheels (St 31).
  6. Steel bridges E-W & N-S: higher PawnDeckOffsetZ so colonist sits inside south railing; rusty Scrapper post tint; Industrial pylon pad clamping; Futuristic hangers behind deck + rounded end-cap sill; symmetric steel anchor concrete pad + N-S tower height foreshortening + N-S hanger dedup (St 60-67, 78).
  7. Tank gauges: bolted top/bottom mounting collars + west pipe elbows covering the painted red-orange tab above the sight glass (St 87).
  8. Fountains: stepped meandering cairn cascades (no straight vertical center path) and split front-lip bowl curtains clear of the marble stem (St 93).
  9. Staging (walk_map.py): St 93/94 use HiddenConduit (no dead-end dirt stubs or battery stubs), St 31 gender-neutral wording.
 10. St 96 works art: RM_DesalPlant_{east,west} centered without stray specks & matching upright span; RM_TarRefinery_{east,west,north,south} matched scale across turns.
 11. walk_stage.json: save bumped to R5, St 31 gender-neutral + upright frame note, St 78 near-cable note, St 93/94 battery/port notes, St 95/96 accurate 4-facing & 3-grade wording.
"""
import contextlib
import io
import json
import math
import os
import re
import subprocess
import sys

from PIL import Image
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(HERE, "northstar"))
sys.path.insert(0, HERE)

FAILS = []


def check(name, cond, detail=""):
    print("%s  %s%s" % ("ok  " if cond else "FAIL", name, "" if cond else (": " + str(detail)[:280])))
    if not cond:
        FAILS.append(name)


def read(rel):
    with open(os.path.join(REPO, rel), encoding="utf-8") as f:
        return f.read()


def load_png(rel):
    full = os.path.join(REPO, rel)
    if os.path.exists(full):
        return Image.open(full).convert("RGBA")
    raw = subprocess.check_output(["git", "show", f"HEAD:{rel}"], cwd=REPO)
    return Image.open(io.BytesIO(raw)).convert("RGBA")


# 1. Pit relief: mitre/foot creases, shaded side wall darkening, drain-mouth cheeks
exc_walls = read("src/RimMandrake/FlowWorks/Source/Superdeep/RM_ExcavationWalls.cs")
check("pit_mitre_and_foot_creases_drawn",
      "MitreCrease(" in exc_walls and "FootCrease(" in exc_walls,
      "RM_ExcavationWalls missing MitreCrease / FootCrease helpers for NE corner & east wall foot")
m_sfq = re.search(r"private void SideFaceQuad\b[\s\S]*?\n\t\t\}", exc_walls)
sfq_body = m_sfq.group(0) if m_sfq else ""
check("pit_shaded_side_wall_darkened_to_match_north",
      "FixedAmbientRatio" in sfq_body and "0.84f" in sfq_body,
      "SideFaceQuad does not apply shaded side-wall darkening factor")
check("pit_drain_mouth_bank_cheeks",
      "DrainMouthCheeks(" in exc_walls,
      "NorthFaceStep missing DrainMouthCheeks for narrow channel mouths (St 31)")

# 2. Pit outlines: boundary-centered, north gap bridged, drowned vs rim layering
m_os = re.search(r"private void OutlineStep\b[\s\S]*?\n\t\t\}", exc_walls)
os_body = m_os.group(0) if m_os else ""
check("pit_outline_centered_and_drowned_split",
      "outlineFilter" in exc_walls and "0.5f * k" in os_body and "nw < north" in os_body,
      "OutlineStep missing boundary centering (0.5f * k), north-edge gap closure, or outlineFilter drowned split")
check("pit_drowned_step_subtle_lip_under_water",
      "drownedLip" in exc_walls,
      "ReliefCell missing drownedLip subtle pale lip pass under water (St 1 t97)")

# 3. Pit clear water: wall gradient, 5m deepening, 45-deg corner bevel, underwater corner sunlight cap
m_ws = re.search(r"private void WaterSurface\b[\s\S]*?\n\t\t\}", exc_walls)
ws_body = m_ws.group(0) if m_ws else ""
check("pit_water_deepens_past_3m",
      "levelM > 3f" in ws_body or "levelM - 3f" in ws_body,
      "WaterSurface does not deepen body RGB past 3 m (St 1 t62)")
check("pit_water_drowned_wall_clarity_gradient",
      "WallSheetColors(" in exc_walls and "floorCount" in ws_body,
      "WaterSurface still paints drowned walls with flat floor depth alpha (St 26, 28)")
check("pit_water_corner_45deg_bevel_triangle",
      "AddCornerWaterBevels(" in exc_walls,
      "WaterSurface missing AddCornerWaterBevels for submerged corner pillars (St 1 t34, t43)")
m_cfs = re.search(r"private void CornerFaceStep\b[\s\S]*?\n\t\t\}", exc_walls)
cfs_body = m_cfs.group(0) if m_cfs else ""
check("pit_corner_face_caps_sunlight_under_water",
      "cellSheet" in cfs_body and "FixedAmbientRatio" in cfs_body,
      "CornerFaceStep still lifts sunlit corner faces under water (St 1 t50)")

# 4. Sheet water damp ground: renderQueue above Collar + stepped whole-square quads for Cause.Damp
sheet_layer = read("src/RimMandrake/FlowWorks/Source/Sheet/SectionLayer_RMSheetWater.cs")
check("sheet_water_render_queue_above_collar",
      "renderQueue = RM_FaceMaterial.SheetQueue" in sheet_layer
      or "renderQueue = RM_FaceMaterial.FaceQueue +" in sheet_layer,
      "SectionLayer_RMSheetWater vertexMat leaves default renderQueue (2000 < Collar 2440)")
check("sheet_water_damp_stepped_whole_square",
      "AddSteppedCell(" in sheet_layer and "isDamp" in sheet_layer,
      "SectionLayer_RMSheetWater does not draw Cause.Damp as stepped whole-square quads")

# 5. Drawbridge edge-on frame & pulleys (St 31)
db_art = read("src/RimMandrake/FlowWorks/Source/Pits/Drawbridge/RM_DrawbridgeArt.cs")
m_pf = re.search(r"private static void PrintFrame\b[\s\S]*?\n\t\t\}", db_art)
pf_body = m_pf.group(0) if m_pf else ""
check("drawbridge_edge_on_beam_narrower_than_posts",
      "new Vector2(0.32f, z1 - z0)" not in pf_body and "0.27f, 90f" not in pf_body,
      "PrintFrame still draws edge-on BeamTop at 0.27f / 0.32f ink (merging with 0.34f PostEdge)")
m_dp = re.search(r"private static void DrawPulley\b[\s\S]*?\n\t\t\}", db_art)
dp_body = m_dp.group(0) if m_dp else ""
check("drawbridge_pulley_clearly_visible",
      "0.16f, 1f, 0.16f" not in dp_body and ("0.22f" in dp_body or "0.24f" in dp_body),
      "DrawPulley still uses tiny 0.16f quad")

# 6. Steel bridges E-W & N-S (St 60-67, 78)
rail_math = read("src/RimMandrake/FlowWorks/Source/Pits/Suspension/RM_RailingLayerMath.cs")
m_pzo = re.search(r"deckElevation\)\s*\*\s*([0-9.]+)f", rail_math)
pzo = float(m_pzo.group(1)) if m_pzo else 0.0
check("steel_bridge_pawn_offset_inside_south_railing",
      pzo >= 0.45,
      "RM_RailingLayerMath.PawnDeckOffsetZ multiplier=%.2f (want >= 0.45 so colonist sits inside south railing)" % pzo)

deck_art = read("src/RimMandrake/FlowWorks/Source/Pits/Suspension/RM_DeckArt.cs")
deck_bld = read("src/RimMandrake/FlowWorks/Source/Pits/Suspension/Building_SuspensionDeck.cs")
check("steel_bridge_scrapper_post_tinted_rusty",
      "ScrapperPostMat(" in deck_art or '"/Scrapper/"' in deck_art,
      "RM_DeckArt.PrintEnd does not tint pale Scrapper steel posts")
check("steel_bridge_ew_post_feet_clamped_on_pad",
      "at.z += H * 1.06f * 0.5f + 0.02f;" not in deck_art and "Clamp(" in deck_art,
      "RM_DeckArt.PrintEnd still shifts posts +0.02f north or leaves Industrial feet off concrete pad")
check("steel_bridge_hangers_behind_deck",
      "EndRunKind.Hanger" in deck_art and "AltitudeLayer.Building.AltitudeFor() - Altitudes.AltInc * 0.5f" in deck_art,
      "RM_DeckArt.PrintEnd still draws hangers at PawnRope (above Building deck)")
check("steel_bridge_futuristic_end_cap_sill",
      "PrintFuturisticSill(" in deck_art,
      "RM_DeckArt.PrintDeck missing PrintFuturisticSill for rounded Futuristic end caps")
check("steel_bridge_symmetric_anchor_pad_and_ns_foreshortening",
      "PrintSteelAnchorPad(" in deck_art
      and "RM_DeckArt.PrintSteelAnchorPad(layer, this)" in deck_bld
      and "nsBridge" in deck_art,
      "Missing PrintSteelAnchorPad or N-S tower foreshortening / hanger dedup for St 64-67")

# 7. Tank gauges: bolted top/bottom collars + pipe elbows covering red-orange tab (St 87)
tank_src = read("src/RimMandrake/FlowWorks/Source/LiquidTypes/Building_LiquidTank.cs")
check("tank_gauge_bolted_collars_and_pipe_elbows",
      "topCollar" in tank_src and "elbow" in tank_src.lower(),
      "Building_LiquidTank missing top mounting collar & pipe elbows to cover red-orange tab and bolt gauge to shell")

# 8. Fountains: meandering cairn cascade + split bowl lip curtains (St 93)
fnt_math = read("src/RimMandrake/FlowWorks/Source/Machinery/RM_FountainJetMath.cs")
check("fountain_cairn_meandering_not_straight_line",
      "{ 130, 96, 130, 106, 131, 113, 131, 128" not in fnt_math,
      "RM_FountainJetMath Design C still uses straight vertical center path (x=130..135)")
check("fountain_bowl_curtains_clear_of_center_stem",
      "Ox = 128, Oy = 112, Vy = 22" not in fnt_math,
      "RM_FountainJetMath Design A still puts a straight vertical center curtain at Ox=128 over the stem")

# 9. Staging (walk_map.py): St 93/94 HiddenConduit, St 31 gender-neutral
wm_src = read("src/RimMandrake/FlowWorks/northstar/walk_map.py")
check("walk_map_st31_gender_neutral",
      "the moat drains and she stands" not in wm_src,
      "walk_map.py St 31 still says 'the moat drains and she stands'")

import walk_map as WM  # noqa: E402


class RecordingStage(WM.WalkStage):
    def __init__(self):
        super().__init__(None, True)
        self.builds = []

    def build(self, ops, label):
        self.builds.extend(ops)
        super().build(ops, label)


rec = RecordingStage()
with contextlib.redirect_stdout(io.StringIO()):
    for name, o, fn in WM.ROWS:
        WM.stage_row(rec, name, o, fn)


def parse_ops(prefix):
    out = []
    for op in rec.builds:
        if op.startswith(prefix + ":"):
            parts = [int(v) for v in op.split(":")[1].split(",")]
            out.append(tuple(parts))
    return out


vis_conduits = {(p[0], p[1]) for p in parse_ops("PowerConduit")}
hid_conduits = {(p[0], p[1]) for p in parse_ops("HiddenConduit")}
st93_94_vis = [c for c in vis_conduits if 170 <= c[0] <= 200 and 100 <= c[1] <= 125]
st93_94_hid = [c for c in hid_conduits if 170 <= c[0] <= 200 and 100 <= c[1] <= 125]
check("walk_map_st93_st94_use_hidden_conduit_no_visible_stubs",
      len(st93_94_vis) == 0 and len(st93_94_hid) >= 12,
      "St 93/94 visible PowerConduits=%s hidden=%d" % (st93_94_vis, len(st93_94_hid)))

# 10. St 96 works art: RM_FacingScaleExtension + drawOffset match DesalPlant & TarRefinery scale/centering without modifying owner-kept PNGs
import xml.etree.ElementTree as ET
from collections import deque

works_xml = ET.parse(os.path.join(REPO, "src/RimMandrake/FlowWorks/Defs/Machinery/RM_IndustrialLiquidWorks.xml")).getroot()
facing_src = read("src/RimMandrake/FlowWorks/Source/Machinery/RM_FacingScale.cs")
check("works_facing_scale_patch_installed",
      "RM_FacingScaleExtension" in facing_src and "Patch_Graphic_Print_FacingScale" in facing_src,
      "Missing RM_FacingScale.cs Harmony patch")


def def_scale_and_offset(def_name):
    el = next(t for t in works_xml.findall("ThingDef") if t.findtext("defName") == def_name)
    gd = el.find("graphicData")
    ds = float((gd.findtext("drawSize") or "(1,1)").strip("()").split(",")[0])
    offs = {}
    for d, tag in (("north", "drawOffsetNorth"), ("east", "drawOffsetEast"), ("south", "drawOffsetSouth"), ("west", "drawOffsetWest")):
        txt = gd.findtext(tag)
        offs[d] = tuple(float(v) for v in txt.strip("()").split(",")) if txt else (0.0, 0.0, 0.0)
    ext = next((li for li in el.findall("modExtensions/li") if "RM_FacingScaleExtension" in (li.get("Class") or "")), None)
    scales = {d: float(ext.findtext("scale" + d.capitalize()) or 1.0) if ext is not None else 1.0 for d in ("north", "east", "south", "west")}
    crop_u = float(ext.findtext("westCropMinU") or 0.0) if ext is not None else 0.0
    return ds, offs, scales, crop_u


def effective_png(rel, ds, scale, offx, crop_min_u=0.0):
    im = load_png(rel)
    a = np.array(im)[..., 3]
    H, W = a.shape
    if crop_min_u > 0.0:
        a = a.copy()
        a[:, :int(W * crop_min_u)] = 0
    ys, xs = np.where(a > 20)
    w_cells = (int(xs.max()) - int(xs.min()) + 1) / W * ds * scale
    h_cells = (int(ys.max()) - int(ys.min()) + 1) / H * ds * scale
    cx_cells = ((int(xs.min()) + int(xs.max())) / 2.0 / W - 0.5) * ds * scale + offx
    return w_cells, h_cells, cx_cells


ds_d, off_d, sc_d, crop_d = def_scale_and_offset("RM_DesalPlant_Repaired")
desal_e = effective_png("src/RimMandrake/FlowWorks/Textures/Things/Building/FlowWorks/Machinery/RM_DesalPlant_Repaired_east.png", ds_d, sc_d["east"], off_d["east"][0])
desal_w = effective_png("src/RimMandrake/FlowWorks/Textures/Things/Building/FlowWorks/Machinery/RM_DesalPlant_Repaired_west.png", ds_d, sc_d["west"], off_d["west"][0], crop_d)
desal_s = effective_png("src/RimMandrake/FlowWorks/Textures/Things/Building/FlowWorks/Machinery/RM_DesalPlant_Repaired_south.png", ds_d, sc_d["south"], off_d["south"][0])
check("desal_repaired_east_west_centered_and_matched_scale",
      abs(desal_w[2]) < 0.05 and abs(desal_e[2]) < 0.05
      and abs(desal_e[1] - desal_w[1]) < 0.10
      and desal_e[1] >= desal_s[0] * 0.90 and desal_w[1] >= desal_s[0] * 0.90,
      "east=(w=%.2f h=%.2f cx=%+.2f) west=(w=%.2f h=%.2f cx=%+.2f) south_w=%.2f" % (*desal_e, *desal_w, desal_s[0]))

ds_t, off_t, sc_t, _ = def_scale_and_offset("RM_TarRefinery_Repaired")
tar_e = effective_png("src/RimMandrake/FlowWorks/Textures/Things/Building/FlowWorks/Machinery/RM_TarRefinery_Repaired_east.png", ds_t, sc_t["east"], off_t["east"][0])
tar_w = effective_png("src/RimMandrake/FlowWorks/Textures/Things/Building/FlowWorks/Machinery/RM_TarRefinery_Repaired_west.png", ds_t, sc_t["west"], off_t["west"][0])
tar_n = effective_png("src/RimMandrake/FlowWorks/Textures/Things/Building/FlowWorks/Machinery/RM_TarRefinery_Repaired_north.png", ds_t, sc_t["north"], off_t["north"][0])
tar_s = effective_png("src/RimMandrake/FlowWorks/Textures/Things/Building/FlowWorks/Machinery/RM_TarRefinery_Repaired_south.png", ds_t, sc_t["south"], off_t["south"][0])
check("tar_repaired_east_west_and_north_south_matched_scale",
      abs(tar_e[1] - tar_w[1]) < 0.15 and abs(tar_e[0] - tar_w[0]) < 0.20
      and abs(tar_n[0] - tar_s[0]) < 0.10,
      "east=(%.2f,%.2f) west=(%.2f,%.2f) north=(%.2f,%.2f) south=(%.2f,%.2f)" % (tar_e[0], tar_e[1], tar_w[0], tar_w[1], tar_n[0], tar_n[1], tar_s[0], tar_s[1]))

# 11. walk_stage.json updates
ws = json.loads(read("design/concepts/FlowWorks/version/walk_stage.json"))
st = {s["number"]: s for s in ws["stations"]}
check("walk_stage_save_bumped_r5",
      ws["save"] == "FLOWWORKS_0.2.0_WALK_REBUILT_20261214_R5",
      "save=%r" % (ws["save"],))
check("walk_stage_st31_gender_neutral_and_frame_note",
      "she stands" not in st[31]["look"] and "stands upright" in st[31]["look"],
      "St 31 look=%r" % (st[31]["look"],))
check("walk_stage_st78_near_cable_note",
      "near cable" in st[78]["look"],
      "St 78 look missing near-cable note")
check("walk_stage_st93_st94_battery_note",
      "base game's battery" in st[93]["look"] and "base game's battery" in st[94]["look"],
      "St 93/94 look missing base game's battery note")
check("walk_stage_st96_removes_stale_one_picture_turned",
      not any("still one picture turned" in x for x in (st[96].get("open") or [])),
      "St 96 open still claims 'still one picture turned'")

print("\nselftest_flowworks_walk_look_faults_1214_r5: %s (%d fail)" % ("PASS" if not FAILS else "FAIL", len(FAILS)))
sys.exit(1 if FAILS else 0)
