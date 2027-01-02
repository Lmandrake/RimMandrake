#!/usr/bin/env python3
"""owners.py: what two finished mods both own, read from their files, before any game plays them together.

    python3 owners.py [--json FILE]

Three kinds, each with the two mods and what each does: one method that Harmony patches of both change (the game's own patch list
says which, patches.json of a play of the whole list; the source says only what each patch does there); one def or field that XML patches
of both change; one def that both define (HanSolo's def_twins.py). A pair's weight says how much the two can hurt each other, and the pair
plays take the heaviest first. A shared method alone is no fault: two postfixes that only read live side by side.

Not seen: a patch of a base class against one of its child. Without patches.json the source alone names the methods, and there a target
that is computed while the game runs is missed (counted as `dynamic`).
"""
import argparse
import collections
import glob
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.dirname(HERE)
for _p in (HERE, UTILS):
    if _p not in sys.path:
        sys.path.append(_p)
import builds as B  # noqa: E402
import lint_harmony_targets as L  # noqa: E402

PATCH_CALL = re.compile(r"\.Patch\s*\(\s*(?:original\s*:\s*)?AccessTools\.(?:Declared)?(Method|PropertyGetter|PropertySetter)\s*\(\s*typeof\(\s*([\w.]+)\s*\)\s*,"
                        r"\s*(?:\"(\w+)\"|nameof\(\s*([\w.]+)\s*\))")
SKIPS = re.compile(r"\bstatic\s+bool\s+(?:Prefix|\w*Prefix\w*)\s*\(")
TRANS = re.compile(r"\bIEnumerable<\s*(?:HarmonyLib\.)?CodeInstruction\s*>\s+\w+\s*\(")
SETS = re.compile(r"\bref\s+[\w.<>\[\],?]+\s+__result\b")
WEIGHT = {"transpiler": 5, "skips": 4, "result": 2, "beside": 1}


def how(body):
    """What a patch class can do to the method: rewrite it, skip it, change its answer, or run beside it."""
    return ("transpiler" if TRANS.search(body) else "skips" if SKIPS.search(body) else "result" if SETS.search(body) else "beside")


def harmony(folder):
    """-> ({(type, method): [(how, class, file:line)]}, number of patches with a computed target)."""
    out, dynamic = collections.defaultdict(list), 0
    for f in sorted(glob.glob(os.path.join(folder, "**", "*.cs"), recursive=True)):
        rel = os.path.relpath(f, folder)
        if re.search(r"(^|/)(obj|bin|SelfTest)/", rel):
            continue
        with open(f, encoding="utf-8", errors="replace") as fh:
            text = L.strip_comments(fh.read())
        if "Harmony" not in text and "AccessTools" not in text:
            continue
        for t in L.scan_text(text, rel):
            if t["kind"] == "reflect":
                continue
            if t["kind"] == "dynamic" or not t["type"] or not (t["member"] or t["mtype"]):
                dynamic += 1
                continue
            line = int(t["where"].rsplit(":", 1)[1])
            pos = sum(len(x) + 1 for x in text.split("\n")[:line - 1])
            body = L._class_body(text, pos)[1]
            m = (t["member"] or "") + {"Getter": " get", "Setter": " set", "Constructor": ".ctor"}.get(t["mtype"] or "", "")
            out[(t["type"].rsplit(".", 1)[-1], m)].append((how(body), t["cls"], t["where"]))
        for m in PATCH_CALL.finditer(text):
            name = (m.group(3) or m.group(4)).rsplit(".", 1)[-1] + {"PropertyGetter": " get", "PropertySetter": " set"}.get(m.group(1), "")
            call = text[m.start():m.start() + 700]
            kind = "transpiler" if re.search(r"transpiler\s*:", call[:400]) else "beside"
            hm = re.search(r"prefix\s*:.*?(?:nameof\(\s*([\w.]+)\s*\)|\"(\w+)\")", call[:400], re.S)
            if hm and re.search(r"\bstatic\s+bool\s+%s\s*\(" % re.escape((hm.group(1) or hm.group(2)).rsplit(".", 1)[-1]), text):
                kind = "skips"
            out[(m.group(2).rsplit(".", 1)[-1], name)].append((kind, "Patch()", "%s:%d" % (rel, text.count("\n", 0, m.start()) + 1)))
    return out, dynamic


