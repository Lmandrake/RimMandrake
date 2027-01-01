#!/usr/bin/env python3
"""Offline check of the asteroids of the world map as lit rocks. Page: design/specs/2026-12-30-asteroid-line/look.md.

Every check runs on the files as they are and then on planted faults (MUTANTS); a fault that no check reports fails the run. The checks of the light draw
the real shader (bench_world_asteroids.py --check) and need the picture sheets and a Python with moderngl: without one they say UNMEASURED and the rest counts.
What it cannot see: clicks, cost and the picture of the game (prove_world_asteroids_live.py).

    python3 src/RimMandrake/BiomesShell/selftest_world_asteroids.py
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "Source")
PART = os.path.join(os.path.dirname(HERE), "TerminalBiomes")
V17 = os.path.join(PART, "1.7")
SHEETS = os.path.join(V17, "WorldAsteroids")
DLL = os.path.join(HERE, "Assemblies", "RimMandrake.Biomes.dll")
BENCH = os.path.join(HERE, "bench_world_asteroids.py")
PYTHONS = (sys.executable, os.path.expanduser("~/.cache/wlook-venv/bin/python"))
CODE, MOD, LOOK, LINE, FX = "RM_WorldAsteroids.cs", "RM_BiomesMod.cs", "RM_WorldLook.cs", "RM_AsteroidLine.cs", "RM_WorldEffects.cs"
FRAG, VERT, BAKE, LIVE = "RM_WorldAsteroid.frag.glsl", "RM_WorldAsteroid.vert.glsl", "bake_asteroids.py", "prove_world_asteroids_live.py"


def read(p):
    with open(p, encoding="utf-8-sig") as fh:
        return fh.read().replace("\r\n", "\n")


def bare(s):
    return re.sub(r"//.*", "", s)


def load():
    f = {n: read(os.path.join(SRC, n)) for n in (CODE, MOD, LOOK, LINE, FX)}
    f.update({n: read(os.path.join(V17, "Shaders", n)) for n in (FRAG, VERT)})
    f[BAKE] = read(os.path.join(PART, "Tools", BAKE))
    f["rows"] = read(os.path.join(V17, "Defs", "WorldAsteroids", "RM_AsteroidLooks.xml"))
    f["def"] = read(os.path.join(V17, "Defs", "ShaderDefs", "RM_WorldAsteroid.xml"))
    f[LIVE] = read(os.path.join(HERE, LIVE))
    f["bench"] = read(BENCH)
    return f


def body(f, start, file=CODE):
    """A member of the C#, from its first words to the end of its braces."""
    s = bare(f[file])
    if start not in s:
        return ""
    s = s[s.index(start):]
    depth = 0
    for i, c in enumerate(s):
        depth += (c == "{") - (c == "}")
        if c == "}" and depth == 0:
            return s[:i + 1]
    return s


def t_the_game_keeps_its_own(f):
    """Only asteroids are ours; each patch asks first, and a fault gives the icons of the game back."""
    bad = []
    if not re.search(r"Ours\(WorldObject o\) => On && IsRock\(o\);", bare(f[CODE])) or not re.search(r"IsRock\(WorldObject o\) => \(o is BasicAsteroidMapParent \|\| o is ResourceAsteroidMapParent\)", f[CODE]):
        bad.append("a thing that is no asteroid loses its icon")
    for m, words in (("static void IconSharePostfix", "inIcons && __result != 0f && Ours(wo)"), ("static void HighlightPostfix", "inIcons && __result && Ours(wo)"),
                     ("static void IconRectPostfix", "if (!Ours(o) ||"), ("static bool BracketPrefix", "if (!Ours(obj) ||")):
        if words not in body(f, m):
            bad.append("%s changes a thing that is not ours" % m)
    if "RM_BiomesSettings.worldAsteroids && !failed && RM_WorldLooks.CanDraw" not in f[CODE] or not re.search(r"catch \(Exception e\)\s*\{\s*failed = true;", body(f, "static void DrawPostfix")):
        bad.append("after a fault the icons of the game do not come back")
    if "inIcons = false;" not in body(f, "static Exception IconsFinalizer") or "finalizer: M(nameof(IconsFinalizer))" not in f[CODE]:
        bad.append("an error in the icons of the game leaves other icons hidden for good")
    if "if (!RM_WorldLooks.CanDraw) return;" not in body(f, "public static void Patch"):
        bad.append("RimWorld 1.6, which has no shader of ours, loses its icons")
    return bad


