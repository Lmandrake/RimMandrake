#!/usr/bin/env python3
"""The folded finds that the biomes state (RM_FoldedFindsExtension), read offline.

    python3 src/RimMandrake/EnvironmentalHazards/selftest_folded_finds.py

Harms guarded: a find with a wrong field or mutator name never comes and the game says it once in a log; a called-out mark that the
engine does not know loses its promise under a find; the page HOW_TO_FOLD.md teaches a field that the code does not have. The roll
itself is tested in C# (Source/SelfTest/FoldRollChecks.cs, by Utils/selftest_envhazards_fuzz.py).
"""
import csv
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
PLAN = os.path.join(REPO, "design", "specs", "2026-12-30-marks-and-landforms")
GAME = "/mnt/c/Program Files (x86)/Steam/steamapps/common/RimWorld/Data"
EXT = "RimMandrake.EnvironmentalHazards.RM_FoldedFindsExtension"
PORTS = {"VEE_DeepOreRich": "RM_DeepOreRich"}


def fields(source, cls):
    """The public fields of one class or enum of the extension's source: {name: type}."""
    m = re.search(r"public (class|enum) %s\b[^{]*\{(.*?)\n    \}" % cls, source, re.S)
    if m.group(1) == "enum":
        return re.findall(r"^\s+(\w+),?$", m.group(2), re.M)
    return dict((n, t) for t, n in re.findall(r"^        public ([\w<>]+) (\w+)\s*(?:=[^;]*)?;", m.group(2), re.M))


def faults(ext, source, mutators, sure=()):
    """What is wrong with one <li Class=...RM_FoldedFindsExtension>. `mutators`: {defName: packageId or None};
    `sure`: the packageIds that are always loaded with the biome."""
    find_f, kind_f, ground_f = (fields(source, c) for c in ("RM_FoldedFind", "RM_FoldedKind", "RM_FoldGround"))
    near = fields(source, "RM_FoldNear")
    bad, names = [], set()

    def unknown(who, e, known):
        bad.extend("%s: no field <%s>" % (who, c.tag) for c in e if isinstance(c.tag, str) and c.tag not in known)

    def ground(who, e):
        if e is not None:
            unknown(who + " ground", e, ground_f)
            bad.extend("%s: <%s> is %s" % (who, t, e.findtext(t)) for t in ("river", "shore") if (e.findtext(t) or "Any") not in near)

    unknown("extension", ext, {"finds"})
    for f in ext.findall("finds/li"):
        name = f.findtext("name") or ""
        who = "find '%s'" % name
        if not name or name in names:
            bad.append(who + ": no name, or a second one")
        names.add(name)
        unknown(who, f, find_f)
        ground(who, f.find("ground"))
        chance = float(f.findtext("chance") or 0)
        if not 0 < chance <= 1:
            bad.append("%s: chance %s" % (who, chance))
        if chance == 1 and f.findtext("silent") != "true":
            bad.append(who + ": it is on every map and the landing tells of it each time (silent)")
        kinds = f.findall("kinds/li")
        if not kinds:
            bad.append(who + ": no kinds")
        if kinds and all(k.get("MayRequire") for k in kinds):
            bad.append(who + ": every kind may be absent, and then the find is an error in the log")
        for k in kinds:
            m = k.findtext("mutator")
            unknown("%s, %s" % (who, m), k, kind_f)
            ground("%s, %s" % (who, m), k.find("ground"))
            if float(k.findtext("weight") or 1) <= 0:
                bad.append("%s: %s has no weight" % (who, m))
            if m not in mutators:
                bad.append("%s: no tile mutator %s" % (who, m))
            elif mutators[m] and mutators[m] not in sure and k.get("MayRequire") != mutators[m]:
                bad.append("%s: %s belongs to %s; its line needs MayRequire" % (who, m, mutators[m]))
        for m in [e.text for t in ("replaces", "notWith") for e in f.findall(t + "/li")]:
            if m not in mutators:
                bad.append("%s: no tile mutator %s" % (who, m))
    return bad


