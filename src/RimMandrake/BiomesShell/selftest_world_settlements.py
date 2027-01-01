#!/usr/bin/env python3
"""Offline check of the settlements of the world map. Page: design/specs/2026-12-30-world-map-settlements/boundary.md.

Every check runs on the files as they are and then on planted faults (MUTANTS); a fault that no check reports fails the run.
RM_WorldZoomKernel.cs and RM_KnownPlacesKernel.cs themselves are compiled (dotnet.exe) and asked which seals stand on the settlements of the planet in
world/map_table/planet_rules_2; this file measures the answers with its own arithmetic.
What it cannot see: how it looks (bench_world_settlements.py draws the real shaders), clicks and cost (prove_world_settlements_live.py), the wheel in the
game (prove_world_zoom_live.py).
Exit 0 PASS, 1 FAIL, 2 UNMEASURED (no dotnet.exe on this machine, or a check found no picture to look at).

    python3 src/RimMandrake/BiomesShell/selftest_world_settlements.py
"""
import atexit
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
SRC = os.path.join(HERE, "Source")
V17 = os.path.join(os.path.dirname(HERE), "TerminalBiomes", "1.7")
PATCHES = os.path.join(ROOT, "src", "RimUtinni", "UtinniPatches")
DLL = os.path.join(HERE, "Assemblies", "RimMandrake.Biomes.dll")
CODE, MOD, LOOK, FX, SIGN = "RM_WorldSettlements.cs", "RM_BiomesMod.cs", "RM_WorldLook.cs", "RM_WorldEffects.cs", "RM_PlaceSigns.cs"
LEAVES = "&& RM_WorldZoomKernel.Stays(far, t.turn);"
ZOOM, KERNEL, PLACES = "RM_WorldZoom.cs", "RM_WorldZoomKernel.cs", "RM_KnownPlacesKernel.cs"
SOURCES = (CODE, MOD, LOOK, FX, SIGN, ZOOM, KERNEL, PLACES)
sys.path[:0] = [os.path.join(os.path.dirname(HERE), "Utils"), os.path.join(os.path.dirname(HERE), "Utils", "maptable")]
import winbuild  # noqa: E402
import worldgeom  # noqa: E402
from rmpaths import rm_str  # noqa: E402
GAME_FACTIONS = {"Empire", "OutlanderCivil", "Pirate", "TribeCivil"}      # the factions of the rows that the game ships, not this repository
HOLO, SEAL, TOWN, GROUND = ("RM_WorldSettle%s.frag.glsl" % n for n in ("Holo", "Seal", "Town", "Ground"))


def read(p):
    with open(p, encoding="utf-8-sig") as fh:
        return fh.read().replace("\r\n", "\n")


def bare(s):
    return re.sub(r"//.*", "", s)


def load():
    f = {n: read(os.path.join(SRC, n)) for n in SOURCES}
    shaders = os.path.join(V17, "Shaders")
    f.update({n: read(os.path.join(shaders, n)) for n in os.listdir(shaders)})
    f["rows"] = read(os.path.join(PATCHES, "Defs", "WorldMap", "RUT_SettlementLooks.xml"))
    f["defs"] = read(os.path.join(V17, "Defs", "ShaderDefs", "RM_WorldSettle.xml"))
    listed = (p for d in ("src/RimUtinni/UtinniPatches/Textures/World", "src/RimMandrake/TerminalBiomes/Textures/World")
              for p in subprocess.run(["git", "-C", ROOT, "ls-files", "-co", "--exclude-standard", d], capture_output=True, text=True, check=True).stdout.splitlines())
    f["pictures"] = "\n".join(p for p in listed if os.path.isfile(os.path.join(ROOT, p)))      # git lists a deleted file until the deletion is staged
    f["factions"] = "\n".join(sorted(GAME_FACTIONS | our_factions()))
    f["prove_zoom"] = read(os.path.join(HERE, "prove_world_zoom_live.py"))
    f["bench"] = read(os.path.join(HERE, "bench_world_settlements.py"))
    return f


def our_factions():
    """The FactionDefs that the repository's own Defs ship."""
    files = subprocess.run(["git", "-C", ROOT, "grep", "-l", "--untracked", "<FactionDef", "--", "src/*.xml"], capture_output=True, text=True, check=True).stdout
    return {d.findtext("defName") for p in files.splitlines() for d in ET.parse(os.path.join(ROOT, p)).getroot().findall("FactionDef") if d.findtext("defName")}


# ---------------------------------------------------------------- the kernel, on the settlements of our planet
HARNESS = r"""
using System; using System.Collections.Generic; using System.IO; using System.Globalization; using System.Linq; using RimMandrake.Biomes;
static class P {
  static double D(string s) => double.Parse(s, CultureInfo.InvariantCulture);
  static string S(double d) => d.ToString("R", CultureInfo.InvariantCulture);
  static double G(double height, double turn) => RM_WorldZoomKernel.Stays(height, turn) ? 1.0 : 0.0;
  static void Main(string[] a) {
    var at = new List<double[]>(); var family = new List<string>(); var always = new List<double[]>(); double[] part = null;
    foreach (string line in File.ReadAllLines(a[0])) {
      string[] c = line.Split(' ');
      if (c[0] == "town") { at.Add(new[] { D(c[2]), D(c[3]), D(c[4]) }); family.Add(c[1]); }
      else if (c[0] == "always") always.Add(new[] { D(c[1]), D(c[2]), D(c[3]) });
      else if (c[0] == "height") Console.WriteLine(string.Join(" ", new[] { RM_WorldZoomKernel.Ground(D(c[1])), RM_WorldZoomKernel.Orbit(D(c[1])), RM_WorldZoomKernel.Shrink(D(c[1])), RM_WorldZoomKernel.Reach(D(c[1])), G(D(c[1]), 0), G(D(c[1]), 0.5), G(D(c[1]), 1) }.Select(S)));
      else if (c[0] == "walk") {                        // the wheel step by step: from a height, then height:busy for each step
        double at_ = D(c[1]); bool held = false; var said = new List<string>();
        for (int i = 2; i < c.Length; i++) {
          if (c[i][0] == '=') { at_ = D(c[i].Substring(1)); said.Add("0"); continue; }        // the height was set without the wheel
          string[] s = c[i].Split(':'); said.Add(RM_WorldZoomKernel.BackToGround(at_, D(s[0]), s[1] == "1", ref held) ? "1" : "0"); at_ = D(s[0]);
        }
        Console.WriteLine(string.Join("", said));
      }
      else if (c[0] == "stands") {
        part = part ?? RM_KnownPlacesKernel.Part(at, family, always);
        string[] facing = c[2].Split(',');
        Console.WriteLine("=" + string.Join(",", Enumerable.Range(0, at.Count).Where(i => RM_KnownPlacesKernel.Shows(part[i], RM_WorldZoomKernel.Reach(D(c[1])), RM_WorldZoomKernel.Faces(D(facing[facing.Length == 1 ? 0 : i]), D(c[1]))) >= 0.5)));
      }
    }
  }
}
"""
CSPROJ = """<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net8.0</TargetFramework><LangVersion>latest</LangVersion>
<Nullable>disable</Nullable><ImplicitUsings>disable</ImplicitUsings></PropertyGroup></Project>"""
HEIGHTS = [125, 160, 180, 190, 200, 215, 230, 260, 300, 340, 380, 425, 500, 576, 620, 700, 794, 819, 850, 900, 950, 1000, 1050, 1099, 1100, 1250, 1400]
OVER = [16882, 17011, 8735, 20791, 11909, 3638]                    # the tiles that the camera stands over: day, sand, dark, edge
WALKS = [  # (what, the height before, the steps as height:busy, at which of them the ground comes back)
    ("a step past the join", 1130, "1099:0", "1"), ("a step from the join", 1100, "1080:0", "1"), ("a step that ends at the join", 1130, "1100:0", "0"),
    ("busy in orbit", 1130, "1099:1", "0"), ("chosen by the button below the join", 900, "880:0", "0"), ("the button, near the end of the orbit", 460, "430:0", "0"),
    ("a step out", 1050, "1130:0", "0"),
    ("the asteroid let go below the join", 1200, "900:1 880:0", "01"), ("busy for two steps", 1200, "900:1 880:1 860:0", "001"),
    ("a step out before the step in", 1200, "900:1 950:0 930:0", "001"),
    ("out past the join forgets it", 1200, "900:1 1150:0 =900 880:0", "0000"),
]
SCREEN = 1368.0


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def planet():
    with open(os.path.join(ROOT, "world", "map_table", "planet_rules_2", "places.json"), encoding="utf-8") as fh:
        all_ = [p for p in json.load(fh) if p["isSettlement"]]
    vec = worldgeom.Geometry(21872).vec
    at = {t: tuple(float(x) for x in vec[t]) for t in [p["tile"] for p in all_] + OVER}
    return [(p["faction"], at[p["tile"]]) for p in all_ if p["faction"] != "PlayerColony"], [at[p["tile"]] for p in all_ if p["faction"] == "PlayerColony"], [at[t] for t in OVER]


