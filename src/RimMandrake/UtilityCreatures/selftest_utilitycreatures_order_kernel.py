#!/usr/bin/env python3
"""T_ORDER_KERNEL / C_ORDER_KERNEL: compiles and runs the shipped C# order validator and command state machine
(Source/Kernel/RM_OrderKernel.cs) via net8.0 SelfTest, plus verifies the shipped mod wires RM_OrderValidator
and RM_CommandRecord cleanly.

    python3 src/RimMandrake/UtilityCreatures/selftest_utilitycreatures_order_kernel.py
"""
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
import winbuild  # noqa: E402

SELFTEST = os.path.join(HERE, "Source", "SelfTest")
CSPROJ = os.path.join(SELFTEST, "RimMandrakeUtilityCreatures.SelfTest.csproj")
KERNEL = os.path.join(HERE, "Source", "Kernel")
FLOWWORKS_SRC = os.path.join(REPO, "src", "RimMandrake", "FlowWorks", "Source")


def missing_words():
    """Every state that the pane or the card can name has its words in the shipped Keyed file (a missing key would show
    the player the key itself). The states are the C# enums' own members."""
    keyed = {e.tag for e in ET.parse(os.path.join(HERE, "Languages", "English", "Keyed", "RM_UtilityCreatures.xml")).getroot()
             if (e.text or "").strip()}
    source = "".join(open(os.path.join(KERNEL, f), encoding="utf-8-sig").read() for f in sorted(os.listdir(KERNEL))
                     if f.endswith(".cs"))

    def members(enum):
        body = re.search(r"enum %s\s*\{(.*?)\}" % enum, source, re.S).group(1)
        body = re.sub(r"//[^\n]*", "", body)
        return [m for m in re.findall(r"(\w+)\s*(?:=\s*-?\d+)?\s*(?:,|$)", body) if m not in ("None", "Completed")]

    want = ["Pane_Digger_Digging", "Pane_Digger_DiggingLast", "Pane_Feller_Felling", "Pane_Feller_FellingLast",
            "Pane_Beast_GaveUp_Recovered"]
    want += ["Pane_Beast_GaveUp_" + m for m in members("RM_GiveUpReason")]
    want += ["Card_LastOrder_" + m for m in members("RM_GiveUpReason")]
    want += ["Pane_Beast_Own_" + m for m in members("RM_NatureActKind")]
    want += ["Card_OwnAct_" + m for m in members("RM_NatureActKind")]
    want += ["Card_WorkOrdered_" + m for m in members("RM_CommandKind")]
    print("pane and card states read: %d" % len(want))
    return [k for k in want if "RM_UtilityCreatures_" + k not in keyed] if len(want) >= 32 else ["(enum members not read)"]


def main():
    missing = missing_words()
    if missing:
        print("FAIL: no words shipped for: %s" % ", ".join(missing), file=sys.stderr)
        return 1
    rc, rec = winbuild.stage_build(
        CSPROJ,
        stage_name="UtilityCreaturesSelfTest",
        extra_dirs=[KERNEL, FLOWWORKS_SRC],
    )
    if rc:
        print("FAIL: UtilityCreatures SelfTest build failed", file=sys.stderr)
        return rc
    dll = winbuild.staged_win(rec, SELFTEST) + "\\bin\\Release\\net8.0\\RimMandrakeUtilityCreatures.SelfTest.dll"
    return winbuild.run_interop([winbuild.dotnet_exe(), dll, "--only", "order"], cwd=REPO, timeout=180)


if __name__ == "__main__":
    sys.exit(main())
