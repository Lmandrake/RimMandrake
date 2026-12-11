#!/usr/bin/env python3
"""Regression for blind look LOOK-DirectSun-blind_round-1-5442d9: T_PLANET_FIXED_SUN must see the glow's sun point
and the flare's reflection names.

Danger guarded (inv_sky_light): the sky glow must follow the planet's fixed sun, and the sun flare must hide behind the
planet. At commit d60739b3b68 the check passed (127/127, rc 0) on three defects the judge planted in the room:
  - RM_TidalSunGlowMath measures the arc from a substellar point fixed in code at (lat 0, lon 0), but every other sun
    resolver takes the point from the PlanetGeometryDef through RM_PlanetSunGeometry. With the Ash'karr def moved to
    substellarLon 30, tile (0,-60) has the sun on the horizon (glow 0.6) and the glow reads full day (1.0); tile
    (0,120) has the sun on the horizon and the glow reads night (0.0). The check did not see it.
  - RM_SunFlareOcclusionPatch finds Planet Atmosphere's renderer and its flare material by name. A renamed type
    ("RW_PlanetAtmosphere.PlanetRenderer") makes the patch return silently and never install; a renamed material
    field ("materialSunFlare") makes it bail. In both cases the flare shows through the planet. No live card reads
    the flare (still_sun_row reads only the shade grid's elevation).

This test is black-box, the same shape as selftest_planet_fixed_sun_wiring.py. It copies selftest_planet_fixed_sun.py
and every file it may read into a temp tree. It plants each defect in the copy (never in the repo) and runs the copied
check. A plant passes only when the run exits non-zero AND prints a 'FAIL real tree:' line. An unplanted copy must run
green.
  G1  Ash'karr substellarLon 0 -> 30 (judge's P1)     the glow's terminator sits 30 degrees off the sun's
  G2  Ash'karr substellarLat 0 -> 10                  as G1, north/south
  F1  flare renderer type renamed (judge's P9)        the flare patch never installs
  F2  flare material field renamed (judge's P2)       the flare patch bails; the flare shows through the planet
  F3  flare texture field renamed                     as F2
  F4  flare shader property renamed                   the black texture goes on a property the shader never reads
  F5  flare material lookup rewritten                 as F2, by a later write
  F6  flare planet-radius field renamed               the occluder falls back to radius 100 whatever the renderer draws

    python3 src/RimMandrake/Utils/selftest_planet_fixed_sun_glow_point.py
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
GEO = "RimUtinni/AshkarrWeatherSuite/Defs/WeatherGeometryDefs/WeatherGeometryDefs_Ashkarr.xml"

PLANTS = [
    ("G1 Ash'karr substellarLon moved to 30", GEO, "<substellarLon>0</substellarLon>", "<substellarLon>30</substellarLon>"),
    ("G2 Ash'karr substellarLat moved to 10", GEO, "<substellarLat>0</substellarLat>", "<substellarLat>10</substellarLat>"),
    ("F1 flare renderer type renamed", FL, '"RW_PlanetAtmosphere.PlanetAtmosphereRenderer"', '"RW_PlanetAtmosphere.PlanetRenderer"'),
    ("F2 flare material field renamed", FL, '"materialSunFlear"', '"materialSunFlare"'),
    ("F3 flare texture field renamed", FL, 'AccessTools.Field(t, "sunFlareTexture")', 'AccessTools.Field(t, "flareTexture")'),
    ("F4 flare shader property renamed", FL, 'Shader.PropertyToID("sunFlareTexture")', 'Shader.PropertyToID("_MainTex")'),
    ("F5 flare material lookup rewritten", FL, "fRadius = AccessTools.Field(t, \"planetRadius\");",
     "fRadius = AccessTools.Field(t, \"planetRadius\"); fMaterial = AccessTools.Field(t, \"material\");"),
    ("F6 flare planet-radius field renamed", FL, '"planetRadius"', '"radius"'),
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
    r = subprocess.run([sys.executable, "-I", "-B", os.path.join(dst, "RimMandrake", "Utils", "selftest_planet_fixed_sun.py")],
                       capture_output=True, text=True)
    real = [l for l in r.stdout.splitlines() if l.startswith("FAIL real tree:")]
    return r.returncode, real, (r.stdout.strip().splitlines() or ["(no output)"])[-1]


def main():
    bad = 0
    with tempfile.TemporaryDirectory(prefix="pfs_glow_point_") as tmp:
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
    print("%s selftest_planet_fixed_sun_glow_point: %d/%d" % ("PASS" if not bad else "FAIL", total - bad, total))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
