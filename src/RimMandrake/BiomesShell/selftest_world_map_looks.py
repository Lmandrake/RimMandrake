#!/usr/bin/env python3
"""Offline check of the looks of the world map. Page: design/specs/2026-12-29-world-map-look/boundary.md (one function per promise).

Every check runs on the files as they are and then on planted faults (MUTANTS); a fault that no check reports fails the run.
What it cannot see: whether the game compiles the GLSL, and how it looks. prove_world_map_looks_live.py reads those in a game.

    python3 src/RimMandrake/BiomesShell/selftest_world_map_looks.py
"""
import concurrent.futures
import contextlib
import glob
import hashlib
import importlib
import io
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import types
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
RM = os.path.dirname(HERE)
ROOT = os.path.dirname(os.path.dirname(RM))
sys.path.insert(0, os.path.join(RM, "Utils"))
import biomes_compose  # noqa: E402
sys.path.insert(0, HERE)
import world_look_colours as colours  # noqa: E402

SRC = os.path.join(HERE, "Source")
PART = os.path.join(RM, "TerminalBiomes", "1.7")
PICS = os.path.join(HERE, "Textures", "World", "Looks")
SPEC = os.path.join(ROOT, "design", "specs", "2026-12-29-world-map-look")
SHEETS = os.path.join(SPEC, "landform_sheets.json")
DLL = os.path.join(HERE, "Assemblies", "RimMandrake.Biomes.dll")
LOOKS, TABLE, PATHS, MOD, LOOK, SEAS, NAMES, RUINLAY, RUINS = "RM_WorldLooks.cs", "RM_WorldLookTable.cs", "RM_WorldLookPaths.cs", "RM_BiomesMod.cs", "RM_WorldLook.cs", "RM_WorldSeaLooks.cs", "RM_WorldLookNames.cs", "RM_WorldLookRuins.cs", "RM_CityRuins.cs"


def read(p):
    with open(p, encoding="utf-8-sig") as fh:
        return fh.read().replace("\r\n", "\n")


def load():
    f = {n: read(os.path.join(SRC, n)) for n in (LOOKS, TABLE, PATHS, MOD, LOOK, SEAS, NAMES, RUINLAY, RUINS)}
    f.update({os.path.basename(p): read(p) for p in glob.glob(os.path.join(PART, "Shaders", "RM_World*.glsl"))})
    f["defs"] = read(os.path.join(PART, "Defs", "ShaderDefs", "RM_WorldLooks.xml"))
    f["effects"] = read(os.path.join(PART, "Defs", "WorldEffects", "RM_WorldEffects.xml"))
    f["looks"] = read(os.path.join(HERE, "WorldLooks", "looks.xml"))
    f["sheets"] = read(SHEETS)
    f["touch"] = read(colours.TOUCH)
    f["manifest"] = read(os.path.join(RM, "Biomes.compose.json"))
    f["composer"] = read(biomes_compose.__file__)
    return f


def bare(s):
    return re.sub(r"//.*", "", s)


def looks(f):
    return ET.fromstring(f["looks"].encode()).findall("look")


def t_one_choice_of_five(f):
    bad, m = [], f[MOD]
    if len(looks(f)) != 4 or len({k.get("key") for k in looks(f)}) != 4 or not all(k.get("label") and k.get("blurb") for k in looks(f)):
        bad.append("the table does not hold four looks with a name and a line")
    page = m.split("void WorldMapLookChoice(")[1].split("\n        }\n")[0] if "void WorldMapLookChoice(" in m else ""
    for want, why in (("in RM_WorldLooks.Table.looks", "the page does not offer each look of the table"),
                      ("RM_BiomesSettings.worldMapLook = RM_WorldLooks.Today", "the page does not offer today's look"),
                      ("&& ready)\n                    RM_BiomesSettings.worldMapLook = l.key", "a look that cannot be drawn can be chosen"),
                      ("if (RM_BiomesSettings.worldMapLook != was) WriteSettings();", "the choice is not applied when it is clicked")):
        if want not in page:
            bad.append(why)
    if "WorldMapLookChoice(list);" not in m:
        bad.append("the page does not show the choice")
    if "worldMapLook = DefaultMapLook;" not in m.split("public static void ResetWorldLook()")[1].split("}")[0]:
        bad.append("a reset does not put the look back")
    if 'Scribe_Values.Look(ref worldMapLook, "worldMapLook", DefaultMapLook);' not in m:
        bad.append("the choice is not saved")
    if "RM_BiomesSettings.worldMapLook" not in re.search(r"static string WorldLookKey\(\) =>(.*?);", m, re.S).group(1):
        bad.append("the planet does not redraw when the look changes")
    if not re.search(r"bool Ready\(string key\) => CanDraw && Directory\.Exists", f[LOOKS]):
        bad.append("a look without pictures is not grey")
    return bad


def t_a_look_is_data(f):
    keys = [k.get("key") for k in looks(f)]
    bad = ["%s names the look %s in its code" % (n, k) for n in (LOOKS, TABLE, PATHS, LOOK, MOD, SEAS, NAMES, RUINLAY, RUINS) for k in keys
           if '"%s"' % k in re.sub(r"DefaultMapLook = [^;]*;", "", bare(f[n]))]
    default = re.search(r'const string DefaultMapLook = (?:RM_WorldLooks\.(Today)|"(\w+)");', f[MOD])
    if not default or not (default.group(1) or default.group(2) in keys):
        bad.append("the shipped default is no look of the table")
    return bad


def needs(f):
    """(part of a look, number or colour) -> 'Num'|'Colour'|'Triple' that the C# reads with no value to fall back on."""
    out = {}
    for n in (LOOKS, PATHS, RUINLAY):
        for body in re.split(r"\n        (?=(?:public |internal |private )?static )", bare(f[n])):
            part = {v: p for v, p in re.findall(r'(\w+) = (?:g\.)?look\["(\w+)"\]', body)}
            if "RM_WorldLookTable.Node n, bool bank" in body or "RM_WorldLookTable.Node node, bool river" in body:
                part.update({"n": "rivers", "node": "rivers"})
            if "RM_WorldLookTable.Node f, Ground ground" in body or "RM_WorldLookTable.Node f, Texture2D tex" in body:
                part["f"] = "ruins"
            for v, kind, key in re.findall(r'\b(\w+)\.(Num|Colour|Triple)\("(\w+)"\)', body):
                if v in part:
                    out.setdefault((part[v], key), kind)
                    if part[v] == "rivers":
                        out.setdefault(("roads", key), kind)
            for p, kind, key in re.findall(r'look\["(\w+)"\]\.(Num|Colour|Triple)\("(\w+)"\)', body):
                out.setdefault((p, key), kind)
    for body in re.split(r"\bMat\(", bare(f[SEAS]))[1:]:                    # new[] { "_Field", "colour", "number" } of <boil>
        part = re.search(r',\s*"(boil)"', body)
        for colour, number in re.findall(r'new\[\] \{ "_\w+", "(\w+)", "(\w+)" \}', body) if part else ():
            out[(part.group(1), colour)] = "Colour"
            out[(part.group(1), number)] = "Num"
    for h in "2345":
        out[("hills", "h" + h)] = out[("mountains", "h" + h)] = "Num"
    return out


def _is_num(v):
    try:
        return v is not None and math.isfinite(float(v))
    except ValueError:
        return False


def _is_triple(v):
    if v is None:
        return False
    parts = v.split(",")
    return len(parts) == 3 and all(_is_num(x) for x in parts)


def t_every_number_is_there(f):
    bad, want = [], needs(f)
    if len(want) < 45:
        return ["only %d numbers of the looks are found in the C#: this check has gone blind" % len(want)]
    for look in looks(f):
        for (part, key), kind in sorted(want.items()):
            node = look.find(part)
            if node is None:
                if part in ("paper", "dust", "summit", "ruins"):
                    continue
                bad.append("%s has no <%s>" % (look.get("key"), part))
            elif node.get(key) is None and not (key in ("lines", "glint") and node.get(key + "Strength") is None):
                bad.append("%s: <%s> has no %s" % (look.get("key"), part, key))
            elif node.get(key) is not None:
                if kind == "Num" and not _is_num(node.get(key)):
                    bad.append("%s: <%s %s=%r> is no number" % (look.get("key"), part, key, node.get(key)))
                elif kind == "Triple" and not _is_triple(node.get(key)):
                    bad.append("%s: <%s %s=%r> is no triple" % (look.get("key"), part, key, node.get(key)))
        for part in ("rivers", "roads"):
            node = look.find(part)
            if node is not None:
                for kind in node.findall("kind"):
                    if not _is_num(kind.get("width")):
                        bad.append("%s: <%s><kind def=%r> has no valid width (%r)" % (look.get("key"), part, kind.get("def"), kind.get("width")))
                for over in node.findall("over"):
                    if over.get("colour") is None:
                        bad.append("%s: <%s><over biome=%r> has no colour" % (look.get("key"), part, over.get("biome")))
        names = look.find("names")
        for ink in [] if names is None else [names] * (names.get("colour") is not None) + names.findall("over"):
            if ink.get("colour") is None or not _is_num(ink.get("strength")):
                bad.append("%s: the ink of a name (%s) has no colour or no valid strength" % (look.get("key"), ink.get("biome", "all")))
        for water in look.findall("water"):
            if water.get("colour") is None:
                bad.append("%s: <water def=%r> has no colour" % (look.get("key"), water.get("def")))
        for e in look.iter():
            for k, v in e.attrib.items():
                if (k in ("colour", "tint", "rock", "bank", "near", "deep", "surf", "beach", "lines", "glint", "trough", "swell", "foam", "steam", "steamShade", "dust") or (e.tag == "boil" and k == "water")) and not (e.tag == "sea" and k == "swell") and not (e.tag == "landforms" and k == "tint") and not re.fullmatch(r"\d{1,3}(,\d{1,3}){2}", v):
                    bad.append("%s: <%s %s=%r> is no colour" % (look.get("key"), e.tag, k, v))
    return bad


def t_every_shader_gets_its_numbers(f):
    bad, cs = [], bare(f[LOOKS] + f[PATHS] + f[RUINLAY])
    defs = {d.findtext("defName"): d.find("shaderProgram") for d in ET.fromstring(f["defs"].encode()).findall("ShaderDef")}
    asked = set(re.findall(r'NewMaterial\("(\w+)"', cs))
    if asked != set(defs):
        bad.append("the C# asks for %s and the ShaderDefs are %s" % (sorted(asked), sorted(defs)))
    for name, prog in defs.items():
        for tag in ("vertexShaderFileName", "fragmentShaderFileName"):
            file = prog.findtext(tag)
            if file not in f:
                bad.append("%s names %s, which is not in 1.7/Shaders" % (name, file))
                continue
            for inc in re.findall(r'#include "([^"]+)"', f[file]):
                if inc.startswith("RM_") and inc not in f:
                    bad.append("%s includes %s, which is not there" % (file, inc))
        text = bare(f.get(prog.findtext("fragmentShaderFileName"), ""))
        block = re.search(r"uniform MaterialUniforms\s*\{(.*?)\}", text, re.S)
        fields = re.findall(r"\b(?:vec4|float)\s+(_\w+);", block.group(1) if block else "") + re.findall(r"uniform sampler2D (_\w+);", text)
        if not fields:
            bad.append("%s has no fields: this check has gone blind" % name)
        size = 16 * len(re.findall(r"\bvec4\s+_\w+;", block.group(1) if block else ""))
        if size > 512:       # Waylith.Rendering.MaterialLayout.MaxUniformBytes: over it the game draws the material pink, with one error in the log
            bad.append("%s holds %d bytes of numbers, and a material of the game holds 512" % (name, size))
        body = cs.split('NewMaterial("%s"' % name)[-1].split("NewMaterial(")[0]
        for x in fields:
            stem = x.rstrip("012")
            if x == "_RMTime" and "RM_WorldSeaLooks.lookSea = m;" in body:      # the clock of the seas: selftest_world_sea_looks.py, t_real_clock
                continue
            if x == "_Color" or x == "_MainTex" and '"_MainTex"' in body:
                continue
            if not re.search(r'Set(?:Vector|Texture|Float)\("(?:%s"|%s" \+ i)' % (x, stem), body) and not (x in ("_Grade", "_Cast", "_Dark") and "Grade(m, " in body):
                bad.append("%s: the C# never sets %s" % (name, x))
        for lo, hi in re.findall(r"smoothstep\(\s*(-?[0-9.]+)\s*,\s*(-?[0-9.]+)\s*,", text):
            if float(lo) >= float(hi):
                bad.append("%s has undefined smoothstep edges %s, %s" % (name, lo, hi))
    return bad


