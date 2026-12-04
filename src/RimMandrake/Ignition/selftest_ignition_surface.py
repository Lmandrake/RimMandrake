#!/usr/bin/env python3
"""Offline check: every name the runtime surface promises is in the built mod's source and defs, with its promised type.

The 19 live scenes read Ignition only through the names in scenes/surface.py (page:
design/concepts/Ignition/version/runtime_surface.md). This check reads the C# under Source/ (every partial of
RM_IgnitionMapComponent, each comp class) and the XML under Defs/, and fails for:
  - a map field or comp field that no class declares, or that is declared with another type than the page promises;
  - a comp class that does not exist;
  - a shipped def or a fixture whose defName is absent, or present under another def type;
  - a fixture that is not under Defs/Fixtures/;
  - a ThingDef name that ends with a digit (RimWorld logs a config error for it at load).
It runs no game. A field read in the game is the live scenes' job; this is the cheap gate before a deploy.

    python3 src/RimMandrake/Ignition/selftest_ignition_surface.py
Exit 0 PASS, 1 FAIL (each missing or wrong name printed), 2 could not look (the source tree is unreadable).
"""
import glob
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "scenes"))
import surface as S  # noqa: E402

SOURCE = os.path.join(HERE, "Source")
DEFS = os.path.join(HERE, "Defs")

_TYPE = {"float": "float", "int": "int", "bool": "bool", "float[]": "float[]", "int[]": "int[]", "bool[]": "bool[]",
         "List<string>": "List<string>"}


def promised_type(text):
    """'float[] map-sized: ...' -> 'float[]'."""
    head = text.split(":", 1)[0].strip()
    head = head.replace(" map-sized", "").strip()
    if head not in _TYPE:
        raise ValueError("unknown promised type %r" % head)
    return _TYPE[head]


def strip_comments(src):
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    return re.sub(r"//[^\n]*", "", src)


def class_bodies(src, name):
    """-> the bodies of every (partial) declaration of class `name` in src (brace matched)."""
    out = []
    for m in re.finditer(r"\bclass\s+%s\b[^{]*\{" % re.escape(name), src):
        depth, i = 1, m.end()
        while i < len(src) and depth:
            depth += {"{": 1, "}": -1}.get(src[i], 0)
            i += 1
        out.append(src[m.end():i - 1])
    return out


def declared_fields(bodies):
    """-> {name: type} of fields declared directly in the bodies (one nesting level: members, not locals)."""
    fields = {}
    for body in bodies:
        depth, top = 0, []
        for ch in body:
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
            elif depth == 0:
                top.append(ch)
        flat = "".join(top)
        for m in re.finditer(r"(?:public|private|internal|protected)\s+(?:static\s+)?(?:readonly\s+)?"
                             r"([A-Za-z_][\w<>\[\], ]*?)\s+([A-Za-z_]\w*)\s*(?:=[^;]*)?;", flat):
            fields[m.group(2)] = re.sub(r"\s+", "", m.group(1)).replace(",", ", ")
    return fields


def def_index():
    """-> {defName: (defType, path)} over Defs/**/*.xml."""
    idx = {}
    for path in glob.glob(os.path.join(DEFS, "**", "*.xml"), recursive=True):
        root = ET.parse(path).getroot()
        for el in root:
            dn = el.find("defName")
            if dn is not None and dn.text:
                idx[dn.text.strip()] = (el.tag, os.path.relpath(path, HERE))
    return idx


