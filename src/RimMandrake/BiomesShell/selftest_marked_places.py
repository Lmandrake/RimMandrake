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
SIGNS = os.path.join(REPO, "design", "specs", "2026-12-30-marked-places")
ART = os.path.join(RM, "TerminalBiomes", "Textures", "World", "RM_Marks")
KERNEL, GAME, STOCK, SIGN, MOD = "RM_KnownPlacesKernel.cs", "RM_KnownPlaces.cs", "RM_PlaceStock.cs", "RM_PlaceSigns.cs", "RM_BiomesMod.cs"
LOOKS, PEAKS = "RM_WorldLooks.cs", "RM_WorldPeaks.cs"
FILES = (KERNEL, GAME, STOCK, SIGN, MOD, LOOKS, PEAKS)
FAMILIES = {"OldWorks", "Oasis", "Land", "Maw", "Vent"}
# the plan's kinds and the user's picked option: sarlaccs, giant bones, oases and launch sites show on day one
FAMOUS = {"launch_site", "sarlacc", "dead_sarlacc", "giant_bones", "oasis"}
NEVER = {"oasis", "great_cavern", "dead_sarlacc", "old_vent"}
FAMILY = {"sarlacc": "Maw", "dead_sarlacc": "Maw", "oasis": "Oasis", "old_vent": "Vent", "great_cavern": "Land", "rich_lode": "Land", "giant_bones": "Land"}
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
    return q, paths, roads, states, lefts, strips, spents, stays, gives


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
    for n in (len(PATHS), len(ROADS), len(STATES), len(LEFTS), len(STRIPS), len(SPENTS), len(STAYS), len(GIVES)):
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
    if have != plan or len(ks) != 16:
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


def signs_folder(where):
    """The shipped signs; a slim clone keeps no picture on disk, so there they are read from the commit into `where`."""
    if os.path.isdir(ART) and os.listdir(ART):
        return ART
    out = os.path.join(where, "RM_Marks")
    os.makedirs(out)
    git = lambda *a: subprocess.run(("git", "-C", REPO) + a, capture_output=True, check=True, timeout=120).stdout
    rel = os.path.relpath(ART, REPO).replace(os.sep, "/")
    for path in git("ls-tree", "--name-only", "HEAD", rel + "/").decode().split():
        with open(os.path.join(out, os.path.basename(path)), "wb") as fh:
            fh.write(git("show", "HEAD:" + path))
    return out


def t_signs_ship(f):
    try:
        have = set(os.listdir(f["art"]))
    except FileNotFoundError:
        return ["no folder of signs"]
    want = {n + s + ".png" for n in FAMILIES for s in ("", "_Spent")}
    if want - have:
        return ["no picture of %s" % ", ".join(sorted(want - have))]
    sys.path.insert(0, SIGNS)
    try:
        import signs
        from PIL import Image, ImageChops
    except ImportError as e:
        return ["UNMEASURED: %s" % e]
    bad = []
    for n, p in signs.pictures().items():
        with Image.open(os.path.join(f["art"], n + ".png")) as shipped:
            if shipped.size != p.size or max(hi for lo, hi in ImageChops.difference(shipped.convert("RGBA"), p).getextrema()) > 8:
                bad.append("%s.png is not what signs.py draws" % n)
    return bad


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


KERNEL_MUTANTS = (  # (the check that must go red, old, new)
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
    (t_a_way_down_gives_until_entered, "portal ? !entered : !hackable || !hacked", "hackable ? !hacked : !portal || !entered"),
)
K = "src/RimMandrake/TerminalBiomes/Defs/MarkedPlaces/RM_MarkedPlaces.xml"
BEAST = "src/RimStarWars/SWBestiary/Defs/DonorPackPort/RSW_SarlaccMarks.xml"
VENTS = "src/RimMandrake/EnvironmentalHazards/Defs/RetiredMutatorPorts/RM_RetiredMutatorPorts_Shared.xml"
DEF_MUTANTS = (
    (K, "<sign>OldWorks</sign><order>10</order><famous>true</famous>", "<sign>OldWorks</sign><order>10</order>"),
    (K, "<sign>Vent</sign><order>35</order>", "<sign>Vent</sign><order>60</order>"),      # each vent of the plan stands in a ruin
    (K, "<mutators><li>AncientUplink</li></mutators>", ""),
    (K, "<leftAtMost>0.5</leftAtMost>", "<leftAtMost>1</leftAtMost>"),
    (K, "<way>Goods</way><leftAtMost>0.2</leftAtMost>", "<way>Goods</way><leftAtMost>0.5</leftAtMost>"),      # the old vault
    (BEAST, "<sign>Maw</sign><order>11</order>", "<sign>Maw</sign><order>12</order>"),
    (VENTS, "RimMandrake.Biomes.RM_MarkedAs", "RimMandrake.Biomes.RM_MarkedOff"),
)
GAME_MUTANTS = (
    (t_counts_what_it_gives, STOCK, "t.def.graphicData.Linked", "t.def.IsWall"),
    (t_one_reader, LOOKS, "RM_KnownPlaces.ShownAll(Find.World.landmarks)", "Find.World.landmarks.landmarks"),
    (t_one_reader, PEAKS, "RM_KnownPlaces.ShownLandmark(tile) != null", "tile.Landmark != null"),
    (t_one_reader, SIGN, "if (s == RM_PlaceState.Unknown) continue;", ""),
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
    f["art"] = signs_folder(where)
    bad = []
    on_kernel = (t_near_the_path, t_known_by_rule, t_spent_by_its_gift, t_spent_only_where_it_was_stripped, t_a_way_down_gives_until_entered)
    on_text = (t_each_kind_has_a_rule, t_one_reader, t_hidden_from_every_text, t_all_shown, t_counts_what_it_gives, t_signs_ship,
               t_proof_sees_a_store_that_came_back, t_proof_is_unmeasured_with_no_target, t_proof_sees_a_find_that_show_all_dropped)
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
            if not t_signs_ship(dict(f, art=where)):
                bad.append(("mutants", "t_signs_ship stays green with no pictures"))
    finally:
        shutil.rmtree(where, ignore_errors=True)
    for n, w in bad:
        print("FAIL %s: %s" % (n, w))
    if any("UNMEASURED" in w for _, w in bad) and all("UNMEASURED" in w for _, w in bad):
        print("RESULT: UNMEASURED")
        return 2
    print("RESULT: %s (%d checks, %d planted faults)" % ("FAIL" if bad else "PASS", len(on_kernel) + len(on_text) + 1, len(KERNEL_MUTANTS) + len(DEF_MUTANTS) + len(GAME_MUTANTS) + 1))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
