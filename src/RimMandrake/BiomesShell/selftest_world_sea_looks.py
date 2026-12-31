#!/usr/bin/env python3
"""Offline check of the sea looks of the globe. Page: design/specs/2026-12-29-world-sea-looks/boundary.md (one function per promise).

Every check runs on the files as they are and then on planted faults (MUTANTS); a fault that no check reports fails the run.
What it cannot see: whether the game compiles the GLSL, and how it looks. prove_world_sea_looks_live.py reads those in a game.

    python3 src/RimMandrake/BiomesShell/selftest_world_sea_looks.py
"""
import colorsys
import hashlib
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
SRC = os.path.join(HERE, "Source")
PART = os.path.join(os.path.dirname(HERE), "TerminalBiomes")
SHADERS = os.path.join(PART, "1.7", "Shaders")
METHOD = os.path.join(ROOT, "design", "specs", "2026-12-29-world-sea-looks", "method")
DLL = os.path.join(HERE, "Assemblies", "RimMandrake.Biomes.dll")
LOOKS, MOD, FACE = "RM_WorldSeaLooks.cs", "RM_BiomesMod.cs", "RM_WorldTerrainShader.cs"
MOVING = ("RM_WorldScaldBoil", "RM_WorldScaldSteam", "RM_WorldGreyMilk", "RM_WorldTwilightPanes", "RM_WorldLookSea")
PICTURES = os.path.join(PART, "Textures", "World", "RM_SeaBeds")


def read(p):
    with open(p, encoding="utf-8-sig") as fh:
        return fh.read().replace("\r\n", "\n")


def load():
    f = {n: read(os.path.join(SRC, n)) for n in (LOOKS, MOD, FACE, "RM_WorldLook.cs", "RM_WorldLooks.cs")}
    f.update({n: read(os.path.join(SHADERS, n)) for n in os.listdir(SHADERS)})
    f["pictures"] = " ".join(sorted(in_git_or_disk(PICTURES)))
    f["defs"] = read(os.path.join(PART, "1.7", "Defs", "ShaderDefs", "RM_WorldSeas.xml"))
    f["folders"] = read(os.path.join(PART, "LoadFolders.xml"))
    f["prev.py"] = read(os.path.join(METHOD, "prev.py"))
    return f


def in_git_or_disk(folder):
    """The files of a folder. A slim clone has no pictures on its disk, so the index of git is asked too."""
    r = subprocess.run(["git", "-C", HERE, "ls-files", "--", folder], capture_output=True, text=True, timeout=60)   # hang guard: a local index read
    return {os.path.basename(p) for p in r.stdout.split()} | set(os.listdir(folder) if os.path.isdir(folder) else ())


def programs(f):
    return {d.findtext("defName"): d.find("shaderProgram") for d in ET.fromstring(f["defs"].encode()).findall("ShaderDef")}


def t_shipped_switches(f):
    reset = f[MOD].split("public static void ResetWorldLook()")[1].split("}")[0]
    bad = []
    for name, want in (("worldScaldBoils", "true"), ("worldGreyMilk", "true"), ("worldSeaFaces", "true"), ("worldTwilightGlass", "true")):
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
    asked = set(re.findall(r'"(RM_World(?:Sea|Scald|Grey|Twilight)\w+)"', f[LOOKS] + f[FACE]))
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
    if not re.search(r"\bm\.mat\.SetFloat\(\s*ClockId\s*,\s*now\s*\)\s*;", re.sub(r"//.*", "", f[LOOKS])):
        bad.append("DrawPrefix does not write the current time to the material")
    if "lookSea.SetFloat(ClockId, now);" not in f[LOOKS] or "RM_WorldSeaLooks.lookSea = m;" not in f["RM_WorldLooks.cs"]:
        bad.append("the surf of a chosen look has no clock: it stands still beside the boiling water")
    if "nameof(WorldRenderer.DrawWorldLayers)" not in f[LOOKS] or "RM_WorldSeaLooks.Patch(" not in f["RM_WorldLook.cs"]:
        bad.append("nothing sets the clock in each drawn frame")
    return bad


