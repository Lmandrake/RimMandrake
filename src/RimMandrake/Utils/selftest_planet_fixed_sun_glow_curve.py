#!/usr/bin/env python3
"""Regression for blind look LOOK-DirectSun-blind_round-1-6e3ce0: T_PLANET_FIXED_SUN must see the glow CURVE.

Danger guarded (inv_sky_light): the sky light must follow the fixed sun, so the day side reads day and the night side
reads night. The check pinned GlowAt = GlowFromElevation(90 - arc) and the arc, but only checked that GlowFromElevation
reads no position and no clock, not what it returns. The judge replaced the day branch with
`return (float)(DayNightThreshold * (1.0 - f));`: the substellar point went dark and the day-side rim read night on both
sides (the borrowed 'east day-side rim dark' symptom, now on both sides). The check printed
'PASS selftest_planet_fixed_sun: 103/103' at commit 8c4432ab2a3.

This test is black-box, the same shape as selftest_planet_fixed_sun_sky.py. It copies selftest_planet_fixed_sun.py and
every file it may read into a temp tree, plants each defect in the copy (never in the repo) and runs the copied check. A
plant passes only when the run exits non-zero AND prints a 'FAIL real tree:' line. An unplanted copy must run green.
  G1  day side dark (the judge's plant)                    the substellar point and the day rim read night
  G2  dusk band lit as day                                  the night-side rim reads day (borrowed 'west rim lit')
  G3  deep night lit                                        the antistellar side is never dark
  G4  day glow flat at the threshold                        the day side never reads day (glow > 0.6 fails)
  G5  glow falls as the sun climbs                          light peaks at the horizon, not under the sun

    python3 src/RimMandrake/Utils/selftest_planet_fixed_sun_glow_curve.py
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.normpath(os.path.join(HERE, "..", ".."))
CB = "RimMandrake/CreatureBehaviors/Source/"
GM = CB + "RM_TidalSunGlowMath.cs"
DAY = "return (float)(DayNightThreshold + (1.0 - DayNightThreshold) * f);"

PLANTS = [
    ("G1 day side dark", GM, DAY, "return (float)(DayNightThreshold * (1.0 - f));"),
    ("G2 dusk band lit as day", GM, "return (float)(DayNightThreshold * t * t * (3.0 - 2.0 * t));",
     "return (float)(DayNightThreshold + 0.1 * t);"),
    ("G3 deep night lit", GM, "elevationDeg <= -twilightBandDegrees) return 0f;",
     "elevationDeg <= -twilightBandDegrees) return 0.3f;"),
    ("G4 day glow flat at the threshold", GM, DAY, "return DayNightThreshold;"),
    ("G5 glow falls as the sun climbs", GM, DAY, "return (float)(1.0 - (1.0 - DayNightThreshold) * f);"),
]


def stage(dst):
    """Copy the check and every file it may read into dst/src, keeping their paths relative to src."""
    for rel in ("RimMandrake/Utils/selftest_planet_fixed_sun.py", "RimMandrake/WeatherSuite/Source/WeatherSuiteHook.cs"):
        os.makedirs(os.path.dirname(os.path.join(dst, rel)), exist_ok=True)
        shutil.copy2(os.path.join(SRC, rel), os.path.join(dst, rel))
    shutil.copytree(os.path.join(SRC, "RimUtinni", "AshkarrWeatherSuite", "Defs"),
                    os.path.join(dst, "RimUtinni", "AshkarrWeatherSuite", "Defs"))
    os.makedirs(os.path.join(dst, CB))
    for name in os.listdir(os.path.join(SRC, CB)):
        p = os.path.join(SRC, CB, name)
        if os.path.isfile(p):
            shutil.copy2(p, os.path.join(dst, CB, name))


def run(dst):
    r = subprocess.run([sys.executable, "-I", os.path.join(dst, "RimMandrake", "Utils", "selftest_planet_fixed_sun.py")],
                       capture_output=True, text=True)
    real = [l for l in r.stdout.splitlines() if l.startswith("FAIL real tree:")]
    return r.returncode, real, (r.stdout.strip().splitlines() or ["(no output)"])[-1]


def main():
    bad = 0
    with tempfile.TemporaryDirectory(prefix="pfs_glow_") as tmp:
        base = os.path.join(tmp, "base")
        stage(base)
        rc, real, last = run(base)
        ok = rc == 0 and not real
        print(("ok   " if ok else "FAIL ") + "unplanted copy runs green: rc %d, %s" % (rc, real[0] if real else last))
        bad += not ok
        for i, (label, rel, old, new) in enumerate(PLANTS):
            d = os.path.join(tmp, "p%d" % i)
            shutil.copytree(base, d)
            path = os.path.join(d, rel)
            with open(path, encoding="utf-8") as f:
                text = f.read()
            if old not in text:
                print("FAIL %s: pattern not found in %s" % (label, rel))
                bad += 1
                continue
            with open(path, "w", encoding="utf-8", newline="") as f:
                f.write(text.replace(old, new, 1))
            rc, real, last = run(d)
            caught = rc != 0 and bool(real)
            print(("ok   " if caught else "FAIL ") + "%s: %s" % (label, real[0] if real else "not caught (rc %d, %s)" % (rc, last)))
            bad += not caught
    total = 1 + len(PLANTS)
    print("%s selftest_planet_fixed_sun_glow_curve: %d/%d" % ("PASS" if not bad else "FAIL", total - bad, total))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
