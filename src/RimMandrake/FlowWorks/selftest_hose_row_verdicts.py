"""Two live hose rows' verdicts, pinned offline on readings: H6 (the G2 length rule) and OD1 (a building under a laid hose).

H6_plump_within_transition reads the G2 rule: a charged hose keeps its length (it re-drapes, it does not shorten).

The findings judge of 2026-11-28 found the old clause 'poseLen < flat_len' deciding on float noise (plump 23.8039 vs flat
23.8036 FAIL in J20261127T193045Z-024830; 23.7185 vs 23.7187 PASS on 2026-11-27). Since HoseMath.G2Fit the charged pose is
fitted at the flat pose's own length by design (HoseSelfTest.cs: |plump - flat| <= 2%). Ruled HARNESS. This pins the
repaired verdict on the measured readings, and FAILS the planted fault the rule guards: a hose that shortens as it fills.

OD1_building_under_laid_hose_drawn_over (HOSE_OVERDRAW_FIX_PATCH_FORGOT_REPAINT): sandbags built across a walled corridor
under a laid hose; the joint probe's over_building row must read every strand sample over them redrawn above. A re-routed,
dropped or never-drawn hose is UNMEASURED (SITE), never a pass.

  python3 src/RimMandrake/FlowWorks/selftest_hose_row_verdicts.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.join(HERE, "northstar")):
    if p not in sys.path:
        sys.path.insert(0, p)

import validation_hose as VH  # noqa: E402

FAILS = []


def check(cond, msg):
    print("%s  %s" % ("PASS" if cond else "FAIL", msg))
    if not cond:
        FAILS.append(msg)


MID = {"state": "Filling", "blend": 0.4667}


def plump(pose_len, width=3.68, state="Plump", blend=1):
    return {"state": state, "blend": blend, "widthOverWire": width, "poseLen": pose_len}


def main():
    check(VH.h6_ok(MID, plump(23.8039), 2.88, 23.8036), "the 024830 reading (plump 3e-4 LONGER than flat) PASSES: equal by design")
    check(VH.h6_ok(MID, plump(23.7185), 2.88, 23.7187), "the 2026-11-27 reading (plump 2e-4 shorter) PASSES")
    check(not VH.h6_ok(MID, plump(23.80 * 0.90), 2.88, 23.80), "planted: a hose that shortens 10% as it fills FAILS")
    check(not VH.h6_ok(MID, plump(23.80 * 1.10), 2.88, 23.80), "planted: a hose that grows 10% as it fills FAILS")
    check(not VH.h6_ok(MID, plump(23.80, width=2.80), 2.88, 23.80), "plump no wider than flat FAILS")
    check(not VH.h6_ok({"state": "Plump", "blend": 1}, plump(23.80), 2.88, 23.80), "no Filling mid-transition FAILS")
    check(not VH.h6_ok(MID, plump(23.80, blend=0.9), 2.88, 23.80), "not fully plump after the transition FAILS")
    check(not VH.h6_ok(MID, plump(None), 2.88, 23.80), "an unread poseLen FAILS (never a pass)")
    src = open(os.path.join(HERE, "validation_hose.py"), encoding="utf-8").read()
    check("ok6 = h6_ok(hm, h1, flat_ratio, flat_len)" in src, "the live H6 row uses h6_ok")

    before = {"layOk": True, "geometryHash": "aa"}
    good = [{"kind": "over_building", "ok": True, "gap": 0.0}]
    bad = [{"kind": "over_building", "ok": False, "gap": 0.35, "note": "7 of 9 strand samples on a walk-over building are drawn UNDER it"}]
    check(VH.od1_verdict(before, dict(before), good) == ("PASS", "MOD"), "OD1: same curve, every sample redrawn: PASS")
    check(VH.od1_verdict(before, dict(before), bad) == ("FAIL", "MOD"), "OD1 planted: samples drawn under the sandbags: FAIL MOD")
    check(VH.od1_verdict(before, dict(before), []) == ("UNMEASURED", "SITE"), "OD1: no over_building row: UNMEASURED, never PASS")
    check(VH.od1_verdict(before, dict(before), [{"kind": "over_building", "ok": None}]) == ("UNMEASURED", "SITE"),
          "OD1: a strand never drawn (ok null): UNMEASURED")
    check(VH.od1_verdict(before, {"layOk": True, "geometryHash": "bb"}, good) == ("UNMEASURED", "SITE"),
          "OD1: the hose re-routed (the scene meant it could not): UNMEASURED")
    check(VH.od1_verdict(before, {"layOk": False, "geometryHash": "aa"}, bad) == ("UNMEASURED", "SITE"),
          "OD1: the hose was reeled in: UNMEASURED")
    check(set(VH.OBAGS) <= {(VH.OX0 + 18, VH.OZC + dz) for dz in (-1, 0, 1)} and len(VH.OBAGS) == 3
          and all((VH.OX0 + 18, z) in VH.OWALLS for z in (VH.OZC - 2, VH.OZC + 2)),
          "OD1 scene: the sandbags fill the corridor wall to wall, so the hose cannot go round them")
    ans = {"success": True, "joints": [dict(good[0], reel=7), {"kind": "reel_end", "ok": True, "reel": 7}, dict(bad[0], reel=8)]}
    check(VH._over_rows(ans, 7) == [dict(good[0], reel=7)], "OD1 reads the probe's over_building rows under 'joints', this reel only")
    check(VH._over_rows({"success": True, "rows": ans["joints"]}, 7) == [], "a 'rows' key is not the probe's answer shape")
    box = set(VH.OWALLS)
    check(all((VH.OX0, z) in box and (VH.OX0 + 33, z) in box for z in range(VH.OZC - 2, VH.OZC + 3))
          and all((x, VH.OZC - 2) in box and (x, VH.OZC + 2) in box for x in range(VH.OX0, VH.OX0 + 34))
          and VH.OX0 < VH.OREEL[0] and VH.OEND[0] < VH.OX0 + 33,
          "OD1 scene: a closed box round the reel and the end (live 2026-11-28: open ends let the hose go round)")
    print("RESULT: %s (%d failed)" % ("PASS" if not FAILS else "FAIL", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