def t_ships_on_and_switches(f):
    m, reset = f[MOD], f[MOD].split("public static void ResetWorldLook()")[1].split("}")[0]
    bad = [] if "public static bool worldAsteroids = true;" in m else ["it does not ship on"]
    if 'Scribe_Values.Look(ref worldAsteroids, "worldAsteroids", true);' not in m:
        bad.append("the switch is not saved")
    if "worldAsteroids = true;" not in reset:
        bad.append("a reset does not switch it on")
    if not re.search(r"CheckboxLabeled\([^;]*ref RM_BiomesSettings\.worldAsteroids", m):
        bad.append("the settings page has no switch")
    if "RM_WorldAsteroids.Patch(harmony);" not in f[LOOK]:
        bad.append("it is never drawn")
    return bad


def t_the_line_stands_still(f):
    bad = [] if "Quaternion q = r.loose ? " in f[CODE] and ": r.turn;" in f[CODE] else ["a rock of the line turns: its lit ground would change"]
    if "loose = !RM_AsteroidLine.InLine(o)" not in f[CODE] or "ring == null ||" not in body(f, "public static bool InLine", LINE):
        bad.append("the look and the line do not agree on who has left the line")
    return bad


def t_the_same_rock_after_a_load(f):
    s = body(f, "static void Follow")
    bad = []
    if not re.search(r"Rand\.PushState\(Gen\.HashCombineInt\(o\.ID, 0x[0-9a-f]+\)\);.*finally \{ Rand\.PopState\(\); \}", s, re.S):
        bad.append("a rock changes its shape from load to load, or the dice of the game move")
    if not re.search(r"if\s*\(\s*now\s*==\s*drawnRocks\s*&&\s*drawnWorld\s*==\s*Find\.WorldObjects\s*\)\s*return;", s) or "drawnWorld = Find.WorldObjects;" not in s:
        bad.append("after reloading a save with the same asteroids, Follow() keeps stale WorldObject references from the unloaded world")
    return bad


def t_one_set_of_numbers(f):
    bake = [float(x) for x in re.search(r"CELL, GUTTER, LOW, SUPER = ([\d.]+), ([\d.]+), ([\d.]+)", f[BAKE]).groups()]
    frag = [float(x) for x in re.search(r"Cell = ([\d.]+), Gutter = ([\d.]+), Low = ([\d.]+)", f[FRAG]).groups()]
    bad = [] if bake == frag else ["the shader reads the sheet with other numbers than it was baked with"]
    grid = [int(x) for x in re.search(r"COLUMNS, ROWS = (\d+), (\d+)", f[BAKE]).groups()]
    sheet = [float(x) for x in re.search(r"Sheet = vec2\(([\d.]+), ([\d.]+)\)", f[FRAG]).groups()]
    rocks = int(re.search(r"const int Rocks = (\d+)", f[CODE])[1])
    if grid != sheet or grid[0] * grid[1] != rocks or f[BAKE].count("    dict(name=") != rocks:
        bad.append("the bake, the shader and the C# count the rocks in different ways")
    return bad


def t_a_row_is_whole(f):
    bad, taken, plain = [], set(), 0
    rocks = int(re.search(r"const int Rocks = (\d+)", f[CODE])[1])
    for r in ET.fromstring(f["rows"].encode()):
        name, ores, shapes = r.findtext("defName"), [li.text for li in r.findall("ores/li")], [int(li.text) for li in r.findall("shapes/li")]
        plain += not ores
        if taken & set(ores):
            bad.append("%s names an ore that another row has" % name)
        taken |= set(ores)
        if len(set(shapes)) < 2 or not all(0 <= s < rocks for s in shapes):
            bad.append("%s has fewer than two shapes, or one that is not on the sheet" % name)
        if not all(0 <= float(r.findtext(k) or 0) <= 1 for k in ("much", "shine")):
            bad.append("%s: much and shine go from 0 to 1" % name)
    if plain != 1:
        bad.append("%d rows are for every other ore: one must be" % plain)
    stones = [tuple(float(x) for x in re.findall(r"[\d.]+", r.findtext("stone"))) for r in ET.fromstring(f["rows"].encode())]
    if min(sum(abs(a - b) for a, b in zip(p, q)) for i, p in enumerate(stones) for q in stones[:i]) < 0.03:
        bad.append("two kinds have the same stone")
    return bad


