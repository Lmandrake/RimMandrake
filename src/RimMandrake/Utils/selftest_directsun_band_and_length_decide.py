#!/usr/bin/env python3
"""Regression for blind look LOOK-DirectSun-blind_round-1-63b88a: the mountain's band and the shadow length are decided.

Two dangers, one per sealed refusal:

A  massif     mountain_long_shadow: "longer behind a great massif than behind a lone ridge". At eb0ae156b9 the shipped
              band kernel (RM_MountainShade, slope 3, peak 12, height growing linearly with depth) gave a massif and a
              lone ridge the same band at suns where the ridge throws one. The judge's probe on the shipped kernel (sun
              +x, massif 30 wide, band cells massif/ridge): ridge 3 wide E66 1/1 and E68 1/1; ridge 5 wide E62 2/2 and
              E70 1/1; ridge 8 wide E55 4/4 and E60 3/3. C_mountain_fake_map passed it, because it sampled only E
              {3, 10, 20, 30, 45, 60, 70, 75, 85} and took its strict region from atan(DefaultSlope), the constant
              under test. The judge planted DefaultSlope = 1 and the E-sweep still passed it: massif 1 cell and ridge 1
              cell at E 45 and E 60. Only an unrelated roof-strip assertion went red.
              This part runs the SHIPPED kernel through a probe case of its own, added to a temp copy of Program.cs.
              The probe checks every integer E from 1 to 89 and ridges 3..8 cells wide against massifs 30 and 40
              cells wide, at the shipped defaults: wherever the ridge throws any band, the massif throws more cells.
              The probe reads the defaults by reflection, so the same probe compiles before and after the defaults
              were renamed. The same copy then plants two defaults that make a massif tie a ridge (peak 4; the
              flank 4x steeper). The shipped C_mountain_fake_map must go red on each with a massif-vs-ridge FAIL,
              not through another assertion.
B  length     one_rule_every_map: "no weather, smoke or biome makes a shadow longer or shorter". At eb0ae156b9,
              C_no_condition_lengthens linted only writes to sunLengthPerHeight. The judge's PF13 put a rain
              multiplier on the length-per-height argument of the ShadowLength call at RM_MapComponent_ShadeGrid.cs
              and selftest_sun_heat.py still printed 71/71 passed. This part plants a rain or haze factor at each
              way a shipped shadow's length is fed: L1..L3 are the three ShadowLength calls (thing lee, the sliced
              recompute's thing lee, the shade gear's lee); L4 is the mountain band's CastBand; L5 is the crown's
              cot; L6 is the moving shade layer; L7 is the gear lee's one-cell floor; L8 is CastInto's length
              argument. C_no_condition_lengthens must go red on each.

Each plant goes into a temp copy of src/ (no art or binaries), never into the repo. The copy sits at a fixed path per
repo, so the staged C# build is reused between runs. A plant is caught only when selftest_sun_heat.py exits non-zero
AND prints a 'FAIL <case>' line for the case that owns it. The clean copy must run green (rc 0, every case PASS),
including the probe.

    python3 src/RimMandrake/Utils/selftest_directsun_band_and_length_decide.py [--only massif|length]
Exit 0: probe green, every plant caught, clean copy green. 1: otherwise. 2: COULD NOT LOOK (no dotnet, or a plant's
text is gone from the code: read the file and move the plant).
"""
import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
CB = "src/RimMandrake/CreatureBehaviors/Source/"
PROGRAM = CB + "SelfTest/Program.cs"
GRID = CB + "RM_MapComponent_ShadeGrid.cs"
MOVING = CB + "RM_MovingShadeLayer.cs"
MOUNTAIN = CB + "RM_MountainShadeMath.cs"
SUN_HEAT = "src/RimMandrake/Utils/selftest_sun_heat.py"
PROBE_NAME = "REGRESSION massif over ridge at every E (LOOK-DirectSun-blind_round-1-63b88a)"
ANCHOR = 'Case("C_band_rebuild_equal", () =>'