def t_switches_redraw(f):
    bad = []
    key = re.search(r"static string WorldLookKey\(\) =>(.*?);", f[MOD], re.S).group(1)
    for name in ("worldScaldBoils", "worldGreyMilk", "worldSeaFaces", "worldTwilightGlass"):
        if not re.search(r"CheckboxLabeled\([^;]*?ref RM_BiomesSettings\.%s,"  % name, f[MOD]):
            bad.append("%s has no switch on the settings page" % name)
        if "RM_BiomesSettings." + name not in key:
            bad.append("the planet does not redraw when %s changes" % name)
    for name, call in (("worldScaldBoils", "RM_WorldSeaLooks.BuildScald"), ("worldGreyMilk", "RM_WorldSeaLooks.BuildGrey")):
        if not re.search(r"if \(RM_BiomesSettings\.%s\) [^\n]*%s\(" % (name, re.escape(call)), f["RM_WorldLook.cs"]):
            bad.append("%s does not decide whether %s runs" % (name, call))
    if not re.search(r"\n\s*if \(RM_BiomesSettings\.worldTwilightGlass\) [^\n]*RM_WorldLooks\.CanDraw \? RM_WorldSeaLooks\.BuildTwilight\(", f["RM_WorldLook.cs"]):
        bad.append("the glass of the Twilight Sea is not drawn in every look of the world map")
    return bad


def t_the_bed_of_salt_has_its_pictures(f):
    """A sampler with no picture is drawn white, and one that does not repeat is drawn as one stretched rim."""
    shader, prog = re.sub(r"//.*", "", f["RM_WorldGreyMilk.frag.glsl"]), programs(f)["RM_WorldGreyMilk"]
    bad, wraps = [], {li.findtext("key"): li.findtext("value") for li in prog.findall("textureWrapOverrides/li")}
    if prog.findtext("useTexture") == "false":
        bad.append("RM_WorldGreyMilk is told to use no picture")
    for i, (sampler, picture) in enumerate((("_SaltMounds", "SaltMounds"), ("_SaltCrystals", "SaltCrystals")), 1):
        if "layout(set = 2, binding = %d) uniform sampler2D %s;" % (i, sampler) not in shader:
            bad.append("the shader does not declare %s at binding %d" % (sampler, i))
        if wraps.get(sampler) != "Repeat":
            bad.append("%s does not repeat" % sampler)
        if picture + ".png" not in f["pictures"].split():
            bad.append("the picture World/RM_SeaBeds/%s.png is not there" % picture)
    if '{ "SaltMounds", "SaltCrystals" }' not in f[LOOKS] or not re.search(r'SetTexture\("_" \+ bed,', f[LOOKS]):
        bad.append("the C# does not give the shader the two pictures of the bed")
    return bad


def t_the_water_runs_under_a_ragged_coast(f):
    """A painted look draws its coast inside the corners of a land tile. Water that ends at the hex leaves a bare wedge there."""
    code, bad = re.sub(r"//.*", "", f[LOOKS]), []
    m = re.search(r"if \(RM_WorldLooks\.Chosen\(\) != null\) foreach \(int i in shore\)\s*\{(.*?)\n            \}", code, re.S)
    if not m:
        return ["the water of a sea ends at the hexes of its tiles in a painted look"]
    if "if (wet(i)) continue;" not in m.group(1):
        bad.append("the water of one sea is laid over the tiles of another")
    if "edge.TryGetValue(verts[j], out share[j])" not in m.group(1) or "edge[verts[j]] = share[j];" not in code:
        bad.append("the water under the land does not go on from the share that the sea has at that corner")
    if not re.search(r"Emit\(sea, verts, pl\.GetTileCenter\(i\), new float\[verts\.Count\], share, 0f, 1f, waterLift,", m.group(1)):
        bad.append("no water is laid under the land tiles of the coast")
    water, ground = (int(re.search(r"int %s = (\d+);" % n, f[x]).group(1)) for n, x in (("waterQueue", LOOKS), ("groundQueue", "RM_WorldLooks.cs")))
    if ground <= water:
        bad.append("the ground of a look does not lie over the water, so the water would cover the land")
    return bad