def t_drawn_in_its_place(f):
    fx = {r.findtext("defName"): int(r.findtext("queue")) for r in ET.fromstring(read(os.path.join(V17, "Defs", "WorldEffects", "RM_WorldEffects.xml")).encode()) if r.findtext("queue")}
    q = int(re.search(r"queue = (\d+);", f[CODE])[1])
    bad = [] if q > max(3700, *fx.values()) else ["the rocks are not drawn over the rings and over the clouds of the game (WorldMaterials.Clouds, 3700)"]
    p = ET.fromstring(f["def"].encode()).find("ShaderDef/shaderProgram")
    if (p.findtext("blendSrcFactor"), p.findtext("blendDstFactor"), p.findtext("depthTest"), p.findtext("depthWrite")) != ("One", "OneMinusSrcAlpha", "false", "false"):
        bad.append("the shader is mixed in another way than it gives its light")
    for tag, n in (("vertexShaderFileName", VERT), ("fragmentShaderFileName", FRAG)):
        if p.findtext(tag) != n:
            bad.append("the def does not name " + n)
    if re.search(r"^\s*(?:float|vec\d|int|bool) [^;(]*(?:\([^;]*\)[^;(]*)*, \w+ = \w+ < ", bare(f[FRAG]), re.M):
        bad.append("the compiler of the game reads `, a = b < c` as a template and refuses the shader")
    for lo, hi in re.findall(r"smoothstep\(\s*(-?[0-9.]+)\s*,\s*(-?[0-9.]+)\s*,", bare(f[FRAG])):
        if float(lo) >= float(hi):
            bad.append("RM_WorldAsteroid.frag.glsl has undefined smoothstep edges %s, %s" % (lo, hi))
    for w in re.findall(r'(?:SetTexture|PropertyToID)\("(_\w+)"', f[CODE]):
        if not re.search(r"\b%s;" % w, f[FRAG]):
            bad.append("the C# sets %s, which the shader does not have" % w)
    return bad


def t_comes_with_the_height(f):
    """Below and above the height where the orbit begins a rock has the same size and strength: neither hangs on the chosen layer. The way in itself: selftest_asteroid_zoom.py."""
    s = body(f, "static void Draw()")
    if "float share = ExpandableWorldObjectsUtility.TransitionPct(r.o), show = Mathf.Min(share, (float)RM_WorldZoomKernel.Space(r.depth));" not in s or "PlanetLayer.Selected" in s:
        return ["an asteroid jumps in size or strength when the wheel changes from the ground to the orbit"]
    return []


def t_none_over_the_ground(f):
    """A whole rock may lie over the globe, a faint one may not; the game makes them faint while a target is picked on the ground."""
    s = body(f, "static void Draw()")
    if "if (halo.a <= 0f && share < 0.5f) show *= Mathf.InverseLerp(100f, 106f, Vector3.Cross((r.at - eye).normalized, eye).magnitude);" not in s \
            or s.index("Color halo = Halo(") > s.index("if (halo.a <= 0f && share"):
        return ["a faint rock lies over the sea like a stain"]
    return []


def t_the_sheets_ship(f):
    """Not under Textures: the game would press them there, and a pressed height throws steps into the shadows."""
    said = subprocess.run(["git", "-C", HERE, "ls-files", "-co", "--exclude-standard", "--full-name", SHEETS], capture_output=True, text=True, check=True).stdout.split()
    bad = ["there is no sheet %s.png" % n for n in re.findall(r'Sheet\("(\w+)"\)', f[CODE]) if not any(p.endswith("/1.7/WorldAsteroids/%s.png" % n) for p in said)]
    if '"WorldAsteroids"' not in f[CODE] or "linear: true" not in f[CODE]:
        bad.append("the sheets are read as a picture and not as numbers")
    return bad


def t_live_proof_restores_belt(f):
    """After turning BELT off for the SKY check, restore it before later checks and cost."""
    s = f[LIVE]
    off = s.find('ask(BELT, "Switch", "on", "false")')
    after_sky = s.find('row("the-game-finds-the-rock"')
    on = s.find('ask(BELT, "Switch", "on", "true")', off)
    if off != -1 and not (off < on < after_sky):
        return ["prove_world_asteroids_live.py turns BELT off for SKY and leaves it off for later checks and cost"]
    return []


