#!/usr/bin/env python3
"""The line of asteroids round the terminator, offline. Page: design/specs/2026-12-30-asteroid-line/boundary.md.

RM_AsteroidLineKernel.cs itself is compiled (dotnet.exe) and run on the real tiles of the orbit layer (world/world_orbit_tiles_sub5.csv) with the
numbers of RM_AsteroidLine.xml. This file measures the places that come out with its own arithmetic. Faults planted in the kernel, in the numbers and
in the game side must each turn a check red, or the check is blind.

Exit 0 PASS, 1 FAIL, 2 UNMEASURED (no dotnet.exe on this machine).
"""
import contextlib
import hashlib
import io
import math
import os
import re
import shutil
import sys
import tempfile
import types
from unittest.mock import patch
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
RM = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(RM))
sys.path.insert(0, os.path.join(RM, "Utils"))
import winbuild  # noqa: E402
from rmpaths import rm_str  # noqa: E402

SRC = os.path.join(HERE, "Source")
DLL = os.path.join(HERE, "Assemblies", "RimMandrake.Biomes.dll")
WEATHER = os.path.join(RM, "WeatherSuite", "Source", "WeatherSuiteHook.cs")
KERNEL, GAME, MOD = "RM_AsteroidLineKernel.cs", "RM_AsteroidLine.cs", "RM_BiomesMod.cs"
DEF = os.path.join(RM, "TerminalBiomes", "Defs", "AsteroidLine", "RM_AsteroidLine.xml")
TILES = os.path.join(REPO, "world", "world_orbit_tiles_sub5.csv")
REACH = 3                    # orbit tiles a full transport pod flies, and the most a quest asteroid stands from the colony (QuestNode_Root_Asteroid)
STRAY_OFF = 20.0             # degrees
SUN = (0.0, 0.0)             # the sun stands over latitude 0, longitude 0 of this planet

HARNESS = r'''
using System; using System.Collections.Generic; using System.IO; using System.Globalization; using RimMandrake.Biomes;
static class P {
  static double D(string s) => double.Parse(s, CultureInfo.InvariantCulture);
  static void Main(string[] a) {
    var tiles = new List<double[]>(); var strays = new List<double[]>(); int rocks = 0; double first = 0;
    foreach (string raw in File.ReadAllLines(a[0])) {
      string[] p = raw.Split(' ');
      if (p[0] == "T") tiles.Add(RM_AsteroidLineKernel.Direction(D(p[1]), D(p[2])));
      if (p[0] == "S") strays.Add(RM_AsteroidLineKernel.Direction(D(p[1]), D(p[2])));
      if (p[0] == "N") { rocks = int.Parse(p[1]); first = D(p[2]); }
    }
    var k = new RM_AsteroidLineKernel(tiles.ToArray(), 0, 0);
    List<int> line = k.Line(rocks, first);
    var all = new List<int>(line);
    foreach (var s in strays) k.Add(all, s, false);
    Console.WriteLine("line " + string.Join(" ", line));
    Console.WriteLine("strays " + string.Join(" ", all.GetRange(line.Count, all.Count - line.Count)));
    var ring = new List<int>(); for (int i = 0; i < tiles.Count; i++) if (k.OnRing(i)) ring.Add(i);
    foreach (var at in new[] { new[] { 0.0, 0 }, new[] { 0.0, 90 }, new[] { 90.0, 0 } })
      Console.WriteLine("frame " + string.Join(" ", Array.ConvertAll(RM_AsteroidLineKernel.Direction(at[0], at[1]), x => (int)Math.Round(x))));
    Console.WriteLine("ring " + string.Join(" ", ring));
    foreach (int seed in new[] { 0, 7, 23 }) {
      var taken = new HashSet<int>(); var order = new List<int>();
      for (int i = 0; i <= line.Count; i++) { int t = k.WidestGap(line, x => !taken.Contains(x), seed); order.Add(t); if (t >= 0) taken.Add(t); }
      Console.WriteLine("fill " + string.Join(" ", order));
    }
  }
}
'''
CSPROJ = '''<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net8.0</TargetFramework><Nullable>disable</Nullable>
  <EnableDefaultCompileItems>false</EnableDefaultCompileItems><ImplicitUsings>disable</ImplicitUsings></PropertyGroup>
  <ItemGroup><Compile Include="Harness.cs" /><Compile Include="Kernel.cs" /></ItemGroup>
</Project>
'''


