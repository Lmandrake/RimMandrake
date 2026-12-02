"""Map, clock and experiment inputs. Coordinates increase east and south."""
from dataclasses import dataclass
from enum import IntEnum
from math import cos, radians, sin
from random import Random
from typing import NamedTuple

SIZE = 250
STEP = 10
TICKS_PER_SECOND = 60
Cell = tuple[int, int]


class Fuel(IntEnum):
    BARE = 0
    DRY = 1
    GREEN = 2
    BRUSH = 3
    WOOD = 4
    STONE = 5
    WATER = 6
    WET = 7
    BURNED = 8
    DOOR = 9


class Profile(NamedTuple):
    flammability: float
    duration: int
    smoke: float


FUEL = {
    Fuel.DRY: Profile(1.00, 4800, 0.28),
    Fuel.GREEN: Profile(0.65, 3900, 0.38),
    Fuel.BRUSH: Profile(1.00, 6000, 0.52),
    Fuel.WOOD: Profile(1.00, 7500, 0.78),
    Fuel.DOOR: Profile(1.00, 7500, 0.78),
}


def inside(cell):
    return 0 <= cell[0] < SIZE and 0 <= cell[1] < SIZE


def bearing(degrees):
    angle = radians(degrees % 360)
    return cos(angle), sin(angle)


@dataclass(frozen=True)
class Wind:
    strength: float
    direction: float

    @property
    def vector(self):
        return bearing(self.direction)


@dataclass(frozen=True)
class Room:
    lo: Cell
    hi: Cell
    door: Cell
    outside: Cell

    def contains(self, cell):
        x, y = cell
        return self.lo[0] <= x < self.hi[0] and self.lo[1] <= y < self.hi[1]

    @property
    def area(self):
        return (self.hi[0] - self.lo[0]) * (self.hi[1] - self.lo[1])


class World:
    def __init__(self, default=Fuel.DRY, dryness=1.0):
        self.fuel = bytearray([default]) * (SIZE * SIZE)
        self.dryness = dryness
        self.local_dryness = {}
        self.room = None
        self.door_open = False
        self.hearths = {}
        self.breaches = set()

    def at(self, cell):
        return Fuel(self.fuel[cell[1] * SIZE + cell[0]])

    def set(self, cell, fuel):
        self.fuel[cell[1] * SIZE + cell[0]] = fuel

    def fill(self, x0, y0, x1, y1, fuel):
        for y in range(y0, y1):
            start = y * SIZE + x0
            self.fuel[start:start + x1 - x0] = bytearray([fuel]) * (x1 - x0)

    def blocks_air(self, cell):
        fuel = self.at(cell)
        return fuel in (Fuel.STONE, Fuel.WOOD) or (fuel == Fuel.DOOR and not self.door_open)

    def dryness_at(self, cell):
        return self.local_dryness.get(cell, self.dryness)

    def flammability(self, cell):
        profile = FUEL.get(self.at(cell))
        if not profile:
            return 0.0
        return profile.flammability * (0.12 + 0.88 * self.dryness_at(cell))


class WetLine:
    """Hold a layer of water over its original fuel until the experiment drains it."""
    def __init__(self, sim, x0, y0, x1, y1):
        self.covered = {}
        cover = getattr(sim.engine, "fuel_covered", None)
        for y in range(y0, y1):
            for x in range(x0, x1):
                cell = x, y
                if sim.available(cell):
                    self.covered[cell] = sim.world.at(cell)
                    sim.world.set(cell, Fuel.WET)
                    if cover:
                        cover(cell)

    def drain(self, sim):
        for cell, fuel in self.covered.items():
            sim.world.set(cell, fuel)
        expose = getattr(sim.engine, "fuel_exposed", None)
        if expose:
            for cell in self.covered:
                expose(sim, cell)
        self.covered.clear()


