"""Offline checks for reach_map_proof.py (REACH_MAP_BUILD_WALLS_AND_DEPTH_AGREE): its pure verdicts, its scene geometry, and
that every C# proof it calls exists in source and answers the word the script parses. No bridge."""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import reach_map_proof as R  # noqa: E402

SRC = os.path.abspath(os.path.join(HERE, "..", "Source"))
fails = []


def check(name, cond):
    print("%-4s  %s" % ("ok" if cond else "FAIL", name))
    if not cond:
        fails.append(name)


def pr(can, found, scope="True", cls=2):
    return R.parse("REACHPAIR canReach=%s found=%s veto=x inScope=%s cls=%d band=2 agree=%s" % (can, found, scope, cls, can == found))


check("agree on a cut route, control reachable: PASS", R.pair_verdict(pr(False, False), pr(True, True)) == ("PASS", "MOD"))
check("can-fail: CanReach yes, A* no (the bug) is FAIL", R.pair_verdict(pr(True, False), pr(True, True)) == ("FAIL", "MOD"))
check("can-fail: control refused while A* finds it (a false no) is FAIL", R.pair_verdict(pr(False, False), pr(False, True)) == ("FAIL", "MOD"))
check("can-fail: control both False (everything says no) is FAIL", R.pair_verdict(pr(False, False), pr(False, False))[0] == "FAIL")
check("A* finds the subject's route: the scene did not cut it: UNMEASURED SITE", R.pair_verdict(pr(True, True), pr(True, True)) == ("UNMEASURED", "SITE"))
check("the veto never judged it: UNMEASURED SITE", R.pair_verdict(pr(False, False, scope="False"), pr(True, True)) == ("UNMEASURED", "SITE"))
check("a REFUSED read: UNMEASURED", R.pair_verdict(R.parse("REFUSED: no such pawn"), pr(True, True))[0] == "UNMEASURED")
check("can-fail: subject FAIL with unread control stays FAIL (FAIL before UNMEASURED)",
      R.pair_verdict(pr(True, False), {}) == ("FAIL", "MOD"))
check("subject PASS with unread control is UNMEASURED SITE (no vacuous PASS)",
      R.pair_verdict(pr(False, False), {}) == ("UNMEASURED", "SITE"))
check("no control (the swim row): agree alone", R.pair_verdict(pr(False, False, cls=16)) == ("PASS", "MOD"))
check("non-swimmer bit read from cls", R.has_bit(pr(False, False, cls=18), 16) and not R.has_bit(pr(False, False, cls=2), 16))

walls = set(R.compound_walls())
check("compound: the gate square and the gap are open", (-1, 0) not in walls and (-1, 4) not in walls and (0, 4) not in walls and (0, 0) not in walls)
check("compound: the inner wall closes x=0 elsewhere", all((0, z) in walls for z in range(-6, 7) if z not in (0, 4)))
check("compound: closed on three sides", all((-7, z) in walls for z in range(-7, 8)) and all((x, 7) in walls and (x, -7) in walls for x in range(-7, 0)))
ww = set(R.winch_walls())
check("winch site: drawbridge_proof scene A's walls", (-2, 1) in ww and (9, -1) in ww and (-3, 0) in ww and (10, 0) in ww and len(ww) == 26)
check("ring: Chebyshev 2..3 round the island", len(R.ring((0, 0), 2, 3)) == 49 - 9 and (0, 0) not in R.ring((0, 0), 2, 3))
check("rows and owed rows named", R.ROW_IDS[0] == "REACH_WINCH_SITE" and "REACH_RESIDUAL_SOAK" in R.OWED)

def rd(builds, stepped, entries=8):
    return R.parse("WALLREACH on=True entries=%d builds=%d overTicks=1 per1000=1 lastMs=1 maxMs=1 meanMs=1 steppedFrames=%d "
                   "queries=0 vetoes=0 | RESIDUAL fails=0" % (entries, builds, stepped))


check("throttle: 8 labellings x (600/60 + 2) = 96 builds over a quiet window is PASS",
      R.throttle_verdict(rd(100, 5), rd(196, 80), 600)[:2] == ("PASS", "MOD"))
check("can-fail: the soak's ~1 build per tick (600 in 600 ticks) is FAIL",
      R.throttle_verdict(rd(100, 5), rd(700, 80), 600)[:2] == ("FAIL", "MOD"))
check("steppedFrames never moved (old DLL or unpaused window): UNMEASURED HARNESS",
      R.throttle_verdict(rd(100, 5), rd(110, 5), 600)[:2] == ("UNMEASURED", "HARNESS"))
check("a read without steppedFrames (pre-fix DLL): UNMEASURED HARNESS",
      R.throttle_verdict(R.parse("WALLREACH entries=8 builds=1"), R.parse("WALLREACH entries=8 builds=9"), 600)[0] == "UNMEASURED")
check("no build in the window (nothing went stale): UNMEASURED SITE, never a vacuous PASS",
      R.throttle_verdict(rd(100, 5), rd(100, 80), 600)[:2] == ("UNMEASURED", "SITE"))
check("the throttle row is a row", "REACH_THROTTLE_HOLDS" in R.ROW_IDS)
check("locked count parser rejects REFUSED/empty/0 and accepts >=1",
      hasattr(R, "is_locked_count")
      and not R.is_locked_count("REFUSED: err") and not R.is_locked_count("") and not R.is_locked_count("0")
      and not R.is_locked_count(None) and R.is_locked_count("1") and R.is_locked_count(2))
_rm_src = open(R.__file__, encoding="utf-8").read()
check("humanlikesSwim restore lives inside a try/finally",
      'field="humanlikesSwim", value="False"' in _rm_src
      and "finally:" in _rm_src.split('field="humanlikesSwim", value="False"', 1)[1].split('field="humanlikesSwim", value=str(hs)', 1)[0])
src_wr = open(os.path.join(SRC, "Superdeep", "RM_WallReach.cs"), encoding="utf-8").read()
check("ProofReach's timing line carries steppedFrames", '" steppedFrames=" + st.steppedFrames' in src_wr)

files = {}
for root, _, names in os.walk(SRC):
    if os.sep + "SelfTest" in root or os.sep + "obj" in root or os.sep + "bin" in root:
        continue
    for n in names:
        if n.endswith(".cs"):
            files[os.path.join(root, n)] = open(os.path.join(root, n), encoding="utf-8").read()
for (ty, method), word in R.PROOFS.items():
    cls = ty.rsplit(".", 1)[1]
    hit = [t for t in files.values() if re.search(r"\bclass %s\b" % cls, t) and re.search(r"public static string %s\(string arg\)" % method, t)]
    check("%s.%s exists (string arg)" % (cls, method), bool(hit))
    check("%s.%s answers %s" % (cls, method, word), bool(hit) and any(('"%s ' % word) in t for t in hit))

print("FAILED: %s" % fails if fails else "all ok")
sys.exit(1 if fails else 0)
