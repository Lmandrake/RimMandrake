#!/usr/bin/env python3
"""Offline self-test of the crew gate (only Jawas are crew; any other person aboard is a slave).

    python3 src/RimUtinni/Doctrine/selftest_crew_gate.py      exit 0 PASS, 1 FAIL

1. Builds SelfTest/ over Source/DoctrineCore/Kernel/CrewRule.cs and runs it: the answer for each way of joining.
2. Reads the files that the gate needs and no compiler checks: each text key that the C# names exists, no text key
   of the gate is unused, the letter def names a class of the DLL, the switch ships on, and the Imperial prison break
   (its detainee fights beside the clan for a few days) is marked as a quest of visitors.
"""
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
import winbuild  # noqa: E402

SRC = os.path.join(HERE, "Source", "DoctrineCore")
SELFTEST = os.path.join(HERE, "SelfTest")
PRISON_BREAK = os.path.join(REPO, "src", "RimUtinni", "BeskarArmorer", "Defs", "QuestScriptDefs", "RUT_Quest_ImperialPrisonBreak.xml")


def text(path):
    with open(path, encoding="utf-8-sig") as f:
        return f.read()


def kernel():
    rc, rec = winbuild.stage_build(os.path.join(SELFTEST, "Doctrine.SelfTest.csproj"), stage_name="DoctrineSelfTest",
                                   extra_dirs=[os.path.join(SRC, "Kernel")])
    if rc:
        return ["the kernel self-test does not build (rc %s)" % rc]
    dll = winbuild.staged_win(rec, SELFTEST) + "\\bin\\Release\\net8.0\\Doctrine.SelfTest.dll"
    r = winbuild.run_interop_captured([winbuild.dotnet_exe(), dll], cwd="/mnt/c", capture_output=True, text=True)
    print((r.stdout or r.stderr).strip()[-3000:])
    return [] if r.returncode == 0 else ["the kernel self-test failed"]


def files():
    bad = []
    cs = {f: text(os.path.join(SRC, f)) for f in sorted(os.listdir(SRC)) if f.endswith(".cs")}
    gate = "\n".join(cs.values())
    keyed = ET.parse(os.path.join(HERE, "Languages", "English", "Keyed", "RUT_Doctrine.xml")).getroot()
    have = {e.tag: (e.text or "") for e in keyed}
    used = set(re.findall(r'"(RUT_Doctrine_\w+)"', gate))
    bad += ["the C# names text key %s, which no language file holds" % k for k in sorted(used - set(have))]
    bad += ["text key %s is used nowhere" % k for k in sorted(set(have) - used)]
    want = "The clan is Jawa. This one can be sold, ransomed, enslaved or let go."
    if have.get("RUT_Doctrine_Crew_PrisonerLine") != want:
        bad.append("the prisoner tab's line is not the design's: %r" % have.get("RUT_Doctrine_Crew_PrisonerLine"))
    if not re.search(r"public bool onlyJawasAreCrew = true;", gate) or \
            not re.search(r'Scribe_Values\.Look\(ref onlyJawasAreCrew, "onlyJawasAreCrew", true\)', gate):
        bad.append("the switch onlyJawasAreCrew does not ship on, or is not saved with the default on")
    letters = os.path.join(HERE, "Defs", "LetterDefs", "RUT_CrewAsk.xml")
    if not os.path.isfile(letters):
        bad.append("no letter def at %s" % letters)
    else:
        defs = ET.parse(letters).getroot()
        ask = [d for d in defs.findall("LetterDef") if d.findtext("defName") == "RUT_CrewAsk"]
        if len(ask) != 1 or ask[0].findtext("letterClass") != "RimMandrake.Utinni.Doctrine.ChoiceLetter_CrewAsk":
            bad.append("RUT_CrewAsk must name RimMandrake.Utinni.Doctrine.ChoiceLetter_CrewAsk")
        for d in defs:
            cls = (d.findtext("letterClass") or "").rsplit(".", 1)[-1]
            if not re.search(r"class %s\b" % re.escape(cls or "?"), gate):
                bad.append("letter def %s names class %r, which the DLL does not have" % (d.findtext("defName"), cls))
            if '"%s"' % d.findtext("defName") not in gate:
                bad.append("letter def %s is used nowhere" % d.findtext("defName"))
    quest = ET.parse(PRISON_BREAK).getroot().find("QuestScriptDef")
    ext = [li for li in quest.findall("modExtensions/li") if li.get("Class") == "RimMandrake.Utinni.Doctrine.QuestOfVisitors"]
    if not ext:
        bad.append("RUT_Quest_ImperialPrisonBreak is not marked as a quest of visitors: its detainee would be enslaved")
    elif (ext[0].get("MayRequire") or "").lower() != "mandrake.rut.doctrine":
        bad.append("RUT_Quest_ImperialPrisonBreak names a Doctrine class with no MayRequire")
    if "class QuestOfVisitors" not in gate:
        bad.append("the DLL has no class QuestOfVisitors")
    return bad


def main():
    bad = kernel() + files()
    for b in bad:
        print("FAIL " + b)
    if not bad:
        print("PASS the crew gate's rule and files")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
