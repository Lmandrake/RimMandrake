import unittest

from kernel import KernelFire


class ExperimentTests(unittest.TestCase):
    def test_crew_budget_is_local_and_refills(self):
        from experiments import WaterCrew
        crew = WaterCrew(line=88, ready=420, refill=180)
        self.assertFalse(crew.intercept(410, (88, 120)))
        self.assertTrue(crew.intercept(420, (88, 120)))
        self.assertTrue(crew.intercept(420, (89, 121)))
        self.assertFalse(crew.intercept(430, (88, 119)))
        self.assertTrue(crew.intercept(430, (88, 123)))
        self.assertTrue(crew.intercept(600, (89, 120)))
        self.assertFalse(crew.intercept(600, (90, 120)))

    def test_regimes_and_pressure_distinguish_calm_from_fast_dry(self):
        from experiments import defence_trial, regime, speed_trial
        from vanilla import VanillaFire
        calm = speed_trial(KernelFire(), 0, 0, 1)
        fast = speed_trial(KernelFire(), 24, 1, 1)
        self.assertEqual(regime(calm), "dies")
        self.assertEqual(regime(fast), "outruns")
        self.assertEqual(defence_trial(VanillaFire(), 0, 0, 1, "none"), None)
        self.assertIsNotNone(defence_trial(KernelFire(), 24, 1, 1, "none"))

    def test_backburn_can_hold_after_the_wet_strip_drains(self):
        from experiments import defence_trial
        self.assertIsNotNone(defence_trial(KernelFire(), 6, 1, 11, "wet_only", spotting=False))
        self.assertIsNone(defence_trial(KernelFire(), 6, 1, 11, "backburn", spotting=False))

    def test_a_live_edge_heats_fuel_when_a_wet_line_drains(self):
        from model import Fuel, Simulation, WetLine, World
        from scenarios import steady
        world = World(default=Fuel.BARE)
        world.fill(60, 90, 66, 91, Fuel.DRY)
        sim = Simulation(world, KernelFire(), wind=steady(6))
        damp = WetLine(sim, 63, 90, 64, 91)
        sim.light((62, 90))
        sim.advance(600)
        self.assertNotIn((63, 90), sim.ignited)
        damp.drain(sim)
        sim.advance(1200)
        self.assertIn((63, 90), sim.ignited)

    def test_both_engines_offer_the_same_long_ember_ticks(self):
        from unittest.mock import patch
        from model import Fuel, Simulation, World
        from scenarios import steady
        from vanilla import VanillaFire
        traces = []
        for engine in (VanillaFire(), KernelFire()):
            world = World(default=Fuel.BARE)
            world.set((100, 100), Fuel.DRY)
            sim = Simulation(world, engine, wind=steady(20), spotting=True)
            sim.light((100, 100))
            ticks = []
            with patch.object(VanillaFire, "wind_ember",
                              side_effect=lambda sim, cell, wind, work, born=None: ticks.append(born)):
                sim.advance(600)
            self.assertEqual(len(ticks), 4)
            traces.append(ticks)
        self.assertEqual(traces[0], traces[1])
