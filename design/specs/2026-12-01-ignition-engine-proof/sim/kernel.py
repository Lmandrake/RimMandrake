"""An edge advances along heated links. Burned interiors need no spread work."""
from functools import lru_cache
from heapq import heapify, heappop, heappush
from itertools import count
from math import hypot, inf
from typing import NamedTuple

from model import FUEL, TICKS_PER_SECOND, inside
from vanilla import NEAR, VanillaFire

EXPIRE, EMBER, ARRIVE = range(3)


class Link(NamedTuple):
    began: float
    duration: float
    credit: float

    @property
    def due(self):
        return self.began + (1 - self.credit) * self.duration


@lru_cache(maxsize=2048)
def travel(wind, dryness, flammability, dx, dy, pace=1.0):
    wx, wy = wind.vector
    length = hypot(dx, dy)
    dot = (dx * wx + dy * wy) / length
    slow = dryness * (.065 + .13 * dryness ** 2)
    slow /= 1 + wind.strength * (.025 + .16 * max(0, -dot))
    fast = .048 * wind.strength ** 1.67 * dryness ** 2 * max(0, dot) ** 3
    speed = min(6, (slow + fast) * pace * flammability)
    return TICKS_PER_SECOND * length / speed if speed else inf


class KernelFire:
    def __init__(self, pace=1.0):
        self.pace = pace
        self.links = {}
        self.queue = []
        self.ember_events = set()
        self.wind = None
        self.serials = count()

    @staticmethod
    def lifetime(profile, dryness):
        # Active residence can be short even while a spent interior emits no fire.
        return int(profile.duration * (.26 + .20 * dryness))

    def push(self, when, action, source, payload):
        heappush(self.queue, (when, action, next(self.serials), source, payload))

    def plan(self, sim, source, target, when, credit=0):
        wind = self.wind if self.wind is not None else sim.wind(when)
        dx, dy = target[0] - source[0], target[1] - source[1]
        fuel = FUEL[sim.world.at(target)]
        duration = travel(wind, sim.world.dryness, fuel.flammability, dx, dy, self.pace)
        if duration == inf:
            return
        link = Link(when, duration, min(1, credit))
        self.links[source, target] = link
        self.push(link.due, ARRIVE, source, target)

    def schedule_ember(self, sim, cell, when):
        if sim.spotting and cell not in self.ember_events:
            self.ember_events.add(cell)
            self.push(when + 150, EMBER, cell, None)

    @staticmethod
    def can_link(sim, source, target):
        if not sim.available(target):
            return False
        x, y = source
        a, b = target
        return x == a or y == b or (sim.world.at((a, y)) in FUEL or sim.world.at((x, b)) in FUEL)

    def light(self, sim, cell):
        burn = sim.fire[cell]
        self.push(burn.ends, EXPIRE, cell, None)
        self.schedule_ember(sim, cell, burn.born)
        for dx, dy in NEAR:
            target = cell[0] + dx, cell[1] + dy
            if sim.work:
                sim.work.charge(4, target if inside(target) else None)
            if self.can_link(sim, cell, target):
                self.plan(sim, cell, target, burn.born)

    def fuel_covered(self, target):
        for dx, dy in NEAR:
            source = target[0] + dx, target[1] + dy
            self.links.pop((source, target), None)

    def fuel_exposed(self, sim, target):
        for dx, dy in NEAR:
            source = target[0] + dx, target[1] + dy
            if source in sim.fire and self.can_link(sim, source, target):
                self.plan(sim, source, target, sim.tick)
                self.schedule_ember(sim, source, sim.tick)

    @staticmethod
    def flame(sim, cell, burn):
        return sim.tick - burn.born <= 210 or any(
            sim.available((cell[0] + dx, cell[1] + dy)) for dx, dy in NEAR)

    def expire(self, sim, cell):
        for dx, dy in NEAR:
            self.links.pop((cell, (cell[0] + dx, cell[1] + dy)), None)

    def replan(self, sim, wind, work):
        links = self.links
        self.links = {}
        self.queue = [event for event in self.queue if event[1] != ARRIVE]
        heapify(self.queue)
        self.wind = wind
        for (source, target), link in links.items():
            if work:
                work.charge(8, target)
            if sim.available(target):
                elapsed = sim.tick - link.began
                self.plan(sim, source, target, sim.tick, link.credit + elapsed / link.duration)

    def step(self, sim, wind, work):
        if self.wind is None:
            self.wind = wind
        # Consume the previously heating links through the change time. Surviving
        # links carry their accumulated credit into the new wind.
        while self.queue and self.queue[0][0] <= sim.tick:
            when, action, _, source, target = heappop(self.queue)
            burn = sim.fire.get(source)
            if work:
                work.charge(3, source)
            if action == EMBER:
                self.ember_events.discard(source)
            if burn is None:
                continue
            if action == EXPIRE:
                sim.expire(source)
            elif action == EMBER:
                # Only the active perimeter throws long embers.
                if any((source, (source[0] + dx, source[1] + dy)) in self.links for dx, dy in NEAR):
                    VanillaFire.wind_ember(sim, source, self.wind, work, when)
                    self.schedule_ember(sim, source, when)
                if work:
                    work.charge(8, source)
            else:
                if work:
                    work.charge(3, target)
                link = self.links.get((source, target))
                if link and when == link.due:
                    del self.links[source, target]
                    if sim.available(target) and not sim.light(target, born=when):
                        self.plan(sim, source, target, when)
        if self.wind != wind:
            self.replan(sim, wind, work)