SEAM_CHECK = r"""
import json, os, sys
import numpy as np
from PIL import Image
sys.path.insert(0, sys.argv[1])
import bake_asteroids as ba

def max_seam_diff(s, gr, cell, g):
    # Compare inner gutter rings against their exact octahedral partners across all 4 edges and all 4 corners.
    # m=1 skips the outermost 1-pixel frame where np.gradient is one-sided; m=2 skips the 2-pixel frame for the second facing(p) pass.
    s, gr = s.astype(int), gr.astype(int)
    def pairs(arr, m):
        return np.concatenate([
            np.abs(arr[g:cell - g, m:g] - arr[cell - g - 1:g - 1:-1, 2 * g - 1 - m:g - 1:-1]).ravel(),
            np.abs(arr[g:cell - g, cell - g:cell - m] - arr[cell - g - 1:g - 1:-1, cell - g - 1:cell - 2 * g - 1 + m:-1]).ravel(),
            np.abs(arr[m:g, g:cell - g] - arr[2 * g - 1 - m:g - 1:-1, cell - g - 1:g - 1:-1]).ravel(),
            np.abs(arr[cell - g:cell - m, g:cell - g] - arr[cell - g - 1:cell - 2 * g - 1 + m:-1, cell - g - 1:g - 1:-1]).ravel(),
            np.abs(arr[m:g, m:g] - arr[cell - 2 * g + m:cell - g, cell - 2 * g + m:cell - g]).ravel(),
            np.abs(arr[m:g, cell - g:cell - m] - arr[cell - 2 * g + m:cell - g, g:2 * g - m]).ravel(),
            np.abs(arr[cell - g:cell - m, m:g] - arr[g:2 * g - m, cell - 2 * g + m:cell - g]).ravel(),
            np.abs(arr[cell - g:cell - m, cell - g:cell - m] - arr[g:2 * g - m, g:2 * g - m]).ravel(),
        ]).max()
    # Dust, ore, grain (sky is block-upsampled on a 2x2 grid); height; normals
    return int(pairs(s[..., 3], 1)), int(pairs(s[..., :3], 2)), int(pairs(gr[..., 1:], 1))

bad = []
orig_cell, orig_gutter = ba.CELL, ba.GUTTER
sheets = sys.argv[2]
if os.path.exists(os.path.join(sheets, "Shape.png")):
    sh = np.asarray(Image.open(os.path.join(sheets, "Shape.png")))
    gr = np.asarray(Image.open(os.path.join(sheets, "Ground.png")))
    for k in range(len(ba.ROCKS)):
        y0, x0 = (k // ba.COLUMNS) * orig_cell, (k % ba.COLUMNS) * orig_cell
        dh, dn, dg = max_seam_diff(sh[y0:y0 + orig_cell, x0:x0 + orig_cell], gr[y0:y0 + orig_cell, x0:x0 + orig_cell], orig_cell, orig_gutter)
        if dh > 2 or dn > 4 or dg > 4:
            bad.append("sheet rock %d (%s) breaks octahedral seam/gutter: dh=%d dn=%d dground=%d" % (k, ba.ROCKS[k]["name"], dh, dn, dg))

ba.CELL, ba.GUTTER, ba.SUPER = 128, 4, 1
for k in (4, 9):
    sh, gr = ba.bake(k)
    dh, dn, dg = max_seam_diff(sh, gr, ba.CELL, ba.GUTTER)
    if dh > 2 or dn > 4 or dg > 4:
        bad.append("bake(%d) (%s) breaks octahedral seam/gutter: dh=%d dn=%d dground=%d" % (k, ba.ROCKS[k]["name"], dh, dn, dg))

print(json.dumps(bad))
"""


def t_octahedral_seams(python):
    """Loose stones and hull blurs wrap across all octahedral edges, corners and gutters."""
    if not python:
        return []
    r = subprocess.run([python, "-c", SEAM_CHECK, os.path.join(PART, "Tools"), SHEETS], capture_output=True, text=True, timeout=1800)     # danger: a hang holds the suite; 120 s cut it on a busy machine
    if r.returncode:
        return ["seam check failed: " + (r.stderr or r.stdout).strip().splitlines()[-1]]
    return json.loads(r.stdout.strip().splitlines()[-1])


