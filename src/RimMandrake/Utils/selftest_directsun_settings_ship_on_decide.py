#!/usr/bin/env python3
"""Regression for blind look LOOK-DirectSun-blind_round-1-387495: C_settings_defaults decides which rows ship on.

Danger (bar inv_settings): "In the group 'Direct Sun', all shipped on ... 'Parasols cast shade' and 'Shade tents cast
shade' ship on ... 'Shade grid' ships on ... 'Giants cast moving shade' ships on". A new game that ships one of these
rows off loses that part of Direct Sun with no sign to the player. At 1b68e5696219, C_settings_defaults read each row
only for field initialiser = Scribe default and a widget, and pinned a value only for the decoy, smoke-haze, mountain
and light rows. The judge planted `public static bool sandGlareEnabled = false;` with its Scribe default false (and
likewise shadeHopEnabled), and `selftest_sun_heat.py --require C_settings_defaults` printed 'PASS C_settings_defaults'
and '71/71 passed', rc 0.

This test copies the folders that the C# selftest reads (no art, no build output) to a fixed path per repo, so the
staged C# build is reused between runs, and never writes into the repo. It runs the copy's selftest_sun_heat.py
--require C_settings_defaults:
  clean   the unplanted copy: rc 0 and 'PASS C_settings_defaults'.
  S1..S7  each plant ships one row off, in its field initialiser AND its Scribe default (so the old field = Scribe
          check stays blind to it). A plant is caught only when the run exits non-zero AND prints a
          'FAIL C_settings_defaults' line that names the planted row.
            S1 sunHeatEnabled (the master)   S2 sandGlareEnabled   S3 shadeHopEnabled     (group 'Direct Sun')
            S4 parasolShadeEnabled   S5 shadeTentEnabled   S6 shadeGridEnabled   S7 movingShadeEnabled

    python3 src/RimMandrake/Utils/selftest_directsun_settings_ship_on_decide.py [--root <repo or export>]
Exit 0: the clean copy green and every plant caught. 1: otherwise. 2: COULD NOT LOOK (no dotnet, a copy that does not
build, or a plant's text is gone from the code: read the file and move the plant).
"""
import argparse
import hashlib
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
MOD = "src/RimMandrake/CreatureBehaviors/Source/RM_CreatureBehaviorsMod.cs"
SUN_HEAT = "src/RimMandrake/Utils/selftest_sun_heat.py"
CASE = "C_settings_defaults"
# The folders selftest_sun_heat.py and its C# selftest read: the wrapper and its build helpers (Utils), the csproj's
# compiled sources (CreatureBehaviors, MovingDunes, _Shared), the build's src/Directory.Build.* files, the contracts the
# build helpers import, and the READS of selftest_sun_heat.py.
COPY = ["src/Directory.Build.props", "src/Directory.Build.targets", "src/RimMandrake/contracts", "src/RimMandrake/Utils", "src/RimMandrake/CreatureBehaviors", "src/RimMandrake/EnvironmentalHazards",
        "src/RimMandrake/LongShade", "src/RimMandrake/Stillsand", "src/RimMandrake/MovingDunes",
        "src/RimMandrake/_Shared", "src/RimStarWars/SWBestiary", "src/RimStarWars/StarWarsRaces"]
ROWS = [("S1", "sunHeatEnabled"), ("S2", "sandGlareEnabled"), ("S3", "shadeHopEnabled"),
        ("S4", "parasolShadeEnabled"), ("S5", "shadeTentEnabled"), ("S6", "shadeGridEnabled"),
        ("S7", "movingShadeEnabled")]


class CouldNotLook(Exception):
    pass


def _copy_root(root):
    tag = hashlib.sha1(os.path.realpath(root).encode("utf-8")).hexdigest()[:8]
    return os.path.join(os.path.expanduser("~/.cache/rm-selftest"), "ds_settings_ship_on_" + tag)


