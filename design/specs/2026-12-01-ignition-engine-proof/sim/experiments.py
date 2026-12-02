"""Sweep sufficient fuel to evaluate propagation, then challenge two fixed defences."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
from statistics import median
from typing import NamedTuple

from kernel import KernelFire
from model import Fuel, Simulation, TICKS_PER_SECOND, WetLine, World, bearing
from scenarios import start, steady
from vanilla import VanillaFire

WALK = 4.6  # Reference unencumbered human move speed, cells per second.
RUN = .65  # Experimental response-rate boundary for the regime map.
WINDS = tuple(range(25))
DRYNESS = tuple(i / 10 for i in range(11))
SEEDS = (11, 37, 71)
FIRE = {"vanilla": VanillaFire, "edge": KernelFire}
LINE = 75
SAFE = LINE + 2
LANE_Y = (116, 134)
TRIAL_END = 48000
LINE_READY = 300
WET_TIME = 2220


class Spread(NamedTuple):
    head: float
    flank: float
    back: float
    died: bool
    elapsed: int


class WaterCrew:
    """One crew member per three lane cells, each with a two-pulse reservoir."""
    def __init__(self, line=LINE, ready=420, refill=180):
        self.line, self.ready, self.refill = line, ready, refill
        self.supply = {}

    def update(self, sim):
        pass

    def intercept(self, tick, cell):
        x, y = cell
        if tick < self.ready or not self.line <= x < self.line + 2:
            return False
        sector = (y - LANE_Y[0]) // 3
        amount, last = self.supply.get(sector, (2, self.ready))
        new = int((tick - last) // self.refill)
        amount = min(2, amount + new)
        passes = amount > 0
        self.supply[sector] = (amount - passes, last + new * self.refill)
        return passes


def speed_trial(engine, strength, dryness, seed, angle=0, *, embers=False):
    world = World(dryness=dryness)
    sim = Simulation(world, engine, wind=steady(strength, angle), seed=seed, embers=embers)
    origin_x, origin_y = 103, 103
    start(sim, [(origin_x, origin_y)])
    wx, wy = bearing(angle)
    for end in range(120, 14401, 120):
        sim.advance(end)
        offsets = [(x - origin_x, y - origin_y) for x, y in sim.ignited]
        forward = [x * wx + y * wy for x, y in offsets]
        head = max(forward)
        if not sim.active or head >= 48 or end == 14400:
            cross = [y * wx - x * wy for x, y in offsets]
            scale = TICKS_PER_SECOND / end
            return Spread(head * scale, (max(cross) - min(cross)) / 2 * scale,
                          -min(forward) * scale, not sim.active, end)


def regime(spread):
    if spread.died:
        return "dies"
    if spread.head >= WALK:
        return "outruns"
    if spread.head >= RUN:
        return "runs"
    return "creeps"


class DefenceLane:
    """The proof's fixture, with exact preparation times and any sampling schedule."""

    def __init__(self, engine, strength, dryness, seed, approach, refill=180,
                 wet_width=3, wet_time=WET_TIME, **sim_options):
        world = World(default=Fuel.BARE, dryness=dryness)
        world.fill(20, LANE_Y[0], 195, LANE_Y[1], Fuel.DRY)
        crew = WaterCrew(refill=refill) if approach == "water" else None
        self.sim = Simulation(world, engine, wind=steady(strength), seed=seed, defence=crew, **sim_options)
        start(self.sim, [(50, y) for y in range(120, 130)])
        self.approach = approach
        self.prepared = approach in ("backburn", "wet_only")
        self.wet = None
        self.wet_start, self.drains_at = SAFE - wet_width, LINE_READY + wet_time

    def advance(self, end):
        sim = self.sim
        lower, upper = LANE_Y
        if self.prepared and sim.tick < LINE_READY <= end:
            sim.advance(LINE_READY)
            self.wet = WetLine(sim, self.wet_start, lower, SAFE, upper)
            if self.approach == "backburn":
                start(sim, [(self.wet_start - 1, y) for y in range(lower, upper)])
        if self.wet and sim.tick < self.drains_at <= end:
            sim.advance(self.drains_at)
            self.wet.drain(sim)
        sim.advance(end)

    @property
    def finished(self):
        return not self.sim.active and (not self.prepared or self.sim.tick >= LINE_READY)


def defence_trial(engine, strength, dryness, seed, approach, horizon=TRIAL_END, refill=180, **lanes):
    lane = DefenceLane(engine, strength, dryness, seed, approach, refill, **lanes)
    for end in range(120, horizon + 1, 120):
        lane.advance(end)
        if any(x >= SAFE for x, y in lane.sim.ignited):
            return end
        if lane.finished:
            break
    return None


def sweep_cell(point):
    rule, strength, dryness = point
    factory = FIRE[rule]
    speed = [speed_trial(factory(), strength, dryness, seed) for seed in
             (SEEDS if rule == "vanilla" else SEEDS[:1])]
    result = {"wind": strength, "dry": dryness, "speed_votes": [regime(row) for row in speed]}
    for i, name in enumerate(("head", "flank", "back")):
        result[name] = median(row[i] for row in speed)
    result["regime"] = regime(Spread(result["head"], result["flank"], result["back"],
                                     sum(row.died for row in speed) > len(speed) / 2, 0))
    for setting, enabled, reach in (("", True, 1.), ("_off", False, 1.), ("_short", True, .9)):
        controls = [defence_trial(factory(), strength, dryness, seed, "none",
                                  embers=enabled, drift_scale=reach) for seed in SEEDS]
        result["control" + setting] = controls
        options = [("water", 180), ("backburn", 180)]
        if setting == "_off":
            options.append(("wet_only", 180))
        if not setting:
            options.extend((("water_fast", 162), ("water_slow", 198)))
        for approach, refill in options:
            style = "water" if approach.startswith("water") else approach
            result[approach + setting] = [
                None if control is None else defence_trial(
                    factory(), strength, dryness, seed, style, control + 7200,
                    refill, embers=enabled, drift_scale=reach) is None
                for seed, control in zip(SEEDS, controls)
            ]
    if rule == "edge":
        result["pace_low"] = regime(speed_trial(KernelFire(.9), strength, dryness, SEEDS[0]))
        result["pace_high"] = regime(speed_trial(KernelFire(1.1), strength, dryness, SEEDS[0]))
        result["angle_27"] = regime(speed_trial(KernelFire(), strength, dryness, SEEDS[0], 27))
        result["angle_45"] = regime(speed_trial(KernelFire(), strength, dryness, SEEDS[0], 45))
    return rule, result


def defence_class(row, setting=""):
    if not any(row["control" + setting]):
        return "no pressure"
    water = [value for value in row["water" + setting] if value is not None]
    burn = [value for value in row["backburn" + setting] if value is not None]
    if all(water) and all(burn):
        return "both hold"
    if all(water):
        return "water holds"
    if all(burn):
        return "back-burn holds"
    if not any(water) and not any(burn):
        return "both breach"
    return "mixed"


def sweep(jobs):
    points = [(rule, wind, dry) for rule in FIRE for dry in DRYNESS for wind in WINDS]
    results = {rule: [] for rule in FIRE}
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for rule, result in pool.map(sweep_cell, points, chunksize=2):
            results[rule].append(result)
    return results


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--jobs", type=int, default=3)
    args = parser.parse_args()
    args.output.write_text(json.dumps(sweep(args.jobs), indent=2) + "\n")


if __name__ == "__main__":
    main()
