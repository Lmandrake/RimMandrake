#!/usr/bin/env python3
"""Make columns B and C of Ignition's second-look save: copy the raw save and give every saved smoke puff inside a B or C
station the material of that column (second_look_grid.COL_MATERIAL). Offline, WSL python; no game.

    python3 src/RimMandrake/Ignition/northstar/second_look_recolor.py <raw.rws> <out.rws>
    python3 src/RimMandrake/Ignition/northstar/second_look_recolor.py --selftest

A puff is saved as 'x;z;mass;variance;age;material;rise' (Air.cs LookPuffs; material = (int)SmokeMaterialKind) inside
<airPuffs>, <airPuffsOverhead> and <airPuffsUnderDeck>. Only the material field of a puff in a B or C station changes;
every other byte of the save is kept. The paint reads the material (RM_SmokePaint.ColorOf), the physics does not.
After a load the mod rebuilds its smoke fields from these puffs at the first air step (60 ticks), so the recolour shows
once the clock has run that step; new smoke that the fires make after that paints as shipped.
Prints one COUNT line per column and exits 0; exits 1 when the save holds no puff list or nothing was in a B or C station.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import second_look_grid as G  # noqa: E402

LISTS = ("airPuffs", "airPuffsOverhead", "airPuffsUnderDeck")
_BLOCK = re.compile(r"(<(%s)>)(.*?)(</\2>)" % "|".join(LISTS), re.S)
_LI = re.compile(r"<li>([^<]*)</li>")


def recolor(text):
    """-> (new text, {column: puffs changed}, puffs seen)."""
    counts = {c: 0 for c in G.COL_MATERIAL}
    seen = [0]

    def one(m):
        f = m.group(1).split(";")
        if len(f) != 7:
            return m.group(0)
        seen[0] += 1
        col = G.column_of(float(f[0]), float(f[1]))
        want = G.COL_MATERIAL.get(col) if col else None
        if want is None:
            return m.group(0)
        counts[col] += 1
        f[5] = str(want)
        return "<li>%s</li>" % ";".join(f)

    def block(m):
        return m.group(1) + _LI.sub(one, m.group(3)) + m.group(4)

    return _BLOCK.sub(block, text), counts, seen[0]


def _selftest():
    text = ("<x><airPuffs><li>10.5;110.5;0.3;1;30;1;1</li><li>80.5;110.5;0.3;1;30;1;1</li><li>150.5;60.5;0.2;1;30;2;0</li>"
            "<li>66.5;110.5;0.3;1;30;1;1</li></airPuffs><airPuffsOverhead><li>90.5;10.5;0.1;1;3;1;0</li></airPuffsOverhead>"
            "<airPuffsUnderDeck /></x>")
    out, counts, seen = recolor(text)
    bad = []
    if "<li>10.5;110.5;0.3;1;30;1;1</li>" not in out:
        bad.append("an A puff changed")
    if "<li>80.5;110.5;0.3;1;30;0;1</li>" not in out:
        bad.append("a B puff did not take material 0")
    if "<li>150.5;60.5;0.2;1;30;3;0</li>" not in out:
        bad.append("a C puff did not take material 3")
    if "<li>66.5;110.5;0.3;1;30;1;1</li>" not in out:
        bad.append("a puff in the gap between stations changed")
    if "<li>90.5;10.5;0.1;1;3;0;0</li>" not in out:
        bad.append("an overhead B puff did not change")
    if counts != {"A": 0, "B": 2, "C": 1} or seen != 5:
        bad.append("counts %s seen %s" % (counts, seen))
    if recolor("<x><other><li>80.5;110.5;0.3;1;30;1;1</li></other></x>")[2] != 0:
        bad.append("a list that is not a puff list was read")
    print("SELFTEST %s%s" % ("PASS" if not bad else "FAIL", "" if not bad else ": " + "; ".join(bad)))
    return 0 if not bad else 1


def main(argv):
    if argv[1:] == ["--selftest"]:
        return _selftest()
    if len(argv) != 3:
        print(__doc__)
        return 2
    with open(argv[1], encoding="utf-8", newline="") as f:
        text = f.read()
    out, counts, seen = recolor(text)
    for c in sorted(counts):
        print("COUNT %s %d puffs given material %s" % (c, counts[c], G.COL_MATERIAL[c]))
    print("SEEN %d puffs" % seen)
    if seen == 0 or counts["B"] + counts["C"] == 0:
        print("NOTHING TO RECOLOUR: no puff list, or no puff in a B or C station")
        return 1
    with open(argv[2], "w", encoding="utf-8", newline="") as f:
        f.write(out)
    print("WROTE %s" % argv[2])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
