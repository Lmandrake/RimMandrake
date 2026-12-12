#!/usr/bin/env python3
"""Replay read failures with offline Dispatcher fixtures and no actions on live state."""
import builtins
import errno
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import call, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "rimflow"))

import designer_stage
import detached_helper
import dispatcher
import doorbell
import list_dispatch
import maturation_autonomy
import maturation_dispatch
import ops_watch
import restart_reconcile
import role_launch


class RefusedRead:
    """Fail one file operation after any prefix the caller already read."""

    def __init__(self, stream, fail):
        self.stream = stream
        self.fail = fail

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.stream.close()

    def read(self, *args):
        self.fail()
        return self.stream.read(*args)

    def readlines(self):
        self.fail()
        return self.stream.readlines()

    def __iter__(self):
        yield self.stream.readline()
        self.fail()
        yield from self.stream


class ReadRetries(unittest.TestCase):
    def __init__(self, test):
        super().__init__()
        self.test = test

    def runTest(self):
        self.test(self)

    def shortDescription(self):
        return self.test.__name__

    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.sleep = self.enterContext(patch("time.sleep"))
        self.enterContext(patch.object(maturation_dispatch.RV, "sync_dispatch", lambda state: state))

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def inject(self, path, *, stage="open", failures=1, error=errno.ENOMEM):
        original = builtins.open
        attempts = []

        def fail():
            if failures is None or len(attempts) <= failures:
                raise OSError(error, os.strerror(error), path)

        def open_file(name, *args, **kwargs):
            if not isinstance(name, (str, os.PathLike)) or Path(name) != path:
                return original(name, *args, **kwargs)
            attempts.append(name)
            if stage == "open":
                fail()
                return original(name, *args, **kwargs)
            return RefusedRead(original(name, *args, **kwargs), fail)

        return patch("builtins.open", side_effect=open_file), attempts


def t_dispatcher_state_recovers(self):
    state = self.write("state.json", '{"wakes":[{"seat":"BENCH"}]}')
    self.assertEqual(dispatcher.load_state(self.root)["wakes"], [{"seat": "BENCH"}])
    self.sleep.assert_not_called()

    readers = {
        "Dispatcher": lambda: dispatcher.load_state(self.root),
        "Maturation": lambda: maturation_dispatch.read_state(state),
        "Workshop": lambda: list_dispatch._read(state, {}),
        "Operations": lambda: ops_watch.read_json(state),
    }
    for name, read in readers.items():
        for stage in ("open", "read"):
            with self.subTest(reader=name, stage=stage):
                fault, attempts = self.inject(state, stage=stage, failures=2)
                with fault:
                    self.assertEqual(read()["wakes"], [{"seat": "BENCH"}])
                self.assertEqual(len(attempts), 3)


def t_dispatcher_state_recovers_exhaustion_and_other_errors(self):
    state = self.write("state.json", "{")
    for error in (errno.ENOMEM, errno.EACCES, None):
        with self.subTest(error=error):
            self.sleep.reset_mock()
            fault, attempts = self.inject(state, failures=None if error else 0, error=error)
            with fault, self.assertRaises(dispatcher.StateUnreadable):
                dispatcher.load_state(self.root)
            self.assertEqual(len(attempts), 4 if error == errno.ENOMEM else 1)
            self.assertEqual(
                self.sleep.call_args_list,
                [call(0.5), call(1), call(2)] if error == errno.ENOMEM else [],
            )