# The probe: the shipped kernel at the shipped defaults, a strip map (the mass fills every row, so its depth runs
# along x only), sun +x. Reads the defaults by reflection: DefaultSlope (eb0ae156b9) or DefaultSteepness (the fix).
PROBE = r'''Case("%s", () =>
            {
                Type ms = typeof(RM_MountainShade);
                System.Reflection.FieldInfo fs = ms.GetField("DefaultSteepness") ?? ms.GetField("DefaultSlope");
                System.Reflection.FieldInfo fp = ms.GetField("DefaultPeak");
                Assert(fs != null && fp != null, "COULD NOT LOOK: no default steepness/slope or peak on RM_MountainShade");
                float steep = (float)fs.GetValue(null), peak = (float)fp.GetValue(null);
                const int W = 1600, H = 3, X0 = 20;
                Func<int, float, int> run = (wide, e) =>
                {
                    bool[] m = new bool[W * H];
                    for (int z = 0; z < H; z++) for (int x = X0; x < X0 + wide; x++) m[z * W + x] = true;
                    var hts = new float[W * H]; var b = new float[W * H];
                    RM_MountainShade.Heights(m, W, H, steep, peak, hts);
                    RM_MountainShade.CastBand(hts, m, W, H, 1f, 0f, RM_SunHeatMath.ShadowLengthPerHeight(e), 0.6f, b);
                    int len = RM_MountainShade.RunLength(b, W, H, X0 + wide - 1, 1, 1, 0);
                    Assert(X0 + wide - 1 + len < W - 1, "COULD NOT LOOK: the band of a " + wide + "-wide mass reaches the probe map's edge at E " + e);
                    return len;
                };
                var ties = new List<string>();
                int seen = 0;
                for (int ei = 1; ei <= 89; ei++)
                {
                    foreach (int massif in new[] { 30, 40 })
                    {
                        int mb = run(massif, ei);
                        for (int wide = 3; wide <= 8; wide++)
                        {
                            int rb = run(wide, ei);
                            if (rb > 0) { seen++; if (!(mb > rb)) ties.Add("E" + ei + " massif " + massif + "=" + mb + " ridge " + wide + "=" + rb); }
                        }
                    }
                }
                Console.WriteLine("  PROBE massif over ridge: " + seen + " (E, massif, ridge) rows where the ridge throws a band; " + ties.Count + " not longer");
                Assert(seen > 100, "COULD NOT LOOK: only " + seen + " rows where a ridge throws a band");
                Assert(ties.Count == 0, "the massif's band is not longer than a lone ridge's at " + ties.Count + " rows: " + string.Join("; ", ties.GetRange(0, Math.Min(8, ties.Count))));
            });

            ''' % PROBE_NAME

# (id, case that must go red, file, regex, replacement). Regexes, so each plant reads the same before and after the fix.
RAIN = "(map.weatherManager.RainRate > 0f ? 1.5f : 1f)"
MASSIF_PLANTS = [
    ("M1_peak_4", "C_mountain_fake_map", MOUNTAIN,
     r"(public const float DefaultPeak = )[0-9.]+f;", r"\g<1>4f;"),
    ("M2_flank_x4", "C_mountain_fake_map", MOUNTAIN,
     r"(public const float Default(?:Slope|Steepness) = )([0-9.]+)f;", None),  # value x4, computed below
]
LENGTH_PLANTS = [
    ("L1_thing_lee", "C_no_condition_lengthens", GRID,
     r"(float len = RM_SunHeatMath\.ShadowLength\(h, )sunLengthPerHeight(, MaxCastCells\);\s*RM_SunHeatMath\.CastInto\(workCastShade)",
     r"\g<1>sunLengthPerHeight * " + RAIN + r"\g<2>"),
    ("L2_sliced_lee", "C_no_condition_lengthens", GRID,
     r"(float len = RM_SunHeatMath\.ShadowLength\(h, )sunLengthPerHeight(, MaxCastCells\);\s*RM_SunHeatMath\.CastInto\(castShade)",
     r"\g<1>sunLengthPerHeight * " + RAIN + r"\g<2>"),
    ("L3_gear_lee", "C_no_condition_lengthens", GRID,
     r"(len = RM_SunHeatMath\.ShadowLength\(p\.leeHeight, )sunLengthPerHeight",
     r"\g<1>sunLengthPerHeight * " + RAIN),
    ("L4_mountain_band", "C_no_condition_lengthens", GRID,
     r"(sunShadowDir\.x, sunShadowDir\.y, )sunLengthPerHeight(, ShadowTipShade, mountainBand\))",
     r"\g<1>sunLengthPerHeight * " + RAIN + r"\g<2>"),
    ("L5_crown_cot", "C_no_condition_lengthens", GRID,
     r"(float cot = directional \? )sunLengthPerHeight( : 0f;\s*RM_SunHeatMath\.CastCrown\(canopyShade)",
     r"\g<1>sunLengthPerHeight * " + RAIN + r"\g<2>"),
    ("L6_moving_shade", "C_no_condition_lengthens", MOVING,
     r"(RM_SunHeatMath\.ShadowLength\(info\.height, )sunLengthPerHeight",
     r"\g<1>sunLengthPerHeight * 1.5f"),
    ("L7_gear_floor", "C_no_condition_lengthens", GRID,
     r"len = Mathf\.Max\(len, 1f\);", r"len = Mathf.Max(len, 1f) * " + RAIN + ";"),
    ("L8_castinto_len", "C_no_condition_lengthens", GRID,
     r"(RM_SunHeatMath\.CastInto\(gearLeeShade, width, height, c\.x, c\.z, dx, dz, )len(, ShadowTipShade, depth\);)",
     r"\g<1>len * " + RAIN + r"\g<2>"),
]


class CouldNotLook(Exception):
    pass


