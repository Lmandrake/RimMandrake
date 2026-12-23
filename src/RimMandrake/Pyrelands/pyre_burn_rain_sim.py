#!/usr/bin/env python3
"""Whole-map model of one Pyrelands Burn on Ignition 0.3.0's moving fire, and the Burn's own rain (b60237c605).

The fire is Ignition's edge kernel in Python (design/specs/2026-12-01-ignition-engine-proof/sim: model.py, kernel.py,
embers.py), the model RM_FireEdgeKernel.cs was ported from; selftest_pyrelands_burn_ecology.py checks the travel formula
against the C# constants. Around it, read from the game and the mod, not tuned:
  Fire size (vanilla Fire.DoComplexCalcs, every 150 ticks): +0.00055 x flammability x 150, cap 1.75; rain falling (RainRate
        above 0.01) deals Extinguish 10 (-0.10); black rain adds RM_PyrelandsSettings.blackRainDousing (40) x its sky share
        (Patch_FireTick_BlackRainDouses); a fire under 0.1 is out. Ignition's kernel ends a fire at its lifetime.
  FireWatcher: danger = sum(0.5 + size), re-read every 426 ticks; large above 90.
  WeatherManager: RainRate and the black-rain share blend over 4,000 ticks; Ignition's GlobalDryness = clamp(1 - 0.8 x
        RainRate, 0.15, 1) sets each new link's travel time and each new fire's lifetime (RM_GameIgnitionMap).
  The Burn's rain (MapComponent_PyrelandsBurnRain, beat 250 ticks): dryTicks grow while a large fire burns under a sky with
        no rain (curWeather.rainRate <= 0.1); at burnRainHours x 2,500 it starts black rain (rainRate 1.1, duration 2,500 to
        6,000) and the count resets; Patch_RainOutlastsBurn lets the rain run its own duration. burn_rain_hours=None: the
        switch off.
  The sky outside the Burn's rain is DRY: vanilla's decider rolls rain x15 under a large fire, but on the Pyrelands black
        rain is VeryBad (never in the first 8 days after settling) and a roll that brings it is luck; the dry sky is the
        worst case, the one the live check hands back (visit 1, burn_line_f1: a cinderfall roll, 0.80 of the open ground).
  The Burn: Pyrelands' clock lights one safe cell at the upwind edge band (PyrelandsFireFront.TryStartFront ->
        RM_IgnitionIncomingFire.TryStart, margin 4); Ignition's wind strength = 4 x vanilla's WindSpeed (RM_WindLevels).
  The ground: pyre_burn_sim.synthetic_map's grass (Dry fuel, Ignition RM_GameIgnitionMap.FuelAt) with old burn scars as
        BURNED cells (FuelAt reads a burned cell that has not regrown as Burned), at the share the visit's maps start with.
Read: the burned share of the open plantable ground (old scars plus every cell this Burn lit), the fire count, the hour of
the rain and of the last fire.
"""
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
SIM_DIR = os.path.join(ROOT, "design", "specs", "2026-12-01-ignition-engine-proof", "sim")
if SIM_DIR not in sys.path:
    sys.path.insert(0, SIM_DIR)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import model as IM  # noqa: E402   Ignition's proof sim: map, clock, fuel
from kernel import KernelFire, travel  # noqa: E402   Ignition's edge kernel (RM_FireEdgeKernel.cs's source)
import pyre_burn_sim as PB  # noqa: E402   Pyrelands' synthetic map

HOUR = 2500
DAY = 60000
BEAT_FIRE = 150             # vanilla Fire.ComplexCalcsInterval
BEAT_WATCH = 426            # vanilla FireWatcher
BEAT_RAIN = 250             # MapComponent_PyrelandsBurnRain.BeatTicks
BLEND = 4000                # vanilla WeatherManager transition
LARGE = 90.0                # vanilla FireWatcher.LargeFireDangerPresent
BLACK_RAIN_RATE = 1.1       # Defs/WeatherDefs/BlackRain.xml rainRate
BLACK_RAIN_TICKS = (2500, 6000)   # its durationRange
GROWTH = 0.00055 * 1.6 * BEAT_FIRE  # ember grass Flammability 1.6
RAIN_EXTINGUISH = 0.10      # RM_FireEcoKernel.VanillaRainExtinguishPer150 x 0.01
BLACK_DOUSE = 0.40          # RM_FireEcoKernel.BlackRainDousingDefault x 0.01
WIND_FACTOR = 4.0           # RM_WindLevels.VanillaFactor


