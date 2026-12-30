#!/usr/bin/env python3
"""Offline check of the living effects of the world map. Page: design/specs/2026-12-30-world-map-effects/boundary.md.

Every check runs on the files as they are and then on planted faults (MUTANTS); a fault that no check reports fails the run.
What it cannot see: whether the game compiles the GLSL, and how it looks. prove_world_effects_live.py reads those in a game.

    python3 src/RimMandrake/BiomesShell/selftest_world_effects.py
"""
import contextlib
import hashlib
import importlib
import io
import os
import re
import subprocess
import sys
import tempfile
import types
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
    f["pictures"] = subprocess.run(["git", "-C", os.path.dirname(V17), "ls-files", "Textures/World"], capture_output=True, text=True, check=True).stdout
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


STILL = ("RM_FxRingShadow",)   # its bands are round, so a ring that turns throws a shadow that stands
OFF = ("RM_FxAsh",)   # the user, 2026-12-30: "The black streaks don't seem very intuitive."; every other effect ships on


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
    bad = ["%s does not ship as ruled" % r.findtext("defName") for r in rows(f) if (r.findtext("onByDefault") == "false") != (r.findtext("defName") in OFF)]
    if "public bool onByDefault = true;" not in code:
        bad.append("a row is not on by default")
    if "RM_WorldEffects.SettingsRows(list);" not in f[MOD] or not re.search(
            r"foreach \(RM_WorldEffectDef d in all\)[^}]*CheckboxLabeled\([^}]*RM_BiomesSettings\.worldEffects\[d\.defName\]\s*=\s*on;", code):
        bad.append("the settings page does not draw and save a switch for each row")
    if 'Scribe_Collections.Look(ref worldEffects, "worldEffects"' not in f[MOD] or 'Scribe_Values.Look(ref worldEffectStrength, "worldEffectStrength", 1f);' not in f[MOD]:
        bad.append("the switches or the strength are not saved")
    if "worldEffects.Clear();" not in reset or "worldEffectStrength = 1f;" not in reset:
        bad.append("a reset does not put the effects back")
    if not re.search(r"bool On\(RM_WorldEffectDef d\)\s*=>\s*d\.with != null \? On\(d\.with\) : RM_BiomesSettings\.worldEffects\.TryGetValue\(d\.defName,\s*out bool on\)\s*\?\s*on\s*:\s*d\.onByDefault;", code):
        bad.append("On() does not read the per-effect switch")
    if not re.search(r"static bool Shown\(RM_WorldEffectDef d\) => RM_BiomesSettings\.worldEffectStrength > 0f && \(only != null \?[^;]*: On\(d\)\);", code) or "if (!Shown(e.Key)) continue;" not in code.split("static void DrawPostfix()")[1]:
        bad.append("the switch does not decide what is drawn")
    if "RM_WorldEffects.Build(layer);" not in f[LOOK] or "RM_WorldEffects.Patch(harmony);" not in f[LOOK]:
        bad.append("the effects are not built with the surface, or never drawn")
    return bad


def t_the_clock_and_strength_reach_each_shader(f):
    shared, code = f["RM_WorldFx.glsl"], re.sub(r"//.*", "", f[CODE])
    clock = re.search(r'ClockId\s*=\s*Shader\.PropertyToID\("(\w+)"\)', code)
    strength = re.search(r'StrengthId\s*=\s*Shader\.PropertyToID\("(\w+)"\)', code)
    clock_name = clock.group(1) if clock else None
    strength_name = strength.group(1) if strength else None
    bad = []
    if not clock_name:
        bad.append("RM_WorldEffects.cs does not resolve ClockId from a shader uniform")
    elif "float %s;" % clock_name not in shared:
        bad.append("RM_WorldFx.glsl does not declare float %s;" % clock_name)
    if not strength_name:
        bad.append("RM_WorldEffects.cs does not resolve StrengthId from a shader uniform")
    elif "float %s;" % strength_name not in shared:
        bad.append("RM_WorldFx.glsl does not declare float %s;" % strength_name)
    if not strength_name or ("uMaterial.%s" % strength_name) not in shared.split("void fxOut(")[1].split("}")[0]:
        bad.append("fxOut does not hold the strength")
    if "SetFloat(ClockId, now)" not in code or "RM_WorldSeaLooks.Now" not in code or "Time.realtimeSinceStartup" not in f[SEA].split("float Now =>")[1].split(";")[0]:
        bad.append("the effects do not run on the real clock: they would stand still while the game is paused")
    if not re.search(r"SetFloat\(StrengthId, e\.Key\.strength \* RM_BiomesSettings\.worldEffectStrength \* share\)", code):
        bad.append("the strength of the row and of all do not reach the shader")
    for name, s in shaders(f).items():
        body = s.split("void main()")[1]
        if name not in STILL and (not clock_name or ("uMaterial.%s" % clock_name) not in body):
            bad.append("%s does not read the clock" % name)
        if "fxOut(" not in body or re.search(r"outColor = (?!vec4\(0\.0\))", body):
            bad.append("%s does not give out its light through fxOut" % name)
    return bad


