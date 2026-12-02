"""Sparse scalar proxy for wind-shifted vanilla BlindSmoke."""
from collections import defaultdict
from functools import lru_cache

from model import inside

AIR_STEP = 60
HARM = .18
VISIBLE = .013
MIN_DENSITY = .002


@lru_cache(maxsize=256)
def drift(wind, scale, limit):
    wx, wy = wind.vector
    speed = min(limit, scale * wind.strength)
    dx, dy = abs(speed * wx), abs(speed * wy)
    sx, sy = 1 if wx >= 0 else -1, 1 if wy >= 0 else -1
    return tuple((x, y, share) for x, y, share in (
        (0, 0, (1 - dx) * (1 - dy)), (sx, 0, dx * (1 - dy)),
        (0, sy, (1 - dx) * dy), (sx, sy, dx * dy)) if share > 1e-9)


def passes(world, source, target):
    if not inside(target) or world.blocks_air(target):
        return False
    x, y = source
    a, b = target
    return x == a or y == b or not (world.blocks_air((a, y)) and world.blocks_air((x, b)))


def sources(sim, work):
    """A burning wall emits on both sides of the wall."""
    room = sim.world.room
    for cell, amount in sim.emitters(work):
        if room and sim.world.blocks_air(cell):
            x, y = cell
            neighbors = [at for at in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1))
                         if inside(at) and not sim.world.blocks_air(at)]
            if work:
                for at in neighbors:
                    work.charge(3, at)
            for at in neighbors:
                yield at, amount / len(neighbors)
        else:
            yield cell, amount


class GasSmoke:
    def __init__(self):
        self.grid = {}

    def density(self, cell, world, work=None):
        if work:
            work.charge(1, cell)
        return self.grid.get(cell, 0)

    def step(self, sim, wind, work):
        if sim.tick % AIR_STEP:
            return
        world = sim.world
        stencil = drift(wind, .115, .95)
        grid = defaultdict(float)
        for (x, y), value in self.grid.items():
            cell = x, y
            loss = 2 / 255 if world.room and world.room.contains(cell) else 4 / 255
            value -= loss
            if work:
                work.charge(3, cell)
            if value <= 0 or world.blocks_air(cell):
                continue
            for dx, dy, share in stencil:
                target = x + dx, y + dy
                if work:
                    work.charge(4, target if inside(target) else None)
                if passes(world, cell, target):
                    grid[target] += share * value
                elif inside(target):
                    grid[cell] += share * value
        for cell, amount in sources(sim, work):
            grid[cell] += amount
        self.grid = {cell: min(1, value) for cell, value in grid.items() if value >= MIN_DENSITY}
        if work:
            work.charge(2 * len(grid))
