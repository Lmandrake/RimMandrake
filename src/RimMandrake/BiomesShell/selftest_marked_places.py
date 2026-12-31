#!/usr/bin/env python3
"""The marked places of the world map, offline. Page: design/specs/2026-12-30-marked-places/boundary.md.

RM_KnownPlacesKernel.cs itself is compiled (dotnet.exe) and run; this file measures its answers with its own arithmetic (it walks along the path in
small steps). The defs of all our mods are read against the called-out tiles of the plan. Faults planted in the kernel, the defs and the game side must
each turn a check red, or the check is blind.

Exit 0 PASS, 1 FAIL, 2 UNMEASURED (no dotnet.exe on this machine).
"""
import csv
import glob
import hashlib
import io
import itertools
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
RM = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(RM))
sys.path.insert(0, os.path.join(RM, "Utils"))
import winbuild  # noqa: E402
from rmpaths import rm_str  # noqa: E402

SRC = os.path.join(HERE, "Source")
DLL = os.path.join(HERE, "Assemblies", "RimMandrake.Biomes.dll")
PLAN = os.path.join(REPO, "design", "specs", "2026-12-30-marks-and-landforms", "called_out_tiles.csv")
BAKE = os.path.join(REPO, "design", "specs", "2026-12-30-marked-places", "method", "bake.py")
METHOD = os.path.dirname(BAKE)
BENCH = os.path.join(HERE, "bench_place_signs.py")
ART = (os.path.join(RM, "TerminalBiomes", "Textures", "World", "RM_Marks"), os.path.join(os.path.dirname(RM), "RimStarWars", "SWBestiary", "Textures", "World", "RSW_Marks"))
ICONS = ["src/%s/RSW_%s.png" % (m, n) for m in ("RimStarWars/SWBestiary/Textures/World/Landmarks", "RimUtinni/AshkarrLandmarkArt/Textures/World/Landmarks/Ashkarr") for n in ("Sarlacc", "DeadSarlacc")]
ICONS.append("src/RimUtinni/AshkarrLandmarkArt/Textures/World/Landmarks/Ashkarr/RUT_Kiln.png")
KERNEL, GAME, STOCK, SIGN, MOD = "RM_KnownPlacesKernel.cs", "RM_KnownPlaces.cs", "RM_PlaceStock.cs", "RM_PlaceSigns.cs", "RM_BiomesMod.cs"
LOOKS, PEAKS = "RM_WorldLooks.cs", "RM_WorldPeaks.cs"
FILES = (KERNEL, GAME, STOCK, SIGN, MOD, LOOKS, PEAKS)
# the plan's kinds and the user's picked option: sarlaccs, giant bones, oases and launch sites show on day one
FAMOUS = {"launch_site", "sarlacc", "dead_sarlacc", "giant_bones", "oasis", "glassed_crater"}
NEVER = {"oasis", "great_cavern", "dead_sarlacc", "old_vent", "glassed_crater"}
AFTER_THE_PLAN = {"glassed_crater"}      # kinds that came after the plan: the crater of the Kiln
FAMILY = {"sarlacc": "Maw", "dead_sarlacc": "Maw", "oasis": "Oasis", "old_vent": "Vent", "great_cavern": "Land", "rich_lode": "Land", "giant_bones": "Land", "glassed_crater": "Land"}
KIND = "RimMandrake.Biomes.RM_MarkKindDef"
# the page's table "When a place is spent": the way each gift of a kind is counted and the share that may be left; a kind that is never spent has none
GIFTS = {"old_vault": [("Goods", 0.2), ("Things", 0.0)], "old_garrison": [("Goods", 0.2)], "fuel_works": [("Goods", 0.2)], "ruins": [("Goods", 0.2)],
         "old_harbor": [("Junk", 0.25)], "junk_field": [("Junk", 0.25)], "launch_site": [("Things", 0.2)], "giant_bones": [("Things", 0.2)],
         "rich_lode": [("Ore", 0.5)], "old_quarry": [("Ore", 0.5)], "uplink": [("Things", 0.0)], "sarlacc": [("Things", 0.0)]}

