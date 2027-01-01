#!/usr/bin/env python3
"""selftest_world_names.py - the names of lands and seas on the world map: the names, their lines, the letters, the rules of the drawing.

    python3 src/RimMandrake/BiomesShell/selftest_world_names.py

The page is design/specs/2026-12-31-world-region-names/boundary.md. The rules of the drawing (RM_WorldNamesKernel.cs) are compiled
here with dotnet and asked directly; the names and their lines are read from the files that the mod ships. Each check is then run
against a planted fault and must go red. Exit 0 PASS, 1 FAIL, 2 UNMEASURED (no dotnet.exe here: not a pass and not a fail).
"""
import contextlib
import csv
import hashlib
import io
import json
import math
import os
import random
import re
import shutil
import struct
import sys
import tempfile
import types
import xml.etree.ElementTree as ET
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
RM = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(RM))
SPEC = os.path.join(REPO, "design", "specs", "2026-12-31-world-region-names")
sys.path[:0] = [os.path.join(RM, "Utils"), SPEC, os.path.join(RM, "Utils", "maptable")]
import winbuild  # noqa: E402
from rmpaths import rm_str  # noqa: E402
import letters as L  # noqa: E402
import build as B  # noqa: E402

SRC = os.path.join(HERE, "Source")
DLL = os.path.join(HERE, "Assemblies", "RimMandrake.Biomes.dll")
NAMES = os.path.join(HERE, "WorldNames")
SHADERS = os.path.join(RM, "TerminalBiomes", "1.7")
PROVE = os.path.join(HERE, "prove_world_names_live.py")
KERNEL, GAME, MOD, LOOK, INK, PROJ = "RM_WorldNamesKernel.cs", "RM_WorldNames.cs", "RM_BiomesMod.cs", "RM_WorldLook.cs", "RM_WorldLookNames.cs", "RM_Biomes.csproj"
ZOOM = "RM_WorldZoomKernel.cs"      # the heights at which every mark of the ground leaves: the names ask it
FILES = (KERNEL, GAME, MOD, LOOK, INK, PROJ, ZOOM)
# The names that the lore or his own word of 2026-12-31 fixed (./lore): each stays on the map under its own name.
LORE = ("The Scald", "Twilight Sea", "Grey Sea", "The Chill", "Cloudthief", "Rust Cathedral", "The Scorch", "The Forge", "Cratercrown", "Dew Horn",
        "Dew Belt", "The Anvil", "Dune Sea", "The Kiln", "Fall Line", "Pyrelands", "Fever Wood", "The Salt", "Nightspill", "Darkreach", "Auroral Umbra",
        "Ammonia Flats", "The Trembling", "The Marches", "Lampless")
# "There should be no Latnern Deeps area of the map" (his word, 2026-12-31): the Deeps are underground, and their openings are marks.
NO_LAND = ("Lantern Deeps", "The Lantern Deeps")
FALLS = ("Fall Line", "RUT_FallLine")       # the land where wrecks fall, and the mark that the mod Fall Line Arrivals reads
PLANET = os.path.join(REPO, "world", "map_table", "planet_real_2026-12-31")
LIST = os.path.join(REPO, "world", "map_table", "names_on_real_planet.jsonl")      # the stamp for that planet, as `maptable replay` runs it
# A name at the start of its line, a mark under it, and the one clear place nine steps along the line (the last question of `clears`):
# ten letters of width 1.0, height 0.01, gap 0, start 0, a line of 0.22 radians, one mark 0.07 along it, reach 0.02.
FAR = ((1.0, 0.0, 0.0), (math.cos(0.11), 0.0, math.sin(0.11)), (math.cos(0.22), 0.0, math.sin(0.22)), [1.0] * 10, 0.01, 0.0, 0.0, 0.22,
       [(math.cos(0.07), 0.0, math.sin(0.07))], 0.02)

# A line of a name with a sign of a marked place on every part of it, and the lines beside it: (marks, how far the lines beside lie, what must come out).
LINE = ((1.0, 0.0, 0.0), (math.cos(0.05), 0.0, math.sin(0.05)), (math.cos(0.10), 0.0, math.sin(0.10)))
ALL_ALONG = [(math.cos(0.01 * k), 0.0, math.sin(0.01 * k), 0.012) for k in range(11)]
NORTH, SOUTH = ([(math.cos(0.01 * k) * math.cos(w), math.sin(w), math.sin(0.01 * k) * math.cos(w), 0.012) for k in range(11)] for w in (0.012, -0.030))
# want: 0 = its own line, 1 = a line beside it, None = no clear line, and it stays on its own where it is hurt least
BESIDES = [(ALL_ALONG[:1], 0.03, 0), (ALL_ALONG, 0.03, 1), (NORTH, 0.03, 1), ([m[:3] + (0.0,) for m in ALL_ALONG] + SOUTH + [(m[0], -m[1], m[2], m[3]) for m in SOUTH], 0.03, None)]

HARNESS = r'''
using System; using System.IO; using System.Globalization; using System.Linq; using RimMandrake.Biomes;
static class P {
  static double D(string s) => double.Parse(s, CultureInfo.InvariantCulture);
  static double[] V(string[] c, int i) => new[] { D(c[i]), D(c[i + 1]), D(c[i + 2]) };
  static string S(params double[] v) => string.Join(",", v.Select(x => x.ToString("R", CultureInfo.InvariantCulture)));
  static void Main(string[] a) {
    foreach (string line in File.ReadAllLines(a[0])) {
      string[] c = line.Split(' ');
      if (c[0] == "bow") { var b = new RM_WorldNamesKernel.Bow(V(c, 1), V(c, 4), V(c, 7)); double[] p = new double[3], al = new double[3], up = new double[3];
        b.At(D(c[10]) * b.Length, p, al, up); Console.WriteLine(S(b.Length, p[0], p[1], p[2], al[0], al[1], al[2], up[0], up[1], up[2], b.Nearest(V(c, 11)))); }
      if (c[0] == "lay") { RM_WorldNamesKernel.Lay(c[1].Split(',').Select(D).ToArray(), D(c[2]), D(c[3]), D(c[4]), D(c[5]), D(c[6]), out double h, out double g, out double s); Console.WriteLine(S(h, g, s)); }
      if (c[0] == "aims") Console.WriteLine(S(RM_WorldNamesKernel.AimCapitals, RM_WorldNamesKernel.AimItalic, RM_WorldNamesKernel.SmallCapital, RM_WorldNamesKernel.Opens));
      if (c[0] == "whole") { var b = new RM_WorldNamesKernel.Bow(V(c, 1), V(c, 4), V(c, 7)); Console.WriteLine(S(RM_WorldNamesKernel.ByLimbOfName(b, c[10].Split(',').Select(D).ToArray(), D(c[11]), D(c[12]), D(c[13]), V(c, 14), D(c[17])))); }
      if (c[0] == "height") Console.WriteLine(S(RM_WorldNamesKernel.ByHeight(D(c[1]))));
      if (c[0] == "tier") Console.WriteLine(S(RM_WorldNamesKernel.ByTier(int.Parse(c[1]), D(c[2]))));
      if (c[0] == "limb") Console.WriteLine(S(RM_WorldNamesKernel.ByLimb(D(c[1]), D(c[2]))));
      if (c[0] == "small") Console.WriteLine(S(RM_WorldNamesKernel.BySmall(D(c[1]))));
      if (c[0] == "mark") Console.WriteLine(S(RM_WorldNamesKernel.ByMark(D(c[1]), D(c[2]))));
      if (c[0] == "reach") Console.WriteLine(S(RM_WorldNamesKernel.Reach(D(c[1]), D(c[2]))));
      if (c[0] == "clear") { var b = new RM_WorldNamesKernel.Bow(V(c, 1), V(c, 4), V(c, 7)); double[][] m = c[15] == "-" ? new double[0][] : c[15].Split(';').Select(x => x.Split(',').Select(D).ToArray()).ToArray();
        double s = RM_WorldNamesKernel.Clear(b, c[10].Split(',').Select(D).ToArray(), D(c[11]), D(c[12]), D(c[13]), D(c[14]), m, m.Length, D(c[16]), out double best); Console.WriteLine(S(s, best)); }
      if (c[0] == "beside") { var b = new RM_WorldNamesKernel.Bow(V(c, 1), V(c, 4), V(c, 7)); var m = c[10].Split(';').Select(x => x.Split(',').Select(D).ToArray()).ToArray();
        double s = RM_WorldNamesKernel.ClearOnAny(new[] { b, b.Beside(D(c[11])), b.Beside(-D(c[11])) }, new double[] { 1, 1, 1, 1 }, 0.01, 0.0, 0.0, m, m.Length, 0.006, out int which, out double at); Console.WriteLine(S(s, which, at)); }
      if (c[0] == "most") Console.WriteLine(S(RM_WorldNamesKernel.MostTall[int.Parse(c[1])]));
    }
  }
}
'''
CSPROJ = '''<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net8.0</TargetFramework><Nullable>disable</Nullable>
  <EnableDefaultCompileItems>false</EnableDefaultCompileItems><ImplicitUsings>disable</ImplicitUsings></PropertyGroup>
  <ItemGroup><Compile Include="Harness.cs" /><Compile Include="Kernel.cs" /><Compile Include="Zoom.cs" /></ItemGroup>
</Project>
'''


