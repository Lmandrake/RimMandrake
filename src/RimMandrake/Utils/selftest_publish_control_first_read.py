#!/usr/bin/env python3
"""Run the publish load gate in six threads against a fresh temporary control store."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import sys
import tempfile
from threading import Barrier, Event
from unittest.mock import patch

import treecheck_slots

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "rimflow"))
import control_settings  # noqa: E402

C = control_settings.C
READERS = 6
# budget: danger=a reader stuck before the rendezvous holds the regression; evidence=hang guard; longest=2.3s (2026-12-03 offline run)
WAIT_S = 30


def t_parallel_first_reads_see_seeded_control():
    seeding = Event()
    seeded = Event()
    read_before_seed = Event()
    followers_ready = Barrier(READERS)
    follower_finished = Event()
    seed = control_settings.seed_fixture_store
    stored = control_settings._stored

    def seed_fixture_store(*args, **kwargs):
        seeding.set()
        followers_ready.wait(WAIT_S)
        # Hold the schema-only store open for the other readers. Without the fix, they can finish in this window.
        follower_finished.wait(1)
        result = seed(*args, **kwargs)
        seeded.set()
        return result

    def observe_stored(declaration, conn):
        if not seeded.is_set():
            read_before_seed.set()
        return stored(declaration, conn)

    def load_cap():
        # A load above the fixture alarm line exercises the settings read without probing the host.
        reading = {"load1": 1000, "load5": 1000, "load15": 1000, "cores": 1}
        try:
            return treecheck_slots.load_cap(read=lambda: reading)
        except (C.Unreadable, C.Refused) as exc:
            return None, str(exc)

    def follow():
        followers_ready.wait(WAIT_S)
        try:
            return load_cap()
        finally:
            follower_finished.set()

    with tempfile.TemporaryDirectory(prefix="publish-control-") as sandbox, patch.dict(os.environ), \
            patch.object(tempfile, "tempdir", sandbox), patch.object(treecheck_slots, "_LANE_CFG", []), \
            patch.object(control_settings, "seed_fixture_store", seed_fixture_store), \
            patch.object(control_settings, "_stored", observe_stored):
        for key in ("RM_CONTROL_DB", "RM_CONTROL_UNSEEDED", "RM_CONTROL_SNAPSHOT", treecheck_slots.LOAD_GATE_ENV):
            os.environ.pop(key, None)
        os.environ["RM_DISPATCHER_STATE"] = str(Path(sandbox) / "dispatcher.json")
        with ThreadPoolExecutor(max_workers=READERS) as pool:
            first = pool.submit(load_cap)
            assert seeding.wait(WAIT_S), "first reader never reached fixture seeding"
            readers = [first] + [pool.submit(follow) for _ in range(READERS - 1)]
            readings = [reader.result(timeout=WAIT_S) for reader in readers]
        assert not read_before_seed.is_set(), "a publish reader queried settings before fixture seeding committed"
        assert all(cap == 1 for cap, _ in readings), readings
        assert control_settings.setting("ticket_lane.alarm_load_per_core") is not None


def main():
    t_parallel_first_reads_see_seeded_control()
    print(f"PASS: all {READERS} concurrent publish readers saw the seeded control store")


if __name__ == "__main__":
    main()