def t_marks_and_names_stay_on_top(f):
    code = re.sub(r"//.*", "", f[CODE])
    bad = ["%s is drawn at %s, over the marks" % (r.findtext("defName"), r.findtext("queue")) for r in rows(f) if not 3500 < int(r.findtext("queue") or 0) < MARKS]
    if not re.search(r"new Material\([^)]*\)\s*\{[^}]*\brenderQueue\s*=\s*def\.queue\b", code):
        bad.append("RM_WorldEffects.cs does not set Material.renderQueue from def.queue")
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


def t_no_window_over_water(f):
    """Each corner of the lights of a town says land or water, and the shader puts the windows out where it is water."""
    bad = [] if re.search(r"place\.Add\([^;]*pl\[i\]\.WaterCovered \? 0f : 1f", f[CODE].split("static void FollowTowns")[1]) else ["the corners of the lights do not say land or water"]
    s = f["RM_WorldFxTowns.frag.glsl"]
    return bad if re.search(r"\bland = smoothstep\([^;]*vPlace\.z\)", s) and "light * dark * land *" in s else bad + ["the lights of a town do not go out over water"]


def t_one_sky(f):
    """Our clouds and the game's are never drawn together, ours fade as the game's do, and their picture is there."""
    code, bad = re.sub(r"//.*", "", f[CODE]), []
    ours = [r for r in rows(f) if r.findtext("clouds") == "true"]
    if len(ours) != 1 or ours[0].findtext("shape") != "Sky":
        bad.append("not one row stands for the clouds of the game")
    if not re.search(r"typeof\(WorldDrawLayer_Clouds\), nameof\(WorldDrawLayer_Clouds\.Render\)\),\s*prefix: new HarmonyMethod\(typeof\(RM_WorldEffects\), nameof\(CloudsPrefix\)\)", code):
        bad.append("the clouds of the game are not held back")
    if not re.search(r"if \(e\.Key\.clouds && e\.Value\.meshes\.Count > 0 && Shown\(e\.Key\)\)\s*\{\s*gameCloudShare\(__instance\) = cloudShare;\s*return false;", code):
        bad.append("the clouds of the game are held back while ours are not drawn, or drawn over ours")
    if "float share = e.Key.clouds ? cloudShare : 1f;" not in code or "worldEffectStrength * share)" not in code or "down ? 0f : 1f" not in code:
        bad.append("our clouds do not thin away when the camera comes down")
    for r in rows(f):
        if r.findtext("picture") and not any("Textures/%s%s" % (r.findtext("picture"), x) in f["pictures"].split("\n") for x in (".jpg", ".png")):
            bad.append("%s has no picture %s in the repository" % (r.findtext("defName"), r.findtext("picture")))
    return bad