def about_of(path):
    """The About.xml of the mod that a file lies in; a mod may keep Defs in a load folder below its root."""
    while not os.path.isfile(os.path.join(path, "About", "About.xml")):
        path = os.path.dirname(path)
        if path in (REPO, "/", ""):
            raise FileNotFoundError("no About.xml above the file")
    return ET.parse(os.path.join(path, "About", "About.xml")).getroot()


def sure_of(path):
    """The mods that are always there with the mod of this file: itself and what it depends on."""
    about = about_of(path)
    return {about.findtext("packageId")} | {d.findtext("packageId") for d in about.findall("modDependencies/li")}


def git_grep(what):
    return [os.path.join(REPO, p) for p in subprocess.run(["git", "grep", "-l", "--untracked", what, "--", "src/*.xml"], cwd=REPO,
                                                          capture_output=True, text=True).stdout.split()]


def all_mutators():
    """{defName: None for the game's own, else the packageId of the mod that has it}; None when the game is not on this machine."""
    if not os.path.isdir(GAME):
        return None
    files = [(os.path.join(GAME, "Core", "Defs", "MapGeneration", "TileMutators.xml"), None)]
    odyssey = os.path.join(GAME, "Odyssey", "Defs", "TileMutators")
    files += [(os.path.join(odyssey, n), None) for n in os.listdir(odyssey) if n.endswith(".xml")]
    files += [(p, about_of(p).findtext("packageId")) for p in git_grep("<TileMutatorDef") if "/Defs/" in p]
    return {d.findtext("defName"): pkg for p, pkg in files for d in ET.parse(p).getroot().iter("TileMutatorDef") if d.findtext("defName")}


def missing_marks(table_rows, listed):
    want = [r["kind"] for r in table_rows if r["class"] == "CALLED OUT" and r["type"] == "mutator"]
    return [k for k in want + [PORTS[k] for k in want if k in PORTS] if k not in listed]


def proof_rows(kinds, mute=False, trespass=False, forget=False):
    """The rows that the live proof (prove_folded_finds_live.maps) fails in a pretend game, with no bridge. `kinds`: {mutator:
    (silent, besideAMark)}, the finds of each tile; a marked tile takes only the besideAMark ones. The three switches plant a fault in
    the game: the landing says nothing, a marked tile takes every find, a load forgets the record."""
    sys.path.insert(0, HERE)
    import prove_folded_finds_live as prove

    class Game(prove.Live):
        def __init__(self):
            self.failed, self.marked, self.record, self.on = [], set(), {}, True

        def row(self, name, fault, reading=""):
            if fault:
                self.failed.append("%s: %s" % (name, fault))

        def rolled(self, t):
            return [m for m, (_silent, beside) in kinds.items() if beside or trespass or t not in self.marked]

        def proof(self, method, args):
            if method == "TilesThatGet":
                return "11,12,13,14,15"
            if method == "SetFolded":
                self.on = args == "True"
            if method == "Tile":
                t, roll = int(args), self.rolled(int(args))
                return "biome=B;marked=%s;now=%s;roll=%s;silent=%s;beside=%s;record=%s" % (
                    t in self.marked, ",".join((["Oasis"] if t in self.marked else []) + self.record.get(t, [])), ",".join(roll),
                    ",".join(m for m in roll if kinds[m][0]), ",".join(m for m in roll if kinds[m][1]), ",".join(self.record.get(t, [])) or "-")
            if method == "Landing":
                return "title|text" if not mute and any(not kinds[m][0] for m in self.record.get(int(args), [])) else "-"
            return "True"

        def make(self, t):
            self.record[t] = self.rolled(t) if self.on else []
            self.ground = self.buildings = ""
            return ("find" if self.record[t] else "plain", "roof"), []

        def drop(self, t):
            pass

        def must(self, tool, **p):
            if tool in ("jawa/world_mutators_set", "jawa/world_landmarks_set"):
                self.marked.add(int(p["tiles"]))
            if tool == "rimworld/load_game_ready" and forget:
                self.record = {}
            return {}

    game = Game()
    prove.maps(game, "B", list(kinds), 99)
    return game.failed