TOWNS, OWN, EYES = planet()


def facing(at, over, height):
    """How the ground of a place faces the camera: 1 from straight above, 0 at the rim, below 0 behind the planet."""
    way = tuple(o * height - a * 100 for o, a in zip(over, at))
    return dot(at, way) / math.sqrt(dot(way, way))


def run(f, dotnet, where):
    q = ["town %s %r %r %r" % ((n,) + v) for n, v in TOWNS] + ["always %r %r %r" % v for v in OWN] + ["height %d" % h for h in HEIGHTS] + ["walk %d %s" % w[1:3] for w in WALKS]
    q += ["stands %d 1" % h for h in HEIGHTS] + ["stands %d %s" % (h, ",".join("%.6f" % dot(v, e) for _, v in TOWNS)) for e in EYES for h in HEIGHTS]
    for name, text in (("Zoom.cs", f[KERNEL]), ("Places.cs", f[PLACES]), ("Harness.cs", HARNESS), ("Zoom.csproj", CSPROJ), ("in.txt", "\n".join(q))):
        with open(os.path.join(where, name), "w", encoding="utf-8") as h:
            h.write(text)
    for cmd in (["build", winbuild.win(os.path.join(where, "Zoom.csproj")), "-c", "Release", "--nologo", "-v", "quiet"],
                [winbuild.win(os.path.join(where, "bin", "Release", "net8.0", "Zoom.dll")), winbuild.win(os.path.join(where, "in.txt"))]):
        r = winbuild.run_interop_captured([dotnet] + cmd, cwd=where, capture_output=True, text=True, timeout=600)
        if r.returncode:
            raise RuntimeError("dotnet %s exited %d: %s" % (cmd[0][:5], r.returncode, (r.stdout + r.stderr)[-1500:]))
    out = [l.strip() for l in r.stdout.replace("\r", "").split("\n") if l.strip()]
    n, b = len(HEIGHTS), len(WALKS)
    if len(out) != n + b + n + n * len(EYES):
        raise RuntimeError("the kernel gave %d answers to %d questions" % (len(out), n + b + n + n * len(EYES)))
    say = [[float(x) for x in l.split()] for l in out[:n]]
    stands = [dict(zip(HEIGHTS, ([int(x) for x in l[1:].split(",") if x] for l in out[at:at + n]))) for at in range(n + b, len(out), n)]
    return dict({k: dict(zip(HEIGHTS, (v[i] for v in say))) for i, k in enumerate(("ground", "orbit", "shrink", "reach", "first", "middle", "last"))},
                walks=out[n:n + b], flat=stands[0], seen=stands[1:])


def wide(h):
    """The planet on the screen, as a tangent; the screen is 2 * tan(10 degrees) high."""
    return 1 / math.sqrt((h / 100.0) ** 2 - 1)


def k_one_stands_for_its_neighbours(k):
    """every-settlement-is-seen: up to the height 180 each has its own; farther out each that is left out has one that stands within the reach."""
    bad = ["at the height %d %d of %d have no seal" % (h, len(TOWNS) - len(k["flat"][h]), len(TOWNS)) for h in HEIGHTS if h <= 180 and len(k["flat"][h]) != len(TOWNS)]
    for h in HEIGHTS:
        reach, there = k["reach"][h] * 1.12, k["flat"][h]
        for i, (people, v) in enumerate(TOWNS):
            if i in there or any(math.dist(v, TOWNS[j][1]) <= reach / (1 if TOWNS[j][0] == people else 2.6) for j in there) or any(math.dist(v, o) <= reach / 2.6 for o in OWN):
                continue
            bad.append("at the height %d the settlement %d has no seal and no neighbour that stands for it" % (h, i))
            break
    return bad


def k_seals_apart(k):
    """seals-apart-and-inside: no seal is ever pushed, so those that stand must be far enough from each other where they are, and from the player's own,
    which is 1.12 as large and is never left out."""
    bad, focal = [], SCREEN / 2 / math.tan(math.radians(10))
    for e, seen in zip(EYES, k["seen"]):
        flat = math.hypot(e[0], e[2])
        east = (e[2] / flat, 0.0, -e[0] / flat)
        north = (e[1] * east[2] - e[2] * east[1], e[2] * east[0] - e[0] * east[2], e[0] * east[1] - e[1] * east[0])
        for h in HEIGHTS:
            if h < 186 or h >= 1000:                                    # closer the seals are only a hint over the towns; farther there are none
                continue
            size = 0.037 * SCREEN * k["shrink"][h]

            def on_screen(places):
                spots = []
                for v in places:
                    deep = h - 100 * dot(v, e)
                    spots.append((100 * dot(v, east) / deep * focal, 100 * dot(v, north) / deep * focal))
                return [p for p in spots if abs(p[0]) < 1.2 * SCREEN and abs(p[1]) < 0.55 * SCREEN]      # what a very wide window holds
            spots = on_screen(TOWNS[i][1] for i in seen[h])
            own = min([math.dist(a, b) for a in spots for b in on_screen(v for v in OWN if facing(v, e, h) > 0)] or [1e9])
            if own < size * (1 + 1.12) / 2:                             # the two half widths
                bad.append("at the height %d a seal of %.0f points stands %.0f from the player's own" % (h, size, own))
            near = min([math.dist(a, b) for n, a in enumerate(spots) for b in spots[:n]] or [1e9])
            if near < size * 1.08:
                bad.append("at the height %d two seals of %.0f points stand %.0f apart" % (h, size, near))
    return bad


def k_seals_shrink_and_thin(k):
    bad = []
    for h in HEIGHTS:
        want = 1.0 if h <= 380 else wide(h) / wide(380)
        if abs(k["shrink"][h] - want) > 1e-6:
            bad.append("at the height %d a seal is %.2f of its full size, with the planet it is %.2f" % (h, k["shrink"][h], want))
    for a, b in zip(HEIGHTS, HEIGHTS[1:]):
        if not set(k["flat"][b]) <= set(k["flat"][a]):
            bad.append("from the height %d to %d a seal comes that was not there: they only thin out" % (a, b))
    for h in (576, 620, 700, 794):
        n = [len(s[h]) for s in k["seen"]]
        if max(n) > 18 or max(n) < 4:
            bad.append("on the whole globe, height %d, %s seals stand; few is 4 to 18" % (h, n))
    g = k["ground"]
    if any(g[h] != 1 for h in HEIGHTS if h <= 819) or any(g[h] != 0 for h in HEIGHTS if h >= 1000) or not 1 > g[850] > g[900] > g[950] > 0:
        bad.append("the marks of the ground do not go by a gradual fade between 820 and 1000")
    a, b, c = k["first"], k["middle"], k["last"]
    if any(x[h] != 1 for x in (a, b, c) for h in HEIGHTS if h <= 700) or any(x[h] != 0 for x in (a, b, c) for h in HEIGHTS if h >= 1000) or not (a[794] == 0 and b[850] == 1 and b[900] == 0 and c[950] == 1):
        bad.append("the seals do not go one after another between 760 and 985")
    return bad


def k_seals_only_go(k):
    """seals-shrink-and-thin: on the way out none comes. Asked of each camera, while the seals have not all left: a seal that was wholly on the planet and
    left out at one height does not stand at a greater one. One nearer the rim than that is not drawn, and comes as the planet shows more of itself."""
    bad, focal = [], SCREEN / 2 / math.tan(math.radians(10))
    for e, seen in zip(EYES, k["seen"]):
        for a, b in zip(HEIGHTS, HEIGHTS[1:]):
            if b >= 1000:
                break
            disc = focal * math.tan(math.asin(100 / a))
            r = 0.037 * SCREEN / 2 * k["shrink"][a] * (0.4 + 0.6 * k["ground"][a])
            for i in set(seen[b]) - set(seen[a]):
                v = TOWNS[i][1]
                deg = max(-1.0, min(1.0, dot(v, e)))
                spot = focal * 100 * math.sqrt(1 - deg * deg) / (a - 100 * deg)
                if facing(v, e, a) > 0 and (disc - spot) / r >= 1.2:
                    bad.append("from the height %d to %d the seal of settlement %d comes, %.2f toward the camera" % (a, b, i, facing(v, e, b)))
    return bad


