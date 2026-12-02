"""Shared, deterministic fixtures for all candidates."""
from dataclasses import dataclass
from math import hypot

from model import Fuel, Room, SIZE, Wind, World


@dataclass(frozen=True)
class Scenario:
    key: str
    title: str
    frames: tuple
    view: tuple
    setup: object
    wind: object
    embers: bool | None = None


def steady(strength, direction=0):
    wind = Wind(strength, direction)
    return lambda _: wind


def turning(tick):
    return Wind(6, 90 if tick >= 2100 else 0)


def grass():
    world = World()
    world.fill(45, 84, 50, 99, Fuel.BRUSH)
    world.fill(78, 125, 95, 140, Fuel.GREEN)
    world.fill(112, 147, 133, 155, Fuel.WATER)
    return world, [(52, 112)]


def front():
    world, _ = grass()
    return world, [(52, y) for y in range(93, 128)]


def firebreak():
    world, seeds = front()
    world.fill(61, 0, 68, SIZE, Fuel.BARE)
    return world, seeds


def wet_line():
    world, _ = front()
    world.fill(82, 0, 85, SIZE, Fuel.WET)
    return world, [(45, y) for y in range(93, 128)]


def barn(open_door=True, hearths=1):
    world = World()
    world.fill(85, 106, 111, 129, Fuel.STONE)
    world.fill(86, 107, 110, 128, Fuel.GREEN)
    world.fill(85, 107, 86, 128, Fuel.WOOD)
    world.fill(88, 114, 107, 122, Fuel.BRUSH)
    world.room = Room((86, 107), (110, 128), (110, 117), (111, 117))
    world.set(world.room.door, Fuel.DOOR)
    world.door_open = open_door
    if hearths:
        world.hearths[99, 116] = .24 * hearths
    return world


def barn_fire():
    return barn(), [(84, y) for y in range(114, 122)]


def twenty():
    seeds = [(24 + 45 * col, 28 + 55 * row) for row in range(4) for col in range(5)]
    return World(default=Fuel.BRUSH), seeds


def large():
    return World(default=Fuel.BRUSH), [(x, y) for x in range(46, 77) for y in range(97, 128)
                                       if hypot(x - 61, y - 112) <= 15]


def start(sim, seeds):
    for cell in seeds:
        sim.light(cell, 1.35)


SCENARIOS = (
    Scenario("calm", "Calm grass fire", (0, 600, 1800, 4200, 9000, 18000),
             (10, 68, 108, 166), grass, steady(0)),
    Scenario("strong", "Strong steady wind", (0, 600, 1500, 3000, 6000, 12000),
             (42, 72, 158, 148), grass, steady(6)),
    Scenario("hard", "Very hard wind", (0, 180, 480, 1200, 2400, 4800),
             (40, 65, 250, 155), grass, steady(22, 13)),
    Scenario("turn", "Wind turns 90° clockwise at tick 2,100", (0, 900, 2100, 3000, 4800, 8100),
             (35, 83, 146, 186), front, turning),
    Scenario("break", "Seven-cell bare break · Ignition embers off", (0, 600, 1500, 3000, 6300, 12000),
             (40, 86, 139, 144), firebreak, steady(24), False),
    Scenario("embers", "Seven-cell bare break · Ignition embers on", (0, 600, 1500, 3000, 6300, 12000),
             (40, 86, 139, 144), firebreak, steady(24), True),
    Scenario("backburn", "Wet line · back-burn lit at tick 900", (0, 900, 1800, 3300, 6600, 12600),
             (35, 84, 146, 143), wet_line, steady(6), True),
    Scenario("barn", "Roofed barn · open east door · one hearth", (0, 600, 1800, 3600, 7200, 13200),
             (75, 100, 145, 140), barn_fire, steady(6)),
    Scenario("twenty", "Twenty separate fires at ignition", (0, 300, 600, 1200, 2400, 4200),
             (0, 0, SIZE, SIZE), twenty, steady(6, 27)),
)


def run_scene(scene, fire, air=None, measure=False):
    from model import Simulation

    world, seeds = scene.setup()
    sim = Simulation(world, fire, air, scene.wind, embers=scene.embers, measure=measure)
    start(sim, seeds)
    for tick in scene.frames:
        if scene.key == "backburn" and sim.tick < 900 <= tick:
            sim.advance(900)
            start(sim, [(81, y) for y in range(82, 140)])
        sim.advance(tick)
        yield sim
