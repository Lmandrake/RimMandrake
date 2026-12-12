#!/usr/bin/env python3
"""selftest_gss_fallen_touchdown_round.py: bar fallen_wire_curves_onto_ground, "no sharp bend where it touches down".

Danger guarded: a fallen wire that drops from its insulator and turns into its ground run in a V. CordShapeAudit.Kinks (50 deg within
0.12 cell) did not see it. The judged live wire (LOOK-GimmeSomeSlack-live_game-1-27fa3a, Steve2, west mast, 2026-12-12) turned 94 deg in 0.42
cell at its touchdown and read 41 deg in 0.12 cell, so every program row passed while the picture showed a V (this reading: 66).
Reading: the touchdown turn (AerialSelfTest.TouchTurn, validation_aerial.touchdown_turn), the largest turn summed over 0.25 cell from the
insulator to 0.6 cell past the touchdown. PASS reading <= 45 deg (radius >= 0.32 cell: a curve at play zoom); FAIL reading >= 60 deg (a V;
the judged one reads 66). Between them a look decides.
Cases:
 1. the judged live points (evidence fw_touchdown_v_steve2.json): the west wire with the V reads FAIL (the instrument sees it);
 2. a planted smooth quarter circle of radius 0.5 cell into the touchdown reads PASS (the instrument passes a curve);
 3. the shipped LayFallenStrands sweep (SelfTest --aerial-only, T_FALLEN_TOUCHDOWN_ROUND): no open-ground touchdown of a break 3 or
    more cells from its mast reads a V (the judged code read 729), the PASS and between counts printed; beside a wall a V stands only
    within ForceNear of a wall cell. Breaks under 3 cells (a cable hardly longer than the insulator is high) are counted apart
    (KNOWN_LIMITS.md).
Exit 0 all hold, 1 any fails, 2 could not look."""
import json
import math
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
import validation_aerial as VA  # noqa: E402

EVIDENCE = os.path.join(REPO, "design", "concepts", "GimmeSomeSlack", "version", "in_game", "visit_2", "evidence",
                        "fw_touchdown_v_steve2.json")


def main():
    fails = []
    wires = json.load(open(EVIDENCE))["wires"]
    v = [w for w in wires if w.get("at") == [92, 185] and len(w["pts"]) == 176]
    if len(v) != 1:
        print("COULD NOT LOOK: the evidence does not hold the judged west wire (176 points)")
        return 2
    deg, at = VA.touchdown_turn(v[0]["pts"], v[0]["groundFrom"])
    ok = deg >= VA.TOUCH_FAIL_DEG and abs(at[0] - 93.5) < 0.5 and abs(at[1] - 187.85) < 0.5
    print("%s 1. judged live V: touchdown turn %.1f deg at (%.2f, %.2f) (a V reads >= %g)" % ("PASS" if ok else "FAIL", deg, at[0], at[1],
                                                                                         VA.TOUCH_FAIL_DEG))
    if not ok:
        fails.append("live V not seen")
    # a drop straight down 1 cell, a quarter circle of radius 0.5, then 2 cells straight: the touchdown at the arc's end
    pts = [(0.0, 1.5 - 0.02 * i) for i in range(51)]
    pts += [(0.5 - 0.5 * math.cos(a), 0.5 - 0.5 * math.sin(a)) for a in [math.pi / 2 * j / 40 for j in range(1, 41)]]
    gf = len(pts) - 1
    pts += [(0.5 + 0.04 * i, 0.0) for i in range(1, 51)]
    deg, _at = VA.touchdown_turn(pts, gf)
    ok = deg <= VA.TOUCH_PASS_DEG
    print("%s 2. planted curve (radius 0.5): %.1f deg (a curve reads <= %g)" % ("PASS" if ok else "FAIL", deg, VA.TOUCH_PASS_DEG))
    if not ok:
        fails.append("planted curve")
    r = subprocess.run([sys.executable, os.path.join(HERE, "selftest_gimmesomeslack.py"), "--no-export", "--aerial-only"],
                       capture_output=True, text=True)
    out = r.stdout + r.stderr
    reading = [ln for ln in out.splitlines() if ln.startswith("T_FALLEN_TOUCHDOWN_ROUND:")]
    bad = [ln for ln in out.splitlines() if ln.startswith("FAIL aerial: T_FALLEN_TOUCHDOWN_ROUND")]
    if not reading:
        print("COULD NOT LOOK: the SelfTest printed no T_FALLEN_TOUCHDOWN_ROUND reading (rc %d)\n%s" % (r.returncode, out[-2000:]))
        return 2
    print("   " + reading[0])
    # SelfTest prints a check only when it fails: the reading line says the two checks ran, a FAIL line names the one that failed
    for ln in bad:
        print("FAIL 3. " + ln.strip()[:600])
    if bad:
        fails.append("sweep")
    else:
        print("PASS 3. the shipped sweep: no open-ground touchdown (breaks 3+ cells out) reads a V (>= %g deg); beside a wall only forced ones"
              % VA.TOUCH_FAIL_DEG)
    # the constants of the two ports agree
    cs = open(os.path.join(HERE, "Source", "SelfTest", "AerialSelfTest.cs"), encoding="utf-8").read()
    m = re.search(r"TouchArc = ([0-9.]+), TouchPast = ([0-9.]+);", cs)
    n = re.search(r"TouchPassDeg = ([0-9.]+), TouchFailDeg = ([0-9.]+);", cs)
    same = bool(m and n) and [float(x) for x in m.groups() + n.groups()] == [VA.TOUCH_ARC, VA.TOUCH_PAST, VA.TOUCH_PASS_DEG, VA.TOUCH_FAIL_DEG]
    print("%s 4. the C# and Python readings use the same window and lines" % ("PASS" if same else "FAIL"))
    if not same:
        fails.append("constants")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
