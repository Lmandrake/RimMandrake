#!/usr/bin/env python3
"""Offline check of the living effects of the world map. Page: design/specs/2026-12-30-world-map-effects/boundary.md.

Every check runs on the files as they are and then on planted faults (MUTANTS); a fault that no check reports fails the run.
What it cannot see: whether the game compiles the GLSL, and how it looks. prove_world_effects_live.py reads those in a game.

    python3 src/RimMandrake/BiomesShell/selftest_world_effects.py
"""
import hashlib
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "Source")
V17 = os.path.join(os.path.dirname(HERE), "TerminalBiomes", "1.7")
DLL = os.path.join(HERE, "Assemblies", "RimMandrake.Biomes.dll")
CODE, MOD, LOOK, SEA = "RM_WorldEffects.cs", "RM_BiomesMod.cs", "RM_WorldLook.cs", "RM_WorldSeaLooks.cs"
MARKS = 3546      # the paper of the chart look; the marks of settlements are drawn at 3550 and the names at 3610


def read(p):
    with open(p, encoding="utf-8-sig") as fh:
        return fh.read().replace("\r\n", "\n")


def load():
    f = {n: read(os.path.join(SRC, n)) for n in (CODE, MOD, LOOK, SEA)}
    shaders = os.path.join(V17, "Shaders")
    f.update({n: read(os.path.join(shaders, n)) for n in os.listdir(shaders)})
    f["rows"] = read(os.path.join(V17, "Defs", "WorldEffects", "RM_WorldEffects.xml"))
    f["defs"] = read(os.path.join(V17, "Defs", "ShaderDefs", "RM_WorldFx.xml"))
    return f


def rows(f):
    return ET.fromstring(f["rows"].encode()).findall("RimMandrake.Biomes.RM_WorldEffectDef")


def programs(f):
    return {d.findtext("defName"): d.find("shaderProgram") for d in ET.fromstring(f["defs"].encode()).findall("ShaderDef")}


def shaders(f):
    """The fragment shader of each row without its comments: {defName: text}."""
    p = programs(f)
    return {r.findtext("defName"): re.sub(r"//.*", "", f.get(p[r.findtext("shader")].findtext("fragmentShaderFileName"), ""))
            for r in rows(f) if r.findtext("shader") in p}


def t_every_row_is_whole(f):
    bad, p, all_rows = [], programs(f), rows(f)
    for r in all_rows:
        name = r.findtext("defName")
        for part in ("label", "description", "shader", "order", "shape"):
            if not (r.findtext(part) or "").strip():
                bad.append("%s has no %s" % (name, part))
        if r.findtext("shader") not in p:
            bad.append("%s names the shader %s, which has no ShaderDef" % (name, r.findtext("shader")))
        if r.findtext("shape") != "Towns" and not r.findall("biomes/li"):
            bad.append("%s lies on no biome" % name)
        if r.findtext("shape") == "Stream" and not (r.findall("goals/li") and int(r.findtext("longest") or 0) > 0):
            bad.append("the stream %s has no goal" % name)
    if len({r.findtext("order") for r in all_rows}) != len(all_rows):
        bad.append("two rows share a place in the order")
    for name, prog in p.items():
        for tag in ("vertexShaderFileName", "fragmentShaderFileName"):
            todo = [prog.findtext(tag)]
            while todo:
                file = todo.pop()
                if file not in f:
                    bad.append("%s needs %s, which is not in 1.7/Shaders" % (name, file))
                    continue
                todo += re.findall(r'#include "([^"]+)"', f[file])
    return bad


def t_ships_on_and_switches(f):
    code, reset = re.sub(r"//.*", "", f[CODE]), f[MOD].split("public static void ResetWorldLook()")[1].split("}")[0]
    bad = ["%s does not ship on" % r.findtext("defName") for r in rows(f) if r.findtext("onByDefault") == "false"]
    if "public bool onByDefault = true;" not in code:
        bad.append("a row is not on by default")
    if "RM_WorldEffects.SettingsRows(list);" not in f[MOD] or not re.search(r"foreach \(RM_WorldEffectDef d in all\)[^}]*CheckboxLabeled\(", code):
        bad.append("the settings page does not draw a switch for each row")
    if 'Scribe_Collections.Look(ref worldEffects, "worldEffects"' not in f[MOD] or 'Scribe_Values.Look(ref worldEffectStrength, "worldEffectStrength", 1f);' not in f[MOD]:
        bad.append("the switches or the strength are not saved")
    if "worldEffects.Clear();" not in reset or "worldEffectStrength = 1f;" not in reset:
        bad.append("a reset does not put the effects back")
    if not re.search(r"if \(only != null \? e\.Key\.defName != only : !On\(e\.Key\)\) continue;", code):
        bad.append("the switch does not decide what is drawn")
    if "RM_WorldEffects.Build(layer);" not in f[LOOK] or "RM_WorldEffects.Patch(harmony);" not in f[LOOK]:
        bad.append("the effects are not built with the surface, or never drawn")
    return bad


