#!/usr/bin/env python3
"""T_LIGHTS: the offline check of the lights and wealth kernel, and the drawing's use of its mirror rule.

    python3 src/RimMandrake/WreckedMachines/selftest_wm_lights.py

The danger: a machine that faces west with no lamps authored for the west borrows the east ones, on a picture the game flips, and
the glow sits on the wrong side of the machine. The rule is Verse-free (Source/Kernel/RM_WreckedMachinesLights.cs) and
SelfTest/LightsCheck.cs checks it; Source/RM_Lights.cs needs the game, so its three uses of the rule are read as text (comments
left out) and each is shown able to fail on a planted copy. That the glow lands on the lamp in play is not read here.

Exit 0 PASS; 1 FAIL; 2 COULD NOT LOOK (the self-test project did not build).
"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "Utils"))  # the shared helpers stay in src/RimMandrake/Utils
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, HERE)
import winbuild  # noqa: E402

SELFTEST = os.path.join(REPO, "src", "RimMandrake", "WreckedMachines", "Source", "SelfTest")
CSPROJ = os.path.join(SELFTEST, "RimMandrakeWreckedMachines.SelfTest.csproj")
DRAW = os.path.join(HERE, "Source", "RM_Lights.cs")

# (what, the text PostDraw must hold, the planted fault)
WIRING = (
    ("the rule is asked with the facing, the authored west lamps and the flip",
     "bool mirror = RM_WreckedMachinesLights.MirrorsSpots(parent.def.rotatable && rot == Rot4.West, Props.spotsWest.Count > 0, "
     "parent.Graphic != null && parent.Graphic.WestFlipped);", "bool mirror = false;"),
    ("a spot's place goes through the rule", "pos.x += (RM_WreckedMachinesLights.SpotX(sp.at.x, mirror) - 0.5f) * size.x;",
     "pos.x += (sp.at.x - 0.5f) * size.x;"),
    ("a spot's turn goes through the rule", "Quaternion.AngleAxis(RM_WreckedMachinesLights.SpotAngle(sp.angle, mirror), Vector3.up)",
     "Quaternion.AngleAxis(sp.angle, Vector3.up)"),
)


def unwired(text):
    code = re.sub(r"\s+", " ", re.sub(r"//[^\n]*", "", text))
    return [what for what, need, _ in WIRING if need not in code]


def main():
    with open(DRAW, encoding="utf-8") as f:
        text = f.read()
    bad = unwired(text)
    code = re.sub(r"\s+", " ", re.sub(r"//[^\n]*", "", text))
    for what, need, fault in WIRING:
        if what not in bad and what not in unwired(code.replace(need, fault)):
            bad.append("planted fault not seen: " + what)
    for what in bad:
        print("FAIL " + what)
    stage = "WreckedMachinesFuzzSelfTest"
    with winbuild.exclusive(stage):
        rc, rec = winbuild.stage_build(CSPROJ, stage_name=stage,
                                       extra_dirs=[os.path.join(REPO, "src", "RimMandrake", "WreckedMachines", "Source", "Kernel")])
        if rc:
            print("T_LIGHTS: COULD NOT LOOK (the self-test build failed, rc %s)" % rc)
            return 2
        dll = winbuild.staged_win(rec, SELFTEST) + "\\bin\\Release\\net8.0\\RimMandrakeWreckedMachines.SelfTest.dll"
        rc = winbuild.run_interop([winbuild.dotnet_exe(), dll, "--lights"], cwd="/mnt/d/Luke/dev", timeout=None)
    fail = bool(bad or rc)
    print("T_LIGHTS: %s" % ("FAIL" if fail else "PASS"))
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
