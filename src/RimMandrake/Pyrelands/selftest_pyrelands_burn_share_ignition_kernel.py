#!/usr/bin/env python3
"""Bar burn_line_walks ("the burned share of open plantable ground ... is never most of the map (at most half) at any day
end") on the fire that 0.3.0 actually runs: Ignition's moving-fire edge kernel (RM_FireEdgeKernel.cs, ported from
design/specs/2026-12-01-ignition-engine-proof/sim/kernel.py), not the retired Pyrelands carry that pyre_burn_sim.py models
(T_BURN_ECOLOGY passes on that model while the live game floods).

Live reading that this test stands for (Pyrelands 0.3.0 visit 1, 2026-12-10, ArchSmall, burn_line_c2): the re-armed
opening front burned 0.81 of the open ground by day 1 and 0.95 by day 2 with Ignition's wind on; one-day probes
(visit_1/evidence/flood_*.json): wind off 0.55 by half a day, pace 0.25 still 0.23 and growing, moving fire off 0.09 by a
whole day.

The case: a synthetic Pyrelands map (pyre_burn_sim.synthetic_map: grass on nearly every plantable cell, rock and water
blobs), grass as Ignition's DRY fuel, the rest no fuel; an opening front of OPENING cells on the north edge, as
RearmOpeningFront lights an arc; calm air (the live wind-off probe floods too) and an ordinary wind; embers off (the flood
is the edge's own spread). Pass: the burned share (spent plus burning fuel cells over the fuel cells) at each of DAYS day
ends is at most SHARE_MOST. Control: the same front under vanilla's even spread is not asked here (the live control floods).

Exit 0 PASS, 1 FAIL. Red on the 0.3.0 build (filed: RIMMANDRAKE_STOP_PYRE_BURN_FLOODING_ON_IGNITION_EDGE)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
SIM = os.path.join(ROOT, "design", "specs", "2026-12-01-ignition-engine-proof", "sim")
sys.path.insert(0, SIM)
sys.path.insert(0, HERE)

import model as M  # noqa: E402
from kernel import KernelFire  # noqa: E402
import pyre_burn_sim as PB  # noqa: E402

DAY = 60000
DAYS = int(os.environ.get("BURN_SHARE_DAYS", "4"))
SHARE_MOST = 0.5          # the bar's "never most of the map"
OPENING = 28              # live ProbeOpeningFront lit=28 (burn_line_c2)
CASES = (("calm", M.Wind(0.0, 0.0)), ("ordinary wind", M.Wind(6.0, 270.0)))
FAILS = []


def check(name, ok, detail=""):
    print("%s  %s %s" % ("ok  " if ok else "FAIL", name, detail), flush=True)
    if not ok:
        FAILS.append(name)


def world(seed=0):
    plant, plantable = PB.synthetic_map(M.SIZE, seed)
    w = M.World(default=M.Fuel.STONE)
    fuel = 0
    for z in range(M.SIZE):
        for x in range(M.SIZE):
            if plant[z, x]:
                w.set((x, z), M.Fuel.DRY)
                fuel += 1
    return w, fuel


def burned_share(sim, fuel):
    spent = sum(1 for i in range(M.SIZE * M.SIZE) if sim.world.fuel[i] == M.Fuel.BURNED)
    return (spent + len(sim.fire)) / float(fuel)


def run(wind, seed=0):
    w, fuel = world(seed)
    sim = M.Simulation(w, KernelFire(), wind=lambda _t, _w=wind: _w, embers=False)
    lit = 0
    for x in range(M.SIZE // 2 - 40, M.SIZE // 2 + 40):
        if lit >= OPENING:
            break
        for z in range(M.SIZE - 1, M.SIZE - 6, -1):
            if sim.light((x, z)):
                lit += 1
                break
    shares = []
    for d in range(1, DAYS + 1):
        sim.advance(d * DAY)
        shares.append(round(burned_share(sim, fuel), 3))
        if shares[-1] > SHARE_MOST or not sim.fire:
            break
    return lit, shares


def main():
    for name, wind in CASES:
        lit, shares = run(wind)
        worst = max(shares) if shares else None
        print("[burn-share] %s: front %d cells, burned share at each day end %r, limit %.2f, days read %d"
              % (name, lit, shares, SHARE_MOST, len(shares)), flush=True)
        check("%s: the opening front lit" % name, lit > 0, lit)
        check("%s: the burned share is at most %.2f at every day end (bar burn_line_walks)" % (name, SHARE_MOST),
              worst is not None and worst <= SHARE_MOST, shares)
    print("%s: %d failure(s)" % ("PASS" if not FAILS else "FAIL", len(FAILS)))
    return 0 if not FAILS else 1


if __name__ == "__main__":
    sys.exit(main())
