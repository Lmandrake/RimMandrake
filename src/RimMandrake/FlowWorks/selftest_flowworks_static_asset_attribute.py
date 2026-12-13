#!/usr/bin/env python3
"""FlowWorks' DLL holds no type that the game's startup check names "probably needs a StaticConstructorOnStartup attribute".

DANGER GUARDED: every load of a list with FlowWorks logged one such line for each of nine types (WreckedMachines in-game
visit 1, ArchBig, 2026-12-13: 9 of the 24 load errors), so a drain_log read after a load could not read clean
(RIMMANDRAKE_MARK_FLOWWORKS_MATERIAL_CLASSES_STATIC_LOADED).
READS: src/RimMandrake/FlowWorks/Assemblies/RimMandrakeFlowWorks.dll (the shipped build, which winbuild.py stamps with
.srchash), the game's Assembly-CSharp.dll and UnityEngine.CoreModule.dll, src/RimMandrake/Utils/static_asset_lint.py.
PASS reading: the lint prints CLEAN for the DLL. FAIL reading: one NAMED line per type (9 on the build before the fix).
UNMEASURED: the game's DLLs cannot be read (the lint prints COULD NOT LOOK).
The lint's own decoder is checked first on hand-made field signatures, so a decoder that names nothing cannot read CLEAN.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
import static_asset_lint as S  # noqa: E402

DLL = os.path.join(HERE, "Assemblies", "RimMandrakeFlowWorks.dll")


def decoder_cases():
    bad = []
    # FIELD CLASS <TypeRef row 5>: coded index (5 << 2) | 1 = 21
    cases = [(bytes([0x06, 0x12, 21]), (1, 5), "a class field"),
             (bytes([0x06, 0x1D, 0x12, 21]), (1, 5), "an array field (the game unwraps arrays)"),
             (bytes([0x06, 0x1F, 0x04, 0x1D, 0x12, 21]), (1, 5), "a volatile (modreq) array field"),
             (bytes([0x06, 0x12, 0x08]), (0, 2), "a TypeDef class field"),
             (bytes([0x06, 0x15, 0x12, 21, 0x02, 0x08, 0x12, 21]), None, "a generic instance (the game names none)"),
             (bytes([0x06, 0x0C]), None, "a float field")]
    for sig, want, what in cases:
        got = S.field_type_token(sig)
        if got != want:
            bad.append("decoder: %s read %r, want %r" % (what, got, want))
    return bad


def main():
    bad = decoder_cases()
    if bad:
        for b in bad:
            print("FAIL " + b)
        return 1
    rc = S.main([DLL])
    if rc == 2:
        print("UNMEASURED, not a pass or a fail: the game's DLLs or the FlowWorks DLL could not be read")
        return 0
    if rc:
        print("FAIL: FlowWorks types above would log 'probably needs a StaticConstructorOnStartup attribute' on every load")
        return 1
    print("PASS: no FlowWorks type is named by the game's StaticConstructorOnStartup startup check")
    return 0


if __name__ == "__main__":
    sys.exit(main())
