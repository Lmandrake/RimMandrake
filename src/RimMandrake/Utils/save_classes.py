#!/usr/bin/env python3
r"""save_classes.py - does a savegame name a class of ours that the current source no longer holds?

    python3 src/RimMandrake/Utils/save_classes.py check <save.rws>...     one line per save; exit 1 when one names an absent class
    python3 src/RimMandrake/Utils/save_classes.py scan <Saves dir>...     the same for every .rws in each folder, then counts

Why: a save written before a build removed a class still names it (`<li Class="RimMandrake.X.Y" />`). The game drops the
unknown object at load and logs one exception (`SaveableFromNode exception: Can't load abstract class ...`), and a walk
staging reads that exception as a failed staging. The Pyrelands walk look of 2026-12-13 21:27 PST ended NOT READY so: its
rebuild reloaded NS_Pyrelands_site_1_417df172fdb5_v020v1small (saved 2026-11-29, tick 677500), which names
RimMandrake.EnvironmentalHazards.RM_MapComponent_ThresholdSmokeColumn, removed by Ignition 0.2.0 at dbb3ca19ed.
The owner's ruling: no save-migration code before release; a stale save is rebuilt or re-saved on the current build.

"Ours" is a class whose namespace starts with one of ROOTS. A class of ours is held when a C# file under src/ declares a
class, struct or record of that name in that namespace (a nested `Ns.Outer+Inner` is held by `Inner` in `Ns`).
Vanilla, DLC and other authors' classes are not read: the source cannot speak for them.

The four answers stay apart: ABSENT (names a class the source lacks), CLEAN (names none), COULD NOT READ (no file, or no
readable XML), and a save that names no class of ours at all is CLEAN with 0 of ours.
Selftest: selftest_save_classes.py. Used by walk_stage.py at its decide step (stale_loads).
"""
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
ROOTS = ("RimMandrake", "RimStarWars", "RimUtinni", "JawaBench")
SKIP_DIRS = {"obj", "bin", ".git", "Transient", "node_modules"}

_NS = re.compile(r"^[ \t]*namespace[ \t]+([A-Za-z_][\w.]*)", re.M)
_DECL = re.compile(r"\b(?:class|struct|record|interface|enum)[ \t]+([A-Za-z_]\w*)")
_LINE_COMMENT = re.compile(r"//[^\n]*")
_BLOCK_COMMENT = re.compile(r"/\*.*?\*/", re.S)
_STRING = re.compile(r'@?"(?:[^"\\\n]|\\.)*"')


def _cs_files(src):
    for d, dirs, files in os.walk(src):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
        for f in files:
            if f.endswith(".cs"):
                yield os.path.join(d, f)


def held_in_text(text):
    """-> {(namespace, simple name)} declared in one C# file (comments and strings dropped first)."""
    text = _STRING.sub('""', _LINE_COMMENT.sub("", _BLOCK_COMMENT.sub("", text)))
    marks = [(m.start(), m.group(1)) for m in _NS.finditer(text)]
    out = set()
    for m in _DECL.finditer(text):
        ns = ""
        for at, name in marks:
            if at > m.start():
                break
            ns = name
        out.add((ns, m.group(1)))
    return out


_CACHE = {}


def source_classes(root=REPO):
    """-> {(namespace, simple name)} declared by every .cs under root/src (read once per process)."""
    if root in _CACHE:
        return _CACHE[root]
    out = set()
    for p in _cs_files(os.path.join(root, "src")):
        try:
            with open(p, encoding="utf-8", errors="replace") as f:
                out |= held_in_text(f.read())
        except OSError:
            continue
    _CACHE[root] = out
    return out


def ours(name):
    return name.split(".", 1)[0] in ROOTS


def _declared(name, held):
    ns, _, simple = name.rpartition(".")
    simple = simple.rsplit("+", 1)[-1].split("`", 1)[0]
    return (ns, simple) in held


