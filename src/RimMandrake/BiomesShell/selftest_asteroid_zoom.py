#!/usr/bin/env python3
"""Offline check of the way in to an asteroid of the world map: its size, its fade and its click at each step of the wheel. Page: design/specs/2026-12-30-asteroid-line/zoom.md.

RM_WorldZoomKernel.cs itself is compiled (dotnet.exe) and asked at each step; this file measures the answers with its own arithmetic. Then planted faults (MUTANTS)
go through the same checks; a fault that no check reports fails the run. What it cannot see: the game's own search and clicks (prove_asteroid_zoom_live.py).
Exit 0 PASS, 1 FAIL, 2 UNMEASURED (no dotnet.exe on this machine).

    python3 src/RimMandrake/BiomesShell/selftest_asteroid_zoom.py
"""
import atexit
import math
import os
import re
import shutil
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "Source")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "Utils"))
import winbuild  # noqa: E402
from rmpaths import rm_str  # noqa: E402
from prove_asteroid_zoom_live import LARGE, SEEN  # noqa: E402
from selftest_world_settlements import CSPROJ, bare, read  # noqa: E402

KERNEL, ZOOM, ROCKS, TOWNS, FRAG, PROVE = "RM_WorldZoomKernel.cs", "RM_WorldZoom.cs", "RM_WorldAsteroids.cs", "RM_WorldSettlements.cs", "RM_WorldAsteroid.frag.glsl", "prove_asteroid_zoom_live.py"
SHADER = os.path.join(os.path.dirname(HERE), "TerminalBiomes", "1.7", "Shaders", FRAG)
NARROW = 0.54                                                       # the narrowest view of the ten shapes of the sheet, as a share of the way to the farthest point
ORBIT, HIGH = 130.0, 1080.0
FOCAL = HIGH / 2 / math.tan(math.radians(10))                      # the view is 20 degrees high
OPENS = 160.0                                                      # the height at which the game opens the planet (StartingAltitude_Playing)
STEPS = [1400.0 * 0.93 ** i for i in range(34)]                    # the wheel: each step is about 7% of the height
HARNESS = r"""
using System; using System.Globalization; using System.IO; using System.Linq; using RimMandrake.Biomes;
static class P {
  static string S(double d) => d.ToString("R", CultureInfo.InvariantCulture);
  static void Main(string[] a) {
    foreach (string line in File.ReadAllLines(a[0])) {
      string[] w = line.Split(' ');
      double[] c = w.Skip(1).Select(x => double.Parse(x, CultureInfo.InvariantCulture)).ToArray();
      if (w[0] == "space") Console.WriteLine(S(RM_WorldZoomKernel.Space(c[0])) + " " + (RM_WorldZoomKernel.Found(RM_WorldZoomKernel.Space(c[0])) ? 1 : 0));
      else {
        bool ok = RM_WorldZoomKernel.Under(c[0], c[1], c[2], c[3], out double r, out double u, out double h);
        double x = 0, y = 0, z = 0;
        if (ok) ok = RM_WorldZoomKernel.Look(c[4], c[5], c[6], r, u, h, c[7], c[8], out x, out y, out z);
        Console.WriteLine((ok ? 1 : 0) + " " + S(x) + " " + S(y) + " " + S(z));
      }
    }
  }
}
"""


def spot(lon, lat):
    lo, la = math.radians(lon), math.radians(lat)
    return (ORBIT * math.cos(la) * math.sin(lo), ORBIT * math.sin(la), -ORBIT * math.cos(la) * math.cos(lo))


def seen_at(look, thing, height):
    """Where a thing stands on the screen of a camera that looks this way at the middle of the planet, north up: pixels from the middle."""
    dot = lambda a, b: sum(x * y for x, y in zip(a, b))
    side = (look[2], 0.0, -look[0])
    n = math.hypot(side[0], side[2])
    side = tuple(v / n for v in side)
    up = (look[1] * side[2] - look[2] * side[1], look[2] * side[0] - look[0] * side[2], look[0] * side[1] - look[1] * side[0])
    depth = dot(thing, look) + height
    return dot(thing, side) / depth * FOCAL, dot(thing, up) / depth * FOCAL, depth


