#!/usr/bin/env python3
"""Offline replays of visitor and reload readings through Graffiti's registered scene chains."""
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

utils = Path(__file__).resolve().parents[1] / "Utils"
sys.path[:0] = [str(utils), str(utils / "modcheck")]
import validation  # noqa: E402
import suite  # noqa: E402


class SceneReadings(unittest.TestCase):
    def run_to(self, chain, row, **helpers):
        fn = dict(validation.suite.chains)[chain]
        scene = sys.modules[fn.__wrapped__.__module__]
        context = suite.TestContext(None, anchor=(100, 100))
        context.stop_after = {row}
        context.wait_ticks = Mock()
        context.bridge_call = Mock(side_effect=lambda tool, **kw: {"success": True, "ticksGameAfter": kw["ticks"]}
                                   if tool == "jawa/time_set_ticks" else
                                   {"fired": True, "pawns": [{"id": "p", "faction": "Trader"}]})
        self.last_context = context
        with patch.multiple(scene, _site_start=Mock(), _prep_site=Mock(), _wall_run=Mock(),
                            _hold_free_painters=Mock(), _recruit=Mock(), _no_cleaning=Mock(),
                            _order_mark=Mock(), **helpers), self.assertRaises(suite.StopAfter):
            fn(context)
        for earlier in context.components[:-1]:
            self.assertEqual(earlier.verdict, "PASS", earlier.detail)
        return context.components[-1]

    def test_sooner_flip_stays_before_the_original_deadline_without_running_ticks(self):
        staged = False

        def held(*args, **kwargs):
            nonlocal staged
            staged = True
            return "A", {"m1": {"x": 100, "z": 100}, "m2": {"x": 101, "z": 100}}, {}

        def static(t, typ, method, args):
            return ("OTHER faction B" if method == "Other" else "READ standing 2", 1000)

        mode = "Larger"
        scheduled = False

        def settings(t, args):
            nonlocal mode
            if args:
                mode = args.split(";")[1].capitalize()
            return {"on": "True", "mode": mode, "push": "1.5"}

        def refresh(t):
            nonlocal scheduled
            scheduled = staged and mode == "Sooner"
            return {"letters": str(int(staged)), "letter": "Marked by A"}

        def read(t, faction):
            return {"standing": "2", "factor": "1.5", "pressured": str(faction == "A"),
                    "returnIn": "600000" if scheduled and faction == "A" else "-"}

        row = self.run_to("scene_pressure_points_read", "sooner_flip_mid_claim_returns_after_the_delay",
                          _need_pressure=Mock(), _pset=settings, _held_exit=held, _static=static,
                          _prefresh=refresh, _pread=read,
                          _ppoints=lambda t, f: (1500 if f == "A" else 1000, 1000))
        self.assertEqual(row.verdict, "PASS", row.detail)
        jumps = [c.kwargs for c in self.last_context.bridge_call.call_args_list if c.args == ("jawa/time_set_ticks",)]
        self.assertEqual(len(jumps), 2, "age and restore the paused clock")
        self.assertEqual(jumps[0]["ticks"] - 1000, 300000, "stay halfway to the original raid deadline")
        self.assertEqual(mode, "Larger")
        self.assertFalse(scheduled)
        self.assertTrue(jumps[0]["timeException"])
        self.assertEqual(jumps[1]["ticks"], 1000)
        self.last_context.wait_ticks.assert_not_called()

    def test_visit_requires_a_real_loss_even_when_the_game_scales_the_charge(self):
        for moved, expected in ((0, "FAIL"), (-6, "PASS")):
            with self.subTest(moved=moved):
                def factions(t):
                    return {"Trader": dict(name="Trader", defName="Trade", goodwill=30 + (moved if visited else 0)),
                            "Other": dict(name="Other", defName="Other", goodwill=20)}

                def story(t, lines):
                    nonlocal visited
                    if not lines:
                        lines.extend(["P painted FactionInsult@ insulting Trader", "P painted FactionInsult@ insulting Other"])
                    elif not visited:
                        visited = True
                        lines.append(f"P of Trader reads FactionInsult@(97, 0, 100): goodwill -12 (moved {moved})")

                visited = False
                row = self.run_to("scene_visitors", "one_goodwill_change_per_visit_within_cap",
                                  _factions=factions, _story=story)
                self.assertEqual(row.verdict, expected, row.detail)

    def test_reload_requires_the_record_before_refresh_can_recreate_it(self):
        for load_state, expected in (("missing", "FAIL"), ("rebuilt", "FAIL"), ("kept", "PASS")):
            with self.subTest(load_state=load_state):
                def reload_save(t, name):
                    nonlocal present, letters
                    letters = 0
                    present = load_state == "kept"
                    if load_state == "rebuilt":
                        refresh(t)  # a periodic refresh ran before the first bridge read

                def refresh(t):
                    nonlocal present, letters
                    if not present:
                        letters += 1
                        present = True
                    return {"letters": str(letters)}

                def read(t, faction):
                    return {"pressured": str(present), "standing": "1"}

                letters = 0
                present = False
                row = self.run_to("scene_marks_survive_reload", "marks_and_record_equal_after_reload",
                                  _need_pressure=Mock(), _held_exit=Mock(return_value=("A", {}, {})),
                                  _mark_rows=Mock(return_value={(100, 79): {"by": "GrfKeep"}, (101, 100): {"by": "A"}}),
                                  _reload=reload_save, _prefresh=refresh, _pread=read)
                self.assertEqual(row.verdict, expected, row.detail)


if __name__ == "__main__":
    unittest.main()
