#!/usr/bin/env python3
"""ColdStorage readiness: how many checks does one typical fix send back?

ColdStorage has no test table yet (no locked bars). This replay builds the table that its existing checks would make
(the offline selftest and the six clauses of coldstorage_live_proof.py), each check declaring the files and C# parts it
reads or exercises (never a whole folder), and asks the REAL change relation (rerun_relation.Relation) which checks
each real commit that changed ColdStorage's shipped code would send back. Read-only: no clone, no commit, no game.

Usage: python3 design/concepts/ColdStorage/version/readiness_replay/replay_coldstorage.py [N commits, default 24]
"""
import json
import os
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src", "RimMandrake", "rimflow"))
import rerun_relation as RR  # noqa: E402

M = "src/RimMandrake/ColdStorage/"
S = M + "Source/"
LADDER = "src/RimStarWars/Cuisine/Defs/RSW_CoolingUnits.xml"
PROBE = S + "RM_ColdStorageProof.cs::RM_ColdStorageProof,Run,%s"
CHILL = [S + "CompStorageClimate.cs", S + "StorageClimateRegistry.cs", S + "HarmonyPatches.cs",
         S + "Kernel/ColdStorageKernel.cs", M + "Defs/ColdStorage_Bases.xml", M + "Defs/ColdStorage_Units.xml", LADDER]
SEAL = [S + "CompSealed.cs", S + "SealsLine.cs", S + "HarmonyPatches.cs", S + "Kernel/ColdStorageKernel.cs",
        M + "Defs/Seals/Seals_Bases.xml", M + "Defs/Seals/Seals_Items.xml", M + "Defs/Seals/Seals_Stations.xml"]
LIVE = {
    "A1_chill": [PROBE % "RotClause"] + CHILL,
    "A2_stasis": [PROBE % "RotClause"] + CHILL + [M + "Defs/ColdStorage_StasisLockers.xml"],
    "A3_sealed": [PROBE % "RotClause"] + SEAL,
    "A4_aging": [PROBE % "Aging", S + "CompColdAging.cs"] + SEAL,
    "A5_wall": [PROBE % "Wall"] + CHILL,
    "A6_gravship": [PROBE % "Gravship"] + CHILL,
}


def tests():
    t = {"T_SELFTEST_COLDSTORAGE": {
        "id": "T_SELFTEST_COLDSTORAGE", "kind": "offline", "file": M + "selftest_coldstorage.py",
        "reads": [M + "selftest_coldstorage.py", S + "Kernel/ColdStorageKernel.cs", S + "SelfTest/Program.cs",
                  S + "ColdStorageDefs.cs", M + "Defs/ColdStorage_StasisLockers.xml",
                  M + "Defs/ColdStorage_StasisLockerPrefabs.xml", M + "Patches/ColdStorage_AncientComplexLoot.xml",
                  M + "Patches/ColdStorage_LWMDeepStorage.xml", M + "Defs/ColdStorage_Bases.xml", LADDER,
                  M + "Defs/Seals/Seals_Items.xml", M + "Defs/Seals/Seals_Recipes.xml"],
        "exercises": ["none"]}}
    for k, ex in LIVE.items():
        t[k] = {"id": k, "kind": "live_minimal", "stage": "6", "file": M + "coldstorage_live_proof.py",
                "entry": k.split("_")[0], "reads": [M + "coldstorage_live_proof.py"], "exercises": ex}
    return t


def main(n):
    paths = [M + "Source", M + "Defs", M + "Patches", LADDER]
    shas = subprocess.run(["git", "-C", ROOT, "log", "--format=%H", "--no-merges", "-n", str(n), "--"] + paths,
                          capture_output=True, text=True, check=True).stdout.split()
    T = tests()
    out = []
    for sha in shas:
        par = subprocess.run(["git", "-C", ROOT, "rev-parse", sha + "^"], capture_output=True, text=True,
                             check=True).stdout.strip()
        rel = RR.Relation(ROOT, "ColdStorage", T, new=sha, old_tests={par: T})
        got = {t: rel.touches(t, par) for t in T}
        touched = sorted(t for t, v in got.items() if v[0] == "touched")
        unread = sorted(t for t, v in got.items() if v[0] == "unreadable")
        subj = subprocess.run(["git", "-C", ROOT, "log", "-1", "--format=%s", sha], capture_output=True,
                              text=True).stdout.strip()
        rec = {"sha": sha[:10], "subject": subj[:90], "touched": touched, "unreadable": unread, "of": len(T),
               "live_back": len([x for x in touched + unread if x != "T_SELFTEST_COLDSTORAGE"])}
        out.append(rec)
        print("%s %2d+%du of %d (live %d of 6)  %s" % (rec["sha"], len(touched), len(unread), len(T),
                                                      rec["live_back"], rec["subject"][:70]), flush=True)
    back = sorted(len(r["touched"]) + len(r["unreadable"]) for r in out)
    live = sorted(r["live_back"] for r in out)
    med = (lambda xs: xs[len(xs) // 2] if xs else None)
    print("median checks sent back: %s of %d; median live clauses: %s of 6; commits: %d" % (
        med(back), len(T), med(live), len(out)))
    json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "replay_out.json"), "w"), indent=1)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 24)
