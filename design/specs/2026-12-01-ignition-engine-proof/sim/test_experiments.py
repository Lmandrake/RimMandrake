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
