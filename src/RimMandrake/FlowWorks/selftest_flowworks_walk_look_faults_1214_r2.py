#!/usr/bin/env python3
"""Offline selftest for RIMMANDRAKE_FIX_FLOWWORKS_WALK_LOOK_FAULTS_BEFORE_RUN_TWO (2026-12-14).

Verifies every FlowWorks C#, walk_map.py, and walk_stage.json fix made for walk_look arrival 4 run two:
  1. RM_DeckArtMath.HangerTs places hangers symmetrically strictly inside (0, n) with no extra right-edge hanger (St 61, 62, 63, 78).
  2. RM_DeckArt.RopeY(true) draws near cables above pawn head/hair layers via RM_RailingLayerMath.NearOverPawnOffset (St 62).
  3. RM_DeckEndMath.HangerFootH lands directly on the deck edge (0.0) so unrailed bridge hangers never float in mid-air (St 78).
  4. RM_TankGaugeMath places SightGlass cleanly right of the tank's right iron strap and Building_LiquidTank adds cylindrical edge shading (St 87).
  5. RM_SubmergeDraw draws a visible living-pawn froth-and-bubbles sign for UnderLiquidSignKind.LivingBubbles even when paused (St 90).
  6. walk_map.py St 91 & 92 relevel both pools via relevel_later and put a straight pipe between pump and tank1 (St 91 & 92).
  7. walk_map.py St 93 & 94 place zero pipe underneath RM_LiquidTank and keep St 94 batteries >= 2 cells north of pumps (St 93 & 94).
  8. walk_stage.json St 2-8 use gender-neutral wording (matching any colonist gender) and bump the walk save name for rebuild (St 2-8).
"""
import contextlib
import io
import json
import math
import os
import re
import sys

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


# 1. HangerTs: symmetric strictly interior hangers, no right-edge hanger at s == n (St 61, 62, 63, 78)
deck_art = read("src/RimMandrake/FlowWorks/Source/Pits/Suspension/RM_DeckArt.cs")
m_hts = re.search(r"public static List<double> HangerTs\([^)]*\)\s*\{[\s\S]*?\n\t\t\}", deck_art)
hts_body = m_hts.group(0) if m_hts else ""
check("hanger_ts_symmetric_strictly_interior",
      bool(hts_body)
      and "int m = (int)(n / pitch + 1e-6);" not in hts_body
      and "count + 1" in hts_body,
      "HangerTs still uses asymmetric k*pitch up to m (places an extra hanger on the right pit edge)")

# Verify mirror in selftest_flowworks_deck_strips.py matches and is symmetric for all 4 looks at n=4
import selftest_flowworks_deck_strips as DS  # noqa: E402
sym_bad = []
for pitch in (0.5, 0.33, 1.0, 0.25):
    ts = DS.hanger_ts(4, pitch, 0.16)
    if not ts:
        sym_bad.append("pitch=%s empty" % pitch)
        continue
    if any(not math.isclose(ts[i] + ts[-1 - i], 1.0, abs_tol=1e-6) for i in range(len(ts))):
        sym_bad.append("pitch=%s asymmetric: %s" % (pitch, [round(x, 4) for x in ts]))
    # No hanger at the right edge (t corresponding to s=4 is (4+0.16)/4.32 = 0.9630)
    if max(ts) > (4.0 - 0.15 + 0.16) / 4.32:
        sym_bad.append("pitch=%s right-edge hanger t=%.4f" % (pitch, max(ts)))
check("hanger_ts_mirror_symmetric_for_all_looks", not sym_bad, "; ".join(sym_bad))

# 2. Near cable altitude strictly above pawn head/hair via NearOverPawnOffset (St 62)
m_ropey = re.search(r"private static float RopeY\(bool over\)\s*\{[\s\S]*?\n\t\t\}", deck_art)
ropey_body = m_ropey.group(0) if m_ropey else ""
check("near_rope_altitude_clears_pawn_head",
      bool(ropey_body)
      and "RM_RailingLayerMath.NearOverPawnOffset" in ropey_body
      and "AltitudeLayer.Pawn.AltitudeFor()" in ropey_body
      and "AltitudeLayer.PawnRope" in ropey_body,
      "RopeY does not lift near cables by RM_RailingLayerMath.NearOverPawnOffset: %r" % (ropey_body.strip(),))

