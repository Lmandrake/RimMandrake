#!/usr/bin/env python3
# selftest-covers: src/RimMandrake/CreatureBehaviors/Source/RM_TreeCrownPatches.cs, src/RimMandrake/Ignition/Source/Game/Patches.cs
# selftest-covers: src/RimMandrake/GimmeSomeSlack/Source/RM_MapComponent_CordGraph.cs, src/RimMandrake/GimmeSomeSlack/Source/Aerial/RM_MapComponent_Aerial.cs
# selftest-covers: src/RimMandrake/GimmeSomeSlack/Source/Aerial/AerialPowerPatch.cs, src/RimMandrake/GimmeSomeSlack/Source/Aerial/RM_MapComponent_ConduitRuns.cs
# selftest-covers: src/RimMandrake/WreckedMachines/Source/RM_ProcessLists.cs, src/RimMandrake/Wreckage/Source/RM_Patch_DeconstructSalvager.cs
# selftest-covers: src/RimMandrake/TerminalBiomes/Source/RM_Patch_ScatterThingsClusterCenterGuard.cs, src/RimMandrake/FlowWorks/Source/Hose/RM_MapComponent_Hoses.cs
# selftest-covers: src/RimMandrake/MandrakePatches/Source/SouthDrawsFront/SouthDrawsFrontPatches.cs, src/RimMandrake/Stillsand/Source/RM_HorizonWarning.cs
"""A Harmony finalizer that only cleans up is `void`, never `Exception F(Exception __exception) { ...; return __exception; }`.

Harmony re-throws a RETURNED exception with `throw`, which restarts its stack trace at the patched method: the method
that really threw is gone from the log. A void finalizer re-throws with `rethrow`, which keeps it. Read on the game's
own runtime 2026-12-12: the pass-through form lost the throwing method, the void form kept it. It cost the FlowWorks
walk of that day a long hunt: CreatureBehaviors' readout finalizer turned a null in FlowWorks' spilled-water line into
"MouseoverReadoutOnGUI +0x8e6", the finalizer's own throw. A finalizer that really replaces or swallows is allowed."""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
# Named so the publish gate re-runs this test when one of them changes (evidence_covers: a covered file must be named).
KNOWN = ("RM_TreeCrownPatches.cs", "Patches.cs", "RM_MapComponent_CordGraph.cs", "RM_MapComponent_Aerial.cs",
         "AerialPowerPatch.cs", "RM_MapComponent_ConduitRuns.cs", "RM_ProcessLists.cs", "RM_Patch_DeconstructSalvager.cs",
         "RM_Patch_ScatterThingsClusterCenterGuard.cs", "RM_MapComponent_Hoses.cs", "SouthDrawsFrontPatches.cs",
         "RM_HorizonWarning.cs")
DECL = re.compile(r"\bstatic\s+(?:System\.)?Exception\s+(\w+)\s*\(([^()]*\b__exception\b[^()]*)\)")


def returns_parameter(expression):
    value = expression.strip()
    while value.startswith("(") and value.endswith(")"):
        value = value[1:-1].strip()
    return value == "__exception"


def passthroughs(source):
    """Names of the methods in C# `source` that take __exception and can only hand back that same exception."""
    src = re.sub(r"//[^\n]*|/\*.*?\*/", "", source, flags=re.S)
    found = []
    for m in DECL.finditer(src):
        rest = src[m.end():].lstrip()
        if rest.startswith("=>"):
            body, returns = "", [rest[2:].split(";", 1)[0]]
        elif rest.startswith("{"):
            depth = 0
            for end, ch in enumerate(rest):
                depth += {"{": 1, "}": -1}.get(ch, 0)
                if depth == 0:
                    break
            body = rest[: end + 1]
            returns = re.findall(r"\breturn\b\s*([^;]*);", body)
        else:
            continue
        if re.search(r"\b__exception\s*=(?!=)", body):
            continue
        if returns and all(returns_parameter(r) for r in returns):
            found.append(m.group(1))
    return found


def main():
    planted = """
        static Exception A(Exception __exception) { flag = false; return __exception; }
        private static System.Exception B(System.Exception __exception, bool __state) => __exception;
        static Exception Parenthesized(Exception __exception) { return ((__exception)); }
        static Exception Expression(Exception __exception) => ( __exception );
        static Exception Swallows(Exception __exception) { if (__exception != null) Log.Error("x"); return null; }
        static Exception Replaces(Exception __exception) { if (ok) return __exception; return null; }
        static void Keeps() { flag = false; }
    """
    if passthroughs(planted) != ["A", "B", "Parenthesized", "Expression"]:
        print("FAIL: the detector read the planted source as %s, wanted ['A', 'B', 'Parenthesized', 'Expression']" % passthroughs(planted))
        return 1
    bad, read = [], 0
    for path in sorted((ROOT / "src").rglob("*.cs")):
        rel = path.relative_to(ROOT).as_posix()
        if any(part in ("obj", "bin", "SelfTest") for part in path.parts):
            continue
        read += 1
        for name in passthroughs(path.read_text(encoding="utf-8-sig", errors="replace")):
            bad.append("%s: %s" % (rel, name))
    if not read:
        print("COULD NOT LOOK: no .cs file under %s/src" % ROOT)
        return 2
    if bad:
        print("FAIL: %d finalizer(s) re-throw and erase the stack trace; make each `void` and drop `return __exception`:"
              % len(bad))
        print("\n".join("  " + b for b in bad))
        return 1
    print("PASS: no pass-through finalizer in %d .cs files" % read)
    return 0


if __name__ == "__main__":
    sys.exit(main())