def main():
    source = open(os.path.join(HERE, "Source", "RM_FoldedFindsExtension.cs"), encoding="utf-8").read()
    red = []

    def check(name, bad):
        print("%s %s%s" % ("ok  " if not bad else "RED ", name, "" if not bad else ": %s" % bad))
        if bad:
            red.append(name)

    for what, kinds in (("a silent find", {"Quiet": (True, False)}), ("a find that stands beside a mark", {"Herd": (False, True)}),
                        ("a tile with two finds", {"Pond": (False, False), "Herd": (False, False)})):
        check("the live proof passes a game with %s" % what, proof_rows(kinds))
    for what, fault in (("a landing that says nothing", "mute"), ("a find on a marked tile", "trespass"), ("a record lost at the load", "forget")):
        check("the live proof sees %s" % what, not proof_rows({"Pond": (False, False)}, **{fault: True}) and "not seen")

    marks = ET.parse(os.path.join(HERE, "Defs", "Misc", "RM_CalledOutMarks.xml")).getroot()
    rows = list(csv.DictReader(open(os.path.join(PLAN, "table.csv"), encoding="utf-8")))
    listed = [e.text for e in marks.iter("li")]
    check("every called-out mark of the plan's table is known to the engine", missing_marks(rows, listed))
    check("a table row that the list lacks is seen", not missing_marks(rows, listed[1:]) and "not seen")

    mutators = all_mutators()
    if mutators is None:
        print("UNMEASURED: the game's defs are not on this machine, so no mutator name was checked")
        return 2
    page = open(os.path.join(PLAN, "HOW_TO_FOLD.md"), encoding="utf-8").read()
    check("HOW_TO_FOLD.md has at most 40 lines", len(page.splitlines()) > 40 and len(page.splitlines()))
    example = re.search(r"```xml\n(.*?)```", page, re.S).group(1)
    check("the example of HOW_TO_FOLD.md is a find that the engine reads", faults(ET.fromstring(example), source, mutators))
    taught = set(re.findall(r"`(\w+)`", "\n".join(l for l in page.splitlines() if l.startswith("- `"))))
    known = set().union(*(fields(source, c) for c in ("RM_FoldedFind", "RM_FoldedKind", "RM_FoldGround", "RM_FoldNear")))
    check("each field that HOW_TO_FOLD.md names is in the code", sorted(w for w in taught if w not in known))

    for old, new in (("<name>broken rock</name>", ""), ("<chance>0.02", "<chance>2"), ("<river>Never", "<river>No"), ("RM_RockRidge<", "RM_Ridge<"),
                     ("<weight>8", "<weight>0"), (' MayRequire="mandrake.rm.tilefeatures"', ""), ("<li>Mountain<", "<li>Mountains<"),
                     ("landingText>", "landText>"), ("<minHilliness>SmallHills</minHilliness>", "<hills>Flat</hills>"),
                     ("<chance>0.02", "<chance>1"), ("<li><mutator>T", '<li MayRequire="x"><mutator>T')):
        assert old in example, old
        check("a planted fault is seen: %s -> %s" % (old, new or "nothing"),
              not faults(ET.fromstring(example.replace(old, new)), source, mutators) and "not seen")

    homes = [(p, e) for p in git_grep(EXT) for e in ET.parse(p).getroot().iter("li") if e.get("Class") == EXT]
    check("at least one biome states finds", not homes and "none")
    for p, e in homes:
        check(os.path.relpath(p, REPO), faults(e, source, mutators, sure_of(p)))
    print("RED: %d" % len(red) if red else "GREEN")
    return 1 if red else 0


if __name__ == "__main__":
    sys.exit(main())
