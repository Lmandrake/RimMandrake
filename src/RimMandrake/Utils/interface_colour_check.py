#!/usr/bin/env python3
"""interface_colour_check.py - no window of ours holds a colour of its own: each colour comes from the one skin file.

The danger: one window of ours shows its own grey or green beside forty amber ones, and a later change of the look
misses that window. The user, 2026-12-31: "we need to capture this for all other UI's we're developing in the game, for
the whole game, so it's all of one cloth." The law: design/specs/2026-12-31-jawa-interface/one_skin.md, "The law for every
window of the whole game". The colours: src/RimUtinni/MenuShell/Textures/Skin/skin.xml, read by
src/RimMandrake/_Shared/Skin/SkinHome.cs.

    interface_colour_check.py                     every .cs file under src/
    interface_colour_check.py --changed           only the .cs files that this clone changed since origin/main (./publish)
    interface_colour_check.py PATH...             these files or folders (a HanSolo run: its mod folder)
    interface_colour_check.py --write-page        write today's breakers on the page of owed colours

RED is a colour written in C# inside a class that draws interface: a class that calls Widgets., GUI. or Listing_, or that
derives from a window, tab, gizmo, settings or alert class of the game. A colour is `new Color(...)`, `new Color32(...)`,
`new ColorInt(...)`, a `new(...)` that is declared as one of the three or given to GUI.color, `GenColor.From...(...)`, `ColorLibrary.X`, or a named Color but white and clear (the game resets GUI.color
with white). Green is the same colour as the fallback inside `SkinHome.Colour("name", fallback)`: that is the plain look
for a player without the skin. A colour that is no part of the look (a colour that the player picks, a paint, a sky) says so, on
its line or the line above:
    // SKIN_COLOUR_WHY: the player picks this paint

The page design/specs/2026-12-31-jawa-interface/own_colours_owed.md lists the breakers of the day the check was made. Such a
line is OWED, and it does not stop a landing; a line that is not on the page is RED. A row of the page whose line is gone is
only reported, so that no repair waits for the page.

Exit 0 nothing red (the counts are printed), 1 red, 2 could not look.
"""
import argparse
import os
import re
import subprocess
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from ground_click_check import SKIP_DIRS, Source  # noqa: E402

REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
PAGE = "design/specs/2026-12-31-jawa-interface/own_colours_owed.md"
SKIN = "src/RimUtinni/MenuShell/Textures/Skin/skin.xml"
DRAWS = re.compile(r"\b(?:Widgets|GUI|GUILayout)\s*\.|\bListing_\w+|\bText\s*\.\s*(?:Font|Anchor)\b")
WINDOWS = re.compile(r"^(?:Window|\w*Window|Dialog_\w+|MainTabWindow\w*|Page\w*|ITab\w*|WITab\w*|InspectTabBase|Gizmo\w*|Command\w*|Mod|ModSettings|Alert\w*|"
                     r"FloatMenu\w*|ChoiceLetter\w*|PawnColumnWorker\w*|MainButtonWorker\w*|Listing\w*)$")
COLOUR = re.compile(r"\bnew\s+(?:UnityEngine\s*\.\s*|Verse\s*\.\s*)?Color(?:32|Int)?\s*\("
                    # the target-typed `new(...)`: the type stands on the declaration, or is the type of GUI's own colour
                    r"|\bColor(?:32|Int)?(?:\s*\?)?\s+\w+\s*(?:\([^()]*\)\s*|\{\s*get\s*(?:;\s*(?:(?:private|protected)\s+)?(?:set\s*;\s*)?\}\s*)?)?=>?\s*new\s*\("
                    r"|\bGUI\s*\.\s*(?:color|contentColor|backgroundColor)\s*=\s*new\s*\("
                    r"|\bGenColor\s*\.\s*From\w+\s*\("
                    r"|\bColorLibrary\s*\.\s*\w+"
                    r"|(?<![\w.])(?:UnityEngine\s*\.\s*)?Color\s*\.\s*(?:red|green|blue|yellow|cyan|magenta|gray|grey|black)\b")
WHY = re.compile(r"SKIN_COLOUR_WHY:[ \t]*\S")
ROW = re.compile(r"^\| `([^`]+)` \| (\d+) \| `(.*)` \|$")


class CouldNotLook(Exception):
    pass


def fallback_spans(bare):
    """The places inside a call of SkinHome.Colour(...) or SkinHome.TryColour(...)."""
    out = []
    for m in re.finditer(r"\bSkinHome\s*\.\s*(?:Try)?Colour\s*\(", bare):
        depth, k = 1, m.end()
        while k < len(bare) and depth:
            depth += (bare[k] == "(") - (bare[k] == ")")
            k += 1
        out.append((m.start(), k))
    return out


def breakers(rel, raw):
    """-> [(line number, the line's text)]: each line of this file that holds a colour of its own in a class that draws."""
    if "olor" not in raw:       # `GUI.color = new(...)` names no type
        return []
    s = Source(rel, raw)
    if not s.classes:
        return []
    draws = {}
    for c in s.classes:
        draws[c] = bool(WINDOWS.match(c[1]) or DRAWS.search(s.bare[c[2]:c[3]]))
    spans, lines, out = fallback_spans(s.bare), raw.split("\n"), {}
    for m in COLOUR.finditer(s.bare):
        cls = s.class_at(m.start())
        if not cls or not draws[cls] or any(a <= m.start() < b for a, b in spans):
            continue
        n = s.line(m.end() - 1)     # the line of the value, when a declaration goes over two lines
        if any(WHY.search(x) for x in lines[max(0, n - 2):n]):
            continue
        out[n] = " ".join(lines[n - 1].split())
    return sorted(out.items())


