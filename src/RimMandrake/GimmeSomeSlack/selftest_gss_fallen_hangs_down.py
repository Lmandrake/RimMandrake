#!/usr/bin/env python3
"""selftest_gss_fallen_hangs_down.py: bar fallen_wire_curves_onto_ground as the owner's GSS walk of 2026-12-15 asks it to read.

The owner's words (said S20261215T150347Z-e750): "So the fallen power lines look ridiculous. They should hand nearly straight down and
then curve onto the ground, where they then meander towards the lost connection. Current ones don't read "hanging down" at all. They
look more like just shooting straight out of the top of the pole with no sense of depth or gravity. Also, they appear to be too stiff
and thick, period."

Danger guarded: a fallen wire that leaves its insulator sideways or upward ("shooting straight out of the top of the pole"), touches
down far from the pole's foot, lies on the ground as a straight rod, or draws as thick as a live span. The older rows (Kinks, TouchTurn)
read every one of those as PASS: they read only turn angles.

Readings, per fallen wire (validation_aerial.fallen_hang_readings), each decided by two_readings.decide:
 - hangOff: the largest sideways step off the insulator's vertical while the wire is in the upper half of its height. Works 0.10 cell
   (a hang with a small slack belly); fails 0.90 cell (the wire leaves the pole sideways; the old shape's median reads 0.61, its
   worst 11.5).
 - touchFromFoot: cells from the touchdown to the foot under the insulator. Works 0.50 (the bend at the foot, radius 0.4 to 0.5);
   fails 1.86 (the old shape's median: the wire lands out in the yard).
 - straightRun: the longest straight stretch (heading within 8 deg) of the ground part. Works 1.30 cells (a loose meandering cable);
   fails 5.0 cells (a planted 5-cell rod; the old shape reads up to 8.7).
 - fallen width as a share of the live span's width (AerialMath.FallenWidthFrac): works 0.6, fails 1.0 (the old fallen wire drew at
   the full span width, which the owner called "too ... thick").
A FAIL reading of any wire fails the check. An UNDECIDED reading is listed; the look that decides it is the live captures of
GSS_STAND_fallen_wire_curve and a fresh judge (judge_beside.py) given the owner's words.
Cases:
 1. planted old geometry (design/concepts/GimmeSomeSlack/version/evidence/fallen_hang_old_shape.json, the shipped lays of 678258b752):
    reads FAIL (the instrument sees what the owner saw);
 2. a planted wire that hangs straight down with a 0.1-cell belly, bends at the foot and meanders: reads PASS; the same wire with a
    5-cell rod on the ground reads FAIL on straightRun;
 3. the shipped code (SelfTest --fallen-dump, open ground: 8 directions x 4 break lengths x 2 insulator heights x 3 strands): no wire
    reads FAIL; the UNDECIDED wires are listed;
 4. both WireMeshes ribbons use FallenWidth on the anchor width. Run that function in the dump on both span sizes,
    checking the share and floor together so bypassing the function or returning the live width fails;
 5. the thinnest fallen wire (the share of the thinnest look's span width, AerialMaterials.WidthOf, raised to AerialMath.FallenMinWidth)
    in screen pixels at the normal play zoom (camera root size 24 on the owner's 920-pixel-high game window: 19.2 px per cell).
    Works 1.09 px, fails 0.76 px: an offline raster of the sway dump's strands (no MSAA: a pixel draws when its centre is inside the
    ribbon) left no screen column empty at 1.09 px and 22.7% of columns empty at 0.76 px, the Futuristic fallen wire at 0.6 of its
    0.0665-cell span (2026-12-15, owner: the span lines "need to be drawn significantly thinner"). The same code without the floor
    reads FAIL.
Exit 0 all hold, 1 any fails, 2 could not look."""
import json
import math
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
import validation_aerial as VA  # noqa: E402
import two_readings as TR  # noqa: E402

OLD = os.path.join(REPO, "design", "concepts", "GimmeSomeSlack", "version", "evidence", "fallen_hang_old_shape.json")
LOOK = "live captures of GSS_STAND_fallen_wire_curve and a fresh judge (judge_beside.py) given the owner's 2026-12-15 words"
LINES = {"hangOff": (0.10, 0.90), "touchFromFoot": (0.50, 1.86), "straightRun": (1.30, 5.0)}
WIDTH = (0.6, 1.0)
PX_PER_CELL = 920 / 48.0   # camera root size 24 (vanilla RememberedCameraPos) shows 48 cells on the owner's 920-px-high window
FALLEN_PX = (1.09, 0.76)   # works / fails, see case 5


