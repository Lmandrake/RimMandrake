#!/usr/bin/env python3
"""Source-shape guard for RIMMANDRAKE_FIX_SWITCH_STUB_MASKS_NULL_AT_LOAD (Verse-bound code: no offline C# harness runs it).

Danger guarded: loading a save that holds a power switch logged "[GimmeSomeSlack] switch stubs: System.NullReferenceException".
RM_MapComponent_CordGraph.PublishSwitchMasks marked the map mesh dirty (MapDrawer.MapMeshDirty) while Map.FinalizeInit ->
MapDrawer.RegenerateEverythingNow was still creating its Section objects, so SectionAt(..) was null (live 2026-12-14 Player.log).
The shipped shape: PublishSwitchMasks never calls MapMeshDirty itself; it goes through DirtyThingsAt, which skips a cell whose
section does not exist yet (that section regenerates in the same load loop and reads the already-published switchDrawn).

--mutate checks both a direct dirty call and a dirty call before the section guard. Exit 0 PASS, 1 FAIL.

    python3 src/RimMandrake/GimmeSomeSlack/selftest_gss_switch_stub_masks_load.py [--mutate]
"""
import os
import re
import sys

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Source", "RM_MapComponent_CordGraph.cs")


SECTION_GUARD = re.compile(
    r"try\s*\{\s*if\s*\(\s*map\.mapDrawer\.SectionAt\(\s*c\s*\)\s*==\s*null\s*\)\s*return\s*;\s*\}"
    r"\s*catch\s*\(\s*NullReferenceException\s*\)\s*\{\s*return\s*;\s*\}"
)
DIRTY_CALL = "map.mapDrawer.MapMeshDirty(c, MapMeshFlagDefOf.Things);"


def method(text, header):
    i = text.index(header)
    j = text.index("\n        }\n", i)
    return text[i:j]


def check(text):
    out = []
    pub = method(text, "private void PublishSwitchMasks(")
    if "MapMeshDirty" in pub:
        out.append("PublishSwitchMasks calls MapMeshDirty itself: it throws while the map drawer's sections are still being created")
    if "DirtyThingsAt(" not in pub:
        out.append("PublishSwitchMasks does not mark its cells through DirtyThingsAt")
    if "private void DirtyThingsAt(" not in text:
        out.append("DirtyThingsAt is missing")
    else:
        d = method(text, "private void DirtyThingsAt(")
        code = re.sub(r"//[^\n]*|/\*.*?\*/", "", d, flags=re.S)
        before, call, rest = code.partition("MapMeshDirty")
        if not SECTION_GUARD.search(before):
            out.append("DirtyThingsAt must return on a null section or missing section array before dirtying")
        if not call or "MapMeshFlagDefOf.Things" not in rest.partition(";")[0]:
            out.append("DirtyThingsAt no longer dirties the Things layer")
    return out


def main():
    text = open(SRC, encoding="utf-8").read()
    fails = check(text)
    if fails:
        for failure in fails:
            print("FAIL:", failure)
        return 1
    if "--mutate" in sys.argv:
        pub = method(text, "private void PublishSwitchMasks(")
        bad = pub.replace("DirtyThingsAt(new IntVec3(kv.Key.X, 0, kv.Key.Z))",
                          "map.mapDrawer.MapMeshDirty(new IntVec3(kv.Key.X, 0, kv.Key.Z), MapMeshFlagDefOf.Things)")
        if bad == pub:
            print("FAIL: the mutation did not apply (the shipped call changed shape)")
            return 1
        fails = check(text.replace(pub, bad))
        if not fails:
            print("FAIL: the guard passes on the original defect")
            return 1

        helper = method(text, "private void DirtyThingsAt(")
        before, call, after = helper.partition(DIRTY_CALL)
        guard = SECTION_GUARD.search(before)
        if not call or not guard:
            print("FAIL: could not move the Things dirty call before the section guard")
            return 1
        early = before[:guard.start()] + call + "\n            " + before[guard.start():] + after
        if not check(text.replace(helper, early)):
            print("FAIL: the guard accepts MapMeshDirty before the section check")
            return 1
        print("mutant caught: direct call and early dirty call")
        return 0
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
