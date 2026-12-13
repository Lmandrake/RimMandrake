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
Then a positive control on the real DLL: RM_Patch_PitGotoGhostSunk holds static Material fields and carries the attribute, so
read_dll must show both; with its attribute struck from the rows the lint must name it. A reader that drops static fields,
a type-name lookup that misses, or a base-chain walk that never reaches the asset roots turns the control red, so the CLEAN
above cannot come from a lint that sees nothing. The control is itself run against planted broken readers (it must go red).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
import static_asset_lint as S  # noqa: E402

DLL = os.path.join(HERE, "Assemblies", "RimMandrakeFlowWorks.dll")
CONTROL_TYPE = "RimMandrake.FlowWorks.RM_Patch_PitGotoGhostSunk"   # [StaticConstructorOnStartup], static Material circle, line
CONTROL_FIELDS = {"circle", "line"}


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


def control_cases(dll, types, read=None):
    """Positive control: the lint must see an asset static on the attributed control type and name it once the attribute is struck."""
    bad = []
    read = read or S.read_dll
    rows = read(dll)
    mine = [r for r in rows if r[0] == CONTROL_TYPE]
    if not mine:
        return ["control: type %s not read from %s" % (CONTROL_TYPE, os.path.basename(dll))]
    _, _, attributed, fields = mine[0]
    seen = [(n, t) for n, t in fields if n in CONTROL_FIELDS and t == "UnityEngine.Material"]
    if not attributed:
        bad.append("control: %s read without its [StaticConstructorOnStartup]" % CONTROL_TYPE)
    if not seen:
        bad.append("control: %s read with no static Material field (%r)" % (CONTROL_TYPE, fields))
    stripped = [(t, b, False if t == CONTROL_TYPE else a, f) for t, b, a, f in rows]
    keep = S.read_dll
    S.read_dll = lambda path: stripped
    try:
        named, _ = S.lint(dll, types)
    finally:
        S.read_dll = keep
    if not any(t == CONTROL_TYPE and f in CONTROL_FIELDS and ft == "UnityEngine.Material" for t, f, ft in named):
        bad.append("control: lint did not name %s with its attribute struck (named %d types)" % (CONTROL_TYPE, len(named)))
    return bad


def control_mutants(dll, types):
    """The control must itself go red on planted broken readers."""
    real = S.read_dll
    def no_statics(path):
        return [(t, b, a, []) for t, b, a, f in real(path)]
    def no_attribute(path):
        return [(t, b, False, f) for t, b, a, f in real(path)]
    def wrong_names(path):
        return [(t, b, a, [(n, "Some.Other") for n, _ in f]) for t, b, a, f in real(path)]
    bad = []
    for name, reader in (("reader drops static fields", no_statics), ("reader drops the attribute", no_attribute),
                         ("reader loses field type names", wrong_names)):
        if not control_cases(dll, types, read=reader):
            bad.append("control mutant %r stayed green (blind control)" % name)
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
    types = S.L.load_index([os.path.join(S.L.game_managed(), d) for d in ("Assembly-CSharp.dll", "UnityEngine.CoreModule.dll")])["types"]
    bad = control_cases(DLL, types) + control_mutants(DLL, types)
    if bad:
        for b in bad:
            print("FAIL " + b)
        return 1
    print("control ok: %s read attributed with static Material fields; named when struck; 3 broken readers turn it red" % CONTROL_TYPE)
    if rc:
        print("FAIL: FlowWorks types above would log 'probably needs a StaticConstructorOnStartup attribute' on every load")
        return 1
    print("PASS: no FlowWorks type is named by the game's StaticConstructorOnStartup startup check")
    return 0


if __name__ == "__main__":
    sys.exit(main())
