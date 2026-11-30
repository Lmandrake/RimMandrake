"""Selftest of the pipe height function (item RIMMANDRAKE_STUDY_PIPES_AT_PITS_OFFLINE_BEFORE_ANY_CSHARP, verify list).

    python3 src/RimMandrake/FlowWorks/model/pipes_at_pits/selftest_heightfn.py          exit 0 when every check holds
    python3 src/RimMandrake/FlowWorks/model/pipes_at_pits/selftest_heightfn.py --plant  plants the fault (a riser left out at
                                                                                       a step): the riser check must go red

Checks: the same inputs give the same segments; a flat run gives one flat segment; the pieces between two cells are the same
read from either end; every step has exactly one riser (red on the planted fault); a small slice of the sweep's invariants.
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import heightfn as H  # noqa: E402
import sweep as S  # noqa: E402


def run(plant: bool) -> list[str]:
    bad = []
    # 1. determinism
    g = S.grid(7, 12, [(0, 2, 6, 5, 8), (2, 8, 5, 11, 3)])
    for cells in (S.line(3, 0, "E" * 11), S.line(0, 9, "S" * 6)):
        if H.canonical(H.layout(g, cells)) != H.canonical(H.layout(g, cells)):
            bad.append("same inputs gave different segments")
    # 2. a flat run is one flat segment (any length, either axis)
    for n in (2, 5, 30):
        flat = S.grid(3, n + 1)
        lay = H.layout(flat, S.line(1, 0, "E" * n))
        if len(lay.pieces) != 1 or lay.pieces[0].h0 != 0 or lay.pieces[0].h1 != 0 or lay.pieces[0].kind != "run":
            bad.append(f"flat run of {n} gave {len(lay.pieces)} pieces")
        flat = S.grid(n + 1, 3)
        if len(H.layout(flat, S.line(0, 1, "S" * n)).pieces) != 1:
            bad.append(f"flat north-south run of {n} is not one segment")
    # 3. read from either end: the pieces between a and b equal those between b and a, over every kind of step
    pairs = 0
    for key, grid_, path, bury in S.crossing_cases():
        if key[2] not in (1, 4, 40) or key[3] not in (1, 3):
            continue
        for a, b in zip(path, path[1:]):
            la, lb = H.Layout(), H.Layout()
            H._edge_pieces(grid_, a, b, bury, la)
            H._edge_pieces(grid_, b, a, bury, lb)
            pairs += 1
            if H.canonical(la) != H.canonical(lb):
                bad.append(f"{key}: {a}->{b} differs from {b}->{a}")
                break
        # and the whole net read from either end
        if H.canonical(H.layout(grid_, path, bury)) != H.canonical(H.layout(grid_, list(reversed(path)), bury)):
            bad.append(f"{key}: the reversed path differs")
    if pairs < 1000:
        bad.append(f"either-end check saw only {pairs} pairs")
    # 3b. the ground rule is applied (a buried pipe on ground that cannot be dug is refused); a fitted gap is not spanned
    try:
        H.layout(S.grid(3, 5), S.line(1, 0, "EEEE"), {(1, 2): 2}, diggable=lambda c: c != (1, 2))
        bad.append("a buried pipe on undiggable ground was accepted")
    except H.Refused:
        pass
    gap = S.grid(5, 7, [(0, 3, 4, 3, 8)])
    if not H.layout(gap, S.line(2, 0, "EEEEEE")).spans or H.layout(gap, S.line(2, 0, "EEEEEE"), fitted={(2, 3)}).spans:
        bad.append("the fitted-gap rule does not hold")
    # 4. a riser at every step (the planted fault leaves them out; this check must then be red)
    probs = []
    for key, grid_, path, bury in S.crossing_cases():
        if key[1] > 3 or key[3] != 1:
            continue
        lay = H.layout(grid_, path, bury, plant_no_riser=plant)
        S.check_layout(grid_, path, bury, lay, probs, str(key))
    riser_probs = [p for p in probs if "risers" in p[1]]
    if riser_probs:
        bad.append(f"riser check red: {len(riser_probs)} steps with no riser, e.g. {riser_probs[0]}")
    other = [p for p in probs if "risers" not in p[1]]
    if other and not plant:
        bad.append(f"other invariants red: {other[:3]}")
    return bad


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    plant = "--plant" in argv
    bad = run(plant)
    for b in bad:
        print("FAIL", b)
    print(("PLANTED " if plant else "") + ("PASS" if not bad else f"RED ({len(bad)})"))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