def line(start, end):
    """Supercover between cell centres, excluding endpoints."""
    x, y = start
    dx, dy = end[0] - x, end[1] - y
    nx, ny = abs(dx), abs(dy)
    sx, sy = (1 if dx >= 0 else -1), (1 if dy >= 0 else -1)
    ix = iy = 0
    while (x, y) != end:
        horizontal = (2 * ix + 1) * ny
        vertical = (2 * iy + 1) * nx
        if horizontal == vertical:
            yield x + sx, y
            yield x, y + sy
            x, y = x + sx, y + sy
            ix, iy = ix + 1, iy + 1
        elif horizontal < vertical:
            x += sx
            ix += 1
        else:
            y += sy
            iy += 1
        if (x, y) != end:
            yield x, y


@dataclass(frozen=True)
class Burn:
    born: float
    starts_at: float
    ends: float
    fuel: Fuel


class Work:
    """Distinct coordinates per step and logical operations, independent of Python timing."""

    def __init__(self):
        self.cells = set()
        self.ops = 0
        self.total_cells = self.total_ops = self.peak_cells = self.peak_ops = 0

    def charge(self, operations, cell=None):
        self.ops += operations
        if cell is not None:
            self.cells.add(cell)

    def finish(self):
        cells = len(self.cells)
        self.total_cells += cells
        self.total_ops += self.ops + STEP  # One idle dispatch per game tick
        self.peak_cells = max(self.peak_cells, cells)
        self.peak_ops = max(self.peak_ops, self.ops + 1)
        self.cells.clear()
        self.ops = 0


class Simulation:
    def __init__(self, world, engine, smoke=None, wind=lambda _: Wind(0, 0),
                 seed=11, embers=None, defence=None, measure=False, drift_scale=1.,
                 ember_observer=None):
        self.world, self.engine, self.air, self.wind = world, engine, smoke, wind
        from embers import EmberField

        self.defence = defence
        if embers is None:
            embers = getattr(engine, "emits_embers", False)
        self.embers = EmberField(drift_scale) if embers else None
        self.ember_observer = ember_observer
        self.random = Random(seed)
        self.ember_random = Random(seed + 10000)
        self.work = Work() if measure else None
        self.tick = 0
        self.fire = {}
        self.ignited = set()
        self.spots = set()

    def available(self, cell):
        return inside(cell) and cell not in self.fire and self.world.at(cell) in FUEL

    def light(self, cell, size=0.1, born=None):
        born = self.tick if born is None else born
        if not self.available(cell) or (self.defence and self.defence.intercept(born, cell)):
            return False
        fuel = self.world.at(cell)
        lifetime = self.engine.lifetime(FUEL[fuel], self.world.dryness)
        self.fire[cell] = Burn(born, size, born + lifetime, fuel)
        self.ignited.add(cell)
        self.engine.light(self, cell)
        if self.embers:
            self.embers.light(self, cell, self.fire[cell])
        return True

    def expire(self, cell):
        burn = self.fire.pop(cell)
        self.world.set(cell, Fuel.BURNED)
        if burn.fuel in (Fuel.WOOD, Fuel.DOOR) and self.world.room:
            self.world.breaches.add(cell)
        self.engine.expire(self, cell)

    def emitters(self, work=None):
        for cell, burn in self.fire.items():
            if work:
                work.charge(2, cell)
            yield cell, FUEL[burn.fuel].smoke
        for cell, amount in self.world.hearths.items():
            if work:
                work.charge(1, cell)
            yield cell, amount

    @property
    def active(self):
        return bool(self.fire or (self.embers and self.embers.flights))

    def advance(self, end):
        if end < self.tick or end % STEP:
            raise ValueError("target must be a future tick on the simulation clock")
        wind = self.wind(self.tick)
        while self.tick < end:
            self.tick += STEP
            if self.defence:
                self.defence.update(self)
            previous, wind = wind, self.wind(self.tick)
            self.engine.step(self, wind, self.work)
            if self.embers:
                self.embers.step(self, previous, wind)
            if self.air:
                self.air.step(self, wind, self.work)
            if self.work:
                self.work.finish()
