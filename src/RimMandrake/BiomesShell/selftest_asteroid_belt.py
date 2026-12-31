#!/usr/bin/env python3
"""Offline check of the belt of rubble round the terminator. Page: design/specs/2026-12-30-asteroid-line/belt.md.

RM_AsteroidBeltKernel.cs itself is compiled (dotnet.exe) and run with the numbers of RM_AsteroidLine.xml, and this file measures where the pieces lie. The
shaders are drawn by bench_world_asteroids.py (moderngl). Faults planted in each file must turn a check red, or the check is blind.
What it cannot see: the picture of the game, clicks and cost (prove_asteroid_belt_live.py).

Exit 0 PASS, 1 FAIL, 2 UNMEASURED (no dotnet.exe on this machine). Without a Python with moderngl the drawn checks say UNMEASURED and the rest counts.
"""
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import belt_pieces as bp  # noqa: E402
import selftest_world_asteroids as rocks_test  # noqa: E402

SRC, V17 = os.path.join(HERE, "Source"), os.path.join(os.path.dirname(HERE), "TerminalBiomes", "1.7")
KERNEL, GAME, MOD, LOOK, ROCKS, LINE = "RM_AsteroidBeltKernel.cs", "RM_WorldBelt.cs", "RM_BiomesMod.cs", "RM_WorldLook.cs", "RM_WorldAsteroids.cs", "RM_AsteroidLine.cs"
SEA, VERT, DUST, FRAG = "RM_WorldSeaLooks.cs", "RM_WorldAsteroidBelt.vert.glsl", "RM_WorldAsteroidDust.frag.glsl", "RM_WorldAsteroid.frag.glsl"
read = rocks_test.read
WAY = (1, 0, 1)                                                   # a way to look at the belt, for the order of the rocks


def load():
    f = {n: read(os.path.join(SRC, n)) for n in (KERNEL, GAME, MOD, LOOK, ROCKS, LINE, SEA)}
    f.update({n: read(os.path.join(V17, "Shaders", n)) for n in (VERT, DUST, FRAG)})
    f["def"] = read(bp.DEF)
    f["shaders"] = read(os.path.join(V17, "Defs", "ShaderDefs", "RM_WorldAsteroidBelt.xml"))
    return f


def run(f):
    n = bp.numbers(f["def"])
    o = bp.run(bp.rows(n, order=WAY + (420,)), f[KERNEL])
    o["thin"] = bp.run(bp.rows(n, 0.4), f[KERNEL])
    o["n"] = n
    return o


# ------------------------------------------------------------------------------------------ on what the kernel gave
def pieces(o, *kinds):
    return [p for k in kinds for p in o[k]]


def t_thousands_of_all_sizes(o):
    s, bad = sorted(p[3] for p in o["rocks"]), []
    if len(s) < 3000 or len(o["gravel"]) < len(s):
        bad.append("%d rocks and %d pieces of gravel: too few for a belt" % (len(s), len(o["gravel"])))
    if s[-1] < 6 * s[0] or not 0.02 * len(s) < sum(x > 3 * s[0] for x in s) < 0.5 * len(s):
        bad.append("the rocks are not of all sizes with fewer large ones (%.2f to %.2f)" % (s[0], s[-1]))
    if len({int(p[7]) for p in o["rocks"]}) != len(o["n"]["shapes"]):
        bad.append("not each shape is used")
    return bad


def t_smaller_than_an_asteroid(o):
    small, most = float(re.search(r"sizeSmall = ([\d.]+)f", o["f"][ROCKS])[1]), max(p[3] for p in o["rocks"])
    return ["scenery of %.1f is as large as an asteroid that one can fly to (from %.1f)" % (most, small)] if most > 0.75 * small else []