def k_one_join(k):
    """one-join: the wheel comes back where it went; what the button chose below that height stays."""
    bad = ["%s (from %d, %s): the ground came back at %s, wanted %s" % (w[:3] + (said, w[3])) for w, said in zip(WALKS, k["walks"]) if said != w[3]]
    o = k["orbit"]
    if o[1100] != 1 or o[1000] != 0 or not 0 < o[1050] < 1:
        bad.append("what belongs to the orbit does not come before the change of layer")
    return bad


def number(f, name):
    return float(re.search(r"\b%s = ([\d.]+)f" % name, f[CODE]).group(1))


def body(f, start):
    """A member of the C#, from its first words to the end of its braces."""
    s = bare(f[CODE])
    if start not in s:
        return ""
    s = s[s.index(start):]
    depth = 0
    for i, c in enumerate(s):
        depth += (c == "{") - (c == "}")
        if c == "}" and depth == 0:
            return s[:i + 1]
    return s


def smooth(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def t_every_settlement_is_seen(f):
    bad = []
    for name, member in (("the flat icon", "SkipPostfix"), ("the icon that keeps its size", "IconSharePostfix")):
        if "Ours(" not in body(f, "static void " + member):
            bad.append("%s of the game is not left out by what we draw" % name)
    ours = re.search(r"static bool Ours\(.*?;", bare(f[CODE]))
    if not ours or not all(w in ours.group(0) for w in ("On &&", "is Settlement", "Tile.Layer ==")):
        bad.append("Ours() takes more than the settlements of the ground, or takes them while nothing of ours is ready")
    if "RM_BiomesSettings.worldSettlements && ready" not in bare(f[CODE]):
        bad.append("the icons of the game are left out while the shaders are not there")
    if "ready = false;" not in body(f, "static void Fail"):
        bad.append("a fault does not give the icons of the game back")
    if not re.search(r"float share = t\.built \? sealShare : 1f;", body(f, "static void Place(")):
        bad.append("a settlement without a town has no seal close by")
    if "Must(Blank)" not in body(f, "static People NewPeople") or "FactionIcon" not in body(f, "static People NewPeople"):
        bad.append("a faction with no row gets no seal of its own")
    return bad


def t_seals_apart_and_inside(f):
    """The kernel half is k_seals_apart. Here: a seal stands on its tile and nowhere else, and goes before it hangs over the rim."""
    place, bad = body(f, "static void Place("), []
    if "static void Spread" in f[CODE] or re.search(r"\.spot\s*[-+*/]=", bare(f[CODE])) or len(re.findall(r"\.spot = ", bare(f[CODE]))) != 1:
        bad.append("a seal is moved off its tile")
    if "Quad(from, right, up, t, t.spot, Shape(t)," not in place:
        bad.append("a seal is not drawn on its tile")
    rim = re.search(r"t\.near = Smooth\((-?[\d.]+)f, ([\d.]+)f, \(disc - t\.spot\.magnitude\) / Radius\(t\)\);", place)
    if not rim or float(rim[1]) < 0 or float(rim[2]) < 1 or "t.seal = share * (t.own ? t.near : 1f) *" not in place or "disc - t.spot.magnitude >= 1.05f * Radius(t)" not in place:
        bad.append("a seal may hang over the rim")
    if "RM_KnownPlacesKernel.Shows(t.parts, reach, RM_WorldZoomKernel.Faces(Vector3.Dot(t.at, toward), far))" not in place or "reach = RM_WorldZoomKernel.Reach(far)" not in place:
        bad.append("the seals do not thin out toward the rim, where they would crowd")
    if not re.search(r"on = 1\.0 - smoothstep\(vWind\.w - [\d.]+, vWind\.w \+ 0\.0\d, length\(q - vWind\.yz\)\);\s*light \+= on \*", bare(f[SEAL])):
        bad.append("the glow of a seal goes on past the planet")
    return bad


def t_seals_shrink_and_thin(f):
    """The kernel half is k_seals_shrink_and_thin."""
    place, part, bad = body(f, "static void Place("), body(f, "static void Part()"), []
    if "* (float)RM_WorldZoomKernel.Shrink(far);" not in place or "sealPx = full;" not in place:
        bad.append("the seals do not shrink with the planet")
    if LEAVES not in place or "bool on = down &&" not in place or "stands = t.own ? 1.0 : !on ? 0.0 :" not in place or "t.turn = t.s.Tile.tileId * 0.618" not in part:
        bad.append("the seals do not fade before the view from orbit")
    if "t.s.Faction.GetUniqueLoadID()" not in part or "order.Where(t => !t.ring)" not in part or "order.Where(t => t.ring).Select(At)" not in part or "Part();" not in body(f, "static void Follow"):
        bad.append("a seal does not stand for its neighbours of the same people")
    return bad


def t_one_height_one_view(f):
    """What is drawn hangs on the height, the way that the camera looks and the chosen layer, never on what was drawn before; only a fade of a fifth of a second remembers."""
    place, draw, bad = body(f, "static void Place("), body(f, "static void Draw()"), []
    if "t.faded = RM_KnownPlacesKernel.Fade(t.faded, stands, step);" not in place or "fading |= t.faded > 0.0 && t.faded < 1.0;" not in place or "bool changed = fading;" not in draw:
        bad.append("a seal rests half faded, or jumps")
    if not re.search(r"public const double FadeSeconds = 0\.[12]\d*,", f[PLACES]):
        bad.append("the fade that remembers is longer than a moment")
    if re.search(r"altitude|CurrentZoom|TransitionPct", place):
        bad.append("the marks hang on a height of the game that is another one in the view from orbit")
    if "down != placedDown" not in draw:
        bad.append("a press of the button that chooses the layer does not place the seals again")
    return bad


def t_one_join(f):
    """The kernel half is k_one_join."""
    z, bad = bare(f[ZOOM]), []
    if "RM_WorldZoomKernel.BackToGround(__state.wanted, after, busy, ref held)" not in z or "PlanetLayer.Selected = ground;" not in z or "RM_WorldZoom.Patch(harmony);" not in f[LOOK]:
        bad.append("the wheel does not come back at the height where it went")
    if not re.search(r"if \(was == null \|\| Find\.World == null\) return;.*now = PlanetLayer\.Selected;", z, re.S):
        bad.append("a step of the camera while the game leaves the planet for its menu throws an error")
    if "if (!Prefs.ZoomSwitchWorldLayer || Current.ProgramState != ProgramState.Playing) return;" not in z:
        bad.append("it acts against the player's own switch of the game")
    if not re.search(r"if \(now != heldIn \|\|[^;]*\) heldIn = null;.*if \(now != was\).*bool held = heldIn == was;.*ref held\);\s*heldIn = held \? was : null;", z, re.S):
        bad.append("a refused crossing is not remembered, or outlives a change of layer")
    if not re.search(r"d\.altitude = camera - layer\.ExtraCameraAltitude;.*decay\(d\) = layer\.ExtraCameraAltitude - offset\(d\);\s*lastLayer\(d\) = layer;", z, re.S) \
            or "camera = __instance.altitude + offset(__instance) + decay(__instance)" not in z:
        bad.append("the camera jumps at the change of layer")
    if "float orbit = down ? RM_WorldZoom.Orbit(RM_WorldZoom.Height) : 1f" not in f[FX] or "Mathf.SmoothDamp(cloudShare, orbit," not in f[FX]:
        bad.append("the clouds come at once with the change of layer")
    m, reset = f[MOD], f[MOD].split("public static void ResetWorldLook()")[1].split("}")[0]
    if "public static bool worldZoomJoined = true;" not in m or '"worldZoomJoined", true);' not in m or "worldZoomJoined = true;" not in reset \
            or not re.search(r"CheckboxLabeled\([^;]*ref RM_BiomesSettings\.worldZoomJoined", m) or "if (!RM_BiomesSettings.worldZoomJoined) return;" not in z:
        bad.append("it has no switch that ships on, is saved and is reset")
    words = re.search(r'Matches\("(world map look[^"]*)", searchQuery\)', m)
    if not words or not {"zoom", "wheel"} <= set(words.group(1).split()):
        bad.append("a search for zoom or wheel hides the switch of the zoom")
    return bad


def t_others_stay(f):
    """Each patch of the game asks first whether the thing is ours; t_every_settlement_is_seen holds Ours() to the settlements of the ground."""
    asked = (("SkipPostfix", "if (!__result && Ours(worldObject))"), ("IconSharePostfix", "__result != 0f && Ours(wo)"), ("IconRectPostfix", "if (Seen(o,"))
    bad = ["%s changes a thing that is not ours" % m for m, words in asked if words not in body(f, "static void " + m)]
    if not re.search(r"if \(![^)]*Drawing \|\| !Seen\(obj[^;]*return true;", body(f, "static bool BracketPrefix")):
        bad.append("BracketPrefix changes a thing that is not ours")
    if "|| !Ours(o) ||" not in body(f, "static bool Seen("):
        bad.append("Seen() moves a thing that is not ours")
    return bad


def t_signs_beside_the_seals(f):
    aside, bad = body(f, "public static bool StepAside"), []
    if not re.search(r"if \(!RM_WorldSettlements\.StepAside\(ref c, size / 2f\)\) \{ faded\[i\] = 0\.0; continue; \}(?:(?!\bc [+]?= ).)*?var r = new Rect\(c\.x", bare(f[SIGN]), re.S):
        bad.append("a sign of a marked place is drawn before it steps aside")
    keep = re.search(r"Radius\(t\) \* \(t\.ring \? ([\d.]+)f : ([\d.]+)f\) : townPx \* ([\d.]+)f\) \+ r \* ([\d.]+)f", aside)
    if not keep or float(keep[1]) < 1.17 or float(keep[2]) < 1 or float(keep[3]) < 0.4 or float(keep[4]) < 0.7 or not re.search(r"p \+= .*\* \(keep - l\);", aside):
        bad.append("a sign stays on a seal or on a town")
    if "if (!calm) continue;" not in aside or not aside.rstrip("} \n").endswith("return false;"):
        bad.append("a sign with no room is drawn")
    if "holoOf != null && InHologram(p, r)) return false;" not in aside:
        bad.append("a sign lies over the hologram")
    if "c = new Vector2((p.x + w) / scale, (h - p.y) / scale);" not in aside or "new Vector2(c.x * scale - w, h - c.y * scale)" not in aside:
        bad.append("the place of a sign is turned into points of the screen in one way and back in another")
    return bad


def t_lit_once(f):
    s = bare(f[FX]).split("static void FollowTowns")[1]
    return [] if re.search(r"ours && RM_WorldSettlements\.LitByUs\(s\)\) continue;", s) and "ours == townsOurs" in s and "bool ours = RM_WorldSettlements.LightsOurs;" in s \
        and "public static bool LightsOurs => Drawing && PlanetLayer.Selected.IsRootSurface &&" in f[CODE] \
        and "public static bool LitByUs(Settlement s) => On && s.Faction != null && !s.Faction.IsPlayer && LookOf(s.Faction)?.town != null;" in bare(f[CODE]) else ["a town of ours also stands in the lights of RM_FxTowns"]


def t_the_click_finds_the_picture(f):
    rect, seen = body(f, "static void IconRectPostfix"), body(f, "static bool Seen(")
    bad = [] if "Seen(o" in rect and "__result = new Rect(__result.center.x - size * factor / 2f, __result.center.y - size * factor / 2f," in rect else ["the rectangle of the game does not lie on the picture"]
    if not re.search(r"size = \(t\.seal > 0\.4f \? 2f \* Radius\(t\) : t\.built && townShare > 0\.1f \? townPx \* 0\.85f : t\.under \? 0f : tilePx \* 0\.8f\) / Prefs\.UIScale;", seen):
        bad.append("the rectangle is not as wide as what is seen, or one without a seal is found through the seal of its neighbour")
    if "t.under = t.near > 0f && t.seal <= 0.4f && shown.Any(o => o.seal > 0.4f" not in body(f, "static void Place(") or "!t.under) return t;" not in body(f, "static Town Under("):
        bad.append("the mouse names a settlement that lies under the seal of another")
    return bad


def t_town_or_seal(f):
    n = [number(f, k) for k in ("townFrom", "townGone", "sealFrom", "sealWhole")]
    out = [a for a in range(125, 1101) if not 0.85 <= 1 - smooth(n[0], n[1], a) + smooth(n[2], n[3], a) <= 1.45]
    bad = ["town and seal together are not about one at the heights %d to %d" % (out[0], out[-1])] if out else []
    both = [a for a in range(125, 1101) if smooth(n[0], n[1], a) < 1 and smooth(n[2], n[3], a) > 0]
    if both and both[-1] - both[0] > 0.15 * both[0]:      # "a tenth of the height"
        bad.append("town and seal are both seen over a wide band, the heights %d to %d" % (both[0], both[-1]))
    return bad


def t_dark_behind_the_hologram(f):
    s, bad = bare(f[HOLO]), []
    c = {k: float(v) for k, v in re.findall(r"\b(Back|Edge|Up|NameAt) = ([\d.]+)", s)}
    num = r"([\d.]+)"
    e = re.search(r"d2 = dot\(m, m\) / \(# \* #\), back = Back \* exp\(-d2 \* d2 \* d2\);".replace("#", num), s)
    n = re.search(r"vec2\(uMaterial\._Name\.w, NameAt\)\) / vec2\(uMaterial\._Name\.x \* # \+ #, uMaterial\._Name\.y \+ #\);\s*float oval = dot\(n, n\), behind = Back \* exp\(-oval \* oval\);".replace("#", num), s)
    if not e or not n or len(c) != 4:
        return ["the dark of the hologram cannot be read from the shader"]
    d2 = 0.25 / (float(e[1]) * float(e[2]))
    if c["Back"] * math.exp(-d2 ** 3) < 0.30 or c["Edge"] < 0.5 or not re.search(r"\(1\.0 - Edge \* smoothstep\([\d.]+, [\d.]+, wide\)\)", s):
        bad.append("it is not dark enough behind the sign")
    k, px, py = (float(v) for v in n.groups())
    w, h = 0.8, 0.13     # half of a short name
    if c["Back"] * math.exp(-((w / (w * k + px)) ** 2 + (h / (h + py)) ** 2) ** 2) < 0.20 or not re.search(r"i < 9.*?Widgets\.Label", f["RM_WorldSettlements.cs"], re.S):
        bad.append("it is not dark enough behind the name, or its letters have no dark edge")
    if not 0.15 <= py <= 0.40 or float(e[1]) > 0.80:
        bad.append("the dark behind the name ends hard, or it is a cloud")
    if c["Back"] > 0.55:
        bad.append("the dark is soot on bright sand")
    if not re.search(r"cover = 1\.0 - \(1\.0 - dark\)", s) or not re.search(r"dark = 1\.0 - \(1\.0 - glass\)", s) or not re.search(r"pow\(back, 4\.0\) \+ pow\(behind, 4\.0\)", s):
        bad.append("the dark does not cover the ground")
    if number(f, "SignUp") != c["Up"] or number(f, "NameAt") != c["NameAt"]:
        bad.append("the C# writes the name where the shader has no dark")
    return bad


def t_own_is_marked(f):
    people, place = body(f, "static People NewPeople"), body(f, "static void Place(")
    bad = [] if "own ? sealQueue + 1 : sealQueue" in people and "|| own) return p;" in people else ["the player's own is not over the others, or loses its seal to a town"]
    if "ring = own ||" not in body(f, "static void Follow") or "t.ring ? 1f : 0f" not in place or "vWind.x > 0.5" not in bare(f[SEAL]):
        bad.append("the player's own has no ring")
    if "ownPx = Mathf.Max(full * 1.12f, ownLeast * Prefs.UIScale);" not in place or number(f, "ownLeast") < 10 or "stands = t.own ? 1.0 :" not in place or "(t.own ? t.near : 1f)" not in place:
        bad.append("the player's own is lost from afar")
    if not re.search(r"public static bool Drawing => [^;]*\|\| PlanetLayer\.Selected\.Def\.isSpace &&[^;]*;", f[CODE]):
        bad.append("the player's own is not seen from orbit")
    return bad


def t_a_row_is_whole(f):
    bad, taken = [], set()
    for r in ET.fromstring(f["rows"].encode()):
        name = r.findtext("defName")
        if r.get("MayRequire") != "mandrake.rm.biomes":
            bad.append("%s is an error without Baroque Biomes" % name)
        for x in [li.text for li in r.findall("factions/li")] or [None]:
            if x not in f["factions"].split("\n") or x in taken:
                bad.append("%s names no faction that exists, or one that another row has: %s" % (name, x))
            taken.add(x)
        for part in ("town", "ground", "lamps", "seal", "sign"):
            if "/Textures/%s.png\n" % r.findtext(part) not in f["pictures"] + "\n":
                bad.append("%s has no picture %s" % (name, r.findtext(part)))
        spots = [[float(v) for v in re.findall(r"-?[\d.]+", li.text)] for li in r.findall("chimneys/li")]
        if len(spots) > 3 or any(len(p) != 2 or not 0 <= min(p) <= max(p) <= 1 for p in spots):
            bad.append("%s has a chimney off its town, or more than three" % name)
    if "/Textures/%s.png" % re.search(r'Blank = "(.+?)"', f[CODE]).group(1) not in f["pictures"]:
        bad.append("the blank seal has no picture")
    return bad


def t_the_shaders_are_whole(f):
    bad, defs = [], {d.findtext("defName"): d.find("shaderProgram") for d in ET.fromstring(f["defs"].encode())}
    asked = set(re.findall(r'NewMaterial\("(\w+)"', f[CODE]))
    if asked != set(defs):
        bad.append("the C# asks for %s and there is %s" % (sorted(asked), sorted(defs)))
    fields = set(re.findall(r"vec4 (_\w+);", f["RM_WorldSettle.glsl"]))
    for w in set(re.findall(r'(?:SetVector|PropertyToID)\("(_\w+?)"', f[CODE])) - fields - {"_Smoke"}:
        bad.append("the C# sets %s, which the shaders do not have" % w)
    for n, p in defs.items():
        for tag in ("vertexShaderFileName", "fragmentShaderFileName"):
            if p.findtext(tag) not in f:
                bad.append("%s needs %s" % (n, p.findtext(tag)))
        if p.findtext("depthWrite") != "false" or (p.findtext("blendSrcFactor"), p.findtext("blendDstFactor")) != ("One", "OneMinusSrcAlpha"):
            bad.append("%s writes depth or mixes in another way than its shader gives" % n)
    for file in (HOLO, SEAL, TOWN, GROUND, "RM_WorldSettle.glsl"):
        for lo, hi in re.findall(r"smoothstep\(\s*(-?[0-9.]+)\s*,\s*(-?[0-9.]+)\s*,", bare(f[file])):
            if float(lo) >= float(hi):
                bad.append("%s has undefined smoothstep edges %s, %s" % (file, lo, hi))
    return bad


def t_over_and_under(f):
    q = {k: int(v) for k, v in re.findall(r"(groundQueue|townQueue|sealQueue) = (\d+)", f[CODE])}
    fx = {r.findtext("defName"): int(r.findtext("queue")) for r in ET.fromstring(read(os.path.join(V17, "Defs", "WorldEffects", "RM_WorldEffects.xml")).encode())}
    ok = 3512 < q["groundQueue"] < 3540 < q["townQueue"] < fx["RM_FxClouds"] and 3610 < q["sealQueue"]
    return [] if ok else ["the ground, the towns or the seals are drawn in the wrong place of the order"]


def t_ships_on_and_switches(f):
    m, reset = f[MOD], f[MOD].split("public static void ResetWorldLook()")[1].split("}")[0]
    bad = [] if "public static bool worldSettlements = true;" in m else ["it does not ship on"]
    if 'Scribe_Values.Look(ref worldSettlements, "worldSettlements", true);' not in m:
        bad.append("the switch is not saved")
    if "worldSettlements = true;" not in reset:
        bad.append("a reset does not switch it on")
    if not re.search(r"CheckboxLabeled\([^;]*ref RM_BiomesSettings\.worldSettlements", m):
        bad.append("the settings page has no switch")
    if "RM_WorldSettlements.Build(layer);" not in f[LOOK] or "RM_WorldSettlements.Patch(harmony);" not in f[LOOK]:
        bad.append("it is never built, or never drawn")
    draw = body(f, "static void DrawPostfix")
    if "On != wasOn" not in draw or "Notify_StaticWorldObjectPosChanged" not in draw:
        bad.append("the icons of the game do not come back at once")
    return bad


def t_the_hide_button_places_again(f):
    """Place() reads the game's button that hides the icons; a press moves nothing else, so Draw() has to see it."""
    draw = body(f, "static void Draw()")
    seen = re.search(r"Follow\(layer\.planetLayer\);.*foreach \(Town (\w+) in order\) (\w+) = [^;]*ExpandableWorldObjectsUtility\.HiddenByRules\(\1\.s\)[^;]*;\s*"
                     r"if \(\2 != (\w+)\) \{ \3 = \2; changed = true; \}.*if \(changed \|\| down != placedDown \|\| now != placedFor[^;]*\) Place\(", draw, re.S)
    return [] if seen else ["a press of the button that hides the icons does not place the seals again"]


def t_live_zoom_row(f):
    """The row of the live proof of the zoom that reads seals-shrink-and-thin, asked about walks made here: it fails when a seal comes back on the way out."""
    proof = {"__file__": os.path.join(HERE, "prove_world_zoom_live.py"), "__name__": "zoom_proof"}
    exec(compile(f["prove_zoom"], proof["__file__"], "exec"), proof)

    def walk(*steps):
        return [{"way": "out", "height": h, "seals": len(o) + 1, "others": o, "width": 24.0 if o else 0, "planet": 1000.0} for h, o in steps]
    over = 0                                                                  # the tile under the camera; the others stand straight below it, but for these two

    def off(degrees):
        return (math.sin(math.radians(degrees)), math.cos(math.radians(degrees)), 0.0)
    vec = {t: off(0) for t in range(13)}
    vec.update({98: off(60), 99: off(69)})                                    # well inside the rim at 600; over it at 600, wholly on the planet at 794
    said = (("seals that only go", walk((600, [1, 2, 3]), (700, [1, 2]), (1050, [])), True),
            ("the same count of another seal", walk((600, [1, 2, 3]), (700, [1, 4]), (1050, [])), False),
            ("10, 6 and 12 seals", walk((600, list(range(10))), (700, list(range(6))), (800, list(range(12))), (1050, [])), False),
            ("a seal that comes below the whole globe", walk((300, [1]), (500, [1, 2]), (600, [1, 2]), (1050, [])), True),
            ("a seal that the planet shows as it grows smaller", walk((600, [1, 2]), (794, [1, 99]), (1050, [])), True),
            ("a seal that comes where the rim was far off", walk((600, [1, 2]), (794, [1, 98]), (1050, [])), False),
            ("a seal that comes where no other stood", walk((600, []), (794, [1]), (1050, [])), False))
    bad = ["%s: the row says %s" % (what, "PASS" if not ok else "FAIL") for what, w, ok in said if proof["shrink_and_thin"](w, (0, 0), vec, over)[1] is not ok]
    if '"others": sorted(t for t, s in stand.items() if not s[0] and s[1] > 0.05),' not in f["prove_zoom"] or 'row("seals-shrink-and-thin", *shrink_and_thin(walk, ' not in f["prove_zoom"] \
            or '"planet": float(re.search(r"planet=([\\d.]+)", said)[1])' not in f["prove_zoom"] or "worldgeom.Geometry(21872).vec, a.over))" not in f["prove_zoom"]:
        bad.append("the walk does not keep the seals of others, or the row is not read from them")
    return bad


def t_bench_usage(f):
    """Each option that the usage lines of the bench offer is one that it takes."""
    usage = f["bench"].split('"""')[1].split("It needs")[0]
    takes = set(re.findall(r'add_argument\("(--[\w-]+)"', f["bench"]))
    return ["the bench offers %s and refuses it" % o for o in sorted(set(re.findall(r"--[\w-]+", usage)) - takes)]


REPAINTED_SEALS = ("Deepwater", "Helix")
# The user, 2026-12-31, of the town seals: "I like your new ascendant helix and deepwater compact. the others should be restored to the older coins."
# {people: (the drawing of the seal, a hash of its file; then the seal, the sign of the hologram and the icon of the faction, each a hash of its pixels)}.
# Another picture here needs his word; then its row changes with it.
KEPT_COINS = {
    "Hive": ("0ca376ac1f5a1541", "5c537f95a29cab45", "1e646319e1136c59", "8c8cee164452bac0"),
    "Wildsteam": ("838d587b9885f2fb", "25d9a2597295f5f2", "b4cdb83ca4437a63", "f4331510fa727540"),
    "Junkers": ("18316584510ebcbf", "8e724821d6874226", "1106f5256f7a643b", "d0c643242f86a8e6"),
    "Deepwater": ("86e700ee57603ce2", "8cc78a97af7ca8f0", "fc5a921f80fbdfac", "01f9190c74c64e14"),
    "Helix": ("c2ffeb640f7b8bbc", "093d77593a8acd59", "8b510846e4d74a9a", "a3550067379c865c"),
}


def signs_apart(one, other):
    """How unlike two masks are, 0 to 1: one less the share of both that lies in both, each cut to its own sign and brought to one size."""
    import numpy as np
    from PIL import Image

    def fit(m):
        y, x = np.where(m)
        if not len(y):
            return np.zeros((64, 64), bool)
        return np.asarray(Image.fromarray((m[y.min():y.max() + 1, x.min():x.max() + 1] * 255).astype("uint8")).resize((64, 64), Image.BOX)) > 127
    a, b = fit(one), fit(other)
    union = float((a | b).sum())
    return 1.0 if union == 0 else 1 - float((a & b).sum()) / union


def seal_emblem(path, params):
    """The bright inner relief of a repainted seal, as a boolean mask inside the rim."""
    import numpy as np
    from PIL import Image, ImageFilter
    lo, hi, warm, plain = params
    im = Image.open(path).convert("RGBA")
    n = im.size[0]
    rgb = np.asarray(im.convert("RGB").filter(ImageFilter.GaussianBlur(0.8)), np.float32) / 255.0
    l = np.asarray(im.convert("L").filter(ImageFilter.GaussianBlur(0.65)), np.float32) / 255.0
    y, x = (np.mgrid[0:n, 0:n].astype(np.float32) + 0.5) / n - 0.5
    score = l + warm * (rgb[..., 0] - rgb[..., 2]) + plain * (rgb.max(-1) - rgb.min(-1))
    m = (score > (lo + hi) / 2.0) & (np.hypot(x, y) < 0.420)
    opened = Image.fromarray((m * 255).astype("uint8")).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))
    return np.asarray(opened) > 127


