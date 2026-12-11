#!/usr/bin/env python3
"""Regression for blind look LOOK-DirectSun-blind_round-1-ef6539: DirectSun's offline deciders decide their bars.

Two dangers, one per sealed refusal class:

A  wall_clock  13 bars (inv_direct_sun_heat, sun_felt_by_height, inv_wall_lee, solid_things_cast_lee,
               inv_mountain_shade, mountain_long_shadow, inv_shade_takes_light, shade_takes_light, inv_sand_glare,
               sand_glare, one_rule_every_map, switches_off_cleanly, inv_decoy_tarp) are decided offline by
               selftest_sun_heat.py, which exits 1 when any case of CreatureBehaviors/Source/SelfTest/Program.cs fails.
               At fe348b3ba24 one case gated on a Stopwatch ("tree crowns: a 275x275 raster at Greentide density takes
               at most 15 ms"): the judge read 17.14, 17.18, 19.82 and 17.37 ms on a loaded host (load 12 on 18 cores),
               and bundle_0_1_0.md read 15.12..23.13 ms in 7 of 13 runs on SteveDesktop. So each of the 13 rows read red
               on correct code, and its exit code could not tell a heat, lee, mountain, light or glare fault from a busy
               machine. This part fails when any Case in Program.cs passes or fails on a Stopwatch reading (a printed
               reading is fine).
B  decoy       inv_decoy_tarp: "reads as shade to shade seekers, cools no one". At fe348b3ba24 no check decided either
               half: the judge planted `if (true)` over the decoy guard of RM_ShadePerception.PerceivedShadeAt and
               C_settings_defaults still printed PASS. This part is black-box: it copies src/ (no art or binaries) into a
               temp tree, plants each defect in the copy (never in the repo) and runs the copied selftest_direct_sun.py
               (T_DIRECT_SUN) with --root on the copy, --no-mutate and --only decoy (its held-mod checks read the
               control store, which a copy of src/ does not carry). A plant is caught only when the run exits 1 AND
               prints a 'FAIL decoy' line. An unplanted copy must run green.
                 D1  the judge's PF12: PerceivedShadeAt returns the grid shade whatever the decoy row says   seekers blind
                 D2  FalseShadeAt skips the decoys                                                           seekers blind
                 D3  the tarp registers nothing (RegisterDecoy call removed)                                 seekers blind
                 D4  the shade grid's exposure reads PerceivedShadeAt                                         tarp cools
                 D5  the tarp def's fillPercent 0.05 -> 0.9 (over the grid's casting threshold 0.8)           tarp cools
                 D6  the tarp def carries a shade-gear comp (RM_CompProperties_ShadeGear)                    tarp cools

    python3 src/RimMandrake/Utils/selftest_directsun_deciders_decide.py [--only wall_clock|decoy]
Exit 0: no wall-clock gate, every plant caught and the clean copy green. 1: otherwise.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
CB = "src/RimMandrake/CreatureBehaviors/Source/"
PROGRAM = CB + "SelfTest/Program.cs"
DIRECT = "src/RimMandrake/Utils/selftest_direct_sun.py"
TARP = "src/RimMandrake/EnvironmentalHazards/Defs/ThingDefs_Buildings/RM_DecoyShadeTarp.xml"


# ---- A: no case gates on a Stopwatch ---------------------------------------------------------------------------------

def _mask(src):
    """src with every comment and the inside of every string and char literal blanked to spaces, same length, so that
    brackets and identifiers are read only from code ("//" in an XPath string is not a comment; a brace in a message
    is not a block). Handles "..." with escapes, verbatim @"..." with "" escapes, and '...' char literals."""
    out, k, n = list(src), 0, len(src)

    def blank(a, b):
        for j in range(a, b):
            if out[j] != "\n":
                out[j] = " "
    while k < n:
        c = src[k]
        if src.startswith("//", k):
            e = src.find("\n", k)
            e = n if e < 0 else e
            blank(k, e)
            k = e
        elif src.startswith("/*", k):
            e = src.find("*/", k + 2)
            e = n if e < 0 else e + 2
            blank(k, e)
            k = e
        elif c == '"':
            verbatim = k > 0 and src[k - 1] == "@" or k > 1 and src[k - 2:k] in ("@$", "$@")
            j = k + 1
            while j < n:
                if verbatim and src[j] == '"' and j + 1 < n and src[j + 1] == '"':
                    j += 2
                elif not verbatim and src[j] == "\\":
                    j += 2
                elif src[j] == '"':
                    break
                else:
                    j += 1
            blank(k + 1, j)
            k = j + 1
        elif c == "'":
            j = k + 1
            while j < n and src[j] != "'":
                j += 2 if src[j] == "\\" else 1
            blank(k + 1, j)
            k = j + 1
        else:
            k += 1
    return "".join(out)


def _close(s, i, open_ch, close_ch):
    """Index just past the bracket that closes s[i] (s[i] == open_ch) in masked text."""
    depth = 0
    for k in range(i, len(s)):
        if s[k] == open_ch:
            depth += 1
        elif s[k] == close_ch:
            depth -= 1
            if depth == 0:
                return k + 1
    return len(s)


def cases(src):
    """-> [(name, masked body)] for each Case("name", () => { body }) of Program.cs."""
    masked, out = _mask(src), []
    for m in re.finditer(r'\bCase\(\s*"([^"]*)"\s*,\s*\(\)\s*=>\s*\{', masked):
        start = m.end() - 1
        out.append((src[m.start(1):m.end(1)], masked[start:_close(masked, start, "{", "}")]))
    return out


def timed_names(body):
    """Identifiers that carry a Stopwatch reading: assigned from .Elapsed*, transitively."""
    names = set()
    while True:
        grown = False
        for m in re.finditer(r"\b([A-Za-z_]\w*)\s*(?:[+\-*/]?=)(?!=)\s*([^;]+);", body):
            lhs, rhs = m.group(1), m.group(2)
            if lhs in names:
                continue
            if ".Elapsed" in rhs or any(re.search(r"\b%s\b" % re.escape(n), rhs) for n in names):
                names.add(lhs)
                grown = True
        if not grown:
            return names


def wall_clock_gates(src):
    """-> [(case, condition)] where an Assert's condition reads a Stopwatch reading."""
    gates = []
    for name, body in cases(src):
        if "Stopwatch" not in body and ".Elapsed" not in body:
            continue
        names = timed_names(body)
        for m in re.finditer(r"\bAssert\(", body):
            o = m.end() - 1
            args = body[o + 1:_close(body, o, "(", ")") - 1]
            depth, cut = 0, len(args)   # the condition: the first argument at depth 0
            for k, c in enumerate(args):
                if c in "([{":
                    depth += 1
                elif c in ")]}":
                    depth -= 1
                elif c == "," and depth == 0:
                    cut = k
                    break
            cond = args[:cut]
            if ".Elapsed" in cond or any(re.search(r"\b%s\b" % re.escape(n), cond) for n in names):
                gates.append((name, " ".join(cond.split())))
    return gates