HOLDS = []       # (place of the thing, pixels from the middle, height, how the camera looks up or down)
for lon_, lat_ in ((90, 0), (88, 25), (-90, -50), (120, 60), (5, 3)):
    for px in ((0, 0), (150, -80), (-300, 200)):
        HOLDS += [(spot(lon_, lat_), px, h, -math.radians(lat_)) for h in (1000, 620, 420, 300, 240, 200)]


def run(f, dotnet, where):
    q = ["space %r" % (h - ORBIT) for h in STEPS] + ["space %r" % (OPENS - ORBIT)] + ["hold %r %r %r %r %r %r %r %r %r" % ((x / FOCAL, y / FOCAL, float(h), ORBIT) + p + (pitch, math.radians(85))) for p, (x, y), h, pitch in HOLDS]
    for name, text in (("Zoom.cs", f[KERNEL]), ("Harness.cs", HARNESS), ("Zoom.csproj", CSPROJ), ("in.txt", "\n".join(q))):
        with open(os.path.join(where, name), "w", encoding="utf-8") as h:
            h.write(text)
    for cmd in (["build", winbuild.win(os.path.join(where, "Zoom.csproj")), "-c", "Release", "--nologo", "-v", "quiet"],
                [winbuild.win(os.path.join(where, "bin", "Release", "net8.0", "Zoom.dll")), winbuild.win(os.path.join(where, "in.txt"))]):
        r = winbuild.run_interop_captured([dotnet] + cmd, cwd=where, capture_output=True, text=True, timeout=600)
        if r.returncode:
            raise RuntimeError("dotnet %s exited %d: %s" % (cmd[0][:5], r.returncode, (r.stdout + r.stderr)[-1500:]))
    say = [[float(x) for x in l.split()] for l in r.stdout.replace("\r", "").split("\n") if l.strip()]
    if len(say) != len(q):
        raise RuntimeError("the kernel gave %d answers to %d questions" % (len(say), len(q)))
    return dict(steps=list(zip(STEPS, say)), opens=say[len(STEPS)], holds=say[len(STEPS) + 1:])


def half(size, height):
    return size * FOCAL / (height - ORBIT)


def number(f, name):
    return float(re.search(r"\b%s = ([\d.]+)f" % name, f[ROCKS])[1])


# ---------------------------------------------------------------- the kernel at each step of the wheel
def t_grows_to_a_rock(k, f):
    """The smallest asteroid is seen well while it is still whole."""
    whole = [h for h, (show, _) in k["steps"] if show >= 0.999]
    most = max(half(number(f, "sizeSmall") * NARROW, h) for h in whole)
    return [] if most >= LARGE * HIGH else ["the smallest asteroid, seen from its narrow side, is at most %.0f pixels, half its width, while it is whole: wanted %.0f" % (most, LARGE * HIGH)]


def t_goes_only_after(k, f):
    """Whole down to one height, then weaker with each step for one to three steps, then gone; it never comes again closer by."""
    show = [s for _, (s, _) in k["steps"]]
    bad = [] if all(p >= q for p, q in zip(show, show[1:])) else ["it comes back closer by"]
    band = [s for s in show if 0.003 < s < 0.999]
    if show[0] != 1 or show[-1] != 0 or not 1 <= len(band) <= 3:
        bad.append("it takes %d steps of the wheel to go" % len(band))
    if k["opens"][0] > 0 or any(s > 0 for h, (s, _) in k["steps"] if h <= OPENS):
        bad.append("a rock hides the ground where the game opens the planet")
    return bad


def t_found_while_seen(k, f):
    return ["at the height %.0f it shows %.2f and the mouse %s it" % (h, s, "finds" if got else "does not find") for h, (s, got) in k["steps"] if (s > SEEN) != bool(got)]


def t_stays_under_the_mouse(k, f):
    """The camera that the kernel asks for sees the thing at the place on the screen where it was."""
    bad = []
    for (at, (x, y), h, _), (ok, *look) in zip(HOLDS, k["holds"]):
        possible = (1 + (x * x + y * y) / FOCAL ** 2) * (h * h - ORBIT ** 2) <= h * h
        if not ok:
            if possible and abs(at[1]) < 0.7 * ORBIT:
                bad.append("no camera for a thing %d,%d pixels from the middle at the height %d" % (x, y, h))
            continue
        gx, gy, depth = seen_at(look, at, h)
        if abs(gx - x) > 0.1 or abs(gy - y) > 0.1 or depth > h:
            bad.append("at the height %d a thing %d,%d pixels from the middle goes to %.0f,%.0f" % (h, x, y, gx, gy))
    return bad[:3]


