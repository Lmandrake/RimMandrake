#!/usr/bin/env python3
"""Source-shape guard for RIMMANDRAKE_FIX_SWITCH_STUB_MASKS_NULL_AT_LOAD (Verse-bound code: no offline C# harness runs it).

Danger guarded: loading a save that holds a power switch logged "[GimmeSomeSlack] switch stubs: System.NullReferenceException".
RM_MapComponent_CordGraph.PublishSwitchMasks marked the map mesh dirty (MapDrawer.MapMeshDirty) while Map.FinalizeInit ->
MapDrawer.RegenerateEverythingNow was still creating its Section objects, so SectionAt(..) was null (live 2026-12-14 Player.log).
The shipped shape: PublishSwitchMasks never calls MapMeshDirty itself; it goes through DirtyThingsAt, which skips a cell whose
section does not exist yet (that section regenerates in the same load loop and reads the already-published switchDrawn).

--mutate proves the guard fails on the original defect restored. Exit 0 PASS, 1 FAIL.

    python3 src/RimMandrake/GimmeSomeSlack/selftest_gss_switch_stub_masks_load.py [--mutate]
"""
import os
import sys

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Source", "RM_MapComponent_CordGraph.cs")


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
        if "SectionAt(" not in d or "== null" not in d:
            out.append("DirtyThingsAt does not skip a cell whose section is null")
        if "catch (NullReferenceException)" not in d:
            out.append("DirtyThingsAt does not survive a drawer whose section array is not built yet")
        if "MapMeshFlagDefOf.Things" not in d:
            out.append("DirtyThingsAt no longer dirties the Things layer")
    return out


def main():
    text = open(SRC, encoding="utf-8").read()
    if "--mutate" in sys.argv:
        pub = method(text, "private void PublishSwitchMasks(")
        bad = pub.replace("DirtyThingsAt(new IntVec3(kv.Key.X, 0, kv.Key.Z))",
                          "map.mapDrawer.MapMeshDirty(new IntVec3(kv.Key.X, 0, kv.Key.Z), MapMeshFlagDefOf.Things)")
        if bad == pub:
            print("FAIL: the mutation did not apply (the shipped call changed shape)")
            return 1
        fails = check(text.replace(pub, bad))
        print("mutant caught" if fails else "FAIL: the guard passes on the original defect")
        return 0 if fails else 1
    fails = check(text)
    for f in fails:
        print("FAIL:", f)
    print("FAIL" if fails else "PASS")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
