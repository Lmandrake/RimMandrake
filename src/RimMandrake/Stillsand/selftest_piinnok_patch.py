#!/usr/bin/env python3
"""The Stillsand's operations on the piinnok (a creature of Watchers): without Watchers the patch file does nothing and misses nothing, with it every
operation finds its place. 20 of them were red on the whole list of 2027-01-01, which had no Watchers.

    python3 src/RimMandrake/Stillsand/selftest_piinnok_patch.py
"""
import glob
import os
import sys

from lxml import etree

HERE = os.path.dirname(os.path.abspath(__file__))
WATCHERS = os.path.join(os.path.dirname(HERE), "Watchers")
PATCH = os.path.join(HERE, "Patches", "RM_Piinnok_Stillsand.xml")


def document(*mods):
    doc = etree.Element("Defs")
    for m in mods:
        for f in glob.glob(os.path.join(m, "Defs", "**", "*.xml"), recursive=True):
            doc.extend(c for c in etree.parse(f).getroot() if isinstance(c.tag, str))
    return doc


SIZE_FIELDS = ("drawSize", "baseBodySize")


def run(op, doc, names, misses, ran=None):
    cls = op.get("Class")
    if cls == "PatchOperationFindMod":
        hit = {li.text for li in op.findall("mods/li")} & names
        branch = op.find("match" if hit else "nomatch")
        return branch is None or run(branch, doc, names, misses, ran)
    if cls == "PatchOperationSequence":
        return all(run(o, doc, names, misses, ran) for o in op.findall("operations/li"))
    xp = op.findtext("xpath").strip()
    if ran is not None:
        ran.append(xp)
    places = doc.xpath("/" + xp.lstrip("/"))
    if not places:
        misses.append(xp)
    for p in places if cls == "PatchOperationAdd" else ():
        p.extend(etree.fromstring(etree.tostring(v)) for v in op.find("value"))
    return bool(places)


def check(mods, names):
    doc, misses, ran = document(*mods), [], []
    for op in etree.parse(PATCH).getroot().findall("Operation"):
        run(op, doc, names, misses, ran)
    return misses, len(doc.xpath('//BiomeDef[defName="RM_Stillsand"]/wildAnimals/RM_Piinnok')), len(ran)


def sizes():
    """The operations that give the piinnok a size. Watchers alone decides it: the size of a human eye (the user, 2026-12-31)."""
    hits = []
    for x in etree.parse(PATCH).getroot().iter("xpath"):
        xp = (x.text or "").strip()
        if "RM_Piinnok" not in xp:
            continue
        val = x.getparent().find("value")
        if any(f in xp for f in SIZE_FIELDS) or (val is not None and next(val.iter(*SIZE_FIELDS), None) is not None):
            hits.append(xp)
    return hits


def main():
    about = etree.parse(os.path.join(WATCHERS, "About", "About.xml")).getroot().findtext("name").strip()
    bad = 0
    without_misses, without_piinnok, without_ran = check([HERE], set())
    with_misses, with_piinnok, with_ran = check([HERE, WATCHERS], {about})
    for what, got, want in (
            ("without Watchers: no miss, no piinnok, no operation runs", (without_misses, without_piinnok, without_ran), ([], 0, 0)),
            ("with Watchers: no miss, the piinnok lives in the Stillsand", (with_misses, with_piinnok, with_ran > 0), ([], 1, True)),
            ("the size of the piinnok is left to Watchers", sizes(), [])):
        print("%s %s%s" % ("ok  " if got == want else "FAIL", what, "" if got == want else ": %r" % (got,)))
        bad += got != want
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
