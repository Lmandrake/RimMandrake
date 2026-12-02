import unittest

from ember_extreme import (CONDITIONS, SHORT_REACH, WALK_TICKS, DefenceTrace, EmberLoading,
                           boundary_bins, run_trial)
from experiments import SAFE, defence_trial
from kernel import KernelFire
from model import Fuel, Simulation, Wind, World
from vanilla import VanillaFire


class EmberExtremeTests(unittest.TestCase):
    def test_warning_tracks_fire_and_wind_before_the_first_launch(self):
        def wind(tick):
            return Wind(22 if tick < 100 or tick >= 200 else 10, 0)

        world = World(default=Fuel.BARE)
        source = (50, 125)
        world.set(source, Fuel.DRY)
        rule = EmberLoading(CONDITIONS["combined"])
        sim = Simulation(world, KernelFire(), wind=wind, spotting=True, ember_rule=rule)
        sim.advance(50)
        self.assertIsNone(rule.sign)
        sim.light(source)
        sim.advance(90)
        self.assertEqual(rule.sign, 60)
        self.assertFalse(rule.can_launch(sim, source, wind(90), 90))
        sim.advance(100)
        self.assertIsNone(rule.active_since)
        sim.advance(200)
        self.assertEqual(rule.active_since, 200)
        self.assertFalse(rule.can_launch(sim, source, wind(200), 200))
        sim.advance(400)
        self.assertTrue(rule.can_launch(sim, source, wind(400), 400))
        VanillaFire.wind_ember(sim, source, wind(400), None)

    def test_fresh_fuel_must_warm_even_while_an_old_front_can_launch(self):
        world = World(default=Fuel.BARE)
        first, fresh = (50, 125), (70, 125)
        world.set(first, Fuel.DRY)
        world.set(fresh, Fuel.DRY)
        rule = EmberLoading(CONDITIONS["combined"])
        wind = Wind(22, 0)
        sim = Simulation(world, KernelFire(), wind=lambda _: wind, spotting=True, ember_rule=rule)
        sim.light(first)
        sim.advance(240)
        sim.light(fresh)
        self.assertTrue(rule.can_launch(sim, first, wind, sim.tick))
        self.assertFalse(rule.can_launch(sim, fresh, wind, sim.tick))

    def test_crossing_is_distinct_from_ignition_and_from_direct_breach(self):
        trace = DefenceTrace()
        trace.ember(30, (74, 125), (SAFE, 125), True)
        trace.ember(40, (73, 125), (SAFE, 133), False)
        trace.ember(50, (73, 125), (SAFE + 1, 125), True)
        self.assertEqual(trace.crossing.tick, 40)
        self.assertEqual(trace.landing.tick, 50)
        self.assertIsNone(trace.breach)
        self.assertIsNotNone(trace.spot)

    def test_extreme_crosses_after_a_walker_can_clear_and_neighbour_does_not(self):
        condition = CONDITIONS["combined"]
        trace = run_trial(17, 1., 11, "backburn", 3600, condition)
        self.assertIsNotNone(trace.sign)
        self.assertIsNotNone(trace.landing)
        self.assertIsNotNone(trace.breach)
        self.assertGreater(trace.crossing.tick - trace.sign, WALK_TICKS)
        self.assertGreater(trace.breach - trace.sign, WALK_TICKS)
        self.assertIn((16, 1.), boundary_bins(condition))
        held = run_trial(16, 1., 11, "backburn", 3600, condition)
        self.assertIsNone(held.sign)
        self.assertIsNone(held.crossing)
        self.assertIsNone(held.breach)

    def test_short_embers_can_light_fuel_but_do_not_jump_the_strip(self):
        trace = run_trial(24, 1., 11, "backburn", 3600, reach=SHORT_REACH)
        self.assertIsNotNone(trace.spot)
        self.assertIsNone(trace.crossing)

    def test_passive_recording_preserves_the_proof_reading(self):
        for wind, dry, approach in [(6, 1., "none"), (17, 1., "backburn"), (24, .8, "water")]:
            with self.subTest(wind=wind, dry=dry, approach=approach):
                expected = defence_trial(KernelFire(), wind, dry, 37, approach)
                trace = run_trial(wind, dry, 37, approach, 48000, unrestricted=True)
                self.assertEqual(trace.breach_check, expected)

    def test_prebuilt_wide_break_holds_until_long_spotting_crosses(self):
        for seed in (11, 37, 71):
            with self.subTest(seed=seed):
                condition = CONDITIONS["combined"]
                hot = run_trial(17, 1., seed, "none", 3600, condition, wide_break=True)
                self.assertIsNotNone(hot.landing)
                self.assertEqual(hot.landing.tick, hot.breach)
                cold = run_trial(16, 1., seed, "none", 3600, condition, wide_break=True)
                self.assertIsNone(cold.breach)
                short = run_trial(24, 1., seed, "none", 3600, reach=SHORT_REACH, wide_break=True)
                self.assertIsNone(short.breach)
