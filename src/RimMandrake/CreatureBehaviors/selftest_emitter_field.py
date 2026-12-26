#!/usr/bin/env python3
"""Orichalc, the metal of the Rakata, heals only inside the field of an emitter, and no emitter is built yet.

    python3 src/RimMandrake/CreatureBehaviors/selftest_emitter_field.py

Two halves. The rule: Source/RM_EmitterField.cs is compiled whole against stub types (Source/SelfTestEmitterField) and
run in two worlds, one with no emitter and one with a test emitter. The defs: no ThingDef under src/ that is made of
orichalc carries the game's own self-healing comp, which heals everywhere. The user's words: design/truestore/the_ship.md.
"""
import glob
import os
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(os.path.dirname(HERE))
PROJECT = os.path.join(HERE, "Source", "SelfTestEmitterField")
NAME = "RimMandrakeCreatureBehaviors.EmitterField.SelfTest"
RULE = os.path.join(HERE, "Source", "RM_EmitterField.cs")
ORICHALC = {"RM_DeadSmartsteel", "RM_LivePatternMetal"}
HEAL = "CompProperties_SelfhealHitpoints"
GATED = "RimMandrake.CreatureBehaviors.RM_CompSelfhealInEmitterField"


def heals_everywhere(roots):
    """-> (defNames made of orichalc whose self-healing is not held to a field, defNames that are held to one)"""
    if isinstance(roots, ET.Element):
        roots = [roots]
    defs = [d for root in roots for d in root.iter("ThingDef")]
    by_name = {d.get("Name"): d for d in defs if d.get("Name")}
    free, held = [], []
    for d in defs:
        if (d.get("Abstract") or "").lower() == "true":
            continue
        chain, cur, seen = [], d, set()
        while cur is not None and id(cur) not in seen:
            seen.add(id(cur))
            chain.append(cur)
            parent = cur.get("ParentName")
            cur = by_name.get(parent) if parent else None
        made_of = set()
        for node in chain:
            cl = node.find("costList")
            if cl is not None:
                made_of |= {c.tag for c in cl}
                if (cl.get("Inherit") or "").lower() == "false":
                    break
        for node in chain:
            stuff = (node.findtext("stuff") or "").strip()
            if stuff:
                made_of.add(stuff)
                break
        if not made_of & ORICHALC:
            continue
        comp_lis = []
        for node in chain:
            comps = node.find("comps")
            if comps is not None:
                comp_lis.extend(comps.findall("li"))
                if (comps.get("Inherit") or "").lower() == "false":
                    break
        for li in comp_lis:
            if li.get("Class", "").split(".")[-1] == HEAL:
                ok = (li.findtext("compClass") or "").strip() == GATED
                (held if ok else free).append(d.findtext("defName"))
    return free, held


def defs_half():
    bad = ET.fromstring("<Defs><ThingDef><defName>X</defName><costList><RM_LivePatternMetal>1</RM_LivePatternMetal>"
                        "</costList><comps><li Class='%s'/></comps></ThingDef></Defs>" % HEAL)
    assert heals_everywhere(bad) == (["X"], []), "the def check cannot see a hull that heals everywhere"
    inh_base = ET.fromstring("<Defs><ThingDef Name='Base' Abstract='True'><comps><li Class='%s'/></comps>"
                             "</ThingDef></Defs>" % HEAL)
    inh_child = ET.fromstring("<Defs><ThingDef ParentName='Base'><defName>Y</defName><costList>"
                              "<RM_LivePatternMetal>1</RM_LivePatternMetal></costList></ThingDef></Defs>")
    assert heals_everywhere([inh_base, inh_child]) == (["Y"], []), \
        "the def check cannot see an orichalc def inheriting self-healing from ParentName"
    inh_mat_base = ET.fromstring("<Defs><ThingDef Name='MatBase' Abstract='True'><costList>"
                                 "<RM_DeadSmartsteel>1</RM_DeadSmartsteel></costList></ThingDef></Defs>")
    inh_mat_child = ET.fromstring("<Defs><ThingDef ParentName='MatBase'><defName>Z</defName>"
                                  "<comps><li Class='%s'/></comps></ThingDef></Defs>" % HEAL)
    assert heals_everywhere([inh_mat_base, inh_mat_child]) == (["Z"], []), \
        "the def check cannot see a def inheriting orichalc costList from ParentName"
    override_child = ET.fromstring(
        "<Defs><ThingDef ParentName='Base'><defName>W</defName><costList><RM_LivePatternMetal>1</RM_LivePatternMetal>"
        "</costList><comps Inherit='False'><li Class='%s'><compClass>%s</compClass></li></comps></ThingDef></Defs>"
        % (HEAL, GATED))
    assert heals_everywhere([inh_base, override_child]) == ([], ["W"]), \
        "the def check did not respect Inherit='False' on comps"
    roots = []
    for path in glob.glob(os.path.join(SRC, "*", "*", "Defs", "**", "*.xml"), recursive=True):
        with open(path, "rb") as f:
            text = f.read()
        if b"ThingDef" in text:
            roots.append(ET.fromstring(text))
    free, held = heals_everywhere(roots)
    ok = not free and "RM_PatternHull" in held
    print("%s defs: orichalc heals only in a field (held: %s; heals everywhere: %s)"
          % ("PASS" if ok else "FAIL", held or "none", free or "none"))
    return ok


def rule_half():
    dotnet = shutil.which("dotnet") or os.path.expanduser("~/.dotnet/dotnet")
    if not os.path.isfile(dotnet):
        print("UNMEASURED: no dotnet on this machine, so the rule itself was not run")
        return None
    if not os.path.isfile(RULE):
        print("FAIL rule: %s does not exist" % RULE)
        return False
    # WSL has no ICU package, and its runtime can be newer than the net8.0 of the project
    env = dict(os.environ, DOTNET_SYSTEM_GLOBALIZATION_INVARIANT="1", DOTNET_ROLL_FORWARD="Major")
    with tempfile.TemporaryDirectory() as tmp:
        work = os.path.join(tmp, "SelfTestEmitterField")          # the csproj names ..\RM_EmitterField.cs
        shutil.copytree(PROJECT, work, ignore=shutil.ignore_patterns("bin", "obj"))
        shutil.copy(RULE, tmp)
        out = os.path.join(tmp, "out")
        b = subprocess.run([dotnet, "build", os.path.join(work, NAME + ".csproj"), "-o", out, "--nologo", "-v", "quiet",
                            "-nodeReuse:false", "--disable-build-servers"], capture_output=True, text=True, env=env)
        if b.returncode:
            print("FAIL rule: it does not compile\n" + b.stdout + b.stderr)
            return False
        ok = True
        for world in ([], ["emitter"]):
            r = subprocess.run([dotnet, os.path.join(out, NAME + ".dll"), *world], capture_output=True, text=True,
                               env=env)
            print(r.stdout + r.stderr, end="")
            ok = ok and r.returncode == 0 and " passed" in r.stdout
        return ok


if __name__ == "__main__":
    results = [defs_half(), rule_half()]
    sys.exit(1 if False in results else 2 if None in results else 0)