# ---------------------------------------------------------------- the C# round it
def t_one_strength(f):
    """The picture, the click, the brackets and the icon of the game hang on one number, whichever layer is chosen."""
    z, r, bad = bare(f[ZOOM]), bare(f[ROCKS]), []
    if "share = ExpandableWorldObjectsUtility.TransitionPct(r.o), show = Mathf.Min(share, (float)RM_WorldZoomKernel.Space(r.depth));" not in r or re.search(r"static void Draw\(\).*?PlanetLayer\.Selected.*?static Color Halo", r, re.S):
        bad.append("the drawn strength of an asteroid hangs on the chosen layer")
    if "(float)RM_WorldZoomKernel.Space(Vector3.Dot(o.DrawPos - cam.position, cam.forward))" not in z or "=> !Picking && RM_WorldZoomKernel.Found(Shown(o));" not in z:
        bad.append("the click hangs on another number than the picture")
    for member, post, words in (("TransitionPct", "SharePostfix", "if (__result > 0f && Over(wo)) __result = Shown(wo);"), ("IsExpanded", "ExpandedPostfix", "if (Over(o)) __result = o.def.expandingIcon && Found(o);"),
                                ("HiddenBehindTerrainNow", "HiddenPostfix", "if (__result && Over(o) && Found(o)) __result = WorldRendererUtility.HiddenBehindTerrainNow(o.DrawPos);"),
                                ("GetExpandedWorldObjectUnderMouse", "NearestFirstPostfix", "if (!Over(o)) continue;"), ("DrawSelectionBracketOnGUIFor", "BracketPrefix", "=> !Over(obj) || Found(obj);")):
        if not re.search(r"h\.Patch\([^;]*%s[^;]*First\(nameof\(%s\)\)" % (member, post), z) or words not in z:
            bad.append("over the ground the game does not treat it as seen: " + post)
    if "Def.isSpace" in r[r.index("static void Mouse()"):r.index("static void Mouse()") + 500]:
        bad.append("the light under the mouse comes in orbit alone")
    if "|| RM_WorldAsteroids.UnderMouse) return null;" not in f[TOWNS]:
        bad.append("a hologram opens for a town that lies behind the asteroid under the mouse")
    return bad


def t_the_ground_keeps_its_picks(f):
    """While a target or a way is picked, nothing in orbit takes the mouse from the ground; a thing of another planet's orbit is left as it is."""
    z = bare(f[ZOOM])
    bad = [] if "Picking => Find.WorldTargeter.IsTargeting || Find.WorldRoutePlanner.Active;" in z else ["a target on the ground behind an asteroid cannot be picked"]
    if "!l.Def.isSpace && l.Origin == o.Tile.Layer.Origin" not in z or "o.def.fullyExpandedInSpace && o.Tile.Valid && o.Tile.LayerDef.isSpace" not in z:
        bad.append("a thing that is not in the orbit of this ground is drawn over it")
    return bad


def t_stays_chosen(f):
    z = bare(f[ZOOM])
    return [] if re.search(r"if \(InSpace\(chosen\[i\]\)\) \{ __state\.chosen = new List<WorldObject>\(chosen\); break; \}.*if \(now != was && __state\.chosen != null\) Carry\(__state\.chosen\);", z, re.S) \
        and "if (!InSpace(o) || o.Destroyed) continue;" in z else ["a chosen asteroid is dropped where the wheel changes the layer"]


def t_the_wheel_holds_it(f):
    z = bare(f[ZOOM])
    bad = [] if "if (wanted(__instance) + now.ExtraCameraAltitude < __state.wanted - 0.01f) Hold(__instance);" in z else ["the wheel does not take hold of what is under the mouse"]
    if "(UI.MousePositionOnUI - heldMouse).magnitude > 12f" not in z or "Quaternion.Angle(__instance.sphereRotation, heldTurn) > 0.3f" not in z or "if (height > heldFrom + 0.5f) { held = null; return; }" not in z:
        bad.append("it does not let go: a drag or a move of the mouse fights the camera")
    if "if (!new Rect(0f, 0f, UI.screenWidth, UI.screenHeight).Contains(UI.MousePositionOnUI)) return;" not in z:
        bad.append("with the mouse outside the window the view runs off to a rock in the corner")
    if "focal / Mathf.Max(height - at.magnitude, (float)RM_WorldZoomKernel.WholeTo)" not in z:
        bad.append("a rock that fades is pushed to the middle of the screen")
    if not re.search(r"nameof\(WorldCameraDriver\.Update\)\), postfix: new HarmonyMethod\(typeof\(RM_WorldZoom\), nameof\(Keep\)\)", z):
        bad.append("what is held does not keep its place")
    return bad


