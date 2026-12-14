#!/usr/bin/env python3
"""Offline selftest for RIMMANDRAKE_FIX_FLOWWORKS_WALK_LOOK_FAULTS_BEFORE_RUN_FOUR (2026-12-14).

Verifies every FlowWorks C#, XML, walk_map.py, and walk_stage.json fix made for walk_look arrival 4 run four:
  1. RM_PitReliefMath.FaceLight caps ambient ratio at FixedSun's ratio so shaded walls stay < 1.0 at low sun (St 1, 5, 6, 31, 61, 63, 66, 86).
  2. RM_ExcavationWalls.SideFaceStep triangulates 6-vertex stepped side faces as convex quads (no reversed non-convex fan overdraw on east walls).
  3. RM_ExcavationWalls.Collar draws strictly below SectionLayer_RMSheetWater (no coplanar Z-fighting checkerboard / missing south damp row: St 27, 28, 98).
  4. RM_ExcavationWalls.BankBeyond preserves step lip bands on dug steps (dq > 0) and ReliefCell skips submerged cream LipBands (St 1 t106, t44).
  5. SectionLayer_RMSheetWater renders Cause.Spill with liquid tint (not grey Damp) and feathered ShaderDatabase.VertexColor 2x2 sub-quads (St 27, 28, 89, 98).
  6. RM_DeckArt.PrintEnd draws EndRunKind.Hanger behind pawns (St 63) and removes the -0.02f post foot drop past anchor slabs (St 60).
  7. RM_DeckEndMath uses full cableThick for back-stays and aligns backstayOut/backstayBack to anchor bolt plates (St 61).
  8. RM_DrawbridgeMath enlarges MoorW/MoorH proportionally so far-bank mooring pegs read clearly (St 31).
  9. RM_DrawbridgeArt.DrawLines draws on AltitudeLayer.PawnState (above PostEdge) and draws a visible pulley at each sheave (St 97).
 10. Building_LiquidTank tones Scrapper bezel, keeps caps flush with bezel width, and widens altitude steps between gauge layers (St 87).
 11. RM_PipeAtPitDraw slims FittingGirth/FittingLength and RM_PipeAtPitMath lightens FittingShade (St 91, 92).
 12. RM_FountainJetMath & Building_RM_Fountain extend spill streaks into south ditches, lower CairnSpring Relief.StartsAbove < 1, and curb splash scatter (St 93, 94).
 13. RM_Filth_Tar adds Unnatural placementMask; chemfuel and green slime gain coloured spill filth defs & patches (St 94).
 14. walk_map.py fixes St 64-67 colonists, St 83 brim-full pool, St 91-94 PowerConduit wiring, St 96 uniform minZ across 4 rotations, and St 97 ProofRails + trench margin.
 15. walk_stage.json fixes St 78 "Abby" wording and bumps walk save name to FLOWWORKS_0.2.0_WALK_REBUILT_20261214_R4.
"""
import contextlib
import io
import json
import math
import os
import re
import sys
import xml.etree.ElementTree as ET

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


# 1. Pit FaceLight caps shaded ambient ratio so low-sun shaded walls stay < 1.0
pit_relief = read("src/RimMandrake/FlowWorks/Source/RM_PitReliefMath.cs")
m_fl = re.search(r"public static float FaceLight\(int facing, PitSun sun\)\s*\{[\s\S]*?\n\t\t\}", pit_relief)
fl_body = m_fl.group(0) if m_fl else ""
check("pit_face_light_caps_shaded_ambient_at_low_sun",
      bool(fl_body) and "Math.Min(" in fl_body and "WallAmbient / flat" in fl_body,
      "FaceLight still computes uncapped WallAmbient / flat (> 1.0 at low sun)")