def settlement_art():
    """(the mod of the peoples, {name: value} of the top of bake_settlement_art.py, {people: its icon})"""
    import ast
    mod = os.path.join(ROOT, "src", "RimUtinni", "UtinniPatches")
    tree = ast.parse(read(os.path.join(mod, "bake_settlement_art.py")))
    value = {n.targets[0].id: n.value for n in tree.body if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)}
    return mod, value, {k.arg: k.value.value for k in value["ICONS"].keywords}


def t_kept_coins(swap=None):
    """The five coins that the user ruled on are the pictures that he kept: the drawing, the seal, the sign of the hologram and the icon of the faction."""
    import io
    from PIL import Image
    mod, _, icons = settlement_art()
    world, bad, absent = os.path.join(mod, "Textures", "World"), [], []
    for k, want in KEPT_COINS.items():
        p = (swap or {}).get(k, k)
        paths = (os.path.join(ROOT, "design", "specs", "2026-12-30-world-map-settlements", "assets", "seals", p + ".webp"), os.path.join(world, "RUT_Settlements", "Seals", p + ".png"),
                 os.path.join(world, "RUT_Settlements", "Signs", p + ".png"), os.path.join(world, "JawaFactions", icons[p] + ".png"))
        for path, kept in zip(paths, want):
            if not os.path.exists(path):
                absent.append(os.path.relpath(path, ROOT))
                continue
            with open(path, "rb") as fh:
                data = fh.read()
            if path.endswith(".png"):
                im = Image.open(io.BytesIO(data)).convert("RGBA")
                data = repr(im.size).encode() + im.tobytes()
            if hashlib.sha256(data).hexdigest()[:16] != kept:
                bad.append("%s is not the picture that the user kept on 2026-12-31: put it back from git (KEPT_COINS)" % os.path.relpath(path, ROOT))
    if absent and not bad:
        return ["UNMEASURED: %d picture(s) not on disk, the first is %s (a slim clone: scratch_clone.py shape . --media src/RimUtinni/UtinniPatches/Textures/World design/specs/2026-12-30-world-map-settlements)"
                % (len(absent), absent[0])]
    return bad