def t_clicked_on_its_stone(f):
    """The click and the brackets take the width of the rock as it is turned. The square that it is drawn on is up to twice as wide, and would take the clicks of the towns beside it."""
    r = bare(f[ROCKS])
    bad = [] if "r.seen = r.half * Wide(r, q, right, up);" in r and "Mathf.Max(leastClick, r.seen * 0.92f" in r and "2.2f * r.seen" in r and "sheet[(high - 1 - y) * wide + x].a" in r else ["the click or the brackets are as wide as the square, not as the rock"]
    sheet = [float(x) for x in re.search(r"Cell = ([\d.]+), Gutter = ([\d.]+), Low = ([\d.]+)", f[FRAG]).groups()] + [float(re.search(r"Sheet = vec2\(([\d.]+)", f[FRAG])[1])]
    ours = [float(re.search(r"\b%s = ([\d.]+)" % n, r)[1]) for n in ("Cell", "Gutter", "Low", "Across")]
    return bad if sheet == ours else bad + ["the width is read from the sheet with other numbers than the shader has"]


def t_no_hole_in_the_stone(f):
    """However close a ray runs along a ridge, its shortest steps take it through the whole rock (2 from side to side) before the steps run out."""
    n = int(re.search(r"i < (\d+); i\+\+\)[^\n]*\n\s*\{\s*\n\s*float f = over\(o \+ d \* t", f[FRAG])[1])
    least, grow, free = (float(x) for x in re.search(r"t \+= max\(f \* 0\.55, ([\d.]+) \+ 0\.25 \* px \+ ([\d.]+) \* max\(float\(i\) - ([\d.]+), 0\.0\)\);", f[FRAG]).groups())
    way = sum(least + grow * max(i - free, 0) for i in range(n))
    return [] if way >= 2 else ["a ray along a ridge ends after %.2f of 2, and the light behind the rock shines through there" % way]