def t_bench_compile(f):
    """bench_world_asteroids.py --compile omits backend='egl' on Windows and resolves an existing relative --shader path."""
    import contextlib, io, types
    ns = {"__file__": BENCH, "__name__": "bench_compile_test"}
    exec(compile(f["bench"], BENCH, "exec"), ns)
    bad = []

    def run_compile(argv, fake_nt=False, cwd=None):
        got = {"ctx_kw": None, "frag": None}

        class FakeCtx:
            def program(self, vertex_shader, fragment_shader):
                got["frag"] = fragment_shader
                return object()

        def make_ctx(**kw):
            got["ctx_kw"] = kw
            if fake_nt and "backend" in kw:
                raise ValueError("backend %r not available on Windows" % kw["backend"])
            return FakeCtx()

        fake_gl = types.SimpleNamespace(create_standalone_context=make_ctx)
        old_gl, old_argv, old_name, old_cwd = sys.modules.get("moderngl"), sys.argv, ns["os"].name, os.getcwd()
        try:
            sys.modules["moderngl"] = fake_gl
            sys.argv = argv
            if fake_nt:
                ns["os"].name = "nt"
            if cwd:
                os.chdir(cwd)
            with contextlib.redirect_stdout(io.StringIO()):
                ns["main"]()
            return got, None
        except Exception as e:
            return got, "%s: %s" % (type(e).__name__, e)
        finally:
            if old_gl is None:
                sys.modules.pop("moderngl", None)
            else:
                sys.modules["moderngl"] = old_gl
            sys.argv = old_argv
            ns["os"].name = old_name
            os.chdir(old_cwd)

    got_nt, err_nt = run_compile([BENCH, "--compile"], fake_nt=True)
    if err_nt or (got_nt["ctx_kw"] or {}).get("backend") == "egl":
        bad.append("--compile on Windows passed egl or failed: kw=%r err=%s" % (got_nt["ctx_kw"], err_nt))
    with tempfile.TemporaryDirectory() as td:
        rel = "local_copy.frag.glsl"
        with open(os.path.join(td, rel), "w", encoding="utf-8") as fh:
            fh.write("// sentinel_relative_shader\n")
        got_rel, err_rel = run_compile([BENCH, "--compile", "--shader", rel], cwd=td)
        if err_rel or "sentinel_relative_shader" not in (got_rel["frag"] or ""):
            bad.append("--compile with relative --shader failed: err=%s" % err_rel)
    return bad


def t_dll_built_from_source():
    rows = [l.split() for l in read(DLL + ".srchash").splitlines() if l.strip()]
    with open(DLL, "rb") as fh:
        if [r[2] for r in rows if r[:2] == ["#", "dll:"]] != [hashlib.sha256(fh.read()).hexdigest()]:
            return ["the committed DLL is not the one its .srchash stamped"]
    have, bad = {os.path.basename(r[1]): r[0] for r in rows if r[0] != "#"}, []
    for n in (CODE, MOD, LOOK, LINE, FX, "RM_WorldZoom.cs", "RM_WorldZoomKernel.cs"):
        with open(os.path.join(SRC, n), "rb") as fh:
            if have.get(n) != hashlib.sha256(fh.read()).hexdigest():
                bad.append("the DLL was not built from this %s: run winbuild.py" % n)
    return bad