def tracked_pictures():
    rel = os.path.relpath(PICS, ROOT).replace("\\", "/")
    ls = subprocess.run(["git", "-C", ROOT, "ls-files", "--", rel], capture_output=True, text=True)
    return {line.replace("\\", "/")[len(rel) + 1:] for line in ls.stdout.splitlines()} | {os.path.relpath(p, PICS).replace("\\", "/") for p in pictures()}


def t_one_mountain_stands_over_all(f):
    """The shipped look draws the tallest mountain: only it is as high as `from`, it is far larger than a landform, and it stays from orbit."""
    bad, cs = [], bare(f[LOOKS])
    default = re.search(r'const string DefaultMapLook = "(\w+)";', f[MOD])
    look = [k for k in looks(f) if default and k.get("key") == default.group(1)]
    s = look[0].find("summit") if look else None
    if s is None:
        return ["the shipped look has no <summit>"]
    if not 2600 <= float(s.get("from")) <= 4900:         # world/map_table: the one mountain has 5000 m, the next highest ground 2556 m
        bad.append("<summit from=%s> does not part the 5000 m mountain from the ranges" % s.get("from"))
    if float(s.get("size")) < 4 * float(look[0].find("landforms").get("size")):
        bad.append("the tallest mountain is not far larger than a landform")
    if not (0 < float(s.get("atX")) < 1 and 0 < float(s.get("atY")) < 1):
        bad.append("the tile of the mountain is not on its picture")
    if look[0].get("key") + "/Summit.dds" not in tracked_pictures():
        bad.append("the shipped look has no picture Summit.dds")
    body = cs.split("static string BuildSummits(")[-1].split("\n        }\n")[0]
    if "elevation >= from" not in body:
        bad.append("the height of a tile does not decide which tile is the mountain")
    if not re.search(r'SetVector\("_Cut", new Vector4\(0f, 1f, f\.Num\("gain"\), 0f\)\)', body):
        bad.append("the mountain fades out from orbit, or its soft shadow is cut")
    if "+ BuildSummits(g, look, mine)" not in cs:
        bad.append("the mountain is not drawn")
    q = {k: int(v) for k, v in re.findall(r"public static int (\w+Queue) = (\d+)", cs)}
    roads = [int(x) for x in re.findall(r"roadQueue = (\d+)", bare(f[PATHS]))]
    if not roads or not max(q.get("formQueue", 9999), roads[0] + 1) < q.get("summitQueue", 0) < q.get("paperQueue", 0):
        bad.append("another picture of the ground, or a road, lies over the mountain")
    # half the diagonal of a cell, squared, over twice the radius: how deep the middle of a flat cell sinks under a planet of radius 100
    cells, lift = re.search(r"const int SummitCells = (\d+)", cs), re.search(r"summitLift = ([0-9.]+)f", cs)
    cell = float(s.get("size")) * 2.41 / int(cells.group(1)) if cells else 99.0
    if not lift or cell * cell / 400 > float(lift.group(1)) / 3:
        bad.append("from orbit the ground shows through the mountain: its cells are too wide")
    return bad


def t_the_mountain_keeps_its_size(f):
    """Its size on the planet is one number of the look, and no frame touches its mesh again: at every height of the camera it is as large on the planet."""
    bad, cs = [], bare(f[LOOKS])
    for k in looks(f):
        s = k.find("summit")
        if s is None:
            continue
        more = set(s.attrib) - {"from", "size", "atX", "atY", "strength", "gain"}
        if more:
            bad.append("<summit> of %s has a number that the build does not use: %s" % (k.get("key"), ", ".join(sorted(more))))
        if float(s.get("size")) > 4.4:            # 4.4 tiles are a twentieth of the globe from side to side, and the picture is a third empty
            bad.append("the mountain of %s is a large part of the whole globe" % k.get("key"))
    body = cs.split("static string BuildSummits(")[-1].split("\n        }\n")[0]
    if re.search(r"altitude|WorldCamera", body):
        bad.append("the camera decides the size of the mountain")
    outside = cs.replace(body, "")
    if re.search(r"summitMesh|SummitGrowth|SummitPrefix|SummitPlaces", outside):
        bad.append("the mesh of the mountain is changed after it is built")
    return bad


def t_no_wheel_lies_on_the_planet(f):
    """The wheel of 2026-12-31 is gone: its element, its code, its shader and its pictures. The user took the small looted structures instead."""
    bad = ["%s still holds the wheel: %s" % (n, w) for n in (LOOKS, RUINLAY, "looks", "defs") for w in ("<city ", "BuildCity", "CityMount", "RM_WorldLookCity") if w in f[n]]
    bad += ["the picture %s still ships" % p for p in tracked_pictures() if os.path.basename(p) in ("City.dds", "CityMount.dds") and os.path.exists(os.path.join(PICS, p))]
    return bad + (["the shader of the wheel still ships"] if "RM_WorldLookCity.frag.glsl" in f else [])


LAYOUT = r"""using System; using System.Collections.Generic; using System.Globalization; using System.IO; using System.Linq; using RimMandrake.Biomes;
class P { static void Main() {
    CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
    string[] l = File.ReadAllLines("tiles.txt"), h = l[0].Split(' ');
    int world = int.Parse(h[0]); double wide = double.Parse(h[1]);
    var all = new List<RM_CityRuins.Tile>();
    foreach (string row in l.Skip(1)) { string[] w = row.Split(' ');
        var t = new RM_CityRuins.Tile { id = int.Parse(w[0]), x = double.Parse(w[1]), y = double.Parse(w[2]), z = double.Parse(w[3]), belt = w[4], hub = double.Parse(w[5]) };
        t.holds = RM_CityDeal.Of(RM_CityDeal.Ask(typeof(string)), "a planet", t.id, world, t.belt);
        Console.WriteLine("deal " + t.id + " " + RM_CityRuins.Belt(t.hub, t.belt == "rim") + " " + string.Join(" ", t.holds.OrderBy(k => k, StringComparer.Ordinal)));
        all.Add(t); }
    foreach (RM_CityRuins.Stamp s in RM_CityRuins.Lay(all, double.Parse(h[2]), double.Parse(h[3]), double.Parse(h[4]), wide))
        Console.WriteLine(string.Join(" ", new object[] { "stamp", s.tile, s.cell, s.ruined ? 1 : 0, s.x, s.y, s.z, s.wide, s.high, s.turn, s.alpha, s.r, s.g, s.b }));
} }"""


def accepted():
    """(the layout of the stills that the user accepted, what the real C# is told of its tiles)"""
    with open(os.path.join(SPEC, "accepted_layout.json"), encoding="utf-8") as fh:
        a = json.load(fh)
    hub = [float(x) for x in a["hub_at"]]
    rows = ["%d %r %r %r %r" % (a["world"], a["tile"], *hub)] + ["%d %r %r %r %s %r" % tuple(t[:6]) for t in a["tiles"] if t[0] != a["hub"]]
    return a, "\n".join(rows)


def laid(f, more=""):
    a, text = accepted()
    said = run_pure(f, LAYOUT + more, "world_map_ruins_", extra={"tiles.txt": text, RUINS: f[RUINS]})
    return a, said


def t_the_ruins_are_the_accepted_ones(f):
    """On the planet of the accepted stills the real C# draws the cards of the map builder and lays each avenue and each structure where the still has it."""
    a, said = laid(f)
    if said is None:
        return []
    if said.startswith("failed"):
        return [said]
    bad, rows = [], [x.split() for x in said.split("\n")]
    deal = {int(r[1]): (r[2], set(r[3:])) for r in rows if r[0] == "deal"}
    for t in a["tiles"]:
        if t[0] != a["hub"] and deal.get(t[0]) != (t[4], set(t[6].split())):
            bad.append("tile %d holds %s, and the map builder deals it %s" % (t[0], deal.get(t[0]), (t[4], t[6])))
    got = [[float(x) for x in r[1:]] for r in rows if r[0] == "stamp"]
    if len(got) != len(a["stamps"]):
        bad.append("%d pictures are laid, the still has %d" % (len(got), len(a["stamps"])))
    for one, want in zip(got, a["stamps"]):
        if one[:3] != want[:3] or max(abs(x - y) for x, y in zip(one[3:6], want[3:6])) > 1e-4 or max(abs(x - y) for x, y in zip(one[6:], want[6:])) > 0.01:
            bad.append("a picture lies otherwise than on the still: %s, not %s" % (one, want))
    return bad[:4]


BUILDER = r"""
namespace RimMandrake.RustCathedral.City { public static class RM_CityWorld { public static System.Collections.Generic.HashSet<string> Dealt(string layer, int tile)
    => new System.Collections.Generic.HashSet<string> { "sector:plain", "quarter:port", "piece:" + (layer == "a planet" && tile % 2 == 0 ? "spiral" : "stepwell") }; } }"""


def t_the_map_builder_says_what_a_tile_holds(f):
    """With the map builder on the list its word is the picture, for each tile; the test above runs without it."""
    a, said = laid(f, BUILDER)
    if said is None:
        return []
    if said.startswith("failed"):
        return [said]
    rows = [x.split() for x in said.split("\n")]
    bad = [r for r in rows if r[0] == "deal" and set(r[3:]) != {"sector:plain", "quarter:port", "piece:" + ("stepwell" if int(r[1]) % 2 else "spiral")}]
    bad = ["the map builder is on the list and tile %s holds other things than it says" % r[1] for r in bad[:2]]
    cells = {int(r[2]) for r in rows if r[0] == "stamp" and float(r[7]) > 0.38 and int(r[2]) >= 0}
    if not {1, 3, 6} <= cells or cells - {1, 3, 6}:
        bad.append("the pictures are not what the map builder says: cells %s" % sorted(cells))
    return bad


def t_the_cathedral_is_looted_land(f):
    """The shipped look lays the small structures over the land of the city, in its own sheet, from every height, with nothing that shines."""
    bad, cs = [], bare(f[LOOKS] + f[RUINLAY])
    default = re.search(r'const string DefaultMapLook = "(\w+)";', f[MOD])
    look = [k for k in looks(f) if default and k.get("key") == default.group(1)]
    c = look[0].find("ruins") if look else None
    if c is None:
        return ["the shipped look has no <ruins>"]
    if c.get("biome") not in {b.get("def") for b in look[0].findall("biome")}:
        bad.append("the ruins lie on %s, which is no biome of the look" % c.get("biome"))
    for name in ("Ruins", "RuinsMount", "RuinsAvenue"):
        if "%s/%s.dds" % (look[0].get("key"), name) not in tracked_pictures():
            bad.append("the shipped look has no picture %s.dds" % name)
    if not 0.9 < float(c.get("mount")) < 1.3:
        bad.append("the great mount does not lie on one tile")
    if "= BuildRuins(g, look, grounds, tris, mine) + BuildForms(" not in cs:
        bad.append("the ruins are not laid, or not before the landforms that keep off them")
    forms = cs.split("static string BuildForms(")[-1].split("\n        }\n")[0]
    if "if (ruinsOn != null && ruinsOn[t] && !RM_KnownPlaces.Marks(kv.Value.def)) continue;" not in forms:
        bad.append("a crater or a dune of the land is drawn among the ruins")
    body = cs.split("static string BuildRuins(")[-1].split("\n        }\n")[0]
    if "RM_WheelHub.Find(g.near, city, out int[] depth)" not in body:
        bad.append("the great mount does not stand on the hub of the city")
    if 'SetVector("_Cut", new Vector4(0f, 1f, f.Num("gain"), 0f))' not in cs.split("Material RuinMaterial(")[-1]:
        bad.append("the structures fade out from orbit")
    if re.search(r"altitude|WorldCamera", f[RUINLAY] + f[RUINS]):
        bad.append("the camera decides the size of the ruins")
    q = {k: int(v) for k, v in re.findall(r"public static int (\w+Queue) = (\d+)", cs)}
    if not q.get("groundQueue", 9999) < q.get("rustQueue", 0) < q.get("avenueQueue", 0) < q.get("ruinQueue", 0) < q.get("mountQueue", 0) <= q.get("formQueue", 0):
        bad.append("the rust, the avenues, the structures and the mount do not lie over each other in this order, under the rivers and roads")
    for name in ("RM_WorldFxGlint.frag.glsl", ):
        if name in f or "RM_WorldFxGlint" in f["effects"]:
            bad.append("sparks still glint on the looted city")
    for row in ET.fromstring(f["effects"].encode()):
        if c.get("biome") in [b.text for b in row.iterfind("biomes/li")]:
            bad.append("%s lights the looted city" % row.findtext("defName"))
    return bad


