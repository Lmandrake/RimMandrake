#!/usr/bin/env python3
"""Selftest of the fountain's moving-liquid renderer (jet.py), RIMMANDRAKE_PROVE_FOUNTAIN_JET_OFFLINE_READS_AS_FOUNTAIN.

Checks (each a PASS/FAIL line):
  pure        the same inputs give the same frame, bit for bit, even after other frames were drawn in between
  loop        frame(t) and frame(t + P) are equal, bit for bit (several cases: gauge, wind, mucus, lit tar, frozen)
  flow0       at flow 0 no liquid is drawn: no quad, and the frame equals the dry picture on the ground
  planted     a planted fault, a particle pool carried from frame to frame, turns check "pure" red

The frames need the committed fountain pictures (media). In a slim clone without them it prints the unmeasured
phrase and exits 0: a missing picture is no finding about the renderer.
"""
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import jet  # noqa: E402

UNMEASURED = "UNMEASURED, not a pass or a fail"


def frame_bytes(geom_fn, tick, case):
    return jet.render(geom_fn(tick, case), case).tobytes()


def check_pure(geom_fn, cases):
    """Frame at tick 50 drawn first, then after frames 10..49 were drawn: must be identical."""
    bad = []
    for c in cases:
        a = frame_bytes(geom_fn, 50, c)
        for t in range(10, 50, 7):
            geom_fn(t, c)
        b = frame_bytes(geom_fn, 50, c)
        if a != b:
            bad.append(f"{c.design} {c.liquid} {c.schedule}")
    return bad


def check_loop(cases):
    bad = []
    for c in cases:
        for t in (0, 33, c.period_ticks - 1):
            if frame_bytes(jet.geometry, t, c) != frame_bytes(jet.geometry, t + c.period_ticks, c):
                bad.append(f"{c.design} {c.liquid} {c.schedule} t={t}")
            if frame_bytes(jet.geometry, t, c) != frame_bytes(jet.geometry, t + 7 * c.period_ticks, c):
                bad.append(f"{c.design} {c.liquid} {c.schedule} t={t} +7P")
    return bad


def check_flow0():
    bad = []
    for d in "ABC":
        for lq in ("water", "mucus", "tar"):
            c = jet.Case(design=d, liquid=lq, schedule="off", wind=0.6)
            for t in (0, 40, 199):
                g = jet.geometry(t, c)
                if g.liquid_quads() != 0:
                    bad.append(f"{d} {lq} t={t}: {g.liquid_quads()} quads")
                if jet.render(g, c).tobytes() != jet._canvas(d).tobytes():
                    bad.append(f"{d} {lq} t={t}: frame differs from the dry picture")
    # the gauge's off phase (its first second) draws nothing either, once the parcels in flight have landed
    c = jet.Case(design="B", schedule="gauge", period_ticks=720)
    g = jet.geometry(58, c)
    if g.liquid_quads() != 0:
        bad.append(f"gauge off phase: {g.liquid_quads()} quads")
    return bad


class CarriedPool:
    """The planted fault: a particle pool kept between calls and stepped each call (the thing jet.py must not do)."""

    def __init__(self):
        self.p = np.zeros((0, 3))

    def __call__(self, tick, case):
        g = jet.geometry(tick, case)
        self.p = np.vstack([self.p, [[128.0, 84.0, 0.0]]])[-40:]     # spawn one each call
        self.p[:, 0] += 3.0                                          # step every particle
        self.p[:, 1] += 2.0
        r = np.full(len(self.p), 1.5)
        g.blobs.append(dict(x=self.p[:, 0].copy(), y=self.p[:, 1].copy(), ux=r, uy=r * 0, r=r,
                            rgba=np.tile([200.0, 230, 250, 220], (len(self.p), 1)), hi=None))
        return g


def main():
    for k in "ABC":
        for part in ("dry", "wet", "water_f1"):
            p = jet.ART / f"RM_Fountain_{k}_{part}.png"
            try:
                ok = p.stat().st_size > 0 and p.read_bytes()[:4] == b"\x89PNG"
            except OSError:
                ok = False
            if not ok:
                print(f"fountain picture missing ({p.name}; a slim clone): {UNMEASURED}")
                return 0
    cases = [jet.Case("A"), jet.Case("B", "mucus", wind=0.6), jet.Case("C", "tar"),
             jet.Case("B", "chemfuel", lit=True), jet.Case("B", "tar", lit=True),
             jet.Case("A", schedule="gauge", period_ticks=720), jet.Case("B", temp_c=-12.0),
             jet.Case("B", alg="pieces")]
    fails = 0
    for name, bad in (("pure", check_pure(jet.geometry, cases)), ("loop", check_loop(cases)), ("flow0", check_flow0())):
        if bad:
            fails += 1
            print(f"FAIL {name}: " + "; ".join(bad[:6]))
        else:
            print(f"PASS {name}")
    red = check_pure(CarriedPool(), cases[:2])
    if red:
        print(f"PASS planted: a carried particle pool turns check pure red ({len(red)} of 2 cases differ)")
    else:
        fails += 1
        print("FAIL planted: a carried particle pool did NOT turn check pure red: the check is blind")
    print("RESULT", "GREEN" if fails == 0 else f"RED ({fails})")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