# an xpath that selects a player's faction: by isPlayer, by the parent of them all, or by the defName of one of the game (Core, Odyssey, Anomaly, read 2026-12-31)
PLAYER_FACTION = r"isPlayer|PlayerFactionBase|PlayerColony|PlayerTribe|GravshipCrew|ResearchExpedition"


def gives_the_player_an_icon(patch):
    """One operation of the patch file, nested or not, selects a player's faction and names factionIconPath in its xpath or in its value."""
    for op in ET.fromstring(patch.encode()).iter():
        xpath, value = op.findtext("xpath") or "", op.find("value")
        if re.search(PLAYER_FACTION, xpath) and ("factionIconPath" in xpath or value is not None and value.find(".//factionIconPath") is not None):
            return True
    return False


def t_the_clan_keeps_the_icon_of_the_game(patches=None, files=None):
    """The user, 2026-12-31: the clan of the player has no sign of ours. No patch of the mod of the peoples gives a player's faction an icon, and no such picture is there."""
    mod = settlement_art()[0]
    if patches is None:
        patches = [read(os.path.join(at, n)) for at, _, names in os.walk(os.path.join(mod, "Patches")) for n in names if n.endswith(".xml")]
    bad = ["a patch of UtinniPatches gives the faction of the player an icon" for x in patches if gives_the_player_an_icon(x)]
    gone = (os.path.join(mod, "Textures", "World", "JawaFactions", "UtinniClan.png"), os.path.join(ROOT, "design", "specs", "2026-12-30-world-map-settlements", "assets", "seals", "Clan.webp"))
    return bad + ["%s is back: the user put the clan back to the icon of the game" % os.path.relpath(p, ROOT) for p in gone if (p in files if files is not None else os.path.exists(p))]