def judge(pts, ground_from, base):
    """-> {reading: (value, verdict, why)} for one wire."""
    r = VA.fallen_hang_readings(pts, ground_from, base)
    out = {}
    for k, (works, fails) in LINES.items():
        v, why = TR.decide(r[k], works, fails, LOOK, k)
        out[k] = (r[k], v, why)
    return out


def sweep(cases):
    """-> (wires, fails, undecided) over every lay of every case; fails and undecided list (case label, reading, value)."""
    n, fails, und = 0, [], []
    for c in cases:
        for i, l in enumerate(c["lays"]):
            n += 1
            label = "dir %s len %s ht %s strand %d" % (c["dir"], c["len"], c["ht"], i)
            for k, (val, v, _why) in judge(l["pts"], l["groundFrom"], c["base"]).items():
                if v == TR.FAIL:
                    fails.append((label, k, val))
                elif v == TR.UNDECIDED:
                    und.append((label, k, val))
                elif v is None:
                    raise RuntimeError("could not read %s of %s" % (k, label))
    return n, fails, und


def planted(rod):
    """A wire from an insulator 3.2 above the foot (0, 0): straight down with a 0.1 belly, a quarter bend of radius 0.45 onto the
    ground, then 6 cells east, meandering (or, with rod, the first 5 of them dead straight)."""
    pts = [(0.1 * math.sin(math.pi * t / 40) ** 2, 3.2 - (3.2 - 0.45) * t / 40) for t in range(41)]
    pts += [(0.45 - 0.45 * math.cos(a), 0.45 - 0.45 * math.sin(a)) for a in [math.pi / 2 * j / 12 for j in range(1, 13)]]
    gf = len(pts) - 1
    for j in range(1, 61):
        s = 0.1 * j
        z = 0.0 if (rod and s <= 5.0) else 0.35 * math.sin(s / 0.7)
        pts.append((0.45 + s, z))
    return pts, gf


def ribbons_use_fallen_width(renderer):
    """Bind the offline FallenWidth samples to both Unity draw calls in WireMeshes."""
    code = re.sub(r"//[^\n]*|/\*.*?\*/", "", renderer, flags=re.S)
    method = re.search(r"\bWireMeshes\s*\(CompAerialAnchor\b(.*?)\n        \}", code, re.S)
    if not method:
        return False
    assignments = re.findall(r"\bw\s*[-+*/]?=(?!=)", method.group(1))
    body = re.sub(r"\s+", "", method.group(1))
    return (len(assignments) == 1
            and "floatw=AerialMath.FallenWidth(AerialMaterials.AnchorMats(a).Width);" in body
            and "AppendFallenRibbon(pts,0,split,y,w,true," in body
            and "AppendFallenRibbon(pts,split,pts.Count-1,groundY,w,false," in body)