def read(p):
    with open(p, encoding="utf-8-sig") as f:
        return f.read()


def load():
    return {n: read(os.path.join(SRC, n)) for n in (KERNEL, GAME, MOD)} | {"def": read(DEF), "weather": read(WEATHER)}


def tiles():
    rows = [l.split(",") for l in read(TILES).splitlines()[1:]]
    if [int(r[0]) for r in rows] != list(range(len(rows))):
        raise SystemExit("the tile file is not in the order of the tiles")
    return [(float(la), float(lo)) for _, lo, la in rows]


AT = tiles()
WIDTH = math.degrees(math.sqrt(2 / math.sqrt(3) * 4 * math.pi / len(AT)))


def angle(p, q):
    """Degrees between two (latitude, longitude) by the haversine form, which is not the arithmetic of the kernel."""
    a, b, c, d = map(math.radians, (*p, *q))
    h = math.sin((c - a) / 2) ** 2 + math.cos(a) * math.cos(c) * math.sin((d - b) / 2) ** 2
    return math.degrees(2 * math.asin(min(1.0, math.sqrt(h))))


def height(t):
    return 90.0 - angle(AT[t], SUN)


def run(f, dotnet, where):
    """The kernel's answer on the real tiles: {"line": [...], "strays": [...], "ring": [...], "fill": [[...], ...]}."""
    d = ET.fromstring(f["def"].encode()).find("RimMandrake.Biomes.RM_AsteroidLineDef")
    lines = ["T %r %r" % t for t in AT] + ["S %s %s" % (s.findtext("latitude"), s.findtext("longitude")) for s in d.find("strays")]
    lines.append("N %s %s" % (d.findtext("rocks"), d.findtext("first")))
    for name, text in (("Kernel.cs", f[KERNEL]), ("Harness.cs", HARNESS), ("Line.csproj", CSPROJ), ("in.txt", "\n".join(lines))):
        with open(os.path.join(where, name), "w") as h:
            h.write(text)
    for cmd in (["build", winbuild.win(os.path.join(where, "Line.csproj")), "-c", "Release", "--nologo", "-v", "quiet"],
                [winbuild.win(os.path.join(where, "bin", "Release", "net8.0", "Line.dll")), winbuild.win(os.path.join(where, "in.txt"))]):
        r = winbuild.run_interop_captured([dotnet] + cmd, cwd=where, capture_output=True, text=True, timeout=600)
        if r.returncode:
            raise RuntimeError("dotnet %s exited %d: %s" % (cmd[0][:5], r.returncode, (r.stdout + r.stderr)[-1500:]))
    out = {"fill": [], "frame": []}
    for row in r.stdout.replace("\r", "").splitlines():
        name, *ids = row.split()
        if name in ("fill", "frame"):
            out[name].append([int(i) for i in ids])
        else:
            out[name] = [int(i) for i in ids]
    out["rocks"] = int(d.findtext("rocks"))
    out["named"] = len(d.find("strays"))
    return out


# ------------------------------------------------------------------------------------------ the promises, on what the kernel gave
def t_even_line(o):
    line = o["line"]
    if len(line) != o["rocks"] or len(set(line)) != len(line):
        return ["the line has %d places, %d different, and the def asks for %d" % (len(line), len(set(line)), o["rocks"])]
    even = 360.0 / len(line)
    gaps = [angle(AT[a], AT[b]) for a, b in zip(line, line[1:] + line[:1])]
    return ["a gap of %.1f degrees; even is %.1f" % (g, even) for g in gaps if abs(g - even) >= WIDTH]


