"""Run the engine proof's defence lane with conditional long embers."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass
from functools import partial
import json
from math import ceil
from pathlib import Path
from typing import NamedTuple

from experiments import (DRYNESS, LANE_Y, LINE, SAFE, SEEDS, TRIAL_END, WALK, WINDS,
                         DefenceLane, regime, speed_trial)
from kernel import KernelFire
from model import Fuel, TICKS_PER_SECOND

# At the top wind, the scaled vector is at most 2.53 cells before rounding.
SHORT_REACH = .08
WIDE_BREAK = 7
WALK_START = (SAFE, 125)
WALK_END = (SAFE, LANE_Y[1])
WALK_TICKS = ceil((WALK_END[1] - WALK_START[1]) * TICKS_PER_SECOND / WALK)
DRY_HEAT = 150  # Dry-grass-equivalent exposure before the wind can lift loose coals.
DEFENCES = ("water", "backburn")


def two_limits(wind, dry):
    return wind >= 21 and dry >= .8


def combined(wind, dry):
    return wind * dry >= 17


CONDITIONS = {"two_limits": two_limits, "combined": combined}


class EmberLoading:
    """The warning starts when a burning fuel patch meets the dry-wind condition.

    Each source accumulates dry heat from its own ignition or the start of the
    current warning, whichever came later. A lull drops the lift and the warning.
    The experiment uses one uniform grass patch.
    """

    def __init__(self, condition):
        self.condition = condition
        self.sign = self.active_since = None

    def update(self, sim, wind):
        if not sim.fire or not self.condition(wind.strength, sim.world.dryness):
            self.active_since = None
        elif self.active_since is None:
            self.active_since = sim.tick
            if self.sign is None:
                self.sign = self.active_since

    def can_launch(self, sim, source, wind, when):
        dry = sim.world.dryness
        if self.active_since is None or not self.condition(wind.strength, dry):
            return False
        heating_from = max(self.active_since, sim.fire[source].born)
        return (when - heating_from) * dry >= DRY_HEAT


class Ember(NamedTuple):
    tick: float
    source: tuple[int, int]
    target: tuple[int, int]


@dataclass
class DefenceTrace:
    sign: int | None = None
    crossing: Ember | None = None
    landing: Ember | None = None
    spot: Ember | None = None
    breach: float | None = None
    breach_check: int | None = None

    def ember(self, tick, source, target, lit, near_edge=LINE - 1):
        event = Ember(tick, source, target)
        if lit and self.spot is None:
            self.spot = event
        if source[0] >= near_edge or target[0] < SAFE or not LANE_Y[0] <= target[1] < LANE_Y[1]:
            return
        if self.crossing is None:
            self.crossing = event
        if lit and self.landing is None:
            self.landing = event

    def sample(self, sim):
        if self.breach is None:
            # Grass burns for longer than the sample interval, so all new
            # protected ignitions are still in the live set at this check.
            first = min((burn.born for (x, _), burn in sim.fire.items() if x >= SAFE), default=None)
            if first is not None:
                self.breach, self.breach_check = first, sim.tick


def trial_lane(wind, dry, seed, defence, trace, condition=None, reach=1., unrestricted=False,
               smoke=None, wide_break=False):
    rule = EmberLoading(condition) if condition else None
    spotting = bool(condition or unrestricted or reach < 1.)
    near_edge = SAFE - WIDE_BREAK if wide_break else LINE - 1
    observer = partial(trace.ember, near_edge=near_edge)
    lane = DefenceLane(KernelFire(), wind, dry, seed, defence, spotting=spotting, ember_rule=rule,
                       ember_observer=observer if spotting else None, ember_reach=reach, smoke=smoke)
    if wide_break:
        lane.sim.world.fill(near_edge, LANE_Y[0], SAFE, LANE_Y[1], Fuel.BARE)
    return lane


def run_trial(wind, dry, seed, defence, horizon, condition=None, reach=1., unrestricted=False, wide_break=False):
    trace = DefenceTrace()
    lane = trial_lane(wind, dry, seed, defence, trace, condition, reach, unrestricted, wide_break=wide_break)
    for end in range(120, horizon + 1, 120):
        lane.advance(end)
        trace.sample(lane.sim)
        if lane.finished or (trace.breach is not None and (not condition or trace.landing)):
            break
    rule = lane.sim.ember_rule
    trace.sign = rule.sign if rule else None
    return trace


def defence_trials(wind, dry, **options):
    controls = [run_trial(wind, dry, seed, "none", TRIAL_END, **options) for seed in SEEDS]
    trials = {"control": [asdict(trace) for trace in controls]}
    for defence in DEFENCES:
        trials[defence] = [
            asdict(run_trial(wind, dry, seed, defence, trace.breach_check + 7200, **options))
            if trace.breach_check is not None else None
            for seed, trace in zip(SEEDS, controls)
        ]
    return trials


def boundary_bins(condition):
    """Cold bins directly next to a hot one along either axis."""
    return {(wind, dry) for i, dry in enumerate(DRYNESS) for wind in WINDS
            if not condition(wind, dry)
            and ((wind < WINDS[-1] and condition(wind + 1, dry))
                 or (i + 1 < len(DRYNESS) and condition(wind, DRYNESS[i + 1])))}


def sweep_bin(point):
    wind, dry = point
    result = {
        "wind": wind, "dry": dry,
        "regime": regime(speed_trial(KernelFire(), wind, dry, SEEDS[0])),
        "off": defence_trials(wind, dry),
        "short": defence_trials(wind, dry, reach=SHORT_REACH),
    }
    for name, condition in CONDITIONS.items():
        result[name] = defence_trials(wind, dry, condition=condition)
    return result


def sweep(jobs):
    points = [(wind, dry) for dry in DRYNESS for wind in WINDS]
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        return list(pool.map(sweep_bin, points, chunksize=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--jobs", type=int, default=3)
    args = parser.parse_args()
    args.output.write_text(json.dumps(sweep(args.jobs), indent=2) + "\n")


if __name__ == "__main__":
    main()