HARNESS = r'''
using System; using System.Collections.Generic; using System.IO; using System.Globalization; using System.Linq; using RimMandrake.Biomes;
static class P {
  static double D(string s) => double.Parse(s, CultureInfo.InvariantCulture);
  static double[] V(string[] c, int i) => new[] { D(c[i]), D(c[i + 1]), D(c[i + 2]) };
  static Dictionary<string, int> M(string s) => s == "-" ? new Dictionary<string, int>() : s.Split(',').ToDictionary(x => x.Split(':')[0], x => int.Parse(x.Split(':')[1]));
  static void Main(string[] a) {
    foreach (string line in File.ReadAllLines(a[0])) {
      string[] c = line.Split(' ');
      if (c[0] == "path") Console.WriteLine(RM_KnownPlacesKernel.FromPath(V(c, 1), V(c, 4), V(c, 7)).ToString("R", CultureInfo.InvariantCulture));
      if (c[0] == "road") Console.WriteLine(RM_KnownPlacesKernel.RoadTells(c[1] == "1", V(c, 2), c.Length > 5 ? V(c, 5) : null));
      if (c[0] == "state") Console.WriteLine(RM_KnownPlacesKernel.State(c[1] == "1", c[2] == "1", c[3] == "1", c[4] == "1", c[5] == "1"));
      if (c[0] == "stays") Console.WriteLine(RM_KnownPlacesKernel.SpentStays(c[1], c[2] == "-" ? null : c[2], c[3] == "-" ? null : c[3].Split(','), k => k.StartsWith("N")));
      if (c[0] == "gives") Console.WriteLine(RM_KnownPlacesKernel.StillGives(c[1] == "1", c[2] == "1", c[3] == "1", c[4] == "1"));
      if (c[0] == "left") Console.WriteLine(RM_KnownPlacesKernel.Left(M(c[1]), M(c[2]), n => n == "Gold" ? 10.0 : 1.0).ToString("R", CultureInfo.InvariantCulture));
      if (c[0] == "strip") Console.WriteLine(RM_KnownPlacesKernel.Stripped(c[1] == "-" ? new List<double[]>() : c[1].Split(',').Select(x => x.Split(':').Select(D).ToArray()).ToList())?.ToString() ?? "None");
      if (c[0] == "part") Console.WriteLine(string.Join(",", RM_KnownPlacesKernel.Part(c[1].Split('/').Select(x => V(x.Split(','), 0)).ToList(), c[2].Split(','),
          c[3] == "-" ? new List<double[]>() : c[3].Split('/').Select(x => V(x.Split(','), 0)).ToList()).Select(x => x.ToString("R", CultureInfo.InvariantCulture))));
      if (c[0] == "reach") Console.WriteLine(RM_KnownPlacesKernel.Reach(D(c[1]), 100.0, 0.17632698).ToString("R", CultureInfo.InvariantCulture));
      if (c[0] == "shows") Console.WriteLine(RM_KnownPlacesKernel.Shows(D(c[1]), D(c[2]), D(c[3])).ToString("R", CultureInfo.InvariantCulture));
      if (c[0] == "fade") Console.WriteLine(RM_KnownPlacesKernel.Fade(D(c[1]), D(c[2]), D(c[3])).ToString("R", CultureInfo.InvariantCulture));
      if (c[0] == "way") Console.WriteLine(RM_KnownPlacesKernel.GivesWay(D(c[1]), D(c[2])).ToString("R", CultureInfo.InvariantCulture));
      if (c[0] == "spent") Console.WriteLine(RM_KnownPlacesKernel.Spent(c[1].Select(x => x == 'n' ? (bool?)null : x == 'y').ToList()));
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


# ------------------------------------------------------------------------------------------ the kernel, asked and measured
def unit(v):
    n = math.sqrt(sum(x * x for x in v))
    return tuple(x / n for x in v)


def angle(a, b):
    return math.degrees(2 * math.asin(min(1.0, math.dist(a, b) / 2)))


def walked(p, a, b, steps=4000):
    """The nearest that a walk along the arc comes to p: the ship's own Slerp, step by step. Not the arithmetic of the kernel."""
    w = math.radians(angle(a, b))
    if w < 1e-9:
        return angle(p, a)
    best = 999.0
    for i in range(steps + 1):
        t = i / steps
        s = tuple((math.sin((1 - t) * w) * x + math.sin(t * w) * y) / math.sin(w) for x, y in zip(a, b))
        best = min(best, angle(p, s))
    return best


def questions():
    r = random.Random(20261230)

    def near(v, deg):
        return unit(tuple(x + r.gauss(0, math.radians(deg)) for x in v))
    paths = []
    for i in range(60):
        a = unit(tuple(r.gauss(0, 1) for _ in range(3)))
        b = a if i % 12 == 0 else near(a, 25)
        paths.append((near(a if i % 3 else b, 12), a, b))
    sun = (0.0, 0.0, -1.0)
    day, night = unit((0.3, 0.2, -0.9)), unit((0.3, 0.2, 0.9))
    q = ["path " + " ".join("%r" % x for v in p for x in v) for p in paths]
    roads = [(1, day, sun, True), (1, night, sun, False), (0, day, sun, False), (1, night, None, True), (0, night, None, False)]
    q += ["road %d %s" % (by, " ".join("%r" % x for v in (at, s) if v for x in v)) for by, at, s, _ in roads]
    states = list(itertools.product((0, 1), repeat=5))
    q += ["state %d %d %d %d %d" % s for s in states]
    lefts = [("Gold:5,Steel:100", "Gold:2,Steel:40", 60.0), ("Steel:100", "Steel:900", 100.0), ("Steel:100", "Wood:70", 0.0), ("Steel:100", "-", 0.0)]
    q += ["left %s %s" % l[:2] for l in lefts]
    # first count, what is left, the share that may be left; a gift that the map never had says nothing, and a place with no gift at all is not stripped
    strips = [("100:20:.2", True), ("100:21:.2", False), ("3:0:0", True), ("3:1:0", False), ("0:0:.2", None), ("-", None), ("100:10:.2,0:0:0", True),
              ("0:0:.2,1:0:0", True), ("0:0:.2,1:1:0", False), ("100:10:.2,1:1:0", False), ("100:90:.2,1:0:0", False)]
    q += ["strip " + s[0] for s in strips]
    spents = [("y", True), ("f", False), ("n", False), ("yn", True), ("yf", False), ("ny", False), ("yny", True), ("ynf", False)]
    q += ["spent " + s[0] for s in spents]
    # the kind of the saved entry, the kind of the landmark now, the kinds on the tile now (N...: never spent)
    stays = [("J - -", True), ("J J -", True), ("J - Noasis", True), ("J J J,Noasis,Ncave", True), ("J Noasis Noasis", False), ("J Ruins -", False),
             ("J - Ruins", False), ("J J J,Ruins", False)]
    q += ["stays " + s[0] for s in stays]
    gives = list(itertools.product((0, 1), repeat=4))       # a way down, somebody has gone in, it can be hacked, it is hacked
    q += ["gives %d %d %d %d" % g for g in gives]
    q += ["part %s %s %s" % ("/".join(",".join("%r" % x for x in v) for v in at), ",".join(fam), "/".join(",".join("%r" % x for x in v) for v in towns) or "-") for at, fam, towns in GROUNDS]
    q += ["reach %r" % h for h in HEIGHTS] + ["shows %r %r %r" % s for s in SHOWS] + ["way %r %r" % w for w in WAYS] + ["fade %r %r %r" % s for s in FADES]
    return q, paths, roads, states, lefts, strips, spents, stays, gives


def grounds():
    """Three planets of known places (direction, family) with settlements: a carpet of one family as the planet of 2026-12-30 carried it, places all over,
    and one with no settlement."""
    r = random.Random(7)
    ball = lambda n: [unit(tuple(r.gauss(0, 1) for _ in range(3))) for _ in range(n)]
    row = lambda v, east, up: unit((v[0], v[1] + east * TILE, v[2] + up * TILE))
    carpet = [row((1.0, 0.0, 0.0), i, j) for i in range(10) for j in range(10)]
    some = ball(120)
    return [(carpet + ball(40), ["Oasis"] * 100 + [r.choice(("Land", "Maw", "Oasis")) for _ in range(40)], ball(30)),
            (some, [r.choice(("Land", "Maw", "Oasis", "Vent", "OldWorks", "Land_Spent")) for _ in some], ball(96) + [some[5]]),
            (ball(25), ["Land"] * 25, [])]


TILE = math.radians(1.4752)      # from one tile to the next
GROUNDS = grounds()
HEIGHTS = [125, 128, 150, 170, 171, 200, 230, 260, 300, 340, 420, 620, 900, 1100]
SHOWS = [(0.5, 0.0, 0.2), (0.0, 0.0, 1.0), (0.16, 0.16, 1.0), (0.10, 0.16, 1.0), (0.19, 0.16, 1.0), (0.19, 0.16, 0.8), (0.50, 0.16, 0.45), (1e9, 0.16, 0.2), (0.4, 0.16, 0.0)]
FADES = [(-1.0, 0.6, 0.0), (-1.0, 0.4, 0.0), (0.0, 0.6, 0.05), (0.0, 0.6, 9.0), (1.0, 0.4, 0.05), (1.0, 0.4, 9.0), (0.5, 0.6, 0.0),
         (0.0, 0.6, 0.1), (0.0, 0.6, 0.2), (1.0, 0.4, 0.2)]      # (it was, it shows, seconds); the last three: whole or gone in a fifth of a second
WAYS = [(5.0, 0.0), (0.0, 0.1), (0.3, 0.1), (0.8, 0.1), (2.0, 0.1)]
Q, PATHS, ROADS, STATES, LEFTS, STRIPS, SPENTS, STAYS, GIVES = questions()


def run(f, dotnet, where):
    for name, text in (("Kernel.cs", f[KERNEL]), ("Harness.cs", HARNESS), ("Places.csproj", CSPROJ), ("in.txt", "\n".join(Q))):
        with open(os.path.join(where, name), "w") as h:
            h.write(text)
    for cmd in (["build", winbuild.win(os.path.join(where, "Places.csproj")), "-c", "Release", "--nologo", "-v", "quiet"],
                [winbuild.win(os.path.join(where, "bin", "Release", "net8.0", "Places.dll")), winbuild.win(os.path.join(where, "in.txt"))]):
        r = winbuild.run_interop_captured([dotnet] + cmd, cwd=where, capture_output=True, text=True, timeout=600)
        if r.returncode:
            raise RuntimeError("dotnet %s exited %d: %s" % (cmd[0][:5], r.returncode, (r.stdout + r.stderr)[-1500:]))
    rows = r.stdout.replace("\r", "").split()
    out, i = [], 0
    for n in (len(PATHS), len(ROADS), len(STATES), len(LEFTS), len(STRIPS), len(SPENTS), len(STAYS), len(GIVES), len(GROUNDS), len(HEIGHTS), len(SHOWS), len(WAYS), len(FADES)):
        out.append(rows[i:i + n])
        i += n
    if i != len(rows):
        raise RuntimeError("the kernel gave %d answers to %d questions" % (len(rows), i))
    return out


def t_near_the_path(o):
    return ["path %d: the kernel says %.3f degrees, the walk %.3f" % (i, float(s), walked(*p)) for i, (s, p) in enumerate(zip(o[0], PATHS))
            if abs(float(s) - walked(*p)) > 0.02]


def t_known_by_rule(o):
    bad = ["a road %s: %s" % (r, s) for s, r in zip(o[1], ROADS) if s != str(r[3])]
    for s, (every, famous, road, found, spent) in zip(o[2], STATES):
        want = "Spent" if spent else "Known" if every or famous or road or found else "Unknown"
        if s != want:
            bad.append("%s for %s" % (s, (every, famous, road, found, spent)))
    return bad


def t_spent_by_its_gift(o):
    bad = ["left of %s: %s" % (l, s) for s, l in zip(o[3], LEFTS) if abs(float(s) - l[2]) > 1e-6]
    bad += ["stripped %s: %s" % (x, s) for s, x in zip(o[4], STRIPS) if s != str(x[1])]
    return bad + ["spent %s: %s" % (x, s) for s, x in zip(o[5], SPENTS) if s != str(x[1])]


def t_spent_only_where_it_was_stripped(o):
    return ["the spent entry of %s: %s" % (x, s) for s, x in zip(o[6], STAYS) if s != str(x[1])]


def t_a_way_down_gives_until_entered(o):
    bad = []
    for s, (portal, entered, hackable, hacked) in zip(o[7], GIVES):
        want = not entered if portal else not (hackable and hacked)
        if s != str(bool(want)):
            bad.append("still gives is %s for portal=%d entered=%d hackable=%d hacked=%d" % (s, portal, entered, hackable, hacked))
    return bad


def t_few_from_afar(o):
    """The page's rule, measured on the answers: which signs stand at a reach, and how near they are. Not the arithmetic of the kernel."""
    bad = []
    for g, (text, (at, fam, towns)) in enumerate(zip(o[8], GROUNDS)):
        part = [float(x) for x in text.split(",")]
        last = None
        for reach in (0.3, 0.16, 0.08, 0.04, 0.02, 0.005):
            up = [i for i in range(len(at)) if part[i] >= reach]
            if last is not None and not last <= set(up):
                bad.append("planet %d: at the reach %.3f a sign goes that stood higher up" % (g, reach))
            last = set(up)
            for n, i in enumerate(up):
                for j in up[:n]:
                    if math.dist(at[i], at[j]) < reach / (1.0 if fam[i] == fam[j] else 3.3) - 1e-9:
                        bad.append("planet %d: two signs stand %.3f apart at the reach %.3f" % (g, math.dist(at[i], at[j]), reach))
                if any(math.dist(at[i], t) < reach / 2.7 - 1e-9 for t in towns):
                    bad.append("planet %d: a sign stands at a settlement at the reach %.3f" % (g, reach))
            for i in set(range(len(at))) - last:
                if not any(math.dist(at[i], at[j]) < reach / (1.0 if fam[i] == fam[j] else 3.1) for j in up) and not any(math.dist(at[i], t) < reach / 2.5 for t in towns):
                    bad.append("planet %d: at the reach %.3f a sign is left out with none that stands for it" % (g, reach))
        carpet = sum(part[i] >= float(o[9][HEIGHTS.index(620)]) for i in range(100)) if g == 0 else 0
        if carpet > 6:
            bad.append("a carpet of 100 oases shows %d signs on the whole globe" % carpet)
    return sorted(set(bad))[:8]


def t_each_has_its_own_close_by(o):
    reach = dict(zip(HEIGHTS, map(float, o[9])))
    bad = ["at the height %d the reach is %s: a known place can be without its sign" % (h, reach[h]) for h in (125, 128, 150, 170) if reach[h] != 0.0]
    bad += ["the reach falls from the height %d to %d: a sign would go on the way down" % (b, a) for a, b in zip(HEIGHTS, HEIGHTS[1:]) if reach[b] < reach[a]]
    gap = reach[620] * 100 / (620 - 100) / (2 * 0.17632698)      # back to a share of the height of the screen
    if not 0.07 < gap < 0.12:
        bad.append("on the whole globe two signs of one family stand %.3f of the height of the screen apart" % gap)
    want = (1, 1, 0, 0, 1, 0, 1, 1, 0)      # close by all; at its own reach not yet; seen from the side only when it stands farther apart; none at the rim
    bad += ["the sign %s shows %s, not %d" % (s, x, w) for s, x, w in zip(SHOWS, o[10], want) if not abs(float(x) - w) <= 1e-6]
    return bad + ["a sign pushed %s of its widths aside shows %s, not %d" % (s, x, w) for s, x, w in zip(WAYS, o[11], (1, 1, 1, 0, 0)) if not abs(float(x) - w) <= 1e-6]


def t_whole_or_gone(o):
    """At rest a sign is whole or gone: what it shows on the way decides only which of the two, and time brings it there."""
    want = ("1", "0", "between", "1", "between", "0", "0.5", "0.5", "1", "0")      # a sign that was not looked at yet takes its end at once
    return ["the sign %s is drawn at %s, not %s" % (s, x, w) for s, x, w in zip(FADES, o[12], want) if not (0.01 < float(x) < 0.99 if w == "between" else abs(float(x) - float(w)) <= 1e-6)]


def t_signs_ask_the_rules(f):
    s, bad = f[SIGN], []
    for text, why in (("RM_BiomesSettings.placesThin * (float)RM_KnownPlacesKernel.Reach(height, pl.Radius,", "the reach does not follow the height of the camera and the slider"),
                      ("RM_KnownPlacesKernel.Shows(parts[i], lastReach, Vector3.Dot(ground.normalized, (from - ground).normalized))", "a sign does not ask whether it stands here"),
                      ("shows *= RM_KnownPlacesKernel.GivesWay((c - tileAt).magnitude / size, lastReach);", "a sign that a seal pushes far aside stays"),
                      ("bool over = free && shows >= 0.5 && r.Contains(mouse);", "a sign that goes takes the click"),
                      ("faded[i] = RM_KnownPlacesKernel.Fade(faded[i], shows, Time.unscaledDeltaTime);", "a sign stands half faded while the camera rests"),
                      ("if (shows >= 0.5 && inside) { Drawn.Add(r); stand.Add(i); }", "a sign that goes counts as one that stands"),
                      ("if (now == partsFor) return;", "the parts are worked out in each frame"),
                      ('families.Add(p.kind.sign + (s == RM_PlaceState.Spent ? "_Spent" : ""));', "a spent sign stands for a known one of its family, and hides it"),
                      ("RM_KnownPlacesKernel.Part(places.Select(p => p.at).ToList(), families,", "the parts are not worked out by family and state"),
                      ("unchecked { now = ((now * 31 + p.tile.tileId) * 31 + p.kind.order) * 31 + (int)s; }", "a place that is found or stripped does not change the signs"),
                      ("finally { GUI.color = was; }", "the interface keeps the colour of a sign")):
        if text not in s:
            bad.append(why)
    if not re.search(r"taken\.Contains\(p\.tile\.tileId\).*?Vector2 tileAt = c;.*?StepAside\(ref c, size / 2f\)", s, re.S):
        bad.append("a sign on an occupied tile gives way before a seal pushes it")
    if not re.search(r"double cap = 2\.0 \* Math\.Asin\(Math\.Min\(1\.0, lastReach / 2\.0\)\) \* Mathf\.Rad2Deg;.*double near = cap;", s, re.S):
        bad.append("a sign claims to stand for places across the globe")
    m = f[MOD]
    if "public const float DefaultThin = 1f;" not in m or 'Scribe_Values.Look(ref placesThin, "placesThin", DefaultThin);' not in m or m.count("RM_BiomesSettings.placesThin = ") != 2:
        bad.append("the slider of the signs is not saved, drawn and reset with one default")
    words = "".join(f["defs"].values())
    if "<oneMore>" not in words or "<more>This sign stands for {0} " not in words:
        bad.append("the sign that stands for others does not say so")
    return bad


# ------------------------------------------------------------------------------------------ the live proof's own judgement
def t_proof_sees_a_store_that_came_back(f):
    import prove_marked_places_live as proof
    shows = "old vault | | pane | really AncientWarehouse %s | drawn=True"
    bad = ["the proof does not see %s on a stripped tile" % m for m in ("AncientWarehouse", "River,AncientWarehouse", "River,Stockpile")
           if not proof.came_back(shows % m)]
    return bad + ["the proof sees a store on %r" % m for m in ("", "River") if proof.came_back(shows % m)]


def t_proof_is_unmeasured_with_no_target(f):
    import prove_marked_places_live as proof

    class NoTarget(Exception):
        pass
    bad = []
    for goals, takes in (([], ()), ([1, 2], ()), (list(range(50)), (45,))):
        try:
            proof.launch_goal(goals, lambda t: {"wouldLaunch": t in takes}, NoTarget)
            bad.append("the proof takes a target from %d that the ship refuses" % len(goals))
        except NoTarget:
            pass
        except StopIteration:
            bad.append("with %d targets that the ship refuses, the proof dies with no result" % len(goals))
    if proof.launch_goal([1, 2, 3], lambda t: {"wouldLaunch": t > 1}, NoTarget) != 2:
        bad.append("the proof does not take the first target that the ship would launch to")
    return bad


def t_proof_sees_a_find_that_show_all_dropped(f):
    import prove_marked_places_live as proof
    bad = []
    for drops in (True, False):
        saves, game = {"new": {1: "Known", 2: "Unknown"}}, {}

        def load(name, show_all=False):
            game.clear()
            game.update(saves[name])
            if show_all and drops:
                game[1] = "Unknown"      # a switch that loses a find from the loaded game

        def call(tool, saveName):
            saves[saveName] = dict(game)
        keep = dict(saves["new"])
        load("new", show_all=True)
        if (proof.switched_off_again(call, load, lambda: dict(game), "new") == keep) == drops:
            bad.append("the proof does not see a find that the switch lost" if drops else "the proof loses a find by itself")
    return bad


def t_proof_sees_a_sign_that_went(f):
    import prove_place_signs_live as proof
    at = lambda degrees: lambda t: math.cos(math.radians(degrees))
    bad = []
    if proof.went({1: 0, 2: 0}, {2: 0}, lambda t: True, at(0), 260) != [1] or proof.parts_hold([(260, 1)]):
        bad.append("the proof passes a descent on which one sign went")
    if not proof.parts_hold([]):
        bad.append("the proof fails a descent on which no sign went")
    if proof.went({1: 0}, {}, lambda t: True, at(70), 420) != [] or proof.went({1: 0}, {}, lambda t: True, at(60), 420) != [1]:
        bad.append("the proof does not tell a sign that the rim thins out from one that went")
    if proof.afar_ok(proof.WHOLE, {}, {1: 0}, [], 0, 0) or proof.afar_ok(proof.MIDDLE, {}, {1: 0}, [], 0, 0):
        bad.append("the proof passes a picture from afar with no sign, where the slider at 0 shows some")
    if not proof.afar_ok(proof.WHOLE, {1: 0}, {1: 0}, [], 0, 0) or not proof.afar_ok(proof.WHOLE, {}, {}, [], 0, 0):
        bad.append("the proof fails a good picture from afar")
    return bad


# ------------------------------------------------------------------------------------------ the defs against the plan
def defs():
    """All XML of our mods that speaks of a mark: {path: text}."""
    out = {}
    for p in glob.glob(os.path.join(REPO, "src", "*", "*", "Defs", "**", "*.xml"), recursive=True):
        t = read(p)
        if "RimMandrake.Biomes.RM_Mark" in t or "RM_FoundPlacesDef" in t:
            out[os.path.relpath(p, REPO)] = t
    return out


def kinds(f):
    """(kind name -> its node, landmark or mutator name -> kind name)."""
    ks, of = {}, {}
    for t in f["defs"].values():
        root = ET.fromstring(t.encode())
        for k in root.iter(KIND):
            n = k.findtext("defName")
            ks[n] = k
            for tag in ("landmarks", "mutators"):
                for li in k.findall(tag + "/li"):
                    of[(tag, li.text)] = n
        for tag in ("LandmarkDef", "TileMutatorDef"):
            for d in root.iter(tag):
                for li in d.findall("modExtensions/li"):
                    if li.get("Class") == "RimMandrake.Biomes.RM_MarkedAs":
                        of[("landmarks" if tag == "LandmarkDef" else "mutators", d.findtext("defName"))] = li.findtext("kind")
    return ks, of


def snake(n):
    return re.sub(r"(?<!^)(?=[A-Z])", "_", n.split("_Mark_")[1]).lower()


def plan_rows(f):
    return [dict(r, idea=r["idea"].lower().replace(" ", "_")) for r in csv.DictReader(io.StringIO(f["plan"]))]


def t_each_kind_has_a_rule(f):
    ks, of = kinds(f)
    bad = []
    plan = {r["idea"] for r in plan_rows(f)}
    have = {snake(n) for n in ks}
    if have != plan | AFTER_THE_PLAN or len(ks) != 17:
        bad.append("the defs have the kinds %s, the plan %s" % (sorted(have - plan), sorted(plan - have)))
    for n, k in ks.items():
        idea, gifts = snake(n), k.findall("gifts/li")
        if k.findtext("sign") != FAMILY.get(idea, "OldWorks"):
            bad.append("%s has the sign %s" % (n, k.findtext("sign")))
        if not k.findtext("label") or not k.findtext("description"):
            bad.append("%s has no text" % n)
        if (k.findtext("famous") == "true") != (idea in FAMOUS):
            bad.append("%s: famous is %s" % (n, k.findtext("famous")))
        if (k.findtext("neverSpent") == "true") != (idea in NEVER) or bool(gifts) == (idea in NEVER):
            bad.append("%s says neither or both of a gift and never" % n)
        for g in gifts:
            if g.findtext("way") not in ("Goods", "Things", "Junk", "Ore") or not 0 <= float(g.findtext("leftAtMost")) <= 0.5 or (g.findtext("way") == "Things") != bool(g.findall("things/li")):
                bad.append("%s has a gift that cannot be counted" % n)
        counted = sorted((g.findtext("way"), float(g.findtext("leftAtMost"))) for g in gifts)
        if counted != GIFTS.get(idea, []):
            bad.append("%s counts %s, the page's table says %s" % (n, counted, GIFTS.get(idea, [])))
    if len({k.findtext("order") for k in ks.values()}) != len(ks):
        bad.append("two kinds have one order: which sign a tile with both shows is chance")
    # the crater of the Kiln is no plan row: the page gives it one join, its landmark. Its five tiles of the mutator RUT_Kiln are not five places
    joins = sorted(key for key, n in of.items() if snake(n) == "glassed_crater")
    if joins != [("landmarks", "RUT_Landmark_Kiln")]:
        bad.append("the glassed crater is joined by %s, not by its one landmark" % joins)
    for r in plan_rows(f):
        # by its landmark, and by its mutators alone: a tile without the landmark shows the same, and a mutator that no kind owns would show on an unknown tile
        own = [ks[of[("mutators", m)]] for m in re.split(r"[;, ]+", r["mutators"]) if ("mutators", m) in of]
        by_mutator = min(own, key=lambda k: int(k.findtext("order"))).findtext("defName") if own else None
        by_landmark = of.get(("landmarks", r["landmark"]), by_mutator)
        if {snake(n or "x_Mark_none") for n in (by_landmark, by_mutator)} != {r["idea"]}:
            bad.append("tile %s of the plan is %s; its landmark says %s, its mutators %s" % (r["tile"], r["idea"], by_landmark, by_mutator))
    return bad[:12]


# ------------------------------------------------------------------------------------------ the game side, as text
def t_one_reader(f):
    g, bad = f[GAME], []
    if len(re.findall(r"RM_KnownPlacesKernel\.State\(", "".join(f[n] for n in FILES))) != 1:
        bad.append("the state is decided in more than one place, or nowhere")
    if "RM_KnownPlaces.ShownAll(Find.World.landmarks)" not in f[LOOKS]:
        bad.append("the painted pieces do not ask which places are known")
    if "RM_KnownPlaces.ShownLandmark(tile) != null" not in f[PEAKS]:
        bad.append("a hill that is left out tells of an unknown place")
    if "if (s == RM_PlaceState.Unknown) continue;" not in f[SIGN]:
        bad.append("a sign shows an unknown place")
    if "return s == RM_PlaceState.Unknown ? null : p;" not in f[SIGN]:
        bad.append("the text of the tile tells of an unknown place")
    if "f == p.kind.defName" not in g or "RM_KnownPlacesKernel.SpentStays(k, landmarkKind, kinds, x => x.neverSpent)" not in g:
        bad.append("a find or a spent place survives a planet that is painted again")
    return bad


# where the game shows a landmark or a mutator to the player (read in the source of 1.7; the log of the live proof says how many reads each has)
READERS = ("WorldInspectPane:GetLabel", "WorldInspectPane:get_TileInspectString", "WITab_Terrain:ListGeometricDetails", "CellInspectorDrawer:DrawWorldInspector",
           "Dialog_WorldSearch:InitializeSearchSet", "ExpandableLandmarksUtility:get_LandmarksToShow", "WorldDrawLayer_Landmarks:Regenerate",
           "WorldDrawLayer_Terrain:Regenerate", "WorldDrawLayer_Hills:Regenerate")


def t_hidden_from_every_text(f):
    bad = ["%s shows an unknown place" % r for r in READERS if r + '"' not in f[GAME]]
    if "if (swapped == 0) Log.Error(" not in f[GAME]:
        bad.append("a method that reads the planet in a new way is not reported")
    return bad


def t_all_shown(f):
    g, m, bad = f[GAME], f[MOD], []
    if "StateOf(p, false) != RM_PlaceState.Unknown" not in g:
        bad.append("with every place shown, what the clan finds is lost")
    for name, kind, default in (("placesShowAll", "bool", "false"), ("placesSigns", "bool", "true"), ("placesFlightReach", "float", "DefaultFlightReach"), ("placesStandReach", "float", "DefaultStandReach")):
        if "public static %s %s = %s;" % (kind, name, default) not in m or 'Scribe_Values.Look(ref %s, "%s", %s);' % (name, name, default) not in m or m.count("RM_BiomesSettings.%s = " % name) < 1:
            bad.append("%s is not saved, drawn and reset with one default" % name)
    if "DefaultFlightReach = 5f, DefaultStandReach = 3f" not in m:
        bad.append("the distances are not those that the page measured")
    if re.search(r"(found|spent)(\[|\.Add|\.Remove)", re.sub(r"(?s)void Discover\(.*?\n        }|public void Strip\(.*?\n        }", "", g)):
        bad.append("something besides a find and a strip writes the save")
    return bad


def t_counts_what_it_gives(f):
    bad = []
    if "t.def.graphicData.Linked" not in f[STOCK]:                      # 187 pieces of razor wire of the 677 wrecks of one junk field (2026-12-30)
        bad.append("walls, fences and wire count as wrecks")
    for text, why in (("foreach (Thing inside in box.GetDirectlyHeldThings()) if (IsGoods(inside)) Add(inside, inside.stackCount);", "goods in crates do not count"),
                      ("&& !t.def.IsDoor &&", "doors count as wrecks"),
                      ("&& t.Faction == null &&", "what somebody owns counts as a wreck"),
                      ("RM_KnownPlacesKernel.StillGives(portal != null, portal != null && (bool)beenEntered.GetValue(portal), hack != null, hack != null && hack.IsHacked)",
                       "the count of a named thing does not ask the rule of a way down")):
        if text not in f[STOCK]:
            bad.append(why)
    return bad


def signs_shipped(where):
    """{RM_Marks/Oasis: file} of the shipped signs; a slim clone keeps no picture on disk, so there they are read from the commit into `where`."""
    git = lambda *a: subprocess.run(("git", "-C", REPO) + a, capture_output=True, check=True, timeout=120).stdout
    out = {}
    for folder in ART:
        name, at = os.path.basename(folder), folder
        if not (os.path.isdir(folder) and os.listdir(folder)):
            at = os.path.join(where, name)
            os.makedirs(at)
            for path in git("ls-tree", "--name-only", "HEAD", os.path.relpath(folder, REPO).replace(os.sep, "/") + "/").decode().split():
                with open(os.path.join(at, os.path.basename(path)), "wb") as fh:
                    fh.write(git("show", "HEAD:" + path))
        out.update(("World/%s/%s" % (name, n[:-4]), os.path.join(at, n)) for n in os.listdir(at) if n.endswith(".png"))
    return out


def icons_shipped(where):
    """The landmark icons of the living and the dead sarlacc, in pairs; from the commit where the clone keeps no picture on disk."""
    out = []
    for i, rel in enumerate(ICONS):
        p = os.path.join(REPO, rel)
        if not os.path.isfile(p):
            p = os.path.join(where, "icon%d.png" % i)
            with open(p, "wb") as fh:
                fh.write(subprocess.run(("git", "-C", REPO, "show", "HEAD:" + rel), capture_output=True, check=True, timeout=120).stdout)
        out.append(p)
    return list(zip(out[::2], out[1::2]))


def wanted(f):
    """The pictures that the kinds ask for."""
    out = set()
    for k in kinds(f)[0].values():
        p = k.findtext("picture")
        out |= {p} if k.findtext("neverSpent") == "true" else {p, "%s_Spent" % p}
    return out


def t_signs_ship(f):
    want, have = wanted(f), set(f["art"])
    bad = ["no picture of %s" % ", ".join(sorted(map(str, want - have)))] if want - have else []
    if have - want:
        bad.append("pictures that no kind asks for: %s" % ", ".join(sorted(have - want)))
    if len({k.findtext("picture") for k in kinds(f)[0].values()}) != 17:
        bad.append("two kinds have one picture")
    return bad


def looks_painted(path):
    """What a flat icon does not have: many colours, and a soft shadow that falls to the right, away from the light of the map."""
    import numpy as np
    from PIL import Image
    with Image.open(path) as im:
        a = np.asarray(im.convert("RGBA")).astype(float)
    whole, soft = a[..., 3] > 240, (a[..., 3] > 25) & (a[..., 3] < 215) & (a[..., :3].max(-1) < 90)      # grass at the edge of an oasis is no shadow
    tones = len({tuple(c) for c in (a[whole][:, :3] // 16).astype(int)})
    x = np.arange(a.shape[1])[None, :].repeat(a.shape[0], 0)
    bad = [] if tones >= 60 else ["it is flat: %d colours" % tones]
    if soft.sum() < 0.1 * whole.sum() or x[soft].mean() <= x[whole].mean():
        bad.append("no soft shadow falls to the right of it")
    rgb = a[whole][:, :3]
    return bad, a, (rgb.max(1) - rgb.min(1)).mean()


def t_painted_and_not_flat(f):
    try:
        import numpy as np
        from PIL import Image  # noqa: F401
    except ImportError as e:
        return ["UNMEASURED: %s" % e]
    bad, seen, colour = [], {}, {}
    for n in sorted(wanted(f) & set(f["art"])):
        why, seen[n], colour[n] = looks_painted(f["art"][n])
        bad += ["%s: %s" % (n, w) for w in why]
    for n in seen:
        if n.endswith("_Spent") and colour[n] > 0.6 * colour[n[:-6]]:
            bad.append("%s is as bright in colour as the place that is not spent" % n)
    for a, b in itertools.combinations(seen, 2):
        if seen[a].shape != seen[b].shape or np.abs(seen[a] - seen[b]).mean() < 4:
            bad.append("%s and %s cannot be told apart" % (a, b))
    return bad


def outline(path, cell=None):
    """(how much of its own box the thing fills, how red it is). A thing with long arms fills little of its box."""
    import numpy as np
    from PIL import Image
    with Image.open(path) as im:
        a = np.asarray((im.crop(cell) if cell else im).convert("RGBA")).astype(float)
    thing = a[..., 3] > 235
    ys, xs = np.where(thing)
    rgb = a[thing][:, :3].mean(0)
    return thing.sum() / ((ys.max() - ys.min() + 1) * (xs.max() - xs.min() + 1)), rgb[0] / max(rgb[1:].mean(), 1)


def t_a_living_sarlacc_is_not_a_dead_one(f):
    """The user, 2026-12-31: "Dead sarlaac's and live ones look the same on the map. That shouldn't be." The outline differs, not only the colour."""
    try:
        import numpy  # noqa: F401
        import PIL  # noqa: F401
    except ImportError as e:
        return ["UNMEASURED: %s" % e]
    signs = f["art"]
    pairs = [("the sign", signs["World/RSW_Marks/Sarlacc"], signs["World/RSW_Marks/DeadSarlacc"], None), ("the spent sign", signs["World/RSW_Marks/Sarlacc"], signs["World/RSW_Marks/Sarlacc_Spent"], None)]
    pairs += [("icon %d of pair %d" % (k + 1, i + 1), a, b, (512 * (k % 2), 512 * (k // 2), 512 * (k % 2) + 512, 512 * (k // 2) + 512)) for i, (a, b) in enumerate(f["icons"]) for k in range(4)]
    bad = []
    for n, living, dead, cell in pairs:
        (full, red), (full_dead, red_dead) = outline(living, cell), outline(dead, cell)
        if full > 0.75 * full_dead:
            bad.append("%s: the outline of the living sarlacc has no arms (it fills %.2f of its box, the dead one %.2f)" % (n, full, full_dead))
        if red < 1.4 * red_dead:
            bad.append("%s: the dead sarlacc has as much blood as the living one" % n)
    return bad


def t_lies_in_the_land(f):
    """On the ground, under the marks of the game and the names, once for each place, with the numbers of the program that cut the pictures."""
    s, bad = f[SIGN], []
    n = {k: float(v) for k, v in re.findall(r"\b(MidX|MidY|Box|Queue|SizeFar|OnGround) = ([\d.]+)f?\b", s)}
    baked = re.search(r"^N, MIDX, MIDY, BOX = \d+, ([\d.]+), ([\d.]+), ([\d.]+)", f["bake"], re.M)
    if not baked or [n.get("MidX"), n.get("MidY"), n.get("Box")] != [float(x) for x in baked.groups()]:
        bad.append("the game puts the picture elsewhere than bake.py drew it")
    if not 3546 < n.get("Queue", 0) < 3550:      # over the paper of the map, under the marks and names of the game
        bad.append("a sign lies over the marks and the names, or under the land")
    if "Graphics.DrawMesh(p.mesh, pl.Origin, Quaternion.identity, p.mat, WorldCameraManager.WorldLayer);" not in s or "if (!OnTheGround)\n                {\n                    Clear();" not in s:
        bad.append("the interface draws a sign that lies on the ground")
    if "Mathf.Max(far, tile * focal / depth)" not in s or not 0.3 <= n.get("OnGround", 0) <= 1.0:
        bad.append("close by a sign is not as large as its land")
    if "if (lastReach > 0f && (c - planet).magnitude + size * 0.6f > edge) shows = 0.0;" not in s or "edge = focal * pl.Radius / Mathf.Sqrt(" not in s:
        bad.append("a sign hangs over the edge of the planet")
    if "float air = RM_WorldZoom.Ground(height);" not in s or s.count("(float)faded[i] * air") != 2 or "* (float)RM_WorldZoomKernel.Shrink(height)" not in s:
        bad.append("far out the signs do not shrink and fade with the planet: they go in one frame")
    if "RM_KnownPlaces.Marks(" not in f[LOOKS] or "RM_PlaceSigns.Paints(" not in f[LOOKS]:
        bad.append("the landform of the look stands under the sign: the place is there twice")
    if '"DrawStandard"), prefix: new HarmonyMethod(typeof(RM_PlaceSigns), nameof(OwnLandform))' not in s or "!RM_KnownPlaces.Marks(landmark.def) || !Paints(tile);" not in s:
        bad.append("with the look of the game itself its landform stands under the sign: the place is there twice")
    if "return p != null && k.StateOf(p) != RM_PlaceState.Unknown;" not in s:
        bad.append("the look leaves out a landform that no sign replaces")
    if "placesShown = PlacesKey();" not in f[MOD] or "RM_BiomesSettings.placesSigns ? " not in f[MOD]:
        bad.append("the landforms do not come back at once when the signs are switched off")
    return bad


def t_draw_asks_from_where_it_is_run(f):
    """draw.sh with a stand-in for the Codex door: the caller's paths are the caller's, and with no words nothing is asked."""
    bad = []
    with tempfile.TemporaryDirectory() as d:
        method, here, told = os.path.join(d, "method"), os.path.join(d, "here"), os.path.join(d, "told.json")
        door = os.path.join(d, "home", "dev", "MandrakeWorkflows", "skills", "generating-images", "scripts")
        for x in (method, here, door):
            os.makedirs(x)
        shutil.copy(os.path.join(METHOD, "prompts.py"), method)
        with open(os.path.join(method, "draw.sh"), "w", newline="\n") as h:
            h.write(f["draw"])
        with open(os.path.join(door, "codex_image.py"), "w") as h:
            h.write("import json, os, sys\na = sys.argv\nv = lambda k: a[a.index(k) + 1]\n"
                    "json.dump([os.path.abspath(v('--image')), os.path.abspath(v('--out')), v('--prompt')], open(os.environ['TOLD'], 'w'))\n")
        for mode in ("sheet", "spnt"):
            if os.path.exists(told):
                os.remove(told)
            r = subprocess.run(["bash", "../method/draw.sh", mode, "map.png", "out.png"], cwd=here, env=dict(os.environ, HOME=os.path.join(d, "home"), TOLD=told),
                               capture_output=True, text=True, timeout=120)
            got = json.loads(read(told)) if os.path.exists(told) else None
            if mode == "spnt":
                if got or not r.returncode:
                    bad.append("draw.sh asks for a picture when prompts.py has given no words")
            elif r.returncode or not got or not got[2].strip():
                bad.append("draw.sh does not ask for the sheet: %s" % r.stderr[-300:])
            elif [os.path.realpath(x) for x in got[:2]] != [os.path.realpath(os.path.join(here, x)) for x in ("map.png", "out.png")]:
                bad.append("draw.sh takes the caller's paths from another folder: %s" % got[:2])
    return bad


def t_bench_offers_what_it_reads(f):
    """Each option of the usage text exists, and each option that exists is read."""
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "bench_place_signs.py")
        with open(p, "w", encoding="utf-8") as h:
            h.write(f["bench"])
        r = subprocess.run([sys.executable, p, "--help"], env=dict(os.environ, PYTHONPATH=HERE, COLUMNS="200"), capture_output=True, text=True, encoding="utf-8", timeout=120)
    if r.returncode:
        return ["the bench gives no help: %s" % r.stderr[-300:]]
    have = set(re.findall(r"^  (?:-h, )?--(\w+)", r.stdout, re.M)) - {"help"}
    usage = "\n".join(l for l in f["bench"].split('"""')[1].splitlines() if "bench_place_signs.py" in l)
    bad = ["the usage text offers --%s, which the bench does not take" % x for x in sorted(set(re.findall(r"--(\w+)", usage)) - have)]
    return bad + ["the bench takes --%s and never reads it" % x for x in sorted(have) if not re.search(r"\bo\.%s\b" % x, f["bench"])]


STAMP_TEST = os.path.join(os.path.dirname(winbuild.__file__), "maptable", "selftest_stamp.py")


def t_prompts_name_any_number_of_kinds(f):
    """`again:<kinds>` paints any of the kinds again on one sheet, as few or as many as are named."""
    words = {"__name__": "prompts_under_check"}
    exec(compile(f["prompts"], "prompts.py", "exec"), words)
    kinds = words["KINDS"]
    try:
        text = words["again"](list(kinds))
    except IndexError:
        return ["prompts.py again: gives no words when all %d kinds are named" % len(kinds)]
    cells = re.findall(r"^Top row, (\w+) picture: ", text, re.M)
    return [] if len(set(cells)) == len(kinds) and all(t in text for t in kinds.values()) else ["prompts.py again: does not give each of %d kinds its own place in the row" % len(kinds)]


def t_only_the_plan_stands(_):
    """The stamp has its own test, with its planted cases, beside its code; this door runs it with the promise of the page."""
    r = subprocess.run([sys.executable, STAMP_TEST], capture_output=True, text=True, encoding="utf-8")
    return [] if r.returncode == 0 and "RESULT: PASS" in r.stdout else [(r.stdout + r.stderr).strip()[-600:]]


def t_dll_built_from_source():
    rows = [l.split() for l in read(DLL + ".srchash").splitlines() if l.strip()]
    with open(DLL, "rb") as fh:
        if [r[2] for r in rows if r[:2] == ["#", "dll:"]] != [hashlib.sha256(fh.read()).hexdigest()]:
            return ["the committed DLL is not the one its .srchash stamped"]
    have = {os.path.basename(r[1]): r[0] for r in rows if r[0] != "#"}
    bad = []
    for n in FILES:
        with open(os.path.join(SRC, n), "rb") as fh:
            if have.get(n) != hashlib.sha256(fh.read()).hexdigest():
                bad.append("the DLL was not built from this %s: run winbuild.py" % n)
    return bad


KERNEL_MUTANTS = (
    (t_whole_or_gone, "double to = shows >= 0.5 ? 1.0 : 0.0;", "double to = shows;"),
    (t_whole_or_gone, "was < 0.0 ? to : ", ""),  # (the check that must go red, old, new)
    (t_whole_or_gone, "FadeSeconds = 0.2", "FadeSeconds = 4.0"),
    (t_near_the_path, "Dot(Cross(n, a), place) > 0 && ", ""),
    (t_near_the_path, "return beside ?", "return true ?"),
    (t_near_the_path, "if (l < 1e-9) return ends;", "if (l < 1e-9) return 0;"),
    (t_known_by_rule, "Dot(place, sun) > 0.0", "Dot(place, sun) < 0.0"),
    (t_known_by_rule, "sun == null || ", "sun != null && "),
    (t_known_by_rule, "spent ? RM_PlaceState.Spent : showAll", "spent && !showAll ? RM_PlaceState.Spent : showAll"),
    (t_known_by_rule, " || roadTells", ""),
    (t_spent_by_its_gift, "Math.Min(kv.Value, n)", "n"),
    (t_spent_by_its_gift, " * worth(kv.Key)", ""),
    (t_spent_by_its_gift, "g[1] > g[0] * g[2] + 1e-9", "g[1] >= g[0] * g[2]"),
    (t_spent_by_its_gift, "if (g[0] <= 0.0) continue;", ""),
    (t_spent_by_its_gift, "|| kinds[0] == null", ""),
    (t_spent_by_its_gift, "if (k == false) return false", "if (k == true) return true"),
    (t_spent_only_where_it_was_stripped, "if (landmarkKind != null && !landmarkKind.Equals(was)) return false;", ""),
    (t_spent_only_where_it_was_stripped, "!k.Equals(was) && !neverSpent(k)", "false"),
    (t_few_from_afar, "near[i] > near[next]", "near[i] < near[next]"),
    (t_few_from_afar, "family[i] == family[next] ? 1.0 : OtherFamily", "1.0"),
    (t_few_from_afar, "OtherFamily = 3.2, Town = 2.6", "OtherFamily = 6.0, Town = 2.6"),
    (t_few_from_afar, "Chord(at[i], t) * Town", "Chord(at[i], t) * 9.0"),
    (t_few_from_afar, "part[next] = near[next];", "part[next] = 1.0;"),
    (t_each_has_its_own_close_by, "CloseUp = 170.0", "CloseUp = 100.0"),
    (t_each_has_its_own_close_by, "FarGap = 0.088", "FarGap = 0.03"),
    (t_each_has_its_own_close_by, "reach <= 0.0 ? 1.0 : facing", "facing"),
    (t_each_has_its_own_close_by, "part * facing / reach", "part / reach"),
    (t_each_has_its_own_close_by, "reach <= 0.0 ? 1.0 : 1.0 - Smooth", "1.0 - Smooth"),
    (t_a_way_down_gives_until_entered, "portal ? !entered : !hackable || !hacked", "hackable ? !hacked : !portal || !entered"),
)
K = "src/RimMandrake/TerminalBiomes/Defs/MarkedPlaces/RM_MarkedPlaces.xml"
BEAST = "src/RimStarWars/SWBestiary/Defs/DonorPackPort/RSW_SarlaccMarks.xml"
KILN = "src/RimUtinni/UtinniPatches/Defs/LandmarkDefs/RUT_Kiln.xml"
VENTS = "src/RimMandrake/EnvironmentalHazards/Defs/RetiredMutatorPorts/RM_RetiredMutatorPorts_Shared.xml"
DEF_MUTANTS = (
    (K, "<order>10</order><famous>true</famous>", "<order>10</order>"),
    (K, "<order>35</order>", "<order>60</order>"),      # each vent of the plan stands in a ruin
    (K, "<mutators><li>AncientUplink</li></mutators>", ""),
    (K, "<leftAtMost>0.5</leftAtMost>", "<leftAtMost>1</leftAtMost>"),
    (K, "<way>Goods</way><leftAtMost>0.2</leftAtMost>", "<way>Goods</way><leftAtMost>0.5</leftAtMost>"),      # the old vault
    (BEAST, "<order>11</order>", "<order>12</order>"),
    (VENTS, "RimMandrake.Biomes.RM_MarkedAs", "RimMandrake.Biomes.RM_MarkedOff"),
    (KILN, "RimMandrake.Biomes.RM_MarkedAs", "RimMandrake.Biomes.RM_MarkedOff"),      # the crater has no sign
    (K, "<order>5</order>", "<order>5</order><mutators><li>RUT_Kiln</li></mutators>"),      # five signs for one crater
)
GAME_MUTANTS = (
    (t_prompts_name_any_number_of_kinds, "prompts", ', "fifth", "sixth"', ""),
    (t_signs_ask_the_rules, SIGN, "RM_BiomesSettings.placesThin * ", ""),
    (t_signs_ask_the_rules, SIGN, "over = free && shows >= 0.5 && ", "over = free && "),
    (t_signs_ask_the_rules, SIGN, "faded[i] = RM_KnownPlacesKernel.Fade(faded[i], shows, Time.unscaledDeltaTime);", "faded[i] = shows;"),
    (t_signs_ask_the_rules, SIGN, "* 31 + (int)s; }", "; }"),
    (t_signs_ask_the_rules, SIGN, 'p.kind.sign + (s == RM_PlaceState.Spent ? "_Spent" : "")', "p.kind.sign"),
    (t_draw_asks_from_where_it_is_run, "draw", "#!/bin/bash\n", '#!/bin/bash\ncd "$(dirname "$0")"\n'),
    (t_draw_asks_from_where_it_is_run, "draw", " || exit 1", ""),
    (t_bench_offers_what_it_reads, "bench", "[--spent]", "[--spent] [--small PIXELS]"),
    (t_bench_offers_what_it_reads, "bench", "o = a.parse_args()", 'a.add_argument("--tile", type=int); o = a.parse_args()'),
    (t_signs_ask_the_rules, SIGN, "Vector2 tileAt = c;", ""),
    (t_signs_ask_the_rules, SIGN, "double near = cap;", "double near = double.MaxValue;"),
    (t_signs_ask_the_rules, MOD, "DefaultThin = 1f", "DefaultThin = 0f"),
    (t_counts_what_it_gives, STOCK, "t.def.graphicData.Linked", "t.def.IsWall"),
    (t_one_reader, LOOKS, "RM_KnownPlaces.ShownAll(Find.World.landmarks)", "Find.World.landmarks.landmarks"),
    (t_one_reader, PEAKS, "RM_KnownPlaces.ShownLandmark(tile) != null", "tile.Landmark != null"),
    (t_one_reader, SIGN, "if (s == RM_PlaceState.Unknown) continue;", ""),
    (t_lies_in_the_land, SIGN, "MidX = 0.40f", "MidX = 0.50f"),
    (t_lies_in_the_land, SIGN, "> edge) shows = 0.0;", "> edge) shows = 1.0;"),
    (t_lies_in_the_land, SIGN, "(float)faded[i] * air, over,", "(float)faded[i], over,"),
    (t_lies_in_the_land, SIGN, "Queue = 3547", "Queue = 3612"),
    (t_lies_in_the_land, SIGN, "if (!OnTheGround)\n                {\n                    Clear();", "{\n                    Clear();"),
    (t_lies_in_the_land, SIGN, "Mathf.Max(far, tile * focal / depth)", "far"),
    (t_lies_in_the_land, SIGN, "return p != null && k.StateOf(p) != RM_PlaceState.Unknown;", "return p != null;"),
    (t_lies_in_the_land, LOOKS, "RM_PlaceSigns.Paints(", "NoSign("),
    (t_lies_in_the_land, SIGN, "|| !Paints(tile);", "|| true;"),
    (t_lies_in_the_land, MOD, "RM_BiomesSettings.placesSigns ? ", "true ? "),
    (t_one_reader, GAME, "f == p.kind.defName", "true"),
    (t_one_reader, GAME, "RM_KnownPlacesKernel.SpentStays(k, landmarkKind, kinds, x => x.neverSpent)", "true"),
    (t_counts_what_it_gives, STOCK, "if (IsGoods(inside)) Add(inside, inside.stackCount);", ";"),
    (t_counts_what_it_gives, STOCK, "&& !t.def.IsDoor ", ""),
    (t_counts_what_it_gives, STOCK, "&& t.Faction == null ", ""),
    (t_counts_what_it_gives, STOCK, "portal != null && (bool)beenEntered.GetValue(portal)", "false"),
    (t_hidden_from_every_text, GAME, "RimWorld.Dialog_WorldSearch:InitializeSearchSet", "RimWorld.Dialog_WorldSearch:Other"),
    (t_hidden_from_every_text, GAME, "if (swapped == 0) Log.Error(", "if (swapped < 0) Log.Error("),
    (t_all_shown, GAME, "StateOf(p, false) != RM_PlaceState.Unknown", "StateOf(p) != RM_PlaceState.Unknown"),
    (t_all_shown, MOD, '"placesShowAll", false', '"placesShowAll", true'),
    (t_all_shown, MOD, "DefaultFlightReach = 5f", "DefaultFlightReach = 15f"),
)


def planted_pictures(art, where):
    """The pictures with one fault each."""
    from PIL import Image, ImageDraw, ImageOps
    vault, spent = "World/RM_Marks/OldVault", "World/RM_Marks/OldVault_Spent"
    flat = Image.new("RGBA", (384, 384))
    ImageDraw.Draw(flat).ellipse((60, 60, 320, 320), fill=(232, 148, 66, 255), outline=(24, 20, 18, 255), width=20)
    with Image.open(art[vault]) as im:
        turned = ImageOps.mirror(im.convert("RGBA"))
    files = {}
    for n, im in (("flat", flat), ("turned", turned)):
        files[n] = os.path.join(where, n + ".png")
        im.save(files[n])
    return (("a picture is gone", {n: p for n, p in art.items() if n != spent}), ("a flat sign of old is left", dict(art, **{"World/RM_Marks/OldWorks": files["flat"]})),
            ("a flat icon", dict(art, **{vault: files["flat"]})), ("a shadow toward the light", dict(art, **{vault: files["turned"]})),
            ("a spent place that looks alive", dict(art, **{spent: art[vault]})), ("two kinds with one picture", dict(art, **{vault: art["World/RM_Marks/Uplink"]})))


def main():
    f = {n: read(os.path.join(SRC, n)) for n in FILES}
    f.update(defs=defs(), plan=read(PLAN))
    try:
        dotnet = winbuild.dotnet_exe()
    except SystemExit as e:
        print("RESULT: UNMEASURED, not a pass or a fail: no dotnet.exe here to run the kernel (%s)" % e)
        return 2
    scratch = os.environ.get("RM_SELFTEST_EXEC_SCRATCH", "").strip() or rm_str("selftest_tmp")
    os.makedirs(scratch, exist_ok=True)
    where = tempfile.mkdtemp(prefix="markedplaces_", dir=scratch)
    f.update(art=signs_shipped(where), icons=icons_shipped(where), bake=read(BAKE), prompts=read(os.path.join(METHOD, "prompts.py")), draw=read(os.path.join(METHOD, "draw.sh")), bench=read(BENCH))
    bad = []
    on_kernel = (t_near_the_path, t_known_by_rule, t_spent_by_its_gift, t_spent_only_where_it_was_stripped, t_a_way_down_gives_until_entered,
                 t_few_from_afar, t_each_has_its_own_close_by, t_whole_or_gone)
    on_text = (t_signs_ask_the_rules, t_each_kind_has_a_rule, t_one_reader, t_hidden_from_every_text, t_all_shown, t_counts_what_it_gives, t_signs_ship, t_painted_and_not_flat, t_a_living_sarlacc_is_not_a_dead_one,
               t_lies_in_the_land, t_only_the_plan_stands, t_prompts_name_any_number_of_kinds, t_draw_asks_from_where_it_is_run, t_bench_offers_what_it_reads,
               t_proof_sees_a_store_that_came_back, t_proof_is_unmeasured_with_no_target, t_proof_sees_a_find_that_show_all_dropped,
               t_proof_sees_a_sign_that_went)
    try:
        o = run(f, dotnet, where)
        bad += [(c.__name__, w) for c in on_kernel for w in c(o)]
        bad += [(c.__name__, w) for c in on_text for w in c(f)]
        bad += [("t_dll_built_from_source", w) for w in t_dll_built_from_source()]
        if not bad:
            def plant(check, holder, name, old, new):
                if old not in holder[name]:
                    bad.append(("mutants", "%s: %r is not in the file: update the fault" % (name, old)))
                    return None
                return dict(holder, **{name: holder[name].replace(old, new, 1)})
            for check, old, new in KERNEL_MUTANTS:
                g = plant(check, f, KERNEL, old, new)
                if g and not check(run(g, dotnet, where)):
                    bad.append(("mutants", "%s stays green with a fault in the kernel (%r)" % (check.__name__, old)))
            for name, old, new in DEF_MUTANTS:
                d = plant(None, f["defs"], name, old, new)
                if d and not t_each_kind_has_a_rule(dict(f, defs=d)):
                    bad.append(("mutants", "t_each_kind_has_a_rule stays green with a fault in %s (%r)" % (name, old)))
            for check, name, old, new in GAME_MUTANTS:
                g = plant(check, f, name, old, new)
                if g and not check(g):
                    bad.append(("mutants", "%s stays green with a fault in %s (%r)" % (check.__name__, name, old)))
            for name, art in planted_pictures(f["art"], where):
                check = t_signs_ship if name in ("a picture is gone", "a flat sign of old is left") else t_painted_and_not_flat
                if not check(dict(f, art=art)):
                    bad.append(("mutants", "%s stays green: %s" % (check.__name__, name)))
            for old, new in (("Sarlacc", "DeadSarlacc"), ("Sarlacc_Spent", "Sarlacc")):
                if not t_a_living_sarlacc_is_not_a_dead_one(dict(f, art=dict(f["art"], **{"World/RSW_Marks/" + old: f["art"]["World/RSW_Marks/" + new]}))):
                    bad.append(("mutants", "t_a_living_sarlacc_is_not_a_dead_one stays green with the %s in the place of the %s" % (new, old)))
            if not t_a_living_sarlacc_is_not_a_dead_one(dict(f, icons=[(b, b) for _, b in f["icons"]])):
                bad.append(("mutants", "t_a_living_sarlacc_is_not_a_dead_one stays green with one icon for both"))
    finally:
        shutil.rmtree(where, ignore_errors=True)
    for n, w in bad:
        print("FAIL %s: %s" % (n, w))
    if any("UNMEASURED" in w for _, w in bad) and all("UNMEASURED" in w for _, w in bad):
        print("RESULT: UNMEASURED")
        return 2
    print("RESULT: %s (%d checks, %d planted faults)" % ("FAIL" if bad else "PASS", len(on_kernel) + len(on_text) + 1, len(KERNEL_MUTANTS) + len(DEF_MUTANTS) + len(GAME_MUTANTS) + 9))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
