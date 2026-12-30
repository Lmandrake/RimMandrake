"""The judge of a Lantern Deep's ground and deposits (LanternDeeps/validation.py judge_deep_ground) refuses each cave that the
user would: plain rock for ground, a missing deposit, surface chunks. The bad cave is a measured one (2026-12-29)."""
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
spec = importlib.util.spec_from_file_location("ld_validation", os.path.join(HERE, "..", "LanternDeeps", "validation.py"))
V = importlib.util.module_from_spec(spec)
spec.loader.exec_module(V)

ALL = tuple(d[2] for d in V.DEEP_DEPOSITS)
TERRAIN = {"RM_LanternstoneFloor": 1374, "RM_Gloamstone_Rough": 557, "Gravel": 179, "WaterShallow": 22}
THINGS = {"RM_LanternstoneWall": 1578, "RM_Lanternstone_Small": 23, "DV_MineablePyrinth": 3, "Force_CrystalFormation_Medium": 1,
          "KOTOR_StygiumCrystal": 1, "RUT_MindstoneVein": 4, "RM_ChunkLanternstone": 7, "_loaded": ALL}
OLD_TERRAIN = {"Granite_Rough": 2747, "Marble_Rough": 1298, "Gravel": 220, "Slate_Rough": 80, "WaterShallow": 11}

bad = []


def expect(name, terrain, things, words):
    got = V.judge_deep_ground(terrain, things)
    if (not words and got) or any(not any(w in g for g in got) for w in words):
        bad.append("%s: wanted %r, got %r" % (name, words, got))


def without(*defs):
    return {k: n for k, n in THINGS.items() if k not in defs}


expect("a right cave", TERRAIN, THINGS, [])
expect("the measured old cave", OLD_TERRAIN, {"Granite": 1689, "RUT_MindstoneVein": 3, "_loaded": ALL},
       ["0% of the stone", "Granite_Rough", "no standing", "no pyrinth", "no kyber", "no stygium"])
expect("lanternstone as a patch", dict(TERRAIN, RM_LanternstoneFloor=400), THINGS, ["not its main part"])
expect("surface chunks", TERRAIN, dict(THINGS, ChunkGranite=9), ["ChunkGranite"])
expect("no crystal", TERRAIN, without("RM_Lanternstone_Small"), ["no standing"])
expect("a count of zero", TERRAIN, dict(THINGS, RM_Lanternstone_Small=0, KOTOR_StygiumCrystal=0), ["no standing", "no stygium"])
expect("pyrinth absent", TERRAIN, without("DV_MineablePyrinth"), ["no pyrinth"])
expect("kyber's mod not loaded", TERRAIN, dict(without("Force_CrystalFormation_Medium", "KOTOR_StygiumCrystal"),
                                               _loaded=("DV_MineablePyrinth", "RUT_MindstoneVein")), [])
expect("mindstone absent with its mod loaded", TERRAIN,
       dict(without("RUT_MindstoneVein"), _loaded=("RUT_MindstoneVein",)), ["no mindstone"])
print("\n".join("FAIL " + b for b in bad) or "lanterndeeps ground judge: OK (9 caves)")
sys.exit(1 if bad else 0)
