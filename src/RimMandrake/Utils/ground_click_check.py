#!/usr/bin/env python3
"""ground_click_check.py - a right click on bare ground moves the pawn: no mod of ours adds a line to that menu.

The danger: the game moves a drafted pawn at once only when "Go here" is the one line of the menu. One line more from a mod of
ours, usable or greyed, and every move order opens a menu first. The user met it on 2026-12-27: "We should not corrupt
the ability of the player to simply right-click move with menu's. These other things belong on the action bar for the
pawn." The rule: GUIDING_PRINCIPLES.md, "A right click on ground moves the pawn".

    ground_click_check.py                            every mod under src/ (what ./publish runs)
    ground_click_check.py MOD_DIR... [--builder RUN] these folders (HanSolo: harness/run_tools/one_click_check.py)

It reads the C# (not bin/, obj/, SelfTest/). RED is:
  - a FloatMenuOptionProvider (or a class under one, by name, in the files read) that overrides GetOptions(context) or
    GetSingleOption(context). The game asks these two for every click. Green when the body offers nothing, or reads
    ClickedThings or ClickedPawns and neither the clicked place nor hands the whole context on. An order for a thing
    belongs in GetOptionsFor or GetSingleOptionFor, which the game asks only for a thing under the click;
  - a Harmony patch of those methods, of FloatMenuMakerMap.GetOptions or GetProviderOptions, that makes a FloatMenuOption;
  - a WorkGiver whose PotentialWorkCellsGlobal reads no designation, area or zone: the game offers "Prioritize ..." on
    each square it names. A square that the player marked is the player's own order, as with mining.
A case that is right on purpose says why, on the method or within six lines above it:
    // GROUND_CLICK_WHY: it answers only on a wall, where nobody can walk
Not seen: a line that a Thing offers for itself (GetFloatMenuOptions), and what the game's own providers say.

ground_click_owed.json lists the faults whose source belongs to a HanSolo builder that has the letter. On the tree each
is printed as OWED; a row whose fault is gone is red until the row is deleted, so the fault cannot come back unseen.
With --builder, a row of another builder is OWED (the run carries a copy) and a row of this one is RED.

Exit 0 nothing red (the counts are printed, 0 files included), 1 red, 2 could not look.
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from lint_harmony_targets import strip_comments  # noqa: E402

REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
OWED = "src/RimMandrake/Utils/ground_click_owed.json"
SKIP_DIRS = {"bin", "obj", ".git", "selftest", "selftests"}
WANTED = re.compile(r"FloatMenu|PotentialWorkCellsGlobal")
CLASS = re.compile(r"\bclass\s+(\w+)(?:<[^>{]*>)?\s*(?::\s*([\w.]+))?[^{;]*\{")
METHOD = re.compile(r"\boverride\s+[\w<>.\[\]\s]+?\b(GetOptions|GetSingleOption|PotentialWorkCellsGlobal)\s*\(")
STRING = re.compile(r'@"(?:[^"]|"")*"|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])+\'')
OFFERS_NOTHING = re.compile(r"\s*(?:(?:return\s+)?(?:null|base\s*\.\s*\w+\s*\([^()]*\)|(?:System\.Linq\.)?Enumerable\.Empty<\w+>\(\))"
                            r"\s*;?|yield\s+break\s*;)?\s*")
THING = re.compile(r"\bClicked(?:Things|Pawns)\b")
PLACE = re.compile(r"\bClickedCell\b|\bclickPosition\b|\bClickedRoom\b|\bClickedZone\b")
MARKED = re.compile(r"designationManager|Designations?OfDef|areaManager|zoneManager|\bArea_\w+|\bZone_\w+")
MENU_TYPE = re.compile(r"typeof\s*\(\s*[\w.]*\b(?:FloatMenuMakerMap|FloatMenuOptionProvider\w*)\s*\)")
MENU_METHOD = re.compile(r"\b(?:GetOptions|GetSingleOption|GetProviderOptions)\b")
MAKES_LINE = re.compile(r"\bnew\s+(?:[\w.]+\.)?FloatMenuOption\b|\bDecoratePrioritizedTask\b")
WHY = re.compile(r"GROUND_CLICK_WHY:[ \t]*(\S.*?)[ \t]*(?:\*/|$)", re.M)


class CouldNotLook(Exception):
    pass


def close(code, i, a="{", b="}"):
    """Index just past the bracket that closes code[i] (strings and comments are blank in `code`)."""
    depth = 0
    for k in range(i, len(code)):
        depth += (code[k] == a) - (code[k] == b)
        if not depth:
            return k + 1
    return len(code)


def body_of(code, i):
    """The body of the member whose parameter list opens at code[i]: `{...}` without its braces, or the `=>` expression."""
    j = close(code, i, "(", ")")
    m = re.compile(r"\s*(=>|\{)").match(code, j)
    if not m:
        return "", j
    if m.group(1) == "{":
        end = close(code, m.end() - 1)
        return code[m.end():end - 1], end
    k, depth = m.end(), 0
    while k < len(code) and (depth or code[k] != ";"):
        depth += (code[k] in "({[") - (code[k] in ")}]")
        k += 1
    return code[m.end():k], k


class Source:
    """One .cs file: `raw`, `code` (comments blank), `bare` (strings blank too; the same offsets) and its classes."""

    def __init__(self, rel, raw):
        self.rel, self.raw = rel, raw
        self.code = strip_comments(raw)
        self.bare = STRING.sub(lambda m: " " * len(m.group(0)), self.code)
        self.classes = [(m.group(1), (m.group(2) or "").split(".")[-1], m.start(), close(self.bare, m.end() - 1))
                        for m in CLASS.finditer(self.bare)]

    def line(self, at):
        return self.raw.count("\n", 0, at) + 1

    def why(self, start, end):
        lines = self.raw.split("\n")
        m = WHY.search("\n".join(lines[max(0, self.line(start) - 7):self.line(end)]))
        return m.group(1) if m else None

    def class_at(self, at):
        inside = [c for c in self.classes if c[2] <= at < c[3]]
        return max(inside, key=lambda c: c[2]) if inside else None


def read_sources(tops):
    """-> (candidate sources, class bases by name, count of .cs files read)."""
    out, base, count = [], {}, 0
    for top, mods in tops:
        for m in mods:
            mod_dir = os.path.join(top, m) if m else top
            for d, dirs, files in os.walk(mod_dir):
                dirs[:] = sorted(x for x in dirs if x.lower() not in SKIP_DIRS)
                for f in sorted(files):
                    if not f.endswith(".cs"):
                        continue
                    count += 1
                    p = os.path.join(d, f)
                    with open(p, encoding="utf-8-sig", errors="replace") as fh:
                        raw = fh.read()
                    source = Source(os.path.relpath(p, os.path.dirname(mod_dir)).replace(os.sep, "/"), raw)
                    for name, parent, _a, _b in source.classes:
                        base.setdefault(name, parent)
                    if WANTED.search(raw):
                        out.append(source)
    return out, base, count


def mods_in(top):
    """-> (folder, mod names): [""] when the folder is a mod itself (it holds Source/ or About/)."""
    if not os.path.isdir(top):
        raise CouldNotLook("no folder %s" % top)
    if any(os.path.isdir(os.path.join(top, s)) for s in ("Source", "About")):
        return top, [""]
    return top, sorted(m for m in os.listdir(top) if os.path.isdir(os.path.join(top, m)) and not m.startswith("."))


def answers_ground(name, body, param):
    """Why this override answers a click on bare ground, or None."""
    if OFFERS_NOTHING.fullmatch(body):
        return None
    if name == "PotentialWorkCellsGlobal":
        return None if MARKED.search(body) else "it names squares that the player did not mark"
    handed_on = re.sub(r"\bbase\s*\.\s*\w+\s*\([^()]*\)", "", body)
    if THING.search(body) and not PLACE.search(body) and not re.search(r"[(,]\s*%s\s*[,)]" % re.escape(param), handed_on):
        return None
    return "the game asks %s for every click, and it does not answer for a clicked thing alone" % name


def judge(sources, base):
    """-> [dict(file, line, class, what, why)] for each place that answers a click on bare ground."""
    def is_provider(name):
        seen = set()
        while name and name not in seen:
            if name.startswith("FloatMenuOptionProvider") and name not in base:
                return True
            seen.add(name)
            name = base.get(name)
        return False

    out = []
    for s in sources:
        for m in METHOD.finditer(s.bare):
            cls = s.class_at(m.start())
            if not cls or (m.group(1) != "PotentialWorkCellsGlobal" and not is_provider(cls[1])):
                continue
            body, end = body_of(s.bare, m.end() - 1)
            param = re.search(r"(\w+)\s*\)$", s.bare[m.end():close(s.bare, m.end() - 1, "(", ")")])
            what = answers_ground(m.group(1), body, param.group(1) if param else "context")
            if what:
                out.append(dict(file=s.rel, line=s.line(m.start()), cls=cls[0], what=what, why=s.why(m.start(), end)))
        for name, _parent, a, b in s.classes:
            head = max(s.bare.rfind(c, 0, a) for c in ";{}") + 1       # the attributes stand between this and the class
            text = s.code[head:b]
            if "Harmony" in s.code and MENU_TYPE.search(text) and MENU_METHOD.search(text) and MAKES_LINE.search(s.bare[a:b]):
                out.append(dict(file=s.rel, line=s.line(a), cls=name, what="a patch that adds a line to the menu of every click",
                                why=s.why(head, b)))
    return out


def owed_rows(root):
    try:
        with open(os.path.join(root, OWED), encoding="utf-8") as fh:
            return json.load(fh)["owed"]
    except FileNotFoundError:
        return []
    except (OSError, ValueError, KeyError) as e:
        raise CouldNotLook("%s: %s" % (OWED, e))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("dirs", nargs="*")
    ap.add_argument("--builder", help="the mod name of the HanSolo run whose folder is read")
    ap.add_argument("--root", default=REPO)
    a = ap.parse_args(argv)
    try:
        if a.dirs:
            tops = [mods_in(os.path.abspath(d)) for d in a.dirs]
        else:
            src = os.path.join(a.root, "src")
            tops = [mods_in(os.path.join(src, t)) for t in sorted(os.listdir(src))
                    if t.startswith("Rim") and os.path.isdir(os.path.join(src, t))]
        sources, base, count = read_sources(tops)
        rows = {(r["file"], r["class"]): r for r in owed_rows(a.root)}
    except (CouldNotLook, OSError) as e:
        print("ground_click_check: COULD NOT LOOK: %s" % e)
        return 2
    red, met, sites = [], set(), judge(sources, base)
    for f in sites:
        where, row = "%s:%d %s" % (f["file"], f["line"], f["cls"]), rows.get((f["file"], f["cls"]))
        if f["why"]:
            print("ground_click_check: allowed %s; GROUND_CLICK_WHY: %s" % (where, f["why"]))
        elif row and not (a.dirs and a.builder in (None, row["builder"])):     # on named folders its own builder mends it
            met.add((f["file"], f["cls"]))
            print("ground_click_check: OWED by the %s builder: %s offers \"%s\"" % (row["builder"], where, row["offered"]))
        else:
            red.append("%s: %s" % (where, f["what"]))
    if not a.dirs:
        red += ["%s %s: the fault is gone and its row is still in the list. REPAIR: delete that row from %s"
                % (k[0], k[1], OWED) for k in sorted(set(rows) - met)]
    print("ground_click_check: %d C# file(s) read, %d place(s) that answer a click on bare ground, %d red"
          % (count, len(sites), len(red)))
    if not red:
        return 0
    for r in red:
        print("FAIL " + r)
    print("REPAIR: make it a button on the pawn's action bar (a Command_Target gizmo with an icon: press, then click the "
          "square). An order for a thing goes in GetOptionsFor or GetSingleOptionFor. Right on purpose: "
          "// GROUND_CLICK_WHY: <reason> on the method.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
