#!/usr/bin/env python3
"""The tank-port scene must reject a misplaced or missing drawn fitting."""
import ast
from pathlib import Path
import unittest

SCENE = Path(__file__).with_name("northstar") / "scene_tank_port_first_hose.py"


class Value:
    def __init__(self, value):
        self.value = value

    def __gt__(self, other):
        return self.value > other

    def __eq__(self, other):
        return self.value == other

    def in_(self, low, high):
        return low <= self.value <= high


class DrawnTankPort(unittest.TestCase):
    def test_spigot_uses_the_drawn_collar(self):
        tree = ast.parse(SCENE.read_text(encoding="utf-8"))
        fn = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "success_for")
        reads = {"unitsSeen": 1, "Moved": 1, "drawnPortHeld": True, "drawnPortX": 13.5}

        class Conditions:
            @staticmethod
            def value(alias, path):
                return Value(reads[path.rsplit(".", 1)[-1]])

        env = dict(c=Conditions, station=lambda i: (2, 3), T=(10, 10), REEL="reel",
                   PORTS={("tank", "look"): (1.5, 0.2)})
        exec(compile(ast.Module(body=[fn], type_ignores=[]), str(SCENE), "exec"), env)
        for case, gap, want in (("on bore", 0.0, True), ("missing", -1.0, False),
                                ("wrong X", 0.2, False), ("wrong Z", 0.3, False)):
            with self.subTest(case=case):
                reads["drawnPortCollarGap"] = gap
                self.assertEqual(all(env["success_for"](0, "tank", "look")), want)


if __name__ == "__main__":
    unittest.main()