def read(p):
    with open(p, encoding="utf-8-sig") as f:
        return f.read()


# ------------------------------------------------------------------------------------------ the questions to the kernel
def unit(v):
    m = math.sqrt(sum(x * x for x in v))
    return tuple(x / m for x in v)


def frame(c):
    """East and north at a place: north = east x place."""
    e = unit((-c[2], 0.0, c[0]))
    return e, (e[1] * c[2] - e[2] * c[1], e[2] * c[0] - e[0] * c[2], e[0] * c[1] - e[1] * c[0])


def questions():
    r = random.Random(20261231)
    bows = []
    for i in range(40):                                # three places some tiles apart, as a name has them, and a place to look from
        c = unit((r.uniform(-1, 1), r.uniform(-0.7, 0.7), r.uniform(-1, 1)))
        e, n = frame(c)
        half, sag, tilt = r.uniform(0.02, 0.45), r.uniform(-0.12, 0.12), r.uniform(-1.2, 1.2)
        d = tuple(math.cos(tilt) * e[k] + math.sin(tilt) * n[k] for k in range(3))
        s = tuple(-math.sin(tilt) * e[k] + math.cos(tilt) * n[k] for k in range(3))
        p0 = unit(tuple(c[k] - half * d[k] for k in range(3)))
        p2 = unit(tuple(c[k] + half * d[k] for k in range(3)))
        p1 = unit(tuple(c[k] + (sag * half if i % 4 else 0.0) * s[k] for k in range(3)))
        q = unit(tuple(c[k] + r.uniform(-0.6, 0.6) * d[k] + r.uniform(-0.2, 0.2) * s[k] for k in range(3)))
        bows.append((p0, p1, p2, r.choice((0.0, 0.5, 1.0, r.random())), q))
    east = []
    for i in range(12):                                # a name that runs due east through a place
        c = unit((r.uniform(-1, 1), r.uniform(-0.6, 0.6), r.uniform(-1, 1)))
        e, n = frame(c)
        east.append((unit(tuple(c[k] - 0.1 * e[k] for k in range(3))), c, unit(tuple(c[k] + 0.1 * e[k] for k in range(3))), 0.5, c))
    lays = []
    for i in range(160):
        w = [r.uniform(0.25, 1.3) for _ in range(r.randint(1, 17))]
        natural, length = r.uniform(0.3, 3.0), r.uniform(1.0, 40.0)
        most = natural * r.choice((0.1, 0.3, 0.5, 0.75, 1.0, 1.0, 3.0))
        lays.append((w, natural, length, most, r.uniform(-10.0, length + 10.0), r.choice((0.16, 0.38))))
    heights = [0.0, 125.0, 500.0, 819.0, 820.0, 865.0, 910.0, 955.0, 999.0, 1000.0, 1100.0, 5000.0]
    tiers = [(t, s) for t in (1, 2, 3) for s in (0.0, 0.005, 0.014, 0.017, 0.019, 0.021, 0.030, 0.034, 0.038, 0.042, 0.06, 0.075, 0.085, 0.095, 0.2)]
    limbs = [(f, h) for h in (0.1, 0.17, 0.5, 0.8) for f in (-1.0, h - 0.01, h, h + 0.10 * (1 - h), h + 0.18 * (1 - h), h + 0.30 * (1 - h), h + 0.40 * (1 - h), 1.0)]
    smalls = [0.0, 6.9, 7.0, 8.5, 10.0, 30.0]
    wholes = []
    for i in range(60):                                # a name on a bow, seen from a place that puts some of its letters near the edge
        p0, p1, p2, _, q = bows[i % len(bows)]
        w = [r.uniform(0.25, 1.3) for _ in range(r.randint(2, 14))]
        bow = L.Bow(p0, p1, p2)
        own = sum(w) + 0.3 * (len(w) - 1)
        h = bow.length / own * r.uniform(0.3, 1.0)
        start = r.uniform(0.0, bow.length - own * h)
        horizon = r.choice((0.12, 0.17, 0.3, 0.5))
        c = bow.at(start + r.uniform(0.0, 1.0) * own * h)[0]      # a place on the name: the eye stands off it by about the edge
        e, n = frame(c)
        tilt, off = r.uniform(0, 2 * math.pi), math.acos(horizon) * r.uniform(0.55, 1.05)
        d = tuple(math.cos(tilt) * e[k] + math.sin(tilt) * n[k] for k in range(3))
        eye = unit(tuple(math.cos(off) * c[k] + math.sin(off) * d[k] for k in range(3)))
        wholes.append((p0, p1, p2, w, h, 0.3 * h, start, eye, horizon))
    clears = []
    for i in range(90):                                # a name on a line with room (or with none), and up to three marks of the map on the line
        p0, p1, p2, _, q = bows[i % len(bows)]
        w = [r.uniform(0.25, 1.3) for _ in range(r.randint(2, 12))]
        bow = L.Bow(p0, p1, p2)
        room = r.choice((0.0, 0.0, 0.6, 2.5))
        own = sum(w) + 0.3 * (len(w) - 1)
        h = bow.length / own / (1.0 + room)
        run = own * h
        start = r.uniform(0.0, bow.length - run)
        marks = []
        for _ in range(r.choice((0, 1, 1, 2, 3))):
            p, _, up = bow.at(r.uniform(0.0, bow.length))
            off = r.uniform(-0.5, 0.5) * h
            marks.append(unit(tuple(p[k] + up[k] * off for k in range(3))))
        clears.append((p0, p1, p2, w, h, 0.3 * h, start, bow.length, marks, h * r.uniform(0.5, 1.2)))
    clears.append(FAR)
    marks = [(a, 2.0) for a in (0.0, 1.3, 1.4, 1.7, 2.0, 2.1, 50.0)]
    return dict(bows=bows, east=east, lays=lays, heights=heights, tiers=tiers, limbs=limbs, smalls=smalls, wholes=wholes, marks=marks, most=[1, 2, 3], aims=[0], clears=clears, reaches=[(1.0, 100.0), (0.0, 50.0), (3.0, 0.0)], besides=BESIDES)


Q = questions()
ORDER = ("bows", "east", "lays", "heights", "tiers", "limbs", "smalls", "marks", "most", "aims", "clears", "reaches", "wholes", "besides")


def lines():
    n = lambda v: repr(float(v))
    v3 = lambda p: " ".join(n(x) for x in p)
    out = []
    for k in ("bows", "east"):
        out += ["bow %s %s %s %s %s" % (v3(p0), v3(p1), v3(p2), n(s), v3(q)) for p0, p1, p2, s, q in Q[k]]
    out += ["lay %s %s %s %s %s %s" % (",".join(n(x) for x in w), n(a), n(b), n(c), n(d), n(e)) for w, a, b, c, d, e in Q["lays"]]
    out += ["height %s" % n(h) for h in Q["heights"]]
    out += ["tier %d %s" % (t, n(s)) for t, s in Q["tiers"]]
    out += ["limb %s %s" % (n(f), n(h)) for f, h in Q["limbs"]]
    out += ["small %s" % n(p) for p in Q["smalls"]]
    out += ["mark %s %s" % (n(a), n(b)) for a, b in Q["marks"]]
    out += ["most %d" % t for t in Q["most"]]
    out += ["aims"]
    out += ["clear %s %s %s %s %s %s %s %s %s %s" % (v3(p0), v3(p1), v3(p2), ",".join(n(x) for x in w), n(h), n(g), n(s), n(ln), ";".join(",".join(n(x) for x in m) for m in ms) or "-", n(rc))
            for p0, p1, p2, w, h, g, s, ln, ms, rc in Q["clears"]]
    out += ["reach %s %s" % (n(h), n(s)) for h, s in Q["reaches"]]
    out += ["whole %s %s %s %s %s %s %s %s %s" % (v3(p0), v3(p1), v3(p2), ",".join(n(x) for x in w), n(h), n(g), n(s), v3(e), n(z)) for p0, p1, p2, w, h, g, s, e, z in Q["wholes"]]
    out += ["beside %s %s %s %s %s" % (v3(LINE[0]), v3(LINE[1]), v3(LINE[2]), ";".join(",".join(n(x) for x in m) for m in ms), n(way)) for ms, way, _ in Q["besides"]]
    return out