def part_wall_clock(root):
    with open(os.path.join(root, PROGRAM), encoding="utf-8") as f:
        src = f.read()
    n = len(cases(src))
    if n < 50:
        return ["wall_clock: COULD NOT LOOK, only %d cases parsed from %s" % (n, PROGRAM)]
    gates = wall_clock_gates(src)
    if gates:
        return ["wall_clock: case %r passes or fails on a Stopwatch reading (Assert(%s)); selftest_sun_heat.py then "
                "reads red on a busy host whatever the mod does" % g for g in gates]
    print("PASS wall_clock: none of %d cases in Program.cs gates on a Stopwatch reading" % n)
    return []


# ---- B: T_DIRECT_SUN decides the decoy tarp ----------------------------------------------------------------------------

PLANTS = [
    ("D1", CB + "RM_FalseShade.cs",
     "if (!RM_CreatureBehaviorsSettings.falseShadeAmbushEnabled && !RM_CreatureBehaviorsSettings.decoyShadeEnabled)",
     "if (true)"),
    ("D2", CB + "RM_FalseShade.cs",
     "for (int i = 0; i < decoys.Count; i++)", "for (int i = 0; i < 0; i++)"),
    ("D3", CB + "RM_FalseShade.cs",
     "parent.Map.GetComponent<RM_MapComponent_FalseShade>()?.RegisterDecoy(parent);", ""),
    ("D4", CB + "RM_MapComponent_ShadeGrid.cs",
     "public float RoofShadeAt(IntVec3 cell)",
     "public float PerceivedHeatShadeAt(IntVec3 cell) { return RM_ShadePerception.PerceivedShadeAt(map, cell); }\n"
     "\t\tpublic float RoofShadeAt(IntVec3 cell)"),
    ("D5", TARP, "<fillPercent>0.05</fillPercent>", "<fillPercent>0.9</fillPercent>"),
    ("D6", TARP, "<compClass>RimMandrake.CreatureBehaviors.RM_CompDecoyShade</compClass>\n      </li>",
     "<compClass>RimMandrake.CreatureBehaviors.RM_CompDecoyShade</compClass>\n      </li>\n"
     "      <li Class=\"RimMandrake.CreatureBehaviors.RM_CompProperties_ShadeGear\"><mode>footprint</mode></li>"),
]


