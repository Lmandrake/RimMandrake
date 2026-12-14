#!/usr/bin/env python3
"""Offline selftest for RIMMANDRAKE_FIX_FLOWWORKS_WALK_LOOK_FAULTS_BEFORE_HIS_WALK (2026-12-14).

Verifies every mod, XML, walk_map.py and walk_stage.json fix made for FlowWorks walk_look arrival 4:
  1. RM_DrawbridgeGate sets staticSunShadowHeight=0 (no detached grey shadow west of drawbridge winches).
  2. RM_DeckArt.PrintEnd draws no wireframe Shade shadow quads over bridge decks or bare ground.
  3. RM_TankGaugeMath places both SightGlass and InsetWindow strictly above the tank skid rail, and
     Building_LiquidTank.DrawAt draws recessed framing/highlight while keeping gaugeFrameMat.
  4. DrawbridgeWinchDrums Steel_Industrial/east uses its measured upper_surface_px (216, 170) from pixel_points.json.
  5. walk_map.py + walk_stage.json staging fixes (St 94 NW-to-SE order, St 95 N/S row order, St 90 corpse spacing +
     living colonist in LOOK, St 60-63 colonists on E-W steel decks, St 83 pool relevel, St 91-92 battery clear of pool,
     St 93 ditch pre-fill + relevel + battery clear of pump, St 1 test_now wording, bumped save name for rebuild).
"""
import contextlib
import io
import json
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
    print("%s  %s%s" % ("ok  " if cond else "FAIL", name, "" if cond else (": " + str(detail)[:260])))
    if not cond:
        FAILS.append(name)


def read(rel):
    with open(os.path.join(REPO, rel), encoding="utf-8") as f:
        return f.read()


# 1. DrawbridgeGate staticSunShadowHeight = 0 (St 31 fault 1, St 97 fault 1)
db_xml = ET.fromstring(read("src/RimMandrake/FlowWorks/Defs/Pits/ThingDefs/RM_Drawbridge.xml"))
gate = next((e for e in db_xml.findall("ThingDef") if (e.findtext("defName") or "").strip() == "RM_DrawbridgeGate"), None)
check("drawbridge_gate_disables_static_sun_shadow",
      gate is not None and (gate.findtext("staticSunShadowHeight") or "").strip() in ("0", "0.0"),
      "RM_DrawbridgeGate staticSunShadowHeight=%r" % (gate.findtext("staticSunShadowHeight") if gate is not None else None))

# 2. Suspension bridge PrintEnd draws no wireframe Shade shadow quads (St 60, 63-67, 78)
deck_art = read("src/RimMandrake/FlowWorks/Source/Pits/Suspension/RM_DeckArt.cs")
m_end = re.search(r"public static void PrintEnd\b[\s\S]*?(?=\n\t\t/// <summary>|\n\t\tpublic static )", deck_art)
print_end = m_end.group(0) if m_end else ""
check("suspension_print_end_draws_no_wireframe_shade_quads",
      bool(print_end) and "Run(layer, Shade," not in print_end,
      "PrintEnd still calls Run(layer, Shade, ...)")

# 3. Tank gauge stays strictly above the base skid rail and adds recessed framing (St 87, St 93)
gauge_src = read("src/RimMandrake/FlowWorks/Source/Machinery/RM_TankGaugeMath.cs")
m_fw = re.search(r"float fh\s*=\s*kind == TankGaugeKind\.InsetWindow \?\s*([0-9.]+)f\s*:\s*([0-9.]+)f;", gauge_src)
m_oz = re.search(r"float oz\s*=\s*([^;]+);", gauge_src)
sight_bot = inset_bot = -9.0
if m_fw and m_oz:
    fh_inset, fh_sight = float(m_fw.group(1)), float(m_fw.group(2))
    oz_expr = m_oz.group(1)
    m_oz_cond = re.search(r"InsetWindow \?\s*([+-]?[0-9.]+)f\s*:\s*([+-]?[0-9.]+)f", oz_expr)
    if m_oz_cond:
        oz_inset, oz_sight = float(m_oz_cond.group(1)), float(m_oz_cond.group(2))
    else:
        oz_inset = oz_sight = float(oz_expr.strip().rstrip("f"))
    # Bezel adds 0.025 below the frame bottom (half of 0.05)
    sight_bot = oz_sight - fh_sight * 0.5 - 0.025
    inset_bot = oz_inset - fh_inset * 0.5 - 0.025