def t_panes_end_where_they_began(f):
    """The clock starts again after 7200 s. A pane that does not turn a whole number of times until then jumps."""
    s = re.sub(r"//.*", "", f["RM_WorldTwilightPanes.frag.glsl"])
    bad = [] if "Turn = 6.2831853 / 7200.0" in s else ["the panes do not turn by the length of the clock"]
    if "7200" not in f[LOOKS]:
        bad.append("the clock of the C# does not start again at 7200 s")
    uses = re.findall(r"\bt \* (\w+) \*\s*(\([^)]*\)|floor)", s)
    if len(uses) < 5 or len(re.findall(r"\bt \*", s)) != len(uses) or any(u[0] != "Turn" for u in uses):
        bad.append("a motion of the panes does not count in whole turns of the clock")
    return bad


def glass(f):
    return re.sub(r"//.*", "", f["RM_WorldTwilightPanes.frag.glsl"])


def t_each_piece_has_its_own_colour(f):
    """The user, 2026-12-30: "Each panel was intended to be differently colored." The eight pieces round a piece never get its colour."""
    s = glass(f)
    ring = [tuple(float(x) for x in m) for m in re.findall(r"vec3\(([\d.]+), ([\d.]+), ([\d.]+)\)", s.split("vec3[7](")[-1].split(");")[0])] if "vec3[7](" in s else []
    if len(ring) != 7:
        return ["the glass does not have seven colours"]
    hues = sorted(colorsys.rgb_to_hsv(*c)[0] * 360 for c in ring)
    bad = ["two colours of the glass lie %d degrees apart: neighbours would look alike" % (b - a)
           for a, b in zip(hues, hues[1:] + [hues[0] + 360]) if b - a < 10]
    m = re.search(r"\(at\.x \+ (\d+) \* at\.y \+ first\) % 7", s)
    if not m or "pieceColour(ivec2(who)" not in s:
        bad.append("a piece does not take its colour from its own place in the pane")
    elif any((x + int(m.group(1)) * y) % 7 == 0 for x in (-1, 0, 1) for y in (-1, 0, 1) if (x, y) != (0, 0)):
        bad.append("two neighbouring pieces get one colour")
    return bad


def t_the_panes_fill_the_sea(f):
    """The user, 2026-12-30: "there are huge stretches of ocean not filled". Every place holds a pane but the few light wells, and no pane
    ends far from its neighbour. The covered share itself is measured on a picture (the page, What it costs)."""
    s = glass(f)
    looks = re.sub(r"//.*", "", f[LOOKS])
    wells = re.search(r'public static string panes = "[\d.]+,[\d.]+,([\d.]+),', f[LOOKS])
    grown = re.search(r"grown\[i\] = k\.x < uMaterial\._Panes\.z \? -9\.0 : k\.y < [\d.]+ \? mix\((-?[\d.]+), (-?[\d.]+),", s)
    bad = [] if wells and float(wells.group(1)) <= 0.2 else ["more than one place in five holds no pane"]
    if not grown or min(float(grown.group(1)), float(grown.group(2))) < -0.05:
        bad.append("the channel between two panes is wider than a tenth of a pane")
    if 'SetVector("_Panes", Four(panes))' not in looks or 'SetVector("_Glass", Four(paneLight))' not in looks:
        bad.append("BuildTwilight does not bind panes and paneLight to _Panes and _Glass")
    return bad


