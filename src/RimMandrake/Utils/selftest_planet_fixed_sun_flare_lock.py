#!/usr/bin/env python3
"""Regression for blind look LOOK-DirectSun-blind_round-1-9c0175: T_PLANET_FIXED_SUN must see the flare's occluder and
the tidal-lock cache.

Danger guarded (inv_sky_light): the sun flare must hide behind the planet, and the fixed-sun glow must replace the
borrowed Alien Worlds lopsided light. The check matched fixed snippets of RM_SunFlareOcclusionPatch.Postfix_Update and
of RM_TidalSunGlowPatch.TidalLockActive. It did not read the occluding sphere's radius, the guard around the ray test,
or the cached early return of the lock test. The judge planted each defect below. The flare then never hid, or the
borrowed glow came back between lock re-checks. The check printed 'PASS selftest_planet_fixed_sun: 111/111' at commit
368a22d1fc6.

This test is black-box, the same shape as selftest_planet_fixed_sun_glow_curve.py. It copies
selftest_planet_fixed_sun.py and every file it may read into a temp tree. It plants each defect in the copy (never in
the repo) and runs the copied check. A plant passes only when the run exits non-zero AND prints a 'FAIL real tree:'
line. An unplanted copy must run green.
  F1  occluder radius 0.001 (the judge's plant)          the ray never hits the planet, so the flare always shows
  F2  planet-radius override set to 0.001 (judge's)      the same, on every renderer that reports its radius
  F3  ray test guard never true (the judge's plant)      the ray test never runs, so the flare always shows
  F4  radius overwritten after the override              the same, by a later write
  F5  camera is not the world camera                     the ray starts from the wrong eye
  L1  lock cache reports false (the judge's plant)       the borrowed lopsided glow returns between re-checks
  L2  lock cache reports true                            the glow is overwritten on a world that is not locked
  L3  lock cache condition inverted                      the lock state goes stale after the first 2 s

    python3 src/RimMandrake/Utils/selftest_planet_fixed_sun_flare_lock.py
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.normpath(os.path.join(HERE, "..", ".."))
CB = "RimMandrake/CreatureBehaviors/Source/"
FL = CB + "RM_SunFlareOcclusionPatch.cs"
GP = CB + "RM_TidalSunGlowPatch.cs"
CACHE = "now - nextCheckMs < 0) return lockActive;"

PLANTS = [
    ("F1 occluder radius 0.001", FL, "float r = 100f;", "float r = 0.001f;"),
    ("F2 planet-radius override set to 0.001", FL, "pr > 50f && pr < 200f) r = pr;", "pr > 50f && pr < 200f) r = 0.001f;"),
    ("F3 ray test guard never true", FL, "if (sun.sqrMagnitude > 1e-8f)", "if (sun.sqrMagnitude > 1e8f)"),
    ("F4 radius overwritten after the override", FL, "Vector3 sun = GenCelestial.CurSunPositionInWorldSpace();",
     "r = 0.001f; Vector3 sun = GenCelestial.CurSunPositionInWorldSpace();"),
    ("F5 camera is not the world camera", FL, "Camera cam = Find.WorldCamera;", "Camera cam = Find.Camera;"),
    ("L1 lock cache reports false", GP, CACHE, "now - nextCheckMs < 0) return false;"),
    ("L2 lock cache reports true", GP, CACHE, "now - nextCheckMs < 0) return true;"),
    ("L3 lock cache condition inverted", GP, CACHE, "now - nextCheckMs >= 0) return lockActive;"),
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
    with tempfile.TemporaryDirectory(prefix="pfs_flare_lock_") as tmp:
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
    print("%s selftest_planet_fixed_sun_flare_lock: %d/%d" % ("PASS" if not bad else "FAIL", total - bad, total))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
