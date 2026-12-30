#!/usr/bin/env python3
"""Offline check of the sea looks of the globe. Page: design/specs/2026-12-29-world-sea-looks/boundary.md (one function per promise).

Every check runs on the files as they are and then on planted faults (MUTANTS); a fault that no check reports fails the run.
What it cannot see: whether the game compiles the GLSL, and how it looks. prove_world_sea_looks_live.py reads those in a game.

    python3 src/RimMandrake/BiomesShell/selftest_world_sea_looks.py
"""
import hashlib
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "Source")
PART = os.path.join(os.path.dirname(HERE), "TerminalBiomes")
SHADERS = os.path.join(PART, "1.7", "Shaders")
DLL = os.path.join(HERE, "Assemblies", "RimMandrake.Biomes.dll")
LOOKS, MOD, FACE = "RM_WorldSeaLooks.cs", "RM_BiomesMod.cs", "RM_WorldTerrainShader.cs"
MOVING = ("RM_WorldScaldBoil", "RM_WorldScaldSteam", "RM_WorldGreyMilk")


def read(p):
    with open(p, encoding="utf-8-sig") as fh:
        return fh.read().replace("\r\n", "\n")


def load():
    f = {n: read(os.path.join(SRC, n)) for n in (LOOKS, MOD, FACE, "RM_WorldLook.cs")}
    f.update({n: read(os.path.join(SHADERS, n)) for n in os.listdir(SHADERS)})
    f["defs"] = read(os.path.join(PART, "1.7", "Defs", "ShaderDefs", "RM_WorldSeas.xml"))
    f["folders"] = read(os.path.join(PART, "LoadFolders.xml"))
    return f


def programs(f):
    return {d.findtext("defName"): d.find("shaderProgram") for d in ET.fromstring(f["defs"].encode()).findall("ShaderDef")}


def t_looks_ship_off(f):
    reset = f[MOD].split("public static void ResetWorldLook()")[1].split("}")[0]
    bad = []
    for name, want in (("worldScaldBoils", "false"), ("worldGreyMilk", "false"), ("worldSeaFaces", "true")):
        if "public static bool %s = %s;" % (name, want) not in f[MOD]:
            bad.append("%s does not ship %s" % (name, want))
        if "%s = %s;" % (name, want) not in reset:
            bad.append("a reset does not put %s back to %s" % (name, want))
        if 'Scribe_Values.Look(ref %s, "%s", %s);' % (name, name, want) not in f[MOD]:
            bad.append("%s is not saved with the default %s" % (name, want))
    return bad


def t_every_shader_is_there(f):
    bad, defs = [], programs(f)
    for name, prog in defs.items():
        for tag in ("vertexShaderFileName", "fragmentShaderFileName"):
            file = prog.findtext(tag)
            if file and file not in f:
                bad.append("%s names %s, which is not in 1.7/Shaders" % (name, file))
            for inc in re.findall(r'#include "([^"]+)"', f.get(file, "")):
                if inc not in f:
                    bad.append("%s includes %s, which is not there" % (file, inc))
    asked = set(re.findall(r'"(RM_World(?:Sea|Scald|Grey)\w+)"', f[LOOKS] + f[FACE]))
    for name in asked - set(defs):
        bad.append("the C# asks for %s, which has no ShaderDef" % name)
    for name in set(defs) - asked:
        bad.append("the C# never asks for the shader %s" % name)
    return bad


def t_the_clock_reaches_the_shader(f):
    m = re.search(r'ClockId = Shader\.PropertyToID\("(\w+)"\)', f[LOOKS])
    if not m:
        return ["RM_WorldSeaLooks.cs sets no clock"]
    return ["%s does not declare or use %s" % (n, m.group(1)) for n in MOVING
            if "float %s;" % m.group(1) not in f[n + ".frag.glsl"] or "uMaterial.%s" % m.group(1) not in f[n + ".frag.glsl"]]


