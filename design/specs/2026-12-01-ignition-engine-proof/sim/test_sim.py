import math
import unittest

from model import (SIZE, STEP, Fuel, Simulation, Wind, World, bearing, line)
from scenarios import SCENARIOS, barn
from vanilla import FAR, NEAR, VanillaFire, spread_interval


class ModelTests(unittest.TestCase):
    def test_shared_map_clock_and_continuous_wind(self):
        world = World()
        self.assertEqual(len(world.fuel), SIZE ** 2)
        self.assertEqual(SIZE, 250)
        self.assertAlmostEqual(bearing(27)[1], math.sin(math.radians(27)))
        model = Simulation(world, VanillaFire(), wind=lambda t: Wind(6, 90 if t >= STEP else 0))
        self.assertEqual(model.wind(0).vector, (1, 0))
        model.advance(STEP)
        self.assertAlmostEqual(model.wind(model.tick).vector[1], 1)

    def test_barriers_and_fuel_exhaustion(self):
        world = World(default=Fuel.WATER)
        for x, fuel in enumerate((Fuel.BARE, Fuel.STONE, Fuel.WET, Fuel.BURNED, Fuel.DRY)):
            world.set((x + 10, 20), fuel)
        model = Simulation(world, VanillaFire())
        self.assertFalse(any(model.light((x, 20)) for x in range(10, 14)))
        self.assertTrue(model.light((14, 20)))
        model.advance(8000)
        self.assertEqual(model.world.at((14, 20)), Fuel.BURNED)
        self.assertFalse(model.fire)

    def test_vanilla_ring_and_size_gate(self):
        self.assertEqual(len(NEAR), 8)
        self.assertEqual(len(FAR), 11)
        self.assertIn((-2, 0), FAR)
        self.assertNotIn((2, 0), FAR)
        self.assertEqual(spread_interval(1.75), 120)
        model = Simulation(World(), VanillaFire(), wind=lambda _: Wind(0, 0))
        model.light((100, 100))
        model.advance(1500)
        self.assertEqual(len(model.ignited), 1)
        model.advance(6000)
        self.assertGreater(len(model.ignited), 1)

    def test_six_shared_frames(self):
        self.assertEqual(len(SCENARIOS), 9)
        for scene in SCENARIOS:
            self.assertEqual(len(set(scene.frames)), 6)
            self.assertEqual(scene.frames[0], 0)
        self.assertTrue(barn().room.contains((99, 120)))

    def test_barrier_line_checks_corner_cells(self):
        self.assertIn((1, 0), line((0, 0), (2, 2)))
        self.assertIn((0, 1), line((0, 0), (2, 2)))


class VanillaSmokeTests(unittest.TestCase):
    def test_smoke_moves_downwind_and_respects_a_stone_wall(self):
        from gas import GasSmoke
        world = World(default=Fuel.STONE)
        world.fill(40, 49, 70, 50, Fuel.BARE)
        world.hearths[50, 49] = 1
        air = GasSmoke()
        sim = Simulation(world, VanillaFire(), air, lambda _: Wind(6, 0))
        sim.advance(1200)
        self.assertGreater(air.density((55, 49), world), air.density((45, 49), world))
        self.assertEqual(air.density((55, 50), world), 0)


if __name__ == "__main__":
    unittest.main()