# 2. SideFaceStep triangulates 6-vertex stepped side face as convex quads (not reversed non-convex fan)
exc_walls = read("src/RimMandrake/FlowWorks/Source/Superdeep/RM_ExcavationWalls.cs")
m_sfs = re.search(r"private void SideFaceStep\b[\s\S]*?\n\t\t\}", exc_walls)
sfs_body = m_sfs.group(0) if m_sfs else ""
check("pit_side_face_step_convex_triangulation",
      bool(sfs_body) and "SideFaceQuad(" in sfs_body,
      "SideFaceStep does not split stepped 6-vertex face via SideFaceQuad helper")

# 3. Collar strictly below SectionLayer_RMSheetWater (no coplanar Z-fighting)
sheet_layer = read("src/RimMandrake/FlowWorks/Source/Sheet/SectionLayer_RMSheetWater.cs")
m_col = re.search(r"Collar\(map, c, y - ([0-9.]+)f\)", exc_walls)
m_swy = re.search(r"AltitudeLayer\.TerrainScatter\.AltitudeFor\(\) \+ ([0-9.]+)f", sheet_layer)
col_off = 0.003 - float(m_col.group(1)) if m_col else 9.0
sw_off = float(m_swy.group(1)) if m_swy else -9.0
check("pit_collar_strictly_below_sheet_water_layer",
      col_off + 0.0005 < sw_off < 0.003,
      "Collar offset=%.5f vs SheetWater offset=%.5f (need Collar + 0.0005 < SheetWater < 0.003)" % (col_off, sw_off))

# 4. BankBeyond preserves dug step lip bands (dq > 0) and submerged clear water skips cream LipBands
m_bb = re.search(r"private void BankBeyond\b[\s\S]*?\n\t\t\}", exc_walls)
bb_body = m_bb.group(0) if m_bb else ""
check("pit_bank_beyond_skips_dug_step_lip_bands",
      bool(bb_body) and "if (dq > 0)" in bb_body,
      "BankBeyond still lays WetBandMat over dug step lip bands")
check("pit_submerged_clear_water_skips_lip_bands",
      "bool lipDry" in exc_walls and "if (lipDry)" in exc_walls,
      "ReliefCell still draws cream LipBands on submerged clear-water cells")

# 5. Sheet water renders Cause.Spill with liquid tint (not Damp) and VertexColor feathered quads
check("sheet_water_spill_uses_liquid_tint_and_feathered_quads",
      "ShaderDatabase.VertexColor" in sheet_layer
      and "Cause.Spill" in sheet_layer
      and "AddFeatheredCell(" in sheet_layer,
      "SectionLayer_RMSheetWater lacks VertexColor feathered quads or Cause.Spill blue tint handling")

# 6. Suspension bridge hangers draw behind pawns (St 63) and post feet stay on anchor block (St 60)
deck_art = read("src/RimMandrake/FlowWorks/Source/Pits/Suspension/RM_DeckArt.cs")
check("suspension_hangers_behind_pawns",
      "run.k != EndRunKind.Hanger && RM_SuspensionMath.RopeOverPawns(" in deck_art,
      "RM_DeckArt.PrintEnd still puts EndRunKind.Hanger over pawns")
check("suspension_post_feet_no_south_drop",
      "at.z += H * 1.06f * 0.5f - 0.02f;" not in deck_art,
      "RM_DeckArt.PrintEnd still drops post sprite south by -0.02f past anchor slab")

# 7. Suspension back-stays match main cable thickness and hit anchor bolt plates (St 61)
deck_end = read("src/RimMandrake/FlowWorks/Source/Pits/Suspension/RM_DeckEndMath.cs")
check("suspension_backstay_matches_main_cable_thickness",
      "x.cableThick * 0.8" not in deck_end,
      "RM_DeckEndMath still draws back-stays at 0.8x cableThick")
m_bo = re.search(r"backstayOut\s*=\s*([0-9.]+)", deck_art)
m_bbk = re.search(r"backstayBack\s*=\s*([0-9.]+)", deck_art)
bo = float(m_bo.group(1)) if m_bo else 9.0
bbk = float(m_bbk.group(1)) if m_bbk else 9.0
check("suspension_backstay_meets_anchor_bolt_plate",
      0.68 <= bo <= 0.76 and 0.36 <= bbk <= 0.41,
      "RM_DeckArtExtension backstayOut=%.3f backstayBack=%.3f (want ~0.72 / ~0.39)" % (bo, bbk))