def t_one_people_one_sign(swap=None, seal_swap=None, from_seal=None, chosen=None):
    """The two peoples whose seal was painted again show the same sign in the hologram and as the icon of the faction, and the bake and the cut write no icon or seal of another people."""
    import ast
    import numpy as np
    from PIL import Image
    mod, value, icons = settlement_art()
    params = {k.arg: ast.literal_eval(k.value) for k in value["FROM_SEAL"].keywords}
    method = ast.parse(read(os.path.join(ROOT, "design", "specs", "2026-12-30-world-map-settlements", "method", "seals_again.py")))
    cut = next(n.value for n in method.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "CHOSEN")
    bad = []
    for what, have in (("FROM_SEAL in bake_settlement_art.py", from_seal or params), ("CHOSEN in seals_again.py", chosen or [k.arg for k in cut.keywords])):
        if sorted(have) != sorted(REPAINTED_SEALS):
            bad.append("%s names %s; the user took the new sign of %s alone" % (what, ", ".join(sorted(have)), " and ".join(REPAINTED_SEALS)))
    new = [k for k in REPAINTED_SEALS if k in params]
    world = os.path.join(mod, "Textures", "World")
    if not os.path.exists(os.path.join(world, "JawaFactions")):
        return ["UNMEASURED: no picture on disk (a slim clone: scratch_clone.py shape . --media src/RimUtinni/UtinniPatches/Textures/World)"]
    sign = {k: np.asarray(Image.open(os.path.join(world, "RUT_Settlements", "Signs", k + ".png")).convert("RGBA"))[..., 3] > 60 for k in new}
    for k in new:
        a = np.asarray(Image.open(os.path.join(world, "JawaFactions", icons[(swap or {}).get(k, k)] + ".png")).convert("RGBA")).astype(int)
        icon = (a[..., :3].mean(-1) > 50) & (a[..., 3] > 60)
        far = {o: signs_apart(icon, sign[o]) for o in new}
        if min(far, key=far.get) != k or far[k] > 0.25:
            bad.append("the icon %s is not the sign of the seal of %s (%.2f unlike): run bake_settlement_art.py" % (icons[k], k, far[k]))
        seal = seal_emblem(os.path.join(world, "RUT_Settlements", "Seals", (seal_swap or {}).get(k, k) + ".png"), params[k])
        far_seal = {o: signs_apart(seal, sign[o]) for o in new}
        if min(far_seal, key=far_seal.get) != k or far_seal[k] > 0.25:
            bad.append("the hologram sign of %s does not match its seal %s.png (%.2f unlike): run bake_settlement_art.py" % (k, k, far_seal[k]))
    return bad


def t_dll_built_from_source():
    rows_ = [l.split() for l in read(DLL + ".srchash").splitlines() if l.strip()]
    with open(DLL, "rb") as fh:
        if [r[2] for r in rows_ if r[:2] == ["#", "dll:"]] != [hashlib.sha256(fh.read()).hexdigest()]:
            return ["the committed DLL is not the one its .srchash stamped"]
    have = {os.path.basename(r[1]): r[0] for r in rows_ if r[0] != "#"}
    bad = []
    for n in SOURCES:
        with open(os.path.join(SRC, n), "rb") as fh:
            if have.get(n) != hashlib.sha256(fh.read()).hexdigest():
                bad.append("the DLL was not built from this %s: run winbuild.py" % n)
    return bad


