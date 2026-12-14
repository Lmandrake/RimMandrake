#!/usr/bin/env python3
"""Check the 0.3.0 second look's staging without a live game."""
from pathlib import Path
import unittest
from unittest.mock import MagicMock, patch

import station_048_rejoin as station
from walk_stage import grid_key, load_config


class SecondLook(unittest.TestCase):
    def test_station_build_can_keep_the_clock_still(self):
        bridge = MagicMock()
        ends = {station.A: {"id": 11}, station.C: {"id": 13}}
        all_masts = {**ends, station.B: {"id": 12}}
        cut_ends = [dict(x=x, z=z, **mast) for (x, z), mast in ends.items()]
        bridge.ap.return_value = {"anchors": cut_ends}
        with patch.object(station, "anchors", side_effect=[ends, all_masts]):
            ids, _ = station.stage(bridge, advance=False)
        self.assertEqual(ids, {"A": 11, "B": 12, "C": 13})
        bridge.ticks.assert_not_called()
        operations = [c.args[0] for c in bridge.ap.call_args_list]
        self.assertEqual([op for op in operations if op.startswith(("link:", "cut:"))],
                         ["link:11,13", "cut:11,13", "link:12,11", "link:12,13"])

    def test_walk_refuses_a_moving_clock_before_building(self):
        bridge = MagicMock()
        bridge.call.side_effect = [
            {"success": True}, {"game": {"save": "base", "programState": "Playing"}},
            {}, {"ticksGame": 200}, {"ticksGame": 201},
        ]
        with patch.object(station.time, "sleep"), patch.object(station, "stage") as stage:
            with self.assertRaisesRegex(RuntimeError, "tick"):
                station.stage_paused_walk(bridge, "base")
        stage.assert_not_called()

    def test_walk_builds_without_advancing_a_stable_clock(self):
        fallen = {"A": [(13, "Cut")], "C": [(11, "Cut")], "halfA": True, "halfC": True}
        staged = ({"A": 11, "B": 12, "C": 13}, {"cut": fallen, "one": fallen})
        masts = {
            station.A: {"links": [{"other": 12, "state": "Up"}]},
            station.B: {"links": [{"other": 11, "state": "Up"}, {"other": 13, "state": "Up"}]},
            station.C: {"links": [{"other": 12, "state": "Up"}]},
        }
        for final_tick in (200, 201):
            with self.subTest(final_tick=final_tick):
                bridge = MagicMock()
                bridge.call.side_effect = [
                    {"success": True}, {"game": {"save": "base", "programState": "Playing"}},
                    {}, {"ticksGame": 200}, {"ticksGame": 200},
                    {"success": True}, {"pawns": []}, {}, {}, {}, {"ticksGame": final_tick},
                ]
                with (
                    patch.object(station.time, "sleep"),
                    patch.object(station, "signs"),
                    patch.object(station, "anchors", return_value=masts),
                    patch.object(station, "stage", return_value=staged) as stage,
                ):
                    if final_tick == 200:
                        station.stage_paused_walk(bridge, "base")
                    else:
                        with self.assertRaisesRegex(RuntimeError, "clock moved from tick 200"):
                            station.stage_paused_walk(bridge, "base")
                stage.assert_called_once_with(bridge, advance=False)

    def test_walk_config_selects_two_stations_and_no_tick_steps(self):
        path = Path(__file__).resolve().parents[4] / "design/concepts/GimmeSomeSlack/version/walk_second_look_030.json"
        config = load_config("GimmeSomeSlack", path)
        canonical = load_config("GimmeSomeSlack")
        rows = grid_key([("GimmeSomeSlack", config)])
        self.assertEqual([row["n"] for row in rows], [47, 48])
        # The canonical walk is regrouped each version: a station keeps its recipe (name, size), not its number or place.
        recipes = [(row["name"], row["rect"][2:]) for row in grid_key([("GimmeSomeSlack", canonical)])]
        for row in rows:
            self.assertIn((row["name"].removeprefix(f'{row["n"]}_'), row["rect"][2:]), recipes)
        self.assertEqual(config["rebuild"]["steps"], [{
            "run": "src/RimMandrake/GimmeSomeSlack/review/station_048_rejoin.py",
            "args": ["{out}", "--paused-walk", config["save"]],
            "loads": [config["save"]],
        }])


if __name__ == "__main__":
    unittest.main()