def t_live_proof_handles_vanished_and_errors(f):
    """prove_asteroid_zoom_live.py reports FAIL on a vanished rock or stagnant step instead of crashing, and restores clock, layer and mouse on GameSays."""
    import contextlib, csv, io, types
    from PIL import Image
    root = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
    with open(os.path.join(root, "world", "world_orbit_tiles_sub5.csv"), encoding="utf-8") as fh:
        tile = next(int(r["tile"]) for r in csv.DictReader(fh)
                    if abs(math.cos(math.radians(float(r["long"]))) * math.cos(math.radians(float(r["lat"])))) < 0.2 and abs(float(r["lat"])) < 50)
    ns = {"__file__": os.path.join(HERE, PROVE), "__name__": "prove_zoom_test"}
    exec(compile(f[PROVE], ns["__file__"], "exec"), ns)
    bad = []

    def run_case(fail_wheel):
        calls, state_ = [], {"height": 1000.0, "stalled": False}

        class GameSays(Exception):
            pass

        class FakeGame:
            def __init__(self, folder):
                pass
            def __enter__(self):
                return self
            def __exit__(self, *a):
                return False
            def look(self, *a, **kw):
                pass
            def picture(self, path):
                Image.new("RGB", (16, 16)).save(path)
            def call(self, endpoint, **kw):
                if endpoint == "jawa/world_selection":
                    return {"objects": []}
                t, m, args = kw.get("type", ""), kw.get("method", ""), kw.get("args", "")
                calls.append((t, m, args))
                if t == "UnityEngine.Screen":
                    return {"result": "1920" if m == "get_width" else "1080"}
                if t.endswith("RM_WorldAsteroids"):
                    if m == "Info":
                        return {"result": "%d 0.0 0\n" % tile}
                    if args.startswith("where|"):
                        return {"result": "x=500 y=400 half=0 show=0 hidden=True"}
                    if args.startswith("find|"):
                        return {"result": "%d | -1 | -1" % tile}
                    return {"result": "ok"}
                if t.endswith("RM_WorldZoom"):
                    if args == "wheel|-1":
                        if fail_wheel:
                            raise GameSays("wheel failed")
                        if not state_["stalled"]:
                            state_["stalled"] = True
                        else:
                            state_["height"] = 130.0
                    elif args == "wheel|1":
                        state_["height"] = 1000.0
                    return {"result": "layer=Surface height=%.1f wanted=%.1f" % (state_["height"], state_["height"])}
                return {"result": "ok"}

        fake = types.SimpleNamespace(Game=FakeGame, GameSays=GameSays, use_game=lambda _: None)
        old_mod, old_argv, old_sleep, old_run = sys.modules.get("game"), sys.argv, ns["time"].sleep, ns["subprocess"].run
        try:
            with tempfile.TemporaryDirectory() as td, contextlib.redirect_stdout(io.StringIO()):
                sys.modules["game"] = fake
                sys.argv = [PROVE, "--game", "Fake", "--pictures", td, "--only", "pointer"]
                ns["time"].sleep = lambda _: None
                ns["subprocess"].run = lambda *a, **kw: types.SimpleNamespace(stdout="1", returncode=0)
                return ns["main"](), calls, None
        except Exception as e:
            return None, calls, "%s: %s" % (type(e).__name__, e)
        finally:
            if old_mod is None:
                sys.modules.pop("game", None)
            else:
                sys.modules["game"] = old_mod
            sys.argv, ns["time"].sleep, ns["subprocess"].run = old_argv, old_sleep, old_run

    rc, calls, err = run_case(False)
    if err or rc != 1:
        bad.append("vanished pointer rock returned rc=%r err=%s (expected rc=1 FAIL, no crash)" % (rc, err))
    rc2, calls2, err2 = run_case(True)
    needed = [("RimMandrake.Biomes.RM_WorldZoom", "Switch", "layer|Surface"),
              ("RimMandrake.Biomes.RM_WorldSeaLooks", "Switch", "clock|-1"),
              ("UnityEngine.InputSystem.InputSystem", "QueueMouseMove", "-1,-1")]
    if err2 or rc2 != 2 or calls2[-3:] != needed:
        bad.append("GameSays during walk left game unrestored: rc=%r err=%s tail=%s" % (rc2, err2, calls2[-3:]))
    return bad


KERNEL_MUTANTS = (
    (t_grows_to_a_rock, KERNEL, "WholeTo = 52.0", "WholeTo = 85.0"),
    (t_goes_only_after, KERNEL, "SpaceGone = 30.0", "SpaceGone = 5.0"),
    (t_goes_only_after, KERNEL, "SpaceGone = 30.0", "SpaceGone = 29.0"),
    (t_goes_only_after, KERNEL, "Smooth((depth - SpaceGone) / (WholeTo - SpaceGone));", "depth > WholeTo ? 1.0 : 0.0;"),
    (t_found_while_seen, KERNEL, "=> shown > SeenFrom;", "=> shown > 0.5;"),
    (t_stays_under_the_mouse, KERNEL, "(b - Math.Sqrt(d)) / a", "(b + Math.Sqrt(d)) / a"),
    (t_stays_under_the_mouse, KERNEL, "ahead * Math.Cos(pitch) - up * Math.Sin(pitch)", "ahead * Math.Cos(pitch) + up * Math.Sin(pitch)"),
)
MUTANTS = (
    (t_one_strength, ROCKS, "(float)RM_WorldZoomKernel.Space(r.depth))", "Mathf.InverseLerp(8f, 40f, r.depth))"),
    (t_one_strength, ZOOM, "=> !Picking && RM_WorldZoomKernel.Found(Shown(o));", "=> !Picking;"),
    (t_one_strength, ZOOM, "First(nameof(HiddenPostfix))", "null"),
    (t_one_strength, ZOOM, "First(nameof(ExpandedPostfix))", "null"),
    (t_one_strength, TOWNS, " || RM_WorldAsteroids.UnderMouse) return null;", ") return null;"),
    (t_the_ground_keeps_its_picks, ZOOM, "|| Find.WorldRoutePlanner.Active", ""),
    (t_the_ground_keeps_its_picks, ZOOM, "&& l.Origin == o.Tile.Layer.Origin", ""),
    (t_stays_chosen, ZOOM, "Carry(__state.chosen);", ";"),
    (t_the_wheel_holds_it, ZOOM, "Hold(__instance);", ";"),
    (t_the_wheel_holds_it, ZOOM, "UI.screenHeight).Contains(UI.MousePositionOnUI)) return;", "UI.screenHeight).Contains(UI.MousePositionOnUI)) { }"),
    (t_clicked_on_its_stone, ROCKS, "r.seen * 0.92f", "r.half * 0.92f"),
    (t_clicked_on_its_stone, ROCKS, "Low = 0.15f", "Low = 0f"),
    (t_clicked_on_its_stone, ROCKS, "(high - 1 - y) * wide", "y * wide"),
    (t_the_wheel_holds_it, ZOOM, "Mathf.Max(height - at.magnitude, (float)RM_WorldZoomKernel.WholeTo)", "(height - at.magnitude)"),
    (t_no_hole_in_the_stone, FRAG, "i < 72;", "i < 48;"),
    (t_no_hole_in_the_stone, FRAG, "0.0016 * max", "0.0001 * max"),
    (t_the_wheel_holds_it, ZOOM, "|| Quaternion.Angle(__instance.sphereRotation, heldTurn) > 0.3f", ""),
    (t_live_proof_handles_vanished_and_errors, PROVE, 'n["half"] > 0 and ', ""),
    (t_live_proof_handles_vanished_and_errors, PROVE, "worst = max(off, key=lambda v: v[1]) if off else None", "worst = max(off, key=lambda v: v[1])"),
    (t_live_proof_handles_vanished_and_errors, PROVE, "for i, s in enumerate(into[1:], 1) if s[\"show\"] <= 0.97 and max(q[\"half\"] for q in into[:i])", "for p, s in zip(into, into[1:]) if s[\"show\"] <= 0.97 and max(q[\"half\"] for q in into[:into.index(s)])"),
    (t_live_proof_handles_vanished_and_errors, PROVE, "            finally:\n                for call in", "            except ZeroDivisionError:\n                for call in"),
)