def run(f, dotnet, where):
    """{kind of question: [answers, each a list of numbers]} from the kernel as the text f[KERNEL] has it."""
    for name, text in (("Kernel.cs", f[KERNEL]), ("Zoom.cs", f[ZOOM]), ("Harness.cs", HARNESS), ("Names.csproj", CSPROJ), ("in.txt", "\n".join(lines()))):
        with open(os.path.join(where, name), "w") as h:
            h.write(text)
    for cmd in (["build", winbuild.win(os.path.join(where, "Names.csproj")), "-c", "Release", "--nologo", "-v", "quiet"],
                [winbuild.win(os.path.join(where, "bin", "Release", "net8.0", "Names.dll")), winbuild.win(os.path.join(where, "in.txt"))]):
        # danger guarded by the limit: a compiler that hangs holds the publish; a build takes about 10 s here
        r = winbuild.run_interop_captured([dotnet] + cmd, cwd=where, capture_output=True, text=True, timeout=600)
        if r.returncode:
            raise RuntimeError("dotnet %s exited %d: %s" % (cmd[0][:5], r.returncode, (r.stdout + r.stderr)[-1500:]))
    rows = [[float(x) for x in l.split(",")] for l in r.stdout.replace("\r", "").split()]
    out, i = {}, 0
    for k in ORDER:
        out[k] = rows[i:i + len(Q[k])]
        i += len(Q[k])
    if i != len(rows):
        raise RuntimeError("the kernel gave %d answers to %d questions" % (len(rows), i))
    return out


def near(a, b, eps=1e-9):
    return abs(a - b) <= eps * max(1.0, abs(a), abs(b))


# ------------------------------------------------------------------------------------------ the rules of the drawing
def t_bow_runs_through_its_places(o):
    """A name starts on its first place and ends on its third, and the kernel and letters.py set each letter on the same spot."""
    bad = []
    for (p0, p1, p2, s, q), a in zip(Q["bows"], o["bows"]):
        bow = L.Bow(p0, p1, p2)
        place, along, up = bow.at(s * bow.length)
        want = [bow.length] + list(place) + list(along) + list(up) + [bow.nearest(q)]
        if not all(near(x, y, 1e-7) for x, y in zip(a, want)):
            bad.append("a bow of the kernel and of letters.py differ: %s against %s" % (a[:4], want[:4]))
        end = {0.0: p0, 1.0: p2}.get(s)
        if end and max(abs(a[1 + k] - end[k]) for k in range(3)) > 1e-7:
            bad.append("the letters do not %s on the place given for it" % ("start" if s == 0.0 else "end"))
        if abs(sum(a[1 + k] ** 2 for k in range(3)) - 1.0) > 1e-9 or abs(sum(a[1 + k] * a[4 + k] for k in range(3))) > 1e-9:
            bad.append("a letter does not lie flat on the planet")
    return bad[:3]


def t_tops_to_the_north(o):
    """A name that runs east is read from outside the planet with north up: the top of each letter points north."""
    bad = []
    for (p0, c, p2, s, q), a in zip(Q["east"], o["east"]):
        e, n = frame(c)
        if sum(a[4 + k] * e[k] for k in range(3)) < 0.99:
            bad.append("a name through three places from west to east is not written to the east")
        if sum(a[7 + k] * n[k] for k in range(3)) < 0.99:
            bad.append("the letters of a name that runs east stand on their heads (top . north = %.2f)" % sum(a[7 + k] * n[k] for k in range(3)))
    return bad[:2]


def t_laid_as_the_page_says(o):
    """At its own height a name fills its line; it is never taller than allowed; at half its height or less it is set with the gap of
    its kind; it never leaves its line; and the tool that fits the lines sets a name with the same gaps and small capitals as the game."""
    bad = []
    if o["aims"][0] != [B.AIM_CAPITALS, B.AIM_SPREAD["sea"], B.SMALL, L.OPENS]:
        bad.append("build.py and letters.py set a name with %s (capitals, italic, small capital, how far the gaps open) and the kernel with %s" % (
            [B.AIM_CAPITALS, B.AIM_SPREAD["sea"], B.SMALL, L.OPENS], o["aims"][0]))
    if not 0.3 < B.AIM_SPREAD["sea"] * L.OPENS < 0.6 < B.AIM_CAPITALS * L.OPENS < 1.2:
        bad.append("the widest gap is %.2f letter heights in an italic name and %.2f in capitals: italic letters that stand far apart are spelled out, not read" % (
            B.AIM_SPREAD["sea"] * L.OPENS, B.AIM_CAPITALS * L.OPENS))
    for (w, natural, length, most, look, aim), (h, gap, start) in zip(Q["lays"], o["lays"]):
        own, gaps = sum(w), max(1, len(w) - 1)
        full = min(natural, length / own)
        run = own * h + gap * gaps
        want = L.shown(w, natural, length, most, look, aim)
        if not all(near(x, y, 1e-9) for x, y in zip((h, gap, start), want)):
            bad.append("the kernel and letters.py lay a name differently: %s against %s" % ((h, gap, start), want))
        if h > most * (1 + 1e-9) or h > natural * (1 + 1e-9):
            bad.append("a letter is %.3f tall where %.3f is the most" % (h, min(most, natural)))
        if gap < -1e-12:
            bad.append("letters overlap (gap %.4f)" % gap)
        if start < -1e-9 or start + run > length * (1 + 1e-9) + 1e-9:
            bad.append("a name runs off its line: from %.3f for %.3f on a line of %.3f" % (start, run, length))
        if most >= full and (abs(start) > 1e-9 or not near(run, length, 1e-9)):
            bad.append("a name at its own height does not fill its line (%.3f of %.3f)" % (run, length))
        wide = (length - own * full) / gaps / full
        if most <= 0.5 * full and len(w) > 1 and not near(gap / h, max(aim, min(wide, aim * L.OPENS)), 1e-9):
            bad.append("a name drawn at half its height or less has a gap of %.2f letter heights; its own is %.2f and its kind is set with %.2f" % (gap / h, wide, aim))
        mid = start + run / 2
        if abs(mid - max(run / 2, min(length - run / 2, look))) > 1e-9:
            bad.append("a name with room on its line does not stand where the eye is")
    return bad[:4]


def t_gone_from_orbit(o):
    """The names are whole up to camera height 820 and gone at 1000, as the seals of the settlements are; in between they fade."""
    a = dict(zip(Q["heights"], (x[0] for x in o["heights"])))
    bad = []
    if any(a[h] != 1.0 for h in (0.0, 125.0, 500.0, 819.0, 820.0)):
        bad.append("a name is not whole at a camera height of 820 or under")
    if any(a[h] != 0.0 for h in (1000.0, 1100.0, 5000.0)):
        bad.append("a name still shows at a camera height of 1000 or over: %s" % [a[h] for h in (1000.0, 1100.0)])
    mid = [a[h] for h in (820.0, 865.0, 910.0, 955.0, 999.0, 1000.0)]
    if any(x <= y for x, y in zip(mid, mid[1:])) or abs(a[910.0] - 0.5) > 1e-9:
        bad.append("between 820 and 1000 the names do not fade evenly: %s" % mid)
    return bad


def t_small_names_wait(o):
    """A name of the whole globe always shows; a name of the middle and a close name come in when a tile is wide enough on the screen."""
    a = {q: x[0] for q, x in zip(Q["tiers"], o["tiers"])}
    bad = []
    if any(a[(1, s)] != 1.0 for t, s in Q["tiers"] if t == 1 and s <= 0.075):
        bad.append("a name of the whole globe is held back by the width of a tile")
    for t, off, on in ((2, 0.017, 0.021), (3, 0.034, 0.042)):
        if a[(t, off)] != 0.0 or a[(t, 0.005)] != 0.0 or a[(t, on)] != 1.0 or a[(t, 0.06)] != 1.0:
            bad.append("a name of tier %d does not come in between a tile width of %.4f and %.4f of the screen" % (t, off, on))
    if a[(2, 0.014)] != 0.0:
        bad.append("a name of the middle shows with the whole globe in view (a tile 1.4%% of the screen wide): from there only the great names are read")
    if not 0.0 < a[(2, 0.019)] < 1.0 or not 0.0 < a[(3, 0.038)] < 1.0:
        bad.append("a name comes in at one stroke")
    for t in (1, 2):
        if a[(t, 0.075)] != 1.0 or not 0.0 < a[(t, 0.085)] < 1.0 or a[(t, 0.095)] != 0.0 or a[(t, 0.2)] != 0.0:
            bad.append("a name of tier %d does not leave close to the ground, between a tile width of 7.5%% and 9.5%% of the screen: %s" % (
                t, [a[(t, s)] for s in (0.075, 0.085, 0.095, 0.2)]))
    if a[(3, 0.095)] != 1.0 or a[(3, 0.2)] != 1.0:
        bad.append("a close name leaves close to the ground, where it is the one name that is read")
    most = [x[0] for x in o["most"]]
    if not (0.05 > most[0] > most[1] > most[2] > 0.008):
        bad.append("the tallest letters are %s of the height of the screen: a name read from afar is the tallest, and none passes a twentieth" % most)
    return bad