# 8. Drawbridge mooring pegs enlarged proportionally (St 31)
db_math = read("src/RimMandrake/FlowWorks/Source/RM_DrawbridgeMath.cs")
m_mw = re.search(r"MoorW\s*=\s*([0-9.]+)f", db_math)
m_mh = re.search(r"MoorH\s*=\s*([0-9.]+)f", db_math)
mw = float(m_mw.group(1)) if m_mw else 0.0
mh = float(m_mh.group(1)) if m_mh else 0.0
check("drawbridge_mooring_peg_readable_size",
      mw >= 0.40 and mh >= 0.60 and math.isclose(mh / mw, 1.5, abs_tol=1e-4),
      "MoorW=%.4f MoorH=%.4f (want >= 0.40 x 0.60 with 2:3 aspect)" % (mw, mh))

# 9. Drawbridge lines draw on PawnState (above PostEdge) with visible pulley at sheave (St 97)
db_art = read("src/RimMandrake/FlowWorks/Source/Pits/Drawbridge/RM_DrawbridgeArt.cs")
m_dl = re.search(r"public static void DrawLines\b[\s\S]*?\n\t\t\}", db_art)
dl_body = m_dl.group(0) if m_dl else ""
check("drawbridge_lines_above_post_with_pulley",
      "AltitudeLayer.PawnState.AltitudeFor()" in dl_body and "DrawPulley(" in dl_body,
      "DrawLines not on AltitudeLayer.PawnState or missing DrawPulley at sheave")

# 10. Tank gauge dark weathered bezel, flush caps, widened altitude steps (St 87)
tank_src = read("src/RimMandrake/FlowWorks/Source/LiquidTypes/Building_LiquidTank.cs")
check("tank_gauge_clean_bezel_and_flush_caps",
      "new Color32(122, 82, 52, 255)" not in tank_src
      and "q.FrameWidth + 0.06f" not in tank_src
      and "Altitudes.AltInc * 0.05f" in tank_src,
      "Building_LiquidTank still uses bright rust bezel, wider overhanging cap, or sub-mm Y deltas")

# 11. Pipe at pit slimmer collars & lighter fitting shade (St 91, 92)
pipe_draw = read("src/RimMandrake/FlowWorks/Source/Machinery/RM_PipeAtPitDraw.cs")
pipe_math = read("src/RimMandrake/FlowWorks/Source/Machinery/RM_PipeAtPitMath.cs")
m_fg = re.search(r"FittingLength\s*=\s*([0-9.]+)f,\s*FittingGirth\s*=\s*([0-9.]+)f", pipe_draw)
m_fs = re.search(r"FittingShade\s*=\s*([0-9.]+)f", pipe_math)
flen = float(m_fg.group(1)) if m_fg else 9.0
fgirth = float(m_fg.group(2)) if m_fg else 9.0
fshade = float(m_fs.group(1)) if m_fs else 0.0
check("pipe_at_pit_slimmer_collars_and_shade",
      flen <= 0.10 and fgirth <= 1.05 and fshade >= 0.80,
      "FittingLength=%.3f FittingGirth=%.3f FittingShade=%.3f" % (flen, fgirth, fshade))

# 12. Fountain spill reaches south ditch, cairn spring rises at 1x flow, splash spread curbed (St 93, 94)
fnt_math = read("src/RimMandrake/FlowWorks/Source/Machinery/RM_FountainJetMath.cs")
fnt_bld = read("src/RimMandrake/FlowWorks/Source/Machinery/Building_RM_Fountain.cs")
m_sa = re.search(r"StartsAbove\s*=\s*([0-9.]+)f", fnt_math)
sa = float(m_sa.group(1)) if m_sa else 9.0
check("fountain_cairn_rises_at_normal_flow",
      sa < 0.5,
      "C.Relief.StartsAbove=%.2f (must be < 0.5 so cairn spring rises at 1x flow)" % sa)