def _copy(root, tmp):
    shutil.copytree(os.path.join(root, "src"), os.path.join(tmp, "src"), ignore=shutil.ignore_patterns(
        "*.dll", "*.png", "*.jpg", "*.ogg", "*.wav", "*.psd", "Textures", "Sounds", "bin", "obj", "Assemblies", "*.pdb",
        ".git"))


def _run_direct(tmp):
    r = subprocess.run([sys.executable, os.path.join(tmp, DIRECT), "--root", tmp, "--no-mutate", "--only", "decoy"],
                       capture_output=True, text=True, timeout=600)
    return r.returncode, r.stdout + r.stderr


def part_decoy(root):
    fails = []
    tmp = tempfile.mkdtemp(prefix="ds_decide_")
    try:
        _copy(root, tmp)
        for pid, rel, old, _new in PLANTS:
            with open(os.path.join(tmp, rel), encoding="utf-8") as f:
                if old not in f.read():
                    fails.append("decoy: COULD NOT LOOK, plant %s: %r not in %s" % (pid, old[:60], rel))
        if fails:
            return fails
        rc, out = _run_direct(tmp)
        if rc != 0:
            tail = [l for l in out.splitlines() if l.startswith(("FAIL", "COULD NOT LOOK"))][:4]
            return ["decoy: the clean copy is not green (rc %d): %s" % (rc, " | ".join(tail))]
        print("PASS decoy: clean copy green (rc 0)")
        for pid, rel, old, new in PLANTS:
            path = os.path.join(tmp, rel)
            with open(path, encoding="utf-8") as f:
                orig = f.read()
            with open(path, "w", encoding="utf-8") as f:
                f.write(orig.replace(old, new, 1))
            try:
                rc, out = _run_direct(tmp)
            finally:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(orig)
            hit = [l for l in out.splitlines() if l.startswith("FAIL decoy")]
            if rc == 1 and hit:
                print("CAUGHT %s (%s): %s" % (pid, rel, hit[0][:160]))
            else:
                fails.append("decoy: plant %s (%s) NOT CAUGHT by T_DIRECT_SUN (rc %d, no 'FAIL decoy' line)" % (pid, rel, rc))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return fails


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--only", choices=["wall_clock", "decoy"])
    ap.add_argument("--root", default=REPO, help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    fails = []
    if a.only in (None, "wall_clock"):
        fails += part_wall_clock(a.root)
    if a.only in (None, "decoy"):
        fails += part_decoy(a.root)
    for f in fails:
        print("FAIL " + f)
    if fails:
        print("%d failure(s)" % len(fails))
        return 1
    print("ALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