check("tank_gauge_stays_above_skid_rail",
      sight_bot >= -0.25 and inset_bot >= -0.25,
      "bezel bottom too low: sight=%.3f inset=%.3f (limit >= -0.250)" % (sight_bot, inset_bot))

tank_src = read("src/RimMandrake/FlowWorks/Source/LiquidTypes/Building_LiquidTank.cs")
check("tank_gauge_has_recessed_bezel_and_glass_sheen",
      "gaugeFrameMat ??=" in tank_src and ("BezelShadowMat" in tank_src or "CapMat" in tank_src or "GlassSheenMat" in tank_src),
      "Building_LiquidTank.DrawAt lacks recessed cap/sheen shading")

# 4. Industrial drawbridge winch east fixed anchor matches pixel_points.json (St 97 fault 5)
pp = json.loads(read("src/RimMandrake/FlowWorks/art_source/Drawbridge/BareWinches20261213/pixel_points.json"))
ind_px = pp["winches"]["Steel_Industrial/east"]["upper_surface_px"]
db_math = read("src/RimMandrake/FlowWorks/Source/RM_DrawbridgeMath.cs")
m_ind = re.search(r'\{\s*"Steel_Industrial/east"\s*,\s*new Drum\(([^)]+)\)\s*\}', db_math)
ind_args = [x.strip() for x in m_ind.group(1).split(",")] if m_ind else []
check("industrial_winch_east_uses_measured_upper_surface_anchor",
      len(ind_args) == 6 and abs(float(ind_args[4]) - ind_px[0]) < 1e-6 and abs(float(ind_args[5]) - ind_px[1]) < 1e-6,
      "Steel_Industrial/east Drum(%s), expected anchor %s" % (", ".join(ind_args), ind_px))

# 5. walk_map.py staging fixes (dry run recording ops!)
import walk_map as WM  # noqa: E402


class RecordingStage(WM.WalkStage):
    def __init__(self):
        super().__init__(None, True)
        self.builds = []
        self.fills = []
        self.corpses = []
        self.pawns_placed = []

    def build(self, ops, label):
        self.builds.extend(ops)
        super().build(ops, label)

    def fill_m(self, cell, metres):
        self.fills.append((cell, metres))
        super().fill_m(cell, metres)

    def corpse(self, kind, cell, person=True):
        self.corpses.append((kind, cell))
        super().corpse(kind, cell, person=person)

    def pawn(self, cell, label, *args, **kw):
        self.pawns_placed.append((cell, label))
        super().pawn(cell, label, *args, **kw)


rec = RecordingStage()
with contextlib.redirect_stdout(io.StringIO()):
    for name, o, fn in WM.ROWS:
        WM.stage_row(rec, name, o, fn)

# 5a. St 94: NW=water, NE=chemfuel, SW=green slime, SE=tar
fnt_ops = [op for op in rec.builds if op.startswith("RM_LiquidTank:")]
# Check the 4 fountain tanks placed in row_fountains (ox=175, lz=112): NW z=118, SW z=112
wm_src = read("src/RimMandrake/FlowWorks/northstar/walk_map.py")
check("station_94_fountains_nw_to_se_order",
      "lz + (1 - k // 2) * 6" in wm_src,
      "row_fountains still puts k=0,1 (water, chemfuel) in south row instead of north row")

# 5b. St 95: PumpingStation in north row (oz+8), DetoxWorks in south row (oz+2)
pumps_95 = [op for op in rec.builds if op.startswith("RM_PumpingStation_Wrecked:")]
detox_95 = [op for op in rec.builds if op.startswith("RM_DetoxWorks_Wrecked:")]
pz_95 = int(pumps_95[0].split(":")[1].split(",")[1]) if pumps_95 else -1
dz_95 = int(detox_95[0].split(":")[1].split(",")[1]) if detox_95 else -1
check("station_95_works_north_pumping_south_detox",
      pz_95 > dz_95 > 0,
      "PumpingStation z=%d should be north of DetoxWorks z=%d" % (pz_95, dz_95))