MUTANTS = (  # (the check that must go red, file, old, new)
    (t_live_zoom_row, "prove_zoom", " and not back)", ")"),
    (t_live_zoom_row, "prove_zoom", "1 - spot >= 1.2 * size", "1 - spot >= -9 * size"),
    (t_live_zoom_row, "prove_zoom", "1 - spot >= 1.2 * size", "1 - spot >= 12 * size"),
    (t_bench_usage, "bench", "[--hover view:Name ..]", "[--hover view:Name ..] [--crop N]"),
    (t_live_zoom_row, "prove_zoom", "if q[\"height\"] >= least and", "if False and"),
    (t_live_zoom_row, "prove_zoom", "\"others\": sorted(t for t, s", "\"others\": sorted(0 for t, s"),
    (t_every_settlement_is_seen, CODE, "if (!__result && Ours(worldObject)) __result = true;", ""),
    (t_every_settlement_is_seen, CODE, "RM_BiomesSettings.worldSettlements && ready", "RM_BiomesSettings.worldSettlements"),
    (t_every_settlement_is_seen, CODE, "ready = false; tellGame = true;", "tellGame = true;"),
    (t_every_settlement_is_seen, CODE, "t.built ? sealShare : 1f;", "sealShare;"),
    (t_every_settlement_is_seen, CODE, ": f.def.FactionIcon }", ": null }"),
    (t_seals_apart_and_inside, CODE, "Quad(from, right, up, t, t.spot, Shape(t),", "Quad(from, right, up, t, t.spot * 0.9f, Shape(t),"),
    (t_seals_apart_and_inside, CODE, "t.near = t.seal = 0f;", "t.near = t.seal = 0f; t.spot += Vector2.one;"),
    (t_seals_apart_and_inside, CODE, "t.near = Smooth(0.2f, 1.2f,", "t.near = Smooth(-1f, 0.2f,"),
    (t_seals_apart_and_inside, CODE, "RM_WorldZoomKernel.Faces(Vector3.Dot(t.at, toward), far)", "1.0"),
    (t_seals_apart_and_inside, CODE, "RM_WorldZoomKernel.Faces(Vector3.Dot(t.at, toward), far)", "Vector3.Dot(t.at, -d.normalized)"),
    (t_seals_shrink_and_thin, CODE, "* (float)RM_WorldZoomKernel.Shrink(far);", ";"),
    (t_seals_shrink_and_thin, CODE, LEAVES, ";"),
    (t_seals_apart_and_inside, CODE, "disc - t.spot.magnitude >= 1.05f * Radius(t)", "true"),
    (t_seals_shrink_and_thin, CODE, "t.turn = t.s.Tile.tileId * 0.6180339887498949 % 1.0;", ""),
    (t_seals_shrink_and_thin, CODE, "bool on = down && ", "bool on = "),
    (t_seals_shrink_and_thin, CODE, "t.s.Faction.GetUniqueLoadID()", "t.s.GetUniqueLoadID()"),
    (t_one_height_one_view, CODE, "RM_KnownPlacesKernel.Fade(t.faded, stands, step)", "stands"),
    (t_one_height_one_view, CODE, "bool changed = fading;", "bool changed = false;"),
    (t_one_height_one_view, CODE, "changed || down != placedDown || now", "changed || now"),
    (t_one_height_one_view, CODE, "float far = from.magnitude;", "float far = Find.WorldCameraDriver.altitude;"),
    (t_one_height_one_view, PLACES, "FadeSeconds = 0.2,", "FadeSeconds = 2.0,"),
    (t_one_join, ZOOM, "PlanetLayer.Selected = ground;", ""),
    (t_one_join, ZOOM, "if (!Prefs.ZoomSwitchWorldLayer || Current", "if (Current"),
    (t_one_join, ZOOM, "now != heldIn || ", ""),
    (t_one_join, ZOOM, "was == null || Find.World == null", "was == null"),
    (t_one_join, ZOOM, "heldIn = held ? was : null;", ""),
    (t_one_join, MOD, "rocks zoom wheel", "rocks"),
    (t_one_join, ZOOM, "lastLayer(d) = layer;", ""),
    (t_one_join, FX, "Mathf.SmoothDamp(cloudShare, orbit,", "Mathf.SmoothDamp(cloudShare, down ? 0f : 1f,"),
    (t_one_join, LOOK, "RM_WorldZoom.Patch(harmony);", ""),
    (t_one_join, MOD, '"worldZoomJoined", true);', '"worldZoomJoined", false);'),
    (t_one_join, ZOOM, "if (!RM_BiomesSettings.worldZoomJoined) return;", ""),
    (t_seals_apart_and_inside, SEAL, "light += on * ", "light += "),
    (t_others_stay, CODE, "!__result && Ours(worldObject)", "!__result"),
    (t_others_stay, CODE, "__result != 0f && Ours(wo)", "__result != 0f"),
    (t_others_stay, CODE, "|| !Ours(o) ||", "||"),
    (t_others_stay, CODE, "if (Seen(o, out", "if (!Seen(o, out"),
    (t_others_stay, CODE, "!Drawing || !Seen(obj", "!Drawing || Seen(obj"),
    (t_signs_beside_the_seals, SIGN, "if (!RM_WorldSettlements.StepAside(ref c, size / 2f)) { faded[i] = 0.0; continue; }", ""),
    (t_signs_beside_the_seals, CODE, "t.ring ? 1.25f : 1.03f", "t.ring ? 0.50f : 1.03f"),
    (t_signs_beside_the_seals, CODE, "* (keep - l);", "* 0f;"),
    (t_signs_beside_the_seals, CODE, "if (!calm) continue;", ""),
    (t_signs_beside_the_seals, CODE, "holoOf != null && InHologram(p, r)", "false"),
    (t_signs_beside_the_seals, CODE, "(h - p.y) / scale", "(h + p.y) / scale"),
    (t_lit_once, FX, "ours && RM_WorldSettlements.LitByUs(s)", "false"),
    (t_lit_once, FX, "&& ours == townsOurs", ""),
    (t_lit_once, CODE, "On && s.Faction != null && !s.Faction.IsPlayer && LookOf(s.Faction)?.town != null", "false"),
    (t_the_click_finds_the_picture, CODE, "t.under ? 0f : tilePx", "tilePx"),
    (t_the_click_finds_the_picture, CODE, "t.near > 0f && !t.under) return t;", "t.near > 0f) return t;"),
    (t_the_click_finds_the_picture, CODE, "if (Seen(o, out float size))", "float size = 1f;"),
    (t_lit_once, FX, "bool ours = RM_WorldSettlements.LightsOurs;", "bool ours = false;"),
    (t_town_or_seal, CODE, "townGone = 200f", "townGone = 250f"),
    (t_town_or_seal, CODE, "sealFrom = 176f, sealWhole = 194f", "sealFrom = 196f, sealWhole = 230f"),
    (t_town_or_seal, CODE, "townFrom = 180f, townGone = 200f;          // the town fades between these\n        public static float sealFrom = 176f, sealWhole = 194f;",
     "townFrom = 150f, townGone = 300f;          // the town fades between these\n        public static float sealFrom = 150f, sealWhole = 300f;"),   # the sum is 1 everywhere, the band is wide
    (t_dark_behind_the_hologram, HOLO, "Back = 0.38", "Back = 0.20"),
    (t_dark_behind_the_hologram, HOLO, "Back = 0.38", "Back = 0.70"),
    (t_dark_behind_the_hologram, HOLO, "(0.66 * 0.66)", "(0.45 * 0.45)"),
    (t_dark_behind_the_hologram, HOLO, "_Name.y + 0.24", "_Name.y + 0.02"),
    (t_dark_behind_the_hologram, HOLO, "(1.0 - glass)", "1.0"),
    (t_dark_behind_the_hologram, HOLO, "+ pow(behind, 4.0)", ""),
    (t_dark_behind_the_hologram, HOLO, "Edge = 0.78", "Edge = 0.10"),
    (t_dark_behind_the_hologram, HOLO, "* 1.15 + 0.20", "* 0.50 + 0.20"),
    (t_dark_behind_the_hologram, HOLO, "vec2(uMaterial._Name.w, NameAt)", "vec2(0.0, NameAt)"),
    (t_dark_behind_the_hologram, "RM_WorldSettlements.cs", "i < 9; i++", "i < 0; i++"),
    (t_dark_behind_the_hologram, CODE, "NameAt = 2.18f", "NameAt = 2.50f"),
    (t_own_is_marked, CODE, "own ? sealQueue + 1 : sealQueue", "sealQueue"),
    (t_own_is_marked, CODE, "ring = own || s.HasMap", "ring = s.HasMap"),
    (t_own_is_marked, CODE, "Mathf.Max(full * 1.12f, ownLeast * Prefs.UIScale)", "full * 1.12f"),
    (t_own_is_marked, CODE, "stands = t.own ? 1.0 :", "stands ="),
    (t_own_is_marked, CODE, "PlanetLayer.Selected.Def.isSpace &&", "false &&"),
    (t_a_row_is_whole, "rows", "<li>TribeCivil</li>", "<li>?</li>"),
    (t_a_row_is_whole, "rows", "<li>TribeCivil</li>", "<li>Empire</li>"),
    (t_a_row_is_whole, "rows", "<li>TribeCivil</li>", "<li>TribeCivill</li>"),
    (t_a_row_is_whole, "rows", "<li>RUT_Jawa_Junkers</li>", "<li>RUT_Jawa_Junker</li>"),
    (t_a_row_is_whole, "rows", "Seals/Hutts<", "Seals/Hutt<"),
    (t_a_row_is_whole, "rows", ' MayRequire="mandrake.rm.biomes"', ""),
    (t_a_row_is_whole, CODE, "World/RM_Settlements/Blank", "World/RM_Settlements/None"),
    (t_the_shaders_are_whole, "defs", "RM_WorldSettleSeal.frag.glsl", "RM_WorldSettleSeals.frag.glsl"),
    (t_the_shaders_are_whole, "defs", "<blendSrcFactor>One</blendSrcFactor>", "<blendSrcFactor>SrcAlpha</blendSrcFactor>"),
    (t_the_shaders_are_whole, "RM_WorldSettle.glsl", "vec4 _Coast;", "vec4 _Shore;"),
    (t_over_and_under, CODE, "groundQueue = 3530", "groundQueue = 3545"),
    (t_over_and_under, CODE, "sealQueue = 3611", "sealQueue = 3551"),
    (t_ships_on_and_switches, MOD, "public static bool worldSettlements = true;", "public static bool worldSettlements;"),
    (t_ships_on_and_switches, MOD, 'Scribe_Values.Look(ref worldSettlements, "worldSettlements", true);', ""),
    (t_ships_on_and_switches, LOOK, "RM_WorldSettlements.Build(layer);", ""),
    (t_ships_on_and_switches, CODE, "if (On != wasOn || tellGame)", "if (tellGame)"),
    (t_the_hide_button_places_again, CODE, "hiddenFor = hidden; changed = true;", "hiddenFor = hidden;"),
    (t_the_hide_button_places_again, CODE, "ExpandableWorldObjectsUtility.HiddenByRules(t.s) ? 2 : 1", "1"),
)


