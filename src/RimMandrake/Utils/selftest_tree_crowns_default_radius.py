#!/usr/bin/env python3
"""Regression for blind look LOOK-DirectSun-blind_round-1-9c9562: T_TREE_CROWNS must see the default crown radius.

Danger guarded (inv_tree_crowns): a tree's shade disc has radius 0.8 x drawn size / 2. Every tree that does not carry
its own measured factor (all trees but the six giants) reads that 0.8 from RM_TreeCrown.RadiusFactorDefault
(RM_SunHeatMath.cs), through RM_TreeCrownExtension. At commit e0957f59f11 the judge set RadiusFactorDefault to 0.5f in
the room: selftest_tree_crowns.py read 'ALL PASS' (rc 0) and selftest_sun_heat.py read '71/71 passed', because the
C# disc case computed its expected radius from the same constant and the Python check read only the giants' factors.
With 0.5, every ordinary tree in game shades a disc 5/8 as wide and nothing goes red.

This test is black-box. It copies src/ (no art or binaries) into a temp tree, plants each defect in the copy (never in
the repo) and runs the copied selftest_tree_crowns.py with --root on the copy. A plant passes only when the run exits
non-zero AND prints a 'FAIL default_crown' line. An unplanted copy must run green.
  R1  RadiusFactorDefault 0.8f -> 0.5f (judge's P10b)           every ordinary tree's disc shrinks
  R2  the extension's field initialiser written as 0.5f         a tree with the extension but no override shrinks
  R3  RadiusFactorOf's no-extension fallback written as 0.5f    a tree with no extension shrinks
  R4  RadiusFactorDefault 0.8f -> 0.81f                         a near miss is still a miss

    python3 src/RimMandrake/Utils/selftest_tree_crowns_default_radius.py
Exit 0: every plant caught and the clean copy green. 1: a plant not caught, or the clean copy red.
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
CB = "src/RimMandrake/CreatureBehaviors/Source/"
MATH = CB + "RM_SunHeatMath.cs"
EXT = CB + "RM_TreeCrownExtension.cs"

PLANTS = [
    ("R1 RadiusFactorDefault 0.8f -> 0.5f", MATH,
     "public const float RadiusFactorDefault = 0.8f;", "public const float RadiusFactorDefault = 0.5f;"),
    ("R2 extension field initialiser 0.5f", EXT,
     "public float crownRadiusFactor = RM_TreeCrown.RadiusFactorDefault;", "public float crownRadiusFactor = 0.5f;"),
    ("R3 no-extension fallback 0.5f", EXT,
     "return e != null ? e.crownRadiusFactor : RM_TreeCrown.RadiusFactorDefault;",
     "return e != null ? e.crownRadiusFactor : 0.5f;"),
    ("R4 RadiusFactorDefault 0.8f -> 0.81f", MATH,
     "public const float RadiusFactorDefault = 0.8f;", "public const float RadiusFactorDefault = 0.81f;"),
]


def stage(dst):
    shutil.copytree(os.path.join(REPO, "src"), os.path.join(dst, "src"), ignore=shutil.ignore_patterns(
        "*.dll", "*.png", "*.jpg", "*.ogg", "*.wav", "Textures", "Sounds", "bin", "obj", "Assemblies", "*.pdb", "*.psd",
        "__pycache__"))


def run(dst):
    check = os.path.join(dst, "src", "RimMandrake", "Utils", "selftest_tree_crowns.py")
    r = subprocess.run([sys.executable, "-B", check, "--no-mutate", "--root", dst], capture_output=True, text=True,
                       cwd=os.path.dirname(check))
    named = [l for l in r.stdout.splitlines() if l.startswith("FAIL default_crown")]
    return r.returncode, named, (r.stdout.strip().splitlines() or ["(no output)"])[-1]


def edit(path, old, new):
    with open(path, encoding="utf-8") as f:
        s = f.read()
    if s.count(old) != 1:
        raise SystemExit("COULD NOT LOOK: the plant anchor %r is in %s %d times, want once" % (old, path, s.count(old)))
    with open(path, "w", encoding="utf-8") as f:
        f.write(s.replace(old, new, 1))


def main():
    bad = 0
    with tempfile.TemporaryDirectory(prefix="tc_default_radius_") as tmp:
        base = os.path.join(tmp, "base")
        stage(base)
        rc, named, last = run(base)
        if rc != 0:
            print("FAIL clean copy: selftest_tree_crowns.py exits %d (%s)" % (rc, last))
            bad += 1
        else:
            print("PASS clean copy: selftest_tree_crowns.py exits 0")
        for label, rel, old, new in PLANTS:
            dst = os.path.join(tmp, label.split()[0])
            shutil.copytree(base, dst)
            edit(os.path.join(dst, rel), old, new)
            rc, named, last = run(dst)
            if rc != 0 and named:
                print("PASS %s: caught (%s)" % (label, named[0]))
            else:
                print("FAIL %s: not caught (rc %d, %s)" % (label, rc, named[0] if named else last))
                bad += 1
            shutil.rmtree(dst, ignore_errors=True)
    print("%d of %d failed" % (bad, len(PLANTS) + 1) if bad else "ALL PASS")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