def t_round_the_terminator(o):
    bad = []
    for who, kinds, ring in (("rubble", ("rocks", "gravel"), "rocks"), ("dust", ("dust",), "dust")):
        off = sorted(abs(math.degrees(math.atan2(p[2], math.hypot(p[0], p[1])))) for p in pieces(o, *kinds))
        if not (off[len(off) // 2] < 3 and off[-1] < 14):
            bad.append("the %s does not follow the terminator: half of it within %.1f degrees, all within %.1f" % (who, off[len(off) // 2], off[-1]))
        turn = {int(math.degrees(math.atan2(p[1], p[0])) // 15) for p in o[ring]}
        if len(turn) != 24:
            bad.append("the ring is not closed: %d of 24 parts hold %s" % (len(turn), ring))
    return bad


def t_clear_of_rings_and_planet(o):
    r = [(math.sqrt(p[0] ** 2 + p[1] ** 2 + p[2] ** 2), p[3]) for p in pieces(o, "rocks", "gravel")]
    r += [(math.sqrt(p[0] ** 2 + p[1] ** 2 + p[2] ** 2), 0.0) for p in o["dust"]]      # dust by its middle: its square is soft and wide
    inner, ring = min(a - s for a, s in r), float(re.search(r"ringInner = ([\d.]+)f", read(os.path.join(SRC, "RM_WorldEffects.cs")))[1]) * 100
    outer = max(a + s for a, s in r)
    return ["the belt goes from %.1f to %.1f: the planet ends at 100 and the broken rings begin at %.0f" % (inner, outer, ring)] if inner < 110 or outer >= ring else []


def t_rough_with_knots_and_gaps(o):
    """Read from the places themselves, in 120 parts of 3 degrees, as an eye sees them."""
    many = [0] * 120
    for p in o["rocks"]:
        many[int(math.degrees(math.atan2(p[1], p[0])) % 360 // 3)] += 1
    mean, bad = len(o["rocks"]) / 120, []
    holes = sum(many[i] < 0.35 * mean and many[i - 1] >= 0.35 * mean for i in range(120))
    knots = sum(many[i] > 1.8 * mean and many[i - 1] <= 1.8 * mean for i in range(120))
    if holes < 3 or knots < 3:
        bad.append("%d gaps and %d knots: the ring is even" % (holes, knots))
    if max(many) > 0.08 * len(o["rocks"]):
        bad.append("one place holds %.0f%% of all rocks" % (100 * max(many) / len(o["rocks"])))
    wide = []
    for k in range(24):
        z = sorted(p[2] for p in o["gravel"] if int(math.degrees(math.atan2(p[1], p[0])) % 360 // 15) == k)
        wide.append((z[len(z) * 9 // 10] - z[len(z) // 10], z[len(z) // 2]))
    if max(w for w, _ in wide) < 2 * min(w for w, _ in wide):
        bad.append("the belt is as thick everywhere")
    if max(m for _, m in wide) - min(m for _, m in wide) < 4:
        bad.append("the belt does not rise and fall")
    return bad


def t_the_slider_only_adds(o):
    return ["with a thinner belt the %s are others and not fewer" % k for k in ("rocks", "gravel", "dust")
            if o["thin"][k] != o[k][:len(o["thin"][k])] or not 0.35 < len(o["thin"][k]) / len(o[k]) < 0.45]


def t_far_ones_first(o):
    order, l = [int(x) for x in o["order"][0]], math.sqrt(sum(x * x for x in WAY))
    far = [math.dist(o["rocks"][i][:3], [420 * x / l for x in WAY]) for i in order]
    return [] if sorted(order) == list(range(len(o["rocks"]))) and all(a >= b - 1e-3 for a, b in zip(far, far[1:])) else ["a far rock is drawn over a near one"]


# ------------------------------------------------------------------------------------------ on the text of the game side
def body(f, start, file=GAME):
    return rocks_test.body(f, start, file)


def t_ships_on_and_switches(f):
    m, reset, bad = f[MOD], f[MOD].split("public static void ResetWorldLook()")[1].split("}")[0], []
    for name, kind, value in (("asteroidBelt", "bool", "true"), ("asteroidBeltDensity", "float", "1f")):
        if "public static %s %s = %s;" % (kind, name, value) not in m or 'Scribe_Values.Look(ref %s, "%s", %s);' % (name, name, value) not in m or "%s = %s;" % (name, value) not in reset:
            bad.append("%s is not shipped, saved and reset as %s" % (name, value))
    if not re.search(r"CheckboxLabeled\([^;]*ref RM_BiomesSettings\.asteroidBelt,", m) or not re.search(r"RM_BiomesSettings\.asteroidBeltDensity = [^;]*list\.SliderLabeled\(", m):
        bad.append("the settings page has no switch or no slider")
    look_search = re.search(r'SettingsKitCore\.Matches\("([^"]+)",\s*searchQuery\)\)\s*\{\s*WorldMapLookChoice\(list\);', m)
    if not look_search or any(w not in look_search[1].split() for w in ("asteroids", "belt", "rubble", "gravel", "rocks")):
        bad.append("searching Mod Settings for belt, rubble, gravel, asteroids or rocks hides the belt settings")
    if "RM_WorldBelt.Patch(harmony);" not in f[LOOK]:
        bad.append("it is never drawn")
    if "!RM_BiomesSettings.asteroidBelt ||" not in body(f, "static void DrawPostfix") or "builtDensity != RM_BiomesSettings.asteroidBeltDensity" not in body(f, "static void Draw()"):
        bad.append("the switch or the slider does nothing")
    return bad


def t_scenery_only(f):
    s, bad = rocks_test.bare(f[GAME]), []
    if re.search(r"WorldObjectMaker|WorldObjects|Scribe_|Rand\.", s):
        bad.append("the belt touches the things of the game, the save or its dice")
    if "failed = true;" not in body(f, "static void DrawPostfix") or "if (!RM_WorldLooks.CanDraw) return;" not in body(f, "public static void Patch"):
        bad.append("a fault of the belt, or RimWorld 1.6, is not held off")
    if "!RM_AsteroidLine.SunStandsStill" not in body(f, "static void Draw()"):
        bad.append("a planet whose sun moves gets a belt round a terminator that moves away from it")
    return bad


def t_in_its_place(f):
    over = int(re.search(r"int queue = (\d+);", f[GAME])[1])
    bad = [] if 3700 < over and over + 2 < int(re.search(r"int queue = (\d+);", f[ROCKS])[1]) else ["the belt is not drawn over the clouds of the game and under the asteroids that one can fly to"]
    both = {d.findtext("defName"): d.find("shaderProgram") for d in ET.fromstring(f["shaders"].encode())}
    want = {"RM_WorldAsteroidBelt": FRAG, "RM_WorldAsteroidDust": DUST}
    for name, frag in want.items():
        p = both.get(name)
        if p is None or p.findtext("vertexShaderFileName") != VERT or p.findtext("fragmentShaderFileName") != frag or p.findtext("blendSrcFactor") != "One" or p.findtext("depthTest") != "false":
            bad.append("%s is not made of %s and %s" % (name, VERT, frag))
        if '"%s"' % name not in f[GAME]:
            bad.append("no part of the belt wears %s" % name)
    for t in (f[VERT], f[DUST]):
        if re.search(r"^\s*(?:float|vec\d|int|bool) [^;(]*(?:\([^;]*\)[^;(]*)*, \w+ = \w+ < ", rocks_test.bare(t), re.M):
            bad.append("the compiler of the game reads `, a = b < c` as a template and refuses the shader")
    for w in re.findall(r'PropertyToID\("(_\w+)"\)', f[GAME]):
        if not re.search(r"\b%s;" % w, f[FRAG]) or not re.search(r"\b%s;" % w, f[DUST]):
            bad.append("the C# sets %s, which a shader does not have" % w)
    return bad


def t_faint_over_the_ground(f):
    s = body(f, "static void Draw()")
    v = {k: float(re.search(r"%s = ([\d.]+)f" % k, f[GAME])[1]) for k in ("groundFar", "groundGlobe")}
    if "Mathf.Lerp(groundFar * Mathf.InverseLerp(275f, 400f, eye.magnitude), 1f, orbital)" not in s or "Mathf.Lerp(groundGlobe, 1f, orbital)" not in s or v["groundFar"] > 0.5 or v["groundGlobe"] > 0 or "new Vector4(share, globe" not in f[GAME]:
        return ["the rubble hides the towns at the edge of day while the player looks at the ground"]
    if "orbital = PlanetLayer.Selected == orbit ? 1f : RM_WorldZoom.Orbit(RM_WorldZoom.Height)" not in s:
        return ["the rubble comes at once when the wheel changes from the ground to the orbit"]
    return []


def t_drift_without_a_jump(f):
    turns = bp.numbers(f["def"])["turnsInTwoHours"]
    bad = [] if re.fullmatch(r"\d", turns) else ["%s turns: the belt jumps when the clock starts again" % turns]
    if "RM_WorldSeaLooks.Now / RM_WorldSeaLooks.ClockTurn * 360f * def.belt.turnsInTwoHours" not in f[GAME] or "% ClockTurn" not in f[SEA]:
        bad.append("the belt does not turn by whole turns of the clock")
    if "Quaternion.AngleAxis(turn, Vector3.forward)" not in f[GAME] or "Quaternion.LookRotation(sun," not in f[GAME]:
        bad.append("the belt does not turn about the line to the sun: it leaves the terminator")
    return bad


# ------------------------------------------------------------------------------------------ on what the shaders draw
DRAW = r"""
import json, sys; sys.path.insert(0, sys.argv[1]); import numpy as np, bench_world_asteroids as w
w.SHADERS = sys.argv[2]
b = w.Bench(w.SHEETS); np_ = b.np; out = {}
# one large rock, once as an asteroid and once as a piece of the belt: the same picture
at, eye = np.array([0, 130., 0]), np.array([300., 130, 60]); n = (eye - at) / np.linalg.norm(eye - at); right = np.cross([0, 1, 0], n); right /= np.linalg.norm(right); up = np.cross(n, right)
look = b.looks["Common"]; turn = [.3, .5, .1]
def piece(at, size, strength=1.0, dust=False):
    c = np.zeros((1, 4, 23), "f4"); c[:, :, :3] = at; c[:, :, 7:9] = [(-1, -1), (1, -1), (1, 1), (-1, 1)]; c[:, :, 9] = size; c[:, :, 10] = strength; c[:, :, 11:14] = turn
    c[:, :, 15:18] = look["stone"]; c[:, :, 18] = 3; c[:, :, 19:22] = look["ore"]; c[:, :, 22] = look["much"] * .98
    b.kinds = {"dust" if dust else "rocks": (np.array([at]), b.ctx.buffer(c.tobytes()))}
b.belt_programs = {k: w.program(b.ctx, f, "RM_WorldAsteroidBelt.vert.glsl") for k, f in (("dust", "RM_WorldAsteroidDust.frag.glsl"), ("rocks", "RM_WorldAsteroid.frag.glsl"))}
def shot(rocks=(), planet=False, eye=eye, right=right, up=up, focal=3000., wide=240): return b.draw(list(rocks), eye, right, up, (wide, wide), planet=planet, focal=focal).astype(float) / 255
empty = shot(); piece(at, 6.0); belt = shot(); b.kinds = None
rock = shot([dict(at=at, turn=np.array(turn), look=look, shape=3, size=6.0, halo=[0] * 4, lamp=0, least=0)])
out["same_rock"] = [float(np.abs(rock - empty).mean()), float(np.abs(rock - belt).mean())]
# gravel from afar: thinner than a pixel, it gives less light and not a dot of full light
def far(size, eye=np.array([0., 0, -1100.]), at=(100., 90, 0), dust=False, strength=1.0):
    piece(np.array(at), size, strength, dust); im = shot(planet=True, eye=eye, right=np.array([-1., 0, 0]), up=np.array([0, 1., 0]), focal=2500., wide=900); b.kinds = None
    return float(np.abs(im - shot(planet=True, eye=eye, right=np.array([-1., 0, 0]), up=np.array([0, 1., 0]), focal=2500., wide=900)).sum())
out["gravel"] = [far(x) for x in (0.1, 0.2, 1.2)]
before, behind = (0., 0, -130.), (0., 0, 130.)
out["veil"] = []
for veil in ((1, 1), (1, 0.3), (1, 0), (0, 1)): b.veil = veil; out["veil"].append([far(3.0, at=before), far(9.0, at=before, dust=True), far(3.0)])
b.veil = (1, 1); out["behind"] = [far(3.0, at=behind), far(9.0, at=behind, dust=True)]
out["dust"] = [far(9.0, dust=True), far(9.0, dust=True, strength=0.3)]
print(json.dumps(out))
"""


def drawn(python, f):
    with tempfile.TemporaryDirectory() as d:
        for n in os.listdir(os.path.join(V17, "Shaders")):
            with open(os.path.join(d, n), "w", encoding="utf-8") as h:
                h.write(f.get(n) or read(os.path.join(V17, "Shaders", n)))
        env = {k: v for k, v in os.environ.items() if k != "GALLIUM_DRIVER"}
        r = subprocess.run([python, "-c", DRAW, HERE, d], capture_output=True, text=True, env=env)
    if r.returncode:
        raise RuntimeError((r.stderr or r.stdout).strip()[-600:])
    return json.loads(r.stdout.strip().splitlines()[-1])


def t_the_same_light_as_an_asteroid(v):
    there, off = v["same_rock"]
    return [] if there > 0.005 and off < 0.05 * there else ["a piece of the belt is not lit as an asteroid is (%.4f of %.4f differs)" % (off, there)]


def t_far_gravel_thins_out(v):
    a, b, c = v["gravel"]
    return [] if 0 < a < 0.4 * b and b < 0.4 * c else ["from afar gravel shines as large as a rock: %s" % v["gravel"]]


def t_hidden_and_veiled(v):
    whole, part, none, off = v["veil"]
    bad = ["%s behind the planet is seen" % n for n, x in zip(("a rock", "dust"), v["behind"]) if x > 0.02]
    if not (0 < part[0] < 0.6 * whole[0] and 0 < part[1] < 0.8 * whole[1] and max(none[:2]) < 0.02 and abs(part[2] - whole[2]) < 0.02 * whole[2] and max(off) < 0.02):
        bad.append("the veil over the globe does not hold: %s" % v["veil"])
    if not 0 < v["dust"][1] < 0.6 * v["dust"][0]:
        bad.append("dust does not get thinner with its strength")
    return bad


def t_dll_built_from_source(dll=None):
    """dll: the bytes of the DLL, by default those of the committed one."""
    import hashlib
    rows = [r.split() for r in read(rocks_test.DLL + ".srchash").splitlines() if r.strip()]
    if dll is None:
        with open(rocks_test.DLL, "rb") as fh:
            dll = fh.read()
    have = {os.path.basename(r[1]): r[0] for r in rows if r[0] != "#"}
    out = [] if [r[2] for r in rows if r[:2] == ["#", "dll:"]] == [hashlib.sha256(dll).hexdigest()] else ["the committed DLL is not the one its .srchash stamped"]
    for n in (KERNEL, GAME, MOD, LOOK, ROCKS, LINE, SEA):
        with open(os.path.join(SRC, n), "rb") as fh:
            if have.get(n) != hashlib.sha256(fh.read()).hexdigest():
                out.append("the DLL was not built from this %s: run winbuild.py" % n)
    return out


def t_each_kind_is_drawn(f):
    """RimWorld 1.7 draws only the first submesh. The rocks stood in the other ones once: 8,000 in the count, none in the picture. The live proof looks at the picture."""
    g, show = f[GAME], body(f, "static void Show(")
    ok = "subMeshCount" not in g and "SetTriangles(p.corners[order], 0, false)" in show and "null, 0, (MaterialPropertyBlock)null)" in show and "p.way = order;" in show and "part.way = -1;" in g
    bad = [] if ok else ["a kind of piece is not in the first submesh, or keeps the order of an older camera or mesh"]
    draw = body(f, "static void Draw()")
    if "Vector3 from = Quaternion.Inverse(lie) * eye.normalized;" not in draw or "if (Vector3.Dot(ways[i], from) > Vector3.Dot(ways[way], from)) way = i;" not in draw \
            or "Show(rocks, at, way);" not in draw:
        bad.append("the rocks are not put in the order of the side that the camera looks from: far rocks are drawn over near ones")
    return bad


def t_a_flyable_one_stands_out(f):
    """In the dark a dark asteroid lay unseen between dark rubble: the light of the night on each has the colour of its ore, and only while there is rubble."""
    g = f[ROCKS]
    day, night = (float(re.search(r"\b%s = ([\d.]+)f" % k, g)[1]) for k in ("markDay", "markNight"))
    mark = body(f, "static Color Mark(", ROCKS)
    ok = 0 < day <= 0.2 and 0.6 <= night <= 1.0 and "Mathf.Lerp(markNight, markDay, 0.5f + 0.5f * day)" in mark and "r.ore" in mark and \
        "bool marked = halo.a <= 0f && RM_BiomesSettings.asteroidBelt;" in g and "if (marked) halo = Mark(r, Vector3.Dot((eye - r.at).normalized, sun));" in g and "(marked ? 4f : 0f)" in g
    return [] if ok else ["an asteroid that one can fly to is as dark as the rubble round it, or shines where there is none"]


def t_live_proof_card_share():
    """card_share(seconds) keeps the full frame-count window and returns None when nvidia-smi is missing or fails."""
    import types
    import prove_asteroid_belt_live as live_proof
    bad = []
    real_run, real_time, real_sleep = live_proof.subprocess.run, live_proof.time.time, live_proof.time.sleep
    try:
        for label, runner, want in (
            ("missing", lambda *a, **k: (_ for _ in ()).throw(FileNotFoundError("no nvidia-smi")), None),
            ("nonzero", lambda *a, **k: types.SimpleNamespace(returncode=1, stdout=""), None),
            ("ok", lambda *a, **k: types.SimpleNamespace(returncode=0, stdout="42, 2100\n"), 42.0),
        ):
            now, slept = [100.0], []
            live_proof.subprocess.run = runner
            live_proof.time.time = lambda: now[0]
            live_proof.time.sleep = lambda s: (slept.append(s), now.__setitem__(0, now[0] + s))
            try:
                got = live_proof.card_share(5.0)
            except Exception as e:
                bad.append("card_share(%s) raised %s: %s" % (label, type(e).__name__, e))
                continue
            if got != want:
                bad.append("card_share(%s) returned %r, want %r" % (label, got, want))
            if sum(slept) < 4.9:
                bad.append("card_share(%s) only waited %.2fs of a 5.0s frame-count window" % (label, sum(slept)))
    finally:
        live_proof.subprocess.run, live_proof.time.time, live_proof.time.sleep = real_run, real_time, real_sleep
    return bad


SKIP = "for (int skip = 0; skip < 3; skip++) dice.Bell();"      # in the kernel, where a piece that broke off no other has its place
DUST_ALONE = "if (kind == Kind.Dust) { %s } " + SKIP
KERNEL_MUTANTS = (  # (the check that must go red, file, old, new)
    (t_round_the_terminator, KERNEL, SKIP, DUST_ALONE % "z += 60.0;"),
    (t_round_the_terminator, KERNEL, SKIP, DUST_ALONE % "x = Math.Abs(x);"),
    (t_clear_of_rings_and_planet, KERNEL, SKIP, DUST_ALONE % "x *= 0.7; y *= 0.7;"),
    (t_clear_of_rings_and_planet, KERNEL, SKIP, DUST_ALONE % "x *= 1.3; y *= 1.3;"),
    (t_thousands_of_all_sizes, "def", "<gravel>14000<", "<gravel>90<"),
    (t_thousands_of_all_sizes, KERNEL, "-1.0 / power)", "-0.01 / power)"),
    (t_smaller_than_an_asteroid, "def", "<rockMost>2.9<", "<rockMost>5<"),
    (t_round_the_terminator, KERNEL, "z = Hold(high * (lift[i] + s * up), 2.6 * high);", "z = 60.0 * up;"),
    (t_round_the_terminator, KERNEL, "return lo + (want", "return 0.5 * lo + 0.5 * (want"),
    (t_clear_of_rings_and_planet, "def", "<wide>6<", "<wide>12<"),
    (t_clear_of_rings_and_planet, "def", "<middle>130.5<", "<middle>118<"),
    (t_rough_with_knots_and_gaps, KERNEL, "share[i + 1] = share[i] + thick[i];", "share[i + 1] = share[i] + 1.0;"),
    (t_rough_with_knots_and_gaps, KERNEL, "spread[i] = 0.28 + 0.72 * Math.Pow(0.5 + 0.5 * a[i], 1.4);", "spread[i] = 0.7;"),
    (t_rough_with_knots_and_gaps, KERNEL, "lift[i] = 0.55 * b[i];", "lift[i] = 0.0;"),
    (t_the_slider_only_adds, KERNEL, "var dice = new Dice(seed, 1 + (int)kind);", "var dice = new Dice(seed + count, 1 + (int)kind);"),
    (t_far_ones_first, KERNEL, "away[i] = -(", "away[i] = +("),
)
TEXT_MUTANTS = (
    (t_a_flyable_one_stands_out, ROCKS, "markNight = 0.95f", "markNight = 0f"),
    (t_a_flyable_one_stands_out, ROCKS, "Mathf.Lerp(markNight, markDay,", "Mathf.Lerp(markDay, markNight,"),
    (t_each_kind_is_drawn, GAME, "0, false); p.way = order;", "order, false); p.way = order;"),
    (t_each_kind_is_drawn, GAME, "part.way = -1;", ""),
    (t_each_kind_is_drawn, GAME, "> Vector3.Dot(ways[way], from)) way = i;", "< Vector3.Dot(ways[way], from)) way = i;"),
    (t_each_kind_is_drawn, GAME, "Quaternion.Inverse(lie) * eye.normalized", "lie * eye.normalized"),
    (t_ships_on_and_switches, MOD, "public static bool asteroidBelt = true;", "public static bool asteroidBelt;"),
    (t_ships_on_and_switches, MOD, 'Scribe_Values.Look(ref asteroidBeltDensity, "asteroidBeltDensity", 1f);', ""),
    (t_ships_on_and_switches, MOD, "            asteroidBeltDensity = 1f;\n", ""),
    (t_ships_on_and_switches, MOD, "asteroids belt rubble gravel rocks", ""),
    (t_ships_on_and_switches, LOOK, "RM_WorldBelt.Patch(harmony);", ""),
    (t_ships_on_and_switches, GAME, "!RM_BiomesSettings.asteroidBelt ||", ""),
    (t_scenery_only, GAME, "failed = true;", ""),
    (t_scenery_only, GAME, "|| !RM_AsteroidLine.SunStandsStill", ""),
    (t_scenery_only, GAME, "stoneLight * p.light", "stoneLight * Rand.Value"),
    (t_in_its_place, GAME, "queue = 3701", "queue = 3704"),
    (t_in_its_place, "shaders", "<fragmentShaderFileName>RM_WorldAsteroid.frag.glsl", "<fragmentShaderFileName>RM_WorldAsteroidDust.frag.glsl"),
    (t_in_its_place, DUST, "vec4 _Veil;", "vec4 _Fade;"),
    (t_faint_over_the_ground, GAME, "groundGlobe = 0f", "groundGlobe = 1f"),
    (t_faint_over_the_ground, GAME, "groundGlobe = 0f", "groundGlobe = 0.3f"),
    (t_faint_over_the_ground, GAME, "groundFar = 0.5f", "groundFar = 0.6f"),
    (t_faint_over_the_ground, GAME, "orbit ? 1f : RM_WorldZoom.Orbit(RM_WorldZoom.Height)", "orbit ? 1f : 0f"),
    (t_drift_without_a_jump, "def", "<turnsInTwoHours>1<", "<turnsInTwoHours>1.5<"),
    (t_drift_without_a_jump, GAME, "Quaternion.AngleAxis(turn, Vector3.forward)", "Quaternion.AngleAxis(turn, Vector3.up)"),
)
DRAWN_MUTANTS = (
    (t_the_same_light_as_an_asteroid, VERT, "vTurn = vec4(inUv1.xyz,", "vTurn = vec4(inUv1.yxz,"),
    (t_the_same_light_as_an_asteroid, VERT, "+ normalize(upward) * corner.y", "+ normalize(upward) * corner.x"),
    (t_far_gravel_thins_out, VERT, "* thin * thin", ""),
    (t_hidden_and_veiled, FRAG, "else seen *= mix(uMaterial._Veil.y, 1.0,", "else seen *= mix(1.0, 1.0,"),
    (t_hidden_and_veiled, DUST, "along > toMid ? 1.0 - before :", "along > toMid ? 1.0 :"),
    (t_hidden_and_veiled, DUST, "mix(1.0, uMaterial._Veil.y, before)", "1.0"),
)


def main():
    f = load()
    on_pieces = (t_thousands_of_all_sizes, t_smaller_than_an_asteroid, t_round_the_terminator, t_clear_of_rings_and_planet, t_rough_with_knots_and_gaps, t_the_slider_only_adds, t_far_ones_first)
    on_text = (t_ships_on_and_switches, t_scenery_only, t_in_its_place, t_faint_over_the_ground, t_drift_without_a_jump, t_each_kind_is_drawn, t_a_flyable_one_stands_out)
    on_picture = (t_the_same_light_as_an_asteroid, t_far_gravel_thins_out, t_hidden_and_veiled)
    try:
        o = dict(run(f), f=f)
    except SystemExit as e:
        print("RESULT: UNMEASURED, not a pass or a fail: no dotnet.exe here to run the kernel (%s)" % e)
        return 2
    bad = [(c.__name__, w) for c in on_pieces for w in c(o)] + [(c.__name__, w) for c in on_text for w in c(f)] + [("t_dll_built_from_source", w) for w in t_dll_built_from_source()] + [("t_live_proof_card_share", w) for w in t_live_proof_card_share()]
    python = next((p for p in rocks_test.PYTHONS if os.path.exists(p) and subprocess.run([p, "-c", "import moderngl, numpy, PIL"], capture_output=True).returncode == 0), None)
    if not python or not os.path.exists(os.path.join(rocks_test.SHEETS, "Shape.png")):
        print("UNMEASURED %s: no Python with moderngl, or no picture sheets in this clone; every other check counts" % ", ".join(c.__name__ for c in on_picture))
        on_picture = ()
    else:
        v = drawn(python, f)
        bad += [(c.__name__, w) for c in on_picture for w in c(v)]
    if not bad:
        for check, name, old, new in KERNEL_MUTANTS + TEXT_MUTANTS + (DRAWN_MUTANTS if on_picture else ()):
            if old not in f[name]:
                bad.append(("mutants", "%s: %r is not in the file: update the fault" % (name, old)))
                continue
            g = dict(f, **{name: f[name].replace(old, new)})
            if not check(dict(run(g), f=g) if check in on_pieces else drawn(python, g) if check in on_picture else g):
                bad.append(("mutants", "%s stays green with a fault in %s (%r)" % (check.__name__, name, old)))
        if not t_dll_built_from_source(b"an older DLL"):
            bad.append(("mutants", "t_dll_built_from_source stays green with another DLL beside the stamp"))
    for n, w in bad:
        print("FAIL %s: %s" % (n, w))
    print("RESULT: %s (%d checks, %d planted faults)" % ("FAIL" if bad else "PASS", len(on_pieces) + len(on_text) + len(on_picture) + 2,
          len(KERNEL_MUTANTS) + len(TEXT_MUTANTS) + 1 + (len(DRAWN_MUTANTS) if on_picture else 0)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
