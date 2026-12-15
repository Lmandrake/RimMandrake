#!/usr/bin/env python3
"""Regression for blind look LOOK-DirectSun-blind_round-1-c9b30b: T_PLANET_FIXED_SUN must see the sky, not only the sun.

Danger guarded: the check for inv_sky_light, inv_fixed_sun and sun_stands_still stayed green while a real defect broke the
part of the bar it decides. The judge planted six such defects in the shipped source, and each one printed
'PASS selftest_planet_fixed_sun: 79/79' at commit 76258dc84e6:
  F1  the glow kernel lopsided west/east (the borrowed Alien Worlds bug)        inv_sky_light
  F2  the CelestialSunGlow postfix made inert (the borrowed light stays)          inv_sky_light
  F3  the sun flare never hidden behind the planet                                inv_sky_light
  F4  the sky glow follows the game clock                                         sun_stands_still
  F5  the pinned sky's E no longer clamped to the extension's range               inv_fixed_sun
  F6  the pinned drawn-sky patch made inert                                       inv_fixed_sun

This test is black-box. It copies selftest_planet_fixed_sun.py and every file it may read into a temp tree, plants each
defect in the copy (never in the repo) and runs the copied check. A plant passes only when the run exits non-zero AND
prints a 'FAIL real tree:' line. A non-zero exit from the check's own internal plants ('pattern not found') does not
count: that is how F5 once turned the run red without the check seeing the defect. An unplanted copy must run green.

    python3 src/RimMandrake/Utils/selftest_planet_fixed_sun_sky.py
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.normpath(os.path.join(HERE, "..", ".."))
CB = "RimMandrake/CreatureBehaviors/Source/"

PLANTS = [
    ("F1 glow lopsided west/east", CB + "RM_TidalSunGlowMath.cs",
     "=> GlowFromElevation(90.0 - ArcDegrees(latDeg, lonDeg), twilightBandDegrees);",
     "=> GlowFromElevation(90.0 - ArcDegrees(latDeg, lonDeg) - 0.25 * lonDeg, twilightBandDegrees);"),
    ("F2 glow postfix inert", CB + "RM_TidalSunGlowPatch.cs",
     "if (!RM_CreatureBehaviorsSettings.tidalSunGlowByGeometry || !TidalLockActive()) return;",
     "if (true) return;"),
    ("F3 flare never hidden", CB + "RM_SunFlareOcclusionPatch.cs",
     "if (RM_CreatureBehaviorsSettings.sunFlareHiddenBehindPlanet && Find.World != null)",
     "if (false && RM_CreatureBehaviorsSettings.sunFlareHiddenBehindPlanet && Find.World != null)"),
    ("F4 glow follows the clock", CB + "RM_TidalSunGlowPatch.cs",
     "GlowAt(longLat.y, longLat.x, ",
     "GlowAt(longLat.y, longLat.x + GenTicks.TicksAbs / 2500f, "),
    ("F5 pinned clamp dropped", CB + "RM_MapComponent_PinnedSun.cs",
     "Mathf.Clamp(rawElev, ext.minElevationDegrees, ext.maxElevationDegrees);",
     "Mathf.Max(rawElev, -90f);"),
    ("F6 pinned drawn-sky patch inert", CB + "RM_PinnedSunPatches.cs",
     "if (pin == null || !pin.PinsShadow)",
     "if (true)"),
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
    with tempfile.TemporaryDirectory(prefix="pfs_sky_") as tmp:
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
    print("%s selftest_planet_fixed_sun_sky: %d/%d" % ("PASS" if not bad else "FAIL", total - bad, total))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