def t_fades_at_the_edge_and_on_marks(o):
    """A name with a letter at the edge of the globe goes whole, a name under 7 points is not drawn, and a letter on a mark of the map
    is not drawn."""
    bad = []
    for (f, h), (x,) in zip(Q["limbs"], o["limbs"]):
        if (f <= h + 0.18 * (1 - h) + 1e-12 and x != 0.0) or (f >= h + 0.40 * (1 - h) - 1e-12 and x != 1.0) or (h + 0.19 * (1 - h) < f < h + 0.39 * (1 - h) and not 0.0 < x < 1.0):
            bad.append("a letter at the cosine %.3f (the edge of the globe at %.3f) has the strength %.3f" % (f, h, x))
    a = dict(zip(Q["smalls"], (x[0] for x in o["smalls"])))
    if a[0.0] != 0.0 or a[6.9] != 0.0 or a[7.0] != 0.0 or not 0.0 < a[8.5] < 1.0 or a[10.0] != 1.0 or a[30.0] != 1.0:
        bad.append("a capital of 7 points or under must not be drawn, one of 10 or over must be whole: %s" % a)
    part = 0
    for (p0, p1, p2, w, h, g, s, e, z), (x,) in zip(Q["wholes"], o["wholes"]):
        bow, at, each = L.Bow(p0, p1, p2), s, []
        for k in w:
            each.append(L.by_limb(sum(i * j for i, j in zip(bow.at(at + k * h / 2.0)[0], e)), z))
            at += k * h + g
        part += min(each) < 0.999 and max(each) > 0.001 and min(each) != max(each)
        if not near(x, min(each), 1e-9) or not near(x, L.by_limb_of_name(bow, w, h, g, s, e, z), 1e-9):
            bad.append("a name whose letters stand at %s near the edge of the globe has the strength %.3f: a name goes whole with its letter nearest to the edge (%.3f)" % (
                ["%.2f" % v for v in each], x, min(each)))
    far = L.clear(L.Bow(*FAR[:3]), *FAR[3:])
    for who, (x, best) in (("the kernel", o["clears"][-1]), ("letters.py", far)):
        if x != 1.0 or not 0.0 <= best <= 0.12 + 1e-12:
            bad.append("%s leaves a name at strength %.3f (begins at %.3f) although its line holds a clear place nine steps from where it began" % (who, x, best))
    moved = weak = 0
    for (p0, p1, p2, w, h, g, s, ln, ms, rc), (x, best) in zip(Q["clears"], o["clears"]):
        bow = L.Bow(p0, p1, p2)
        want = L.clear(bow, w, h, g, s, ln, ms, rc)
        room = ln - (sum(w) * h + g * (len(w) - 1))
        if not near(x, want[0], 1e-9) or not near(best, want[1], 1e-9):
            bad.append("the kernel and letters.py move a name off the marks differently: %s against %s" % ((x, best), want))
        if not ms and (x != 1.0 or best != s):
            bad.append("a name with no mark near it is moved or weakened: %s" % ((x, best),))
        if best != s and not -1e-12 <= best <= room + 1e-12:
            bad.append("a name is moved off its line to get clear of a mark (begins at %.4f, room %.4f)" % (best, room))
        if not near(x, L.free(bow, w, h, g, best, ms, rc), 1e-9):
            bad.append("a name has the strength %.3f; its letter nearest to a mark has %.3f: a name is read whole or not at all" % (x, L.free(bow, w, h, g, best, ms, rc)))
        if ms and x < L.free(bow, w, h, g, s, ms, rc) - 1e-12:
            bad.append("a name is moved to a place where a mark hurts it more")
        moved += ms != [] and x == 1.0 and best != s
        weak += x < 1.0
    if moved < 5 or weak < 5:
        bad.append("of the %d names asked, %d get clear of a mark by moving and %d stay hurt: the question does not ask the rule" % (len(Q["clears"]), moved, weak))
    if [x[0] for x in o["reaches"]] != [0.6 * 1.0 + 0.020 * 100.0, 0.020 * 50.0, 0.6 * 3.0]:
        bad.append("a name keeps %s clear of a mark; it is six tenths of a letter and the seal of a settlement, a fiftieth of the height of the screen" % [x[0] for x in o["reaches"]])
    if part < 8:
        bad.append("only %d of the %d names asked lie partly over the edge: the question does not ask the rule" % (part, len(Q["wholes"])))
    m = {q[0]: x[0] for q, x in zip(Q["marks"], o["marks"])}
    if m[0.0] != 0.0 or m[1.3] != 0.0 or m[1.4] != 0.0 or not 0.0 < m[1.7] < 1.0 or m[2.0] != 1.0 or m[2.1] != 1.0 or m[50.0] != 1.0:
        bad.append("a letter under a mark (at seven tenths of the reach or nearer) must go and one that stands clear of it (at the reach) must be whole: %s" % m)
    return bad[:3]


def t_steps_beside_a_sign(o):
    """A name keeps its own line while that has a clear place; with a sign on every part of it, it takes a line beside it that is clear of the
    whole width of the sign; with no clear line it is weak as a whole."""
    bad = []
    for (ms, way, want), (x, which, at) in zip(Q["besides"], o["besides"]):
        if want is None:
            if x >= 1.0 or which != 0:
                bad.append("a name with a sign on all of its lines is drawn whole, or leaves the line where it is hurt least (strength %.3f, line %d)" % (x, which))
        elif x != 1.0 or (which > 0) != (want > 0):
            bad.append("%d signs on the line, the lines beside it %.3f off: strength %.3f on line %d" % (len(ms), way, x, which))
    return bad


# ------------------------------------------------------------------------------------------ the names and their lines
def names_of(text):
    return [dict(n.attrib, line=[tuple(float(x) for x in p.split(",")) for p in n.get("line").split()]) for n in ET.fromstring(text).findall("name")]


def letters_of(text):
    root = ET.fromstring(text)
    return {f.get("name"): {chr(int(l.get("c")[2:], 16)): l.attrib for l in f.findall("l")} for f in root.findall("face")}, root.attrib


def t_the_names_are_the_plan(f):
    """The mod ships each name of regions.csv, with its kind and tier, and no other; each has one line of why; the lore's names stay."""
    rows = [r for r in csv.DictReader(f["regions"].splitlines()) if r["kind"]]
    plan = {r["name"]: r for r in rows}
    have = {n["text"]: n for n in names_of(f["names"])}
    bad = ["%s is in regions.csv and the mod does not ship it" % n for n in plan if n not in have]
    bad += ["the mod ships %s and regions.csv does not hold it" % n for n in have if n not in plan]
    bad += ["%s: the mod ships kind %s tier %s, regions.csv says %s %s" % (n, have[n]["kind"], have[n]["tier"], plan[n]["kind"], plan[n]["tier"])
            for n in plan if n in have and (have[n]["kind"], have[n]["tier"]) != (plan[n]["kind"], plan[n]["tier"])]
    bad += ["%s has no line of why" % r["name"] for r in rows if len(r["why"].strip()) < 12]
    bad += ["the lore fixed the name %s and the map does not carry it" % n for n in LORE if n not in have]
    bad += ["%s is a land of the map: it lies underground and is no land of the surface" % n for n in NO_LAND if n in have]
    if len(have) != len(names_of(f["names"])):
        bad.append("a name stands twice")
    return bad[:6]


def t_each_name_lies_on_its_land(f):
    """The middle of each name stands on a tile that carries this name, and its first and last letter on such a tile or on one beside it;
    and a name on dark ground (far from the point under the sun; water sooner than land) takes light ink."""
    geom, region, beside = f["planet"]
    bad = []
    ground = B.read_ground()
    if len(ground) < 40:
        bad.append("ground.csv has the brightness of the ground beside %d names: read it in the game with ground.py" % len(ground))
    for n in names_of(f["names"]):
        for k, (x, y, z) in enumerate(n["line"]):
            v = (-z, y, x)                                          # the game's frame back to the frame of the dump (build.game)
            t = nearest(geom, v)
            if region.get(t) != n["text"] and (k == 1 or all(region.get(b) != n["text"] for b in beside(t))):
                bad.append("the %s of %s lies on tile %d of %s" % (("start", "middle", "end")[k], n["text"], t, region.get(t) or "no name"))
        arc = math.degrees(math.acos(max(-1.0, min(1.0, -n["line"][1][2]))))      # of the middle of the name from the point under the sun
        ink = "light" if n["kind"] in ("wood", "range", "summit", "dark") or arc > B.NIGHT_FROM_OF.get(n["kind"], B.NIGHT_FROM) else "dark"
        if n["text"] in ground:                                      # the painted ground was read in the game: the ink follows the painting
            ink = "light" if ground[n["text"]] < 0.46 else "dark"
        if n["ink"] != ink:
            bad.append("%s stands %.0f degrees from the point under the sun in %s ink: there its ground is %s, and the name cannot be read on it" % (
                n["text"], arc, n["ink"], "dark (a wood, a range and the dark lands are painted dark in any light)" if ink == "light" else "in the light"))
    if not 60.0 <= B.NIGHT_FROM_OF["sea"] < B.NIGHT_FROM <= 90.0:
        bad.append("build.py takes the ground for dark from %s degrees and water from %s: water in the long dusk is painted deep blue before the land goes dark" % (
            B.NIGHT_FROM, B.NIGHT_FROM_OF["sea"]))
    return bad[:5]


def t_no_name_lies_on_the_great_mount(f):
    """No line of a name crosses the tiles under the pale mount of the city: letters cannot be read on it."""
    geom = f["planet"][0]
    mount = B.mount_tiles(B.Land(f["dump"]))
    bad = [] if 1216 in mount else ["the mount is not found at tile 1216, where the game draws it on this planet"]
    for n in names_of(f["names"]):
        for (a, b) in zip(n["line"], n["line"][1:]):
            for k in range(21):
                x, y, z = unit([p + (q - p) * k / 20.0 for p, q in zip(a, b)])
                if nearest(geom, (-z, y, x)) in mount:
                    bad.append("%s runs over the great mount" % n["text"])
                    break
    return bad