def xpaths(folder):
    """-> {(def, field): [(what it does, value, file)]} that the folder's XML patches change. A patch that only adds items to a list, or
    a whole new def, shares nothing with another. A path that names no def is kept whole."""
    out = collections.defaultdict(list)
    for f in sorted(glob.glob(os.path.join(folder, "**", "Patches", "**", "*.xml"), recursive=True)):
        try:
            root = ET.parse(f).getroot()
        except (ET.ParseError, OSError):
            continue
        for op in root.iter():
            x = op.findtext("xpath") if isinstance(op.tag, str) else None
            kind = (op.get("Class") or "").rsplit(".", 1)[-1].replace("PatchOperation", "")
            if not x or kind not in ("Replace", "Remove", "Add", "AttributeSet", "AttributeRemove"):
                continue
            x, rel, value = " ".join(x.split()), os.path.relpath(f, folder), op.find("value")
            names = re.findall(r"defName\s*=\s*[\"']([^\"']+)[\"']", x)
            field = re.sub(r"\[[^\]]*\]", "", x).strip("/").split("/")[2:] if names else [x]
            last = re.search(r"\[([^\]]*)\]$", x)
            if last and field and names and "defName" not in last.group(1):
                field[-1] += "[%s]" % last.group(1)          # one named item of a list is a thing of its own
            text = " ".join("".join(ET.tostring(v, "unicode") for v in value).split()) if value is not None else ""
            for n in names or ["*"]:
                if kind == "Add":
                    for v in value if value is not None else ():
                        if isinstance(v.tag, str) and v.tag != "li" and x.strip("/") != "Defs":
                            out[(n, "/".join(field + [v.tag]))].append((kind, " ".join(ET.tostring(v, "unicode").split()), rel))
                else:
                    out[(n, "/".join(field) or "(whole def)")].append((kind, text, rel))
    return out


TWINS = """import json, sys
sys.path[:0] = sys.argv[1:]
import def_twins
found = def_twins.twins(json.load(sys.stdin))
print(json.dumps([[t, n, [[mod, f, repr(content)] for mod, f, content in at]] for t, n, at in found]))"""


def twins(folders):
    """-> def_twins.py's own list over these folders (each content as text), or raises with why it could not look.

    It runs in the system's Python: HanSolo's def readers need lxml, and the Python that rm-idle-play.service runs has none."""
    harness = os.path.join(B.HANSOLO, "harness")
    # budget: danger=a read hung on a dead mount holds the lane's game for good; longest=0.7 s (84 mods, Archmagi 2027-01-01)
    p = subprocess.run(["/usr/bin/python3", "-c", TWINS, harness, os.path.join(harness, "run_tools")], input=json.dumps(folders),
                       capture_output=True, text=True, timeout=600)
    if p.returncode:
        raise RuntimeError("def_twins.py could not look: " + p.stderr.strip()[-600:])
    return json.loads(p.stdout.splitlines()[-1])


def assemblies(folders):
    """-> {assembly name: folder name}: which mod a patch of the game's list belongs to."""
    return {os.path.basename(f)[:-4]: n for n, d in sorted(folders.items())
            for f in glob.glob(os.path.join(d, "**", "Assemblies", "*.dll"), recursive=True)}


def from_game(methods, asm):
    """Group each runtime method row separately. The frozen bridge omits signatures, but emits one row per MethodBase."""
    out = {}
    for i, m in enumerate(methods):
        name = re.sub(r"^([gs]et)_(\w+)$", lambda x: "%s %s" % (x.group(2), x.group(1)), m["method"])
        by = collections.defaultdict(list)
        for p in m["by"]:
            if p["assembly"] in asm:
                by[asm[p["assembly"]]].append(
                    ("transpiler" if p["kind"] == "transpiler" else "beside", p["patch"], "game"))
        out[(m["type"], name, i)] = by
    return out


def merged(game, scan):
    """The game's list says who patches a method. The source says what the patch may do there, when it knows the same patch."""
    out = {}
    for (type_name, method, index), by in game.items():
        short = type_name.rsplit(".", 1)[-1]
        candidates = scan.get((short, method), {})
        out[(short, method, index)] = {
            n: v + [x for x in candidates.get(n, []) if WEIGHT[x[0]] > 1 and
                    any((patch or "").rsplit(".", 2)[-2:-1] == [x[1]] for _, patch, _ in v)]
            for n, v in by.items()
        }
    return out


