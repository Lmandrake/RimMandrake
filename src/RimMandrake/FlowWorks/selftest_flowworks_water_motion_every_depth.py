#!/usr/bin/env python3
"""selftest_flowworks_water_motion_every_depth.py — RIMMANDRAKE_KEEP_WATER_PATTERNS_AND_RIPPLES_AT_EVERY_DEPTH.

WHY (owner, FlowWorks 0.2.0 walk, 2026-12-12, the pits of ArchBig): "Deeper (bluer) water seems to have lost the beautiful
white patterns drifting on its surface that the shallower water has. It should keep them. The water in pits no longer
seems to have the rippling effects of water? It should keep them, especially when things move through it. All depths
should maintain the rippling, it's beautiful."
Two causes were found in the code:
  1. the pit's drifting ripple light (the white net, RM_UnderLiquid.RippleAlpha) fell as exp(-metres / 0.7): 0.0092 at 2 m
     and 0.0001 at 5 m of a 0.16 peak, below one draw step (RippleSteps = 8) from about 1.6 m down, so the surface of deep
     water did not move at all;
  2. the wading wake (RM_LiquidSurface.MapComponentTick) read the look of the TERRAIN under the pawn, and the freshwater
     ladder's vanilla rungs (WaterShallow at 1 m, WaterDeep at 2 m and deeper) wear no look (AddOwned keeps vanilla lakes
     out), so a pawn moving in a pit at those depths threw no wake.
The depth changes the water's colour, never whether its surface moves. This test holds both:
  A. the ripple light at each depth step from the shallowest to superdeep is at least RIPPLE_FLOOR_SHARE of its peak, and
     at least RIPPLE_MIN_STEPS of the 8 draw steps (works: 4 of 8 at 5 m; fails: 0 of 8 at 5 m, as shipped before);
  B. the C# literal and the model agree on the deep share, and RippleAlpha uses it;
  C. the wake tick asks the pit's own water look when the terrain wears none (RM_WakeMath.Asked, RM_SubmergeDraw.LookAt),
     so a pawn that moves in pit water at every depth is asked for a wake (the C# case
     Wakes_every_depth_in_pit_water_are_asked_for runs RM_WakeMath.Asked over every ladder rung and superdeep).
CAN IT FAIL: run in this file: the law shipped before this build (pure exp fade), a C# RippleAlpha that ignores the deep
share, and a wake tick that never asks the pit look must each go RED.
    python3 src/RimMandrake/FlowWorks/selftest_flowworks_water_motion_every_depth.py
"""
from __future__ import annotations

import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
UL = HERE / "Source" / "Superdeep" / "RM_UnderLiquid.cs"
SURFACE = HERE / "Source" / "RM_LiquidSurface.cs"
CHECKS = HERE / "Source" / "SelfTest" / "RulingsWetDoorWakeBottleChecks.cs"
sys.path.insert(0, str(HERE / "model"))
sys.path.insert(0, str(HERE))
import underliquid as ul  # noqa: E402
from selftest_flowworks_underliquid_parity import cs_float, mask_comments  # noqa: E402

# every depth step a pit's water can show: the ladder rungs (0.2 very shallow ... 2 m), the deep steps (5 m, 10 m) and
# superdeep columns
DEPTHS = [0.2, 0.5, 1.0, 1.5, 2.0, 3.0, 5.0, 8.0, 10.0, 20.0, 50.0]
RIPPLE_STEPS = 8            # RM_LiquidSurface.RippleSteps: alpha is drawn in this many steps of peak / steps
RIPPLE_FLOOR_SHARE = 0.45   # works: at least this share of the peak at every depth (shipped 0.5); fails: under 1/8 of it
RIPPLE_MIN_STEPS = 3        # and at least this many of the draw steps (a step is peak/8)


def check_model(model):
    peak = model.RIPPLE_PEAK
    bad = []
    for d in DEPTHS:
        a = model.ripple_alpha(d)
        steps = round(a / (peak / RIPPLE_STEPS))
        if a < RIPPLE_FLOOR_SHARE * peak or steps < RIPPLE_MIN_STEPS:
            bad.append(f"{d} m: alpha {a:.4f} = {steps}/{RIPPLE_STEPS} steps")
    if not model.ripple_alpha(0.2) > model.ripple_alpha(50.0):
        bad.append("the shallows no longer shine more than the deep (depth must still read)")
    if model.ripple_alpha(0.0) != 0.0:
        bad.append("a dry floor shows ripple light")
    return bad


