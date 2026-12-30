#!/usr/bin/env python3
"""Offline check of the thin snow on the cold land of the world map. Page: design/specs/2026-12-30-world-map-thin-snow/boundary.md (one function per promise).

Every check runs on the files as they are and then on planted faults (MUTANTS); a fault that no check reports fails the run. What it cannot see:
how the snow looks. prove_world_thin_snow_live.py reads that in a game.

    python3 src/RimMandrake/BiomesShell/selftest_world_thin_snow.py
"""
import contextlib
import io
import json
import os
import re
import sys
import tempfile
import types
import xml.etree.ElementTree as ET

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import prove_world_thin_snow_live as proof  # noqa: E402
import world_look_colours as colours  # noqa: E402

FILES = {"looks": "WorldLooks/looks.xml", "cs": "Source/RM_WorldLooks.cs", "table": "Source/RM_WorldLookTable.cs", "mod": "Source/RM_BiomesMod.cs", "peaks": "Source/RM_WorldPeaks.cs",
         "land": "../TerminalBiomes/1.7/Shaders/RM_WorldLookGround.frag.glsl", "sea": "../TerminalBiomes/1.7/Shaders/RM_WorldLookSea.frag.glsl"}


def load():
    f = {}
    for name, path in FILES.items():
        with open(os.path.join(HERE, path), encoding="utf-8-sig") as fh:
            f[name] = fh.read().replace("\r\n", "\n")
    with open(colours.TOUCH, encoding="utf-8") as fh:
        f["touch"] = fh.read()
    return f


def bare(s):
    return re.sub(r"//.*", "", s)


def looks(f):
    return ET.fromstring(f["looks"].encode()).findall("look")


def without(f, wants):
    return ["%s no longer holds %r: %s" % (FILES[n], w, why) for n, w, why in wants if w not in bare(f[n])]


def t_the_snow_lies_on_cold_land_only(f):
    """The mean temperature of a tile decides, softly: nothing at 0 C and over it, all of it in the deep of the night. No sea carries it."""
    bad = without(f, (("cs", "g.sea[i] ? 0f : RM_ThinSnow.Cold(g.layer[i].temperature, snowFrom, snowFull)", "the cold of a tile is not its own"),
                      ("table", "(from - mean) / Math.Max(0.1f, from - full)", "bring frost_of() of world_look_colours.py in step"),
                      ("table", "return x * x * (3f - 2f * x);", "the edge of the snow is hard, or frost_of() is not in step"),
                      ("land", "frost = uMaterial._Snow.w > 0.0 ? vHigh.w : 0.0;", "snow lies where it is not cold, or at 0 %"),
                      ("land", "* smoothstep(0.0, 0.12, frost)", "the snow begins with a step")))
    bad += ["the sea has snow"] if "_Snow" in f["sea"] else []
    for look in looks(f):
        n = look.find("snow")
        if n is None:
            bad.append("%s has no <snow>" % look.get("key"))
            continue
        cold = [colours.frost_of(look, t) for t in (15, 0, -10, -25, -40, -45, -60)]
        if cold[1] != 0 or cold[-2] != 1 or cold[-1] != 1 or sorted(cold) != cold or cold[2] > 0.25:
            bad.append("%s: at 15, 0, -10, -25, -40, -45 and -60 C the cold is %s" % (look.get("key"), [round(c, 2) for c in cold]))
        if not min(colours.three(n.get("colour"))) >= 210:
            bad.append("%s: snow of the colour %s is not white" % (look.get("key"), n.get("colour")))
    return bad


