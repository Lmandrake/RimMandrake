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
from unittest.mock import patch

import numpy as np
from PIL import Image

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


def check_thin_stream():
    """A wide fall transmits its background, has a lit flank and breaks up toward its edges."""
    bad = []
    for liquid in ("water", "chemfuel"):
        case = jet.Case("B", liquid)
        lq = jet.LIQUIDS[liquid]
        ribbon = dict(pts=np.array([[120, 10], [120, 30], [120, 50], [120, 70]]),
                      w=np.full(4, 28.), phase=np.array([0.25, 0.79, 0.37, 0.92]),
                      body=lq.body, core=lq.core, hi=lq.hi, sheet=True, tar=False)
        g = jet.Geom(ribbons=[ribbon], surface=dict(t=0.4, P=4., frozen=False, burning=False))
        ox, oy = jet.PAD
        s = jet.SS
        crop = np.s_[(oy + 18)*s:(oy + 59)*s, (ox + 104)*s:(ox + 137)*s]
        samples = []
        for grey in (24, 224):
            with patch.object(jet, "_canvas", return_value=Image.new("RGB", jet._canvas("B").size, (grey,) * 3)):
                samples.append(np.asarray(jet.render(g, case), dtype=float)[crop])
        transmission = (samples[1] - samples[0]).mean(axis=2) / 200
        center = transmission[:, 15*s:17*s]
        shoulders = transmission[:, np.r_[4*s:7*s, 26*s:29*s]]
        brightness = samples[0].mean(axis=2)
        if transmission.min() < 0.23 or center.mean() > 0.85:
            bad.append(f"{liquid}: the fall must show both the liquid and the background")
        if shoulders.mean() - center.mean() < 0.13 or shoulders.std(axis=0).max() < 0.035:
            bad.append(f"{liquid}: the edges must fade and vary down the fall")
        if np.median(brightness.max(axis=1) - brightness[:, 16*s]) < 13:
            bad.append(f"{liquid}: the highlights must be brighter than the core")
        if not np.all(transmission[:, :s] == 1) or not np.all(transmission[:, -s:] == 1):
            bad.append(f"{liquid}: paint outside the stream width")
    case = jet.Case("B")
    g.ribbons[0]["pts"] = np.array([[120, 10], [140, 30], [160, 50], [180, 70]])
    painted = np.asarray(jet.render(g, case))
    dry = np.asarray(jet._canvas("B"))
    patch_away_from_arc = np.s_[(oy+9)*s:(oy+15)*s, (ox+160)*s:(ox+170)*s]
    if np.any(painted[patch_away_from_arc] != dry[patch_away_from_arc]):
        bad.append("a diagonal ribbon stains its empty bounding box")
    return bad


def check_pool():
    """Keep the light rim and landing marks inside the pool, over a painted dark center."""
    case = jet.Case("A")
    g = jet.Geom(surface=dict(t=0.4, P=4., frozen=False, burning=False))
    x, y, a, b = jet.DESIGNS["A"].water
    yy, xx = np.mgrid[:384, :256]
    mask = ((xx - x) / a) ** 2 + ((yy - y) / b) ** 2 < 1
    # Isolate the pool paint from any light already baked into the approved wet art.
    base = jet._base("A")[0], mask, np.full(mask.shape, 0.5)
    g.rings = [dict(x=np.array([x]), y=np.array([y]), rx=np.array([4.0]), ry=np.array([2.0]),
                    alpha=np.array([110.0]), rgb=np.array([[255., 255., 255.]]))]
    with patch.object(jet, "_base", return_value=base):
        with_landing = np.asarray(jet.render(g, case), dtype=float)
        g.rings[0]["alpha"][:] = 0
        pool = np.asarray(jet.render(g, case), dtype=float)
    s = jet.SS
    x, y = (x + jet.PAD[0]) * s, (y + jet.PAD[1]) * s
    bad = []
    if pool[y+43*s:y+52*s, x-20*s:x+20*s].mean() - pool[y-8*s:y+8*s, x-20*s:x+20*s].mean() < 14:
        bad.append("the basin rim must be brighter than the center")
    impact = (with_landing - pool)[y-5*s:y+5*s, x-6*s:x+6*s].mean(axis=2)
    if impact[4*s:6*s, 5*s:7*s].max() < 12 or impact.max() < 30:
        bad.append("a fresh landing must paint foam at the impact and a ripple around it")
    if np.any(with_landing[:y-8*s] != pool[:y-8*s]):
        bad.append("the landing paint extends beyond the impact area")
    return bad


def check_frozen():
    bad = []
    for design in "ABC":
        c = jet.Case(design, temp_c=-12, wind=1)
        g = jet.geometry(0, c)
        still = jet.render(g, c).tobytes()
        if not g.ice or g.ribbons or g.blobs or g.rings:
            bad.append(f"{design}: frozen geometry must have ice and no moving liquid")
        if still == jet._canvas(design).tobytes() or still != frame_bytes(jet.geometry, 59, c):
            bad.append(f"{design}: the ice must be visible and still")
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
    for name, bad in (("pure", check_pure(jet.geometry, cases)), ("loop", check_loop(cases)), ("flow0", check_flow0()),
                      ("thin stream", check_thin_stream()), ("pool", check_pool()), ("frozen", check_frozen())):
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