class SizedKernel(KernelFire):
    """Ignition's edge kernel with vanilla's fire size beside it (the size the rain douses and FireWatcher reads)."""

    def __init__(self, pace=1.0):
        super().__init__(pace)
        self.size = {}

    def light(self, sim, cell):
        self.size[cell] = 0.1
        super().light(sim, cell)

    def expire(self, sim, cell):
        self.size.pop(cell, None)
        super().expire(sim, cell)


class BurnRain:
    """One Burn on one map: run(hours) and read .reads (hourly) and .summary()."""

    def __init__(self, seed=0, size=IM.SIZE, scars=0.22, wind_vanilla=1.0, bearing=None, burn_rain_hours=3.0,
                 embers=True, pace=1.0):
        assert size == IM.SIZE, "Ignition's proof sim is fixed at %d cells" % IM.SIZE
        self.rng = random.Random(seed * 7919 + 17)
        plant, plantable = PB.synthetic_map(size, seed)
        self.plantable = plantable
        world = IM.World(default=IM.Fuel.STONE)
        open_cells = 0
        for z in range(size):
            for x in range(size):
                if plantable[z, x]:
                    open_cells += 1
                if plant[z, x]:
                    world.set((x, z), IM.Fuel.DRY)
        self.open = open_cells
        self.scarred = self._scar(world, plantable, scars)
        self.bearing = self.rng.uniform(0, 360) if bearing is None else bearing
        self.wind = IM.Wind(WIND_FACTOR * wind_vanilla, self.bearing)
        self.engine = SizedKernel(pace)
        self.sim = IM.Simulation(world, self.engine, wind=lambda _t: self.wind, seed=seed + 11, embers=embers)
        self.hours = burn_rain_hours
        self.raining_until = -1      # tick the black rain ends (its own duration)
        self.rain_start = -1
        self.dry_ticks = 0
        self.large = False
        self.danger = 0.0
        self.draws = []              # (tick, fires at the draw)
        self.reads = []
        self.peak = 0
        self.last_fire = 0
        self.lit_at = None

    def _scar(self, world, plantable, share):
        """Old burns as BURNED discs (radius 6 to 14) until `share` of the open ground is scarred."""
        want, done = share * float(plantable.sum()), 0
        n = plantable.shape[0]
        self.scar_cells = set()
        while done < want:
            cx, cz, r = self.rng.randrange(n), self.rng.randrange(n), self.rng.randint(6, 14)
            for z in range(max(0, cz - r), min(n, cz + r + 1)):
                for x in range(max(0, cx - r), min(n, cx + r + 1)):
                    if (x - cx) ** 2 + (z - cz) ** 2 <= r * r and plantable[z, x] and world.at((x, z)) != IM.Fuel.BURNED:
                        world.set((x, z), IM.Fuel.BURNED)
                        self.scar_cells.add((x, z))
                        done += 1
        return done

    # ---- the sky -------------------------------------------------------------------------------------------------------
    def rain_share(self, t):
        """The black-rain share of the sky (curWeather at lerp, lastWeather at 1 - lerp)."""
        if self.rain_start < 0:
            return 0.0
        if t <= self.raining_until:
            return min(1.0, (t - self.rain_start) / BLEND)
        return max(0.0, 1.0 - (t - self.raining_until) / BLEND)

    def rain_rate(self, t):
        return BLACK_RAIN_RATE * self.rain_share(t)

    def light_burn(self):
        """The clock's front: one cell in the upwind edge band (margin 4 to 10), nearest the line through the centre."""
        wx, wy = self.wind.vector
        c = IM.SIZE / 2.0
        best = None
        for inset in range(4, 10):
            for k in range(4, IM.SIZE - 4):
                for cell in ((k, inset), (k, IM.SIZE - 1 - inset), (inset, k), (IM.SIZE - 1 - inset, k)):
                    if not self.sim.available(cell):
                        continue
                    up = (cell[0] - c) * wx + (cell[1] - c) * wy     # most negative = furthest upwind
                    side = abs(-(cell[0] - c) * wy + (cell[1] - c) * wx)
                    key = (up + 0.5 * side, cell)
                    if best is None or key < best:
                        best = key
        if best is None:
            return False
        self.lit_at = best[1]
        return self.sim.light(best[1])

    def burned(self):
        """The since-generation burned share (validation._r6_burned_share reads the ash field's burn stamps): a cell counts
        once, whether an old scar or lit by this run, and a regrown cell that burns again is not counted twice."""
        return len(self.scar_cells.union(self.sim.ignited)) / float(self.open)

    def step_to(self, end):
        sim, eng = self.sim, self.engine
        while sim.tick < end:
            t = sim.tick + IM.STEP
            rate = self.rain_rate(t)
            sim.world.dryness = min(1.0, max(0.15, 1.0 - 0.8 * rate))
            sim.advance(t)
            if t % BEAT_FIRE == 0 and eng.size:
                share = self.rain_share(t)
                cut = (RAIN_EXTINGUISH if rate > 0.01 else 0.0) + BLACK_DOUSE * share
                out = []
                for cell, s in eng.size.items():
                    s = min(1.75, s + GROWTH) - cut
                    if s < 0.1:
                        out.append(cell)
                    else:
                        eng.size[cell] = s
                for cell in out:
                    if cell in sim.fire:
                        sim.expire(cell)
                    else:
                        eng.size.pop(cell, None)
            if t % BEAT_WATCH == 0:
                self.danger = sum(0.5 + s for s in eng.size.values())
                self.large = self.danger > LARGE
            if t % BEAT_RAIN == 0:
                wet = t <= self.raining_until          # curWeather is the rain from its first tick to its end
                if self.hours is not None and self.hours > 0 and self.large and not wet:
                    self.dry_ticks += BEAT_RAIN
                else:
                    self.dry_ticks = 0
                if self.hours is not None and self.hours > 0 and self.dry_ticks > 0 and self.dry_ticks >= self.hours * HOUR:
                    self.rain_start = t
                    self.raining_until = t + self.rng.randint(*BLACK_RAIN_TICKS)
                    self.draws.append((t, len(sim.fire)))
                    self.dry_ticks = 0
            n = len(sim.fire)
            if n:
                self.last_fire = t
            self.peak = max(self.peak, n)

    def run(self, hours, stop_when_out=True):
        if not self.light_burn():
            raise RuntimeError("no lawful upwind edge cell")
        for h in range(1, hours + 1):
            self.step_to(h * HOUR)
            self.reads.append(dict(hour=h, fires=len(self.sim.fire), share=round(self.burned(), 4),
                                   head=round(self.head_distance(), 1), width=round(self.front_width(), 1),
                                   raining=self.rain_share(self.sim.tick) > 0))
            if stop_when_out and not self.sim.active:
                break
        return self

    # ---- readings the live watch compares ------------------------------------------------------------------------------
    def _downwind(self, cell):
        wx, wy = self.wind.vector
        return (cell[0] - self.lit_at[0]) * wx + (cell[1] - self.lit_at[1]) * wy

    def head_distance(self):
        """How far downwind of the lit cell the furthest burning or burned cell of this Burn lies (cells)."""
        cells = self.sim.fire.keys() or self.sim.ignited
        return max((self._downwind(c) for c in cells), default=0.0)

    def front_width(self):
        """The burning front's width across the wind (cells): the spread of the live fires' cross-wind offsets."""
        if not self.sim.fire:
            return 0.0
        wx, wy = self.wind.vector
        side = [-(c[0] - self.lit_at[0]) * wy + (c[1] - self.lit_at[1]) * wx for c in self.sim.fire]
        return max(side) - min(side)

    # ---- a season: the clock, the keep-alive and regrowth ----------------------------------------------------------------
    def season(self, days, front_days=(2.0, 4.0), quiet_ticks=120000, retry_ticks=2500, sprout_per_day=0.20,
               loss_per_day=0.08, fire=True):
        """`days` of play from a Burn at tick 0: PyrelandsFireFront's clock lights the next Burn front_days after the last
        (PyrelandsTuning.FireFrontMinDays/MaxDays); MapComponent_BurnLine's keep-alive lights one smoulder (0.1) at a random
        grass cell after quiet_ticks with no fire (StandingBurnQuietTicks, retry StandingBurnRetryTicks); once a game hour a
        burned or bare plantable cell regrows grass at sprout_per_day and grass dies off at loss_per_day (pyre_burn_sim's
        rates, fitted to the visit-1 walk saves). Reads .day_shares (the since-generation burned share at each day end),
        .longest_gap (ticks with no fire) and .cover_min (the grass share of the plantable ground at its lowest hour).
        fire=False: no Burn, no clock, no keep-alive (the carpet's no-fire baseline on the same map)."""
        import numpy as np
        fuel = np.frombuffer(self.sim.world.fuel, dtype=np.uint8).reshape(IM.SIZE, IM.SIZE)
        plantable = self.plantable.astype(bool)
        lo, hi = front_days
        if fire and not self.light_burn():
            raise RuntimeError("no lawful upwind edge cell")
        next_front = int((lo + self.rng.random() * (hi - lo)) * DAY) if fire else 10 ** 12
        quiet, last_reseed, gap = 0, -10 ** 9, 0
        self.day_shares, self.longest_gap, self.cover_min, self.fronts, self.reseeds = [], 0, 1.0, int(fire), 0
        nrng = np.random.default_rng(self.rng.randrange(1 << 30))
        dt = HOUR / float(DAY)
        for hour in range(1, int(days * 24) + 1):
            end = hour * HOUR
            while self.sim.tick < end:
                if self.sim.active or self.rain_share(self.sim.tick) > 0:
                    self.step_to(min(end, self.sim.tick + BEAT_RAIN))
                else:                                 # nothing burns and no rain falls: the clock alone moves
                    self.sim.tick = min(end, self.sim.tick + BEAT_RAIN)
                    self.dry_ticks = 0
                    self.large, self.danger = False, 0.0
                t = self.sim.tick
                if self.sim.fire:
                    quiet, gap = 0, 0
                else:
                    quiet += BEAT_RAIN
                    gap += BEAT_RAIN
                    self.longest_gap = max(self.longest_gap, gap)
                    if fire and quiet >= quiet_ticks and t - last_reseed >= retry_ticks:
                        last_reseed = t
                        zs, xs = np.nonzero((fuel == IM.Fuel.DRY) & plantable)
                        if len(zs):
                            i = self.rng.randrange(len(zs))
                            if self.sim.light((int(xs[i]), int(zs[i]))):
                                quiet = 0
                                self.reseeds += 1
                if t >= next_front:
                    next_front = t + int((lo + self.rng.random() * (hi - lo)) * DAY)
                    if self.light_burn():
                        self.fronts += 1
            # once a game hour: regrowth and die-off (cells on fire keep their fuel)
            burning = np.zeros(fuel.shape, bool)
            for (x, z) in self.sim.fire:
                burning[z, x] = True
            spent = plantable & ~burning & ((fuel == IM.Fuel.BURNED) | (fuel == IM.Fuel.BARE))
            sprout = spent & (nrng.random(fuel.shape) < sprout_per_day * dt)
            lose = plantable & ~burning & (fuel == IM.Fuel.DRY) & (nrng.random(fuel.shape) < loss_per_day * dt)
            fuel[lose] = IM.Fuel.BARE
            fuel[sprout] = IM.Fuel.DRY
            if self.sim.fire:
                for z, x in zip(*np.nonzero(sprout)):
                    self.engine.fuel_exposed(self.sim, (int(x), int(z)))
            self.cover_min = min(self.cover_min, float((fuel == IM.Fuel.DRY)[plantable].mean()))
            if hour % 24 == 0:
                self.day_shares.append(round(self.burned(), 4))
        return self

    def summary(self):
        first = self.draws[0][0] / HOUR if self.draws else None
        return dict(start=round(self.scarred / float(self.open), 4), end=round(self.burned(), 4),
                    added=round(self.burned() - self.scarred / float(self.open), 4), peak=self.peak,
                    rain_hour=None if first is None else round(first, 2), draws=len(self.draws),
                    out_hour=round(self.last_fire / HOUR, 2), out=not self.sim.active,
                    out_after_rain=None if first is None or self.sim.active else round(self.last_fire / HOUR - first, 2))