def skipped(folder):
    """A folder that holds no window of the game: build output and test code."""
    return folder.lower() in SKIP_DIRS or folder.lower() in ("tests", "scenario")


def cs_files(tops):
    for top in tops:
        if os.path.isfile(top):
            yield top
            continue
        if not os.path.isdir(top):
            raise CouldNotLook("no file or folder %s" % top)
        for d, dirs, files in os.walk(top):
            dirs[:] = sorted(x for x in dirs if not skipped(x))
            for f in sorted(files):
                if f.endswith(".cs"):
                    yield os.path.join(d, f)


def changed_files(root):
    """The .cs files under src/ that differ from the place where this clone left origin/main, uncommitted ones included."""
    def git(*a):
        r = subprocess.run(["git", "-C", root] + list(a), capture_output=True, text=True, timeout=600)   # danger: a git that waits on a lock for ever
        if r.returncode:
            raise CouldNotLook("git %s: %s" % (a[0], (r.stderr or "").strip()))
        return r.stdout.split("\0")
    base = git("merge-base", "HEAD", "origin/main")[0].strip()
    names = set(git("diff", "--name-only", "-z", base, "--", "src/*.cs")) | set(git("ls-files", "-o", "-z", "--exclude-standard", "--", "src/*.cs"))
    names = (n for n in names if n and not any(map(skipped, n.split("/")[:-1])))    # the folders that the whole run skips
    return sorted(p for p in (os.path.join(root, n) for n in names) if os.path.isfile(p))


def scan(tops, root):
    """-> ({(path, line text): [line numbers]}, count of files read)."""
    found, count = {}, 0
    for p in cs_files(tops):
        rel = os.path.relpath(p, root).replace(os.sep, "/")
        with open(p, encoding="utf-8-sig", errors="replace") as fh:
            raw = fh.read()
        count += 1
        for n, text in breakers(rel, raw):
            found.setdefault((rel, text), []).append(n)
    return found, count


def cell(text):
    return text.replace("`", "'").replace("|", "\\|")


def read_page(root):
    p = os.path.join(root, PAGE)
    if not os.path.isfile(p):
        raise CouldNotLook("the page of owed colours is missing: %s" % PAGE)
    owed = Counter()
    with open(p, encoding="utf-8") as fh:
        for line in fh:
            m = ROW.match(line.rstrip("\n"))
            if m:
                owed[(m.group(1), m.group(3))] += int(m.group(2))
    return owed


def page_text(found):
    files = Counter()
    for (rel, _t), ns in found.items():
        files[rel] += len(ns)
    out = ["# Colours of their own: the windows that do not take the one skin yet", "",
           "The law: `design/specs/2026-12-31-jawa-interface/one_skin.md`, the section on the law for every window. Each line below is a line of",
           "C# that draws interface with a colour of its own. Repair a file when it is next touched: write",
           "`SkinHome.Colour(\"<name in skin.xml>\", <the colour it has today>)`, or say on the line why the colour is no part of the look",
           "(`// SKIN_COLOUR_WHY: <reason>`).", "",
           "Written by `python3 src/RimMandrake/Utils/interface_colour_check.py --write-page`; the check reads this page. Enforced by:",
           "`src/RimMandrake/Utils/interface_colour_check.py` at `./publish`: a colour that is not on this page is refused.", "",
           "## The files", "", "| file | lines |", "|---|---|"]
    out += ["| %s | %d |" % (f, n) for f, n in sorted(files.items(), key=lambda kv: (-kv[1], kv[0]))]
    out += ["", "## The lines", "", "| file | times | line |", "|---|---|---|"]
    out += ["| `%s` | %d | `%s` |" % (rel, len(ns), cell(t)) for (rel, t), ns in sorted(found.items())]
    return "\n".join(out) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--root", default=REPO)
    ap.add_argument("--changed", action="store_true")
    ap.add_argument("--write-page", action="store_true")
    a = ap.parse_args(argv)
    tops = [os.path.abspath(p) for p in a.paths] or [os.path.join(a.root, "src")]
    try:
        if a.changed:
            tops = changed_files(a.root)
        found, count = scan(tops, a.root)
        if a.write_page:
            if a.paths or a.changed:
                raise CouldNotLook("--write-page reads the whole of src/, never a part of it")
            with open(os.path.join(a.root, PAGE), "w", encoding="utf-8") as fh:
                fh.write(page_text(found))
            print("interface colours: %d line(s) of %d file(s) are on the page" % (sum(map(len, found.values())), len({k[0] for k in found})))
            return 0
        owed = read_page(a.root)
    except (CouldNotLook, OSError) as e:
        print("COULD NOT LOOK: %s" % e)
        return 2
    red = held = 0
    for (rel, text), ns in sorted(found.items()):
        allowed = owed.get((rel, cell(text)), 0)
        held += min(allowed, len(ns))
        for n in ns[allowed:]:
            red += 1
            print("RED  %s:%d  a colour of its own: %s" % (rel, n, text))
    if red:
        print("REPAIR: take the colour from the skin: SkinHome.Colour(\"<name in %s>\", <this colour>), with "
              "src/RimMandrake/_Shared/Skin/SkinHome.cs linked in the .csproj; a colour that is no part of the look: "
              "// SKIN_COLOUR_WHY: <reason> on its line" % SKIN)
    gone = 0
    if not a.paths and not a.changed:
        now = Counter({(rel, cell(t)): len(ns) for (rel, t), ns in found.items()})
        gone = sum((owed - now).values())
    print("interface colours: %d file(s) read, %d red, %d owed on %s%s"
          % (count, red, held, PAGE, "; %d line(s) of the page are repaired: --write-page takes them off" % gone if gone else ""))
    return 1 if red else 0


if __name__ == "__main__":
    sys.exit(main())