def main():
    f = {n: read(os.path.join(SRC, n)) for n in (KERNEL, ZOOM, ROCKS, TOWNS)}
    f[FRAG] = read(SHADER)
    f[PROVE] = read(os.path.join(HERE, PROVE))
    try:
        dotnet = winbuild.dotnet_exe()
    except SystemExit as e:
        print("RESULT: UNMEASURED, not a pass or a fail: no dotnet.exe here to run the kernel (%s)" % e)
        return 2
    scratch = os.environ.get("RM_SELFTEST_EXEC_SCRATCH", "").strip() or rm_str("selftest_tmp")
    os.makedirs(scratch, exist_ok=True)

    def ask(files):
        where = tempfile.mkdtemp(prefix="asteroidzoom_", dir=scratch)
        atexit.register(shutil.rmtree, where, ignore_errors=True)
        return run(files, dotnet, where)

    on_kernel = (t_grows_to_a_rock, t_goes_only_after, t_found_while_seen, t_stays_under_the_mouse)
    checks = (t_one_strength, t_the_ground_keeps_its_picks, t_stays_chosen, t_the_wheel_holds_it, t_clicked_on_its_stone, t_no_hole_in_the_stone, t_live_proof_handles_vanished_and_errors)
    k = ask(f)
    bad = [(c.__name__, w) for c in on_kernel for w in c(k, f)] + [(c.__name__, w) for c in checks for w in c(f)]
    if not bad:
        def fault(on, check, name, old, new):
            if old not in f[name]:
                return ["%s: %r is not in the file: update the fault" % (name, old)]
            faulty = dict(f, **{name: f[name].replace(old, new)})
            return [] if (check(ask(faulty), faulty) if on else check(faulty)) else ["%s stays green with a fault in %s (%r)" % (check.__name__, name, old)]
        with ThreadPoolExecutor(3) as pool:                         # each fault of the kernel is a build of its own, in a folder of its own
            bad = [("mutants", w) for got in pool.map(lambda m: fault(True, *m), KERNEL_MUTANTS) for w in got] + [("mutants", w) for m in MUTANTS for w in fault(False, *m)]
    for n, w in bad:
        print("FAIL %s: %s" % (n, w))
    print("RESULT: %s (%d checks, %d planted faults)" % ("FAIL" if bad else "PASS", len(checks) + len(on_kernel), len(MUTANTS) + len(KERNEL_MUTANTS)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
