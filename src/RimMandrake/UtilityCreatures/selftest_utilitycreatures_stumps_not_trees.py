#!/usr/bin/env python3
"""T_STUMPS_NOT_TREES (bars clear_trees, inv_cutter_ordered_cut, feller_nature, inv_cutter_own_behaviour,
inv_feller_replants): a chopped or smashed stump carries plant.IsTree in RimWorld 1.7 with plant.isStump set, and
vanilla's chop-wood order skips it (Designator_PlantsHarvestWood: IsTree && !isStump). The feller must do the same,
or it fells stumps, remembers 'ChoppedStump' as a kind it felled and plants stumps as saplings (in-game visit 1,
sc_left_to_nature: felled kinds ['ChoppedStump', ...], a sapling sign over a cell with no living plant).

Every tree test in the mod's game-side source goes through RM_TreeRule.IsFellableTree, and that rule excludes stumps.

    python3 src/RimMandrake/UtilityCreatures/selftest_utilitycreatures_stumps_not_trees.py
"""
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.join(HERE, "Source")


def strip_cs_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def main():
    bad, cases = [], 0
    rule_ok = False
    for path in sorted(glob.glob(os.path.join(SOURCE, "*.cs"))):
        text = strip_cs_comments(open(path, encoding="utf-8").read())
        rel = os.path.relpath(path, HERE)
        m = re.search(r"static\s+bool\s+IsFellableTree\s*\(\s*ThingDef\s+(\w+)\s*\)(.*?)\n\t\t}", text, flags=re.S)
        if m:
            body = m.group(2)
            # A conjunction requires both a tree and absence of the stump flag.
            plant = re.escape(m.group(1)) + r"\.plant"
            rule_ok = re.fullmatch(
                rf"\s*{{\s*return\s+{re.escape(m.group(1))}\?\.plant\s*!=\s*null\s*&&\s*"
                rf"{plant}\.IsTree\s*&&\s*!\s*{plant}\.isStump\s*;\s*", body
            ) is not None
        for i, line in enumerate(text.splitlines(), 1):
            if ".IsTree" in line:
                cases += 1
                if m and m.start() <= sum(len(l) + 1 for l in text.splitlines()[:i - 1]) <= m.end():
                    continue
                bad.append("%s:%d tests IsTree directly (a stump passes): %s" % (rel, i, line.strip()))
    cases += 1
    if not rule_ok:
        bad.append("no RM_TreeRule.IsFellableTree(ThingDef) that requires IsTree and excludes plant.isStump")
    print("METRICS[stumps_not_trees]: cases_read=%d worst_faults=%d limit=0" % (cases, len(bad)))
    for b in bad:
        print("FAIL:", b, file=sys.stderr)
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