def t_the_rings_are_one_thing(f):
    """The disc of the C# is the disc of the shader, and the shadow has the switch of the rings."""
    code, shared = f[CODE], f["RM_WorldFxRings.glsl"]
    a = re.search(r"ringInner = ([0-9.]+)f, ringOuter = ([0-9.]+)f", code)
    b = re.search(r"RingInner = ([0-9.]+), RingOuter = ([0-9.]+);", shared)
    bad = [] if a and b and a.groups() == b.groups() else ["the C# and the shader draw rings of two sizes"]
    if [r.findtext("with") for r in rows(f) if r.findtext("defName") == "RM_FxRingShadow"] != ["RM_FxRings"] or "if (d.with != null) continue;" not in code:
        bad.append("the shadow of the rings has a switch of its own")
    return bad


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
    (t_ships_on_and_switches, CODE, "if (!Shown(e.Key)) continue;", ""),
    (t_ships_on_and_switches, CODE, "RM_BiomesSettings.worldEffects.TryGetValue(d.defName, out bool on) ? on : d.onByDefault", "d.onByDefault"),
    (t_ships_on_and_switches, CODE, "if (on != was) RM_BiomesSettings.worldEffects[d.defName] = on;", ""),
    (t_ships_on_and_switches, LOOK, "RM_WorldEffects.Build(layer);", ""),
    (t_the_clock_and_strength_reach_each_shader, CODE, "e.Key.strength * RM_BiomesSettings.worldEffectStrength", "1f"),
    (t_the_clock_and_strength_reach_each_shader, CODE, 'Shader.PropertyToID("_RMTime")', 'Shader.PropertyToID("_RMSeconds")'),
    (t_the_clock_and_strength_reach_each_shader, CODE, 'Shader.PropertyToID("_Strength")', 'Shader.PropertyToID("_FxStrength")'),
    (t_the_clock_and_strength_reach_each_shader, SEA, "Time.realtimeSinceStartup", "Find.TickManager.TicksGame / 60f"),
    (t_the_clock_and_strength_reach_each_shader, "RM_WorldFxFire.frag.glsl", "uMaterial._RMTime", "1.0"),
    (t_the_clock_and_strength_reach_each_shader, "RM_WorldFxAsh.frag.glsl", "fxOut(", "outColor = vec4("),
    (t_marks_and_names_stay_on_top, "rows", "<queue>3542</queue>", "<queue>3551</queue>"),
    (t_marks_and_names_stay_on_top, "defs", "<depthWrite>false</depthWrite>", ""),
    (t_marks_and_names_stay_on_top, CODE, "renderQueue = def.queue", "renderQueue = 3560"),
    (t_no_undefined_ramps, "RM_WorldFxSand.frag.glsl", "smoothstep(0.35, 0.80, vPlace.z)", "smoothstep(0.80, 0.35, vPlace.z)"),
    (t_night_only, "RM_WorldFxTowns.frag.glsl", "fxNight()", "1.0"),
    (t_no_window_over_water, "RM_WorldFxTowns.frag.glsl", "light * dark * land *", "light * dark *"),
    (t_no_window_over_water, CODE, "pl[i].WaterCovered ? 0f : 1f", "1f"),
    (t_one_sky, CODE, "e.Key.clouds && e.Value.meshes.Count > 0 && Shown(e.Key)", "e.Key.clouds"),
    (t_one_sky, CODE, "gameCloudShare(__instance) = cloudShare;", ""),
    (t_one_sky, CODE, "e.Key.clouds ? cloudShare : 1f", "1f"),
    (t_one_sky, "rows", "<clouds>true</clouds>", ""),
    (t_one_sky, "rows", "World/RM_Clouds/Clouds", "World/RM_Clouds/Cloud"),
    (t_the_rings_are_one_thing, CODE, "ringOuter = 2.36f", "ringOuter = 2.1f"),
    (t_the_rings_are_one_thing, "rows", "<with>RM_FxRings</with>", ""),
)


