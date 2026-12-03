#!/usr/bin/env python3
"""Exercise the scheduled idle stop with real driver locks and fake Windows processes."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
from subprocess import CompletedProcess
import tempfile
import unittest
from unittest.mock import patch

import game_instance as GI
import game_watch_tick as T
import game_lock as locks
import host_guard

NOW = 1796275200
GRACE = T.IDLE_STOP_S
SMALL = {"pid": 74, "start": NOW - 20_000, "instance": "b"}


@contextmanager
def machine():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        processes = [dict(SMALL)]
        signal_pids = []
        switches = {}

        def taskkill(argv, **kwargs):
            assert argv == ["taskkill.exe", "/PID", str(SMALL["pid"])], argv
            assert locks.mine("b")[0] == 0, "the stop must hold ArchSmall's driver lock"
            signal_pids.append(int(argv[-1]))
            processes.clear()
            return CompletedProcess(argv, 0, "sent close", "")

        with patch.dict(os.environ, {
            "RM_HOST": "archmagi",
            "RM_GAME_INSTANCE": "a",
            "RM_GAME_WATCH_DIR": str(root / "reading"),
            "RM_GAME_INSTANCES": "b",
            "RM_INSTANCES_ROOT": str(root / "instances"),
        }), patch.object(GI, "games", side_effect=lambda: list(processes)), \
             patch.object(GI, "_exe", side_effect=lambda exe: exe), \
             patch.object(GI, "_run", side_effect=taskkill), \
             patch.object(locks, "pipe_hold", side_effect=lambda game: switches.get(game, (None, None))), \
             patch.object(T, "off", side_effect=lambda: switches.get("family")):
            yield processes, signal_pids, switches


def tick(now, **kwargs):
    rc, got = T.tick(now, **kwargs)
    assert rc == 0, got
    return got["games"]["ArchSmall"]


def claim(seat="BENCH"):
    got = locks.claim("b", "test drive of ArchSmall", seat=seat, identity=host_guard.self_identity())
    assert got["ok"], got


class FreeGameStopped(unittest.TestCase):
    def test_an_inherited_driver_lock_stays_outside_the_test(self):
        with tempfile.TemporaryDirectory() as directory:
            inherited = Path(directory) / "driver.json"
            with patch.dict(os.environ, RM_GAME_INSTANCE="b", RIMFLOW_DRIVER_LOCK=str(inherited)), machine():
                tick(NOW)
                self.assertEqual(tick(NOW + GRACE).get("stop"), "stopped")
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_a_free_game_is_stopped_after_the_grace(self):
        with machine() as (processes, stopped, _):
            # The old process has no heartbeat. Its age alone tells us nothing about when it became free.
            tick(NOW)
            tick(NOW + GRACE - 1)
            self.assertEqual(stopped, [])
            self.assertEqual(tick(NOW + GRACE).get("stop"), "stopped")
            self.assertEqual(stopped, [SMALL["pid"]])
            self.assertEqual(processes, [])
            self.assertEqual(locks.query("b")["state"], "FREE")
            receipt = json.loads((T.state_dir() / "stops.jsonl").read_text())
            self.assertEqual((receipt["game"], receipt["state"], receipt["outcome"]), ("ArchSmall", "idle", "stopped"))
            claim()
            self.assertEqual(tick(NOW + GRACE + 1)["state"], "process_gone")

    def test_claim_released_between_ticks_restarts_the_grace(self):
        with machine() as (_, stopped, _):
            tick(NOW)
            claim()
            self.assertTrue(locks.release("b")["ok"])
            tick(NOW + GRACE)
            self.assertEqual(stopped, [])
            self.assertEqual(tick(NOW + 2 * GRACE).get("stop"), "stopped")

    def test_idle_stop_holds_the_driver_lock(self):
        with machine() as (_, stopped, _):
            tick(NOW)
            acquire = host_guard.acquire

            def intervening_claim(*args, **kwargs):
                with patch.object(host_guard, "acquire", acquire):
                    claim()
                self.assertTrue(locks.release("b")["ok"])
                return acquire(*args, **kwargs)

            with patch.object(host_guard, "acquire", side_effect=intervening_claim) as attempted:
                tick(NOW + GRACE)
            attempted.assert_called_once()
            self.assertEqual(stopped, [])
            self.assertEqual(locks.query("b")["state"], "FREE")

    def test_process_replaced_after_idle_read_is_not_signalled(self):
        with machine() as (processes, stopped, _):
            tick(NOW)
            acquire = host_guard.acquire

            def replace_process(*args, **kwargs):
                processes[0]["start"] += 1
                return acquire(*args, **kwargs)

            with patch.object(host_guard, "acquire", side_effect=replace_process):
                self.assertEqual(tick(NOW + GRACE).get("stop"), "refused")
            self.assertEqual(stopped, [])
            self.assertEqual(locks.query("b")["state"], "FREE")

    def test_held_and_unreadable_controls_do_not_stop(self):
        for hold in ("driver", "owner", "game", "unreadable", "family"):
            with self.subTest(hold=hold), machine() as (_, stopped, switches):
                tick(NOW)
                if hold in ("driver", "owner"):
                    claim("OWNER" if hold == "owner" else "BENCH")
                elif hold == "family":
                    switches["family"] = "family:game_watch OFF"
                elif hold == "game":
                    switches["b"] = ("game:ArchSmall OFF", None)
                else:
                    switches["b"] = (None, "unreadable pipe switches")
                tick(NOW + GRACE)
                self.assertEqual(stopped, [])

    def test_dry_and_process_replacement_do_not_stop(self):
        with machine() as (processes, stopped, _):
            tick(NOW)
            tick(NOW + GRACE, dry=True)
            self.assertEqual(stopped, [])
            processes[0]["start"] = NOW + GRACE  # Windows reused the PID.
            tick(NOW + GRACE)
            self.assertEqual(stopped, [])
            self.assertEqual(tick(NOW + 2 * GRACE).get("stop"), "stopped")


if __name__ == "__main__":
    unittest.main()
