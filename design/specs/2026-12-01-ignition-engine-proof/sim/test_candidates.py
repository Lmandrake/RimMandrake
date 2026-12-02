import unittest

from gas import HARM
from model import Fuel, Simulation, Wind, World
from scenarios import barn, start, steady


class CandidateTests(unittest.TestCase):
    def test_kernel_follows_an_oblique_wind_and_turn(self):
        from kernel import KernelFire
        turn = 1200
        sim = Simulation(World(), KernelFire(), wind=lambda t: Wind(10, 27 if t < turn else 117), embers=False)
        start(sim, [(85, 85)])
        sim.advance(turn)
        before = set(sim.ignited)
        self.assertGreater(max(x for x, _ in before) - 85, 85 - min(x for x, _ in before))
        sim.advance(2400)
        self.assertGreater(max(y for _, y in sim.ignited) - max(y for _, y in before), 12)

    def test_kernel_direct_edge_stops_at_break(self):
        from kernel import KernelFire
        world = World()
        world.fill(91, 0, 97, 250, Fuel.BARE)
        sim = Simulation(world, KernelFire(), wind=steady(22, 13), embers=False)
        start(sim, [(86, 125)])
        sim.advance(1800)
        self.assertEqual(max(x for x, _ in sim.ignited), 90)

    def test_field_finds_door_but_not_sealed_wall(self):
        from field import FieldSmoke
        from vanilla import VanillaFire
        density = []
        for opened in (False, True):
            world = barn(opened, hearths=0)
            world.hearths[111, 117] = 1
            air = FieldSmoke()
            Simulation(world, VanillaFire(), air, steady(6, 180)).advance(1800)
            density.append(air.density((109, 117), world))
        self.assertEqual(density[0], 0)
        self.assertGreater(density[1], .015)

    def test_campfire_vent_capacity_and_layering(self):
        from field import GraphSmoke
        from plumes import PlumeSmoke
        from vanilla import VanillaFire
        for engine in (PlumeSmoke, GraphSmoke):
            for opened, hearths in ((True, 1), (False, 1), (True, 2)):
                with self.subTest(engine=engine, opened=opened, hearths=hearths):
                    world = barn(opened, hearths)
                    air = engine()
                    sim = Simulation(world, VanillaFire(), air)
                    sim.advance(3600)
                    low, head, roof = air.layers
                    self.assertGreater(roof, head)
                    self.assertGreater(head, low)
                    sim.advance(36000)
                    self.assertEqual(air.layers[1] >= HARM, not opened or hearths == 2)

    def test_plumes_leave_old_smoke_in_place_when_wind_turns(self):
        from plumes import PlumeSmoke
        from vanilla import VanillaFire
        world = World()
        world.hearths[50, 50] = 1
        air = PlumeSmoke()
        sim = Simulation(world, VanillaFire(), air,
                         lambda t: Wind(6, 0 if t < 1200 else 90))
        sim.advance(1140)
        self.assertGreater(air.density((57, 50), world), air.density((50, 57), world))
        sim.advance(1320)
        self.assertGreater(air.density((57, 55), world), .016)
        self.assertGreater(air.density((50, 56), world), .016)

    def test_a_burned_door_vents_like_an_open_door(self):
        from plumes import PlumeSmoke
        from vanilla import VanillaFire
        world = barn(False)
        air = PlumeSmoke()
        sim = Simulation(world, VanillaFire(), air)
        world.breaches.add(world.room.door)
        world.set(world.room.door, Fuel.BURNED)
        sim.advance(36000)
        self.assertLess(air.layers[1], HARM)

    def test_very_hard_wind_does_not_turn_a_steady_plume_into_dots(self):
        from plumes import PlumeSmoke
        from vanilla import VanillaFire
        world = World()
        world.hearths[50, 50] = .7
        air = PlumeSmoke()
        sim = Simulation(world, VanillaFire(), air, steady(22))
        sim.advance(1200)
        self.assertGreater(min(air.density((x, 50), world) for x in range(50, 65)), .008)

    def test_puff_budget_keeps_mass_and_centroid(self):
        from plumes import Puff, PlumeSmoke
        air = PlumeSmoke()
        air.puffs = [Puff(float(x), float(y), .6, .8, x % 11)
                     for x in range(0, 200, 2) for y in range(0, 200, 2)]
        x_before = sum(p.x * p.mass for p in air.puffs)
        air.merge_puffs()
        self.assertLessEqual(len(air.puffs), 4096)
        self.assertAlmostEqual(sum(p.mass for p in air.puffs), 6000)
        self.assertAlmostEqual(sum(p.x * p.mass for p in air.puffs), x_before)

    def test_wall_smoke_has_an_exit_without_a_room(self):
        from gas import GasSmoke
        from vanilla import VanillaFire
        world = World()
        world.set((50, 50), Fuel.WOOD)
        air = GasSmoke()
        sim = Simulation(world, VanillaFire(), air)
        sim.light((50, 50))
        sim.advance(120)
        self.assertGreater(air.density((51, 50), world), 0)
        self.assertEqual(air.density((50, 50), world), 0)

    def test_an_east_wall_breach_vents_outside(self):
        from plumes import PlumeSmoke
        from vanilla import VanillaFire
        world = barn(False)
        world.breaches.add((110, 120))
        world.set((110, 120), Fuel.BURNED)
        air = PlumeSmoke()
        sim = Simulation(world, VanillaFire(), air, steady(6))
        sim.advance(3600)
        self.assertGreater(air.density((111, 120), world), 0)

    def test_puff_index_reflects_an_immediate_door_withdrawal(self):
        from plumes import Puff, PlumeSmoke
        air = PlumeSmoke()
        air.puffs = [Puff(50., 50., .3, .8)]
        air.rebuild_index(None)
        self.assertGreater(air.outdoor_density((50, 50)), 0)
        self.assertAlmostEqual(air.withdraw((50, 50), .3, None), .3)
        self.assertEqual(air.outdoor_density((50, 50)), 0)
