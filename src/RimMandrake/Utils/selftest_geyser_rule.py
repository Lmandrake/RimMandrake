#!/usr/bin/env python3
"""Offline tests of geyser_rule.py: each promise of its docstring on a small tree, then the real tree against the real page."""
import contextlib
import io
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geyser_rule  # noqa: E402

PAGE = """# Vents

| biome | steam geysers | sulfur | magma | springs | green gas | ancient | why |
|---|---|---|---|---|---|---|---|
| Dry `RM_Dry` | never R | never R | never R | never R | never R | ruin R | no water |
| Wet `RM_Wet` | rare P | never P | never R | rare P | never R | ruin R | a river |
| Fire `RM_Fire` `RM_FireFloor` | yes R | rare P | yes R | rare P | never R | ruin R | a volcano |
"""
GOOD = """<Defs>
  <BiomeDef><defName>RM_Dry</defName><geyserCountFactor>0</geyserCountFactor></BiomeDef>
  <BiomeDef><defName>RM_Wet</defName><geyserCountFactor>0.3</geyserCountFactor>
    <preventGenSteps><li>SteamGeysers</li></preventGenSteps></BiomeDef>
  <BiomeDef Name="Hot" Abstract="True"><geyserCountFactor>1</geyserCountFactor></BiomeDef>
  <BiomeDef ParentName="Hot"><defName>RM_Fire</defName><extraGenSteps><li>GeothermalVents</li></extraGenSteps></BiomeDef>
</Defs>
"""


class GeyserRule(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.page = os.path.join(folder.name, "page.md")
        self.tree = os.path.join(folder.name, "mod")
        os.makedirs(self.tree)

    def run_check(self, defs=GOOD, page=PAGE):
        with open(self.page, "w", encoding="utf-8") as f:
            f.write(page)
        with open(os.path.join(self.tree, "biomes.xml"), "w", encoding="utf-8") as f:
            f.write(defs)
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            rc = geyser_rule.main(["check", self.tree, "--page", self.page])
        return rc, said.getvalue()

    def swap(self, old, new):
        self.assertIn(old, GOOD)
        return self.run_check(GOOD.replace(old, new, 1))

    def test_a_tree_that_follows_the_page_is_green(self):
        rc, said = self.run_check()
        self.assertEqual((rc, said.count("RED")), (0, 0), said)
        self.assertIn("3 biomes", said)

    def test_a_biome_that_states_no_rule_is_red(self):
        rc, said = self.swap("<geyserCountFactor>0</geyserCountFactor>", "")
        self.assertEqual(rc, 1)
        self.assertIn("RM_Dry (biomes.xml): states no geyser rule", said)

    def test_a_dry_biome_with_geysers_is_red(self):
        rc, said = self.swap("<geyserCountFactor>0<", "<geyserCountFactor>1<")
        self.assertEqual(rc, 1)
        self.assertIn("forbids steam geysers", said)

    def test_a_rare_biome_that_keeps_the_even_scatter_is_red(self):
        rc, said = self.swap("<li>SteamGeysers</li>", "<li>RockChunks</li>")
        self.assertEqual(rc, 1)
        self.assertIn("scatters them evenly", said)

    def test_a_volcano_at_zero_is_red(self):
        rc, said = self.swap("<geyserCountFactor>1<", "<geyserCountFactor>0<")
        self.assertEqual(rc, 1)
        self.assertIn("RM_Fire", said)

    def test_a_forbidden_sulfur_step_is_red(self):
        rc, said = self.swap("0</geyserCountFactor>", "0</geyserCountFactor><extraGenSteps><li>GeothermalVents</li></extraGenSteps>")
        self.assertEqual(rc, 1)
        self.assertIn("forbids sulfur spouts", said)

    def test_a_biome_with_no_row_is_red(self):
        rc, said = self.swap("RM_Dry", "RM_New")
        self.assertEqual(rc, 1)
        self.assertIn("no row", said)

    def test_what_cannot_be_read_is_never_green(self):
        self.assertEqual(self.run_check(page="# Vents\n")[0], 2)
        self.assertEqual(self.run_check(page=PAGE.replace("never R", "perhaps", 1))[0], 2)
        self.assertEqual(self.run_check(page=PAGE + "| Again `RM_Dry` | never R | never R | never R | never R | never R | ruin R | x |\n")[0], 2)
        self.assertEqual(self.run_check(defs="<Defs><ThingDef /></Defs>")[0], 2)
        self.assertEqual(self.run_check(defs=GOOD + "<")[0], 2)

    def test_every_biome_of_this_repo_follows_the_page(self):
        reds, count = geyser_rule.check(os.path.join(geyser_rule.REPO, "src"),
                                        geyser_rule.read_page(os.path.join(geyser_rule.REPO, geyser_rule.PAGE)))
        self.assertGreater(count, 0)
        self.assertEqual(reds, [], "\n".join(reds))


if __name__ == "__main__":
    unittest.main()