def t_real_clock(f):
    bad = []
    if "Time.realtimeSinceStartup" not in f[LOOKS] or re.search(r"TicksGame|\bGameSeconds\b", f[LOOKS]):
        bad.append("the clock of the looks is not the real one: they would stand still while the game is paused")
    if not re.search(r"\bm\.SetFloat\(\s*ClockId\s*,\s*now\s*\)\s*;", re.sub(r"//.*", "", f[LOOKS])):
        bad.append("SetClock does not write the current time to the material")
    if "nameof(WorldRenderer.DrawWorldLayers)" not in f[LOOKS] or "RM_WorldSeaLooks.Patch(" not in f["RM_WorldLook.cs"]:
        bad.append("nothing sets the clock in each drawn frame")
    return bad


def t_switches_redraw(f):
    bad = []
    key = re.search(r"static string WorldLookKey\(\) =>(.*?);", f[MOD], re.S).group(1)
    for name in ("worldScaldBoils", "worldGreyMilk", "worldSeaFaces"):
        if not re.search(r"CheckboxLabeled\([^;]*?ref RM_BiomesSettings\.%s,"  % name, f[MOD]):
            bad.append("%s has no switch on the settings page" % name)
        if "RM_BiomesSettings." + name not in key:
            bad.append("the planet does not redraw when %s changes" % name)
    for name, call in (("worldScaldBoils", "RM_WorldSeaLooks.BuildScald"), ("worldGreyMilk", "RM_WorldSeaLooks.BuildGrey")):
        if not re.search(r"if \(RM_BiomesSettings\.%s\) [^\n]*%s\(" % (name, re.escape(call)), f["RM_WorldLook.cs"]):
            bad.append("%s does not decide whether %s runs" % (name, call))
    return bad


def t_noise_has_no_cuts(f):
    """Seen in the game on 2026-12-29: a hash of fractions gave two answers for one place, and the boil was cut in a straight line."""
    s = re.sub(r"//.*", "", f["RM_WorldSeaNoise.glsl"])
    bad = [] if "uvec2(ivec2(floor(" in s.split("vec2 seaHash2(vec2 p)")[1].split("}")[0] else ["seaHash2 does not reckon in whole numbers"]
    if "return seaHash2(p).x;" not in s:
        bad.append("seaHash is not made from seaHash2")
    bad += ["%s has a hash of its own" % n for n in MOVING if re.search(r"fract\([^;]*\b(?:0\.1031|43758)", f[n + ".frag.glsl"])]
    return bad


def t_descending_sea_ramps(f):
    bad = []
    for name in (MOVING[0], MOVING[2]):
        shader = re.sub(r"//.*", "", f[name + ".frag.glsl"])
        for lo, hi in re.findall(r"smoothstep\(\s*([0-9.]+)\s*,\s*([0-9.]+)\s*,", shader):
            if float(lo) >= float(hi):
                bad.append("%s has undefined smoothstep edges %s, %s" % (name, lo, hi))
    return bad


def t_sea_face_has_no_depth(f):
    s = re.sub(r"//.*", "", f["RM_WorldSeaFace.frag.glsl"])
    bad = ["RM_WorldSeaFace still reads the depth (%s)" % w for w in ("vUv", "elev", "SeaDepth") if w in s]
    prog = programs(f)["RM_WorldSeaFace"]
    if (prog.findtext("stencilRef"), prog.findtext("stencilPassOp"), prog.findtext("stencilWriteMask")) != ("1", "Replace", "1"):
        bad.append("RM_WorldSeaFace does not write WorldOcean's stencil: a river would be drawn over a sea")
    return bad


def t_old_game_loads_nothing_of_this(f):
    v = {e.tag: [li.text for li in e] for e in ET.fromstring(f["folders"].encode())}
    return [] if v == {"v1.6": ["/"], "v1.7": ["/", "1.7"]} else ["LoadFolders.xml gives %s" % v]


