"""Offline regressions for missing lamps and incomplete battery rows in the December 14 walk."""
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import Mock, patch

import walk_faults_20261214 as walk


class WalkFixtures(unittest.TestCase):
    def setUp(self):
        self.plan = walk.Plan(20, 20, 1)
        cells = list(self.plan.lamp_bays.values())
        for pair in self.plan.drop_lamps.values():
            cells.extend(pair)
        self.lamps = [dict(id=str(cell), x=cell[0], z=cell[1]) for cell in cells]
        self.off = set()
        self.batteries = [dict(id="control", x=27, z=41, rot=0)]
        self.bridge = Mock()
        self.bridge.call.side_effect = self.call

    def call(self, tool, **args):
        if tool == "jawa/list_things":
            things = self.lamps if args["defName"] == "StandingLamp" else self.batteries
            if "rect" in args:
                x, z, width, height = map(int, args["rect"].split(","))
                things = [t for t in things if x <= t["x"] < x + width and z <= t["z"] < z + height]
            return {"things": things}
        if tool == "jawa/power_net":
            return {"powerOnBefore": args["thing"] not in self.off}
        if tool == "jawa/static_call":
            if args["method"] == "Census":
                return {"result": "StandingLamp/Scrapper standing=True"}
            if args["method"] == "ScrapperArt":
                return {"result": '{"dropDz": -0.2}'}
            return {"result": "vanilla" if args["args"] == "control" else "styled"}
        if tool == "jawa/build_batch" and args["ops"].count("Battery:") == 4:
            for op in args["ops"].split(";"):
                x, z, rot = map(int, op.split(":")[1].split(","))
                self.batteries.append(dict(id=op, x=x, z=z, rot=rot))
        return {}

    def run_walk(self, *options):
        with tempfile.TemporaryDirectory() as out, redirect_stdout(io.StringIO()), \
                patch.object(walk.VA, "A", return_value=self.bridge), patch.object(walk.V, "frame_fit"), \
                patch.object(walk.time, "sleep"), patch.object(walk, "shot") as capture, \
                patch.object(walk, "rows", []):
            status = walk.main([out, *options])
            self.verdicts = {name: verdict for name, verdict, detail in walk.rows}
            self.captures = capture.call_count
            return status

    def test_missing_lamp(self):
        missing = self.plan.lamp_bays["Industrial", "west"]
        self.lamps = [t for t in self.lamps if t["id"] != str(missing)]
        self.assertEqual(self.run_walk(), 2)
        self.assertEqual(self.verdicts["lamps_lit"], "COULD NOT LOOK")
        self.assertEqual(self.captures, 0)

    def test_unpowered_drop_on_reuse(self):
        self.run_walk()
        self.off.add(str(self.plan.drop_lamps["Modern"][1]))
        self.assertEqual(self.run_walk("--no-stage"), 2)
        self.assertEqual(self.verdicts.get("lamps_lit"), "COULD NOT LOOK")
        self.assertEqual(self.captures, 0)

    def test_south_footprint_clears_conduit(self):
        self.assertEqual(self.run_walk(), 0)
        south = [t["z"] for t in self.batteries if t["rot"] == 2]
        self.assertEqual(south, [z + 2 for z in self.plan.bat_rows.values()])
        self.assertGreater(self.captures, 0)

    def test_missing_facing_in_one_look(self):
        for rot in (2, 3):
            with self.subTest(rot=rot):
                self.batteries = self.batteries[:1]
                self.run_walk()
                self.batteries = [t for t in self.batteries
                                  if t["rot"] != rot or t["z"] > self.plan.bat_rows["Scrapper"] + 2]
                self.assertEqual(self.run_walk("--no-stage"), 2)
                self.assertEqual(self.verdicts["battery_looks_draw_their_window"], "COULD NOT LOOK")


if __name__ == "__main__":
    unittest.main()