# 3. HangerFootH lands directly on the deck edge (0.0) so unrailed bridge hangers do not float (St 78)
deck_end = read("src/RimMandrake/FlowWorks/Source/Pits/Suspension/RM_DeckEndMath.cs")
m_hfh = re.search(r"HangerFootH\s*=\s*([0-9.]+)", deck_end)
hfh = float(m_hfh.group(1)) if m_hfh else -1.0
check("hanger_foot_meets_deck_edge", math.isclose(hfh, 0.0, abs_tol=1e-6),
      "HangerFootH=%.3f (want 0.0 so hangers land directly on unrailed deck curbs)" % hfh)

# 4. Tank sight glass sits cleanly right of the right vertical strap (+0.39..+0.47) and clear of endcap (+0.72) (St 87)
gauge_src = read("src/RimMandrake/FlowWorks/Source/Machinery/RM_TankGaugeMath.cs")
m_fw = re.search(r"float fw\s*=\s*kind == TankGaugeKind\.InsetWindow \?\s*([0-9.]+)f\s*:\s*([0-9.]+)f;", gauge_src)
m_ox = re.search(r"float ox\s*=\s*kind == TankGaugeKind\.InsetWindow \?\s*([+-]?[0-9.]+)f\s*:\s*([+-]?[0-9.]+)f;", gauge_src)
fw_sight = float(m_fw.group(2)) if m_fw else 0.0
ox_sight = float(m_ox.group(2)) if m_ox else 0.0
# Recessed shadow adds 0.0375 on each side of frameWidth/2
left_edge = ox_sight - fw_sight * 0.5 - 0.0375
right_edge = ox_sight + fw_sight * 0.5 + 0.0375
check("tank_gauge_clears_right_iron_strap",
      left_edge > 0.47 and right_edge < 0.72,
      "sight glass+shadow [%.3f, %.3f] overlaps right strap (<=0.47) or endcap (>=0.72)" % (left_edge, right_edge))

tank_src = read("src/RimMandrake/FlowWorks/Source/LiquidTypes/Building_LiquidTank.cs")
check("tank_gauge_has_cylindrical_edge_shading",
      "tubeEdgeShadeMat" in tank_src,
      "Building_LiquidTank.DrawAt lacks cylindrical glass edge shading (tubeEdgeShadeMat)")

# 5. Living pawn hidden under opaque liquid draws a visible froth-and-bubbles sign even when paused (St 90)
sign_math = read("src/RimMandrake/FlowWorks/Source/Superdeep/RM_UnderLiquidSignMath.cs")
sub_src = read("src/RimMandrake/FlowWorks/Source/Superdeep/RM_SubmergeDraw.cs")
check("under_liquid_sign_math_names_living_textures",
      "LivingFrothTexPath" in sign_math and "LivingBubbleTexPath" in sign_math
      and "Things/Mote/RM_VentFroth" in sign_math and "Things/Mote/RM_VentBubble" in sign_math,
      "RM_UnderLiquidSignMath missing LivingFrothTexPath / LivingBubbleTexPath")
check("submerge_draw_draws_living_under_liquid_sign",
      "DrawLivingUnderLiquidSign(" in sub_src
      and sub_src.count("DrawLivingUnderLiquidSign(") >= 3
      and "UnderLiquidSignKind.LivingBubbles" in sub_src
      and "RM_UnderLiquidSignMath.LivingFrothTexPath" in sub_src
      and "RM_UnderLiquidSignMath.LivingBubbleTexPath" in sub_src,
      "RM_SubmergeDraw does not draw LivingBubbles sign in BeginRealtime and BeginPawnCut")

# 6 & 7. walk_map.py staging fixes (St 91, 92, 93, 94)
import walk_map as WM  # noqa: E402


class RecordingStage(WM.WalkStage):
    def __init__(self):
        super().__init__(None, True)
        self.builds = []
        self.tanks = []

    def build(self, ops, label):
        self.builds.extend(ops)
        super().build(ops, label)

    def tank(self, *args, **kw):
        self.tanks.append((args, kw))
        super().tank(*args, **kw)