_grid = {}


def nearest(geom, v):
    """The tile whose middle is nearest to a direction."""
    if "cells" not in _grid:
        cells = {}
        for t, c in geom.items():
            cells.setdefault(tuple(int(math.floor(x * 12)) for x in c), []).append(t)
        _grid["cells"] = cells
    key = tuple(int(math.floor(x * 12)) for x in v)
    best, bd = None, -2.0
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            for k in (-1, 0, 1):
                for t in _grid["cells"].get((key[0] + i, key[1] + j, key[2] + k), ()):
                    c = geom[t]
                    d = c[0] * v[0] + c[1] * v[1] + c[2] * v[2]
                    if d > bd:
                        best, bd = t, d
    return best


# The limits of the page (boundary.md, letters-fit-their-land), written here and not read from build.py, the tool that writes names.xml.
TALLEST = {1: 2.0, 2: 1.4, 3: 0.8}       # a capital of a tier, in tile widths
WIDEST_GAP, WIDEST_SEA_GAP = 1.0, 0.25   # in letter heights, at a name's own height


def t_letters_fit_their_land(f):
    """A capital is never taller than its tier allows, a name at its own height has room for all its letters on its line, and the
    line of a sea is no longer than its italic letters can fill without standing far apart."""
    faces, _ = letters_of(f["letters"])
    arc = f["tile_arc"]
    bad = []
    for n in names_of(f["names"]):
        tier, h = int(n["tier"]), float(n["height"])
        if h > 2.0 + 1e-9:
            bad.append("%s has capitals %.2f tiles tall: over two tiles a name is in the way (his words: far too large and rather in the way)" % (n["text"], h))
        if h > TALLEST[tier] + 1e-9:
            bad.append("%s is %.2f tiles tall; tier %d allows %.2f" % (n["text"], h, tier, TALLEST[tier]))
        own = sum(float(faces[face][c]["w"]) * size for face, c, size in B.marks_of(n["text"], n["kind"]))
        length = L.Bow(*n["line"]).length / arc
        if own * h > length * 1.06:                                  # the line is fitted on a flat picture of the land: a few hundredths differ
            bad.append("%s needs %.1f tiles for its letters and its line is %.1f" % (n["text"], own * h, length))
        gaps = max(1, len(n["text"]) - 1)
        most = WIDEST_SEA_GAP if n["kind"] == "sea" else WIDEST_GAP        # capitals a letter height apart are the widest that reads as one word
        if (length - own * h) / gaps / h > most + 0.08:              # the same few hundredths of the line, in the gaps
            bad.append("%s stands with gaps of %.2f letter heights at its own height; a name of its kind opens to %.2f at most: letters far apart are spelled out, not read" % (
                n["text"], (length - own * h) / gaps / h, most))
    return bad[:5]


def t_every_letter_is_on_the_sheet(f):
    """Each letter of each name has a picture on the sheet in the face of its kind, inside the sheet, and the sheet is one the game reads."""
    faces, head = letters_of(f["letters"])
    bad = []
    for n in names_of(f["names"]):
        for face, c, _ in B.marks_of(n["text"], n["kind"]):
            l = faces.get(face, {}).get(c)
            if l is None or (c != " " and "uv" not in l):
                bad.append("%s: the sheet has no picture of '%s' in %s" % (n["text"], c, face))
    if "new Vector4(uv.x, 1f - uv.y, uv.z, 1f - uv.w)" not in f[GAME]:
        bad.append("RM_WorldNames.cs does not turn the sheet over: the game puts the top row of a DDS at v = 1, and each letter shows a piece of "
                   "another row, upside down (seen in the game, 2026-12-31)")
    dds = f["dds"]
    magic, size, _, high, wide, _, _, mips = struct.unpack_from("<4sIIIIIII", dds, 0)
    fmt = struct.unpack_from("<IIIIIIII", dds, 76)
    want = sum(max(1, wide >> i) * max(1, high >> i) * 4 for i in range(mips))
    if magic != b"DDS " or size != 124 or fmt[0] != 32 or fmt[3] != 32 or fmt[4:8] != (0xFF0000, 0xFF00, 0xFF, 0xFF000000):
        bad.append("letters.dds is not an uncompressed 32-bit picture in the order that the game reads (ModDdsLoader: B, G, R, A)")
    elif (wide, high) != (int(head["size"]),) * 2 or mips != wide.bit_length() or len(dds) != 128 + want:
        bad.append("letters.dds is %dx%d with %d sizes and %d bytes; letters.xml says %s, which needs %d sizes and %d bytes" % (
            wide, high, mips, len(dds), head["size"], wide.bit_length(), 128 + want))
    else:
        for face, ls in faces.items():
            for c, l in ls.items():
                if "uv" not in l:
                    continue
                u0, v0, u1, v1 = (float(x) for x in l["uv"].split(","))
                if not (0 <= u0 < u1 <= 1 and 0 <= v0 < v1 <= 1):
                    bad.append("'%s' of %s lies off the sheet" % (c, face))
                    continue
                x0, x1, y0, y1 = int(u0 * wide), int(u1 * wide), int(v0 * high), int(v1 * high)
                peak = max(dds[128 + (y * wide + x) * 4 + 3] for y in range(y0, y1, 3) for x in range(x0, x1, 2))
                edge = max(dds[128 + (y * wide + x) * 4 + 3] for y in (y0, y1 - 1) for x in range(x0, x1))
                if peak < 250 or edge > 8:
                    bad.append("the cell of '%s' in %s holds no whole letter (most %d) or its glow is cut at the edge (%d)" % (c, face, peak, edge))
    return bad[:5]


def t_stamp_gives_each_tile_its_name(f):
    """The stamp takes every old name off the planet, gives each tile the name of region_tiles.csv, puts the mark of the Fall Line on its
    tiles and on no other, and changes nothing else of a tile."""
    import stamp_names as S
    p, labels, region = f["dump"], f["labels"], f["region_names"]
    try:
        tiles, pairs = S.edit_of(p, region, labels, f.get("stamp_marks", S.MARK_OF))
    except ValueError as e:
        return ["the stamp refuses: %s" % e]
    new = {a["uniqueID"]: a["name"] for b, a in pairs if b is None}
    gone = {b["uniqueID"] for b, a in pairs if a is None}
    bad = []
    if gone != set(p.regions) or any(b is not None and a is not None for b, a in pairs):
        bad.append("the stamp leaves %d old names on the planet" % len(set(p.regions) - gone))
    if sorted(new.values()) != sorted(l["name"] for l in labels) or len(new) != len(labels):
        bad.append("the stamp does not bring each name once")
    if set(tiles) != set(p.tiles):
        bad.append("the stamp passes %d tiles by" % len(set(p.tiles) - set(tiles)))
    wrong = [t for t, (b, a) in tiles.items() if new.get(a.region) != region.get(t)]
    if wrong:
        bad.append("%d tiles get another name than region_tiles.csv gives (tile %d first)" % (len(wrong), wrong[0]))
    for t, (b, a) in tiles.items():
        c, d = a.copy(), b.copy()
        c.region = b.region
        for s in (c, d):
            s.mutators = [m for m in s.mutators if m != FALLS[1]]
        if c != d or b != p.tiles[t]:
            bad.append("the stamp changes more of tile %d than its name and the mark of the Fall Line" % t)
            break
    fall = {t for t, n in region.items() if n == FALLS[0]}
    if {t for t, (b, a) in tiles.items() if FALLS[1] in a.mutators} != fall:
        bad.append("the mark %s does not stand on the tiles of the %s and on no other" % (FALLS[1], FALLS[0]))
    for b, a in pairs:
        if b is None and region.get(a["center_tile"]) != a["name"]:
            bad.append("%s has its middle on a tile of %s" % (a["name"], region.get(a["center_tile"])))
    # The list in the repo (world/map_table/names_on_real_planet.jsonl) is this stamp: a save stamped with an older list names tiles that names.xml does not.
    kept = {a["uniqueID"]: a["name"] for e in f["list"] for b, a in e["regions"] if b is None}
    if sorted(kept.values()) != sorted(l["name"] for l in labels):
        bad.append("the list in the repo brings %d names, the plan has %d: stamp it again (stamp_names.py)" % (len(kept), len(labels)))
    stale = [int(t) for e in f["list"] for t, (b, a) in e["tiles"].items() if kept.get(int(a.rsplit("|", 1)[1] or 0)) != region.get(int(t))]
    if {int(t) for e in f["list"] for t, (b, a) in e["tiles"].items() if FALLS[1] in a.split("|")[11].split(";")} != fall:
        bad.append("the list in the repo puts %s on other tiles than those of the %s: stamp it again" % (FALLS[1], FALLS[0]))
    if stale or sum(len(e["tiles"]) for e in f["list"]) != len(p.tiles):
        bad.append("the list in the repo names %d tiles otherwise than region_tiles.csv (tile %s first): stamp it again" % (len(stale), stale[:1]))
    return bad[:5]