KERNEL_MUTANTS = (  # (the check that must go red, file, old, new)
    (k_one_stands_for_its_neighbours, KERNEL, "ThinFrom = 180.0", "ThinFrom = 100.0"),
    (k_one_stands_for_its_neighbours, PLACES, "part[next] = near[next];", "part[next] = near[next] * (k % 9 == 3 ? 0.2 : 1.0);"),
    (k_seals_apart, KERNEL, "Widest = 0.7", "Widest = 0.05"),
    (k_seals_apart, PLACES, "foreach (double[] t in towns) near[i]", "foreach (double[] t in new double[0][]) near[i]"),
    (k_seals_shrink_and_thin, KERNEL, "Wide(height) / Wide(FullSize)", "1.0"),
    (k_seals_shrink_and_thin, KERNEL, "Widest = 0.7", "Widest = 0.35"),
    (k_seals_shrink_and_thin, KERNEL, "FadeFrom = 820.0", "FadeFrom = 999.0"),
    (k_seals_shrink_and_thin, KERNEL, "LeaveFrom + turn * (LeaveLast - LeaveFrom)", "LeaveFrom"),
    (k_seals_only_go, KERNEL, "Math.Min(height, ThinMost) / 100.0", "height / 100.0"),
    (k_one_join, KERNEL, "return !busy;", "return true;"),
    (k_one_join, KERNEL, "!(held || before >= Join)", "false"),
    (k_one_join, KERNEL, "!(held || before >= Join)", "before < Join"),
    (k_one_join, KERNEL, "held = busy;", "held = false;"),
    (k_one_join, KERNEL, "{ held = false; return false; }", "return false;"),
    (k_one_join, KERNEL, "if (after >= Join)", "if (after >= 425.0)"),
    (k_one_join, KERNEL, "(height - FadeGone) / (Join - FadeGone)", "height - Join"),
)


def verdict(bad, unmeasured):
    """(the words of the result, the exit code). A check that could not look is never a PASS."""
    if bad:
        return "FAIL", 1
    if unmeasured:
        return "UNMEASURED, not a pass or a fail: %s could not look" % ", ".join(unmeasured), 2
    return "PASS", 0


def main():
    f = load()
    try:
        dotnet = winbuild.dotnet_exe()
    except SystemExit as e:
        print("RESULT: UNMEASURED, not a pass or a fail: no dotnet.exe here to run the kernel (%s)" % e)
        return 2
    scratch = os.environ.get("RM_SELFTEST_EXEC_SCRATCH", "").strip() or rm_str("selftest_tmp")
    os.makedirs(scratch, exist_ok=True)
    where = tempfile.mkdtemp(prefix="worldzoom_", dir=scratch)
    atexit.register(shutil.rmtree, where, ignore_errors=True)
    on_kernel = (k_one_stands_for_its_neighbours, k_seals_apart, k_seals_shrink_and_thin, k_seals_only_go, k_one_join)
    checks = (t_every_settlement_is_seen, t_seals_apart_and_inside, t_seals_shrink_and_thin, t_one_height_one_view, t_one_join, t_others_stay, t_signs_beside_the_seals, t_lit_once, t_the_click_finds_the_picture, t_town_or_seal, t_dark_behind_the_hologram, t_own_is_marked,
              t_a_row_is_whole, t_the_shaders_are_whole, t_over_and_under, t_ships_on_and_switches,
              t_the_hide_button_places_again, t_live_zoom_row, t_bench_usage)
    k = run(f, dotnet, where)
    bad = [(c.__name__, w) for c in on_kernel for w in c(k)] + [(c.__name__, w) for c in checks for w in c(f)] + [("t_dll_built_from_source", w) for w in t_dll_built_from_source()]
    def patch(cls, xpath, value):
        return ('<Patch><Operation Class="PatchOperationSequence"><operations><li Class="%s"><xpath>%s</xpath><value>%s</value></li></operations></Operation></Patch>' % (cls, xpath, value),)
    icon = "<factionIconPath>World/JawaFactions/UtinniClan</factionIconPath>"
    clan = patch("PatchOperationReplace", '/Defs/FactionDef[isPlayer="true"]/factionIconPath', icon)
    unmeasured = []
    if verdict([], ["t_kept_coins"])[1] == 0:
        bad.append(("mutants", "a check that could not look reads as a pass"))
    for check, faults in (
            (t_kept_coins, (("the drawings of two peoples changed places", dict(swap={"Hive": "Junkers"})),)),
            (t_the_clan_keeps_the_icon_of_the_game, (("a patch that gives the clan an icon", dict(patches=clan, files=())),
                                                     ("a patch that gives the clan an icon by its defName", dict(patches=patch("PatchOperationReplace", '/Defs/FactionDef[defName="PlayerColony"]/factionIconPath', icon), files=())),
                                                     ("a patch that adds an icon to the player's factions", dict(patches=patch("PatchOperationAdd", '/Defs/FactionDef[isPlayer="true"]', icon), files=())),
                                                     ("the picture of the clan", dict(patches=(), files=(os.path.join(settlement_art()[0], "Textures", "World", "JawaFactions", "UtinniClan.png"),))))),
            (t_one_people_one_sign, (("the icon of another people", dict(swap={"Helix": "Empire"})), ("the seal of another people", dict(seal_swap={"Helix": "Empire"})),
                                     ("a bake that leaves the Deepwater out", dict(from_seal=("Helix",))), ("a bake that makes the icon of the Junkers", dict(from_seal=("Helix", "Deepwater", "Junkers"))),
                                     ("a cut that writes the seal of the Hive", dict(chosen=("Helix", "Deepwater", "Hive")))))):
        said = check()
        if said and said[0].startswith("UNMEASURED"):
            print("%s: %s" % (check.__name__, said[0]))
            unmeasured.append(check.__name__)
            continue
        bad += [(check.__name__, w) for w in said]
        bad += [("mutants", "%s stays green with %s" % (check.__name__, what)) for what, fault in faults if not said and not check(**fault)]
    if not bad:
        for check, name, old, new in KERNEL_MUTANTS:
            if old not in f[name]:
                bad.append(("mutants", "%s: %r is not in the file: update the fault" % (name, old)))
            elif not check(run(dict(f, **{name: f[name].replace(old, new)}), dotnet, where)):
                bad.append(("mutants", "%s stays green with a fault in %s (%r)" % (check.__name__, name, old)))
        for check, name, old, new in MUTANTS:
            if old not in f[name]:
                bad.append(("mutants", "%s: %r is not in the file: update the fault" % (name, old)))
            elif not check(dict(f, **{name: f[name].replace(old, new)})):
                bad.append(("mutants", "%s stays green with a fault in %s (%r)" % (check.__name__, name, old)))
    for n, w in bad:
        print("FAIL %s: %s" % (n, w))
    words, code = verdict(bad, unmeasured)
    print("RESULT: %s (%d checks, %d planted faults)" % (words, len(checks) + len(on_kernel) + 4, len(MUTANTS) + len(KERNEL_MUTANTS)))
    return code


if __name__ == "__main__":
    sys.exit(main())
