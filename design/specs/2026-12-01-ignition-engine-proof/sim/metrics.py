"""Reproducible measurements for the comparison page."""
import argparse
import json
from pathlib import Path
from statistics import median

from engines import ENGINES
from experiments import SEEDS, speed_trial
from gas import AIR_STEP, HARM
from model import Fuel, Simulation, World
from scenarios import barn, large, start, steady, twenty

PLUME_TICK = 3600
PLUME_ORIGIN = (52, 112)


def plume_scene(air):
    """Same sustained 3×3 source and strong wind, to isolate the air engines."""
    from vanilla import VanillaFire

    x, y = PLUME_ORIGIN
    world = World()
    world.fill(x - 14, y - 12, x + 15, y + 13, Fuel.GREEN)
    world.hearths = {(x + dx, y + dy): .28 for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
    sim = Simulation(world, VanillaFire(), air, steady(6))
    sim.advance(PLUME_TICK)
    return sim


def plume_metrics(air):
    sim = plume_scene(air)
    x0, y0 = PLUME_ORIGIN
    harm = [(x, y) for y in range(250) for x in range(250)
            if air.density((x, y), sim.world) >= HARM]
    return {"harm_cells": len(harm), "reach": max((x - x0 - 1 for x, _ in harm), default=0)}


def room_metrics(factory, air_factory):
    out = {}
    for opened, count in ((True, 1), (False, 1), (True, 2)):
        world = barn(opened, count)
        air = air_factory()
        sim = Simulation(world, factory(), air)
        sim.advance(36000)
        reading = getattr(air, "layers", None)
        if reading is None:
            room = world.room
            reading = sum(air.density((x, y), world)
                          for x in range(room.lo[0], room.hi[0])
                          for y in range(room.lo[1], room.hi[1])) / room.area
        out[f'{"open" if opened else "shut"}_{count}'] = reading
    return out


def footprint(sim):
    return {"burns": len(sim.fire),
            "pending": len(getattr(sim.engine, "queue", ())),
            "edge_links": len(getattr(sim.engine, "links", ())),
            "field_cells_or_nodes": len(getattr(sim.air, "grid", ())),
            "puffs": len(getattr(sim.air, "puffs", ()))}


def matched_emitters():
    world = World()
    world.hearths = {(x, y): .28 for x in range(44, 124, 4) for y in range(70, 150, 4)}
    return world, []


def cost_trial(factory, air, setup, strength=6):
    world, seeds = setup()
    sim = Simulation(world, factory(), air, steady(strength), measure=True)
    start(sim, seeds)
    peaks = footprint(sim)
    if setup == twenty:
        probes = [(x + 6, y + 1) for x, y in seeds]
        probes += [(x + 12, y + 1) for x, y in seeds[:4]]
    else:
        probes = [(55 + 5 * col, 104 + 6 * row) for row in range(4) for col in range(6)]
    for end in range(AIR_STEP, 2401, AIR_STEP):
        sim.advance(end - 10)
        if world.hearths or sim.fire or getattr(air, "grid", None) or getattr(air, "puffs", None):
            # Same number of hazard queries per second. Count on the air update tick.
            for cell in probes:
                air.density(cell, world, sim.work)
        sim.advance(end)
        for key, value in footprint(sim).items():
            peaks[key] = max(peaks[key], value)
    return {"cells_per_tick": sim.work.total_cells / sim.tick,
            "ops_per_tick": sim.work.total_ops / sim.tick,
            "peak_cells": sim.work.peak_cells, "peak_ops": sim.work.peak_ops,
            "peak_items": peaks}


def measurements():
    rows = {}
    for key, (_, factory, air_factory) in ENGINES.items():
        print(f"Measure {key}", flush=True)
        speed = {}
        for wind in (0, 6, 22):
            trials = [speed_trial(factory(), wind, 1, seed) for seed in SEEDS]
            speed[wind] = [median(trial[i] for trial in trials) for i in range(3)]
        rows[key] = {
            "speed": speed, "plume": plume_metrics(air_factory()),
            "room": room_metrics(factory, air_factory),
            "matched_air": {strength: cost_trial(factory, air_factory(), matched_emitters, strength)
                            for strength in (6, 22)},
            "cost": {"quiet": cost_trial(factory, air_factory(), lambda: (World(), [])),
                     "large": cost_trial(factory, air_factory(), large),
                     "twenty": cost_trial(factory, air_factory(), twenty)},
        }
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_text(json.dumps(measurements(), indent=2) + "\n")


if __name__ == "__main__":
    main()
