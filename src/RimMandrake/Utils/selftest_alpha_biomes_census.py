#!/usr/bin/env python3
"""selftest_alpha_biomes_census.py -- the census refuses what it should, and today's tree passes.

    python3 src/RimMandrake/Utils/selftest_alpha_biomes_census.py

Each mutant damages a copy of the real decisions or a small fake repo; none touches the tree.
Item ALPHA_BIOMES_CENSUS_THE_REST_OF_IT.
"""
import copy
import json
import os
import subprocess
import sys
import shutil
import tempfile
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import alpha_biomes_census as C  # noqa: E402

FAILS = []


def check(cond, what, detail=""):
    print(("PASS " if cond else "FAIL ") + what + ("" if cond else "  -- %s" % (detail,)))
    if not cond:
        FAILS.append(what)


def write(root, rel, text):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(text)


def fake():
    """A small repo: one ported terrain, one category row each, one comment token."""
    t = tempfile.mkdtemp()
    subprocess.run(["git", "init", "-q", t], check=True)
    fill = "".join("<!-- AB_Fill%03d -->\n" % i for i in range(120))
    write(t, "src/M/Defs/T.xml", "<Defs>\n" + fill +
          "<TerrainDef><defName>RM_Soil</defName><texturePath>X/AB_Soil_Polluted</texturePath></TerrainDef></Defs>")
    write(t, "src/M/Source/A.cs", '// AB_Soil in a comment\nclass A { string s = "http://x"; }\n')
    subprocess.run(["git", "-C", t, "add", "src"], check=True)
    cats = {c: {} for c in C.CATEGORIES}
    cats["TerrainDef"]["AB_Soil"] = {"decision": "PORTED", "to": ["RM_Soil"], "why": "x"}
    dec = {"categories": cats, "donor_counts": {c: len(cats[c]) for c in C.CATEGORIES},
           "tokens": dict({"AB_Fill%03d" % i: "fragment" for i in range(120)}, AB_Soil_Polluted="texture_or_record"),
           "live_allowed": []}
    inv = {"defs": ["AB_Soil"] + ["AB_Filler%02d" % i for i in range(60)], "abstracts": []}
    return t, dec, inv


def run(t, dec, inv):
    return C.verify(dec, inv, C.tracked(t), t, donor_root=os.path.join(t, "no_donor"))


def synthetic():
    t, dec, inv = fake()
    status, finds, notes = run(t, dec, inv)
    check(status == "CLEAN", "fixture is clean", finds)
    check(any("UNMEASURED" in n for n in notes), "an absent donor says UNMEASURED, it does not pass silently", notes)

    d = copy.deepcopy(dec)
    d["categories"]["TerrainDef"]["AB_Soil"]["decision"] = "maybe"
    check(any(f.startswith("UNDECIDED") for f in run(t, d, inv)[1]), "mutant: a row with no decision word is refused")

    d = copy.deepcopy(dec)
    d["categories"]["TerrainDef"]["AB_Soil"]["to"] = ["RM_Gone"]
    check(any(f.startswith("STALE_PORT") for f in run(t, d, inv)[1]), "mutant: a port to a missing def is refused")

    d = copy.deepcopy(dec)
    d["categories"]["WeatherDef"]["AB_Soil"] = {"decision": "PORTED", "to": ["RM_Soil"], "why": "x"}
    d["donor_counts"]["WeatherDef"] = 1
    check(any("STALE_PORT WeatherDef" in f for f in run(t, d, inv)[1]), "mutant: a port to a def of the wrong TYPE is refused")

    d = copy.deepcopy(dec)
    d["donor_counts"]["BiomeDef"] = 12
    check(any(f.startswith("COUNT BiomeDef") for f in run(t, d, inv)[1]), "mutant: a category missing rows is refused")

    d = copy.deepcopy(dec)
    d["categories"]["TerrainDef"]["AB_Soil"]["why"] = ""
    check(any(f.startswith("NO_WHY") for f in run(t, d, inv)[1]), "mutant: a decision with no reason is refused")

    d = copy.deepcopy(dec)
    d["tokens"]["AB_Vanished"] = "fragment"
    check(any(f.startswith("STALE_TOKEN") for f in run(t, d, inv)[1]), "mutant: a token gone from src is refused")

    d = copy.deepcopy(dec)
    del d["tokens"]["AB_Soil_Polluted"]
    check(any(f.startswith("UNDECIDED_TOKEN") for f in run(t, d, inv)[1]), "mutant: a new name with no decision is refused")

    i2 = {"defs": ["AB_Soil"], "abstracts": []}
    check(run(t, dec, i2)[0] == "UNMEASURED", "a blind inventory is UNMEASURED, never clean")

    missing_categories = dict(dec)
    del missing_categories["categories"]
    decisions = os.path.join(t, "decisions.json")
    inventory = os.path.join(t, "inventory.json")
    report = os.path.join(t, "report.json")
    write(t, "decisions.json", json.dumps(missing_categories))
    write(t, "inventory.json", json.dumps(inv))
    with patch.multiple(C, REPO=t, DECISIONS=decisions, INVENTORY=inventory):
        rc = C.main(["check", "--json", report])
    check(rc == 2 and C.load(report)["status"] == "UNMEASURED",
          "check with missing categories exits 2 and writes an UNMEASURED report")

    t2, d2, i3 = fake()
    write(t2, "src/M/Source/B.cs", 'class B { string s = "AB_Soil"; }\n')
    write(t2, "src/M/Defs/L.xml", "<Defs><BiomeDef><defName>RM_B</defName><w><AB_Soil>1</AB_Soil></w></BiomeDef></Defs>")
    write(t2, "src/M/Patches/P.xml", "<Patch><Operation><xpath>Defs/BiomeDef/w/AB_Soil</xpath></Operation></Patch>")
    subprocess.run(["git", "-C", t2, "add", "src"], check=True)
    finds = run(t2, d2, i3)[1]
    check(any(f.startswith("LIVE AB_Soil in src/M/Source/B.cs") for f in finds), "a live C# string is refused", finds)
    check(any(f.startswith("LIVE AB_Soil in src/M/Defs/L.xml") for f in finds), "a live XML tag is refused", finds)
    check(any(f.startswith("LIVE AB_Soil in src/M/Patches/P.xml") for f in finds), "an xpath step is refused", finds)

    # Huge Things' patches name each picture of a plant by its file name (<texture>): our own file, no reference to the donor
    def huge(token, picture, tag="texture"):
        t6, d6, i6 = fake()
        write(t6, "src/M/Huge/Patches/H.xml", "<Patch><!-- %s 1 cell --><li><%s>%s</%s></li></Patch>" % (token, tag, token, tag))
        write(t6, picture, "")
        subprocess.run(["git", "-C", t6, "add", "src"], check=True)
        os.remove(os.path.join(t6, picture))       # a slim clone: git lists the picture, the disk holds none
        return run(t6, d6, i6)[1]
    finds = huge("AB_TreeA", "src/M/Huge/Textures/Things/AB_TreeA.png")
    check(not finds, "a <texture> that names a picture of the same mod is a file name of ours", finds)
    finds = huge("AB_Soil", "src/M/Huge/Textures/Things/AB_Soil.png")
    check(not finds, "a picture of ours that kept a donor def's name is a file name too", finds)
    finds = huge("AB_TreeA", "src/M/Other/Textures/Things/AB_TreeA.png")
    check(any(f.startswith("LIVE AB_TreeA") for f in finds) and any(f.startswith("UNDECIDED_TOKEN AB_TreeA") for f in finds),
          "mutant: a <texture> with no such picture in its own mod is refused", finds)
    finds = huge("AB_Soil", "src/M/Huge/Textures/Things/AB_Soil.png", tag="plant")
    check(any(f.startswith("LIVE AB_Soil") for f in finds), "mutant: the same name in any other tag stays a live reference", finds)
    finds = huge("AB_Filler00", "src/M/Huge/Textures/Things/AB_Filler00.png")
    check(any(f.startswith("UNDECIDED_TOKEN AB_Filler00") for f in finds), "mutant: a donor def's name still needs its decision", finds)

    t3, d3, i4 = fake()
    t4 = dict(d3, tokens=dict(d3["tokens"]))
    t4["live_allowed"] = [{"token": "AB_Soil", "file": "src/M/Source/A.cs"}]
    check(any(f.startswith("STALE_ALLOW") for f in run(t3, t4, i4)[1]), "an allow row with no hit is refused")

    t5 = tempfile.mkdtemp()
    subprocess.run(["git", "init", "-q", t5], check=True)
    write(t5, "src/M/Untracked.xml", "<Defs/>")
    status = C.verify(dec, inv, C.tracked(t5), t5, donor_root=os.path.join(t5, "x"))[0]
    check(status == "UNMEASURED", "an empty tree is UNMEASURED, never clean", status)