def t_fixed_low_sun(o):
    bad = []
    if o["frame"] != [[0, 0, -1], [1, 0, 0], [0, 1, 0]]:      # PlanetLayer.LongLatOf: the game gives the tiles in this frame and the kernel makes the sun
        bad.append("the sun is put in a frame that is not the game's: %s" % o["frame"])
    bad += ["tile %d of the line has the sun at %.2f degrees" % (t, height(t)) for t in o["line"] if not -0.02 <= height(t) < WIDTH]
    ring = {t for t in range(len(AT)) if abs(height(t)) <= WIDTH / 2}
    if set(o["ring"]) != ring:
        bad.append("OnRing names %d tiles, and %d are within half a tile of the terminator" % (len(o["ring"]), len(ring)))
    return bad


def t_next_rock_in_reach(o):
    line = o["line"]
    return ["%d to %d is %.2f tiles" % (a, b, angle(AT[a], AT[b]) / WIDTH) for a, b in zip(line, line[1:] + line[:1])
            if angle(AT[a], AT[b]) / WIDTH > REACH]


def t_strays_out_of_line(o):
    s = o["strays"]
    bad = ["the def names %d strays and %d have a place" % (o["named"], len(set(s) - set(o["line"])))] if len(set(s) - set(o["line"])) != o["named"] else []
    bad += ["stray %d stands %.1f degrees off the ring" % (t, height(t)) for t in s if abs(height(t)) < STRAY_OFF]
    if not any(height(t) > 0 for t in s) or not any(height(t) < 0 for t in s):
        bad.append("the strays do not stand on both sides of the ring")
    return bad


def t_line_fills_evenly(o):
    bad, line = [], o["line"]
    for order in o["fill"]:
        if sorted(order[:-1]) != sorted(line) or order[-1] != -1:
            bad.append("the fill does not take each place once and then answer none")
            continue
        for n in range(1, len(line)):
            def gap(t):
                return min(angle(AT[t], AT[x]) for x in order[:n])
            best = max(gap(t) for t in line if t not in order[:n])
            if gap(order[n]) < best - 0.01:
                bad.append("rock %d takes a gap of %.1f degrees, and one of %.1f is free" % (n + 1, gap(order[n]), best))
                break
    if len({order[0] for order in o["fill"]}) < 2:
        bad.append("each world begins at one place")
    return bad


# ------------------------------------------------------------------------------------------ the game side, as text
def body(text, head):
    """The body of the method that `head` begins."""
    i = text.find(head)
    if i < 0:
        return ""
    i = text.index("{", i)
    depth = 0
    for j in range(i, len(text)):
        depth += {"{": 1, "}": -1}.get(text[j], 0)
        if depth == 0:
            return text[i:j + 1]
    return ""


def t_new_rocks_join_the_line(f):
    g, bad = f[GAME], []
    if not re.search(r'typeof\(WorldComponent_LocationGenerator\), "TryFindSiteTile"\),\s*prefix: new HarmonyMethod\(typeof\(RM_AsteroidLine\), nameof\(NewAsteroid\)\)', g):
        bad.append("the game's finder of a place is not asked first")
    b = body(g, "static bool NewAsteroid(")
    if "__result = place >= 0;" not in b or "PlanetTile.Invalid" not in b:
        bad.append("with no free place the game is not told so")
    if "!Find.WorldObjects.AnyWorldObjectAt(t)" not in g or not re.search(r"WidestGap\(ring\.line, t => Free\(layer, t\)", g):
        bad.append("a new rock can land on another object")
    if "ring.strays.Where(t => Free(layer, t))" not in g:
        bad.append("a new stray can land on another object")
    return bad