def t_nothing_on_the_cathedral_shines():
    """No picture of the ruins holds a patch of gold or of bright metal. The user: it must look thoroughly looted, and must remain looking like that."""
    try:
        import numpy as np
        from PIL import Image
    except ImportError as e:
        return ["UNMEASURED: %s" % e]
    bad = []
    for name in ("Ruins", "RuinsMount", "RuinsAvenue"):
        p = os.path.join(PICS, "Orbit", name + ".dds")
        if not os.path.exists(p):
            return ["UNMEASURED: %s is not on disk (a slim clone)" % name]
        im = Image.open(p).convert("RGBA")
        a = np.asarray(im.resize((im.width // 8, im.height // 8), Image.BOX), float) / 255      # a patch of 8 pixels: what the eye finds
        seen = a[..., 3] > 0.8
        light, gold = a[..., :3].mean(-1), a[..., :2].min(-1) - a[..., 2]                       # gold: red and green high, blue low
        if (light[seen] > 0.60).any():
            bad.append("%s holds a bright patch (%.2f)" % (name, light[seen].max()))
        if (gold[seen & (light > 0.38)] > 0.24).any():
            bad.append("%s holds a patch of shining gold (%.2f)" % (name, gold[seen & (light > 0.38)].max()))
    return bad


HUB = r"""using System; using System.IO; using System.Linq; using RimMandrake.Biomes;
class P { static void Main() {
    foreach (string planet in File.ReadAllText("planets.txt").Split(new[] { "\n\n" }, StringSplitOptions.RemoveEmptyEntries)) {
        string[] l = planet.Split('\n');
        var city = l[0].Select(c => c == '1').ToArray();
        var near = l.Skip(1).Take(city.Length).Select(s => s.Split(' ', StringSplitOptions.RemoveEmptyEntries).Select(int.Parse).ToArray()).ToArray();
        int hub = RM_WheelHub.Find(near, city, out int[] depth);
        Console.Write(hub + ":" + string.Join("", depth) + " ");
    }
} }"""


def t_the_mount_stands_on_the_hub(f):
    """The hub is the deepest tile of the largest patch, the lowest number of equals, and -1 with no city."""
    def strip(city, links=()):
        n = len(city)
        near = [{k for k in (i - 1, i + 1) if 0 <= k < n} for i in range(n)]
        for a, b in links:
            near[a].add(b), near[b].add(a)
        return city + "\n" + "\n".join(" ".join(map(str, sorted(s))) for s in near)
    planets = (("0111110011100", "3:0123210000000"), ("0110011110", "6:0000012210"), ("00000", "-1:00000"), ("111", "0:000"))
    text = "\n\n".join(strip(p) for p, _ in planets)
    said = run_pure(f, HUB, "world_map_hub_", extra={"planets.txt": text})
    if said is None:
        return []
    want = [w for _, w in planets]
    return [] if said.split() == want else ["the hubs of four strips of tiles are %s, not %s" % (said.split(), want)]


def ground_pictures():
    """{(look key, biome defName)} that have a Ground/<biome>.dds picture (from disk, or git ls-files in a slim clone)."""
    have = set()
    disk = pictures()
    if disk:
        for p in disk:
            parts = os.path.relpath(p, PICS).replace("\\", "/").split("/")
            if len(parts) == 3 and parts[1] == "Ground" and parts[2].endswith(".dds"):
                have.add((parts[0], parts[2][:-4]))
        return have
    rel = os.path.relpath(PICS, ROOT).replace("\\", "/")
    ls = subprocess.run(["git", "-C", ROOT, "ls-files", "--", rel], capture_output=True, text=True)
    if ls.returncode == 0:
        for line in ls.stdout.splitlines():
            parts = line.replace("\\", "/")[len(rel) + 1:].split("/")
            if len(parts) == 3 and parts[1] == "Ground" and parts[2].endswith(".dds"):
                have.add((parts[0], parts[2][:-4]))
    return have


def t_every_ground_has_a_colour(f):
    ours = set()
    for p in glob.glob(os.path.join(RM, "..", "*", "*", "Defs", "**", "*.xml"), recursive=True):
        s = read(p)
        if "<BiomeDef" in s:
            for d in ET.fromstring(s.encode()).findall("BiomeDef"):
                if (d.get("Abstract") or "").lower() == "true":
                    continue
                dn = d.findtext("defName")
                if (dn and (d.findtext("isWaterBiome") or "").lower() != "true"
                        and (d.findtext("implemented") or "").lower() != "false"
                        and (d.findtext("isBackgroundBiome") or "").lower() != "true"
                        and d.findtext("workerClass") is not None):
                    ours.add(dn)
    known = {k.get("def") for look in looks(f) for k in look.findall("biome")}
    bad = [] if len(ours & known) >= 20 else ["only %d of our biomes are found: this check has gone blind" % len(ours & known)]
    bad += ["the looks name %s, and no mod of ours has this biome" % b for b in sorted(known - ours)]
    for look in looks(f):
        row = {b.get("def"): b for b in look.findall("biome")}
        for b in sorted(ours):              # with a picture too: a look whose picture is lost is drawn in this colour
            if b not in row:
                bad.append("%s says nothing of %s" % (look.get("key"), b))
            elif row[b].get("colour") is None:
                bad.append("%s: %s has no colour" % (look.get("key"), b))
    return bad


def t_two_biomes_that_touch_are_told_apart(f):
    """Each two land biomes with a border on the painted planet differ in colour, in each look, on each kind of ground on which they meet."""
    touch = json.loads(f["touch"])
    bad = [] if len(touch) >= 60 else ["only %d pairs of biomes touch: this check has gone blind" % len(touch)]
    return bad + ["%s: %s and %s look alike on %s (%.1f, at least %.1f is needed; %d borders)" % (look, a, b, "flat land" if kind == "flat" else kind, far, need, n)
                  for look, a, b, kind, n, far, need in colours.alike(ET.fromstring(f["looks"].encode()), touch)]


def t_the_colours_follow_the_game(f):
    """world_look_colours.py computes what the C# and the shader draw. A change of these lines there must be made in it too."""
    ground, shared = "RM_WorldLookGround.frag.glsl", "RM_WorldLookShared.glsl"
    want = (  # one row for each step of ground(), graded() and shown(), and for each number that the C# puts where the shader takes it
            # the ground of a biome and the colour of its rock
            (LOOKS, "if (p != null) { tint = node.Colour(\"tint\"); mix = node.Num(\"mix\", 0.95f); }"),
            (LOOKS, 'if (node.Has("uses")) p = Get(look.key, "Ground/" + node.Text("uses"));'),
            (LOOKS, 'p = p ?? Must(look.key, "Ground/RM_Rockland");'),
            (LOOKS, 'tint = node.Colour("colour"); mix = 0.95f;'),
            (LOOKS, "t[i] = 1f - mix + mix * tint[i] / Mathf.Max(0.02f, m[i]);"),
            (LOOKS, "seen[i] = m[i] * t[i];"),
            (ground, "return c * tint.rgb;"),
            (LOOKS, 'share = rock != null ? node.Num("rockMix", 0.7f) : look["relief"].Num("groundTone");'),
            (LOOKS, "rock = rock ?? seen;"),
            (LOOKS, "o[i] = 1f - share + share * rock[i] / Mathf.Max(0.02f, range.stats.mean[i]);"),
            # the numbers of the table
            (LOOKS, 'hillShare[h] = h < 2 ? hn.Num("h1", 0f) : hn.Num("h" + h);'),
            (LOOKS, 'mountainShare[h] = h < 2 ? 0f : mn.Num("h" + h);'),
            (LOOKS, 'dustShare[h] = dn.Num(h < 2 ? "flat" : h == 2 ? "small" : "high", 0f);'),
            (LOOKS, "new Vector4(hillShare[g.high[i]], mountainShare[g.high[i]], dustShare[g.high[i]],"),
            (LOOKS, 'm.SetVector("_Relief", new Vector4(r.Num("heightShare"), r.Num("strength"), r.Num("start"), r.Num("full")));'),
            (LOOKS, 'm.SetVector("_Slope", new Vector4(r.Num("woodsShade"), hn.Num("bareInWoods"), mn.Num("bareInWoods"), r.Num("crest")));'),
            (LOOKS, 'm.SetVector("_Dust", V(d.Colour("colour"), d.Num("strength", 0f)));'),
            (LOOKS, 'new Vector4(g.Num("saturation"), g.Num("contrast"), g.Num("lift"), g.Num("gain")));'),
            (LOOKS, 'm.SetVector("_Cast", plain ? Vector4.one : V(g.Triple("cast"), 1f));'),
            (LOOKS, 'm.SetVector("_Dark", plain ? Vector4.one : V(g.Triple("dark"), g.Num("depth")));'),
            # the hills and the mountains over the ground
            (ground, "if (vHigh.x > 0.02)"),
            (ground, "if (vHigh.y > 0.02)"),
            (ground, "return smoothstep(uMaterial._Relief.z, uMaterial._Relief.w, amount * (1.0 + uMaterial._Relief.x * (height - 0.5) * 2.0)) * uMaterial._Relief.y;"),
            (ground, "float sh = clamp(lookLum(pic.rgb) / max(lookLum(mean), 0.01), 0.25, 1.9);"),
            (ground, "float rock = smoothstep(0.40, 0.72, amount);"),
            (ground, "img *= 1.0 + (sh - 1.0) * al * max(woods, 1.0 - rock) * uMaterial._Slope.x * (1.0 - orbit * uMaterial._RockEdge.z * (1.0 - rock));"),
            (ground, "al *= rock;"),
            (ground, "al *= 1.0 - woods * (1.0 - bare * smoothstep(0.75, 1.15, amount * (0.35 + pic.a)));"),
            (ground, "tone = mix(tone, vec3(lookLum(tone) * 1.15), uMaterial._Slope.w * smoothstep(1.05, 1.7, sh));"),
            (ground, "img = mix(img, pic.rgb * tone, al);"),
            # the light of the look
            (ground, "vec4 dark = vec4(mix(uMaterial._Dark.rgb, vec3(1.0), 0.65 * woods), uMaterial._Dark.w);"),
            (ground, "img = lookGrade(img, uMaterial._Grade, uMaterial._Cast.rgb, dark);"),
            (shared, "return (c.r + c.g + c.b) / 3.0;"),
            (shared, "c = max((g + (c - g) * grade.x - 0.5) * grade.y + 0.5, 0.0) * grade.w;"),
            (shared, "c = c * pow(max(lookLum(c), 0.004), dark.w - 1.0) + grade.z;"),
            (shared, "c *= mix(dark.rgb, toned, smoothstep(0.08, 0.52, lookLum(c)));"),
            (shared, "float l = lookLum(c), k = 0.58;"),
            (shared, "if (l > k) c *= (k + (0.92 - k) * (1.0 - exp((k - l) / (0.92 - k)))) / l;"),
            (shared, "return clamp(c, 0.0, 1.0);"),
            # the haze; world_look_colours.py takes its banks, mist(), as half
            (ground, "return smoothstep(-0.25, 0.95, b);"),
            (ground, "img = mix(img, uMaterial._Dust.rgb, uMaterial._Dust.w * vHigh.z * mist(p) * (1.0 - 0.8 * woods));"))
    bad = ["%s no longer holds %r: bring world_look_colours.py in step" % w for w in want if w[1] not in f[w[0]]]
    bad += ["%s holds %r %d times: a change of one of them is not seen" % (w[0], w[1], f[w[0]].count(w[1])) for w in want if f[w[0]].count(w[1]) > 1]
    known = ((50, 2.6772, -79.7751), (50, 0, -82.7485), 2.0425), ((50, 2.5, 0), (73, 25, -18), 27.1492), ((22.7233, 20.0904, -46.694), (23.0331, 14.973, -42.5619), 2.0373)
    bad += ["the distance of %s and %s is %.4f, not %.4f" % (a, b, colours.apart(a, b), d) for a, b, d in known if abs(colours.apart(a, b) - d) > 1e-3]     # Sharma, Wu, Dalal 2005
    return bad


def t_only_the_chosen_look_is_loaded(f):
    bad = []
    cs = f[LOOKS]
    leave = cs.split("public static void Leave()")[1].split("\n        }\n")[0]
    for want in ("foreach (Material m in mats)", "UnityEngine.Object.Destroy(p.tex)", "pictures.Clear();"):
        if want not in leave:
            bad.append("Leave() keeps something: %s" % want)
    if "if (picturesOf != look.key) { Leave(); picturesOf = look.key; }" not in cs:
        bad.append("another look does not free the look before it")
    if "if (!floor && look == null) RM_WorldLooks.Leave();" not in f[LOOK]:
        bad.append("today's look does not free the look before it")
    if "ContentFinder" in bare(cs) + bare(f[PATHS]):
        bad.append("a look asks the game's own store of pictures, which holds every look")
    return bad + looks_under_textures(f)


def small_build(f, pictures, holds):
    """The composer's whole build, as the deploy runs it, on a small tree -> (target, the built files, the extra holds, None),
    or (None, [], [], why it did not build)."""
    composer = types.ModuleType("composer_under_check")
    composer.__file__ = biomes_compose.__file__
    exec(compile(f["composer"], composer.__file__, "exec"), composer.__dict__)
    import deploy_custom_mods
    m = json.loads(f["manifest"])
    with tempfile.TemporaryDirectory() as tmp:
        src, shell = small_tree(f, tmp, pictures)
        # one ordinary part, and the shell's own folder if the manifest joins it as a part too
        parts = [{"key": "Plain", "source": "Plain", "wave": 0, "label": "Plain"}] + [e for e in m["entries"] if e["source"] == shell["source"]]
        files = {os.path.join("RimMandrake", "Plain", "Textures", "Things", "ordinary.png"): "",
                 composer.MANIFEST_REL: json.dumps(dict(m, entries=parts))}
        files.update({os.path.join("RimMandrake", e["source"], "About", "About.xml"):
                      "<ModMetaData><packageId>check.%s</packageId><name>%s</name></ModMetaData>" % (e["key"], e["key"]) for e in parts})
        files.update({os.path.join("RimMandrake", shell["source"], "Assemblies", dll): "" for dll in shell["assemblies"]})
        for rel, text in files.items():
            os.makedirs(os.path.dirname(os.path.join(src, rel)), exist_ok=True)
            with open(os.path.join(src, rel), "w", encoding="utf-8") as fh:
                fh.write(text)
        try:
            target, out, extra = composer.build(src, deploy_custom_mods.tree, holds, log=lambda *_: None)
        except composer.ComposeError as e:
            return None, [], [], "the composer does not build the small tree: %s" % e
        try:
            have = [os.path.relpath(os.path.join(d, n), out).replace(os.sep, "/") for d, _, ns in os.walk(out) for n in ns]
        finally:
            shutil.rmtree(os.path.dirname(out), True)
    return target, have, extra, None


def looks_under_textures(f):
    """No picture of a look lands in a Textures/ folder of the built mod."""
    _, have, _, why = small_build(f, ("Orbit/Hills.dds",), [])
    if why:
        return [why]
    bad = []
    if not any(p.endswith("Textures/Things/ordinary.png") for p in have) or "WorldLooks/Orbit/Hills.dds" not in have:
        bad.append("the built mod lacks the ordinary texture or the picture of the look: this check has gone blind (%s)" % sorted(have))
    return bad + ["a picture of a look ships under Textures/: %s" % p for p in sorted(have) if "/World/Looks/" in "/" + p.partition("Textures/")[2]]


def t_a_held_look_stays_held(f):
    """A hold of DEPLOY_HOLD.txt on a source file of the looks is a hold on the same file in the built mod."""
    holds = [{"pattern": p, "reason": "check", "lineno": n, "hits": 0} for n, p in enumerate(
        ("BiomesShell/Textures/World/Looks/Orbit/*", "BiomesShell/WorldLooks/looks.xml"), 1)]
    target, have, extra, why = small_build(f, ("Orbit/Hills.dds", "Chart/Hills.dds"), holds)
    if why:
        return [why]
    got = sorted(h["pattern"] for h in extra)
    want = ["%s/WorldLooks/Orbit/Hills.dds" % target, "%s/WorldLooks/looks.xml" % target]
    bad = [] if got == want else ["the holds of the built mod are %s, not %s: a held file of a look ships" % (got, want)]
    if [h["hits"] for h in holds] != [1, 1]:
        bad.append("a hold on a file of a look counts no hit: %s" % [h["hits"] for h in holds])
    return bad


def small_tree(f, tmp, pictures):
    """A src tree with this table, this manifest's shell and pictures of looks -> (the tree, the shell)."""
    src = os.path.join(tmp, "src")
    home = os.path.join(src, "RimMandrake", "BiomesShell")
    shell = json.loads(f["manifest"])["shell"]
    cfg = shell.get("world_looks")
    if not cfg:
        raise ValueError("the manifest ships no look")
    for p, text in ((os.path.join(home, cfg["table"]), f["looks"]), (os.path.join(tmp, cfg["landforms"]), f["sheets"])):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(text)
    for p in pictures:
        t = os.path.join(home, cfg["pictures"], p)
        os.makedirs(os.path.dirname(t), exist_ok=True)
        open(t, "w").close()
    for n in biomes_compose.WORLD_NAMES_FILES if shell.get("world_names") else ():      # the composer ships the names of the map beside the looks
        t = os.path.join(home, shell["world_names"], n)
        os.makedirs(os.path.dirname(t), exist_ok=True)
        open(t, "w").close()
    return src, shell


def ship(f, tmp, pictures):
    """The composer's step for the looks, run on a small tree."""
    src, shell = small_tree(f, tmp, pictures)
    out = os.path.join(tmp, "out", "WorldLooks")
    biomes_compose.ship_world_looks(src, shell, out)
    return out


def t_landforms_are_the_sheets(f):
    with tempfile.TemporaryDirectory() as tmp:
        try:
            out = ship(f, tmp, ("Orbit/Hills.dds", "Orbit/Ground/RM_Rockland.dds", "Orbit/Landforms/RM_Landforms_A.dds", "Orbit/a.md"))
        except (ValueError, biomes_compose.ComposeError) as e:
            return [str(e)]
        have = sorted(os.path.relpath(os.path.join(d, n), out) for d, _, ns in os.walk(out) for n in ns)
        if have != ["Orbit/Ground/RM_Rockland.dds", "Orbit/Hills.dds", "Orbit/Landforms/RM_Landforms_A.dds", "landforms.xml", "looks.xml"]:
            return ["the mod ships %s" % have]
        root = ET.parse(os.path.join(out, "landforms.xml")).getroot()
    d = json.loads(f["sheets"])
    want = sorted((k, c["sheet"], c["cell"], c["keeps_own_colour"], c["coast"], c["made_of_land"]) for k, v in d["landmarks"].items() for c in v)
    got = sorted((e.get("landmark"), e.get("sheet"), int(e.get("cell")), e.get("own") == "true", e.get("coast") == "true", e.get("land") == "true") for e in root.findall("form"))
    bad = [] if want == got and want and int(root.get("grid")) == d["grid"] else ["landforms.xml is not landform_sheets.json"]
    for look in os.listdir(PICS) if os.path.isdir(PICS) else ():
        for s in {w[1] for w in want}:
            if os.path.isdir(os.path.join(PICS, look, "Landforms")) and not os.path.isfile(os.path.join(PICS, look, "Landforms", s + ".dds")):
                bad.append("%s has no sheet %s" % (look, s))
    return bad


def t_coastal_landform_tangent_frame(f):
    """A 1-tile island or isthmus has purely radial toSea (sqrMagnitude ~ 1e-6 > 1e-9); BuildForms must project toSea
    onto the tangent plane before testing sqrMagnitude, or Unity's normalized returns zero and collapses the quad."""
    cs = bare(f[LOOKS])
    m = re.search(r"(Vector3 toSea = Vector3\.zero;.*?else\s*\{[^}]*\})", cs, re.S)
    if not m:
        return ["BuildForms coastal alignment block not found: this check has gone blind"]
    snippet = m.group(1)
    from selftest_world_paths_drawn import _exec_scratch, _find_dotnet
    dotnet = _find_dotnet()
    if dotnet is None:
        head = snippet.split("if (toSea.sqrMagnitude")[0]
        return [] if re.search(r"toSea\s*(?:-=|=\s*toSea\s*-)\s*Vector3\.Dot\(toSea,\s*up\)\s*\*\s*up", head) else [
            "BuildForms tests toSea.sqrMagnitude before projecting toSea onto the tangent plane"]
    base = _exec_scratch()
    os.makedirs(base, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="world_map_coast_", dir=base)
    try:
        harness = """using System;
struct Vector3 {
    public float x, y, z;
    public static readonly Vector3 zero = new Vector3(0f, 0f, 0f);
    public Vector3(float x, float y, float z) { this.x = x; this.y = y; this.z = z; }
    public float sqrMagnitude => x * x + y * y + z * z;
    public float magnitude => (float)Math.Sqrt(sqrMagnitude);
    public Vector3 normalized { get { float m = magnitude; return m > 1e-5f ? this / m : zero; } }
    public static float Dot(Vector3 a, Vector3 b) => a.x * b.x + a.y * b.y + a.z * b.z;
    public static Vector3 Cross(Vector3 a, Vector3 b) => new Vector3(a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x);
    public static Vector3 operator +(Vector3 a, Vector3 b) => new Vector3(a.x + b.x, a.y + b.y, a.z + b.z);
    public static Vector3 operator -(Vector3 a, Vector3 b) => new Vector3(a.x - b.x, a.y - b.y, a.z - b.z);
    public static Vector3 operator -(Vector3 a) => new Vector3(-a.x, -a.y, -a.z);
    public static Vector3 operator *(Vector3 a, float s) => new Vector3(a.x * s, a.y * s, a.z * s);
    public static Vector3 operator *(float s, Vector3 a) => a * s;
    public static Vector3 operator /(Vector3 a, float s) => new Vector3(a.x / s, a.y / s, a.z / s);
}
static class Mathf { public static float Cos(float x) => (float)Math.Cos(x); public static float Sin(float x) => (float)Math.Sin(x); }
class Globe { public int[][] near; public bool[] sea; public Vector3[] at; }
class Form { public bool coast = true; }
class P {
    static void Check(string name, Globe g, bool expectAligned) {
        int t = 0; var form = new Form();
        Vector3 up = g.at[0], e1 = new Vector3(1f, 0f, 0f), e2 = new Vector3(0f, 0f, 1f), mid = up;
        float turn = 0.4f, big = 1f;
        SNIPPET
        if (e1.magnitude < 0.99f || e2.magnitude < 0.99f)
            throw new Exception(name + ": degenerate quad basis |e1|=" + e1.magnitude + " |e2|=" + e2.magnitude);
        if (expectAligned && Math.Abs(e2.x - 1f) > 0.01f)
            throw new Exception(name + ": expected coast alignment toward +X, got e2.x=" + e2.x);
    }
    static void Main() {
        float a = 0.026f, c = (float)Math.Cos(a), s = (float)Math.Sin(a);
        var up = new Vector3(0f, 1f, 0f);
        var islandAt = new Vector3[7]; var islandSea = new bool[7]; var islandNear = new int[6];
        islandAt[0] = up;
        for (int i = 0; i < 6; i++) {
            double ang = i * Math.PI / 3.0;
            islandAt[i + 1] = new Vector3((float)(s * Math.Cos(ang)), c, (float)(s * Math.Sin(ang)));
            islandSea[i + 1] = true; islandNear[i] = i + 1;
        }
        Check("island", new Globe { at = islandAt, sea = islandSea, near = new[] { islandNear } }, false);
        Check("isthmus", new Globe {
            at = new[] { up, new Vector3(s, c, 0f), new Vector3(-s, c, 0f) },
            sea = new[] { false, true, true },
            near = new[] { new[] { 1, 2 } }
        }, false);
        Check("shore", new Globe {
            at = new[] { up, new Vector3(s, c, 0f) },
            sea = new[] { false, true },
            near = new[] { new[] { 1 } }
        }, true);
    }
}
""".replace("SNIPPET", snippet)
        with open(os.path.join(tmp, "p.cs"), "w") as fh:
            fh.write(harness)
        with open(os.path.join(tmp, "p.csproj"), "w") as fh:
            fh.write('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net8.0</TargetFramework></PropertyGroup></Project>')
        r = subprocess.run([dotnet, "run", "--project", "p.csproj"], cwd=tmp, capture_output=True, text=True)
        if r.returncode:
            return ["coastal landform alignment failed: " + (r.stdout + r.stderr).strip()[:300]]
        return []
    finally:
        shutil.rmtree(tmp, True)


NORTH_UP = """using System; using RimMandrake.Biomes;
class P {
    static double Lat(double y) => Math.Asin(y) * 180 / Math.PI;
    static void Main() {
        var mid = new double[RM_NorthUp.Charts, 3];
        for (int i = 0; i < RM_NorthUp.Charts; i++) { RM_NorthUp.Middle(i, out mid[i, 0], out mid[i, 1], out mid[i, 2]); }
        double turn = 0, small = 9, big = 0, cone = 0;
        for (int n = 0; n < 40000; n++) {
            double y = 1 - 2 * (n + 0.5) / 40000, c = Math.Sqrt(1 - y * y), a = 2.399963 * n, x = c * Math.Cos(a), z = c * Math.Sin(a);
            if (Math.Abs(Lat(y)) > 85) continue;
            for (int k = 0; k < RM_NorthUp.Charts; k++) {
                double near = x * mid[k, 0] + y * mid[k, 1] + z * mid[k, 2];
                if (near < Math.Cos(15 * Math.PI / 180)) continue;          // a triangle asks a chart no farther out than this
                // one small step north and one east, as the screen shows them: east = up x north pole
                const double e = 1e-4; double nx = -y * x / c, ny = c, nz = -y * z / c, ex = -z / c, ez = x / c;
                RM_NorthUp.Place(k, x, y, z, out double u0, out double v0);
                double l = Math.Sqrt(1 + e * e);
                RM_NorthUp.Place(k, (x + nx * e) / l, (y + ny * e) / l, (z + nz * e) / l, out double u1, out double v1);
                RM_NorthUp.Place(k, (x + ex * e) / l, y / l, (z + ez * e) / l, out double u2, out double v2);
                double t = Math.Abs(Math.Atan2(u1 - u0, -(v1 - v0))) * 180 / Math.PI, s = Math.Sqrt((u1 - u0) * (u1 - u0) + (v1 - v0) * (v1 - v0)) / e;
                if (u2 <= u0 && Math.Abs(Lat(y)) < 60) throw new Exception("the picture is a mirror image at latitude " + Lat(y));
                if (Math.Abs(Lat(y)) <= 53) { turn = Math.Max(turn, t); small = Math.Min(small, s); big = Math.Max(big, s); }
                else if (near > Math.Cos(9 * Math.PI / 180)) cone = Math.Max(cone, t);
            }
        }
        Console.WriteLine(FormattableString.Invariant($"{turn} {small} {big} {cone}"));
    }
}
"""


def run_pure(f, program, name, extra=None):
    """The real RM_WorldLookTable.cs with a small program about it -> what it prints, or None where no dotnet is."""
    from selftest_world_paths_drawn import _exec_scratch, _find_dotnet
    dotnet = _find_dotnet()
    if dotnet is None:
        return None
    base = _exec_scratch()
    os.makedirs(base, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix=name, dir=base)
    try:
        items = [(TABLE, f[TABLE]), ("p.cs", program), ("p.csproj", '<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType>'
                 '<TargetFramework>net8.0</TargetFramework></PropertyGroup></Project>')] + list((extra or {}).items())
        for n, text in items:
            with open(os.path.join(tmp, n), "w", encoding="utf-8") as fh:
                fh.write(text)
        r = subprocess.run([dotnet, "run", "--project", "p.csproj"], cwd=tmp, capture_output=True, text=True)
        return r.stdout.strip() if r.returncode == 0 else "failed: " + (r.stdout + r.stderr).strip()[:400]
    finally:
        shutil.rmtree(tmp, True)


def landmark_defs():
    """{defName: (icon, how the game draws it, parent)} of every LandmarkDef under src/."""
    out = {}
    ls = subprocess.run(["git", "-C", ROOT, "grep", "-l", "<LandmarkDef", "--", "src/*/Defs/*.xml", "src/*/Defs/**/*.xml"], capture_output=True, text=True)
    for rel in ls.stdout.split("\n"):
        if rel:
            for d in ET.fromstring(read(os.path.join(ROOT, rel)).encode()).iter("LandmarkDef"):
                if d.findtext("defName") and (d.get("Abstract") or "").lower() != "true":
                    out[d.findtext("defName")] = (d.findtext("iconTexturePath"), d.findtext("drawType") or "Standard")
    return out


# The game's own landmarks that it draws as a flat icon (drawType Standard), read on Dec 31 2026 from
# Data/Odyssey/Defs/TileMutators/Landmarks.xml of RimWorld 1.7. Peninsula, CoastalAtoll and Iceberg draw no icon.
GAME_LANDMARKS = """AbandonedColonyOutlander AbandonedColonyTribal AncientChemfuelRefinery AncientGarrison AncientHeatVent
AncientInfestedSettlement AncientLaunchSite AncientQuarry AncientSmokeVent AncientToxVent AncientWarehouse Basin Cavern Chasm
Cliffs Crevasse DryLake Dunes FrozenRuins Hollow HotSprings IceDunes Lake LakeWithIsland LakeWithIslands LavaCrater LavaFlow
LavaLake Oasis Plateau Pond Ruins TerraformingScar ToxicLake Valley Wetland""".split()


def t_no_flat_icon_on_a_look(f):
    """Each landmark of ours and of the game has a painted form, so no look but Today shows the flat icon of the game."""
    ours, forms = landmark_defs(), json.loads(f["sheets"])["landmarks"]
    if len(ours) < 20 or "RUT_Lightfall" not in ours:
        return ["only %d landmarks are found under src/: this check has gone blind" % len(ours)]
    bad = ["%s has no form: the old icon %s shows on every look" % (k, icon) for k, (icon, how) in sorted(ours.items()) if how == "Standard" and k not in forms]
    return bad + ["%s of the game has no form: its flat icon shows on every look" % k for k in GAME_LANDMARKS if k not in forms]


OF_LANDMARKS = """using System; using System.Collections; using System.Collections.Generic; using RimMandrake.Biomes;
class LandmarkDef { public string defName, icon; } class Landmark { public LandmarkDef def; }
class PlanetLayer { public bool IsRootSurface = true; } class WorldDrawLayer_Landmarks { public PlanetLayer planetLayer = new PlanetLayer(); }
struct Vector4 { public float x, y, z, w; public Vector4(float a, float b, float c, float d) { x = a; y = b; z = c; w = d; } }
struct Color { public float r, g, b; public Color(float x, float y, float z) { r = x; g = y; b = z; }
    public static Color Lerp(Color a, Color b, float t) { t = Mathf.Clamp01(t); return new Color(a.r + (b.r - a.r) * t, a.g + (b.g - a.g) * t, a.b + (b.b - a.b) * t); } }
static class Mathf { public static float Clamp01(float t) => Math.Max(0f, Math.Min(1f, t)); public static float Sqrt(float x) => (float)Math.Sqrt(x);
    public static float Lerp(float a, float b, float t) => a + (b - a) * Clamp01(t); public static float InverseLerp(float a, float b, float x) => Clamp01((x - a) / (b - a));
    public static float SmoothStep(float a, float b, float t) { t = Clamp01(t); return a + (b - a) * t * t * (3f - 2f * t); } }
class Stats { public float[] mean; } class Picture { public Stats stats; } class Ground { public Color shown; public Vector4 hillTone, mountainTone, kind; }
static class RM_BiomesSettings { public static float worldThinSnow = 1f; }
class P {
    static RM_WorldLookTable Table = RM_WorldLookTable.Read("."); static string chosen = "Orbit";
    static RM_WorldLookTable.Look Chosen() => Table.Find(chosen);
    THE CODE
    static string N(Color c) => c.r.ToString("0.00") + "," + c.g.ToString("0.00") + "," + c.b.ToString("0.00");
    static void Main() {
        var layer = new WorldDrawLayer_Landmarks();
        bool Icon(string name) => DrawStandardPrefix(new Landmark { def = new LandmarkDef { defName = name, icon = "Chasm" } }, layer);
        Table.forms.Remove("NoForm");
        string icons = Icon("Chasm") + " " + Icon("NoForm") + " " + Icon("Chasm");
        chosen = "Today"; icons += " " + Icon("Chasm"); chosen = "Orbit";
        layer.planetLayer.IsRootSurface = false; icons += " " + Icon("Chasm");
        // sand on flat ground, grey stone on its hills, both grey pictures of 0.5
        var grey = new Picture { stats = new Stats { mean = new[] { 0.5f, 0.5f, 0.5f } } };
        var land = new Ground { shown = new Color(0.8f, 0.6f, 0.4f), hillTone = new Vector4(0.6f, 0.8f, 1f, 1f), mountainTone = new Vector4(0.6f, 0.8f, 1f, 1f) };
        Look(land, grey); land.kind.y = 1f;
        Console.WriteLine(icons + " | " + flat + " | " + hill + " | " + snowy + " | " + N(LandAt(land, new Vector4(0.85f, 0f, 0f, 0f), Chosen(), grey, grey)));
    }
    static string flat, hill, snowy;
    static void Look(Ground land, Picture grey) {
        flat = N(LandAt(land, new Vector4(0.34f, 0f, 0f, 0f), Chosen(), grey, grey)); hill = N(LandAt(land, new Vector4(1f, 1f, 0f, 0f), Chosen(), grey, grey));
        snowy = N(LandAt(land, new Vector4(1f, 1f, 0f, 1f), Chosen(), grey, grey));
    }
}"""


def t_no_icon_under_a_form(f):
    """The real code of RM_WorldLooks.cs, run: of two landmarks with one icon, only the one without a form keeps it; and a form takes the colour of its land."""
    cs, bad = f[LOOKS], []
    if 'AccessTools.Method(typeof(WorldDrawLayer_Landmarks), "DrawStandard"), prefix: new HarmonyMethod(typeof(RM_WorldLooks), nameof(DrawStandardPrefix))' not in cs:
        return ["the icon of a landmark is not chosen landmark by landmark: landmarks share icons, so an old icon lies under a form"]
    if "if (!(layer is WorldDrawLayer_Landmarks))" not in cs or re.search(r"\bkept\b", cs):
        bad.append("a whole mesh of icons is kept or hidden, and landmarks share it")
    code = ""
    for head in ("static bool DrawStandardPrefix(", "static bool Draws(", "static Color LandAt(", "static float Step("):
        at = cs.find("        " + head)
        if at < 0:
            return bad + ["%s is gone" % head]
        end = cs.index("\n", at) if "=>" in cs[at:cs.index("\n", at)] else cs.index("\n        }\n", at) + 10
        code += cs[at:end] + "\n"
    with tempfile.TemporaryDirectory() as tmp:
        try:
            out = ship(f, tmp, ())
        except (ValueError, biomes_compose.ComposeError) as e:
            return bad + [str(e)]
        extra = {n: read(os.path.join(out, n)) for n in ("looks.xml", "landforms.xml")}
    said = run_pure(f, OF_LANDMARKS.replace("THE CODE", code), "world_map_landmarks_", extra)
    if said is None:
        return bad
    got = [x.strip() for x in said.split("|")]
    if got[0] != "False True False True True":
        bad.append("Chasm, a kind with the same icon and no form, Chasm; Chasm in Today; Chasm on another layer: icons drawn %s" % got[0])
    if len(got) == 5:
        flat, hill, snowy, woods = ([float(x) for x in g.split(",")] for g in got[1:])
        if flat != [0.8, 0.6, 0.4]:
            bad.append("on flat land a form does not take the colour of the ground, but %s" % flat)
        if not (abs(hill[0] - 0.3) < 0.03 and abs(hill[2] - 0.5) < 0.03):
            bad.append("on high land a form does not take the colour of the rock, but %s" % hill)
        if not all(b > a + 0.03 for a, b in zip(hill, snowy)):
            bad.append("on snowy land a form is not paler: %s" % snowy)
        if woods != flat:
            bad.append("in woods on low hills the land is no bare rock, but the form takes %s" % woods)
    return bad


def t_a_form_takes_the_colour_of_its_land(f):
    bad, d = [], json.loads(f["sheets"])["landmarks"]
    made = {c["form"]: c["made_of_land"] for v in d.values() for c in v}
    bad += ["the form %s does not take the colour of the land" % k for k in "chasm gorge cliffs_a cliffs_b crevasse rock_ridge jagged_a jagged_b valley cave_a plateau".split() if not made.get(k)]
    bad += ["the form %s loses the colours that say what it is" % k for k in "pool_round lava_lake red_desert flesh_pits tox_vent".split() if made.get(k)]
    bad += ["%s: a form made of the land takes a small share of its colour" % k.get("key") for k in looks(f) if float(k.find("landforms").get("land") or 0) < 0.75]
    cs = f[LOOKS]
    if "LandAt(grounds[g.biome[t]], high[t], look, hills, mountains)" not in cs or "form.ownColour ? 0f : form.land ? land : blend" not in cs:
        bad.append("a form does not take the colour of its own tile")
    if "c = mix(c, lookLum(c) / max(vPlace.z, 0.05) * ground, vMore.x)" not in f["RM_WorldLookLandform.frag.glsl"]:
        bad.append("the shader does not take that colour")
    return bad


def t_table_reads_the_shipped_files(f):
    """The real RM_WorldLookTable.Read parses the shipped looks.xml and landforms.xml and reads every needed Num/Colour/Triple."""
    want = needs(f)
    with tempfile.TemporaryDirectory() as tmp:
        try:
            out = ship(f, tmp, ())
        except (ValueError, biomes_compose.ComposeError) as e:
            return [str(e)]
        extra = {n: read(os.path.join(out, n)) for n in ("looks.xml", "landforms.xml")}
    rows = ", ".join('("%s", "%s", "%s")' % (p, k, kind) for (p, k), kind in sorted(want.items()))
    program = """using System; using System.Collections.Generic; using RimMandrake.Biomes;
class P {
    static void CheckColour(float[] c, string where) {
        if (c == null || c.Length != 3) throw new Exception("missing colour at " + where);
        for (int i = 0; i < 3; i++) if (float.IsNaN(c[i]) || c[i] < 0f || c[i] > 1f) throw new Exception("colour out of [0,1] at " + where + ": " + c[i]);
    }
    static void CheckNum(float v, string where) {
        if (float.IsNaN(v) || float.IsInfinity(v)) throw new Exception("bad number at " + where);
    }
    static void Main() {
        var t = RM_WorldLookTable.Read(".");
        var needs = new (string part, string key, string kind)[] { NEEDS };
        foreach (var l in t.looks) {
            if (t.Find(l.key) != l) throw new Exception("Find failed for " + l.key);
            foreach (var n in needs) {
                if (!l.Has(n.part)) { if (n.part == "paper" || n.part == "dust" || n.part == "summit" || n.part == "ruins") continue; throw new Exception(l.key + " missing " + n.part); }
                var node = l[n.part];
                if (n.kind == "Num") CheckNum(node.Num(n.key), l.key + "/" + n.part + "/" + n.key);
                else if (n.kind == "Triple") {
                    if (!node.Has(n.key)) throw new Exception(l.key + " missing triple " + n.part + "/" + n.key);
                    float[] tr = node.Triple(n.key);
                    for (int i = 0; i < 3; i++) CheckNum(tr[i], l.key + "/" + n.part + "/" + n.key);
                } else {
                    if ((n.key == "lines" || n.key == "glint") && !node.Has(n.key + "Strength")) continue;
                    CheckColour(node.Colour(n.key), l.key + "/" + n.part + "/" + n.key);
                }
            }
            if (l.riverKind.Count == 0 || l.roadKind.Count == 0) throw new Exception(l.key + " missing river/road kinds");
            foreach (var kv in l.riverKind) { CheckNum(kv.Value.Num("width"), l.key + "/river/" + kv.Key); if (kv.Value.Has("colour")) CheckColour(kv.Value.Colour("colour"), l.key + "/river/" + kv.Key); }
            foreach (var kv in l.roadKind) { CheckNum(kv.Value.Num("width"), l.key + "/road/" + kv.Key); if (kv.Value.Has("colour")) CheckColour(kv.Value.Colour("colour"), l.key + "/road/" + kv.Key); }
            if (l.riverOver.Count == 0) throw new Exception(l.key + " missing riverOver");
            foreach (var kv in l.riverOver) { if (string.IsNullOrEmpty(kv.Key)) throw new Exception(l.key + " empty riverOver key"); CheckColour(kv.Value, l.key + "/riverOver/" + kv.Key); }
            if (l.nameOver.Count == 0) throw new Exception(l.key + " missing nameOver");
            foreach (var kv in l.nameOver) { if (string.IsNullOrEmpty(kv.Key)) throw new Exception(l.key + " empty nameOver key"); CheckColour(kv.Value.Colour("colour"), l.key + "/nameOver/" + kv.Key); CheckNum(kv.Value.Num("strength"), l.key + "/nameOver/" + kv.Key); }
            if (l.water.Count == 0) throw new Exception(l.key + " missing water");
            foreach (var kv in l.water) { if (string.IsNullOrEmpty(kv.Key)) throw new Exception(l.key + " empty water key"); CheckColour(kv.Value, l.key + "/water/" + kv.Key); }
            if (l.biome.Count < 20) throw new Exception(l.key + " too few biomes: " + l.biome.Count);
            foreach (var kv in l.biome) CheckColour(kv.Value.Colour("colour"), l.key + "/biome/" + kv.Key);
        }
        int forms = 0, own = 0, coast = 0;
        foreach (var kv in t.forms) foreach (var fm in kv.Value) { forms++; if (fm.ownColour) own++; if (fm.coast) coast++; }
        Console.WriteLine($"{t.looks.Count} {t.grid} {forms} {own} {coast}");
    }
}
""".replace("NEEDS", rows)
    said = run_pure(f, program, "world_map_table_", extra=extra)
    if said is None:
        return []
    try:
        got = tuple(int(x) for x in said.split())
    except ValueError:
        return ["RM_WorldLookTable.Read: " + said]
    d = json.loads(f["sheets"])
    cells = [c for v in d["landmarks"].values() for c in v]
    expect = (len(looks(f)), d["grid"], len(cells), sum(1 for c in cells if c["keeps_own_colour"]), sum(1 for c in cells if c["coast"]))
    if got != expect:
        return ["RM_WorldLookTable.Read gave (looks, grid, forms, own, coast)=%s, expected %s" % (got, expect)]
    return []


def t_pictures_stand_upright(f):
    """The up of each picture runs north, its left lies west, and its size stays near, on every chart, up to latitude 53."""
    bad = []
    if "RM_NorthUp.Place(chart, p.x, p.y, p.z," not in f[LOOKS] or "e2 = -e2;" not in f[LOOKS]:
        bad.append("the ground or the landforms do not take the frame that runs north")
    said = run_pure(f, NORTH_UP, "world_map_north_")
    if said is None:
        return bad
    try:
        turn, small, big, cone = (float(x) for x in said.split())
    except ValueError:
        return bad + ["the charts: " + said]
    if turn > 0.5 or small < 0.6 or big > 1.7:
        bad.append("up to latitude 53 a picture turns by %.1f degrees from north, and its size runs from %.2f to %.2f" % (turn, small, big))
    return bad


def t_no_look_no_hole(f):
    bad = []
    fail = f[LOOKS].split("public static void Fail(Exception e)")[1].split("\n        }\n")[0]
    if "failed = RM_BiomesSettings.worldMapLook;" not in fail or "SetAllLayersDirty()" not in fail:
        bad.append("a look that fails does not bring today's look back")
    if "k == failed" not in f[LOOKS] or "if (look != null) { RM_WorldLooks.Fail(e); yield break; }" not in f[LOOK]:
        bad.append("a look that failed is tried again at each redraw")
    if 'Must(look.key, "Ground/RM_Rockland")' not in f[LOOKS]:
        bad.append("a ground with no picture has nothing to fall back on")
    return bad


def pictures():
    return sorted(glob.glob(os.path.join(PICS, "**", "*.dds"), recursive=True))


def t_pictures_can_be_read():
    """The real C# (RM_WorldLookTable.cs alone, compiled) reads each picture; numpy and PIL read it too."""
    files = pictures()
    if not files:
        return ["UNMEASURED: no picture on disk (a slim clone: scratch_clone.py shape . --media src/RimMandrake/BiomesShell)"]
    bad = []
    for p in files:
        with open(p, "rb") as fh:
            h = fh.read(128)
        height, width = struct.unpack("<II", h[12:20])
        mips = struct.unpack("<I", h[28:32])[0]
        if h[84:88] not in (b"DXT1", b"DXT5") or 2 ** (mips - 1) < max(width, height) // 4:
            bad.append("%s: kind %r, %d x %d, %d small copies" % (os.path.relpath(p, PICS), h[84:88], width, height, mips))
    from selftest_world_paths_drawn import _exec_scratch, _find_dotnet
    dotnet = _find_dotnet()
    if dotnet is None:
        return bad + ["UNMEASURED: no dotnet.exe"]
    base = _exec_scratch()
    os.makedirs(base, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="world_map_looks_", dir=base)
    try:
        shutil.copy2(os.path.join(SRC, TABLE), tmp)
        some = [p for p in files if "Ground" in p][:3] + [p for p in files if "Landforms" in p][:1] + [p for p in files if "Mountains" in p][:1]
        for i, p in enumerate(some):
            shutil.copy2(p, os.path.join(tmp, "%d.dds" % i))
        with open(os.path.join(tmp, "p.cs"), "w") as fh:
            fh.write('using System; using System.IO; using RimMandrake.Biomes;\nclass P { static void Main() { for (int i = 0; File.Exists(i + ".dds"); i++) { '
                     'var r = RM_DdsStats.Read(File.ReadAllBytes(i + ".dds"), 4); Console.WriteLine(FormattableString.Invariant('
                     '$"{r.mean[0]} {r.mean[1]} {r.mean[2]} {r.spread} {r.cellLight[1]} {r.cellLight[4]}")); } } }')
        with open(os.path.join(tmp, "p.csproj"), "w") as fh:
            fh.write('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net8.0</TargetFramework></PropertyGroup></Project>')
        r = subprocess.run([dotnet, "run", "--project", "p.csproj"], cwd=tmp, capture_output=True, text=True)
        if r.returncode:
            return bad + ["the reader does not compile or run: " + (r.stdout + r.stderr)[-600:]]
        rows = [[float(x) for x in l.split()] for l in r.stdout.splitlines() if l.strip()]
    finally:
        shutil.rmtree(tmp, True)
    import numpy as np
    from PIL import Image
    if len(rows) != len(some):
        return bad + ["the reader gave %d rows for %d pictures" % (len(rows), len(some))]
    for p, row in zip(some, rows):
        a = np.asarray(Image.open(p).convert("RGBA").transpose(Image.FLIP_TOP_BOTTOM), float) / 255
        n, light = a.shape[0] // 4, a[..., :3].mean(2)
        cell = [float((light * a[..., 3])[y * n:y * n + n, x * n:x * n + n].sum() / max(a[y * n:y * n + n, x * n:x * n + n, 3].sum(), 1e-9)) for y, x in ((0, 1), (1, 0))]
        if "Mountains" in p or "Landforms" not in p:
            if max(abs(row[i] - a[..., i].mean()) for i in range(3)) > 0.02:
                bad.append("%s: the C# reads the mean %s, PIL %s" % (os.path.relpath(p, PICS), row[:3], a[..., :3].mean((0, 1))))
        elif max(abs(row[4 + i] - cell[i]) for i in range(2)) > 0.04:
            bad.append("%s: the C# reads the light of cells %s, PIL %s" % (os.path.relpath(p, PICS), row[4:], cell))
    return bad


def t_dll_built_from_source():
    rows = [l.split() for l in read(DLL + ".srchash").splitlines() if l.strip()]
    with open(DLL, "rb") as fh:
        if [r[2] for r in rows if r[:2] == ["#", "dll:"]] != [hashlib.sha256(fh.read()).hexdigest()]:
            return ["the committed DLL is not the one its .srchash stamped"]
    have = {os.path.basename(r[1]): r[0] for r in rows if r[0] != "#"}
    bad = []
    for n in (LOOKS, TABLE, PATHS, MOD, LOOK, SEAS, NAMES, RUINLAY, RUINS):
        with open(os.path.join(SRC, n), "rb") as fh:
            if have.get(n) != hashlib.sha256(fh.read()).hexdigest():
                bad.append("the DLL was not built from this %s: run winbuild.py" % n)
    return bad


MUTANTS = (  # (the check that must go red, file, old, new)
    (t_one_choice_of_five, MOD, 'Scribe_Values.Look(ref worldMapLook, "worldMapLook", DefaultMapLook);', ""),
    (t_one_choice_of_five, MOD, 'WorldLookKey() => RM_BiomesSettings.worldMapLook + "/" + ', "WorldLookKey() => "),
    (t_one_choice_of_five, MOD, "&& ready)\n", ")\n"),
    (t_one_choice_of_five, "looks", '<look key="Chart"', '<look key="Relief"'),
    (t_a_look_is_data, LOOKS, 'if (!look.Has("paper"))', 'if (look.key != "Chart")'),
    (t_every_number_is_there, "looks", ' crisp="', ' crips="'),
    (t_every_number_is_there, "looks", "<foot ", "<feet "),
    (t_every_number_is_there, "looks", re.compile(r'(<over biome="RM_TheScald" colour="[^"]*") strength="[^"]*"'), r"\1"),
    (t_every_number_is_there, "looks", ' steamAtCoast="', ' steamCoast="'),
    (t_every_number_is_there, "looks", re.compile(r'(<boil\b[^>]*\bwater=")\d+,\d+,\d+"'), r'\g<1>92,162"'),
    (t_every_number_is_there, "looks", ' h3="', ' h9="'),
    (t_every_number_is_there, "looks", re.compile(r'<kind def="Creek" width="[^"]*"/>'), '<kind def="Creek"/>'),
    (t_every_number_is_there, "looks", 'bend="0.1"', 'bend="0.1f"'),
    (t_every_number_is_there, "looks", 'width="0.055"', 'width="0.055f"'),
    (t_every_number_is_there, "looks", 'cast="1.05,1,0.93"', 'cast="1.05,1"'),
    (t_table_reads_the_shipped_files, TABLE, 'l.riverOver[kn.Text("biome")]', 'l.riverOver[kn.Text("def")]'),
    (t_table_reads_the_shipped_files, TABLE, "Numbers(v, 255f)", "Numbers(v, 1f)"),
    (t_table_reads_the_shipped_files, TABLE, 'n.Attributes["own"].Value == "true"', 'n.Attributes["own"].Value == "True"'),
    (t_every_number_is_there, "looks", re.compile(r'<water def="RM_TheScald" colour="[^"]*"/>'), '<water def="RM_TheScald"/>'),
    (t_every_number_is_there, "looks", re.compile(r'<over biome="RM_Miasma" colour="[^"]*"/>'), '<over biome="RM_Miasma"/>'),
    (t_every_shader_gets_its_numbers, LOOKS, 'm.SetVector("_FootAt"', 'm.SetVector("_FootOf"'),
    (t_every_shader_gets_its_numbers, LOOKS, 'm.SetTexture("_Ground" + i, b.tex);', ""),
    (t_every_shader_gets_its_numbers, PATHS, 'm.SetVector("_Wear"', 'm.SetVector("_Worn"'),
    (t_every_shader_gets_its_numbers, "defs", "RM_WorldLookSea.frag.glsl", "RM_WorldLookSeas.frag.glsl"),
    (t_every_shader_gets_its_numbers, "RM_WorldLookGround.frag.glsl", "    vec4 _Snow;", "    vec4 _Color;\n    vec4 _Snow;"),
    (t_every_ground_has_a_colour, "looks", '<biome def="RM_TheForge"', '<biome def="RM_TheForges"'),
    (t_every_ground_has_a_colour, "looks", re.compile(r' *<biome def="RM_TheForge"[^/]*/>\n'), ""),
    (t_every_ground_has_a_colour, "looks", re.compile(r'<biome def="RM_TheForge" colour="[^"]*"'), '<biome def="RM_TheForge"'),
    (t_the_colours_follow_the_game, LOOKS, "1f - share + share * rock[i]", "1f - share + 0.5f * share * rock[i]"),
    (t_the_colours_follow_the_game, "RM_WorldLookGround.frag.glsl", "smoothstep(0.40, 0.72, amount)", "smoothstep(0.20, 0.72, amount)"),
    (t_the_colours_follow_the_game, "RM_WorldLookShared.glsl", "k = 0.58;", "k = 0.70;"),
    (t_the_colours_follow_the_game, "RM_WorldLookGround.frag.glsl", "vHigh.z * mist(p)", "0.5 * vHigh.z * mist(p)"),
    (t_only_the_chosen_look_is_loaded, LOOKS, "UnityEngine.Object.Destroy(p.tex)", "p.stats = null"),
    (t_only_the_chosen_look_is_loaded, LOOK, "if (!floor && look == null) RM_WorldLooks.Leave();", ""),
    (t_only_the_chosen_look_is_loaded, "composer", 'if shell.get("world_looks"):\n',
     'shutil.copytree(os.path.join(src_root, TIER_DIR, shell["source"], "Textures"), os.path.join(out, "Textures"))\n            if shell.get("world_looks"):\n'),
    (t_only_the_chosen_look_is_loaded, "manifest", '"entries": [', '"entries": [{"key": "Shell", "source": "BiomesShell", "wave": 0, "label": "Shell"},'),
    (t_no_flat_icon_on_a_look, "sheets", '"RUT_Lightfall"', '"RUT_NotLightfall"'),
    (t_no_flat_icon_on_a_look, "sheets", '"Pond"', '"NotPond"'),
    (t_a_held_look_stays_held, "composer", "for source, shipped in looks:", "for source, shipped in ():"),
    (t_no_icon_under_a_form, LOOKS, "|| !Draws(landmark.def);", "|| true;"),
    (t_no_icon_under_a_form, LOOKS, "Chosen() == null || !Draws(landmark.def)", "!Draws(landmark.def)"),
    (t_no_icon_under_a_form, LOOKS, "if (!(layer is WorldDrawLayer_Landmarks))  ", "if (layer != null)  "),
    (t_no_icon_under_a_form, LOOKS, "c = Color.Lerp(c, new Color(mean[0] * tone.x, mean[1] * tone.y, mean[2] * tone.z), al);", ""),
    (t_a_form_takes_the_colour_of_its_land, "looks", 'land="0.85"', 'land="0.35"'),
    (t_a_form_takes_the_colour_of_its_land, LOOKS, "LandAt(grounds[g.biome[t]], high[t], look, hills, mountains)", "grounds[g.biome[t]].shown"),
    (t_landforms_are_the_sheets, "sheets", '"cell": 3', '"cell": 16'),
    (t_landforms_are_the_sheets, "manifest", '"world_looks"', '"world_look"'),
    (t_one_mountain_stands_over_all, "looks", re.compile(r" *<summit [^/]*/>\n"), ""),
    (t_one_mountain_stands_over_all, "looks", '<summit from="3000"', '<summit from="2300"'),
    (t_one_mountain_stands_over_all, LOOKS, 'f.Num("gain"), 0f));       // w = 0', 'f.Num("gain"), g.tile * g.radius));       // w = 0'),
    (t_one_mountain_stands_over_all, LOOKS, " + BuildSummits(g, look, mine);", ";"),
    (t_one_mountain_stands_over_all, LOOKS, "summitQueue = 3543", "summitQueue = 3530"),
    (t_one_mountain_stands_over_all, LOOKS, "SummitCells = 8", "SummitCells = 2"),
    (t_no_wheel_lies_on_the_planet, "looks", "<summit ", '<city biome="RM_RustCathedral"/><summit '),
    (t_the_cathedral_is_looted_land, "looks", re.compile(r" *<ruins [^/]*/>\n"), ""),
    (t_the_cathedral_is_looted_land, "looks", ' mount="1.1"', ' mount="7.1"'),
    (t_the_cathedral_is_looted_land, LOOKS, "BuildRuins(g, look, grounds, tris, mine) + ", ""),
    (t_the_cathedral_is_looted_land, LOOKS, "if (ruinsOn != null && ruinsOn[t]", "if (false && ruinsOn[t]"),
    (t_the_cathedral_is_looted_land, RUINLAY, "ruinQueue = 3511", "ruinQueue = 3507"),
    (t_the_cathedral_is_looted_land, RUINLAY, "new Vector4(0f, 1f, f.Num(\"gain\"), 0f)", "new Vector4(0f, 1f, f.Num(\"gain\"), g.tile * g.radius)"),
    (t_the_cathedral_is_looted_land, "effects", "<li>RM_TheForge</li>", "<li>RM_TheForge</li><li>RM_RustCathedral</li>"),
    (t_the_ruins_are_the_accepted_ones, RUINS, 'C("piece", "spiral", 3f)', 'C("piece", "spiral", 2f)'),
    (t_the_ruins_are_the_accepted_ones, RUINS, "0.42, 1.04)", "0.42, 2.04)"),
    (t_the_ruins_are_the_accepted_ones, RUINS, "s[b].Key.CompareTo(s[a].Key)", "s[a].Key.CompareTo(s[b].Key)"),
    (t_the_map_builder_says_what_a_tile_holds, RUINS, "=> ask != null ?", "=> ask == null && layer == null ?"),
    (t_the_map_builder_says_what_a_tile_holds, RUINS, "RimMandrake.RustCathedral.City.RM_CityWorld", "RimMandrake.RustCathedral.City.RM_CityWorlds"),
    (t_every_number_is_there, "looks", ' calm="', ' calmed="'),
    (t_every_shader_gets_its_numbers, RUINLAY, 'm.SetVector("_Iron"', 'm.SetVector("_Irons"'),
    (t_the_mount_stands_on_the_hub, TABLE, "if (row.Count > most)", "if (row.Count > 0)"),
    (t_the_mount_stands_on_the_hub, TABLE, "depth[t] == depth[hub] && t < hub", "depth[t] == depth[hub]"),
    (t_the_mountain_keeps_its_size, "looks", 'size="4.4" atX', 'size="9" atX'),
    (t_the_mountain_keeps_its_size, "looks", 'gain="1"/>', 'gain="1" growMost="3.5"/>'),
    (t_the_mountain_keeps_its_size, LOOKS, 'size = f.Num("size") * g.tile, strength', 'size = f.Num("size") * g.tile * Find.WorldCameraDriver.altitude / 300f, strength'),
    (t_the_mountain_keeps_its_size, LOOKS, "        static string BuildSummits(", "        static void SummitPrefix() { }\n        static string BuildSummits("),
    (t_one_mountain_stands_over_all, LOOKS, "g.layer[i].elevation >= from", "g.high[i] >= 4"),
    (t_coastal_landform_tangent_frame, LOOKS,
     "toSea -= Vector3.Dot(toSea, up) * up;\n                if (toSea.sqrMagnitude > 1e-9f)                  // its bottom edge looks to the sea\n                {\n                    e2 = toSea.normalized;",
     "if (toSea.sqrMagnitude > 1e-9f)                  // its bottom edge looks to the sea\n                {\n                    e2 = (toSea - Vector3.Dot(toSea, up) * up).normalized;"),
    (t_pictures_stand_upright, TABLE, "v = -up * c;", "v = up * c;"),
    (t_pictures_stand_upright, TABLE, "u = east * c;", "u = -east * c;"),
    (t_pictures_stand_upright, TABLE, "Cone = 0.92", "Cone = 0.20"),
    (t_pictures_stand_upright, LOOKS, "e2 = -e2;", ""),
    (t_no_look_no_hole, LOOK, "RM_WorldLooks.Fail(e); yield break;", "yield break;"),
)


def same_rock(look, one, two):
    """The planted fault: in this look the first biome takes the rock of the second."""
    def plant(text):
        head, tail = text.split('<look key="%s"' % look, 1)
        row = lambda b: re.search(r'<biome def="%s"[^>]*/>' % b, tail).group(0)
        rock = re.search(r' rock="[^"]*" rockMix="[^"]*"', row(two)).group(0)
        return head + '<look key="%s"' % look + tail.replace(row(one), re.sub(r' rock="[^"]*" rockMix="[^"]*"', rock, row(one)), 1)
    return plant


APART = (  # (what is planted, the change of looks.xml, what the check must say)
    ("the Blue Desert and the Umbra with one rock", same_rock("Orbit", "RM_BlueDesert", "RUT_Umbra"), ("Orbit: RM_BlueDesert and RUT_Umbra look alike on mountains", "on large hills")),
    ("the same in the chart", same_rock("Chart", "RM_BlueDesert", "RUT_Umbra"), ("Chart: RM_BlueDesert and RUT_Umbra look alike on mountains",)),
    ("the Long Shade in the rock of the Stillsand", same_rock("Relief", "RM_LongShade", "RM_Stillsand"), ("Relief: RM_LongShade and RM_Stillsand look alike on large hills",)),
    ("the Umbra on the ground of the Blue Desert", lambda s: s.replace('<biome def="RUT_Umbra"', '<biome def="RUT_Umbra" tint="85,128,158" mix="1"', 1),
     ("Orbit: RM_BlueDesert and RUT_Umbra look alike on flat land",)),
    ("the Sump of 2026-12-30 beside the Abyss, two dark grounds 9.2 apart", lambda s: s.replace(' tint="158,126,84" mix="0.5"', "", 1),
     ("Relief: RM_Abyss and RM_TheSump look alike on flat land",)),
    ("the Rust Cathedral in the rock of the Contagion, which it does not touch", same_rock("Orbit", "RM_RustCathedral", "RM_Contagion"), ()),
)


def t_look_alikes_are_seen(f):
    """Two biomes that touch and share a rock or a ground are reported by name; two that never touch may share one."""
    bad = []
    for what, plant, said in APART:
        looks = plant(f["looks"])
        if looks == f["looks"]:
            bad.append("%s: the fault changes nothing, update it" % what)
        got = t_two_biomes_that_touch_are_told_apart(dict(f, looks=looks))
        bad += ["%s: nothing says %r" % (what, w) for w in said if not any(w in g for g in got)]
        if not said and got:
            bad.append("%s: reported (%s)" % (what, got[0]))
    return bad


def t_weave_is_seen():
    """The live proof reads a planet with one dark dot for each tile as woven, and the same planet without the dots as not."""
    import numpy as np
    from PIL import Image
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    mod = importlib.import_module("prove_world_map_looks_live")
    high, wide = 1200, 1600
    y, x = np.indices((high, wide)).astype(float)
    rough = np.random.default_rng(7).normal(size=(high, wide))
    f = np.hypot(np.fft.fftfreq(high)[:, None], np.fft.fftfreq(wide))
    rough = np.fft.ifft2(np.fft.fft2(rough) * np.exp(-2 * (np.pi * 2.5 * f) ** 2)).real
    land = 140 + 22 * rough / rough.std()                                       # ground as rough as the drawn one
    tile = 2.62 * (high / 2) / (np.tan(np.radians(10)) * 900)
    dots = np.cos(2 * np.pi * x / tile) + np.cos(2 * np.pi * (x / 2 + y * 0.866) / tile) + np.cos(2 * np.pi * (x / 2 - y * 0.866) / tile)
    bad = []
    with tempfile.TemporaryDirectory() as tmp:
        for name, strength, woven in (("plain", 0, False), ("woven", 14, True), ("one flat colour", None, False)):
            p, a = os.path.join(tmp, "p.png"), land * 0 + 120 if strength is None else land - strength * dots
            Image.fromarray(np.clip(a, 0, 255).astype("uint8")).save(p)
            d = mod.weave(p)
            if d is None or (d < mod.WEAVE if woven else d > mod.NO_WEAVE):
                bad.append("a %s planet reads %s" % (name, d))
    return bad


def t_live_proof_exits_unmeasured():
    """prove_world_map_looks_live.py exits 2 (UNMEASURED), never crashes or passes, on no game/world/places/disconnect."""
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    mod = importlib.import_module("prove_world_map_looks_live")

    class FakeGameSays(RuntimeError):
        pass

    class FakeTile:
        __slots__ = ("biome", "hills", "heat")

        def __init__(self, biome):
            self.biome, self.hills, self.heat = biome, 1, 20.0

        def line(self):
            return self.biome

    def run_case(name, *, enter_err=None, info_err=None, look_err=None, world_err=None,
                 choose_err_on=None, restore_err=None, tile_count=12000, biomes=None,
                 extra_args=(), expect_rc=2, expect_restore=None, near=lambda t: ()):
        chosen = ["LowSun"]
        choose_calls = []
        biomes = biomes or {}
        tile_cache = {i: FakeTile(biomes.get(i, "TemperateForest")) for i in range(tile_count)}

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
                    if world_err:
                        raise FakeGameSays(world_err)
                    return {"tilesCount": tile_count}
                if tool == "jawa/static_call":
                    method = params.get("method")
                    if method == "Info":
                        if info_err:
                            raise FakeGameSays(info_err)
                        cur = chosen[0]
                        if cur == "Today":
                            return {"result": "busy=False chosen=Today drawn=Today loaded=none pictures=0 materials=0 | ok"}
                        return {"result": "busy=False chosen=%s drawn=%s loaded=%s pictures=8 materials=4 | ok" % (cur, cur, cur)}
                    if method == "Choose":
                        target = params.get("args", "")
                        choose_calls.append(target)
                        if choose_err_on and target == choose_err_on:
                            raise FakeGameSays("bridge closed on %s" % target)
                        if restore_err and len(choose_calls) > 1 and target == "LowSun":
                            raise FakeGameSays(restore_err)
                        chosen[0] = target
                        return {"result": "ok"}
                    return {"result": "ok"}
                return {}

            def tiles(self, ids):
                return {i: tile_cache[i] for i in ids}

            def look(self, tile=None, altitude=None, select=True):
                if look_err:
                    raise FakeGameSays(look_err)
                if tile is not None and tile not in tile_cache:
                    raise FakeGameSays("tile %d out of range" % tile)

            def picture(self, path):
                return path

        fake_game = types.ModuleType("game")
        fake_game.GameSays = FakeGameSays
        fake_game.Game = FakeGame
        fake_game.use_game = lambda _name: None

        saved_game = sys.modules.get("game")
        saved_argv = sys.argv
        saved_sleep, saved_change, saved_middle, saved_weave, saved_planet = mod.time.sleep, mod.change, mod.middle, mod.weave, mod.of_planet
        try:
            if near is not None:                          # None: a planet of a size whose neighbours nobody exported
                mod.of_planet = lambda tiles: (types.SimpleNamespace(tiles=tiles, near=near), ("RM_TheScald",))
            sys.modules["game"] = fake_game
            mod.time.sleep = lambda _s: None
            mod.change = lambda _a, _b, _p=0.5: 10.0
            mod.middle = lambda _a, _b: 0.0
            mod.weave = lambda _p: 0.0
            with tempfile.TemporaryDirectory() as tmp:
                sys.argv = ["prove_world_map_looks_live.py", "--game", "fake", "--pictures", tmp, "--looks", "Orbit", *extra_args]
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rc = mod.main()
            if rc != expect_rc:
                return "%s returned %r instead of %r" % (name, rc, expect_rc)
            if expect_restore is True and (not choose_calls or choose_calls[-1] != "LowSun"):
                return "%s did not restore original look LowSun (calls=%r)" % (name, choose_calls)
            if expect_restore is False and "LowSun" in choose_calls:
                return "%s restored LowSun despite --stay (calls=%r)" % (name, choose_calls)
            return None
        except BaseException as e:
            return "%s crashed with %s: %s" % (name, type(e).__name__, e)
        finally:
            sys.argv = saved_argv
            mod.time.sleep, mod.change, mod.middle, mod.weave, mod.of_planet = saved_sleep, saved_change, saved_middle, saved_weave, saved_planet
            if saved_game is None:
                sys.modules.pop("game", None)
            else:
                sys.modules["game"] = saved_game

    our_planet = {4380: "RM_TheScald", 11922: "RM_FeverWood"}
    cases = (
        run_case("no-game", enter_err="no game answers"),
        run_case("no-world-look", look_err="no world loaded", restore_err="no world loaded"),
        run_case("no-world-info", world_err="no world loaded", restore_err="no world loaded"),
        run_case("small-planet", tile_count=10),
        run_case("planet-without-places", tile_count=12000, biomes={}),
        run_case("mid-run-disconnect", biomes=our_planet, choose_err_on="Orbit", restore_err="bridge closed"),
        run_case("happy-path-restores-choice", biomes=our_planet, expect_rc=0, expect_restore=True),
        run_case("planet-of-an-unknown-size", biomes=our_planet, near=None, expect_restore=True),
        run_case("a-pair-that-is-not-listed", biomes=our_planet, near=lambda t: (t - 1, t + 1) if t == 11922 else (11922,) if abs(t - 11922) == 1 else (), expect_rc=1),
        run_case("pictures-of-a-border", biomes=our_planet, near=lambda t: (t + 1,), extra_args=("--borders", "17"), expect_rc=0, expect_restore=True),
        run_case("stay-keeps-last-look", biomes=our_planet, extra_args=("--stay",), expect_rc=0, expect_restore=False),
    )
    return [err for err in cases if err]


def main():
    f = load()
    checks = (t_one_choice_of_five, t_a_look_is_data, t_every_number_is_there, t_table_reads_the_shipped_files, t_every_shader_gets_its_numbers, t_every_ground_has_a_colour,
              t_the_colours_follow_the_game, t_only_the_chosen_look_is_loaded, t_a_held_look_stays_held, t_landforms_are_the_sheets, t_no_flat_icon_on_a_look, t_no_icon_under_a_form, t_a_form_takes_the_colour_of_its_land, t_one_mountain_stands_over_all, t_the_mountain_keeps_its_size, t_no_wheel_lies_on_the_planet, t_the_cathedral_is_looted_land, t_the_ruins_are_the_accepted_ones, t_the_map_builder_says_what_a_tile_holds, t_the_mount_stands_on_the_hub, t_coastal_landform_tangent_frame, t_pictures_stand_upright, t_no_look_no_hole)
    bad = ([(c.__name__, w) for c in checks for w in c(f)]
           + [("t_dll_built_from_source", w) for w in t_dll_built_from_source()]
           + [("t_weave_is_seen", w) for w in t_weave_is_seen()]
           + [("t_live_proof_exits_unmeasured", w) for w in t_live_proof_exits_unmeasured()])
    if pictures():
        said = t_two_biomes_that_touch_are_told_apart(f)
        bad += [("t_two_biomes_that_touch_are_told_apart", w) for w in said] + ([("t_look_alikes_are_seen", w) for w in t_look_alikes_are_seen(f)] if not said else [])
    else:
        print("t_two_biomes_that_touch_are_told_apart: UNMEASURED: no picture on disk (a slim clone: scratch_clone.py shape . --media src/RimMandrake/BiomesShell)")
    said = t_pictures_can_be_read() + t_nothing_on_the_cathedral_shines()
    bad += [("t_pictures_can_be_read", w) for w in said if not w.startswith("UNMEASURED")]
    for w in said:
        if w.startswith("UNMEASURED"):
            print("t_pictures_can_be_read: " + w)
    if not bad:
        def planted(fault):
            check, name, old, new = fault
            mutated = old.sub(new, f[name]) if isinstance(old, re.Pattern) else f[name].replace(old, new)
            if mutated == f[name]:
                return "%s: %r is not in the file: update the fault" % (name, old)
            return None if check(dict(f, **{name: mutated})) else "%s stays green with a fault in %s (%r)" % (check.__name__, name, old)
        with concurrent.futures.ThreadPoolExecutor(4) as pool:          # the faults that compile C# wait for the compiler most of the time
            bad += [("mutants", w) for w in pool.map(planted, MUTANTS) if w]
    for n, w in bad:
        print("FAIL %s: %s" % (n, w))
    print("RESULT: %s (%d checks, %d planted faults)" % ("FAIL" if bad else "PASS", len(checks) + 6, len(MUTANTS) + len(APART)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