rec = RecordingStage()
with contextlib.redirect_stdout(io.StringIO()):
    for name, o, fn in WM.ROWS:
        WM.stage_row(rec, name, o, fn)

relevels = getattr(rec, "relevel", [])
# St 91 & 92 pools at (176, 61) and (176, 69)
check("stations_91_92_pools_releveled",
      any(c == (176, 61) for c, _m in relevels) and any(c == (176, 69) for c, _m in relevels),
      "relevels missing St 91/92 pools (176,61) and (176,69): %s" % (relevels,))


def parse_ops(prefix):
    out = []
    for op in rec.builds:
        if op.startswith(prefix + ":"):
            parts = [int(v) for v in op.split(":")[1].split(",")]
            out.append(tuple(parts))
    return out


pipes = {(p[0], p[1]) for p in parse_ops("RM_UniversalPipe")}
tanks = [(t[0], t[1]) for t in parse_ops("RM_LiquidTank")]
pumps = [(p[0], p[1]) for p in parse_ops("RM_LiquidPump")]
bats = parse_ops("Battery")

# St 91 & 92: straight pipe at (178, 64) and (178, 72) between pump (177, z) and tank1 (179, z)
check("stations_91_92_pipe_between_pump_and_tank",
      (178, 64) in pipes and (179, 64) in tanks and (178, 72) in pipes and (179, 72) in tanks,
      "missing straight pipe between pump and tank1 on St 91/92")

# St 93 & 94: no RM_UniversalPipe occupies any cell of any RM_LiquidTank (2x1: (tx, tz) and (tx+1, tz))
tank_cells = set()
for tx, tz in tanks:
    if 170 <= tx <= 200 and 100 <= tz <= 125:
        tank_cells.add((tx, tz))
        tank_cells.add((tx + 1, tz))
overlap = sorted(tank_cells & pipes)
check("stations_93_94_no_pipe_under_tank",
      len(tank_cells) >= 10 and not overlap,
      "pipe(s) placed underneath RM_LiquidTank in St 93/94: %s" % (overlap,))

# St 94: every battery stands >= 2 cells clear (north) of its pump, and stays inside station 94 rect z=112..120
st94_pumps = [(x, z) for x, z in pumps if 175 <= x <= 193 and 112 <= z <= 120]
st94_bats = [b for b in bats if 175 <= b[0] <= 193 and 112 <= b[1] <= 120]
bat_bad = []
if len(st94_pumps) != 4 or len(st94_bats) != 4:
    bat_bad.append("pumps=%s bats=%s" % (st94_pumps, st94_bats))
else:
    for px, pz in st94_pumps:
        near = [b for b in st94_bats if b[0] == px and abs(b[1] - pz) <= 3]
        if not near or near[0][1] < pz + 2:
            bat_bad.append("pump (%d,%d) battery too close: %s" % (px, pz, near))
check("station_94_batteries_clear_of_pumps", not bat_bad, "; ".join(bat_bad))

# 8. walk_stage.json St 2-8 gender-neutral wording and save name bumped
ws = json.loads(read("design/concepts/FlowWorks/version/walk_stage.json"))
st_by_num = {s["number"]: s for s in ws["stations"]}
gender_bad = []
for n in range(2, 9):
    txt = st_by_num[n]["look"]
    if re.search(r"\b(she|her|he|him|his)\b", txt, re.I):
        gender_bad.append("St %d: %r" % (n, txt))
check("walk_stage_json_st2_to_st8_gender_neutral", not gender_bad, "; ".join(gender_bad))
check("walk_stage_json_save_bumped_r2",
      ws["save"] not in ("FLOWWORKS_0.2.0_WALK_REBUILT_20261212_194831", "FLOWWORKS_0.2.0_WALK_REBUILT_20261214"),
      "save name not bumped for rebuild: %s" % ws["save"])

print("\nselftest_flowworks_walk_look_faults_1214_r2: %s (%d fail)" % ("PASS" if not FAILS else "FAIL", len(FAILS)))
sys.exit(1 if FAILS else 0)