def t_quest_keeps_its_reach(f):
    g, b = f[GAME], body(f[GAME], "static void QuestAsteroid(")
    bad = [] if "QuestNear = 1f, QuestFar = 3f" in g else ["the reach of a quest asteroid is not the game's 1 to 3"]
    if "from.All(h => Far(h, at) >= QuestNear && Far(h, at) <= QuestFar) && ring.kernel.OnRing(i) && Free(layer, i)" not in b or "if (near.Count > 0) tile = " not in b:
        bad.append("a quest asteroid moves without a free ring tile in reach")
    # the game does not say which colony it searched from: each colony in reach of its tile can be that one
    if "homes.Where(h => Far(h, found) <= QuestFar).ToList()" not in b or "if (from.Count == 0) return;" not in b:
        bad.append("with two colonies a quest asteroid can move out of reach of the one that the game searched from")
    return bad


def t_off_is_the_game(f):
    g, m, bad = f[GAME], f[MOD], []
    if "return RM_BiomesSettings.asteroidLine && def != null && layer != null && layer.Def == def.layer && SunStandsStill ?" not in g:
        bad.append("the line does not ask the switch, the layer and the sun")
    if "if (ring == null) return true;" not in body(g, "static bool NewAsteroid("):
        bad.append("switched off, the game's own finder does not run")
    for head in ("static void QuestAsteroid(", "static void InspectText("):
        if "if (ring == null) return;" not in body(g, head):
            bad.append("switched off, %s still acts" % head)
    if not re.search(r"static bool asteroidLine = true;", m) or not re.search(r"Scribe_Values\.Look\(ref asteroidLine, \"asteroidLine\", true\)", m) or "ref RM_BiomesSettings.asteroidLine" not in m:
        bad.append("the switch is not on by default, saved and drawn")
    return bad


def t_no_weather_in_space(f):
    if "if (tile.LayerDef.isSpace) return -1f;" not in body(f["weather"], "public static float ArcFromSubstellar("):
        return ["the Weather Suite puts its storm of the terminator on an asteroid map"]
    return []


def t_dll_built_from_source():
    rows = [l.split() for l in read(DLL + ".srchash").splitlines() if l.strip()]
    with open(DLL, "rb") as fh:
        if [r[2] for r in rows if r[:2] == ["#", "dll:"]] != [hashlib.sha256(fh.read()).hexdigest()]:
            return ["the committed DLL is not the one its .srchash stamped"]
    have = {os.path.basename(r[1]): r[0] for r in rows if r[0] != "#"}
    bad = []
    for n in (KERNEL, GAME, MOD):
        with open(os.path.join(SRC, n), "rb") as fh:
            if have.get(n) != hashlib.sha256(fh.read()).hexdigest():
                bad.append("the DLL was not built from this %s: run winbuild.py" % n)
    return bad