def t_the_wind_leaves_it_behind_the_ridges(f):
    """More snow on the side away from the wind than on the side that faces it, more on a height and in a hollow than on a slope in the wind."""
    line = re.search(r"float here = (.*?);", f["land"])
    if not line:
        return ["the line that lays the snow is not found: this check has gone blind"]
    lay = lambda high, rise: float(np.clip(eval(line.group(1).replace("smoothstep", "s").replace("pic.a", "h"), {"s": colours.step, "h": high, "rise": rise}), 0, 1))
    lee, wind, top, hollow, slope = lay(.45, -.2), lay(.45, .2), lay(.95, 0), lay(.05, 0), lay(.45, 0)
    bad = [] if lee > 0.6 and wind == 0 and top > slope + 0.3 and hollow > slope + 0.2 else ["lee %.2f, windward %.2f, height %.2f, hollow %.2f, slope %.2f" % (lee, wind, top, hollow, slope)]
    model = open(colours.__file__, encoding="utf-8").read()
    if line.group(1).replace("smoothstep", "step").replace("pic.a", "high").replace("(0.0,", "(0,").replace("(1.0 -", "(1 -") not in model:
        bad.append("dusting() of world_look_colours.py lays the snow in another way than the shader")
    # the wind blows from the dark to the sun: upwind lies away from the sun
    return bad + without(f, (("land", "upwind = -max(0.07, 1.6 * px) * vec2(dot(wind, east), -dot(wind, cross(east, n)))", "upwind is not away from the sun"),
                             ("land", "wind = UNDER_SUN - n * dot(n, UNDER_SUN)", "the wind does not blow to the point under the sun"),
                             ("land", "UNDER_SUN = vec3(0.0, 0.0, -1.0);", "the point under the sun is not that of RM_WorldPeaks"),
                             ("land", "along = vec3(p.xy, 0.2 * p.z) / max(length(p.xy) / length(p), 0.35)", "the streaks do not run from the dark to the sun"),
                             ("land", "float al = smoothstep(0.15, 0.75, relief(amount, pic.a)), rise = pic.a - before;", "bring dusting() of world_look_colours.py in step"),
                             ("land", "drift = mix(drift, clamp(here, 0.0, 1.0), al);", "bring dusting() of world_look_colours.py in step"),
                             ("land", "slab = mix(slab, 1.0, al);", "bring dusting() of world_look_colours.py in step"),
                             ("land", "float patches = 0.5 + 0.5 * (0.60 * lookNoise(w * 0.31 + 71.0) + 0.45 * lookNoise(w * 0.83 + 83.0) + 0.25 * lookNoise(w * 2.1 + 97.0));", "bring dusting() of world_look_colours.py in step"),
                             ("land", "float where = smoothstep(uMaterial._MountainsMean.w - 0.3, uMaterial._MountainsMean.w + 0.3, patches + 0.45 * (sqrt(frost) - 1.0) + 0.16 * (uMaterial._Snow.w - 1.0));", "bring dusting() of world_look_colours.py in step"),
                             ("land", "float plain = uMaterial._Coast.w * clamp(0.5 + 0.45 * fine - 0.35 * ground, 0.0, 1.0);", "bring dusting() of world_look_colours.py in step"),
                             ("land", "mix(plain, 0.7 * drift, slab) * where * uMaterial._HillsMean.w * uMaterial._Snow.w, 0.92)", "bring dusting() of world_look_colours.py in step"),
                             ("land", "grain = 2.6 * slab * (lit - 1.0) +", "bring dusting() of world_look_colours.py in step"),
                             ("land", "clamp(much + 2.8 * much * (1.0 - much) * grain, 0.0, 0.92)", "bring dusting() of world_look_colours.py in step"),
                             ("cs", 'V(hills.stats.mean, w.Num("cover"))', "the shader does not get cover"), ("cs", 'V(mountains.stats.mean, w.Num("bare"))', "the shader does not get bare"),
                             ("cs", 'c.Num("width"), w.Num("flat"))', "the shader does not get flat"),
                             ("peaks", "substellarLat = 0f;", "the point under the sun moved: move UNDER_SUN of the shader"),
                             ("peaks", "substellarLon = 0f;", "the point under the sun moved: move UNDER_SUN of the shader")))


def t_the_heights_are_those_of_the_picture(f):
    """From orbit two parts of a picture melt into each other. The height upwind must come from the same parts, or straight steps cross the snow."""
    beside = f["land"].split("float heightBeside(")[1].split("\n}\n")[0] if "float heightBeside(" in f["land"] else ""
    bad = [] if all(w in beside for w in ("moveA", "moveB", ", toB)", ", orbit)")) else ["heightBeside() does not mix the parts as pictureAt() does"]
    for r in ("_Hills", "_Mountains"):
        if not re.search(r"drifts\(pic, vHigh\.\w, upwindOf\(uMaterial\.|drifts\(pic, vHigh\.\w, upwindOf\(%s," % r, f["land"]):
            bad.append("the snow on %s takes its height from elsewhere" % r)
    return bad