def t_the_clock_and_strength_reach_each_shader(f):
    shared, code = f["RM_WorldFx.glsl"], re.sub(r"//.*", "", f[CODE])
    bad = ["RM_WorldFx.glsl does not declare %s" % u for u in ("float _RMTime;", "float _Strength;") if u not in shared]
    if "uMaterial._Strength" not in shared.split("void fxOut(")[1].split("}")[0]:
        bad.append("fxOut does not hold the strength")
    if "SetFloat(ClockId, now)" not in code or "RM_WorldSeaLooks.Now" not in code or "Time.realtimeSinceStartup" not in f[SEA].split("float Now =>")[1].split(";")[0]:
        bad.append("the effects do not run on the real clock: they would stand still while the game is paused")
    if not re.search(r"SetFloat\(StrengthId, e\.Key\.strength \* RM_BiomesSettings\.worldEffectStrength\)", code):
        bad.append("the strength of the row and of all do not reach the shader")
    for name, s in shaders(f).items():
        body = s.split("void main()")[1]
        if name != "RM_FxGlint" and "uMaterial._RMTime" not in body:      # the glints move with the globe, not with the clock
            bad.append("%s does not read the clock" % name)
        if "fxOut(" not in body or re.search(r"outColor = (?!vec4\(0\.0\))", body):
            bad.append("%s does not give out its light through fxOut" % name)
    return bad


def t_marks_and_names_stay_on_top(f):
    bad = ["%s is drawn at %s, over the marks" % (r.findtext("defName"), r.findtext("queue")) for r in rows(f) if not 3500 < int(r.findtext("queue") or 0) < MARKS]
    return bad + ["%s writes depth" % n for n, p in programs(f).items() if p.findtext("depthWrite") != "false"]


def t_no_undefined_ramps(f):
    bad = []
    for name in [n for n in f if n.startswith("RM_WorldFx")]:
        for lo, hi in re.findall(r"smoothstep\(\s*(-?[0-9.]+)\s*,\s*(-?[0-9.]+)\s*,", re.sub(r"//.*", "", f[name])):
            if float(lo) >= float(hi):
                bad.append("%s has undefined smoothstep edges %s, %s" % (name, lo, hi))
    return bad


def t_night_only(f):
    s = shaders(f)
    return ["%s shines by day" % n for n in ("RM_FxAurora", "RM_FxGlow", "RM_FxTowns") if "fxNight()" not in s.get(n, "")]


def t_dll_built_from_source():
    rows_ = [l.split() for l in read(DLL + ".srchash").splitlines() if l.strip()]
    with open(DLL, "rb") as fh:
        if [r[2] for r in rows_ if r[:2] == ["#", "dll:"]] != [hashlib.sha256(fh.read()).hexdigest()]:
            return ["the committed DLL is not the one its .srchash stamped"]
    have = {os.path.basename(r[1]): r[0] for r in rows_ if r[0] != "#"}
    bad = []
    for n in (CODE, MOD, LOOK, SEA):
        with open(os.path.join(SRC, n), "rb") as fh:
            if have.get(n) != hashlib.sha256(fh.read()).hexdigest():
                bad.append("the DLL was not built from this %s: run winbuild.py" % n)
    return bad


MUTANTS = (  # (the check that must go red, file, old, new)
    (t_every_row_is_whole, "rows", "<shader>RM_WorldFxLava</shader>", "<shader>RM_WorldFxLawa</shader>"),
    (t_every_row_is_whole, "rows", "<goals><li>RM_Abyss</li></goals>", ""),
    (t_every_row_is_whole, "rows", "<order>2</order>", "<order>1</order>"),
    (t_every_row_is_whole, "RM_WorldFx.glsl", '#include "RM_WorldSeaNoise.glsl"', '#include "RM_WorldNoise.glsl"'),
    (t_ships_on_and_switches, "rows", "<order>4</order>", "<order>4</order><onByDefault>false</onByDefault>"),
    (t_ships_on_and_switches, MOD, "worldEffects.Clear();", ""),
    (t_ships_on_and_switches, MOD, "RM_WorldEffects.SettingsRows(list);", ""),
    (t_ships_on_and_switches, CODE, ": !On(e.Key)) continue;", ": false) continue;"),
    (t_ships_on_and_switches, LOOK, "RM_WorldEffects.Build(layer);", ""),
    (t_the_clock_and_strength_reach_each_shader, CODE, "e.Key.strength * RM_BiomesSettings.worldEffectStrength", "1f"),
    (t_the_clock_and_strength_reach_each_shader, SEA, "Time.realtimeSinceStartup", "Find.TickManager.TicksGame / 60f"),
    (t_the_clock_and_strength_reach_each_shader, "RM_WorldFxFire.frag.glsl", "uMaterial._RMTime", "1.0"),
    (t_the_clock_and_strength_reach_each_shader, "RM_WorldFxAsh.frag.glsl", "fxOut(", "outColor = vec4("),
    (t_marks_and_names_stay_on_top, "rows", "<queue>3545</queue>", "<queue>3551</queue>"),
    (t_marks_and_names_stay_on_top, "defs", "<depthWrite>false</depthWrite>", ""),
    (t_no_undefined_ramps, "RM_WorldFxSand.frag.glsl", "smoothstep(0.35, 0.80, vPlace.z)", "smoothstep(0.80, 0.35, vPlace.z)"),
    (t_night_only, "RM_WorldFxTowns.frag.glsl", "fxNight()", "1.0"),
)


def main():
    f = load()
    checks = (t_every_row_is_whole, t_ships_on_and_switches, t_the_clock_and_strength_reach_each_shader, t_marks_and_names_stay_on_top,
              t_no_undefined_ramps, t_night_only)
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
