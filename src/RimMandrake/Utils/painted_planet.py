#!/usr/bin/env python3
"""painted_planet.py - the painted planet of main under every small list: builds the mod PaintedPlanet and puts it into a game. No AI.

    painted_planet.py build   [--repo R] [--ref origin/main]              build it (or find it built) -> its folder
    painted_planet.py install <game Mods folder> <ModsConfig.xml> [...]   build it, put it into the game, name it in the list
    painted_planet.py refresh <game Mods folder> <ModsConfig.xml> [...]   the same, for a list that names it already; any other list stays
    painted_planet.py check   <ModsConfig.xml>                            0 the list shows the planet, 1 it does not, 3 it could not be read

Page: design/specs/2026-12-31-planet-in-every-walk/boundary.md. The user, 2026-12-31: "Can I ask you simply to push the currently best worldmap
to main so I could review it in any future game I happen to be in? We need to skip all this "preparing a walk for you" waiting."

Everything is read from the git ref, never from a working tree. The build is kept by the hash of the files that it is made of, so a start with
nothing new on main builds nothing and copies nothing. The switch: RM_PAINTED_PLANET=0 in the environment puts it into no list.
"""
import argparse
import gzip
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.parse
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (HERE, os.path.join(HERE, "maptable")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

PID = "mandrake.rm.paintedplanet"
WHOLE = "mandrake.rm.biomes"                # Baroque Biomes brings the world map code itself, and a debug colony in it stands on a random planet all the same
ALONE = "WithoutBaroqueBiomes/"             # the parts that Baroque Biomes brings; LoadFolders.xml takes them in a list without it
FOLDER = "PaintedPlanet"
# danger: a git or a copy that hangs holds the game of a run for ever. The longest copy measured took under 10 s.
HANGS_S = 1800
RM, UTINNI, SW = "src/RimMandrake/", "src/RimUtinni/UtinniPatches/", "src/RimStarWars/SWBestiary/"
SHELL, SEAS, ICONS = RM + "BiomesShell/", RM + "TerminalBiomes/", "src/RimUtinni/AshkarrLandmarkArt/"
CANON = "infrastructure/state/canon.yml"
LANDFORMS = "design/specs/2026-12-29-world-map-look/landform_sheets.json"
LOOK = "Orbit"                              # RM_BiomesSettings.DefaultMapLook; a look without its pictures shows grey in Mod Settings
COPIED = [                                  # (the path on main, its place in the mod)
    (RM + FOLDER + "/About/", "About/"), (RM + FOLDER + "/Assemblies/", "Assemblies/"),
    (SHELL + "Assemblies/", ALONE + "Assemblies/"), (SHELL + "WorldNames/", "WorldNames/"), (SHELL + "WorldLooks/looks.xml", "WorldLooks/looks.xml"),
    (SHELL + "Textures/World/Looks/" + LOOK + "/", "WorldLooks/" + LOOK + "/"),
    (SEAS + "1.7/", "1.7/"), (SEAS + "Defs/AsteroidLine/", ALONE + "Defs/AsteroidLine/"),
    (UTINNI + "Defs/WorldMap/RUT_SettlementLooks.xml", "Defs/RUT_SettlementLooks.xml"), (SW + "Defs/DonorPackPort/RSW_SarlaccMarks.xml", "Defs/RSW_SarlaccMarks.xml"),
    (ICONS + "Patches/", "Patches/"),
]
PICTURES = re.compile(r"^src/(?:RimMandrake|RimUtinni|RimStarWars)/(\w+)/(Textures/World/.+\.(?:png|dds|jpg))$")
NO_PICTURES = {"Repaint", "BiomesShell"}    # Repaint replaces pictures of the game; the looks of the shell are copied above
DEFS = re.compile(r"^src/(?:RimMandrake|RimUtinni|RimStarWars)/\w+/(?:\w+/)?Defs/(?:BiomeDefs|TileMutatorDefs|LandmarkDefs|FactionDefs|MarkedPlaces|RetiredMutatorPorts|WorldMap)/.+\.xml$"
                  r"|^src/RimStarWars/SWBestiary/Defs/DonorPackPort/RSW_DonorPack_(?:Sarlacc|WildPlantMutators)\.xml$")
OURS = re.compile(r"^(?:[A-Z]{2,5})_")      # RM_Dune is ours or another mod's; the game's own names have no such start
BIOME_KEEPS = ("label", "description", "texture", "isWaterBiome", "isBackgroundBiome", "impassable", "canBuildBase", "canAutoChoose", "allowRoads", "allowRivers",
               "isExtremeBiome", "hasVirtualPlants", "movementDifficulty", "settleWarning", "allowPollution", "constantOutdoorTemperature")
MUTATOR_KEEPS = ("label", "description", "categories", "displayPriority", "priority", "hillinessLabel")
LANDMARK_KEEPS = ("label", "description", "iconTexturePath", "atlasSize", "drawScale", "drawType", "coastRotateMode", "drawAboveRoads", "category")
PEOPLE_KEEPS = ("label", "fixedName", "description", "pawnSingular", "pawnsPlural", "leaderTitle", "factionIconPath", "colorSpectrum")


class Refused(Exception):
    """The mod cannot be built, by name of the cause."""


def esc(s):
    return urllib.parse.quote(s, safe="-_.~")


# ------------------------------------------------------------------------------------------------ main, read through git
class Main(object):
    """The files of one git ref."""

    def __init__(self, repo, ref):
        self.repo, self.ref = repo, ref
        out = self._git("ls-tree", "-r", "-z", ref)
        self.blob = {}
        for row in out.decode("utf-8", "replace").split("\0"):
            if row:
                head, path = row.split("\t", 1)
                self.blob[path] = head.split()[2]

    def _git(self, *a):
        r = subprocess.run(["git", "-C", self.repo, *a], capture_output=True, timeout=HANGS_S)
        if r.returncode:
            raise Refused("git %s in %s: %s" % (a[0], self.repo, r.stderr.decode("utf-8", "replace").strip()))
        return r.stdout

    def read(self, path):
        if path not in self.blob:
            raise Refused("%s has no file %s" % (self.ref, path))
        return self._git("cat-file", "blob", self.blob[path])

    def under(self, place):
        return [p for p in self.blob if p == place or (place.endswith("/") and p.startswith(place))]

    def write(self, pairs, out):
        """[(path on main, place below out)]: many files at one call of git."""
        want = {}
        for p, t in pairs:
            want.setdefault(p, []).append(t)
        names = sorted(want)
        for i in range(0, len(names), 400):
            with tarfile.open(fileobj=io.BytesIO(self._git("archive", "--format=tar", self.ref, "--", *names[i:i + 400]))) as tar:
                for m in tar:
                    if m.isfile():
                        data = tar.extractfile(m).read()
                        for t in want[m.name]:
                            t = os.path.join(out, t)
                            os.makedirs(os.path.dirname(t), exist_ok=True)
                            with open(t, "wb") as f:
                                f.write(data)


def copies(main):
    """[(path on main, place in the mod)] of each file that goes in as it is."""
    out = []
    for place, to in COPIED:
        found = main.under(place)
        if not found:
            raise Refused("%s has nothing at %s" % (main.ref, place))
        out += [(p, to + p[len(place):] if place.endswith("/") else to) for p in found if not p.endswith((".srchash", ".pdb"))]
    for p in main.blob:
        m = PICTURES.match(p)
        if m and m.group(1) not in NO_PICTURES:
            out.append((p, m.group(2)))
    return out


def planet_save(main):
    m = re.search(r"^\s*start_savegame:\s*(\S+)", main.read(CANON).decode("utf-8"), re.M)
    if not m:
        raise Refused("%s names no planet.start_savegame" % CANON)
    return "world/" + m.group(1)


def key_of(main):
    """The hash of all that the mod is made of."""
    h = hashlib.sha256()
    used = [p for p, _ in copies(main)] + [p for p in main.blob if DEFS.match(p) or re.match(r"^world/map_table/[^/]+/states\.txt\.gz$", p)]
    used += [LANDFORMS, planet_save(main), RM + FOLDER + "/labels_of_other_mods.json"]
    for p in sorted(set(used)):
        if p not in main.blob:
            raise Refused("%s has no file %s" % (main.ref, p))
        h.update(("%s %s\n" % (p, main.blob[p])).encode())
    for f in (__file__, *(os.path.join(HERE, x) for x in ("biomes_compose.py", "short_hash.py", "worldgeom.py", "maptable/carry.py", "maptable/offline.py", "maptable/planet.py"))):
        with open(f, "rb") as fh:
            h.update(fh.read())
    return h.hexdigest()[:16]


# ------------------------------------------------------------------------------------------------ the planet of the save
def planet_lines(text, known, near):
    """The lines of Planet/planet.txt (PlanetFile.cs) from the text of a save. known: {"biomes"|"rivers"|"roads"|"mutators": names}."""
    import offline
    import planet as P
    a, b = offline.surface(text)
    s = text[a:b]
    biome = {h: n for n, h in offline.assign_short_hashes(known["biomes"]).items()}
    st = offline.state(text, near, {k: known[k] for k in ("rivers", "roads", "mutators")})
    col = {f: offline.unpack(s, "tile%sDeflate" % f, k) for f, k in
           (("Biome", "H"), ("Elevation", "H"), ("Hilliness", "B"), ("Temperature", "H"), ("Rainfall", "H"), ("Swampiness", "B"), ("Pollution", "H"))}
    n = len(col["Biome"])
    strange = sorted({h for h in col["Biome"] if h not in biome} | {x for f in ("rivers", "roads") for v in st[f].values() for x in v.values() if isinstance(x, int)}
                     | {x for v in st["mutators"].values() for x in v if isinstance(x, int)})
    if strange:
        raise Refused("the planet holds %d def(s) that no list of its tiles names (short hashes %s): dump it with the Map Table into world/map_table/" % (len(strange), strange[:8]))
    out = []
    for t in range(n):
        out.append("tile|" + P.Tile(t, biome[col["Biome"][t]], col["Elevation"][t] - 8192, col["Hilliness"][t], round(col["Temperature"][t] / 10 - 300, 1), col["Rainfall"][t],
                                    round(col["Swampiness"][t] / 255, 4), round(col["Pollution"][t] / 65535, 5), st["dist"][t], st["rivers"].get(t), st["roads"].get(t),
                                    st["mutators"].get(t), st["landmark"].get(t), st["region"][t]).line())
    return out + things(text)


def things(text):
    """The lines of the lands, the peoples, the towns and the asteroids."""
    import carry
    import html
    out = []
    get = lambda own, tag, other="": html.unescape((re.search(r"<%s>([^<]*)</%s>" % (tag, tag), own) or [None, other])[1])
    a, b = carry.block(text, "features")
    for _, own in carry.entries(re.sub(r"^<features>\s*|\s*</features>$", "", text[a:b])):
        if get(own, "layer", "PlanetLayer_0") == "PlanetLayer_0":
            x, y, z = (float(v) for v in get(own, "drawCenter").strip("()").split(","))
            out.append("region|%s|%s|%s|%r|%r|%r|%s|%s" % (get(own, "uniqueID"), esc(get(own, "def")), esc(get(own, "name")), x, y, z, get(own, "drawAngle", "0"), get(own, "maxDrawSizeInTiles", "0")))
    i = text.index("<allFactions>")
    people = {}
    for _, own in carry.entries(text[i:text.index("</allFactions>", i)]):
        people["Faction_" + get(own, "loadID", "0")] = (get(own, "def"), get(own, "name"), get(own, "colorFromSpectrum", "0"))
    a, b = carry.block(text, "worldObjects")
    lived, towns, rocks = set(), [], []
    for _, own in carry.entries(re.sub(r"^<worldObjects>\s*|\s*</worldObjects>$", "", text[a:b])):
        kind, tile = get(own, "def"), get(own, "tile").split(",")
        if kind == "Settlement" and tile[1:] in ([], ["0"]):
            who = people.get(get(own, "faction"))
            if who and who[0] != "PlayerColony" and who[1]:
                lived.add(who)
                towns.append("town|%s|%s|%s" % (tile[0], esc(who[0]), esc(get(own, "nameInt"))))
        elif tile[1:] == ["1"] and get(own, "isGeneratedLocation") == "True":
            rocks.append("rock|%s|%s|%s|%s" % (tile[0], esc(kind), esc(get(own, "nameInt")), esc(get(own, "preciousResource"))))
    return out + ["people|%s|%s|%s" % (esc(d), esc(n), c) for d, n, c in sorted(lived)] + towns + rocks


def names_of(lines):
    """{field: names} of the tile lines of a dump."""
    import offline
    import planet as P
    tiles = [P.Tile.parse(l) for l in lines if l.strip()]
    out = offline.known_names(tiles)
    out["biomes"] = {t.biome for t in tiles}
    out["landmarks"] = {t.landmark[0] for t in tiles if t.landmark}
    return out


# ------------------------------------------------------------------------------------------------ the defs that the planet needs, without their mods
def read_defs(main):
    """({(kind, defName): node}, {(kind, Name): node}) of our defs of the world map."""
    defs, parents = {}, {}
    for p in sorted(q for q in main.blob if DEFS.match(q)):
        try:
            root = ET.fromstring(main.read(p))
        except ET.ParseError as e:
            raise Refused("%s does not read: %s" % (p, e))
        for el in root:
            if el.get("Name"):
                parents[(el.tag, el.get("Name"))] = el
            if (el.findtext("defName") or "").strip() and (el.get("Abstract") or "").lower() != "true":
                defs.setdefault((el.tag, el.findtext("defName").strip()), el)
    return defs, parents


def field(el, name, parents):
    """The field of a def, or of the nearest of its parents that has it."""
    seen = 0
    while el is not None and seen < 20:
        if el.find(name) is not None:
            return el.find(name)
        el, seen = parents.get((el.tag, el.get("ParentName"))), seen + 1
    return None


def bare(el, kind, keeps, parents, parent=None):
    """A def of `kind` with the fields of `keeps` alone, so that no other mod is asked for anything."""
    out = ET.Element(kind, {"ParentName": parent} if parent else {})
    ET.SubElement(out, "defName").text = el.findtext("defName").strip()
    for name in keeps:
        f = field(el, name, parents)
        if f is not None:
            f = ET.fromstring(ET.tostring(f))
            f.attrib.clear()
            f.tail = None
            out.append(f)
    return out


def sub(el, text):
    el.extend(ET.fromstring("<x>%s</x>" % text))


def extensions(el, parents):
    """The world map's own extension of a def (RM_MarkedAs)."""
    m = field(el, "modExtensions", parents)
    return [] if m is None else [x for x in m if (x.get("Class") or "").startswith("RimMandrake.Biomes.")]


def words(name):
    return re.sub(r"(?<=[a-z])(?=[A-Z])|_", " ", OURS.sub("", name)).strip().lower()


def stubs(need, defs, parents, labels):
    """(the Defs node, the names that no source of ours has words for). need: {"biomes", "mutators", "landmarks", "peoples"}: names that stand on the planet."""
    root, silent = ET.Element("Defs"), []

    def source(kind, name):
        el = defs.get((kind, name))
        if el is None:
            el = ET.Element(kind)
            ET.SubElement(el, "defName").text = name
            ET.SubElement(el, "label").text = labels.get(name) or words(name)
            if name not in labels:
                silent.append(name)
        return el

    for name in sorted(n for n in need["biomes"] if OURS.match(n)):
        src = source("BiomeDef", name)
        el = bare(src, "BiomeDef", BIOME_KEEPS, parents)
        if el.find("texture") is None:
            raise Refused("the biome %s has no picture for the world map in our defs" % name)
        # a bare plain of sand under a clear sky, for a colony that stands on a land whose mod is not in the list
        sub(el, "<workerClass>BiomeWorker_Desert</workerClass><generatesNaturally>false</generatesNaturally><forageability>0</forageability>"
                "<baseWeatherCommonalities><Clear>1</Clear></baseWeatherCommonalities><terrainsByFertility><li><terrain>Sand</terrain><min>-999</min><max>999</max></li></terrainsByFertility>")
        root.append(el)
    mutators = {n for n in need["mutators"] if OURS.match(n)}
    marks = sorted(n for n in need["landmarks"] if OURS.match(n))
    for name in marks:
        m = field(source("LandmarkDef", name), "mutatorChances", parents)
        mutators |= {c.tag for c in (m if m is not None else ()) if OURS.match(c.tag) and ("TileMutatorDef", c.tag) in defs}
    for name in sorted(mutators):
        src = source("TileMutatorDef", name)
        el = bare(src, "TileMutatorDef", MUTATOR_KEEPS, parents)
        for d in el.findall("description"):
            if "{" in (d.text or ""):
                el.remove(d)                    # its words are filled in by code that is not here
        more = extensions(src, parents)
        if more:
            ET.SubElement(el, "modExtensions").extend(more)
        root.append(el)
    for name in marks:
        src = source("LandmarkDef", name)
        el = bare(src, "LandmarkDef", LANDMARK_KEEPS, parents)
        if el.find("iconTexturePath") is None:
            ET.SubElement(el, "iconTexturePath").text = "World/Landmarks/Ruins"
        m, chances = field(src, "mutatorChances", parents), ET.SubElement(el, "mutatorChances")
        for c in (m if m is not None else ()):
            if not OURS.match(c.tag) or c.tag in mutators:
                n = ET.SubElement(chances, c.tag, {"Required": "True"} if (c.get("Required") or "").lower() == "true" else {})
                n.text = (c.text or "").strip() or None
        ET.SubElement(el, "commonality").text = "0"
        more = extensions(src, parents)
        if more:
            ET.SubElement(el, "modExtensions").extend(more)
        root.append(el)
    for name in sorted(n for n in need["peoples"] if OURS.match(n)):
        src = source("FactionDef", name)
        el = bare(src, "FactionDef", PEOPLE_KEEPS, parents, "OutlanderFactionBase")
        # for the map alone: no raid, no caravan and no visitor comes from a people that the list does not load
        sub(el, "<requiredCountAtGameStart>0</requiredCountAtGameStart><maxConfigurableAtWorldCreation>0</maxConfigurableAtWorldCreation><fixedLeaderKinds><li>Town_Councilman</li></fixedLeaderKinds><classicIdeo>true</classicIdeo>"
                "<canSiege>false</canSiege><canStageAttacks>false</canStageAttacks><settlementGenerationWeight>0</settlementGenerationWeight>"
                "<raidCommonalityFromPointsCurve Inherit=\"False\"><points><li>(0, 0)</li></points></raidCommonalityFromPointsCurve>"
                "<caravanTraderKinds Inherit=\"False\"/><visitorTraderKinds Inherit=\"False\"/>"
                "<pawnGroupMakers Inherit=\"False\"><li><kindDef>Settlement</kindDef><options><Villager>10</Villager><Town_Guard>10</Town_Guard><Town_Councilman>10</Town_Councilman></options></li></pawnGroupMakers>")
        root.append(el)
    return root, silent


def no_guards(path):
    """MayRequire of a mod that this one stands in for goes; the rest stays. And a landmark or a mutator has its one def in the stubs."""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    text = re.sub(r' MayRequire="%s"' % re.escape(WHOLE), "", text)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


# ------------------------------------------------------------------------------------------------ the mod
def build(main, out):
    """Write the whole mod into the empty folder `out` -> what it holds, for a person."""
    import biomes_compose
    import worldgeom
    with tempfile.TemporaryDirectory() as tmp:
        main.write(copies(main), out)
        main.write([(LANDFORMS, "l.json")], tmp)
        biomes_compose._write_xml(biomes_compose.landforms_xml(os.path.join(tmp, "l.json")), os.path.join(out, "WorldLooks", "landforms.xml"))
    for base, _d, files in os.walk(out):
        for f in files:
            if f.endswith(".xml") and os.path.relpath(base, out).split(os.sep)[0] in ("Defs", "1.7", ALONE.strip("/")):
                no_guards(os.path.join(base, f))
    known = {}
    for p in sorted(main.blob):
        if re.match(r"^world/map_table/[^/]+/states\.txt\.gz$", p):
            for k, v in names_of(gzip.decompress(main.read(p)).decode("utf-8").splitlines()).items():
                known.setdefault(k, set()).update(v)
    defs, parents = read_defs(main)
    # a def that came onto the planet after its last dump: our own names are known too
    for k, kind in (("mutators", "TileMutatorDef"), ("biomes", "BiomeDef")):
        have = set(_hashes(known.get(k, ())))
        known.setdefault(k, set()).update(n for (t, n) in defs if t == kind and _hashes([n])[0] not in have)
    save = planet_save(main)
    text = main.read(save).decode("utf-8")
    geom = worldgeom.Geometry(21872)
    near = lambda t: [int(x) for x in geom.neighbours(t)]
    lines = planet_lines(text, known, near)
    key = hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()[:12]
    world = re.search(r"<info>\s*<name>([^<]*)</name>", text)
    os.makedirs(os.path.join(out, "Planet"))
    with open(os.path.join(out, "Planet", "planet.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(["key|" + key, "name|" + esc(world.group(1) if world else "")] + lines) + "\n")
    need = names_of(l[5:] for l in lines if l.startswith("tile|"))
    need["peoples"] = {urllib.parse.unquote(l.split("|")[1]) for l in lines if l.startswith("people|")}
    root, silent = stubs(need, defs, parents, json.loads(main.read(RM + FOLDER + "/labels_of_other_mods.json")))
    biomes_compose._write_xml(root, os.path.join(out, "Defs", "PaintedPlanet.xml"))
    kinds = ET.Element("Defs")
    marked = SEAS + "Defs/MarkedPlaces/RM_MarkedPlaces.xml"
    for el in ET.fromstring(main.read(marked)):
        if el.tag != "LandmarkDef":
            kinds.append(el)
    biomes_compose._write_xml(kinds, os.path.join(out, ALONE, "Defs", "RM_MarkKinds.xml"))
    biomes_compose._write_xml(ET.fromstring("<biomes/>"), os.path.join(out, "Biomes.roster.xml"))
    biomes_compose._write_xml(ET.fromstring('<loadFolders><v1.7><li>/</li><li IfModNotActive="%s">1.7</li><li IfModNotActive="%s">%s</li></v1.7></loadFolders>' % (WHOLE, WHOLE, ALONE.strip("/"))), os.path.join(out, "LoadFolders.xml"))
    return {"planet": key, "save": save, "tiles": sum(l.startswith("tile|") for l in lines), "towns": sum(l.startswith("town|") for l in lines),
            "asteroids": sum(l.startswith("rock|") for l in lines), "lands": sum(l.startswith("region|") for l in lines), "defs": len(root), "no words for": silent}


def _hashes(names):
    from short_hash import short_hash_raw
    return [short_hash_raw(n) for n in names]


def store():
    d = os.environ.get("RM_PAINTED_PLANET_STORE")
    return d or os.path.expanduser("~/.seat-tmp/painted-planet")


def built(main, log=print):
    """-> the folder of the mod for this main, built now or before."""
    key = key_of(main)
    home = os.path.join(store(), key)
    if os.path.isfile(os.path.join(home, "kit.json")):
        os.utime(home)
        return home
    os.makedirs(store(), exist_ok=True)
    new = tempfile.mkdtemp(prefix="new.", dir=store())
    try:
        os.chmod(new, 0o755)
        kit = dict(build(main, new), key=key)
        with open(os.path.join(new, "kit.json"), "w", encoding="utf-8") as f:
            json.dump(kit, f, indent=1, sort_keys=True)
        try:
            os.rename(new, home)
        except OSError:
            if not os.path.isfile(os.path.join(home, "kit.json")):      # another start built the same one in this moment
                raise
        log("painted planet: built %s from %s: %s" % (key, main.ref, ", ".join("%s %s" % (k, v) for k, v in sorted(kit.items()) if k != "key" and v)))
    finally:
        shutil.rmtree(new, ignore_errors=True)
    # the two newest others stay for a game that is being filled from them; each is about 140 MB
    for old in sorted((os.path.join(store(), d) for d in os.listdir(store()) if re.fullmatch(r"[0-9a-f]{16}", d) and d != key), key=os.path.getmtime)[:-2]:
        shutil.rmtree(old, ignore_errors=True)
    return home


def put(home, mods):
    """Bring the game's folder to the build -> was anything copied."""
    to = os.path.join(mods, FOLDER)
    same = lambda: open(os.path.join(home, "kit.json"), "rb").read() == open(os.path.join(to, "kit.json"), "rb").read()
    if os.path.isfile(os.path.join(to, "kit.json")) and same():
        return False
    os.makedirs(to, exist_ok=True)
    if os.path.isfile(os.path.join(to, "kit.json")):
        os.remove(os.path.join(to, "kit.json"))         # a copy that breaks off half way is not taken for a whole one
    for extra in (["--exclude=/kit.json"], []):         # by content, and no times: an unchanged file keeps its time
        r = subprocess.run(["rsync", "-r", "--checksum", "--delete", *extra, home + "/", to + "/"], capture_output=True, text=True, timeout=HANGS_S)
        if r.returncode:
            raise Refused("the painted planet was not copied whole into %s: %s" % (to, r.stderr.strip()))
    return True


# ------------------------------------------------------------------------------------------------ the list
def active(config):
    with open(config, "rb") as f:
        text = f.read().decode("utf-8-sig")
    block = re.search(r"<activeMods>(.*?)</activeMods>", text, re.S)
    if not block:
        raise Refused("%s has no activeMods" % config)
    return text, block, re.findall(r"<li>\s*([^<\s]+)\s*</li>", re.sub(r"<!--.*?-->", "", block.group(1), flags=re.S))


def shows(pids):
    """Does a debug game with these mods stand on the painted planet? Baroque Biomes alone does not do it: it draws the random planet of the game."""
    import every_list_mods as E
    return PID in {E._norm(p) for p in pids}


def off():
    return os.environ.get("RM_PAINTED_PLANET", "1").strip().lower() in ("0", "off", "no")


def name_it(config):
    """Name the mod in the list, in front of our first mod, so that each def and DLL of the list's own mods wins over it -> changed."""
    import every_list_mods as E
    text, block, pids = active(config)
    if shows(pids):
        return False
    if E.HARMONY not in {E._norm(p) for p in pids}:
        raise Refused("the list has no Harmony, so it cannot hold the painted planet")
    body = block.group(1)
    spots = [m for m in re.finditer(r"<!--.*?-->|(<li>\s*[^<\s]+\s*</li>)", body, re.S) if m.group(1)]
    i = E._place([re.sub(r"</?li>", "", m.group(0)) for m in spots], PID)
    at = spots[i - 1].end() if i else 0
    body = body[:at] + "\n    <li>%s</li>" % PID + (body[at:] or "\n  ")
    with open(config, "rb") as f:
        raw = f.read()
    E._write(config, raw, text[:block.start(1)] + body + text[block.end(1):], None)
    return True


def install(main, mods, config, log=print):
    """-> True when the list shows the planet now."""
    if off():
        log("painted planet: off (RM_PAINTED_PLANET=0), the list is as it was")
        return True
    import every_list_mods as E
    pids = {E._norm(p) for p in active(config)[2]}
    if E.HARMONY not in pids:
        raise Refused("the list has no Harmony, so it cannot hold the painted planet")
    home = built(main, log)
    copied = put(home, mods)
    named = name_it(config)
    with open(os.path.join(home, "kit.json"), encoding="utf-8") as f:
        kit = json.load(f)
    log("painted planet: %s, planet %s of %s%s; the list %s it" % (kit["key"], kit["planet"], os.path.basename(kit["save"]), " copied into the game" if copied else " is in the game already",
                                                                  "now names" if named else "names"))
    return shows(active(config)[2])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("act", choices=("build", "install", "refresh", "check"))
    ap.add_argument("where", nargs="*")
    ap.add_argument("--repo", default=os.environ.get("HT_BENCH") or os.path.expanduser("~/rm/bench"), help="a clone of RimMandrake")
    ap.add_argument("--ref", default="origin/main")
    a = ap.parse_args(argv)
    try:
        if a.act == "check":
            ok = shows(active(a.where[0])[2])
            print("the list %s the painted planet: %s" % ("shows" if ok else "DOES NOT SHOW", a.where[0]))
            return 0 if ok else 1
        if a.act == "build":
            print(built(Main(a.repo, a.ref)))
            return 0
        mods, config = a.where
        if a.act == "refresh":
            import every_list_mods as E
            if PID not in {E._norm(p) for p in active(config)[2]}:
                print("painted planet: the list does not name it, nothing to do")
                return 0
        return 0 if install(Main(a.repo, a.ref), mods, config) else 1
    except (Refused, OSError, SystemExit, KeyError, ValueError, subprocess.TimeoutExpired) as e:
        if isinstance(e, SystemExit) and not isinstance(e.code, str):
            raise
        print("painted planet: %s: %s" % ("COULD NOT LOOK" if a.act == "check" else "NOT PUT IN", e), file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
