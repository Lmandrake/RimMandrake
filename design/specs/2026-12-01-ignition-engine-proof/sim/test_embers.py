import unittest
from unittest.mock import patch

from experiments import DefenceLane
from kernel import KernelFire
from model import Fuel, Simulation, Wind, World
from scenarios import start, steady
from vanilla import FAR, VanillaFire

SOURCE = (100, 100)


def isolated(strength=0, size=1.35, wind=None):
    world = World(default=Fuel.BARE)
    world.set(SOURCE, Fuel.DRY)
    sim = Simulation(world, KernelFire(), wind=wind or steady(strength))
    sim.light(SOURCE, size=size)
    return sim


class EmberTests(unittest.TestCase):
    def test_calm_fire_draws_embers_in_flight_and_they_land_nearby(self):
        landed = []
        sim = isolated()
        sim.ember_observer = landed.append
        for tick in range(10, 610, 10):
            sim.advance(tick)
            if sim.embers.flights:
                flight = next(iter(sim.embers.flights.values()))
                x, y, height = sim.embers.position(flight, tick)
                self.assertGreater(height, 0)
                self.assertLess(abs(x - SOURCE[0]), 1.5)
                self.assertLess(abs(y - SOURCE[1]), 1.5)
                self.assertGreater(flight.lands, tick)
                break
        else:
            self.fail("The calm fire never had an ember in the air")
        sim.advance(1800)
        self.assertTrue(landed)
        self.assertTrue(any(event.target != SOURCE for event in landed))
        for event in landed:
            self.assertLessEqual(max(abs(a - b) for a, b in zip(event.target, SOURCE)), 1)
            self.assertFalse(event.lit)

    def test_hotter_fire_and_stronger_wind_raise_rate_and_range(self):
        from embers import drift_speed, ember_rate, flight_seconds

        self.assertGreater(ember_rate(1, 0), ember_rate(.2, 0))
        self.assertGreater(ember_rate(1, 18), ember_rate(1, 6))
        self.assertGreater(flight_seconds(1.5), flight_seconds(.2))
        self.assertGreater(drift_speed(18), drift_speed(6))
        self.assertEqual(drift_speed(0), 0)

    def test_in_flight_ember_turns_with_the_wind(self):
        sim = isolated(wind=lambda tick: Wind(24, 0 if tick < 60 else 90))
        sim.advance(60)
        flight = next(flight for flight in sim.embers.flights.values() if flight.launched < 60)
        before = sim.embers.position(flight, 60)
        sim.advance(70)
        after = sim.embers.position(flight, 70)
        self.assertGreater(before[0], SOURCE[0])
        self.assertAlmostEqual(after[0] - before[0], 0, delta=.5)
        self.assertGreater(after[1] - before[1], 1)

    def test_landing_uses_current_fuel_and_checks_wet_stone_and_bare(self):
        from embers import ignition_chance

        for fuel in (Fuel.WET, Fuel.STONE, Fuel.BARE, Fuel.WATER):
            world = World(default=fuel)
            self.assertEqual(ignition_chance(1.5, world.flammability(SOURCE)), 0)
        world = World()
        world.local_dryness[SOURCE] = .3
        self.assertGreater(ignition_chance(1.5, world.flammability((101, 100))),
                           ignition_chance(1.5, world.flammability(SOURCE)))
        self.assertGreater(ignition_chance(1.5, 1), ignition_chance(.3, 1))
        sim = isolated(24)
        sim.advance(60)
        flight = next(iter(sim.embers.flights.values()))
        target = tuple(round(a) for a in sim.embers.project(flight, sim.tick, sim.wind(sim.tick))[:2])
        sim.world.set(target, Fuel.DRY)
        observed = []
        sim.ember_observer = observed.append
        with patch("embers.ignition_chance", return_value=1):
            sim.advance(flight.lands)
        self.assertTrue(any(event.flight == flight and event.target == target and event.lit
                            for event in observed))
        self.assertEqual(sim.fire[target].born, flight.lands)

    def test_break_sweep_matches_ignition_on_an_installed_break(self):
        from ember_trials import breach_time, widest_crossing

        width = widest_crossing(24, 1, 11)
        self.assertGreaterEqual(width, 7)
        self.assertIsNotNone(breach_time(24, 1, 11, width))
        self.assertIsNone(breach_time(24, 1, 11, width + 1))
        self.assertIsNone(breach_time(0, 1, 11, 1))

    def test_lane_stays_live_after_last_fire_if_an_ember_is_airborne(self):
        lane = DefenceLane(KernelFire(), 24, 1, 11, "none")
        lane.advance(60)
        self.assertTrue(lane.sim.fire)
        for cell in tuple(lane.sim.fire):
            lane.sim.expire(cell)
        self.assertFalse(lane.finished)
        self.assertTrue(lane.sim.embers.flights)


class VanillaReferenceTests(unittest.TestCase):
    def test_vanilla_reference_includes_sparks(self):
        dx, dy = FAR[0]
        target = SOURCE[0] + dx, SOURCE[1] + dy
        for obstruction in (Fuel.BARE, Fuel.STONE):
            world = World(default=Fuel.BARE)
            world.set(SOURCE, Fuel.DRY)
            world.set(target, Fuel.DRY)
            world.set((99, 100), obstruction)
            sim = Simulation(world, VanillaFire())
            start(sim, [SOURCE])
            with patch.object(sim.random, "random", side_effect=[.9, 0, 0]), \
                    patch.object(sim.random, "choices", return_value=[FAR[0]]):
                sim.engine.spread(sim, SOURCE, Wind(0, 0), None, 0)
            self.assertEqual(target in sim.ignited, obstruction == Fuel.BARE)
