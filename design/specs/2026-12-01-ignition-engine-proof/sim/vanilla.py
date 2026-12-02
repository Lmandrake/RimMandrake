"""RimWorld 1.6 Fire.TrySpread on the shared terrain model."""
from functools import lru_cache
from heapq import heappop, heappush
from math import ceil, exp, hypot

from model import STEP, inside, line

NEAR = ((0, -1), (1, 0), (0, 1), (-1, 0), (1, -1), (1, 1), (-1, 1), (-1, -1))
FAR = ((-2, 0), (0, 2), (0, -2), (2, 1), (2, -1), (-2, 1),
       (-2, -1), (-1, 2), (1, 2), (-1, -2), (1, -2))
GROWTH = 0.00055


def spread_interval(size):
    return max(75, 150 - (size - 1) * 40)


@lru_cache(maxsize=256)
def weighted_ring(ring, wind):
    wx, wy = wind.vector
    bias = 0.8 * wind.strength / (1 + 0.2 * wind.strength)
    return tuple(exp(bias * (x * wx + y * wy) / hypot(x, y)) for x, y in ring)


class VanillaFire:
    def __init__(self):
        self.queue = []

    @staticmethod
    def lifetime(profile, dryness):
        return int(profile.duration * (0.75 + 0.25 * dryness))

    def size(self, sim, cell, burn, tick):
        age = tick - burn.born
        # The 150-tick vanilla growth batches have a spatial phase.
        phase = (53 * cell[0] + 97 * cell[1]) % 150
        batches = (age + phase) // 150
        return min(1.75, burn.starts_at + GROWTH * sim.world.flammability(cell) * 150 * batches)

    def light(self, sim, cell):
        burn = sim.fire[cell]
        phase = (53 * cell[0] + 97 * cell[1]) % 150
        gain = GROWTH * sim.world.flammability(cell) * 150
        batches = 0 if burn.starts_at > 1 else int((1 - burn.starts_at) / gain) + 1
        ready = max(0, 150 * batches - phase)
        shift = sim.random.random() * spread_interval(burn.starts_at)
        due = burn.born + ready + max(STEP, ceil(spread_interval(1) - shift))
        heappush(self.queue, (min(burn.ends, due), cell, burn.born))

    def expire(self, sim, cell):
        pass

    def step(self, sim, wind, work):
        while self.queue and self.queue[0][0] <= sim.tick:
            _, cell, born = heappop(self.queue)
            burn = sim.fire.get(cell)
            if work:
                work.charge(3, cell)
            if burn is None or burn.born != born:
                continue
            if sim.tick >= burn.ends:
                sim.expire(cell)
                continue
            size = self.size(sim, cell, burn, sim.tick)
            if size > 1:
                self.spread(sim, cell, wind, work)
            # Subtracting size threshold and summing the phase above approximates the
            # decompiled interval clock. Wind biases the target lottery only.
            due = sim.tick + ceil(spread_interval(size))
            heappush(self.queue, (min(burn.ends, due), cell, born))

    def spread(self, sim, cell, wind, work):
        far = sim.random.random() >= .8
        ring = FAR if far else NEAR
        dx, dy = sim.random.choices(ring, weights=weighted_ring(ring, wind))[0]
        target = cell[0] + dx, cell[1] + dy
        if work:
            work.charge(4 + len(ring), target if inside(target) else None)
        if sim.available(target) and sim.random.random() < sim.world.flammability(target):
            if not far:
                sim.light(target)
            elif sim.spotting and self.clear_shot(sim, cell, target, work):
                if sim.light(target):
                    sim.spots.add(target)
        self.wind_ember(sim, cell, wind, work)

    @staticmethod
    def clear_shot(sim, cell, target, work):
        for at in line(cell, target):
            if work:
                work.charge(1, at)
            if sim.world.blocks_air(at):
                return False
        return True

    @staticmethod
    def wind_ember(sim, cell, wind, work, born=None):
        """Both fire engines use the same optional long-spotting rule."""
        if not sim.spotting or wind.strength < 3:
            return
        # Rate per 150 eligible source ticks. The extra range is an experiment,
        # separate from the vanilla short-ring spark.
        chance = min(.14, .00065 * wind.strength ** 2) * sim.world.dryness
        if work:
            work.charge(2, cell)
        rng = sim.ember_random
        if rng.random() >= chance:
            return
        reach = sim.ember_reach * (2 + wind.strength * rng.uniform(.45, 1.20))
        lateral = rng.uniform(-.22, .22) * reach
        wx, wy = wind.vector
        target = (round(cell[0] + reach * wx - lateral * wy),
                  round(cell[1] + reach * wy + lateral * wx))
        if work:
            work.charge(6, target if inside(target) else None)
        if (sim.available(target) and rng.random() < sim.world.flammability(target)
                and VanillaFire.clear_shot(sim, cell, target, work) and sim.light(target, born=born)):
            sim.spots.add(target)