# ---------------------------------------------------------------- the light: the real shader is drawn
BARS = (  # (reading, what must hold, what is wrong when it does not)
    ("lean_free", lambda v: v > 0.25, "the light does not lie on the side of the sun"),
    ("lean_turned_camera", lambda v: v > 0.10, "the light leaves the side of the sun when the camera turns"),
    ("lean_tiny", lambda v: v > 0.20, "a far rock of 20 pixels shows no lit side"),
    ("full", lambda v: 0.30 < v < 0.70, "the lit side is too dark, or burnt out"),
    ("dark", lambda v: 0.012 < v < 0.06, "the dark side is not nearly black, or it is a hole"),
    ("specks_past_the_shadow_edge", lambda v: v < 0.13, "ground throws no shadow: light stands in places that a ridge hides from the sun"),
    ("behind_the_planet", lambda v: v[0] < 0.5 * v[2] and v[0] < v[1] < v[2], "the shadow of the planet does not fall on a rock, or it has a hard edge"),
    ("found_in_shadow", lambda v: v > 0.015, "a rock in the shadow of the planet cannot be found"),
    ("seen_through_the_planet", lambda v: v < 0.005, "a rock is seen through the planet"),
    ("past_the_edge", lambda v: v < 0.01, "there is a line or a glow round a rock that nobody chose"),
    ("halo", lambda v: v > 0.015, "a chosen rock has no light round it"),
    ("night_one_side", lambda v: v > 1.5, "from the night side a rock has no lit side: it looks like a hole, or like an empty ring"),
    ("marked_lighter", lambda v: v > 1.12, "a rock that can be flown to is as dark as the rubble round it"),
    ("marked_past_the_edge", lambda v: v < 0.01, "a rock that can be flown to has a ring of light round it: it looks like an empty ring"),
    ("least_unlike", lambda v: v > 0.04, "two of the shapes look alike"),
    ("shadow_on_the_land", lambda v: v > 0.015, "a rock before the globe throws no shadow away from the sun: it lies in the land like a hole or an island"),
    ("no_shadow_in_the_sky", lambda v: v < 0.002, "a rock beside the globe throws a shadow on the sky"),
    ("dark_side_over_the_land", lambda v: v[1] > 1.6 * v[0] and v[1] < 0.2, "the dark side of a rock over the land is a black hole, or it is no dark side any more"),
)


def drawn(python, fragment):
    """-> readings of the shader with this text, or raises with what the bench said."""
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, FRAG)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(fragment)
        env = {k: v for k, v in os.environ.items() if k != "GALLIUM_DRIVER"}
        r = subprocess.run([python, BENCH, "--check", "--shader", p], capture_output=True, text=True, env=env)
    if r.returncode:
        raise RuntimeError((r.stderr or r.stdout).strip().splitlines()[-1])
    return json.loads(r.stdout.strip().splitlines()[-1])


def held(v, *names):
    """What is wrong with these readings; v is None when nothing could be drawn, and main() says that by itself."""
    return [] if v is None else ["%s (%s = %s)" % (wrong, n, v[n]) for n, holds, wrong in BARS if n in names and not holds(v[n])]


def t_lit_side_to_the_sun(v):
    return held(v, "lean_free", "lean_turned_camera", "lean_tiny")


def t_dark_side_is_dark(v):
    return held(v, "full", "dark", "specks_past_the_shadow_edge")


def t_shadow_of_the_planet(v):
    return held(v, "behind_the_planet", "found_in_shadow")


def t_behind_the_planet_is_hidden(v):
    return held(v, "seen_through_the_planet")


def t_no_outline(v):
    return held(v, "past_the_edge", "halo")


def t_solid_at_night(v):
    return held(v, "night_one_side", "marked_lighter", "marked_past_the_edge")


def t_no_two_alike(v):
    return held(v, "least_unlike")


def t_stands_over_the_land(v):
    return held(v, "shadow_on_the_land", "no_shadow_in_the_sky", "dark_side_over_the_land")


LIGHT_MUTANTS = (  # (reading that must go red, old, new)
    ("lean_free", "sun = -normalize(", "sun = normalize("),
    ("lean_turned_camera", "s = turnBack(sun, turn);", "s = turnBack(vec3(0.0, 0.0, 1.0) * r, turn);"),
    ("dark", "* below + vec3(0.0100, 0.0128, 0.0175)", "* below + vec3(0.25)"),
    ("dark", "light *= 0.80;", "light *= 0.02;"),
    ("full", "vec3(3.10, 2.92, 2.66)", "vec3(0.6)"),
    ("specks_past_the_shadow_edge", "if (open > 0.0)", "if (false)"),
    ("behind_the_planet", "max(smoothstep(0.975, 1.035, off), step(0.0, day))", "1.0"),
    ("seen_through_the_planet", "if (along > toMid)", "if (false)"),
    ("past_the_edge", "    light *= whole;", "    light *= whole; light += (1.0 - whole) * exp(-away / 0.1) * 0.2;"),
    ("halo", "vHalo.a > 0.003 &&", "false &&"),
    ("night_one_side", "side = smoothstep(-0.15, 0.95, dot(n, glowWay));", "side = 0.7;"),
    ("marked_lighter", "float mark = step(4.0, mod(vOre.w, 8.0)) * vHalo.a;", "float mark = 0.0;"),
    ("marked_past_the_edge", " && step(4.0, mod(vOre.w, 8.0)) < 0.5)", ")"),
    ("least_unlike", "which = floor(vStone.w)", "which = 0.0"),
    ("shadow_on_the_land", "aside * 0.42", "aside * -0.42"),
    ("no_shadow_in_the_sky", "(1.0 - smoothstep(Planet - 1.0, Planet, miss)) * step(along, toMid)", "1.0"),
    ("dark_side_over_the_land", "* hollow * land * (1.0", "* hollow * 0.0 * (1.0"),
)

