#!/usr/bin/env python3
"""Eleven mod DLLs hold no type that the game's startup check names "probably needs a StaticConstructorOnStartup attribute".

DANGER GUARDED: each of 15 types in 11 mod DLLs logged one such line on every load, so a drain_log read after a load could
not read clean and a real load fault was buried among them (RIMMANDRAKE_MARK_ELEVEN_MODS_ASSET_STATICS_LOADED_CLEAN; the
FlowWorks twin, RIMMANDRAKE_MARK_FLOWWORKS_MATERIAL_CLASSES_STATIC_LOADED, has its own test beside FlowWorks).
READS: the 11 DLLs in DLLS below (winbuild.py stamps each with .srchash), the game's Assembly-CSharp.dll and
UnityEngine.CoreModule.dll, src/RimMandrake/Utils/static_asset_lint.py.
PASS reading: the lint prints CLEAN for every DLL. FAIL reading: one NAMED line per type (15 on the builds before the fix).
UNMEASURED: the game's DLLs or a mod DLL cannot be read (the lint prints COULD NOT LOOK); exit 0 with that word.
Positive control, per DLL: the type that was fixed must be read with its [StaticConstructorOnStartup] and its static asset
field, and the lint must name it once its attribute is struck from the rows. A reader that drops static fields or the
attribute, or a lint that names nothing, turns the control red, so the CLEAN cannot come from a lint that sees nothing.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import static_asset_lint as S  # noqa: E402

SRC = os.path.normpath(os.path.join(HERE, "..", ".."))
# (DLL under src/, the type fixed in it, its static asset field, the field's asset type as the lint reads it)
DLLS = [
    ("RimMandrake/BiomesShell/Assemblies/RimMandrake.Biomes.dll",
     "RimMandrake.Biomes.RM_WorldPathsDrawn", "highlightMat", "UnityEngine.Material"),
    ("RimMandrake/CreatureBehaviors/Assemblies/RimMandrake.CreatureBehaviors.dll",
     "RimMandrake.CreatureBehaviors.RM_GameCondition_Mirage", "bandMat", "UnityEngine.Material"),
    ("RimMandrake/FlameStatues/Assemblies/RimMandrake.FlameStatues.dll",
     "RimMandrake.FlameStatues.RM_CompFlamePoints", "fireFrames", "RimMandrake.FlameStatues.RM_FireFrames"),
    ("RimMandrake/GimmeSomeSlack/Assemblies/RimMandrakeGimmeSomeSlack.dll",
     "RimMandrake.GimmeSomeSlack.SwitchLightDraw", "lens", "UnityEngine.Material"),
    ("RimMandrake/Graffiti/Assemblies/RimMandrakeGraffiti.dll",
     "RimMandrake.Graffiti.WallPlane", "glintTex", "UnityEngine.Texture2D"),
    ("RimMandrake/Ignition/Assemblies/RimMandrakeIgnition.dll",
     "RimMandrake.Ignition.RM_PawnSootDrawer", "smudgeTex", "UnityEngine.Texture2D"),
    ("RimMandrake/RustCathedral/Assemblies/RimMandrake.RustCathedral.Hum.dll",
     "RimMandrake.RustCathedral.Hum.RM_MapComponent_HullBoltMarks", "mat", "UnityEngine.Material"),
    ("RimMandrake/SolarMirrors/Assemblies/RimMandrake.SolarMirrors.dll",
     "RimMandrake.SolarMirrors.RM_MapComponent_MirrorLight", "spotMats", "UnityEngine.Material"),
    ("RimMandrake/Stillsand/Assemblies/RimMandrake.Stillsand.dll",
     "RimMandrake.Stillsand.RM_MapComponent_WetSand", "stainMats", "UnityEngine.Material"),
    ("RimMandrake/TheSump/Assemblies/RimMandrake.TheSump.dll",
     "RimMandrake.TheSump.RM_CapstanTurret", "topGraphic", "Verse.Graphic"),
    ("RimUtinni/Rites/Assemblies/RimMandrake.Utinni.Rites.dll",
     "RimMandrake.Utinni.Rites.Patch_LeaveBehind_Gizmo", "icon", "UnityEngine.Texture2D"),
]


def control(dll, ctype, field, ftype, types):
    """The fixed type must read attributed with its asset field, and be named once its attribute is struck."""
    rows = S.read_dll(dll)
    mine = [r for r in rows if r[0] == ctype]
    if not mine:
        return ["control: type %s not read from %s" % (ctype, os.path.basename(dll))]
    _, _, attributed, fields = mine[0]
    bad = []
    if not attributed:
        bad.append("control: %s read without its [StaticConstructorOnStartup]" % ctype)
    if (field, ftype) not in fields:
        bad.append("control: %s read without static field %s of %s (%r)" % (ctype, field, ftype, fields))
    stripped = [(t, b, False if t == ctype else a, f) for t, b, a, f in rows]
    keep = S.read_dll
    S.read_dll = lambda path: stripped
    try:
        named, _ = S.lint(dll, types)
    finally:
        S.read_dll = keep
    if not any(t == ctype for t, _f, _ft in named):
        bad.append("control: lint did not name %s with its attribute struck (named %d types)" % (ctype, len(named)))
    return bad


def main():
    paths = [os.path.join(SRC, rel) for rel, _t, _f, _ft in DLLS]
    rc = S.main(paths)
    if rc == 2:
        print("UNMEASURED, not a pass or a fail: the game's DLLs or a mod DLL could not be read")
        return 0
    types = S.L.load_index([os.path.join(S.L.game_managed(), d)
                            for d in ("Assembly-CSharp.dll", "UnityEngine.CoreModule.dll")])["types"]
    bad = []
    for path, (_rel, ctype, field, ftype) in zip(paths, DLLS):
        bad += control(path, ctype, field, ftype, types)
    if bad:
        for b in bad:
            print("FAIL " + b)
        return 1
    print("control ok: in each of %d DLLs the fixed type reads attributed with its asset field and is named when struck"
          % len(DLLS))
    if rc:
        print("FAIL: the types above would log 'probably needs a StaticConstructorOnStartup attribute' on every load")
        return 1
    print("PASS: no type in the %d DLLs is named by the game's StaticConstructorOnStartup startup check" % len(DLLS))
    return 0


if __name__ == "__main__":
    sys.exit(main())