def t_twilight_sun_sheen_only_on_lit_side(f):
    """Guard the Twilight Sea specular sun sheen on dot(up, -normalize(SunDir)) > 0 so night pixels get neither anti-solar NaN nor sun glare."""
    s = glass(f)
    m = re.search(r"if\s*\(\s*dot\(uFragment\.SunDir\.xyz,\s*uFragment\.SunDir\.xyz\)\s*>\s*1e-6\s*\)\s*\{(.*?)\n    \}", s, re.S)
    if not m:
        return ["RM_WorldTwilightPanes.frag.glsl has no SunDir sheen block"]
    body = m.group(1)
    bad = []
    if "toSun = -normalize(uFragment.SunDir.xyz)" not in body or "dot(up, toSun)" not in body:
        bad.append("RM_WorldTwilightPanes.frag.glsl does not check whether the sun is above the horizon before computing specular sheen")
    if not re.search(r"if\s*\(\s*lit\s*>\s*0\.0\s*\)", body) or "* lit" not in body:
        bad.append("RM_WorldTwilightPanes.frag.glsl does not gate and scale specular sheen by lit")
    return bad


def t_prev_twilight_uniforms(f):
    """prev.py CLI for 'twi' must pack the full 16-float MaterialUniforms UBO (_Color, _Panes, _Glass, _RMTime) when extra is None."""
    p = f["prev.py"]
    bad = []
    if "sea=='twi'" not in p or "struct.pack('16f'" not in p:
        bad.append("prev.py does not pack the 16-float MaterialUniforms UBO for sea=='twi' when extra is None")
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
    for name in MOVING:
        shader = re.sub(r"//.*", "", f[name + ".frag.glsl"])
        for lo, hi in re.findall(r"smoothstep\(\s*(-?[0-9.]+)\s*,\s*(-?[0-9.]+)\s*,", shader):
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
    for n in (LOOKS, MOD, FACE, "RM_WorldLook.cs", "RM_WorldLooks.cs"):
        with open(os.path.join(SRC, n), "rb") as fh:
            if have.get(n) != hashlib.sha256(fh.read()).hexdigest():
                bad.append("the DLL was not built from this %s: run winbuild.py" % n)
    return bad