def main():
    fails = []
    if not os.path.exists(OLD):
        print("COULD NOT LOOK: the planted old geometry is missing: %s" % OLD)
        return 2
    old = json.load(open(OLD))["cases"]
    n, f, u = sweep(old)
    ok = len(f) > 0
    kinds = sorted({k for _l, k, _v in f})
    print("%s 1. planted old shape (%d wires): %d FAIL readings (%s), %d UNDECIDED" % (
        "PASS" if ok else "FAIL", n, len(f), ", ".join(kinds), len(u)))
    if not ok:
        fails.append("old shape not seen")
    pts, gf = planted(False)
    j = judge(pts, gf, (0.0, 0.0))
    ok = all(v == TR.PASS for _val, v, _w in j.values())
    print("%s 2a. planted hang-bend-meander: %s" % ("PASS" if ok else "FAIL",
                                                  ", ".join("%s %.2f %s" % (k, val, v) for k, (val, v, _w) in j.items())))
    if not ok:
        fails.append("planted good wire")
    pts, gf = planted(True)
    j = judge(pts, gf, (0.0, 0.0))
    ok = j["straightRun"][1] == TR.FAIL
    print("%s 2b. planted 5-cell rod on the ground: straightRun %.2f %s" % ("PASS" if ok else "FAIL", j["straightRun"][0],
                                                                         j["straightRun"][1]))
    if not ok:
        fails.append("planted rod")
    with tempfile.TemporaryDirectory() as tmp:
        dump = os.path.join(tmp, "fallen.json")
        r = subprocess.run([sys.executable, os.path.join(HERE, "selftest_gimmesomeslack.py"), "--no-export", "--fallen-dump", dump],
                           capture_output=True, text=True)
        if not os.path.exists(dump):
            print("COULD NOT LOOK: SelfTest --fallen-dump wrote nothing (rc %d)\n%s" % (r.returncode, (r.stdout + r.stderr)[-2000:]))
            return 2
        data = json.load(open(dump))
        cases = [c for c in data["cases"] if not c["wall"] and not c.get("station")]
    expected = {(direction, length, height) for direction in range(8)
                for length in (2.5, 4, 8, 14) for height in (1.9, 3.22)}
    for case in cases:
        key = (case["dir"], case["len"], case["ht"])
        if key not in expected or len(case["lays"]) != 3:
            print("FAIL 3. unexpected, repeated or incomplete open-ground case", key, "strands", len(case["lays"]))
            return 1
        expected.remove(key)
    if expected:
        print("FAIL 3. missing open-ground cases", sorted(expected))
        return 1
    n, f, u = sweep(cases)
    ok = not f
    print("%s 3. shipped code, open ground (%d wires): %d FAIL, %d UNDECIDED" % ("PASS" if ok else "FAIL", n, len(f), len(u)))
    for label, k, val in f:
        print("     FAIL %s: %s %.2f" % (label, k, val))
    for label, k, val in u:
        print("     UNDECIDED %s: %s %.2f (the look decides: %s)" % (label, k, val, LOOK))
    if not ok:
        fails.append("shipped sweep")
    cs = open(os.path.join(HERE, "Source", "Aerial", "AerialMath.cs"), encoding="utf-8").read()
    m = re.search(r"FallenWidthFrac = ([0-9.]+);", cs)
    if not m:
        print("COULD NOT LOOK: AerialMath.cs holds no FallenWidthFrac")
        return 2
    now, why = TR.decide(float(m.group(1)), WIDTH[0], WIDTH[1], LOOK, "fallen width share")
    was, _ = TR.decide(1.0, WIDTH[0], WIDTH[1], LOOK, "fallen width share")
    ok = now == TR.PASS and was == TR.FAIL
    print("%s 4. fallen width share %s reads %s; the old share 1.0 reads %s" % ("PASS" if ok else "FAIL", m.group(1), now, was))
    if not ok:
        fails.append("width")
    mats = open(os.path.join(HERE, "Source", "Aerial", "AerialMaterials.cs"), encoding="utf-8").read()
    ww = re.search(r"WireWidth = ([0-9.]+)f;", mats)
    fac = re.search(r"FuturisticWidthFactor = ([0-9.]+)f;", mats)
    fmin = re.search(r"FallenMinWidth = ([0-9.]+);", cs)
    if not ww or not fac:
        print("COULD NOT LOOK: AerialMaterials.cs holds no WireWidth / FuturisticWidthFactor")
        return 2
    thinnest = min(float(ww.group(1)), float(ww.group(1)) * float(fac.group(1)))
    share = float(m.group(1))
    floor = float(fmin.group(1)) if fmin else 0.0
    with open(os.path.join(HERE, "Source", "Aerial", "RM_MapComponent_Aerial.cs"), encoding="utf-8") as source:
        if not ribbons_use_fallen_width(source.read()):
            print("FAIL 4. hanging and grounded ribbons must both use FallenWidth of the anchor span")
            return 1
    default = float(ww.group(1))
    widths = data["widths"]
    if [span for span, fallen in widths] != [default, round(default * float(fac.group(1)), 7)]:
        print("FAIL 4. FallenDump span inputs disagree with AerialMaterials", widths)
        return 1
    for span, fallen in widths:
        expected_width = max(span * share, floor)
        # FallenDump prints seven decimal places from C# floats.
        if not math.isclose(fallen, expected_width, abs_tol=1e-7) or fallen >= span:
            print("FAIL 4. span %g drew fallen width %g, expected %g and thinner than live" % (span, fallen, expected_width))
            return 1
        print("PASS 4. both ribbons use FallenWidth(%g) = %g" % (span, fallen))
    px_now = min(fallen for span, fallen in widths) * PX_PER_CELL
    px_bare = thinnest * share * PX_PER_CELL
    now, why = TR.decide(px_now, FALLEN_PX[0], FALLEN_PX[1], LOOK, "thinnest fallen wire, px at the normal play zoom")
    bare, _ = TR.decide(px_bare, FALLEN_PX[0], FALLEN_PX[1], LOOK, "thinnest fallen wire, px at the normal play zoom")
    ok = now == TR.PASS and (fmin is None or bare == TR.FAIL)
    print("%s 5. thinnest fallen wire %.2f px (floor %s) reads %s; without the floor %.2f px reads %s" % (
        "PASS" if ok else "FAIL", px_now, fmin.group(1) if fmin else "none", now, px_bare, bare))
    if now != TR.PASS:
        print("     " + why)
    if not ok:
        fails.append("fallen pixels")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
