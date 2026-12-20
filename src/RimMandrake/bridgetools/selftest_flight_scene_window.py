#!/usr/bin/env python3
"""Replay the recorded ArchBig flight windows through the scene's judge."""

import gzip
import json
from pathlib import Path
import unittest

from scene_flight_takeoff_and_flap import flight_frames


FIXTURES = Path(__file__).with_name("fixtures")
# The 2026-11-28 redraw changed the same kind from 8 frames at 4 ticks to 12 at 3.
PREFIX = "Things/Pawn/Animal/RM_Skinflap/RM_Skinflap_Flying_"
EARLIER_KIND = {"prefix": PREFIX, "frames": 8, "tpf": 4}
REDRAWN_KIND = {"prefix": PREFIX, "frames": 12, "tpf": 3}


def load(day):
    with gzip.open(FIXTURES / f"flight_scene_2026-11-{day}.jsonl.gz", "rt", encoding="utf-8") as trace:
        return [json.loads(line) for line in trace]


class FlightSceneWindow(unittest.TestCase):
    def test_limit_refused_before_scene_open(self):
        import sys
        from unittest.mock import Mock, patch
        import scene_flight_takeoff_and_flap as scene_cli

        scene = Mock()
        scene.open.side_effect = AssertionError("opened a scene outside the tick budget")
        with patch.dict(sys.modules, {"scene": scene}), patch.object(flight_frames, "kind_of", return_value=REDRAWN_KIND):
            for limit in ("0", "2501"):
                with self.subTest(limit=limit):
                    self.assertEqual(scene_cli.main(["test", "RM_Skinflap", "--limit", limit]), 4)

    def test_replay_preserves_complete_and_early_flights(self):
        pawn = "RM_Skinflap24292"
        result = flight_frames.judge_trace(load(27), {pawn: EARLIER_KIND})
        bird = result["birds"][pawn]
        self.assertEqual(
            [(f["from"], f["to"], f["judged"]) for f in bird["flights"]],
            [(20882, 21250, "started before the window"), (22034, 22855, "yes")],
        )
        self.assertEqual(result["outcome"], "MOD FAILURE")
        self.assertTrue(any(f["code"] == "FRAME" and f["tick"] > 22035 for f in bird["faults"]))

    def test_replay_accepts_a_complete_flight_with_animation_start_gaps(self):
        pawn = "RM_Skinflap24288"
        result = flight_frames.judge_trace(load(28), {pawn: REDRAWN_KIND})
        bird = result["birds"][pawn]
        self.assertEqual(
            [(f["from"], f["to"], f["judged"]) for f in bird["flights"]],
            [(19808, 20629, "yes"), (21158, None, "in the air at the limit")],
        )
        self.assertEqual((result["outcome"], bird["verdict"]), ("SUCCESS", "PASS"), bird["faults"][:3])

    def test_replay_rejects_a_frame_missing_after_animation_start(self):
        pawn = "RM_Skinflap24288"
        rows = load(28)
        tick = 19809
        for field in ("graphic", "texpath"):
            name = flight_frames.track_name(pawn, field)
            sample = next(r for r in rows if r["tick"] == tick and r.get("name") == name)
            self.assertTrue(sample["v"])
            sample["v"] = ""
        result = flight_frames.judge_trace(rows, {pawn: REDRAWN_KIND})
        bird = result["birds"][pawn]
        self.assertEqual((result["outcome"], bird["verdict"]), ("MOD FAILURE", "FAIL"))
        self.assertEqual({f["code"] for f in bird["faults"] if f["tick"] == tick}, {"FRAME", "TEXPATH"})


if __name__ == "__main__":
    unittest.main()