def _copy_root(root):
    tag = hashlib.sha1(os.path.realpath(root).encode("utf-8")).hexdigest()[:8]
    return os.path.join(os.path.expanduser("~/.cache/rm-selftest"), "ds_band_length_" + tag)


def _copy(root, tmp):
    if os.path.isdir(tmp):
        shutil.rmtree(tmp)
    os.makedirs(tmp)
    # Art and build output stay behind; the shipped DLLs come along: a case of Program.cs loads
    # CreatureBehaviors/Assemblies/RimMandrake.CreatureBehaviors.dll ("wind lock ... (shipped DLL)").
    shutil.copytree(os.path.join(root, "src"), os.path.join(tmp, "src"), ignore=shutil.ignore_patterns(
        "*.png", "*.jpg", "*.ogg", "*.wav", "*.psd", "Textures", "Sounds", "bin", "obj", "*.pdb", ".git", "__pycache__"))


def _read(tmp, rel):
    with open(os.path.join(tmp, rel), encoding="utf-8") as f:
        return f.read()


def _write(tmp, rel, text):
    with open(os.path.join(tmp, rel), "w", encoding="utf-8") as f:
        f.write(text)


def _run(tmp):
    r = subprocess.run([sys.executable, os.path.join(tmp, SUN_HEAT)], capture_output=True, text=True, timeout=1500)
    out = (r.stdout or "") + (r.stderr or "")
    if "dotnet.exe not found" in out or "UNMEASURED" in out:
        raise CouldNotLook("selftest_sun_heat.py found no dotnet: " + out.strip().splitlines()[-1][:200])
    if "staged build of" in out and "failed" in out:
        return r.returncode, out, True
    return r.returncode, out, False


def _apply(text, pid, regex, repl):
    m = re.search(regex, text)
    if not m:
        raise CouldNotLook("plant %s: /%s/ not in the code (read the file and move the plant)" % (pid, regex[:70]))
    if repl is None:  # M2: the flank default x4
        return text[:m.start()] + m.group(1) + ("%gf;" % (float(m.group(2)) * 4)) + text[m.end():]
    return text[:m.start()] + m.expand(repl) + text[m.end():]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--only", choices=["massif", "length"])
    ap.add_argument("--root", default=REPO, help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    fails = []
    tmp = _copy_root(a.root)
    try:
        _copy(a.root, tmp)
        prog = _read(tmp, PROGRAM)
        if ANCHOR not in prog:
            raise CouldNotLook("the probe's anchor %r is not in %s" % (ANCHOR, PROGRAM))
        _write(tmp, PROGRAM, prog.replace(ANCHOR, PROBE + ANCHOR, 1))
        rc, out, build_failed = _run(tmp)
        if build_failed:
            raise CouldNotLook("the clean copy with the probe does not build: " + " | ".join(
                l for l in out.splitlines() if "error CS" in l)[:400])
        if a.only in (None, "massif"):
            line = [l for l in out.splitlines() if "PROBE massif over ridge" in l]
            print(line[0].strip() if line else "  (no probe reading)")
            if ("PASS " + PROBE_NAME) in out.splitlines():
                print("PASS massif: the shipped kernel's massif out-throws every lone ridge 3..8 wide at every E")
            else:
                why = [l for l in out.splitlines() if l.startswith("FAIL " + PROBE_NAME)]
                fails.append("massif: " + (why[0][len("FAIL "):][:600] if why else "the probe did not PASS (rc %d)" % rc))
        bad = [line for line in out.splitlines() if line.startswith("FAIL ")]
        if rc != 0 or bad or fails:
            detail = " | ".join(bad[:4] or fails) or out.strip()[-600:]
            print("FAIL clean copy (rc %d): %s" % (rc, detail[:600]))
            return 1
        print("PASS clean copy: every shipped case PASS")
        plants = (MASSIF_PLANTS if a.only in (None, "massif") else []) + \
                 (LENGTH_PLANTS if a.only in (None, "length") else [])
        for pid, case, rel, regex, repl in plants:
            orig = _read(tmp, rel)
            _write(tmp, rel, _apply(orig, pid, regex, repl))
            try:
                rc, out, build_failed = _run(tmp)
            finally:
                _write(tmp, rel, orig)
            if build_failed:
                fails.append("plant %s does not build (move the plant): %s" % (pid, " | ".join(
                    l for l in out.splitlines() if "error CS" in l)[:300]))
                continue
            hit = [l for l in out.splitlines() if l.startswith("FAIL " + case)]
            if case == "C_mountain_fake_map":
                hit = [l for l in hit if "ridge" in l]
            if rc != 0 and hit:
                print("CAUGHT %s (%s): %s" % (pid, rel, hit[0][:200]))
            else:
                fails.append("plant %s (%s) NOT CAUGHT by %s (rc %d%s)" % (
                    pid, rel, case, rc, "" if rc == 0 else "; red only on: " + " | ".join(
                        l for l in out.splitlines() if l.startswith("FAIL"))[:200]))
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
