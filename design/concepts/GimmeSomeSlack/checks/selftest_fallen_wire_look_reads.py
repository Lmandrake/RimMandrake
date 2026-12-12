#!/usr/bin/env python3
"""The live look sc_fallen_wire_curve_look gives its judge the shock cells and the drawn fallen-wire points, offline.

Danger guarded: a live judge of bar fallen_wire_curves_onto_ground said COULD NOT LOOK (LOOK-GimmeSomeSlack-live_game-1-57d6d5,
2026-12-12). The bar's last clause says the cells where the wire can shock a pawn are the cells where the wire is drawn, and the
contract (design/concepts/GimmeSomeSlack/version/judge_look_scenes.json) read only `map` and a list of things, so the packet held
neither. A contract that names the reads but leaves them out of state_reads, or reads too shallow to reach the points, or names a
field the mod has renamed, gives the judge the same empty packet.

Checks:
  1. judge_beside accepts the committed contract (check_scene_contract);
  2. a comp read in state_reads reads RM_MapComponent_Aerial.shockCells (the shock cells, whole);
  3. a comp read in state_reads reads RM_MapComponent_Aerial.lays at depth 4 or more: the drawn points sit four levels down
     (the dictionary, a cord's list of lays, a lay's fields, its list of points Pts);
  4. the mod still holds those fields in those shapes, Lays() draws from the `lays` cache, and FallenLay still keeps its
     points in Pts: a rename makes the read miss and the look stop as COULD NOT LOOK;
  5. the component name the reads give matches one map component of the mod (map_comp_read refuses an ambiguous one).
Exit 0 PASS, 1 FAIL. --live-verdict reads instead whether the newest sealed live look of the scene decided the bar.

    python3 design/concepts/GimmeSomeSlack/checks/selftest_fallen_wire_look_reads.py [--contract <path>]
"""
import json
import os
import re
import sys

# Kept outside the mod folder: a file there changes the mod's payload hash (modcheck/status.py mod_hash) and makes its runs STALE.
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", ".."))
HERE = os.path.join(REPO, "src", "RimMandrake", "GimmeSomeSlack")
CONTRACT = os.path.join(REPO, "design", "concepts", "GimmeSomeSlack", "version", "judge_look_scenes.json")
SCENE = "sc_fallen_wire_curve_look"
COMP = os.path.join(HERE, "Source", "Aerial", "RM_MapComponent_Aerial.cs")
MATH = os.path.join(HERE, "Source", "Aerial", "AerialMath.cs")
POINTS_DEPTH = 4

SHAPES = [   # (file, pattern, what)
    (COMP, r"Dictionary<int,\s*IntVec3>\s+shockCells\b", "RM_MapComponent_Aerial.shockCells, cell index -> cell"),
    (COMP, r"Dictionary<FallenCord,\s*List<FallenLay>>\s+lays\b", "RM_MapComponent_Aerial.lays, cord -> its lays"),
    (COMP, r"List<FallenLay>\s+Lays\(CompAerialAnchor a, FallenCord f\)\s*\{\s*if \(lays\.TryGetValue\(f,", "Lays() answers from the lays cache"),
    (COMP, r"lays\[f\]\s*=\s*l;", "Lays() keeps what it lays in the cache"),
    (MATH, r"class FallenLay\s*\{\s*public List<P2> Pts\b", "FallenLay keeps its drawn points in Pts"),
]


def read(path):
    with open(path, encoding="utf-8-sig") as f:
        return f.read()


VERDICTS = os.path.join(REPO, "design", "concepts", "GimmeSomeSlack", "version", "judge_looks", "verdicts.jsonl")
BAR = "fallen_wire_curves_onto_ground"


def live_verdict():
    """--live-verdict: 0 when the newest sealed look of the scene decided the bar (PASS or REFUSE, the bar not among its
    COULD NOT LOOK clauses), 1 when it did not or no look of the scene is sealed."""
    rows = []
    with open(VERDICTS, encoding="utf-8") as f:
        for line in f:
            if SCENE in line:
                r = json.loads(line)
                if r.get("scene") == SCENE:
                    rows.append(r)
    if not rows:
        print("no sealed look of %s" % SCENE)
        return 1
    r = rows[-1]
    blind = [c for c in r.get("could_not_look") or () if c.get("clause") == BAR]
    print("newest look of %s: %s %s, %s" % (SCENE, r.get("look_id"), r.get("verdict"), "COULD NOT LOOK on " + BAR if blind else "decided"))
    return 0 if r.get("verdict") in ("PASS", "REFUSE") and not blind else 1


def main(argv):
    if "--live-verdict" in argv:
        return live_verdict()
    path = argv[argv.index("--contract") + 1] if "--contract" in argv else CONTRACT
    fails = []
    contract = (json.load(open(path, encoding="utf-8")).get("scenes") or {}).get(SCENE)
    if not contract:
        print("FAIL the contract names no scene %s" % SCENE)
        return 1
    sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "rimflow"))
    import judge_beside
    try:
        judge_beside.check_scene_contract(contract)
    except judge_beside.Refused as exc:
        fails.append("judge_beside refuses the committed contract: %s" % exc)
    comps = contract.get("comp_reads") or {}
    taken = [comps[n] for n in contract.get("state_reads") or () if n in comps]
    aerial = [cr for cr in taken if cr.get("comp") and cr["comp"].lower() in "rm_mapcomponent_aerial"]
    if not any("shockCells" in cr.get("members", ()) for cr in aerial):
        fails.append("no state read reads RM_MapComponent_Aerial.shockCells: the judge gets no shock cells")
    lays = [cr for cr in aerial if "lays" in cr.get("members", ())]
    if not lays:
        fails.append("no state read reads RM_MapComponent_Aerial.lays: the judge gets no drawn points")
    elif not any(cr.get("depth", 1) >= POINTS_DEPTH for cr in lays):
        fails.append("the lays read is %s deep; the points Pts are %d down" % ([cr.get("depth", 1) for cr in lays], POINTS_DEPTH))
    for f, pat, what in SHAPES:
        if not re.search(pat, read(f)):
            fails.append("the mod no longer holds %s (/%s/ in %s)" % (what, pat, os.path.relpath(f, REPO)))
    names = set()
    for root, _dirs, files in os.walk(os.path.join(HERE, "Source")):
        for fn in files:
            if fn.endswith(".cs"):
                names |= set(re.findall(r"class\s+(\w+)\s*:\s*MapComponent\b", read(os.path.join(root, fn))))
    for cr in aerial:
        hits = sorted(n for n in names if cr["comp"].lower() in n.lower())
        if hits != ["RM_MapComponent_Aerial"]:
            fails.append("the component name %r matches %s, not RM_MapComponent_Aerial alone" % (cr["comp"], hits))
    for f in fails:
        print("FAIL " + f)
    print("sc_fallen_wire_curve_look reads: %s" % ("PASS" if not fails else "FAIL (%d)" % len(fails)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