KERNEL_MUTANTS = (  # (the check that must go red, file, old, new)
    (t_even_line, "def", "<rocks>40</rocks>", "<rocks>400</rocks>"),
    (t_even_line, KERNEL, "2.0 * Math.PI * (k + first) / rocks", "1.8 * Math.PI * (k + first) / rocks"),
    (t_fixed_low_sun, KERNEL, "|| (lit && !Lit(i))", ""),
    (t_fixed_low_sun, KERNEL, "Math.Abs(SunHeight(tile)) <= tileWidth / 2.0", "SunHeight(tile) <= tileWidth / 2.0"),
    (t_next_rock_in_reach, "def", "<rocks>40</rocks>", "<rocks>20</rocks>"),
    (t_strays_out_of_line, "def", "<longitude>138</longitude>", "<longitude>95</longitude>"),
    (t_fixed_low_sun, KERNEL, "-Math.Cos(la) * Math.Cos(lo)", "Math.Cos(la) * Math.Cos(lo)"),
    (t_line_fills_evenly, KERNEL, "if (gap <= widest + 0.001) continue;", "if (best >= 0) continue;"),
    (t_line_fills_evenly, KERNEL, "places[(k + first) % places.Count]", "places[k]"),
)
GAME_MUTANTS = (
    (t_new_rocks_join_the_line, GAME, "__result = place >= 0;", "__result = true;"),
    (t_new_rocks_join_the_line, GAME, "!Find.WorldObjects.AnyWorldObjectAt(t)", "true"),
    (t_quest_keeps_its_reach, GAME, "QuestFar = 3f", "QuestFar = 9f"),
    (t_quest_keeps_its_reach, GAME, "if (near.Count > 0) tile = ", "tile = "),
    (t_quest_keeps_its_reach, GAME, "homes.Where(h => Far(h, found) <= QuestFar).ToList()", "new List<Vector3> { homes.MinBy(h => Far(h, found)) }"),
    (t_quest_keeps_its_reach, GAME, "if (from.Count == 0) return;", ""),
    (t_off_is_the_game, GAME, "return RM_BiomesSettings.asteroidLine && ", "return "),
    (t_off_is_the_game, GAME, "&& SunStandsStill ?", "?"),
    (t_off_is_the_game, GAME, "if (ring == null) return true;", ""),
    (t_no_weather_in_space, "weather", "if (tile.LayerDef.isSpace) return -1f;", ""),
    (t_off_is_the_game, MOD, "ref asteroidLine, \"asteroidLine\", true", "ref asteroidLine, \"asteroidLine\", false"),
    (t_off_is_the_game, MOD, "static bool asteroidLine = true;", "static bool asteroidLine = false;"),
)


def check_live_proof_handles_few_on_line():
    """Regression check for prove_asteroid_line_live.py when 0 or 1 new asteroids land on the line, or an old one vanishes."""
    sys.path.insert(0, HERE)
    import prove_asteroid_line_live as live
    head = "planet line=%s strays=40" % ",".join(str(i) for i in range(1, 21))
    old_rows = ["100 | R0 | AsteroidBasic | rock"]
    off_rows = old_rows + ["%d | N%d | AsteroidBasic | rock" % (200 + i, i) for i in range(20)]
    cases = [
        ("zero-on-line", off_rows),
        ("one-on-line", old_rows + ["1 | N0 | AsteroidBasic | on the line"] + ["%d | N%d | AsteroidBasic | rock" % (200 + i, i) for i in range(1, 20)]),
        ("duplicate-on-line", old_rows + ["1 | N0 | AsteroidBasic | on the line", "1 | N1 | AsteroidBasic | on the line"]),
        ("old-missing", ["%d | N%d | AsteroidBasic | on the line" % (i + 1, i) for i in range(20)]),
    ]
    bad = []
    for label, after_on in cases:
        class FakeGame(object):
            def __init__(self):
                self.on, self.played, self.arranged, self.maps = True, False, False, set()

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                pass

            def to_menu(self):
                pass

            def call(self, tool, **k):
                if tool == "jawa/mod_settings_field":
                    if k["action"] == "get":
                        return {"value": True}
                    self.on = k["value"] == "True"
                    return {}
                if tool == "rimworld/load_game":
                    self.played = False
                    return {}
                if tool == "rimworld/get_game_info":
                    return {"status": "game_loaded"}
                if tool == "jawa/safe_advance":
                    self.played = True
                    return {}
                if tool == "jawa/world_tile_map_generate":
                    self.maps.add(k["tile"])
                    return {"mapId": 1, "mapSize": {"x": 50, "z": 50}}
                if tool == "jawa/fixed_sun":
                    return {"maps": [{"tile": t, "mapBiome": "Orbit", "lockedBy": "planet_mod", "sunMoves": False,
                                      "sunHeight": 0.0, "light": 0.6, "glowMin": 0.6, "glowMax": 0.6, "skyGlow": 0.6} for t in self.maps]}
                if tool == "jawa/weather_get":
                    return {"conditions": []}
                if tool == "jawa/static_call":
                    if k["method"] == "Arrange":
                        self.arranged = True
                        return {"result": "moved 0, added 0"}
                    rows = (["%d | A%d | AsteroidBasic | on the line" % (t, t) for t in (1, 2, 3, 4)] if self.arranged
                            else (after_on if self.on else off_rows) if self.played else old_rows)
                    return {"result": "\n".join([head] + rows)}
                return {}

        fake_mod = types.SimpleNamespace(use_game=lambda name: None, Game=FakeGame, GameSays=type("GameSays", (Exception,), {}))
        out = io.StringIO()
        try:
            with patch.dict(sys.modules, {"game": fake_mod}), patch.object(sys, "argv", ["prove_asteroid_line_live.py", "--game", "G", "--save", "S", "--as", "N"]), \
                    patch.object(live.time, "sleep", lambda s: None), patch.object(live, "quest_rows", lambda g, G, row: None), contextlib.redirect_stdout(out):
                rc = live.main()
        except Exception as e:
            bad.append("%s raised %s: %s" % (label, type(e).__name__, e))
            continue
        text = out.getvalue()
        if rc != 1 or "RESULT: FAIL" not in text:
            bad.append("%s returned %r (expected 1 / RESULT: FAIL)" % (label, rc))
        if label == "zero-on-line" and "PASS       the-game-fills-the-line" in text:
            bad.append("zero-on-line reported PASS on a the-game-fills-the-line row")
    return bad


