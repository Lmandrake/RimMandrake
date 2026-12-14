#!/usr/bin/env python3
"""SITE regression: a drafted bystander must not remain inside an ambient emitter's reach.

The original run downed Nora before the Refuel actor existed. This model exercises the
staging gap; it does not claim to identify the original attacker. Emitter reach comes
from the Rot's shipped XML. Fuel controls still run the real patches chain.
"""
import contextlib
import io
import unittest
from types import SimpleNamespace

from selftest_leaningscrub import V, Fake, TestContext
from rimdrive.fake import FakeWorld, pawn_row, hediff


class SporeWorld(FakeWorld):
    def __init__(self, source_x=108, gas=True, *, source_z=100):
        super().__init__(pawns=[pawn_row("Nora", x=100, z=100)])
        self.ground = [{"category": "Plant", "x": source_x, "z": source_z, "emitter": True}]
        if gas:
            self.ground.append({"category": "Gas", "x": 100, "z": 100})

    def _t_jawa_destroy_batch(self, rects="", categories="Plant", **_):
        rects = [list(map(int, r.split(","))) for r in rects.split(";") if r]
        self.ground = [g for g in self.ground if not (
            g["category"] in categories.split(",") and any(
                x <= g["x"] < x + w and z <= g["z"] < z + h for x, z, w, h in rects))]
        return {"success": True}

    def burn_down(self):
        # An emitter at its maximum reach replenishes a damaging gas Thing. A pre-existing
        # gas Thing can hurt even after its source is removed. Neither is a fuel-test actor.
        exposed = any(g["category"] == "Gas" or (g.get("emitter") and
                      (g["x"] - 100) ** 2 + (g["z"] - 100) ** 2 <= 8 ** 2) for g in self.ground)
        if exposed:
            self.pawns["Nora"]["health"]["hediffs"].extend(hediff("Scratch", "Arm") for _ in range(44))
            self.pawns["Nora"]["downed"] = True
        return self.pawns["Nora"]["downed"]


def settle(world):
    t = SimpleNamespace(session=world, upstream_failed=False, _record=lambda *a: None)
    with contextlib.redirect_stderr(io.StringIO()):
        V._settle_bystanders(t)


class BystanderSpores(unittest.TestCase):
    def test_setup_removes_emitters_across_their_reach(self):
        sources = ((92, 100), (95, 100), (103, 100), (105, 100), (108, 100),
                   (100, 92), (100, 108))
        for x, z in sources:
            with self.subTest(source_x=x, source_z=z):
                world = SporeWorld(x, gas=False, source_z=z)
                settle(world)
                self.assertFalse(world.burn_down(), "ambient source left in reach of drafted Nora")
                self.assertEqual([], world.pawns["Nora"]["health"]["hediffs"])

    def test_setup_removes_existing_gas(self):
        world = SporeWorld(source_x=120)
        settle(world)
        self.assertFalse(world.burn_down(), "gas left on Nora after source cleanup")
        self.assertTrue(world.ground, "distant scenery does not need clearing")

    def test_old_setup_reproduces_downed_bystander(self):
        world = SporeWorld(gas=False)
        V.H.settle_bystanders(world, clear_ground=2, ground_categories="Plant,Filth")
        self.assertTrue(world.burn_down())
        self.assertEqual(44, len(world.pawns["Nora"]["health"]["hediffs"]))

    def test_new_exposure_after_setup_remains_visible(self):
        world = SporeWorld()
        settle(world)
        world.ground.append({"category": "Gas", "x": 100, "z": 100})
        self.assertTrue(world.burn_down())
        self.assertTrue(world.pawns["Nora"]["health"]["hediffs"])

    def test_fuel_filter_still_decides_healthy_and_broken_arms(self):
        for broken, want in (((), "PASS"), (("fuel_unpatched",), "FAIL")):
            with self.subTest(broken=broken), contextlib.redirect_stderr(io.StringIO()):
                game = Fake(broken)
                game.gale_last = -10 ** 9  # this targeted chain starts before any Gale refresh
                t = TestContext(game, anchor=(100, 100))
                V.patches_chain(t)
                row = next(c for c in t.components if c.name == "dead_venomvine_fuels_fire")
                self.assertEqual(want, row.verdict, row.detail)


if __name__ == "__main__":
    unittest.main()