# ------------------------------------------------------------------------------------------ the game's side, read as text
def t_the_game_asks_the_rules(f):
    """RM_WorldNames.cs draws by the kernel: it asks each rule and holds no height, tier or size number of its own."""
    g = f[GAME]
    if "using K = RimMandrake.Biomes.RM_WorldNamesKernel;" not in g:
        return ["RM_WorldNames.cs does not name the kernel K"]
    bad = ["RM_WorldNames.cs does not ask the kernel for %s" % w for w in ("ByHeight(", "ByTier(", "ByLimbOfName(", "BySmall(", "ClearOnAny(", "Reach(", "Lay(", "MostTall[", "SmallCapital", "Bow(")
           if "K." + w not in g] + ([] if ".Nearest(" in g else ["RM_WorldNames.cs does not ask the bow where the eye is nearest"])
    code = "\n".join(l.split("//")[0] for l in g.splitlines())
    bad += ["RM_WorldNames.cs holds %s, a rule of its own: the kernel is the one place" % w for w in ("820", "InverseLerp(", "SmoothStep(", "0.026", "0.018", "0.014") if w in code]
    if "WorldDrawLayer" in code and "SelectedLayer" in code:
        bad.append("RM_WorldNames.cs asks which layer is chosen: the names depend on the camera height alone")
    return bad


def cost_row_of(source, lay):
    """The "cost" row that prove_world_names_live.py, with this text, prints for a game whose Report() says that a frame with the
    camera still takes 0.010 ms and the last frame that laid the letters took `lay` ms (None: Report() has no lay=)."""
    mod = types.ModuleType("prove_under_check")
    mod.__file__ = PROVE
    exec(compile(source, PROVE, "exec"), mod.__dict__)

    class GameSays(RuntimeError):
        pass

    class Game:
        def __init__(self, folder=None):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def call(self, tool, **params):
            if params.get("method") == "Clashes":
                return {"result": "signs=1 seals=1 names=1 touch=0 | "}
            return {"result": "on=True names=53 letters=100 game=0 ms=0.010%s for=(620) | 53 names, 0 of them with no row" % (
                "" if lay is None else " lay=%.3f" % lay)}

        def regions(self):
            return []

        def look(self, *a, **k):
            pass

        def picture(self, path):
            return path

    fake = types.ModuleType("game")
    fake.Game, fake.GameSays, fake.use_game = Game, GameSays, lambda name: None
    mod.time = types.SimpleNamespace(sleep=lambda s: None)
    mod.changed = lambda a, b: 0.0
    saved, argv = sys.modules.get("game"), sys.argv
    out = io.StringIO()
    try:
        sys.modules["game"] = fake
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(out):
            sys.argv = ["prove_world_names_live.py", "--game", "none", "--pictures", tmp, "--only", "checks"]
            mod.main()
    finally:
        sys.argv = argv
        if saved is None:
            sys.modules.pop("game", None)
        else:
            sys.modules["game"] = saved
    return next((l for l in out.getvalue().splitlines() if l.split()[1:2] == ["cost"]), "no cost row")


def t_the_cost_is_that_of_a_laying_frame(f):
    """The live cost row reads the frame that lays the letters again, not the frames with the camera still, and the game keeps that
    time apart from its running mean."""
    bad = []
    for lay, want in ((30.0, "FAIL"), (0.5, "PASS"), (None, "UNMEASURED")):
        row = cost_row_of(f["prove"], lay)
        if row.split()[0] != want:
            bad.append("a frame that lays the letters takes %s ms: the cost row must read %s, and reads: %s" % (lay, want, row))
    g = f[GAME]
    if '" lay=" + layMs.ToString(' not in g or "if (laid) layMs = ms;" not in g or not re.search(r"Letters\(pl,[^;]*;\s*laid = true;", g):
        bad.append("RM_WorldNames.cs does not report as lay= the time of the last frame that ran Letters(), not smoothed")
    return bad


def t_switch_and_size_in_mod_settings(f):
    """Mod Settings has a switch and a size for the names; both are saved, both go back on a reset, and the default is what ships."""
    m, g = f[MOD], f[GAME]
    bad = []
    for name, kind, default in (("worldNames", "bool", "true"), ("worldNamesSize", "float", "1f")):
        if "public static %s %s = %s;" % (kind, name, default) not in m:
            bad.append("RM_BiomesSettings.%s is not declared with the default %s" % (name, default))
        if 'Scribe_Values.Look(ref %s, "%s", %s);' % (name, name, default) not in m:
            bad.append("%s is not saved with the default %s" % (name, default))
        if m.count("%s = %s;" % (name, default)) < 2:
            bad.append("a reset of the settings does not put %s back to %s" % (name, default))
        if "RM_BiomesSettings.%s" % name not in g:
            bad.append("RM_WorldNames.cs does not read the setting %s" % name)
    if "ref RM_BiomesSettings.worldNames," not in m or "RM_BiomesSettings.worldNamesSize = list.SliderLabeled(" not in m:
        bad.append("the settings window has no switch or no size slider for the names")
    return bad


def t_free_coastal_tile_keeps_its_element(f):
    """A free coastal dry-land tile (in p.dry, not a sea) bordering both land and sea joins the land region, and a free coastal sea tile joins the sea region."""
    import planet as P
    mod = types.ModuleType("build_under_check")
    mod.__file__ = B.__file__
    exec(compile(f["build"], B.__file__, "exec"), mod.__dict__)
    nb = {0: [1, 5], 1: [0, 2, 5], 2: [1, 3, 4], 3: [2, 4, 5], 4: [2, 3], 5: [0, 1, 3]}
    vec = {t: (math.cos(0.1 * t), 0.0, math.sin(0.1 * t)) for t in nb}
    geom = types.SimpleNamespace(vec=vec, neighbours=lambda t: nb[t], mean_tile_arc=1.0)
    tiles = {
        0: P.Tile(0, "RM_Rockland", elev=100.0),
        1: P.Tile(1, "RM_Rockland", elev=100.0),
        2: P.Tile(2, "RUT_Umbra", elev=100.0),
        3: P.Tile(3, "RM_TheChill", elev=-100.0),
        4: P.Tile(4, "RM_TheChill", elev=-100.0),
        5: P.Tile(5, "RM_TheChill", elev=50.0),
    }
    p = P.Planet(tiles, geom=geom, dry=P.SEAS | {"RUT_Umbra"})
    rows = [
        {"name": "Land", "kind": "land", "tier": 1, "rule": "biome:Rockland", "why": "test land", "source": "new", "more": False},
        {"name": "Sea", "kind": "sea", "tier": 1, "rule": "biome:TheChill & elev:<=-50", "why": "test sea", "source": "new", "more": False},
    ]
    got = mod.assign(mod.Land(p), rows)
    bad = []
    if got.get(2) != "Land":
        bad.append("free coastal dry-land tile (RUT_Umbra in p.dry) was assigned to %r instead of 'Land'" % (got.get(2),))
    if got.get(5) != "Sea":
        bad.append("free coastal sea tile (RM_TheChill) was assigned to %r instead of 'Sea'" % (got.get(5),))
    return bad


def t_wired_and_shipped(f):
    """The patch is registered, both files are compiled, the shader is declared, and the composed mod carries the names and the letters."""
    bad = []
    if "RM_WorldNames.Patch(harmony);" not in f[LOOK]:
        bad.append("RM_WorldLook.cs does not register RM_WorldNames.Patch")
    for n in (KERNEL, GAME):
        if '<Compile Include="%s" />' % n not in f[PROJ]:
            bad.append("RM_Biomes.csproj does not compile %s" % n)
    if "<defName>RM_WorldNames</defName>" not in f["shaderdef"] or "RM_WorldNames.frag.glsl" not in f["shaderdef"] or 'Ours("RM_WorldNames")' not in f[GAME]:
        bad.append("the shader RM_WorldNames is not declared, or the game does not ask for it by that name")
    if "uv.a" not in f["frag"] and ".a" not in f["frag"]:
        bad.append("the shader does not read the alpha of the sheet, the one channel that carries the letters")
    shipped = f["shipped"]
    bad += ["the composed mod does not carry WorldNames/%s" % n for n in ("names.xml", "letters.xml", "letters.dds", "LETTERS_LICENCE.txt") if n not in shipped]      # the four that the game and the licence need
    return bad


def shipped(src_root, where):
    """The files that the compose step puts into WorldNames/ of the mod."""
    import biomes_compose as C
    with open(os.path.join(RM, "Biomes.compose.json"), encoding="utf-8") as fh:
        shell = json.load(fh)["shell"]
    if not hasattr(C, "ship_world_names") or "world_names" not in shell:
        return []
    dest = os.path.join(where, "shipped")
    C.ship_world_names(src_root, shell, dest)
    return sorted(os.listdir(dest))