def main():
    f = load()
    on_tiles = (t_even_line, t_fixed_low_sun, t_next_rock_in_reach, t_strays_out_of_line, t_line_fills_evenly)
    on_text = (t_new_rocks_join_the_line, t_quest_keeps_its_reach, t_off_is_the_game, t_no_weather_in_space)
    try:
        dotnet = winbuild.dotnet_exe()
    except SystemExit as e:
        print("RESULT: UNMEASURED, not a pass or a fail: no dotnet.exe here to run the kernel (%s)" % e)
        return 2
    scratch = os.environ.get("RM_SELFTEST_EXEC_SCRATCH", "").strip() or rm_str("selftest_tmp")
    os.makedirs(scratch, exist_ok=True)
    where = tempfile.mkdtemp(prefix="asteroidline_", dir=scratch)
    bad = []
    try:
        o = run(f, dotnet, where)
        heights = [height(t) for t in o["line"]]
        print("%d places, sun at %.2f to %.2f degrees; strays at %s" % (len(o["line"]), min(heights), max(heights), ", ".join("%.0f" % height(t) for t in o["strays"])))
        bad += [(c.__name__, w) for c in on_tiles for w in c(o)]
        bad += [(c.__name__, w) for c in on_text for w in c(f)]
        bad += [("t_dll_built_from_source", w) for w in t_dll_built_from_source()]
        bad += [("live_proof_few_on_line", w) for w in check_live_proof_handles_few_on_line()]
        if not bad:
            for check, name, old, new in KERNEL_MUTANTS + GAME_MUTANTS:
                if old not in f[name]:
                    bad.append(("mutants", "%s: %r is not in the file: update the fault" % (name, old)))
                    continue
                g = dict(f, **{name: f[name].replace(old, new)})
                if not check(run(g, dotnet, where) if check in on_tiles else g):
                    bad.append(("mutants", "%s stays green with a fault in %s (%r)" % (check.__name__, name, old)))
    finally:
        shutil.rmtree(where, ignore_errors=True)
    for n, w in bad:
        print("FAIL %s: %s" % (n, w))
    print("RESULT: %s (%d checks, %d planted faults)" % ("FAIL" if bad else "PASS", len(on_tiles) + len(on_text) + 1, len(KERNEL_MUTANTS) + len(GAME_MUTANTS)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
