"""Cluster emissions into small puffs and query their shared density function."""
from collections import defaultdict
from dataclasses import dataclass
from math import ceil, exp, floor, pi, sqrt

from gas import AIR_STEP, sources
from rooms import RoomSmoke

CLUSTER = 6
BIN = 8
LIFETIME = 120         # a backstop on age; a puff ends by thinning (DILUTE_FLOOR) well before
DIFFUSIVE = .20
TURBULENT = .02        # an aging cloud widens as it thins (his early look, 2026-12-04: "diffuse out and sparsify")
DILUTE_FLOOR = .0005   # a puff whose peak head density is below this ends: a cloud thins away, never vanishes at once


def spread_growth(age):
    return DIFFUSIVE * age + TURBULENT * age * age
PUFF_BUDGET = 4096


@dataclass
class Puff:
    x: float
    y: float
    mass: float
    variance: float
    age: float = 0.

    @property
    def spread(self):
        return self.variance + spread_growth(self.age)


class PlumeSmoke(RoomSmoke):
    def __init__(self):
        super().__init__()
        self.puffs = []
        self.bins = {}

    def outdoor_density(self, cell, work=None):
        x, y = cell
        puffs = self.bins.get((x // BIN, y // BIN), ())
        if work:
            work.charge(1 + 9 * len(puffs), cell)
        result = 0.
        for puff, factor, inverse, limit in puffs:
            distance = (x - puff.x) ** 2 + (y - puff.y) ** 2
            if distance <= limit:
                result += puff.mass * factor * exp(-distance * inverse)
        return result

    def rebuild_index(self, work):
        bins = defaultdict(list)
        for puff in self.puffs:
            variance = puff.spread
            limit = 9 * variance
            radius = sqrt(limit)
            view = puff, 1 / (2 * pi * variance), .5 / variance, limit
            if work:
                work.charge(9)
            for y in range(floor((puff.y - radius) / BIN), floor((puff.y + radius) / BIN) + 1):
                for x in range(floor((puff.x - radius) / BIN), floor((puff.x + radius) / BIN) + 1):
                    bins[x, y].append(view)
                    if work:
                        work.charge(2)
        self.bins = bins

    def withdraw(self, cell, requested, work):
        x, y = cell
        weighted = []
        for puff, factor, inverse, limit in self.bins.get((x // BIN, y // BIN), ()):
            distance = (x - puff.x) ** 2 + (y - puff.y) ** 2
            if distance <= limit and puff.mass:
                weighted.append((puff, puff.mass * factor * exp(-distance * inverse)))
            if work:
                work.charge(9, cell)
        total = sum(weight for _, weight in weighted)
        removed = 0.
        for puff, weight in weighted:
            amount = min(puff.mass, requested * weight / total)
            puff.mass -= amount
            removed += amount
        return removed

    def merge_puffs(self, work=None):
        """Coarsen in space and age until the index has bounded storage."""
        stride = 4
        while len(self.puffs) > PUFF_BUDGET:
            clusters = {}
            for puff in self.puffs:
                key = (floor(puff.x / stride), floor(puff.y / stride), int(puff.age // stride))
                item = clusters.setdefault(key, [0., 0., 0., 0., 0.])
                item[0] += puff.mass
                item[1] += puff.mass * puff.x
                item[2] += puff.mass * puff.y
                item[3] += puff.mass * (puff.spread + (puff.x ** 2 + puff.y ** 2) / 2)
                item[4] += puff.mass * puff.age
                if work:
                    work.charge(17)
            self.puffs = []
            for mass, sum_x, sum_y, moment, sum_age in clusters.values():
                x, y, age = sum_x / mass, sum_y / mass, sum_age / mass
                variance = max(.72, moment / mass - (x * x + y * y) / 2 - spread_growth(age))
                self.puffs.append(Puff(x, y, mass, variance, age))
                if work:
                    work.charge(12)
            stride *= 2

    def step(self, sim, wind, work):
        if sim.tick % AIR_STEP:
            return
        room_input, outside = self.split_sources(sim, sources(sim, work), work)
        flux = self.exchange(sim.world, room_input, lambda at: self.outdoor_density(at, work),
                             lambda at, amount: self.withdraw(at, amount, work), work)
        outside.extend(flux)
        wx, wy = wind.vector
        distance = .36 * wind.strength
        remaining = []
        for puff in self.puffs:
            if work:
                work.charge(6)
            puff.x += distance * wx
            puff.y += distance * wy
            puff.mass *= .946
            puff.age += 1
            if puff.age < LIFETIME and puff.mass >= .008 and puff.mass / (2 * pi * puff.spread) >= DILUTE_FLOOR:
                remaining.append(puff)
        self.puffs = remaining

        # Aggregate by source neighborhood, weighting both the center and variance.
        clusters = {}
        for (x, y), amount in outside:
            key = x // CLUSTER, y // CLUSTER
            total = clusters.setdefault(key, [0., 0., 0., 0.])
            total[0] += amount
            total[1] += x * amount
            total[2] += y * amount
            total[3] += (x * x + y * y) * amount
            if work:
                work.charge(8, (x, y))
        segments = max(1, ceil(distance / 2.5))
        for mass, sum_x, sum_y, sum_r in clusters.values():
            x, y = sum_x / mass, sum_y / mass
            variance = .72 + max(0, (sum_r / mass - x * x - y * y) / 2)
            # Reconstruct emission between samples so a steady hard wind
            # produces a trail rather than a train of discrete dots.
            for i in range(segments):
                along = i * distance / segments
                self.puffs.append(Puff(x + along * wx, y + along * wy, mass / segments, variance))
            if work:
                work.charge(7 + 6 * segments)
        self.merge_puffs(work)
        self.rebuild_index(work)