def t_dll_built_from_source():
    rows = [l.split() for l in read(DLL + ".srchash").splitlines() if l.strip()]
    with open(DLL, "rb") as fh:
        if [r[2] for r in rows if r[:2] == ["#", "dll:"]] != [hashlib.sha256(fh.read()).hexdigest()]:
            return ["the committed DLL is not the one its .srchash stamped"]
    have = {os.path.basename(r[1]): r[0] for r in rows if r[0] != "#"}
    bad = []
    for n in FILES:
        if n == PROJ:
            continue
        if not os.path.exists(os.path.join(SRC, n)):
            bad.append("no file %s" % n)
            continue
        with open(os.path.join(SRC, n), "rb") as fh:
            if have.get(n) != hashlib.sha256(fh.read()).hexdigest():
                bad.append("the DLL was not built from this %s: run winbuild.py" % n)
    return bad


# (the check that must go red, the text in the kernel, the fault)
KERNEL_MUTANTS = (
    (t_gone_from_orbit, "=> RM_WorldZoomKernel.Ground(height)", "=> 1.0 - Smooth(900.0, 1000.0, height)"),
    (t_gone_from_orbit, "=> RM_WorldZoomKernel.Ground(height)", "=> 1.0 - Smooth(820.0, 1100.0, height)"),
    (t_gone_from_orbit, "=> RM_WorldZoomKernel.Ground(height)", "=> 1.0 - RM_WorldZoomKernel.Ground(height)"),
    (t_small_names_wait, "double comes = t == 1 ? 1.0 : Smooth(ComesAt[t], WholeAt[t], tileShare);", "double comes = 1.0;"),
    (t_small_names_wait, "return t == 3 ? comes : comes * (1.0 - Smooth(LeavesAt, GoneBy, tileShare));", "return comes;"),
    (t_small_names_wait, "return t == 3 ? comes : comes * (1.0 - Smooth(LeavesAt, GoneBy, tileShare));", "return comes * (1.0 - Smooth(LeavesAt, GoneBy, tileShare));"),
    (t_small_names_wait, "{ 0.0, 0.0, 0.0170, 0.0340 }", "{ 0.0, 0.0, 0.0100, 0.0340 }"),
    (t_small_names_wait, "{ 0.0, 0.026, 0.018, 0.014 }", "{ 0.0, 0.26, 0.018, 0.014 }"),
    (t_fades_at_the_edge_and_on_marks, "return Smooth(horizon + 0.18 * room, horizon + 0.40 * room, facing);", "return 1.0;"),
    (t_fades_at_the_edge_and_on_marks, "return Smooth(horizon + 0.18 * room, horizon + 0.40 * room, facing);", "return Smooth(horizon + 0.10 * room, horizon + 0.28 * room, facing);"),
    (t_fades_at_the_edge_and_on_marks, "double at = start + ((k & 1) == 1 ? 1 : -1) * ((k + 1) / 2) * step;", "double at = start;"),
    (t_fades_at_the_edge_and_on_marks, "k <= 32", "k <= 16"),
    (t_fades_at_the_edge_and_on_marks, "if (s > most) { most = s; best = at; }", "if (s < most || most < 0.0) { most = s; best = at; }"),
    (t_fades_at_the_edge_and_on_marks, "least = Math.Min(least, ByMark(Math.Sqrt(dx * dx + dy * dy + dz * dz), marks[m].Length > 3 ? reach + marks[m][3] : reach));", "least = Math.Max(0.0, ByMark(Math.Sqrt(dx * dx + dy * dy + dz * dz), marks[m].Length > 3 ? reach + marks[m][3] : reach));"),
    (t_steps_beside_a_sign, "i < lines.Length && most < 1.0", "i < 1 && most < 1.0"),
    (t_steps_beside_a_sign, "if (s > most) { most = s; which = i; best = at; }", "{ most = s; which = i; best = at; }"),
    (t_steps_beside_a_sign, "marks[m].Length > 3 ? reach + marks[m][3] : reach", "reach"),
    (t_fades_at_the_edge_and_on_marks, '                bow.At(at + w / 2.0, aPlace, aAlong, aUp);\n                for (int m = 0; m < count; m++)', '                bow.At(at + w / 2.0, aPlace, aAlong, aUp);\n                for (int m = 0; i % 2 == 0 && m < count; m++)'),
    (t_steps_beside_a_sign, "place[i] * Math.Cos(way) + up[i] * Math.Sin(way)", "place[i]"),
    (t_fades_at_the_edge_and_on_marks, "SealShare = 0.020", "SealShare = 0.0"),
    (t_fades_at_the_edge_and_on_marks, "=> Smooth(TooSmall, Readable, points);", "=> 1.0;"),
    (t_fades_at_the_edge_and_on_marks, "=> Smooth(0.7 * reach, reach, away);", "=> 1.0;"),
    (t_fades_at_the_edge_and_on_marks, "=> Smooth(0.7 * reach, reach, away);", "=> Smooth(reach, reach * 1.6, away);"),
    (t_tops_to_the_north, "up[0] = along[1] * place[2] - along[2] * place[1];\n                up[1] = along[2] * place[0] - along[0] * place[2];\n                up[2] = along[0] * place[1] - along[1] * place[0];",
     "up[0] = place[1] * along[2] - place[2] * along[1];\n                up[1] = place[2] * along[0] - place[0] * along[2];\n                up[2] = place[0] * along[1] - place[1] * along[0];"),
    (t_bow_runs_through_its_places, "Sweep = sweep > 1e-9 ? sweep : sweep + 2.0 * Math.PI;", "Sweep = Math.Abs(sweep) + 0.01;"),
    (t_bow_runs_through_its_places, "return Math.Atan2(Dot(e, b), Dot(e, a)) * Radius;", "return Math.Atan2(Dot(e, a), Dot(e, b)) * Radius;"),
    (t_laid_as_the_page_says, "height = Math.Min(full, most);", "height = full;"),
    (t_laid_as_the_page_says, "double mid = Math.Max(run / 2.0, Math.Min(length - run / 2.0, look));", "double mid = look;"),
    (t_laid_as_the_page_says, "double small = Math.Max(aim, Math.Min(wide, aim * Opens));", "double small = Math.Min(wide, aim * Opens);"),
    (t_laid_as_the_page_says, "double small = Math.Max(aim, Math.Min(wide, aim * Opens));", "double small = Math.Max(aim, wide);"),
    (t_laid_as_the_page_says, "Opens = 2.9", "Opens = 4.4"),
    (t_fades_at_the_edge_and_on_marks, "least = Math.Min(least, place[0] * eye[0] + place[1] * eye[1] + place[2] * eye[2]);", "least = Math.Max(least - 1.0, place[0] * eye[0] + place[1] * eye[1] + place[2] * eye[2]);"),
    (t_fades_at_the_edge_and_on_marks, "least = Math.Min(least, place[0] * eye[0] + place[1] * eye[1] + place[2] * eye[2]);", "if (i == 0) least = place[0] * eye[0] + place[1] * eye[1] + place[2] * eye[2];"),
    (t_fades_at_the_edge_and_on_marks, "TooSmall = 7.0", "TooSmall = 5.0"),
    (t_laid_as_the_page_says, "AimCapitals = 0.38", "AimCapitals = 0.3"),
    (t_laid_as_the_page_says, "double full = Math.Min(natural, length / own);", "double full = natural;"),
)