def check_cs(ul_cs, surface_cs, checks_cs):
    bad = []
    ulm = mask_comments(ul_cs)
    try:
        share = cs_float(ulm, "RippleDeepShare")
    except Exception:
        share = None
    if share is None or not (RIPPLE_FLOOR_SHARE <= share < 1.0):
        bad.append(f"RM_UnderLiquid.RippleDeepShare is {share}, want [{RIPPLE_FLOOR_SHARE}, 1)")
    elif abs(share - getattr(ul, "RIPPLE_DEEP_SHARE", -1.0)) > 1e-9:
        bad.append(f"model RIPPLE_DEEP_SHARE {getattr(ul, 'RIPPLE_DEEP_SHARE', None)} != C# {share}")
    body = re.search(r"public static float RippleAlpha\(float metresOver\)\s*\{(.*?)\n\t\t\}", ulm, re.S)
    if not body or "RippleDeepShare" not in body.group(1):
        bad.append("RM_UnderLiquid.RippleAlpha does not use RippleDeepShare")
    sm = mask_comments(surface_cs)
    tick_start = sm.find("public override void MapComponentTick()")
    tick = sm[tick_start:] if tick_start >= 0 else ""
    bubbles_start = tick.find("private void Bubbles()")
    tick = tick[:bubbles_start] if bubbles_start >= 0 else tick[:6000]
    if "RM_WakeMath.Asked(" not in tick or "RM_SubmergeDraw.LookAt(" not in tick:
        bad.append("the wake tick never asks the pit's own water look (RM_WakeMath.Asked / RM_SubmergeDraw.LookAt)")
    if "under.IsWater" not in tick:
        bad.append("the wake tick does not gate the pit fallback on under.IsWater (ThinIce / Bridge would wake)")
    if "Wakes_every_depth_in_pit_water_are_asked_for" not in checks_cs:
        bad.append("the C# case Wakes_every_depth_in_pit_water_are_asked_for is missing")
    return bad


class OldModel:
    """The law shipped before this build: alpha = peak x exp(-metres / 0.7), no floor."""
    RIPPLE_PEAK = ul.RIPPLE_PEAK

    @staticmethod
    def ripple_alpha(m):
        return 0.0 if m <= 0 else ul.RIPPLE_PEAK * math.exp(-m / 0.7)


def main():
    ul_cs, surface_cs, checks_cs = (p.read_text(encoding="utf-8") for p in (UL, SURFACE, CHECKS))
    out = []
    bad = check_model(ul)
    out.append((f"A ripple light at every depth step ({len(DEPTHS)} depths, 0.2 m to 50 m) keeps its share{': ' + '; '.join(bad) if bad else ''}", not bad))
    bad = check_cs(ul_cs, surface_cs, checks_cs)
    out.append((f"B/C the C# law and the wake tick agree{': ' + '; '.join(bad) if bad else ''}", not bad))
    # can-fail
    out.append(("can-fail: the pure exp fade shipped before goes red (A)", bool(check_model(OldModel))))
    ulm = re.sub(r"RippleDeepShare", "RippleXShare", ul_cs)
    out.append(("can-fail: a RippleAlpha that ignores the deep share goes red (B)", bool(check_cs(ulm, surface_cs, checks_cs))))
    nowake = surface_cs.replace("RM_WakeMath.Asked(", "RM_WakeMath.Gone(")
    out.append(("can-fail: a wake tick that never asks the pit look goes red (C)", bool(check_cs(ul_cs, nowake, checks_cs))))
    no_iswater = surface_cs.replace("under.IsWater", "true")
    out.append(("can-fail: a wake tick that drops the under.IsWater guard goes red (C)", bool(check_cs(ul_cs, no_iswater, checks_cs))))
    moved_look = surface_cs.replace("look = RM_SubmergeDraw.LookAt(map, eng, p.Position);", "look = null;").replace(
        "private void Bubbles()\n\t\t{",
        "private void Bubbles()\n\t\t{\n\t\t\tRM_SubmergeDraw.LookAt(map, null, IntVec3.Zero);",
    )
    out.append(("can-fail: RM_SubmergeDraw.LookAt moved from MapComponentTick into Bubbles goes red (C)",
                bool(check_cs(ul_cs, moved_look, checks_cs))))
    for text, ok in out:
        print(("PASS " if ok else "FAIL ") + text)
    green = all(ok for _, ok in out)
    print("RESULT " + ("GREEN" if green else "RED"))
    return 0 if green else 1


if __name__ == "__main__":
    sys.exit(main())