def t_dispatcher_journal_recovers(self):
    rows = [{"do": "restart_request", "seat": "BENCH"}, {"do": "restart_verified", "seat": "BENCH"}]
    journal = self.write("journal.jsonl", "".join(json.dumps(row) + "\n" for row in rows))
    fault, attempts = self.inject(journal, stage="read")
    with fault:
        self.assertEqual(restart_reconcile.read_journal(self.root), (rows, None))
    self.assertEqual(len(attempts), 2)

    fault, attempts = self.inject(journal)
    with fault:
        self.assertEqual(ops_watch.tail_json_lines(journal), rows)
    self.assertEqual(len(attempts), 2)

    launched = {"do": "launched", "concept": "design/concepts/Fixture",
                "blind": {"role": "Designer", "unit": "rm-role-designer-test"}}
    journal.write_text(json.dumps(launched) + "\n", encoding="utf-8")
    fault, attempts = self.inject(journal, stage="read")
    with fault, patch.object(doorbell, "state_dir", return_value=str(self.root)), patch.object(
            maturation_autonomy.subprocess, "run", return_value=SimpleNamespace(stdout="active")):
        self.assertEqual(maturation_autonomy.designer_unit("Fixture"), launched["blind"]["unit"])
    self.assertEqual(len(attempts), 2)


def t_concept_sweep_recovers_without_an_alarm(self):
    stage = self.write("Fixture/stage.json", '{"status":"ready"}')
    acts, state = [], {}

    def sweep():
        role_launch.chain_sweep("Designer", state, {"chain_stages": True}, 0,
                                lambda **act: acts.append(act), role_launch.stage_concepts)

    with patch.object(designer_stage, "concepts_root", return_value=str(self.root)):
        fault, _ = self.inject(stage, failures=None)
        with fault:
            sweep()
            self.assertEqual(acts, [])
            self.assertEqual(state.get("sweep_blind_n"), 1)
            sweep()
            self.assertEqual([act["kind"] for act in acts], ["role:Designer:chain_sweep"])
            sweep()
            self.assertEqual(len(acts), 1)

        fault, attempts = self.inject(stage, stage="read", failures=2)
        with fault:
            sweep()
        self.assertEqual(len(attempts), 3)
        self.assertNotIn("sweep_blind", state)
        self.assertNotIn("sweep_blind_n", state)
        self.assertEqual(len(acts), 1)


def t_concept_sweep_recovers_without_an_alarm_on_listing(self):
    stage = self.write("Fixture/stage.json", '{"status":"ready"}')
    scandir = os.scandir
    attempts = []

    def refused_once(path):
        attempts.append(path)
        if len(attempts) == 1:
            raise OSError(errno.ENOMEM, "Cannot allocate memory")
        return scandir(path)

    with patch.object(designer_stage, "concepts_root", return_value=str(self.root)), patch.object(
            role_launch.os, "scandir", side_effect=refused_once):
        self.assertEqual([row[0] for row in role_launch.stage_concepts()], [str(stage.parent)])
    self.assertEqual(len(attempts), 2)


def t_detached_records_recover(self):
    path = self.write("detached/fixture.json", '{"unit":"fixture","status":"running"}')
    fault, attempts = self.inject(path, stage="read", failures=2)
    with fault:
        self.assertEqual(detached_helper.read_record("fixture", self.root, create=False)["status"], "running")
    self.assertEqual(len(attempts), 3)

    fault, attempts = self.inject(path, failures=None)
    unreadable = []
    with fault:
        self.assertEqual(list(detached_helper.all_records(self.root, unreadable.append, create=False)), [])
    self.assertEqual(unreadable, ["fixture.json"])
    self.assertEqual(len(attempts), 4)

    with patch.object(detached_helper.os, "listdir", side_effect=[
            OSError(errno.ENOMEM, "Cannot allocate memory"), ["fixture.json"]]) as listing:
        self.assertEqual(detached_helper.record_units(self.root, create=False), ["fixture"])
    self.assertEqual(listing.call_count, 2)


def main():
    tests = (
        t_dispatcher_state_recovers,
        t_dispatcher_state_recovers_exhaustion_and_other_errors,
        t_dispatcher_journal_recovers,
        t_concept_sweep_recovers_without_an_alarm,
        t_concept_sweep_recovers_without_an_alarm_on_listing,
        t_detached_records_recover,
    )
    suite = unittest.TestSuite(ReadRetries(test) for test in tests)
    return 0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