check("fountain_spill_extends_to_ditch",
      "bool spillToDitch" in fnt_math and "HasSouthDitch(" in fnt_bld,
      "RM_FountainJetMath / Building_RM_Fountain missing spillToDitch extension")
check("fountain_foot_scatter_curbed",
      "st.Width * 2.2f" not in fnt_math,
      "RM_FountainJetMath.Foot still scatters droplets with 2.2f horizontal spread")

# 13. Coloured spill filths on natural soil (St 94)
tar_xml = read("src/RimMandrake/FlowWorks/Defs/LiquidTypes/ThingDefs/RM_Filth_Tar.xml")
spill_xml = read("src/RimMandrake/FlowWorks/Defs/LiquidTypes/ThingDefs/RM_Filth_LiquidSpill.xml")
spill_patch = read("src/RimMandrake/FlowWorks/Patches/LiquidTypes/RM_LiquidSpillFilth.xml")
check("tar_filth_accepts_unnatural_soil",
      "<li>Unnatural</li>" in tar_xml,
      "RM_Filth_Tar.xml missing <li>Unnatural</li> in placementMask")
check("chemfuel_and_slime_have_coloured_spill_filths",
      "RM_Filth_ChemfuelSpill" in spill_xml
      and "RM_Filth_SlimeGreenSpill" in spill_xml
      and "RM_Filth_ChemfuelSpill" in spill_patch
      and "RM_Filth_SlimeGreenSpill" in spill_patch,
      "Missing coloured spill filth defs/patches for RM_Liquid_Chemfuel and RM_Liquid_SlimeGreen")

# 14. walk_map.py staging fixes (St 64-67, 83, 91-94, 96, 97)
import walk_map as WM  # noqa: E402


class RecordingStage(WM.WalkStage):
    def __init__(self):
        super().__init__(None, True)
        self.builds = []
        self.fills = []
        self.pawns_placed = []
        self.proofs = []
        self.basins = []

    def build(self, ops, label):
        self.builds.extend(ops)
        super().build(ops, label)

    def fill_m(self, cell, metres):
        self.fills.append((cell, metres))
        super().fill_m(cell, metres)

    def pawn(self, cell, label, *args, **kw):
        self.pawns_placed.append((cell, label))
        super().pawn(cell, label, *args, **kw)

    def proof(self, cls, meth, arg):
        self.proofs.append((cls, meth, arg))
        return super().proof(cls, meth, arg)

    def basin(self, x, z, w, h, d):
        self.basins.append((x, z, w, h, d))
        super().basin(x, z, w, h, d)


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


# 14a. St 64-67: colonist on each N-S steel look bridge (x=53,58,63,68, z=166)
ns_steel_pawns = [c for c, _lbl in rec.pawns_placed if 52 <= c[0] <= 70 and 164 <= c[1] <= 169]
check("stations_64_to_67_colonists_on_ns_steel_decks",
      len(ns_steel_pawns) >= 4,
      "only %d colonist(s) on N-S steel bridges St 64-67: %s" % (len(ns_steel_pawns), ns_steel_pawns))

# 14b. St 83: hose pool filled to 2.0 m
relevels = getattr(rec, "relevel", [])
st83_relevel = [m for c, m in relevels if 104 <= c[0] <= 107 and 155 <= c[1] <= 157]
check("station_83_pool_brim_full",
      bool(st83_relevel) and st83_relevel[0] >= 2.0,
      "St 83 pool fill=%s (want 2.0)" % (st83_relevel,))