MUTANTS = (  # (the check that must go red, file, old, new)
    (t_the_game_keeps_its_own, CODE, "=> On && IsRock(o);", "=> On;"),
    (t_the_game_keeps_its_own, CODE, "&& !failed", ""),
    (t_the_game_keeps_its_own, CODE, "inIcons && __result != 0f && Ours(wo)", "inIcons && __result != 0f"),
    (t_the_game_keeps_its_own, CODE, "if (!Ours(o) ||", "if ("),
    (t_the_game_keeps_its_own, CODE, ", finalizer: M(nameof(IconsFinalizer))", ", postfix: M(nameof(IconsFinalizer))"),
    (t_the_game_keeps_its_own, CODE, "if (!RM_WorldLooks.CanDraw) return;", ""),
    (t_ships_on_and_switches, MOD, "public static bool worldAsteroids = true;", "public static bool worldAsteroids;"),
    (t_ships_on_and_switches, MOD, 'Scribe_Values.Look(ref worldAsteroids, "worldAsteroids", true);', ""),
    (t_ships_on_and_switches, MOD, "ref RM_BiomesSettings.worldAsteroids", "ref RM_BiomesSettings.worldEffectsOn"),
    (t_ships_on_and_switches, LOOK, "RM_WorldAsteroids.Patch(harmony);", ""),
    (t_the_line_stands_still, CODE, "Quaternion q = r.loose ? ", "Quaternion q = true ? "),
    (t_the_line_stands_still, CODE, "loose = !RM_AsteroidLine.InLine(o)", "loose = true"),
    (t_the_same_rock_after_a_load, CODE, "Gen.HashCombineInt(o.ID, ", "Gen.HashCombineInt(Time.frameCount, "),
    (t_the_same_rock_after_a_load, CODE, "if (now == drawnRocks && drawnWorld == Find.WorldObjects) return;", "if (now == drawnRocks) return;"),
    (t_one_set_of_numbers, FRAG, "Low = 0.15", "Low = 0.20"),
    (t_one_set_of_numbers, FRAG, "Gutter = 8.0", "Gutter = 4.0"),
    (t_one_set_of_numbers, CODE, "const int Rocks = 10", "const int Rocks = 6"),
    (t_a_row_is_whole, "rows", "<li>MineableGold</li>", "<li>MineableSilver</li>"),
    (t_a_row_is_whole, "rows", "<shapes><li>5</li>", "<shapes><li>12</li>"),
    (t_a_row_is_whole, "rows", "<ores><li>MineableSteel</li></ores>", ""),
    (t_drawn_in_its_place, CODE, "queue = 3705", "queue = 3547"),
    (t_drawn_in_its_place, "def", "<blendSrcFactor>One</blendSrcFactor>", "<blendSrcFactor>SrcAlpha</blendSrcFactor>"),
    (t_drawn_in_its_place, FRAG, "sampler2D _Ground;", "sampler2D _Floor;"),
    (t_drawn_in_its_place, FRAG, "        float lit = max(smoothstep(0.975, 1.035, off), step(0.0, day));", "        float a = length(at), lit = day < 0.0 ? 0.0 : 1.0;"),
    (t_drawn_in_its_place, FRAG, "(1.0 - smoothstep(1.25, 1.62, 1.0 + away))", "smoothstep(1.62, 1.25, 1.0 + away)"),
    (t_comes_with_the_height, CODE, "(float)RM_WorldZoomKernel.Space(r.depth));", "PlanetLayer.Selected == r.o.Tile.Layer ? 1f : 0.3f);"),
    (t_none_over_the_ground, CODE, "InverseLerp(100f, 106f,", "InverseLerp(0f, 1f,"),
    (t_none_over_the_ground, CODE, "if (halo.a <= 0f && share < 0.5f) show *=", "if (halo.a <= 0f && share < 0.2f) show *="),
    (t_the_sheets_ship, CODE, 'Sheet("Shape")', 'Sheet("Shapes")'),
    (t_the_sheets_ship, CODE, "linear: true", "linear: false"),
    (t_live_proof_restores_belt, LIVE, 'ask(BELT, "Switch", "on", "true")', ""),
    (t_bench_compile, "bench", 'require=450, **({} if os.name == "nt" else {"backend": "egl"})', 'backend="egl", require=450'),
    (t_bench_compile, "bench", ')), shader); print("the shader compiles")', ')), o.shader); print("the shader compiles")'),
)


