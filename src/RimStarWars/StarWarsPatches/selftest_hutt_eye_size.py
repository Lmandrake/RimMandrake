#!/usr/bin/env python3
"""selftest_hutt_eye_size.py - each eye gene that a Hutt can have draws at the user's size, 0.30, without the old face mod.

The eyes come from [LFS] Genes Expanded - Eyes at 0.21. The user settled 0.30 on 2026-08-13 ("they're supposed to be pretty
huge"). Before 2026-12-23 the size came with nodes that we put back only while Facial Animation was loaded, so without that
mod the eyes would have shrunk with no red line. Offline: the shipped patch on defs of the donor's form, and on the donor's
own files where the workshop folder is on this machine."""
import glob
import os
import sys

from lxml import etree

HERE = os.path.dirname(os.path.abspath(__file__))
RACES = os.path.join(HERE, "..", "StarWarsRaces", "Defs", "XenotypeDefs", "RimMandrakeXenotypes.xml")
DONOR = "/mnt/c/Program Files (x86)/Steam/steamapps/workshop/content/294100/2922457045"
NAME = "[LFS] Genes Expanded - Eyes"
COLOURS = ("FireRed", "MarsRed", "BurntOrange", "Tangerine", "TaxiCab", "MidasGold")
fails = []


def check(what, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + what + ("" if ok else "  %s" % (detail,)))
    if not ok:
        fails.append(what)


def run(op, defs):
    """RimWorld's FindMod, Sequence, Conditional, Add and Replace, on a tree of Defs."""
    kind = op.get("Class")
    if kind == "PatchOperationFindMod":
        nxt = op.find("match" if NAME in [li.text for li in op.findall("mods/li")] else "nomatch")
        if nxt is not None:
            run(nxt, defs)
    elif kind == "PatchOperationSequence":
        for li in op.find("operations").iterchildren("li"):
            run(li, defs)
    elif kind == "PatchOperationConditional":
        nxt = op.find("match" if defs.xpath(op.findtext("xpath")) else "nomatch")
        if nxt is not None:
            run(nxt, defs)
    elif kind in ("PatchOperationReplace", "PatchOperationAdd"):
        for node in defs.xpath(op.findtext("xpath")):
            new = [etree.fromstring(etree.tostring(v)) for v in op.find("value") if isinstance(v.tag, str)]
            if kind == "PatchOperationAdd":
                node.extend(new)
            else:
                for v in new:
                    node.addprevious(v)
                node.getparent().remove(node)
    else:
        raise ValueError("an operation this test does not know: %s" % kind)


def patched(defs):
    ops = [op for f in sorted(glob.glob(os.path.join(HERE, "Patches", "HuttEyes*.xml"))) for op in etree.parse(f).getroot().findall("Operation")]
    for op in ops:
        if NAME in [li.text for li in op.findall("mods/li")]:
            run(op, defs)
    return {g.findtext("defName"): [d.text for d in g.findall("renderNodeProperties/li/drawSize")] for g in defs.getroot().findall("GeneDef")}


def donor_form(names):
    return etree.ElementTree(etree.fromstring("<Defs>%s</Defs>" % "".join(
        "<GeneDef><defName>%s</defName><renderNodeProperties>%s</renderNodeProperties></GeneDef>" % (n, "".join(
            "<li><anchorTag>%s</anchorTag><drawSize>0.21</drawSize></li>" % a for a in ("RightEye", "LeftEye"))) for n in names)))


def main():
    ours = ["Eyes_%s_%s" % (c, f) for f in ("Reptile", "Feline") for c in COLOURS]
    hutt = [li.text for x in etree.parse(RACES).getroot().findall("XenotypeDef") if x.findtext("defName") == "RSW_RimMandrakeHutt"
            for li in x.findall("genes/li") if (li.text or "").startswith("Eyes_")]
    check("the Hutt xenotype has eye genes, and each is one that this test covers", bool(hutt) and set(hutt) <= set(ours), hutt)
    got = patched(donor_form(ours + ["Eyes_Clay_Reptile"]))
    for n in ours:
        check("%s draws two eyes at 0.30" % n, got[n] == ["0.30", "0.30"], got[n])
    check("an eye gene that no Hutt has keeps the donor's size", got["Eyes_Clay_Reptile"] == ["0.21", "0.21"], got["Eyes_Clay_Reptile"])
    nested_fa = etree.fromstring(
        '<Operation Class="PatchOperationFindMod"><mods><li>%s</li></mods>'
        '<match Class="PatchOperationFindMod"><mods><li>[NL] Facial Animation - WIP</li></mods>'
        '<match Class="PatchOperationReplace"><xpath>/Defs/GeneDef[defName="Eyes_FireRed_Reptile"]/renderNodeProperties/li/drawSize</xpath>'
        '<value><drawSize>0.30</drawSize></value></match></match></Operation>' % NAME)
    d_fa = donor_form(["Eyes_FireRed_Reptile"])
    run(nested_fa, d_fa)
    fa_sizes = [d.text for d in d_fa.getroot().findall("GeneDef/renderNodeProperties/li/drawSize")]
    check("run() skips a nested FindMod for an inactive mod (e.g. Facial Animation)", fa_sizes == ["0.21", "0.21"], fa_sizes)
    nomatch_only = etree.fromstring(
        '<Operation Class="PatchOperationFindMod"><mods><li>[NL] Facial Animation - WIP</li></mods>'
        '<nomatch Class="PatchOperationReplace"><xpath>/Defs/GeneDef[defName="Eyes_FireRed_Reptile"]/renderNodeProperties/li/drawSize</xpath>'
        '<value><drawSize>0.30</drawSize></value></nomatch></Operation>')
    d_nm = donor_form(["Eyes_FireRed_Reptile"])
    try:
        run(nomatch_only, d_nm)
        nm_sizes = [d.text for d in d_nm.getroot().findall("GeneDef/renderNodeProperties/li/drawSize")]
    except Exception as e:
        nm_sizes = "%s: %s" % (type(e).__name__, e)
    check("run() handles a FindMod with only nomatch without crashing", nm_sizes == ["0.30", "0.30"], nm_sizes)
    if os.path.isdir(DONOR):
        real = {}
        for f in glob.glob(os.path.join(DONOR, "Versions", "1.7", "Defs", "**", "*.xml"), recursive=True):
            real.update({k: v for k, v in patched(etree.parse(f)).items() if k in ours})
        check("the donor's own 1.7 defs: all twelve draw at 0.30", len(real) == 12 and all(v == ["0.30", "0.30"] for v in real.values()), real)
    else:
        print("UNMEASURED the donor's own files: %s is not on this machine" % DONOR)
    print("%s: %d failure(s)" % (os.path.basename(__file__), len(fails)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