# 14c. St 91, 92, 93, 94: conduits wire every battery to its pump(s) (St 93/94 upgraded to HiddenConduit in R5)
conduits = {(p[0], p[1]) for p in parse_ops("PowerConduit") + parse_ops("HiddenConduit")}
check("stations_91_92_have_power_conduits",
      (176, 65) in conduits and (177, 65) in conduits and (176, 73) in conduits and (177, 73) in conduits,
      "St 91/92 missing PowerConduits linking battery to pump")
check("station_93_has_power_conduits_for_both_pumps",
      (178, 106) in conduits and (178, 105) in conduits and (179, 105) in conduits,
      "St 93 missing PowerConduits linking battery to both pumps")
st94_pumps = [(p[0], p[1]) for p in parse_ops("RM_LiquidPump") if 175 <= p[0] <= 193 and 112 <= p[1] <= 120]
check("station_94_all_four_pumps_have_power_conduits",
      len(st94_pumps) == 4 and all((px, pz + 1) in conduits and (px, pz + 2) in conduits for px, pz in st94_pumps),
      "St 94 missing PowerConduits between batteries and pumps: pumps=%s" % (st94_pumps,))

# 14d. St 96: all 4 rotations of DesalPlant and TarRefinery align to identical minZ
def occupied_min_z(z, sx, sz, rot):
    # RimWorld GenAdj.OccupiedRect: rot 0 -> (sx,sz) shifted by -(sx-1)//2, -(sz-1)//2
    # Wait: match exact GenAdj.AdjustForRotation (RM_WorksFootprintMath)
    if rot in (1, 3):
        sx, sz = sz, sx
    # RimWorld CenterToCorner for even/odd size:
    if rot == 0:
        min_z = z - (sz - 1) // 2
    elif rot == 1:
        min_z = z - sz // 2
    elif rot == 2:
        min_z = z - sz // 2
    else:  # rot == 3
        min_z = z - (sz - 1) // 2
    return min_z


desals = parse_ops("RM_DesalPlant_Repaired")
tars = parse_ops("RM_TarRefinery_Repaired")
desal_minzs = [occupied_min_z(z, 4, 3, rot) for _x, z, rot in desals]
tar_minzs = [occupied_min_z(z, 4, 2, rot) for _x, z, rot in tars]
check("station_96_works_aligned_min_z",
      len(desal_minzs) == 4 and len(set(desal_minzs)) == 1
      and len(tar_minzs) == 4 and len(set(tar_minzs)) == 1,
      "desal minZs=%s tar minZs=%s" % (desal_minzs, tar_minzs))

# 14e. St 97: ProofRails on for all 5 drawbridges, trench stays inside SterileTile (z=141..164)
st97_rails = [arg for _c, m, arg in rec.proofs if m == "ProofRails" and arg.startswith("219,") and arg.endswith(";on")]
st97_trench = [b for b in rec.basins if b[0] == 218 and b[1] == 141]
check("station_97_drawbridges_have_railings_and_margin",
      len(st97_rails) == 5 and bool(st97_trench) and st97_trench[0][3] <= 24,
      "rails=%d trench=%s" % (len(st97_rails), st97_trench))

# 15. walk_stage.json St 78 removes "Abby" and save bumped to R4
ws = json.loads(read("design/concepts/FlowWorks/version/walk_stage.json"))
st_by_num = {s["number"]: s for s in ws["stations"]}
check("walk_stage_json_st78_no_hardcoded_abby",
      "Abby" not in st_by_num[78]["look"],
      "St 78 look still names Abby: %r" % (st_by_num[78]["look"],))
check("walk_stage_json_save_bumped_r4",
      ws["save"] not in ("FLOWWORKS_0.2.0_WALK_REBUILT_20261212_194831", "FLOWWORKS_0.2.0_WALK_REBUILT_20261214", "FLOWWORKS_0.2.0_WALK_REBUILT_20261214_R2"),
      "save=%r (must be R4 or later)" % (ws["save"],))

print("\nselftest_flowworks_walk_look_faults_1214_r4: %s (%d fail)" % ("PASS" if not FAILS else "FAIL", len(FAILS)))
sys.exit(1 if FAILS else 0)