def donor_drift():
    """The rows are tied to the donor's own install, not only to the JSON's own donor_counts."""
    t, dec, inv = fake()
    donor = os.path.join(t, "donor")

    def lay(defs_xml):
        write(donor, "1.6/Defs/Fake.xml", "<Defs>%s</Defs>" % defs_xml)
        return C.verify(dec, inv, C.tracked(t), t, donor_root=donor)

    status, finds, notes = lay("<TerrainDef><defName>AB_Soil</defName></TerrainDef>")
    check(status == "CLEAN" and not any("UNMEASURED" in n for n in notes),
          "a donor install that matches the rows is read and passes", (status, finds, notes))

    finds = lay("<TerrainDef><defName>AB_Soil</defName></TerrainDef>"
                "<WeatherDef><defName>AB_Filler00</defName></WeatherDef>")[1]
    check("DONOR_DRIFT WeatherDef AB_Filler00" in finds,
          "mutant: a donor WeatherDef the rows omit is refused, though donor_counts agree with the rows", finds)

    finds = lay("<WeatherDef><defName>AB_Soil</defName></WeatherDef>")[1]
    check("DONOR_DRIFT TerrainDef AB_Soil" in finds and "DONOR_DRIFT WeatherDef AB_Soil" in finds,
          "mutant: a row filed under the wrong donor def type is refused", finds)

    finds = lay("")[1]
    check("DONOR_DRIFT TerrainDef AB_Soil" in finds, "mutant: a row the donor does not define is refused", finds)


def real():
    dec, inv = C.load(C.DECISIONS), C.load(C.INVENTORY)
    status, finds, notes = C.verify(dec, inv, C.tracked(C.REPO), C.REPO)
    check(status == "CLEAN", "the real tree is CLEAN", finds[:5])
    total = sum(len(r) for r in dec["categories"].values())
    check(total >= 200, "the six categories hold every donor row, not a slice", total)


def main():
    # every mkdtemp lands in one root of this run's own, removed pass or fail: each run left five git repos, 2,236 of
    # the scratch cleaner's waiting clones on 2026-11-18 (selftest_clone_tests_leave_no_tmp.py)
    saved, root = tempfile.tempdir, tempfile.mkdtemp(prefix="selftest_abc_")
    tempfile.tempdir = root
    try:
        synthetic()
        donor_drift()
        real()
    finally:
        tempfile.tempdir = saved
        shutil.rmtree(root, ignore_errors=True)
    print("RESULT:", "FAIL %d" % len(FAILS) if FAILS else "PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