def t_dll_built_from_source():
    rows = [l.split() for l in read(DLL + ".srchash").splitlines() if l.strip()]
    with open(DLL, "rb") as fh:
        if [r[2] for r in rows if r[:2] == ["#", "dll:"]] != [hashlib.sha256(fh.read()).hexdigest()]:
            return ["the committed DLL is not the one its .srchash stamped"]
    have = {os.path.basename(r[1]): r[0] for r in rows if r[0] != "#"}
    bad = []
    for n in (LOOKS, MOD, FACE, "RM_WorldLook.cs"):
        with open(os.path.join(SRC, n), "rb") as fh:
            if have.get(n) != hashlib.sha256(fh.read()).hexdigest():
                bad.append("the DLL was not built from this %s: run winbuild.py" % n)
    return bad


MUTANTS = (  # (the check that must go red, file, old, new)
    (t_looks_ship_off, MOD, "public static bool worldScaldBoils = false;", "public static bool worldScaldBoils = true;"),
    (t_looks_ship_off, MOD, 'Scribe_Values.Look(ref worldGreyMilk, "worldGreyMilk", false);', ""),
    (t_every_shader_is_there, "defs", "RM_WorldGreyMilk.frag.glsl", "RM_WorldGreyMilks.frag.glsl"),
    (t_every_shader_is_there, "RM_WorldScaldBoil.frag.glsl", '#include "RM_WorldSeaNoise.glsl"', '#include "RM_WorldNoise.glsl"'),
    (t_every_shader_is_there, LOOKS, '"RM_WorldScaldSteam"', '"RM_WorldScaldStem"'),
    (t_the_clock_reaches_the_shader, "RM_WorldScaldSteam.frag.glsl", "float _RMTime;", "float _RMSeconds;"),
    (t_real_clock, LOOKS, "m.SetFloat(ClockId, now);", ""),
    (t_real_clock, LOOKS, "Time.realtimeSinceStartup", "Find.TickManager.TicksGame / 60f"),
    (t_switches_redraw, MOD, '+ "/" + RM_BiomesSettings.worldSeaFaces', ""),
    (t_switches_redraw, "RM_WorldLook.cs", "if (RM_BiomesSettings.worldGreyMilk) ", ""),
    (t_sea_face_has_no_depth, "RM_WorldSeaFace.frag.glsl", "    fin.a = 1.0;", "    fin *= vUv.y;\n    fin.a = 1.0;"),
    (t_sea_face_has_no_depth, "defs", "<stencilRef>1</stencilRef>", ""),
    (t_noise_has_no_cuts, "RM_WorldSeaNoise.glsl", "uvec2 v = uvec2(ivec2(floor(p * 256.0 + 0.5)));", "vec3 p3 = fract(vec3(p.xyx) * 0.1031);"),
    (t_old_game_loads_nothing_of_this, "folders", "<li>1.7</li>", ""),
)


def main():
    f = load()
    checks = (t_looks_ship_off, t_every_shader_is_there, t_the_clock_reaches_the_shader, t_real_clock, t_switches_redraw,
              t_sea_face_has_no_depth, t_noise_has_no_cuts, t_old_game_loads_nothing_of_this, t_descending_sea_ramps)
    bad = [(c.__name__, w) for c in checks for w in c(f)] + [("t_dll_built_from_source", w) for w in t_dll_built_from_source()]
    if not bad:
        for check, name, old, new in MUTANTS:
            if old not in f[name]:
                bad.append(("mutants", "%s: %r is not in the file: update the fault" % (name, old)))
            elif not check(dict(f, **{name: f[name].replace(old, new)})):
                bad.append(("mutants", "%s stays green with a fault in %s (%r)" % (check.__name__, name, old)))
    for n, w in bad:
        print("FAIL %s: %s" % (n, w))
    print("RESULT: %s (%d checks, %d planted faults)" % ("FAIL" if bad else "PASS", len(checks) + 1, len(MUTANTS)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
