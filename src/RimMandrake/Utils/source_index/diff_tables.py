#!/usr/bin/env python3
"""Print the markdown tables of the 1.6-to-1.7 diff page from GameVersionDiff's report.json.

Usage: python3 diff_tables.py <report.json> [<section>]   sections: summary, harmony, access, drawing, unity (default: all)
Reads body_readings.json beside this file for the verdict on each body that the tool marked 'changed'.
Exit 0 printed; 2 the report could not be read.
"""
import collections
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BODY = {
    "same-il": "same IL",
    "same-il-short-forms-differ": "same IL; short branch forms differ (a transpiler risk)",
    "il-differs-csharp-same": "IL differs, same C# (compiler noise)",
    "engine-reimplemented": "Unity API: the engine below is new (body not comparable)",
    "no-new-overload-with-this-signature": "OVERLOAD GONE in 1.7",
}
MT = {0: "", 1: " (getter)", 2: " (setter)", 3: " (constructor)", 4: " (static constructor)", 5: " (enumerator)"}


def generic(s):
    """List`1 -> List<T>: a backtick inside a markdown code span would end the span."""
    return re.sub(r"(\w)`(\d)", lambda m: m.group(1) + ("<T>" if m.group(2) == "1" else "<" + ",".join(f"T{i + 1}" for i in range(int(m.group(2)))) + ">"), s)


def row(s):
    print(generic(s))