def check_travel_against_cs(cs_text):
    """Compare Python travel ticks with the formula using coefficients from C# TravelTicks."""
    import re
    pats = {"slow_a": r"dryness \* \(([\d.]+) \+ ([\d.]+) \* dryness \* dryness\)",
            "calm": r"1(?:\.0)? \+ strength \* \(([\d.]+) \+ ([\d.]+) \* Math\.Max\(0(?:\.0)?, -dot\)\)",
            "fast": r"([\d.]+) \* powStrength \* dryness",
            "power": r"Math\.Pow\(wind\.Strength, ([\d.]+)\)",
            "cap": r"Math\.Min\(([\d.]+), \(slow \+ fast\)"}
    got = {}
    m = re.search(pats["slow_a"], cs_text)
    if m:
        got["slow_a"], got["slow_b"] = m.group(1), m.group(2)
    m = re.search(pats["calm"], cs_text)
    if m:
        got["calm_a"], got["calm_b"] = m.group(1), m.group(2)
    m = re.search(pats["fast"], cs_text)
    if m:
        got["fast_a"] = m.group(1)
    m = re.search(pats["power"], cs_text)
    if m:
        got["fast_p"] = m.group(1)
    m = re.search(pats["cap"], cs_text)
    if m:
        got["cap"] = m.group(1)
    missing = {"slow_a", "slow_b", "calm_a", "calm_b", "fast_a", "fast_p", "cap"} - got.keys()
    if missing:
        return [("missing C# coefficient", key) for key in sorted(missing)]

    c = {key: float(value) for key, value in got.items()}
    cases = (
        ("calm", IM.Wind(0, 0), 0.5, 1.6, 1, 1, 1.0),
        ("upwind", IM.Wind(4, 180), 1.0, 1.6, 1, 0, 1.0),
        ("downwind", IM.Wind(4, 0), 0.8, 1.6, 1, 0, 0.75),
        ("capped", IM.Wind(12, 0), 1.0, 1.6, 1, 0, 2.0),
    )
    mismatches = []
    for label, wind, dryness, flammability, dx, dy, pace in cases:
        wx, wy = wind.vector
        length = math.hypot(dx, dy)
        dot = (dx * wx + dy * wy) / length
        slow = dryness * (c["slow_a"] + c["slow_b"] * dryness * dryness)
        slow /= 1 + wind.strength * (c["calm_a"] + c["calm_b"] * max(0, -dot))
        fast = c["fast_a"] * wind.strength ** c["fast_p"] * dryness * dryness * max(0, dot) ** 3
        speed = min(c["cap"], (slow + fast) * pace * flammability)
        expected = IM.TICKS_PER_SECOND * length / speed
        actual = travel(wind, dryness, flammability, dx, dy, pace)
        if not math.isclose(actual, expected, rel_tol=1e-12):
            mismatches.append((label, expected, actual))
    return mismatches


if __name__ == "__main__":
    import json
    import time
    hours = int(sys.argv[1]) if len(sys.argv) > 1 else 12
    rain = None if (len(sys.argv) > 2 and sys.argv[2] == "off") else float(sys.argv[2]) if len(sys.argv) > 2 else 3.0
    t0 = time.time()
    b = BurnRain(seed=0, bearing=90.0, burn_rain_hours=rain).run(hours, stop_when_out=True)
    for r in b.reads:
        print(json.dumps(r))
    print(json.dumps(b.summary()), "%.1fs" % (time.time() - t0))