def ember_integration_findings():
    """Check the game adapter paths that the pure kernel harness cannot call."""
    game = os.path.join(SOURCE, "Game")
    with open(os.path.join(game, "Fire.cs"), encoding="utf-8") as f:
        fire = strip_comments(f.read()).split("private void TickFire(int t)", 1)[1]
    with open(os.path.join(game, "RM_IgnitionSave.cs"), encoding="utf-8") as f:
        save = strip_comments(f.read()).split("public static void LookEmbers(", 1)[1]

    off = re.search(r"if \(!S\.MovingFireEnabled\)\s*\{([^{}]*)\}", fire)
    if off is None or not re.search(r"\bTickEmbers\s*\([^;]+\);", off[1].split("return;", 1)[0]):
        yield "moving fire off must step airborne embers before returning, so an overdue flight cannot light on re-enable"

    before, after = save.split('Scribe_Values.Look(ref head, "emberHead");', 1)
    if not all(f"c.{field}" in before and re.search(rf"c\.{field}\s*=", after)
               for field in ("lastFireWind", "hasLastFireWind")):
        yield "ember save must write and restore the prior fire-step wind, so a mid-turn reload keeps the lofted drift"


def main():
    paths = glob.glob(os.path.join(SOURCE, "**", "*.cs"), recursive=True)
    paths = [p for p in paths if os.sep + "SelfTest" + os.sep not in p]
    if not paths:
        print("IGNITION_SURFACE: COULD NOT LOOK (no C# under %s)" % SOURCE)
        return 2
    src = strip_comments("\n".join(open(p, encoding="utf-8").read() for p in paths))
    bad = list(ember_integration_findings())

    comp_bodies = class_bodies(src, "RM_IgnitionMapComponent")
    if not comp_bodies:
        bad.append("class RM_IgnitionMapComponent: absent")
    mf = declared_fields(comp_bodies)
    for name, text in sorted(S.MAP_FIELDS.items()):
        want = promised_type(text)
        if name not in mf:
            bad.append("map field %s (%s): absent" % (name, want))
        elif mf[name] != want:
            bad.append("map field %s: declared %s, promised %s" % (name, mf[name], want))

    for cls, fields in sorted(S.COMPS.items()):
        bodies = class_bodies(src, cls)
        if not bodies:
            bad.append("comp class %s: absent" % cls)
            continue
        cf = declared_fields(bodies)
        for name, text in sorted(fields.items()):
            want = promised_type(text)
            if name not in cf:
                bad.append("%s.%s (%s): absent" % (cls, name, want))
            elif cf[name] != want:
                bad.append("%s.%s: declared %s, promised %s" % (cls, name, cf[name], want))

    idx = def_index() if os.path.isdir(DEFS) else {}
    for name, text in sorted(S.DEFS.items()):
        want = text.split(":", 1)[0].strip()
        if name not in idx:
            bad.append("def %s (%s): absent" % (name, want))
        elif idx[name][0] != want:
            bad.append("def %s: a %s in %s, promised %s" % (name, idx[name][0], idx[name][1], want))
    for name in sorted(S.FIXTURES):
        if name not in idx:
            bad.append("fixture %s: absent" % name)
        elif idx[name][0] != "ThingDef":
            bad.append("fixture %s: a %s, promised ThingDef" % (name, idx[name][0]))
        elif not idx[name][1].replace(os.sep, "/").startswith("Defs/Fixtures/"):
            bad.append("fixture %s: in %s, promised under Defs/Fixtures/" % (name, idx[name][1]))

    for name in sorted(list(S.DEFS) + list(S.FIXTURES)):
        if (S.DEFS.get(name, "ThingDef").startswith("ThingDef")) and name[-1:].isdigit():
            bad.append("ThingDef %s: ends with a digit, which RimWorld refuses with a config error at load" % name)

    total = len(S.MAP_FIELDS) + sum(len(f) + 1 for f in S.COMPS.values()) + len(S.DEFS) + len(S.FIXTURES) + 1
    for line in bad:
        print("MISSING " + line)
    if bad:
        print("IGNITION_SURFACE: FAIL (%d of %d promised names missing or wrong)" % (len(bad), total))
        return 1
    print("IGNITION_SURFACE: PASS (%d promised names present with their types)" % total)
    return 0


if __name__ == "__main__":
    sys.exit(main())