MUTANTS = (  # (the check that must go red, file, old, new)
    (t_shipped_switches, MOD, "public static bool worldScaldBoils = true;", "public static bool worldScaldBoils = false;"),
    (t_shipped_switches, MOD, 'Scribe_Values.Look(ref worldGreyMilk, "worldGreyMilk", true);', ""),
    (t_every_shader_is_there, "defs", "RM_WorldGreyMilk.frag.glsl", "RM_WorldGreyMilks.frag.glsl"),
    (t_every_shader_is_there, "RM_WorldScaldBoil.frag.glsl", '#include "RM_WorldSeaNoise.glsl"', '#include "RM_WorldNoise.glsl"'),
    (t_every_shader_is_there, LOOKS, '"RM_WorldScaldSteam"', '"RM_WorldScaldStem"'),
    (t_the_clock_reaches_the_shader, "RM_WorldScaldSteam.frag.glsl", "float _RMTime;", "float _RMSeconds;"),
    (t_real_clock, LOOKS, "m.mat.SetFloat(ClockId, now);", ""),
    (t_real_clock, "RM_WorldLooks.cs", "RM_WorldSeaLooks.lookSea = m;", ""),
    (t_real_clock, LOOKS, "Time.realtimeSinceStartup", "Find.TickManager.TicksGame / 60f"),
    (t_switches_redraw, MOD, '+ "/" + RM_BiomesSettings.worldSeaFaces', ""),
    (t_switches_redraw, "RM_WorldLook.cs", "if (RM_BiomesSettings.worldGreyMilk) ", ""),
    (t_sea_face_has_no_depth, "RM_WorldSeaFace.frag.glsl", "    fin.a = 1.0;", "    fin *= vUv.y;\n    fin.a = 1.0;"),
    (t_sea_face_has_no_depth, "defs", "<stencilRef>1</stencilRef>", ""),
    (t_noise_has_no_cuts, "RM_WorldSeaNoise.glsl", "uvec2 v = uvec2(ivec2(floor(p * 256.0 + 0.5)));", "vec3 p3 = fract(vec3(p.xyx) * 0.1031);"),
    (t_old_game_loads_nothing_of_this, "folders", "<li>1.7</li>", ""),
    (t_every_shader_is_there, LOOKS, '"RM_WorldTwilightPanes"', '"RM_WorldTwilightGlas"'),
    (t_switches_redraw, "RM_WorldLook.cs", "if (RM_BiomesSettings.worldTwilightGlass) ", "if (look == null && RM_BiomesSettings.worldTwilightGlass) "),
    (t_the_bed_of_salt_has_its_pictures, "pictures", "SaltMounds.png", ""),
    (t_the_bed_of_salt_has_its_pictures, "defs", "<key>_SaltCrystals</key>", "<key>_Salt</key>"),
    (t_the_bed_of_salt_has_its_pictures, "RM_WorldGreyMilk.frag.glsl", "binding = 2) uniform sampler2D _SaltCrystals", "binding = 3) uniform sampler2D _SaltCrystals"),
    (t_the_bed_of_salt_has_its_pictures, LOOKS, '"SaltMounds", "SaltCrystals"', '"SaltMounds"'),
    (t_panes_end_where_they_began, "RM_WorldTwilightPanes.frag.glsl", "t * Turn * (611.0)", "t * 0.5 * (611.0)"),
    (t_descending_sea_ramps, "RM_WorldTwilightPanes.frag.glsl", "smoothstep(-0.45, 0.25,", "smoothstep(0.25, -0.45,"),
    (t_each_piece_has_its_own_colour, "RM_WorldTwilightPanes.frag.glsl", "at.x + 3 * at.y", "at.x + 1 * at.y"),
    (t_each_piece_has_its_own_colour, "RM_WorldTwilightPanes.frag.glsl", "pieceColour(ivec2(who)", "pieceColour(ivec2(id)"),
    (t_the_panes_fill_the_sea, LOOKS, 'panes = "7.2,0.05,0.12,1.8"', 'panes = "7.2,0.05,0.52,1.8"'),
    (t_the_panes_fill_the_sea, LOOKS, 'water.SetVector("_Panes", Four(panes));', ""),
    (t_the_panes_fill_the_sea, LOOKS, 'water.SetVector("_Panes", Four(panes));', 'water.SetVector("_Panes", Four(paneLight));'),
    (t_the_panes_fill_the_sea, "RM_WorldTwilightPanes.frag.glsl", "mix(-0.030, -0.016,", "mix(-0.300, -0.014,"),
    (t_twilight_sun_sheen_only_on_lit_side, "RM_WorldTwilightPanes.frag.glsl", "if (lit > 0.0)", "if (true)"),
    (t_the_water_runs_under_a_ragged_coast, LOOKS, "if (RM_WorldLooks.Chosen() != null) foreach (int i in shore)", "if (false) foreach (int i in shore)"),
    (t_the_water_runs_under_a_ragged_coast, LOOKS, "if (wet(i)) continue;", ""),
    (t_the_water_runs_under_a_ragged_coast, LOOKS, "edge[verts[j]] = share[j];", ""),
    (t_the_water_runs_under_a_ragged_coast, "RM_WorldLooks.cs", "groundQueue = 3508;", "groundQueue = 3504;"),
    (t_prev_twilight_uniforms, "prev.py", "sea=='twi'", "False"),
)


def main():
    f = load()
    checks = (t_shipped_switches, t_every_shader_is_there, t_the_clock_reaches_the_shader, t_real_clock, t_switches_redraw,
              t_sea_face_has_no_depth, t_noise_has_no_cuts, t_old_game_loads_nothing_of_this, t_descending_sea_ramps,
              t_the_bed_of_salt_has_its_pictures, t_panes_end_where_they_began, t_each_piece_has_its_own_colour, t_the_panes_fill_the_sea,
              t_twilight_sun_sheen_only_on_lit_side, t_prev_twilight_uniforms, t_the_water_runs_under_a_ragged_coast)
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
