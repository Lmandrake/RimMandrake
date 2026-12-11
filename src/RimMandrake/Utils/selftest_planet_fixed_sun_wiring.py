#!/usr/bin/env python3
"""Regression for blind look LOOK-DirectSun-blind_round-1-386152: T_PLANET_FIXED_SUN must see the sky-light wiring.

Danger guarded (inv_sky_light): the fixed-sun glow must replace the borrowed Alien Worlds lopsided light, the sun flare
must hide behind the planet, and the world view must pin the sun. At commit b9e6e2598c8 the check matched fixed
snippets of the sky-light files but did not read four things that decide whether those patches run at all:
  - the csproj compile entries of the sky-light files (EnableDefaultCompileItems is false, so a file without an entry
    is never built, and CreatureBehaviors still builds without the three patch classes);
  - where TidalLockActive gets its patch info, and whether `target` is written again before the Patch call;
  - which renderer method the flare postfix goes on;
  - the value of ArcDegrees (only its text was matched; a shifted arc moves the terminator off the sun's real horizon).
The judge planted each defect below in the room; the check stayed green on sky light every time.

This test is black-box, the same shape as selftest_planet_fixed_sun_flare_lock.py. It copies
selftest_planet_fixed_sun.py and every file it may read into a temp tree. It plants each defect in the copy (never in
the repo) and runs the copied check. A plant passes only when the run exits non-zero AND prints a 'FAIL real tree:'
line. An unplanted copy must run green.
  C1  glow patch compile entry removed (judge's J1)       the borrowed lopsided glow stays
  C2  flare patch compile entry removed (judge's J2)      the flare shows through the planet
  C3  world-sun patch compile entry removed (judge's J3)  the world view's sun is not pinned
  C4  glow kernel compile entry commented out             the glow patch has no kernel (build breaks or glow gone)
  C5  glow patch compile entry commented out              as C1, hidden in a comment
  W1  lock check reads no patch info (judge's J4)         the lock is never seen, so the postfix never acts
  W2  lock check reads the postfixes' owners only         as W1 on a list that never holds the lock's prefix
  W3  glow target rewritten before Patch (judge's J7)     the postfix goes on the wrong method
  W4  flare patches the wrong method (judge's J5)         the flare postfix never runs while the renderer draws
  W5  flare method rewritten before Patch                 as W4, by a later write
  A1  arc shifted after the clamps (judge's J8)           a tile ~2.8 degrees below the horizon reads day
  A2  arc scaled                                          the terminator sits off the sun's real horizon
  S1  dusk-band setting defaults to 0 (judge's J6)        the game has no 12-degree dusk band

    python3 src/RimMandrake/Utils/selftest_planet_fixed_sun_wiring.py
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.normpath(os.path.join(HERE, "..", ".."))
CB = "RimMandrake/CreatureBehaviors/Source/"
PROJ = CB + "RM_CreatureBehaviors.csproj"
GP = CB + "RM_TidalSunGlowPatch.cs"
FL = CB + "RM_SunFlareOcclusionPatch.cs"
GM = CB + "RM_TidalSunGlowMath.cs"
ST = CB + "RM_CreatureBehaviorsMod.cs"
GLOW_TARGET = "new[] { typeof(PlanetTile), typeof(int) });\n                if (target == null)"
FLARE_METHOD = 'MethodInfo update = AccessTools.Method(t, "Update");'

PLANTS = [
    ("C1 glow patch compile entry removed", PROJ, '    <Compile Include="RM_TidalSunGlowPatch.cs" />\n', ""),
    ("C2 flare patch compile entry removed", PROJ, '    <Compile Include="RM_SunFlareOcclusionPatch.cs" />\n', ""),
    ("C3 world-sun patch compile entry removed", PROJ, '    <Compile Include="RM_WorldSunPatch.cs" />\n', ""),
    ("C4 glow kernel compile entry commented out", PROJ, '<Compile Include="RM_TidalSunGlowMath.cs" />',
     '<!-- <Compile Include="RM_TidalSunGlowMath.cs" /> -->'),
    ("C5 glow patch compile entry commented out", PROJ, '<Compile Include="RM_TidalSunGlowPatch.cs" />',
     '<!-- <Compile Include="RM_TidalSunGlowPatch.cs" /> -->'),
    ("W1 lock check reads no patch info", GP, "target == null ? null : Harmony.GetPatchInfo(target);",
     "target == null ? null : (Patches)null;"),
    ("W2 lock check reads the postfixes' owners only", GP, "foreach (string owner in info.Owners)",
     "foreach (string owner in System.Linq.Enumerable.Select(info.Postfixes, p => p.owner))"),
    ("W3 glow target rewritten before Patch", GP, GLOW_TARGET,
     "new[] { typeof(PlanetTile), typeof(int) });\n"
     "                target = AccessTools.Method(typeof(GenCelestial), nameof(GenCelestial.CurCelestialSunGlow));\n"
     "                if (target == null)"),
    ("W4 flare patches the wrong method", FL, 'AccessTools.Method(t, "Update")', 'AccessTools.Method(t, "OnDestroy")'),
    ("W5 flare method rewritten before Patch", FL, FLARE_METHOD,
     FLARE_METHOD + ' update = AccessTools.Method(t, "OnDestroy");'),
    ("A1 arc shifted after the clamps", GM, "if (c < -1.0) c = -1.0;", "if (c < -1.0) c = -1.0; c = c + 0.05;"),
    ("A2 arc scaled", GM, "return Math.Acos(c) / d2r;", "return 0.9 * Math.Acos(c) / d2r;"),
    ("S1 dusk-band setting defaults to 0", ST,
     "public static float tidalTwilightBandDegrees = RM_TidalSunGlowMath.DefaultTwilightBandDegrees;",
     "public static float tidalTwilightBandDegrees = 0f;"),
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
    with tempfile.TemporaryDirectory(prefix="pfs_wiring_") as tmp:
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
            with open(path, encoding="utf-8", newline="") as f:
                text = f.read()
            if text.count(old) != 1:
                print("FAIL %s: pattern found %d times in %s (want 1)" % (label, text.count(old), rel))
                bad += 1
                continue
            with open(path, "w", encoding="utf-8", newline="") as f:
                f.write(text.replace(old, new, 1))
            rc, real, last = run(d)
            caught = rc != 0 and bool(real)
            print(("ok   " if caught else "FAIL ") + "%s: %s" % (label, real[0] if real else "not caught (rc %d, %s)" % (rc, last)))
            bad += not caught
    total = 1 + len(PLANTS)
    print("%s selftest_planet_fixed_sun_wiring: %d/%d" % ("PASS" if not bad else "FAIL", total - bad, total))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