def _rut_to_rm(name):
    """EnvironmentalHazards' RM_DefAliases.GetBackCompatibleType_Postfix: RimMandrake.X.RUT_Foo -> RimMandrake.X.RM_Foo."""
    ns, _, leaf = name.rpartition(".")
    if name.startswith("RimMandrake.") and leaf.startswith("RUT_") and len(leaf) > 4:
        return ns + ".RM_" + leaf[4:]
    return None


def _ninefold(name):
    """Rites' NinefoldLegacyTypesKernel.MapTypeName: RimMandrake.Ninefold.X -> RimMandrake.Utinni.Rites.X."""
    old = "RimMandrake.Ninefold."
    return "RimMandrake.Utinni.Rites." + name[len(old):] if name.startswith(old) and len(name) > len(old) else None


# The load-time type maps our source hands to the game's BackCompatibility chain: a saved name either maps to resolves.
# Each names its C# home; selftest_save_classes.py reads that home, so a map removed from the C# goes red here.
CONVERTERS = (
    (_rut_to_rm, "src/RimMandrake/EnvironmentalHazards/Source/RM_DefAliases.cs", "GetBackCompatibleType_Postfix"),
    (_ninefold, "src/RimUtinni/Rites/Source/NinefoldLegacyTypesKernel.cs", 'OldNamespace = "RimMandrake.Ninefold"'),
)


def is_held(name, held):
    if _declared(name, held):
        return True
    return any(m and _declared(m, held) for m in (f(name) for f, _home, _mark in CONVERTERS))


def save_class_names(path):
    """Return the class names in a well-formed savegame, or None if it cannot be read."""
    names = set()
    try:
        with open(path, "rb") as f:
            events = ET.iterparse(f, events=("start", "end"))
            _, root = next(events)
            if root.tag != "savegame":
                return None
            for event, element in events:
                if event == "end":
                    name = element.get("Class")
                    if name:
                        names.add(name)
                    element.clear()
    except (OSError, ET.ParseError, LookupError):
        return None
    return names



def absent(path, held=None, root=REPO):
    """-> (verdict, [absent classes], n of ours). verdict: ABSENT, CLEAN or COULD NOT READ."""
    names = save_class_names(path)
    if names is None:
        return "COULD NOT READ", [], 0
    held = source_classes(root) if held is None else held
    mine = sorted(n for n in names if ours(n))
    gone = [n for n in mine if not is_held(n, held)]
    return ("ABSENT" if gone else "CLEAN"), gone, len(mine)


def line(path, verdict, gone, n):
    base = os.path.basename(path)
    if verdict == "COULD NOT READ":
        return "COULD NOT READ %s: no file, or no savegame XML in it" % path
    if verdict == "ABSENT":
        return "ABSENT %s: names %d class(es) the source does not hold: %s" % (base, len(gone), ", ".join(gone))
    return "CLEAN %s: %d class(es) of ours, each held by the source" % (base, n)


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    if len(a) < 2 or a[0] not in ("check", "scan"):
        print(__doc__.split("\n\n")[0])
        return 2
    paths = a[1:]
    if a[0] == "scan":
        found = []
        for d in paths:
            if not os.path.isdir(d):
                print("COULD NOT READ %s: not a folder" % d)
                return 2
            found += sorted(os.path.join(d, f) for f in os.listdir(d) if f.endswith(".rws"))
        paths = found
    held = source_classes()
    counts = {"ABSENT": 0, "CLEAN": 0, "COULD NOT READ": 0}
    for p in paths:
        v, gone, n = absent(p, held)
        counts[v] += 1
        print(line(p, v, gone, n), flush=True)
    print("%d save(s): %d ABSENT, %d CLEAN, %d COULD NOT READ" % (
        len(paths), counts["ABSENT"], counts["CLEAN"], counts["COULD NOT READ"]))
    return 1 if counts["ABSENT"] else (2 if counts["COULD NOT READ"] else 0)


if __name__ == "__main__":
    sys.exit(main())
