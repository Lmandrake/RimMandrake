#!/usr/bin/env python3
"""The floating creatures (RIMMANDRAKE_FLOATING_CREATURES_SLOWLY_BOB_AND_WANDER_OVER_A), offline. Two halves:
  1. THE LIST (python): each race that carries RM_FloatExtension stands in design/RimMandrake/floating_creatures.md with the
     same medium and a reason, each floater of that list carries it, and nothing the list leaves out does. A list or a scan
     that finds nothing fails.
  2. THE MOTION (C#): CreatureBehaviors/Source/SelfTestFloat/Program.cs over the production RM_FloatMotionMath.cs.
Not covered: the Harmony hooks, the shadow picture and the click. They need the game.

    python3 src/RimMandrake/Utils/selftest_float_motion.py
"""
import glob
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, HERE)
import winbuild  # noqa: E402

SELFTEST = os.path.join(REPO, "src", "RimMandrake", "CreatureBehaviors", "Source", "SelfTestFloat")
CSPROJ = os.path.join(SELFTEST, "RimMandrakeCreatureBehaviors.Float.SelfTest.csproj")
LIST = os.path.join(REPO, "design", "RimMandrake", "floating_creatures.md")


def listed(text):
    """{defName: medium}, and the defNames looked at and left out."""
    floats, out = {}, set()
    for m in re.finditer(r"^\| `(\w+)` \| (air|water|space|left out) \| (.+?) \|$", text, re.M):
        if m.group(2) == "left out":
            out.add(m.group(1))
        elif len(m.group(3).strip()) > 10:
            floats[m.group(1)] = m.group(2)
    return floats, out


def carried():
    found = {}
    for f in glob.glob(os.path.join(REPO, "src", "*", "*", "**", "*.xml"), recursive=True):
        with open(f, "rb") as fh:
            if b"RM_FloatExtension" not in fh.read():
                continue
        for d in ET.parse(f).getroot().iter("ThingDef"):
            for li in d.findall("modExtensions/li"):
                if (li.get("Class") or "").endswith(".RM_FloatExtension"):
                    found[d.findtext("defName")] = (li.findtext("medium") or "Air").lower()
    return found


def check_list():
    with open(LIST, encoding="utf-8") as fh:
        floats, out = listed(fh.read())
    have = carried()
    faults = []
    if len(floats) < 10 or not out:
        faults.append("the list reads %d floaters and %d left out: the table or its form is gone" % (len(floats), len(out)))
    for n in sorted(set(floats) | set(have)):
        if floats.get(n) != have.get(n):
            faults.append("%s: the list says %s, its def says %s" % (n, floats.get(n), have.get(n)))
    faults += ["%s is left out in the list and carries the extension" % n for n in sorted(out & set(have))]
    for f in faults:
        print("FAIL  " + f)
    if not faults:
        print("PASS  %d floaters, the same in the list and in the defs; %d looked at and left out" % (len(have), len(out)))
    return bool(faults)


def main():
    bad = check_list()
    rc, rec = winbuild.stage_build(CSPROJ, stage_name="CreatureBehaviorsFloatSelfTest",
                                   extra_dirs=[os.path.join(REPO, "src", "RimMandrake", "CreatureBehaviors", "Source")])
    if rc:
        print("selftest build FAILED")
        return rc
    exe = winbuild.staged_win(rec, SELFTEST) + "\\bin\\Release\\net8.0\\RimMandrakeCreatureBehaviors.Float.SelfTest.dll"
    rc = winbuild.run_interop([winbuild.dotnet_exe(), exe], cwd="/mnt/d", timeout=None)
    return rc or int(bad)


if __name__ == "__main__":
    sys.exit(main())
