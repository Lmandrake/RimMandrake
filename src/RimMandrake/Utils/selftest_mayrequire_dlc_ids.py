#!/usr/bin/env python3
"""Sweep guard: every MayRequire / MayRequireAnyOf that names a Ludeon id names a real one.

A misspelt package id (`Ludeon.RimWorld.Odysse`) loads with no error and the guarded element never loads, with the
DLC active or not (def audit of SWBestiary, outside-review/DEF_AUDIT_SWBestiary at ae2a6ba1a8a8: eight willNeverEat
entries, so those creatures ate Archean trees). The game compares package ids case-insensitively, so case is free;
the spelling is not. The Ludeon set is closed: the base game and its five expansions.

Control: a synthetic file with a misspelt id must be found, and one with an odd-case real id must not, so a clean
sweep is proven able to see the defect before it is believed.

    python3 src/RimMandrake/Utils/selftest_mayrequire_dlc_ids.py
"""
import os
import re
import sys
import tempfile

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
LUDEON = {"ludeon.rimworld", "ludeon.rimworld.royalty", "ludeon.rimworld.ideology", "ludeon.rimworld.biotech",
          "ludeon.rimworld.anomaly", "ludeon.rimworld.odyssey"}
ATTR = re.compile(r'''MayRequire(?:AnyOf)?\s*=\s*(?:"([^"]*)"|'([^']*)')''')


def bad_ids(root):
    """-> ([(relpath, line, id)], attributes read) over every *.xml under root."""
    out, read = [], 0
    for d, _dirs, files in os.walk(root):
        for fn in files:
            if not fn.endswith(".xml"):
                continue
            p = os.path.join(d, fn)
            with open(p, encoding="utf-8", errors="replace") as f:
                for n, line in enumerate(f, 1):
                    for m in ATTR.finditer(line):
                        read += 1
                        for pid in (m.group(1) or m.group(2) or "").split(","):
                            pid = pid.strip()
                            if pid.lower().startswith("ludeon.") and pid.lower() not in LUDEON:
                                out.append((os.path.relpath(p, root), n, pid))
    return out, read


def main():
    with tempfile.TemporaryDirectory() as t:
        with open(os.path.join(t, "bad.xml"), "w") as f:
            f.write('<Defs>\n<li MayRequire="Ludeon.RimWorld.Odysse">x</li>\n'
                    '<li MayRequireAnyOf="Ludeon.Rimworld.Royalty, ludeon.rimworld.biotech">y</li>\n'
                    "<li MayRequire='Ludeon.RimWorld.Odysse'>z</li>\n</Defs>\n")
        found, _ = bad_ids(t)
        expected = [("bad.xml", n, "Ludeon.RimWorld.Odysse") for n in (2, 4)]
        if found != expected:
            print("FAIL control: expected %r, got %r" % (expected, found))
            return 1
    hits, read = bad_ids(os.path.join(REPO, "src"))
    if read < 1000:
        print("FAIL sanity: only %d MayRequire attributes read; wrong root?" % read)
        return 1
    if hits:
        for h in hits:
            print("FAIL misspelt Ludeon id: %s:%d %s" % h)
        return 1
    print("PASS %d MayRequire attributes read, 0 misspelt Ludeon ids (control detected)" % read)
    return 0


if __name__ == "__main__":
    sys.exit(main())