def t_none_thin_or_strong_at_once(f):
    """One strength in Mod Settings, 0 to 200 %, 100 % as shipped: saved, reset, and drawn with no redraw of the planet."""
    return without(f, (("mod", "public static float worldThinSnow = 1f;", "the default is not 100 %"),
                       ("mod", 'Scribe_Values.Look(ref worldThinSnow, "worldThinSnow", 1f);', "it is not saved"),
                       ("mod", 'RM_WorldLooks.Snow("1");', "a reset does not put it back"),
                       ("mod", "if (snow != RM_BiomesSettings.worldThinSnow) RM_WorldLooks.Snow(", "the slider does not draw"),
                       ("mod", "RM_BiomesSettings.worldThinSnow, 0f, 2f,", "the slider does not run from none to 200 %"),
                       ("cs", "v.w = RM_BiomesSettings.worldThinSnow;\n                m.SetVector(\"_Snow\", v);", "the materials do not take the strength"),
                       ("cs", 'V(w.Colour("colour"), RM_BiomesSettings.worldThinSnow)', "a redraw forgets the strength"),
                       ("cs", "snowed.Add(m);", "no material is known to carry snow")))


def t_two_biomes_stay_apart_under_the_snow(f, say=None):
    """At 100 % each two land biomes that touch on cold ground still lie as far apart as they must without snow."""
    touch = json.loads(f["touch"])
    if sum("heat" in row for row in touch.values()) < 20:
        return ["touching_biomes.json gives no temperatures: this check has gone blind"]
    bad = []
    for look, a, b, kind, (none, thin, most) in colours.under_snow(ET.fromstring(f["looks"].encode()), touch):
        if say is not None:
            say.append((thin[0] - thin[1], look, a, b, kind, none, thin, most))
        if thin[0] < thin[1] and none[0] >= none[1]:
            bad.append("%s: under thin snow %s and %s look alike on %s (%.1f, without snow %.1f, at least %.1f is needed)" % (look, a, b, kind, thin[0], none[0], thin[1]))
    return bad


def run_the_live_proof(redraws):
    """main() of the live proof against a stand-in for the game, whose pictures are as they should be -> (exit status, what it printed).
    redraws: its Snow() draws the planet again, and the drawing is over before the picture is taken."""
    state = {"snow": 1.0, "look": "Today", "drawing": 100}

    class Game:
        def __init__(self, folder=None):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def call(self, tool, type=None, method=None, args="", **more):
            if method == "Choose":
                state["look"] = args
            elif method == "Snow":
                state["snow"], state["drawing"] = float(args), state["drawing"] + redraws
            elif method == "Info" and type == proof.LOOKS:
                return {"result": "busy=False chosen=%s drawn=%s snow=%g | redraw %d ms" % (state["look"], state["look"], state["snow"], state["drawing"])}
            return {"result": "strength=1"}

        def tiles(self, ids):
            return {i: types.SimpleNamespace(heat=-50.0 if i == proof.COLD[0] else 20.0) for i in ids}

        def look(self, tile, high, select=True):
            state["tile"] = tile

        def picture(self, path):
            a = np.full((40, 60), 40.0)
            if state["tile"] == proof.COLD[0] and state["snow"] > 0:
                a[::3 if state["snow"] < 2 else 2] += 30
            return a

    game = types.ModuleType("game")
    game.Game, game.GameSays, game.use_game = Game, type("GameSays", (RuntimeError,), {}), lambda name: None
    saved = sys.modules.get("game"), sys.argv, proof.time.sleep
    out = io.StringIO()
    try:
        sys.modules["game"], proof.time.sleep = game, lambda s: None
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(out):
            sys.argv = ["prove_world_thin_snow_live.py", "--game", "none", "--pictures", tmp, "--looks", "Orbit"]
            rc = proof.main()
    finally:
        sys.argv, proof.time.sleep = saved[1], saved[2]
        if saved[0] is None:
            sys.modules.pop("game", None)
        else:
            sys.modules["game"] = saved[0]
    return rc, out.getvalue()


def t_the_live_proof_can_fail():
    """The judge of the live proof: no snow, a thick cover, snow on the hot side, a strength that does nothing, a picture that does not come back, and a strength that draws the planet again."""
    bad = []
    for what, shares, want in (("as it should be", (.32, .54, 0, 0, 0), []), ("no snow", (0, 0, 0, 0, 0), [0, 1]), ("a thick cover", (.9, .95, 0, 0, 0), [0]), ("snow on the hot side", (.3, .5, .1, .2, 0), [2]),
                               ("200 % is no stronger", (.3, .3, 0, 0, 0), [1]), ("0 % leaves snow", (.3, .5, 0, 0, .3), [3])):
        got = [i for i, r in enumerate(proof.judge(*shares)) if not r[2]]
        if got != want:
            bad.append("%s: the readings %s fail, not %s" % (what, got, want))
    for what, redraws, want in (("Snow() leaves the planet as it is", False, 0), ("Snow() draws the planet again", True, 1)):
        rc, said = run_the_live_proof(redraws)
        if rc != want or ("drawn again" in said) != redraws:
            bad.append("%s: the live proof exits %s, not %d, and says %r" % (what, rc, want, said[-200:]))
    dark = np.full((40, 60), 40.0)
    flecks = dark.copy()
    flecks[::2] += 30
    if not (proof.whiter(dark, dark) == 0 and abs(proof.whiter(dark, flecks) - 0.5) < 0.01 and proof.whiter(flecks, dark) == 0):
        bad.append("the share of whiter pixels is misread")
    return bad


