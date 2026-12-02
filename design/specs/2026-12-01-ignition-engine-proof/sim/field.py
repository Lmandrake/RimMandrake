"""A fine local field and a separate coarse graph air candidate."""
from collections import defaultdict
from functools import lru_cache

from gas import AIR_STEP, MIN_DENSITY, drift, passes, sources
from model import SIZE, inside
from rooms import RoomSmoke

CARDINAL = ((-1, 0), (1, 0), (0, -1), (0, 1))


@lru_cache(maxsize=256)
def stencil(wind, scale, limit):
    weights = defaultdict(float)
    for x, y, share in drift(wind, scale, limit):
        weights[x, y] += .8 * share
    for dx, dy in CARDINAL:
        weights[dx, dy] += .05
    return tuple((x, y, weight) for (x, y), weight in weights.items())


class FieldSmoke:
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
        grid = defaultdict(float)
        flow = stencil(wind, .14, .96)
        for (x, y), concentration in self.grid.items():
            cell = x, y
            if work:
                work.charge(3, cell)
            if world.blocks_air(cell):
                continue
            roofed = world.room and world.room.contains(cell)
            value = concentration * (.975 if roofed else .93)
            for dx, dy, share in flow:
                target = x + dx, y + dy
                if work:
                    work.charge(5, target if inside(target) else None)
                if passes(world, cell, target):
                    grid[target] += share * value
                elif inside(target):
                    grid[cell] += share * value
        for cell, amount in sources(sim, work):
            grid[cell] += amount
        self.grid = {cell: min(1, value) for cell, value in grid.items() if value >= MIN_DENSITY}
        if work:
            work.charge(2 * len(grid))


NODE = 5
NODES = SIZE // NODE


class GraphSmoke(RoomSmoke):
    """Open blocks exchange with local neighbours. One room supplies layered nodes."""
    def __init__(self):
        super().__init__()
        self.grid = {}

    def outdoor_density(self, cell, work=None):
        if work:
            work.charge(2, cell)
        return self.grid.get((cell[0] // NODE, cell[1] // NODE), 0)

    def step(self, sim, wind, work):
        if sim.tick % AIR_STEP:
            return
        inputs, outside = self.split_sources(sim, sources(sim, work), work)
        grid = defaultdict(float)
        for (x, y), concentration in self.grid.items():
            if work:
                work.charge(2, (NODE * x + 2, NODE * y + 2))
            for dx, dy, share in stencil(wind, .077, .96):
                a, b = x + dx, y + dy
                if 0 <= a < NODES and 0 <= b < NODES:
                    grid[a, b] += .89 * concentration * share
                    if work:
                        work.charge(4, (NODE * a + 2, NODE * b + 2))
        for (x, y), amount in outside:
            grid[x // NODE, y // NODE] += amount / NODE ** 2
        def exterior(cell):
            return grid.get((cell[0] // NODE, cell[1] // NODE), 0)

        def withdraw(cell, requested):
            node = cell[0] // NODE, cell[1] // NODE
            amount = min(requested, grid.get(node, 0) * NODE ** 2)
            grid[node] -= amount / NODE ** 2
            return amount

        for (x, y), amount in self.exchange(sim.world, inputs, exterior, withdraw, work):
            grid[x // NODE, y // NODE] += amount / NODE ** 2
        self.grid = {cell: value for cell, value in grid.items() if value >= MIN_DENSITY}
        if work:
            work.charge(2 * len(grid))