def look(folders, source, owner, patched=None):
    """folders and source {name: path}, owner {name: the mod run that owns it} -> the double owners between two different mod runs."""
    found, dyn = [], {}
    methods, fields = collections.defaultdict(dict), collections.defaultdict(dict)
    for n, d in sorted(folders.items()):
        h, dyn[n] = harmony(source[n])
        for k, v in h.items():
            methods[k][n] = v
        for k, v in xpaths(d).items():
            fields[k][n] = v
    if patched:
        methods = merged(from_game(patched, assemblies(folders)), methods)
    for method, by in methods.items():
        t, m = method[:2]
        if len({owner[n] for n in by}) > 1:
            kinds = {n: max((x[0] for x in v), key=WEIGHT.get) for n, v in by.items()}
            top = sorted((WEIGHT[k] for k in kinds.values()), reverse=True)
            found.append({"kind": "method", "what": "%s.%s" % (t, m), "weight": top[0] * top[1],
                          "by": {n: ["%s: %s at %s" % x for x in v[:4]] for n, v in by.items()}})
    for (d, f), by in fields.items():
        if len({owner[n] for n in by}) > 1:
            same = len({(o, val) for v in by.values() for o, val, _ in v}) == 1
            found.append({"kind": "field", "what": "%s: %s" % (d, f), "weight": 1 if same else 8,
                          "by": {n: ["%s %s in %s" % (o, val[:120], rel) for o, val, rel in v[:4]] for n, v in by.items()}})
    for t, n, at in twins(folders):
        mods = {m for m, _, _ in at}
        if len({owner[m] for m in mods}) > 1:
            same = len({c for _, _, c in at}) == 1
            found.append({"kind": "def", "what": "%s %s" % (t, n), "weight": 1 if same else 10,
                          "by": {m: ["%s in %s" % ("same text" if same else "different text", os.path.relpath(f, folders[m]))] for m, f, _ in at}})
    return sorted(found, key=lambda r: (-r["weight"], r["what"])), dyn


def pairs(found, owner):
    """-> [(weight, mod, mod, [what...])], the heaviest first."""
    by = collections.defaultdict(lambda: [0, []])
    for r in found:
        ms = sorted({owner[n] for n in r["by"]})
        for i, a in enumerate(ms):
            for b in ms[i + 1:]:
                by[(a, b)][0] += r["weight"]
                by[(a, b)][1].append(r["what"])
    return sorted(((w, a, b, what) for (a, b), (w, what) in by.items()), key=lambda x: (-x[0], x[1], x[2]))


def type_names(sources):
    """-> every type name that the C# of these folders patches or could patch: what the game is asked for, one name at a time."""
    names = set()
    for d in sources:
        for f in glob.glob(os.path.join(d, "**", "*.cs"), recursive=True):
            with open(f, encoding="utf-8", errors="replace") as fh:
                t = fh.read()
            if "Harmony" in t or "AccessTools" in t:
                names |= {x.split(".")[-1] for x in re.findall(r"typeof\(\s*([\w.]+)\s*\)", t)}
                names |= {x.split(":")[0].split(".")[-1] for x in re.findall(r'"([A-Z]\w+(?:\.\w+)+(?::\w+)?)"', t)}
                names |= set(re.findall(r'TypeByName\("(?:[\w.]+\.)?(\w+)"', t))
    return sorted(names)


def current(store):
    """-> ({folder: path}, {folder: path of its C#}, {folder: owner}) of the newest finished build of each folder, exported to `store`."""
    one = B.one_copy(B.inventory())
    return ({n: B.export(b, store) for n, b in one.items()}, {n: B.sources(b, store) for n, b in one.items()},
            {n: "main:" + n if b["run"] == "main" else b["run"].rsplit("-", 1)[0] for n, b in one.items()})


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--json")
    ap.add_argument("--patches", help="patches.json of a play of the whole list: the game's own patch list")
    ap.add_argument("--store", default=os.path.expanduser("~/hansolo-scratch/idle_play/builds"))
    a = ap.parse_args(argv)
    folders, source, owner = current(a.store)
    patched = json.load(open(a.patches))["methods"] if a.patches else None
    found, dyn = look(folders, source, owner, patched)
    if a.json:
        with open(a.json, "w") as fh:
            json.dump({"found": found, "dynamic": dyn, "owner": owner, "pairs": pairs(found, owner)}, fh, indent=1)
    for w, x, y, what in pairs(found, owner)[:25]:
        print("%4d  %s + %s: %s" % (w, x, y, "; ".join(what[:4])[:200]))
    n = collections.Counter(r["kind"] for r in found)
    print("owners: %d folders read; both change %d methods and %d fields, both define %d defs; %d patches with a computed target not judged"
          % (len(folders), n["method"], n["field"], n["def"], sum(dyn.values())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
