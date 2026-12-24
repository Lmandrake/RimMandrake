#!/usr/bin/env python3
"""geyser_rule.py: every biome of ours says in its own def where steam stands, and says what the Truestore page rules.

    python3 src/RimMandrake/Utils/geyser_rule.py check [TREE...]   exit 0 green, 1 red, 2 could not look
    python3 src/RimMandrake/Utils/geyser_rule.py show              the page's verdict for each biome def

TREE is a folder of mods (default: src of this clone; a HanSolo run gives its mod/ folder). The one decider is the table
of design/truestore/geysers_and_vents.md: this program reads that table and holds no list of its own.

What a BiomeDef writes, so that its mod keeps the rule when it is played by itself:
  never   <geyserCountFactor>0</geyserCountFactor>. A tile feature that doubles the count then doubles nothing.
  rare    a <geyserCountFactor> above 0, and SteamGeysers in <preventGenSteps>: the base game's step scatters its geysers
          evenly over the map, so a step of the biome's own places them by the water and the heat.
  yes     a <geyserCountFactor> above 0.
The game puts sulfur spouts on a map only when a biome or tile feature names its step GeothermalVents in
<extraGenSteps> (RimWorld 1.7: only its own Glowforest does), so a biome that the page gives none must not name it.

Promises, each with its test in selftest_geyser_rule.py:
  * a BiomeDef that states no geyserCountFactor (its own or its parent's) is red;
  * a BiomeDef that states a rule the page forbids is red, and so is a rare biome that keeps the even scatter;
  * a BiomeDef that the page has no row for is red;
  * a page with no table, a cell that is no verdict, a tree with no BiomeDef and a file that is no XML are exit 2.

What it cannot see: geysers that C# places by itself (the Forge, the Weeping Stones and the Scald do). Only a map shows them.
"""
import argparse
import os
import re
import sys
import xml.etree.ElementTree as ET

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
PAGE = "design/truestore/geysers_and_vents.md"
COLUMNS = ("steam", "sulfur", "magma", "springs", "green", "ancient")
VERDICT = re.compile(r"^(yes|rare|never|ruin) ([RP])$")
SKIP = {"Source", "Assemblies", "Textures", "Sounds", "obj", "bin", "selftest_fixtures", ".git", "__pycache__"}


class CouldNotLook(Exception):
    pass


def read_page(path):
    """-> {biome def: {column: "never", ...}} of the page's table."""
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.read().split("\n")
    except OSError as error:
        raise CouldNotLook("the Truestore page cannot be read: %s" % error) from error
    rows = {}
    for number, line in enumerate(lines, 1):
        cells = [c.strip() for c in line.strip().strip("|").split("|")] if line.startswith("|") else []
        if len(cells) != len(COLUMNS) + 2 or "`" not in cells[0]:
            continue
        verdicts = {}
        for column, cell in zip(COLUMNS, cells[1:-1]):
            found = VERDICT.match(cell)
            if not found:
                raise CouldNotLook("%s line %d: the cell %r is no verdict (yes, rare, never or ruin, then R or P)" % (path, number, cell))
            verdicts[column] = found.group(1)
        for name in re.findall(r"`(\w+)`", cells[0]):
            if name in rows:
                raise CouldNotLook("%s line %d: %s has two rows" % (path, number, name))
            rows[name] = verdicts
    if not rows:
        raise CouldNotLook("the Truestore page holds no table of biomes: %s" % path)
    return rows


def read_biomes(tree):
    """-> [(def name, factor or None, prevented steps, extra steps, file)] of every BiomeDef that is not abstract."""
    found, bases = [], {}
    for folder, names, files in os.walk(tree):
        names[:] = sorted(n for n in names if n not in SKIP)
        for name in sorted(files):
            path = os.path.join(folder, name)
            if not name.endswith(".xml"):
                continue
            try:
                with open(path, "rb") as f:
                    text = f.read()
                if b"<BiomeDef" not in text:
                    continue
                root = ET.fromstring(text)
            except (OSError, ET.ParseError) as error:
                raise CouldNotLook("%s: %s" % (path, error)) from error
            if root.tag != "Defs":
                continue
            for node in root.findall("BiomeDef"):
                if node.get("Name"):
                    bases[node.get("Name")] = node
                if node.get("Abstract", "").lower() != "true":
                    found.append((node, path))
    if not found:
        raise CouldNotLook("no BiomeDef in %s" % tree)

    def chain(node):
        seen = []
        while node is not None and node not in seen:
            seen.append(node)
            node = bases.get(node.get("ParentName"))
        return seen

    out = []
    for node, path in found:
        line = chain(node)
        factor = next((n.findtext("geyserCountFactor") for n in line if n.find("geyserCountFactor") is not None), None)
        steps = {tag: {li.text.strip() for n in line for li in n.findall(tag + "/li") if li.text}
                 for tag in ("preventGenSteps", "extraGenSteps")}
        out.append((node.findtext("defName") or "?", factor, steps["preventGenSteps"], steps["extraGenSteps"], path))
    return out


def check(tree, rows):
    """-> (the reds as text, how many BiomeDefs were read)."""
    reds, biomes = [], read_biomes(tree)
    for name, factor, prevented, extra, path in biomes:
        def red(text):
            reds.append("%s (%s): %s" % (name, os.path.relpath(path, tree), text))
        if name not in rows:
            red("the Truestore page has no row for this biome. REPAIR: give it a row in " + PAGE)
            continue
        steam = rows[name]["steam"]
        if factor is None:
            red("states no geyser rule; the page says steam geysers: %s. REPAIR: write <geyserCountFactor>%s</geyserCountFactor>"
                % (steam, "0" if steam == "never" else "a number above 0"))
        else:
            try:
                count = float(factor)
            except ValueError:
                red("its geyserCountFactor is no number: %r" % factor)
                continue
            if steam == "never" and count != 0:
                red("the page forbids steam geysers here, and geyserCountFactor is %s. REPAIR: write 0" % factor)
            if steam != "never" and count <= 0:
                red("the page gives this biome steam geysers (%s), and geyserCountFactor is %s. REPAIR: a number above 0" % (steam, factor))
            if steam == "rare" and "SteamGeysers" not in prevented:
                red("geysers are rare here, by the water and the heat, and the base game scatters them evenly. "
                    "REPAIR: put SteamGeysers in <preventGenSteps> and place them by a step of the biome's own")
        if rows[name]["sulfur"] == "never" and "GeothermalVents" in extra:
            red("the page forbids sulfur spouts here, and <extraGenSteps> names GeothermalVents")
    return reds, len(biomes)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("verb", choices=("check", "show"))
    ap.add_argument("trees", nargs="*")
    ap.add_argument("--page", default=os.path.join(REPO, PAGE))
    args = ap.parse_args(argv)
    worst = 0
    try:
        rows = read_page(args.page)
    except CouldNotLook as error:
        print("COULD NOT LOOK: %s" % error)
        return 2
    if args.verb == "show":
        for name, verdicts in rows.items():
            print("%-28s %s" % (name, "  ".join("%s=%s" % pair for pair in verdicts.items())))
        return 0
    for tree in args.trees or [os.path.join(REPO, "src")]:
        try:
            reds, count = check(tree, rows)
        except CouldNotLook as error:
            print("COULD NOT LOOK: %s" % error)
            worst = 2
            continue
        for red in reds:
            print("RED: " + red)
        print("%s %s: %d biomes, %d red" % ("RED" if reds else "GREEN", tree, count, len(reds)))
        worst = max(worst, 1 if reds else 0)
    return worst


if __name__ == "__main__":
    sys.exit(main())