# 5c. St 90: dead colonist and dead muffalo in tar pit separated by >= 2 cells
tar_corpses = [(k, c) for k, c in rec.corpses if 140 <= c[0] < 150 and 108 <= c[1] < 114]
c_dist = abs(tar_corpses[0][1][0] - tar_corpses[1][1][0]) if len(tar_corpses) >= 2 else 0
check("station_90_tar_corpses_spaced_apart",
      len(tar_corpses) >= 2 and c_dist >= 2,
      "tar corpses=%s dx=%d (need >= 2)" % (tar_corpses, c_dist))

# 5d. St 60-63: drafted colonist on each of the 4 E-W steel bridge decks (x=14+8*k..+5, z=160)
steel_pawns = [c for c, _lbl in rec.pawns_placed if c[1] == 160 and 14 <= c[0] <= 44]
check("stations_60_to_63_colonists_on_steel_decks",
      len(steel_pawns) >= 4,
      "only %d colonist(s) on E-W steel look bridges (z=160): %s" % (len(steel_pawns), steel_pawns))

# 5e. St 83: hose pool registered with relevel_later
relevels = getattr(rec, "relevel", [])
check("station_83_hose_pool_releveled",
      any(104 <= c[0] <= 107 and 155 <= c[1] <= 157 for c, _m in relevels),
      "no relevel_later for station 83 hose pool in %s" % (relevels,))

# 5f. St 91 & 92: battery sits clear of the 3x3 pool (pool z=61..63 and z=69..71 -> battery z >= 65 and >= 73)
pipe_bats = [tuple(map(int, op.split(":")[1].split(",")[:2])) for op in rec.builds
             if op.startswith("Battery:176,")]
check("stations_91_92_batteries_clear_of_pools",
      len(pipe_bats) == 2 and all(z in (65, 73) for _x, z in pipe_bats),
      "station 91/92 batteries at %s (need z=65, 73 clear of pools z=61..63, 69..71)" % (pipe_bats,))

# 5g. St 93: ditch pre-filled & releveled, battery clear of pump 1 (pump at 178,104 -> battery z >= 106)
fnt_bats = [tuple(map(int, op.split(":")[1].split(",")[:2])) for op in rec.builds
            if op.startswith("Battery:178,") and 100 <= int(op.split(":")[1].split(",")[1]) < 110]
check("station_93_ditch_prefilled_and_battery_clear",
      any(c == (179, 103) for c, _m in rec.fills)
      and any(c == (179, 103) for c, _m in relevels)
      and len(fnt_bats) == 1 and fnt_bats[0][1] >= 106,
      "fills=%s relevels=%s fnt_bats=%s" % ([c for c, _ in rec.fills if c[0] == 179], relevels, fnt_bats))

# 6. walk_stage.json checks
ws = json.loads(read("design/concepts/FlowWorks/version/walk_stage.json"))
st_by_num = {s["number"]: s for s in ws["stations"]}
check("walk_stage_json_save_bumped_for_rebuild",
      ws["save"] != "FLOWWORKS_0.2.0_WALK_REBUILT_20261212_194831",
      "save still points to stale %s" % ws["save"])
check("walk_stage_json_station_90_names_living_colonist",
      "living colonist" in st_by_num[90]["look"].lower(),
      "station 90 look omits living colonist: %s" % st_by_num[90]["look"])
check("walk_stage_json_station_1_corner_wording_accurate",
      "end square" not in st_by_num[1]["test_now"].lower(),
      "station 1 test_now still claims shallow-water corners end square: %s" % st_by_num[1]["test_now"])

print("\nselftest_flowworks_walk_look_faults_1214: %s (%d fail)" % ("PASS" if not FAILS else "FAIL", len(FAILS)))
sys.exit(1 if FAILS else 0)