MUTANTS = (  # (the check that must go red, file, old, new)
    (t_the_snow_lies_on_cold_land_only, "cs", "g.sea[i] ? 0f : RM_ThinSnow", "RM_ThinSnow"),
    (t_the_snow_lies_on_cold_land_only, "looks", 'from="-4"', 'from="20"'),
    (t_the_snow_lies_on_cold_land_only, "looks", 'colour="250,252,255"', 'colour="120,120,120"'),
    (t_the_snow_lies_on_cold_land_only, "land", "? vHigh.w : 0.0", "? 1.0 : 0.0"),
    (t_the_snow_lies_on_cold_land_only, "looks", 'full="-45"', 'full="-60"'),
    (t_the_wind_leaves_it_behind_the_ridges, "land", "float where = smoothstep(", "float where = 1.0; // ("),
    (t_the_wind_leaves_it_behind_the_ridges, "land", "smoothstep(0.0, 0.22, -rise)", "smoothstep(0.0, 0.22, rise)"),
    (t_the_wind_leaves_it_behind_the_ridges, "land", "upwind = -max", "upwind = max"),
    (t_the_wind_leaves_it_behind_the_ridges, "land", "0.50 * smoothstep(0.55, 0.95, pic.a)", "0.52 * smoothstep(0.55, 0.95, pic.a)"),
    (t_the_heights_are_those_of_the_picture, "land", "drifts(pic, vHigh.x, upwindOf(_Hills,", "drifts(pic, vHigh.x, heightAt(_Hills,"),
    (t_none_thin_or_strong_at_once, "mod", "worldThinSnow = 1f;", "worldThinSnow = 2f;"),
    (t_none_thin_or_strong_at_once, "cs", "snowed.Add(m);", ""),
    (t_two_biomes_stay_apart_under_the_snow, "looks", 'cover="0.88" bare="0.46"', 'cover="2" bare="0"'),
)


def main():
    f = load()
    checks = (t_the_snow_lies_on_cold_land_only, t_the_wind_leaves_it_behind_the_ridges, t_the_heights_are_those_of_the_picture, t_none_thin_or_strong_at_once)
    bad = [(c.__name__, w) for c in checks for w in c(f)] + [("t_the_live_proof_can_fail", w) for w in t_the_live_proof_can_fail()]
    pictured = os.path.isfile(os.path.join(colours.PICS, "Orbit", "Hills.dds"))
    if pictured:
        say = []
        bad += [("t_two_biomes_stay_apart_under_the_snow", w) for w in t_two_biomes_stay_apart_under_the_snow(f, say)]
        for _, look, a, b, kind, none, thin, most in sorted(say)[:3]:
            print("the nearest pairs under thin snow: %s, %s and %s on %s: %.1f (none %.1f, 200 %% %.1f, floor %.1f)" % (look, a, b, kind, thin[0], none[0], most[0], thin[1]))
    else:
        print("t_two_biomes_stay_apart_under_the_snow: UNMEASURED: no picture on disk (a slim clone: scratch_clone.py shape . --media src/RimMandrake/BiomesShell)")
    if not bad:
        for check, name, old, new in MUTANTS:
            if check is t_two_biomes_stay_apart_under_the_snow and not pictured:
                continue
            if old not in f[name]:
                bad.append(("mutants", "the fault %r no longer fits %s, update it" % (old, name)))
            elif not check(dict(f, **{name: f[name].replace(old, new)})):
                bad.append(("mutants", "%s stays green with a fault in %s (%r)" % (check.__name__, name, old)))
    for n, w in bad:
        print("FAIL %s: %s" % (n, w))
    print("RESULT: %s (%d checks, %d planted faults)" % ("FAIL" if bad else "PASS", len(checks) + 2, len(MUTANTS)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