def load(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        print(f"could not read {path}: {e}", file=sys.stderr)
        sys.exit(2)


def body_text(target_key, b, readings):
    kind = b["body"]
    if kind == "changed":
        r = readings.get(target_key)
        return f"C# differs: {r['verdict']} ({r['why']})" if r else "C# differs: UNREAD"
    return BODY.get(kind, kind)


def member_name(x):
    """The metadata name of a target: get_X / set_X for a property, .ctor / .cctor for a constructor."""
    mt, n = x["methodType"], x["name"]
    return {1: f"get_{n}", 2: f"set_{n}", 3: ".ctor", 4: ".cctor"}.get(mt, n)


def short(t):
    return t.replace("System.", "").replace("UnityEngine.", "")


def harmony(rep, readings):
    rows = collections.OrderedDict()
    for x in rep["targets"]:
        if x["source"] != "harmony-attr" or x["old"] in ("unreadable", "type-missing"):
            continue
        key = (x["type"], x["name"], x["methodType"], tuple(x["argTypes"] or []))
        e = rows.setdefault(key, {"mods": set(), "kinds": set(), "x": x})
        e["mods"].add(x["mod"].replace("RimMandrake.", "").replace("RimMandrake", ""))
        w = x["where"]
        if "[" in w:
            e["kinds"].update(k for k in w[w.rindex("[") + 1:w.rindex("]")].split(",") if k)
    print("| game method | patch | our mod(s) | type and signature in 1.7 | body 1.6 -> 1.7 |")
    print("|---|---|---|---|---|")
    for key in sorted(rows, key=lambda k: (k[0], k[1] or "", k[2])):
        e = rows[key]; x = e["x"]
        name = f"`{x['type']}.{x['name']}`{MT.get(x['methodType'], '')}"
        if x["argTypes"]:
            name += f" ({', '.join(short(a) for a in x['argTypes'])})"
        sig = "same" if x["old"] == x["new"] and x["old_sig"] == x["new_sig"] else f"{x['new']}: {x.get('new_note') or ''}"
        if x["new"] == "ok-overloaded":
            sig = f"same ({x.get('new_note')})"
        bodies = sorted({body_text(f"{x['type']}::{member_name(x)}", b, readings) for b in x.get("bodies") or []})
        row(f"| {name} | {', '.join(sorted(e['kinds'])) or '?'} | {', '.join(sorted(e['mods']))} | {sig} | {'; '.join(bodies)} |")
    print(f"\n{len(rows)} game methods.")


def access(rep, readings):
    rows = collections.OrderedDict()
    for x in rep["targets"]:
        if x["source"] == "harmony-attr" or x["old"] in ("unreadable", "type-missing"):
            continue
        key = (x["kind"], x["type"], x["name"], x["methodType"], tuple(x["argTypes"] or []))
        e = rows.setdefault(key, {"mods": set(), "srcs": set(), "x": x})
        e["mods"].add(x["mod"].replace("RimMandrake.", "").replace("RimMandrake", ""))
        e["srcs"].add(x["source"])
    print("| kind | game member | how we reach it | our mod(s) | in 1.7 | body 1.6 -> 1.7 |")
    print("|---|---|---|---|---|---|")
    for key in sorted(rows, key=lambda k: (k[0], k[1], k[2] or "")):
        e = rows[key]; x = e["x"]
        name = f"`{x['type']}.{x['name'] or '.ctor'}`{MT.get(x['methodType'], '')}"
        status = "same" if x["old"] == x["new"] and x.get("old_type") == x.get("new_type") else f"{x['new']}"
        bodies = "; ".join(sorted({body_text(f"{x['type']}::{member_name(x)}", b, readings) for b in x.get("bodies") or []})) or "-"
        row(f"| {x['kind']} | {name} | {', '.join(sorted(e['srcs']))} | {', '.join(sorted(e['mods']))} | {status} | {bodies} |")
    print(f"\n{len(rows)} game members.")


DRAWING = re.compile(r"^Verse\.(Graphic\w*|SectionLayer\w*|Section|LayerSubMesh|MapDrawLayer|MaterialPool|MaterialRequest|MeshPool|MeshMakerPlanes|MeshMakerShadows|"
                     r"Printer_\w+|GenDraw|PawnRender\w*|PawnGraphicDrawRequest|ShaderDatabase|ShaderTypeDef|ShaderPropertyIDs|SolidColorMaterials|"
                     r"MatBases|DrawBatch\w*|Altitudes|AltitudeLayer|LinkDrawerType|CameraDriver|MapDrawer|DynamicDrawManager|TexButton|"
                     r"ContentFinder`1|GraphicDatabase|GraphicUtility|OverlayDrawer|Mote\w*|Fleck\w*|Thing::Draw\w*)$|"
                     r"^RimWorld\.(SectionLayer\w*|PowerNetGraphics|OverlayDrawer|PawnOverlayDrawer|\w*Graphic\w*|MapMeshFlagDef\w*|ShaderTypeDefOf|\w*Overlay\w*)$")


def drawing(rep):
    types = {}
    for x in rep["refs"]:
        if not x["scope"].startswith("Assembly-CSharp") or not DRAWING.match(x["type"]):
            continue
        e = types.setdefault(x["type"], {"members": set(), "bad": set(), "mods": set(), "sub": set(), "ovr": collections.Counter()})
        if x["member"]:
            e["members"].add(x["member"])
        if x["new"] != "ok":
            e["bad"].add(f"{x['member']}: {x['new']}")
        e["mods"].add(x["mod"].replace("RimMandrake.", "").replace("RimMandrake", ""))
    for sc in rep["subclass"]:
        b = sc.get("base")
        if b in types or (b and DRAWING.match(b)):
            e = types.setdefault(b, {"members": set(), "bad": set(), "mods": set(), "sub": set(), "ovr": collections.Counter()})
            e["sub"].add(sc["type"].split(".")[-1])
            e["mods"].add(sc["mod"].replace("RimMandrake.", "").replace("RimMandrake", ""))
            for o in sc["overrides"]:
                e["ovr"][o["base_body"]] += 1
            e["bad"].update(sc["issues"])
    print("| game drawing type | members we call | our subclasses (overrides: base body 1.6 -> 1.7) | in 1.7 | our mods |")
    print("|---|---|---|---|---|")
    for t in sorted(types):
        e = types[t]
        ovr = ", ".join(f"{n} {BODY.get(k, k)}" for k, n in sorted(e["ovr"].items()))
        sub = f"{len(e['sub'])} ({ovr})" if e["sub"] else "-"
        mods = sorted(e["mods"])
        row(f"| `{t}` | {len(e['members'])} | {sub} | {'; '.join(sorted(e['bad'])) or 'all bind'} | {', '.join(mods) if len(mods) <= 6 else str(len(mods)) + ' mods'} |")
    print(f"\n{len(types)} game drawing types.")


def unity(rep):
    by = {}
    for x in rep["refs"]:
        if x["scope"].startswith("Assembly-CSharp"):
            continue
        k = (x["type"], x["member"] or "")
        e = by.setdefault(k, {"mods": set(), "x": x})
        e["mods"].add(x["mod"].replace("RimMandrake.", "").replace("RimMandrake", ""))
    types = collections.OrderedDict()
    for (t, m), e in sorted(by.items()):
        types.setdefault(t, []).append((m, e))
    print("| Unity type | members we use | in 1.7 `UnityStubs` | our mods |")
    print("|---|---|---|---|")
    for t, ms in types.items():
        members = [m for m, _ in ms if m]
        bad = [f"{short(m)}: {e['x']['new']}" for m, e in ms if e["x"]["new"] != "ok"]
        empty = [f"{short(m)}: {e['x']['new_body']}" for m, e in ms if e["x"].get("new_body") not in (None, "implemented")]
        mods = sorted(set().union(*[e["mods"] for _, e in ms]))
        status = "all held, all implemented" if not bad and not empty else "; ".join(bad + empty)
        shown = ", ".join(short(m).split("(")[0].split(" ")[-1] for m in members)
        row(f"| `{t}` | {shown or '(type only)'} | {status} | {', '.join(mods) if len(mods) <= 6 else str(len(mods)) + ' mods'} |")
    print(f"\n{len(types)} Unity types, {len([k for k in by if k[1]])} members.")


def summary(rep):
    d = rep["assembly_csharp_diff"]
    t = rep["targets"]
    c = collections.Counter((x["old"], x["new"]) for x in t)
    print(json.dumps({
        "assembly_csharp": {k: (v if isinstance(v, int) else len(v)) for k, v in d.items()},
        "targets_old_new": {f"{a}->{b}": n for (a, b), n in c.items()},
        "refs_not_ok_on_new": [(x["mod"], x["type"], x["member"], x["new"]) for x in rep["refs"] if x["new"] != "ok"],
        "inject_problems_new": [(x["mod"], x["where"], x["inject_new"]) for x in t if x.get("inject_new")],
        "subclass_issues": [(s["mod"], s["type"], s["issues"]) for s in rep["subclass"] if s["issues"]],
    }, indent=1))


def main():
    if len(sys.argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    rep = load(sys.argv[1])
    readings = {k: v for k, v in load(os.path.join(HERE, "body_readings.json")).items() if not k.startswith("_")}
    which = sys.argv[2] if len(sys.argv) > 2 else "all"
    for name, fn in (("summary", lambda: summary(rep)), ("harmony", lambda: harmony(rep, readings)),
                     ("access", lambda: access(rep, readings)), ("drawing", lambda: drawing(rep)), ("unity", lambda: unity(rep))):
        if which in ("all", name):
            print(f"\n<!-- {name} -->")
            fn()
    return 0


if __name__ == "__main__":
    sys.exit(main())