def main():
    f = {n: read(os.path.join(SRC, n)) if os.path.exists(os.path.join(SRC, n)) else "" for n in FILES}
    try:
        dotnet = winbuild.dotnet_exe()
    except SystemExit as e:
        print("RESULT: UNMEASURED, not a pass or a fail: no dotnet.exe here to run the kernel (%s)" % e)
        return 2
    import planet as P
    p = P.read_dump(PLANET)
    with open(os.path.join(SPEC, "region_tiles.csv"), encoding="utf-8") as fh:
        region = {int(r["tile"]): r["region"] for r in csv.DictReader(fh) if r["region"]}
    with open(os.path.join(SPEC, "labels.json"), encoding="utf-8") as fh:
        labels = json.load(fh)
    with open(LIST, encoding="utf-8") as fh:
        stamped = [e for e in (json.loads(line) for line in fh if line.strip()) if "tiles" in e and "regions" in e]
    arc = p.geom.mean_tile_arc() if callable(p.geom.mean_tile_arc) else p.geom.mean_tile_arc
    f.update(names=read(os.path.join(NAMES, "names.xml")), letters=read(os.path.join(NAMES, "letters.xml")), regions=read(os.path.join(SPEC, "regions.csv")),
             build=read(os.path.join(SPEC, "build.py")), prove=read(PROVE), planet=({t: tuple(float(x) for x in p.geom.vec[t]) for t in p.tiles}, region, p.geom.neighbours), tile_arc=math.radians(arc), dump=p, labels=labels, region_names=region, list=stamped)
    for name, path in (("shaderdef", os.path.join(SHADERS, "Defs", "ShaderDefs", "RM_WorldNames.xml")), ("frag", os.path.join(SHADERS, "Shaders", "RM_WorldNames.frag.glsl"))):
        f[name] = read(path) if os.path.exists(path) else ""
    with open(os.path.join(NAMES, "letters.dds"), "rb") as fh:
        f["dds"] = fh.read()
    scratch = os.environ.get("RM_SELFTEST_EXEC_SCRATCH", "").strip() or rm_str("selftest_tmp")
    os.makedirs(scratch, exist_ok=True)
    where = tempfile.mkdtemp(prefix="worldnames_", dir=scratch)
    bad = []
    on_kernel = (t_bow_runs_through_its_places, t_tops_to_the_north, t_laid_as_the_page_says, t_gone_from_orbit, t_small_names_wait, t_fades_at_the_edge_and_on_marks, t_steps_beside_a_sign)
    on_files = (t_the_names_are_the_plan, t_each_name_lies_on_its_land, t_no_name_lies_on_the_great_mount, t_letters_fit_their_land, t_every_letter_is_on_the_sheet, t_stamp_gives_each_tile_its_name,
                t_free_coastal_tile_keeps_its_element, t_the_game_asks_the_rules, t_the_cost_is_that_of_a_laying_frame, t_switch_and_size_in_mod_settings, t_wired_and_shipped)
    planted = 0
    try:
        f["shipped"] = shipped(os.path.join(REPO, "src"), where)
        o = run(f, dotnet, where)
        bad += [(c.__name__, w) for c in on_kernel for w in c(o)]
        bad += [(c.__name__, w) for c in on_files for w in c(f)]
        bad += [("t_dll_built_from_source", w) for w in t_dll_built_from_source()]
        if not bad:
            for check, old, new in KERNEL_MUTANTS:
                planted += 1
                if old not in f[KERNEL]:
                    bad.append(("mutants", "%r is not in the kernel: update the fault" % old))
                elif not check(run(dict(f, **{KERNEL: f[KERNEL].replace(old, new, 1)}), dotnet, where)):
                    bad.append(("mutants", "%s stays green with a fault in the kernel (%r)" % (check.__name__, old)))
            for check, key, change in file_mutants(f) + loose_tool_mutants(f):
                planted += 1
                if not check(dict(f, **{key: change})):
                    bad.append(("mutants", "%s stays green with a fault in %s" % (check.__name__, key)))
    finally:
        shutil.rmtree(where, ignore_errors=True)
    for n, w in bad:
        print("FAIL %s: %s" % (n, w))
    print("RESULT: %s (%d checks, %d planted faults)" % ("FAIL" if bad else "PASS", len(on_kernel) + len(on_files) + 1, planted))
    return 1 if bad else 0


def loose_tool_mutants(f):
    """[(the check that must go red, the key of f, its value with a fault)], each with build.py as loose as the fault: names that pass a
    limit of the page together with the tool that wrote them must still go red."""
    faces, _ = letters_of(f["letters"])
    names = f["names"]
    rows = names_of(names)

    def changed(n, key, value):
        row = next(l for l in names.splitlines() if 'text="%s"' % n["text"] in l)
        return names.replace(row, row.replace('%s="%s"' % (key, n[key]), '%s="%s"' % (key, value)))

    def spread_to(n, gap):                                          # the height at which the gaps of this name are `gap` letter heights
        own = sum(float(faces[face][c]["w"]) * size for face, c, size in B.marks_of(n["text"], n["kind"]))
        return changed(n, "height", "%.3f" % (L.Bow(*n["line"]).length / f["tile_arc"] / (own + gap * max(1, len(n["text"]) - 1))))

    def loose(tool, value):
        def check(g):
            with mock.patch.object(B, tool, value):
                return t_letters_fit_their_land(g)
        check.__name__ = "t_letters_fit_their_land with a loose build.%s" % tool
        return check

    sea = next(n for n in rows if n["kind"] == "sea")
    middle = next(n for n in rows if n["tier"] == "2" and 0.9 < float(n["height"]) <= 1.4)
    return [
        (loose("MOST_SPREAD_OF", {"sea": 1.0}), "names", spread_to(sea, 0.6)),
        (loose("TIER_HEIGHT", {1: (1.6, 2.0), 2: (0.9, 1.4), 3: (0.5, 1.9)}), "names", changed(middle, "tier", "3")),
    ]


def file_mutants(f):
    """[(the check that must go red, the key of f, its value with a fault)]."""
    names = f["names"]
    rows = names_of(names)
    a = rows[0]
    la, lb = (ET.fromstring(names).findall("name")[i].get("line") for i in (0, 20))
    swapped = names.replace(la, "LINE_A").replace(lb, la).replace("LINE_A", lb)          # two names, each on the line of the other
    region = dict(f["region_names"])
    chill = next(n for n in names_of(names) if n["text"] == "The Chill")
    one = min(t for t, n in region.items() if n == "Dune Sea")
    out = [
        (t_the_names_are_the_plan, "names", names.replace('text="Cloudthief"', 'text="Cloudgrabber"')),
        (t_the_names_are_the_plan, "names", names.replace('kind="sea" tier="1"', 'kind="sand" tier="1"', 1)),
        (t_the_names_are_the_plan, "regions", f["regions"].replace("Cratercrown,range,2", "Cratercrown,range,1")),
        (t_the_names_are_the_plan, "names", names.replace('text="The Trembling"', 'text="Help Yourself"')),
        (t_the_names_are_the_plan, "names", names.replace('text="Redcap"', 'text="Lantern Deeps"')),
        (t_each_name_lies_on_its_land, "names", swapped),
        (t_each_name_lies_on_its_land, "names", names.replace('text="The Chill" kind="sea" tier="2" height="%s" ink="light"' % chill["height"], 'text="The Chill" kind="sea" tier="2" height="%s" ink="dark"' % chill["height"])),
        (t_no_name_lies_on_the_great_mount, "names", re.sub(r'(text="Rust Cathedral".*?line=")[^"]+', r"\g<1>-0.130462,0.147283,-0.980453 -0.0,0.14948,-0.988765 0.130455,0.149813,-0.98007", names)),     # its line until 2026-12-31
        (t_letters_fit_their_land, "names", names.replace('height="%s"' % a["height"], 'height="9.5"', 1)),
        (t_letters_fit_their_land, "names", names.replace('text="Twilight Sea"', 'text="Twi Sea"')),
        (t_every_letter_is_on_the_sheet, "letters", f["letters"].replace('<l c="U+0054" w=', '<l c="U+00DE" w=')),
        (t_every_letter_is_on_the_sheet, "dds", f["dds"][:len(f["dds"]) - 4096]),
        (t_every_letter_is_on_the_sheet, "dds", f["dds"][:128] + bytes(len(f["dds"]) - 128)),
        (t_stamp_gives_each_tile_its_name, "labels", f["labels"][:-1]),
        (t_stamp_gives_each_tile_its_name, "list", [dict(e, tiles=dict(e["tiles"], **{str(one): [e["tiles"][str(one)][0], e["tiles"][str(one)][1].rsplit("|", 1)[0] + "|-1000"]})) for e in f["list"]]),
        (t_stamp_gives_each_tile_its_name, "list", [dict(e, regions=[r for r in e["regions"] if not (r[0] is None and r[1]["name"] == "The Kiln")]) for e in f["list"]]),
        (t_stamp_gives_each_tile_its_name, "list", [dict(e, tiles={t: [b, x.replace("RUT_FallLine", "Caves")] for t, (b, x) in e["tiles"].items()}) for e in f["list"]]),
        (t_stamp_gives_each_tile_its_name, "stamp_marks", {}),
        (t_stamp_gives_each_tile_its_name, "stamp_marks", {"Dune Sea": "RUT_FallLine"}),
        (t_stamp_gives_each_tile_its_name, "labels", [dict(l, tile=one) if l["name"] == "The Kiln" else l for l in f["labels"]]),
        (t_the_game_asks_the_rules, GAME, f[GAME].replace("K.ByHeight(", "1f - Mathf.InverseLerp(800f, 1000f, ")),
        (t_the_game_asks_the_rules, GAME, f[GAME].replace("K.ClearOnAny(", "Whole(")),
        (t_every_letter_is_on_the_sheet, GAME, f[GAME].replace("new Vector4(uv.x, 1f - uv.y, uv.z, 1f - uv.w)", "uv")),
        (t_the_cost_is_that_of_a_laying_frame, "prove", f["prove"].replace('get("lay"', 'get("ms"')),
        (t_the_cost_is_that_of_a_laying_frame, GAME, f[GAME].replace("if (laid) layMs = ms;", "layMs = ms;")),
        (t_switch_and_size_in_mod_settings, MOD, f[MOD].replace('Scribe_Values.Look(ref worldNamesSize, "worldNamesSize", 1f);', "")),
        (t_switch_and_size_in_mod_settings, MOD, f[MOD].replace("public static bool worldNames = true;", "public static bool worldNames = false;")),
        (t_wired_and_shipped, LOOK, f[LOOK].replace("RM_WorldNames.Patch(harmony);", "")),
        (t_wired_and_shipped, "shipped", [n for n in f["shipped"] if n != "letters.dds"]),
        (t_free_coastal_tile_keeps_its_element, "build", f["build"].replace("in P.SEAS", "in p.dry")),
        (t_free_coastal_tile_keeps_its_element, "build", f["build"].replace("in P.SEAS", "not in P.SEAS")),
    ]
    return out


if __name__ == "__main__":
    sys.exit(main())