def main():
    f = load()
    checks = (t_the_game_keeps_its_own, t_ships_on_and_switches, t_the_line_stands_still, t_the_same_rock_after_a_load, t_one_set_of_numbers, t_a_row_is_whole,
              t_drawn_in_its_place, t_comes_with_the_height, t_none_over_the_ground, t_the_sheets_ship, t_live_proof_restores_belt, t_bench_compile)
    bad = [(c.__name__, w) for c in checks for w in c(f)] + [("t_dll_built_from_source", w) for w in t_dll_built_from_source()]
    if not bad:
        for check, name, old, new in MUTANTS:
            if old not in f[name]:
                bad.append(("mutants", "%s: %r is not in the file: update the fault" % (name, old)))
            elif not check(dict(f, **{name: f[name].replace(old, new)})):
                bad.append(("mutants", "%s stays green with a fault in %s (%r)" % (check.__name__, name, old)))
    python = next((p for p in PYTHONS if os.path.exists(p) and subprocess.run([p, "-c", "import moderngl, numpy, PIL"], capture_output=True).returncode == 0), None)
    bake_python = next((p for p in PYTHONS if os.path.exists(p) and subprocess.run([p, "-c", "import numpy, scipy, PIL"], capture_output=True).returncode == 0), None)
    if not bake_python:
        print("UNMEASURED t_octahedral_seams: no Python with numpy, scipy and Pillow")
    elif not all(os.path.exists(x) for x in (os.path.join(SHEETS, "Shape.png"), os.path.join(PART, "Tools", "asteroid_stone", "stone.png"))):
        print("UNMEASURED t_octahedral_seams: this clone holds no picture sheets")
    else:
        bad += [("t_octahedral_seams", w) for w in t_octahedral_seams(bake_python)]
    of_light = (t_lit_side_to_the_sun, t_dark_side_is_dark, t_shadow_of_the_planet, t_behind_the_planet_is_hidden, t_no_outline, t_solid_at_night, t_no_two_alike, t_stands_over_the_land)
    readings = None
    if not python or not os.path.exists(os.path.join(SHEETS, "Shape.png")):
        print("UNMEASURED %s: %s; every other check counts" % (", ".join(c.__name__ for c in of_light),
              "no Python with moderngl, numpy and Pillow" if not python else "this clone holds no picture sheets"))
        said = "the light not measured"
    else:
        said = "%d readings of the light, %d faults planted in it" % (len(BARS), len(LIGHT_MUTANTS))
        readings = drawn(python, f[FRAG])
    wrong = [(c.__name__, w) for c in of_light for w in c(readings)]
    bad += wrong
    for name, old, new in LIGHT_MUTANTS if readings and not wrong else ():
        if old not in f[FRAG]:
            bad.append(("mutants", "%r is not in the shader: update the fault" % old))
            continue
        faulty = drawn(python, f[FRAG].replace(old, new))
        if not any("(%s = " % name in w for c in of_light for w in c(faulty)):
            bad.append(("mutants", "the reading %s stays green with the fault %r" % (name, new)))
    for n, w in bad:
        print("FAIL %s: %s" % (n, w))
    print("RESULT: %s (%d checks, %d planted faults; %s)" % ("FAIL" if bad else "PASS", len(checks) + 1 + (1 if bake_python else 0) + (len(of_light) if readings else 0), len(MUTANTS), said))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
