"""Measure calm spread, crew holds, break width and what is visible before a spot."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass
import json
from math import ceil, hypot
from pathlib import Path

from experiments import (DRYNESS, LANE_Y, LINE, SAFE, SEEDS, TRIAL_END, WALK, WET_TIME, WINDS,
                         defence_trial, regime, speed_trial)
from kernel import KernelFire
from model import STEP, TICKS_PER_SECOND, Fuel, Simulation, Wind, World
from scenarios import start, steady
from vanilla import VanillaFire

BANK = LINE - 1
WIDE_BREAK = 7
WALK_TICKS = ceil((LANE_Y[1] - 125) * TICKS_PER_SECOND / WALK)
DEFENCES = ("water", "backburn")


class EmberOnly(KernelFire):
    """Comparison with no edge and the vanilla reference's fuel residence."""

    def __init__(self):
        super().__init__(pace=0)

    lifetime = staticmethod(VanillaFire.lifetime)


def bank_fire(dry, seed, wind, width=None, observer=None, smoke=None):
    world = World(default=Fuel.BARE, dryness=dry)
    world.fill(20, LANE_Y[0], BANK, LANE_Y[1], Fuel.DRY)
    if width is not None:
        world.fill(BANK + width, LANE_Y[0], 195, LANE_Y[1], Fuel.DRY)
    sim = Simulation(world, KernelFire(), smoke, wind, seed=seed, ember_observer=observer)
    start(sim, [(50, y) for y in range(120, 130)])
    return sim


def widest_crossing(wind, dry, seed):
    """Common landing draws for every width, up to the first spot on each far bank.

    Fuel past any positive-width break cannot affect upwind spread or flight before
    that first spot. Leave it bare and apply its grass ignition chance to each roll.
    """
    max_width = 0
    far_flammability = World(dryness=dry).flammability((0, 0))

    def landing(event):
        nonlocal max_width
        x, y = event.target
        if BANK + max_width < x < 195 and LANE_Y[0] <= y < LANE_Y[1] and event.can_light(far_flammability):
            max_width = x - BANK

    sim = bank_fire(dry, seed, steady(wind), observer=landing)
    for end in range(120, TRIAL_END + 1, 120):
        sim.advance(end)
        if not sim.active:
            break
    return max_width


def breach_time(wind, dry, seed, width):
    """Independently install one break and observe actual protected ignitions."""
    first = None

    def landing(event):
        nonlocal first
        if first is None and event.lit and event.target[0] >= BANK + width:
            first = event.flight.lands

    sim = bank_fire(dry, seed, steady(wind), width, landing)
    for end in range(120, TRIAL_END + 1, 120):
        sim.advance(end)
        if first is not None or not sim.active:
            break
    return first


def sweep_bin(point):
    wind, dry = point
    edge = speed_trial(KernelFire(), wind, dry, SEEDS[0])
    controls = [defence_trial(KernelFire(), wind, dry, seed, "none") for seed in SEEDS]
    result = {"wind": wind, "dry": dry, "edge_regime": regime(edge), "control": controls,
              "crossed": [widest_crossing(wind, dry, seed) for seed in SEEDS]}
    for approach in DEFENCES:
        result[approach] = [
            None if control is None else defence_trial(
                KernelFire(), wind, dry, seed, approach, control + 7200) is None
            for seed, control in zip(SEEDS, controls)
        ]
    if result["edge_regime"] == "runs":
        result["longer_soak"] = [
            None if control is None else defence_trial(
                KernelFire(), wind, dry, seed, "backburn", control + 7200,
                wet_time=WET_TIME + 900) is None
            for seed, control in zip(SEEDS, controls)
        ]
        result["wider_soak"] = [
            None if control is None else defence_trial(
                KernelFire(), wind, dry, seed, "backburn", control + 7200,
                wet_width=5, wet_time=WET_TIME + 900) is None
            for seed, control in zip(SEEDS, controls)
        ]
    return result


def calm_trials():
    rules = (("vanilla", VanillaFire, False), ("edge", KernelFire, False),
             ("edge_embers", KernelFire, True), ("embers_only", EmberOnly, True))
    return [
        {"dry": dry, "rule": rule, "seed": seed,
         **speed_trial(engine(), 0, dry, seed, embers=embers)._asdict()}
        for dry in (.6, .7, .8, 1.) for rule, engine, embers in rules for seed in SEEDS
    ]


@dataclass(frozen=True)
class Sky:
    tick: int
    airborne: int
    extended: int
    span: float

    @classmethod
    def read(cls, sim):
        spans = []
        for flight in sim.embers.flights.values():
            x, y, _ = sim.embers.position(flight, sim.tick)
            spans.append(hypot(x - flight.source[0], y - flight.source[1]))
        return cls(sim.tick, len(spans), sum(span >= 2 for span in spans), max(spans, default=0.))


def rising_wind(tick):
    return Wind(4 + 20 * min(tick / 300, 1), 0)


def gale_scene(wind, dry, seed, smoke=None, on_step=None):
    """Read every visible flight step until the first ignition across the break."""
    first = None
    far = BANK + WIDE_BREAK

    def landing(event):
        nonlocal first
        if first is None and event.lit and event.target[0] >= far:
            first = event

    sim = bank_fire(dry, seed, wind, WIDE_BREAK, landing, smoke)
    sky = [Sky.read(sim)]
    if on_step:
        on_step(sim, sky[-1])
    for tick in range(STEP, 1800 + STEP, STEP):
        sim.advance(tick)
        sky.append(Sky.read(sim))
        if on_step:
            on_step(sim, sky[-1])
        if first is not None or not sim.active:
            break
    cue = next((sample.tick for sample in sky if sample.extended >= 3), None)
    clear_at = cue + WALK_TICKS if cue is not None else None
    return {"seed": seed, "dry": dry, "sky": [asdict(sample) for sample in sky],
            "cue": cue, "clear_at": clear_at, "spot": asdict(first) if first else None}


def run(jobs):
    points = [(wind, dry) for dry in DRYNESS for wind in WINDS]
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        bins = list(pool.map(sweep_bin, points, chunksize=2))
    return {
        "bins": bins, "calm": calm_trials(),
        "steady_gale": [
            {"wind": wind, **gale_scene(steady(wind), dry, seed)}
            for wind in (22, 23, 24) for dry in (.9, 1.) for seed in SEEDS
        ],
        "rising_gale": [gale_scene(rising_wind, 1., seed) for seed in SEEDS],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    args.output.write_text(json.dumps(run(args.jobs), indent=2) + "\n")


if __name__ == "__main__":
    main()