def t_live_proof_exits_unmeasured():
    """prove_world_effects_live.py must exit 2 (UNMEASURED), never crash, when no game/world/Forge/bare tile exists."""
    import numpy as np
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    mod = importlib.import_module("prove_world_effects_live")

    class FakeGameSays(RuntimeError):
        pass

    class FakeTile:
        def __init__(self, biome, elev=100, hills=1):
            self.biome, self.elev, self.hills = biome, elev, hills
            self.rivers = self.roads = self.mutators = self.landmark = None

    def run_case(name, enter_err=None, info_err=None, static_err=None, tile_specs=()):
        class FakeGame:
            def __init__(self, folder=None):
                pass

            def __enter__(self):
                if enter_err:
                    raise FakeGameSays(enter_err)
                return self

            def __exit__(self, *exc):
                return False

            def call(self, tool, **params):
                if tool == "jawa/world_info_get":
                    if info_err:
                        raise FakeGameSays(info_err)
                    return {"tilesCount": len(tile_specs)}
                if tool == "jawa/static_call":
                    if static_err:
                        raise FakeGameSays(static_err)
                    return {"result": "ok"}
                return {}

            def tiles(self, ids):
                return {i: FakeTile(*tile_specs[i]) for i in ids}

            def look(self, *a, **kw):
                pass

            def picture(self, path):
                return path

        fake_game = types.ModuleType("game")
        fake_game.GameSays = FakeGameSays
        fake_game.Game = FakeGame
        fake_game.use_game = lambda _name: None

        fake_geom = types.ModuleType("worldgeom")
        vecs = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0], [-1.0, 0.0, 0.0]]
        fake_geom.Geometry = lambda n: types.SimpleNamespace(vec=vecs[:n])

        def fake_change(a, b, _part=0.5):
            sa, sb = os.path.basename(a), os.path.basename(b)
            if ("_off" in sa) == ("_off" in sb) and ("_b" in sa) == ("_b" in sb):
                return 0.0
            return 5.0

        saved_modules = {k: sys.modules.get(k) for k in ("game", "worldgeom")}
        saved_argv, saved_sleep, saved_change = sys.argv, mod.time.sleep, mod.change
        try:
            sys.modules["game"] = fake_game
            sys.modules["worldgeom"] = fake_geom
            mod.time.sleep = lambda _s: None
            mod.change = fake_change
            with tempfile.TemporaryDirectory() as tmp:
                sys.argv = ["prove_world_effects_live.py", "--game", "fake", "--pictures", tmp]
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf), np.errstate(divide="raise", invalid="raise"):
                    rc = mod.main()
            if rc != 2:
                return "%s returned %r instead of 2 (UNMEASURED)" % (name, rc)
            return None
        except BaseException as e:
            return "%s crashed with %s: %s" % (name, type(e).__name__, e)
        finally:
            sys.argv, mod.time.sleep, mod.change = saved_argv, saved_sleep, saved_change
            for k, v in saved_modules.items():
                if v is None:
                    sys.modules.pop(k, None)
                else:
                    sys.modules[k] = v

    cases = (
        run_case("no-game", enter_err="no game answers"),
        run_case("no-world", info_err="no world loaded", static_err="no world loaded"),
        run_case("mid-run-disconnect", static_err="bridge closed", tile_specs=(("Ocean", -100, 1), ("TemperateForest", 100, 1))),
        run_case("no-forge-biome", tile_specs=(("Ocean", -100, 1), ("TemperateForest", 100, 1), ("BorealForest", 100, 1))),
        run_case("no-bare-land-tile", tile_specs=(("RM_TheForge", 100, 1), ("Ocean", -100, 1), ("TemperateForest", 100, 3))),
    )
    return [err for err in cases if err]


def main():
    f = load()
    checks = (t_every_row_is_whole, t_ships_on_and_switches, t_the_clock_and_strength_reach_each_shader, t_marks_and_names_stay_on_top,
              t_no_undefined_ramps, t_night_only, t_no_window_over_water, t_one_sky, t_the_rings_are_one_thing)
    bad = ([(c.__name__, w) for c in checks for w in c(f)]
           + [("t_dll_built_from_source", w) for w in t_dll_built_from_source()]
           + [("t_live_proof_exits_unmeasured", w) for w in t_live_proof_exits_unmeasured()])
    if not bad:
        for check, name, old, new in MUTANTS:
            if old not in f[name]:
                bad.append(("mutants", "%s: %r is not in the file: update the fault" % (name, old)))
            elif not check(dict(f, **{name: f[name].replace(old, new)})):
                bad.append(("mutants", "%s stays green with a fault in %s (%r)" % (check.__name__, name, old)))
    for n, w in bad:
        print("FAIL %s: %s" % (n, w))
    print("RESULT: %s (%d checks, %d planted faults)" % ("FAIL" if bad else "PASS", len(checks) + 2, len(MUTANTS)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