def _copy(root, tmp):
    if os.path.isdir(tmp):
        shutil.rmtree(tmp)
    os.makedirs(tmp)
    for rel in COPY:
        src = os.path.join(root, rel)
        if os.path.isfile(src):
            os.makedirs(os.path.dirname(os.path.join(tmp, rel)), exist_ok=True)
            shutil.copy2(src, os.path.join(tmp, rel))
            continue
        if not os.path.isdir(src):
            raise CouldNotLook("%s is not in %s" % (rel, root))
        shutil.copytree(src, os.path.join(tmp, rel), ignore=shutil.ignore_patterns(
            "*.png", "*.jpg", "*.ogg", "*.wav", "*.psd", "Textures", "Sounds", "bin", "obj", "*.pdb", ".git",
            "__pycache__"))


def _run(tmp):
    r = subprocess.run([sys.executable, os.path.join(tmp, SUN_HEAT), "--require", CASE],
                       capture_output=True, text=True, timeout=1500)
    out = (r.stdout or "") + (r.stderr or "")
    if "dotnet.exe not found" in out or "UNMEASURED" in out:
        raise CouldNotLook("selftest_sun_heat.py found no dotnet: " + out.strip().splitlines()[-1][:200])
    if "staged build of" in out and "failed" in out:
        raise CouldNotLook("the copy does not build: " + " | ".join(l for l in out.splitlines() if "error CS" in l)[:400])
    return r.returncode, out


def plant(text, row):
    """Ship `row` off in its field initialiser and its Scribe default."""
    pairs = [("public static bool %s = true;" % row, "public static bool %s = false;" % row),
             ('Scribe_Values.Look(ref %s, "%s", true);' % (row, row), 'Scribe_Values.Look(ref %s, "%s", false);' % (row, row))]
    for old, new in pairs:
        if text.count(old) != 1:
            raise CouldNotLook("plant %s: %r found %d times in %s (read the file and move the plant)"
                               % (row, old, text.count(old), MOD))
        text = text.replace(old, new)
    return text


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", default=REPO, help="the tree to test (default: this repo)")
    a = ap.parse_args(argv)
    fails = []
    tmp = _copy_root(a.root)
    try:
        _copy(a.root, tmp)
        mod_path = os.path.join(tmp, MOD)
        with open(mod_path, encoding="utf-8") as f:
            orig = f.read()
        for _pid, row in ROWS:
            plant(orig, row)   # every plant's text is there before any run
        rc, out = _run(tmp)
        if rc == 0 and ("PASS " + CASE) in out.splitlines():
            print("PASS clean copy: %s PASS, rc 0" % CASE)
        else:
            bad = [l for l in out.splitlines() if l.startswith("FAIL")][:4]
            fails.append("the clean copy is not green (rc %d): %s" % (rc, " | ".join(bad)))
        for pid, row in ROWS:
            with open(mod_path, "w", encoding="utf-8") as f:
                f.write(plant(orig, row))
            try:
                rc, out = _run(tmp)
            finally:
                with open(mod_path, "w", encoding="utf-8") as f:
                    f.write(orig)
            hit = [l for l in out.splitlines() if l.startswith("FAIL " + CASE) and row in l]
            if rc != 0 and hit:
                print("CAUGHT %s (%s ships off): %s" % (pid, row, hit[0][:200]))
            else:
                said = [l for l in out.splitlines() if l.startswith(("PASS " + CASE, "FAIL"))][:3]
                fails.append("plant %s (%s ships off in field and Scribe default) NOT CAUGHT by %s (rc %d): %s"
                             % (pid, row, CASE, rc, " | ".join(said)))
    except CouldNotLook as e:
        print("COULD NOT LOOK " + str(e))
        return 2
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    for f in fails:
        print("FAIL " + f)
    if fails:
        print("%d failure(s)" % len(fails))
        return 1
    print("ALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
