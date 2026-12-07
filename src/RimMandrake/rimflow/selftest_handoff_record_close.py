#!/usr/bin/env python3
"""Drive rimflow close on a temporary ledger and read its hand-off journal."""
import contextlib
import io
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import card_capture
import cli
import handoff_record as handoff
import list_effect


ITEM = "RIMMANDRAKE_TEST_CLOSE_HANDOFF_RECORD"
NO_CODE = ("--no-code", "fixture result")


class CloseHandoff(unittest.TestCase):
    def setUp(self):
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        root = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="close-handoff-")))
        ledger = root / "events.jsonl"
        self.journal = root / "handoffs.jsonl"
        self.conductor_log = root / "conductor.log"
        env = {k: v for k, v in os.environ.items() if not k.startswith(("RIMFLOW_", "GIT_"))
               and k not in ("RM_ROLE_UNIT", "RM_DETACHED_UNIT", "CLAUDE_SESSION_ID", "CLAUDE_CODE_SESSION_ID")}
        env.update(RIMFLOW_SEAT="BUILD", RIMFLOW_LEDGER=str(ledger), RIMFLOW_ITEMS=str(root / "items"),
                   RM_HANDOFF_JOURNAL=str(self.journal), RM_CONDUCTOR_LOG=str(self.conductor_log))
        stack.enter_context(patch.dict(os.environ, env, clear=True))
        for field in ("EVENTS", "ITEMS", "CLOSED"):
            stack.enter_context(patch.object(cli.model, field, getattr(cli.model, field)))
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["file", ITEM, "--for", "BUILD", "--title", "Close fixture",
                                       "--needs", "offline"]), 0)

    def close(self, *flags):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                rc = cli.main(["close", ITEM, *flags])
            except SystemExit as exc:
                rc = exc.code
        return rc, err.getvalue() + out.getvalue()

    def records(self):
        return list(handoff.state(handoff.read_events(str(self.journal))).values())

    def test_each_close_refusal_names_its_repair(self):
        with patch.object(card_capture, "item_cards", return_value=[{}]), \
                patch.object(card_capture, "close_missing", return_value=["needs fixture work"]):
            readings = [self.close(*NO_CODE)]
        readings += [
            self.close(*NO_CODE, "--live", "invalid-fixture-line"),
            self.close(*NO_CODE, "--remainder", "MISSING_FIXTURE_ITEM"),
            self.close(),
        ]
        with patch.object(cli.model, "guard_owed", return_value=True), \
                patch.object(cli.model, "guard_why", return_value="guard this fix died 2 time(s)"):
            readings.append(self.close(*NO_CODE))
        with patch.object(cli.model, "close_refusals", return_value=[("owed", "still owes C1 L1")]):
            readings.append(self.close(*NO_CODE))

        causes = [cause for cause, *_ in list_effect.CLOSE_CAUSES]
        self.assertEqual(len(readings), len(causes))
        self.assertEqual([list_effect.run_can_repair(list_effect.refusal_line(said)) for _, said in readings], causes)
        self.assertTrue(all(rc != 0 for rc, _ in readings), readings)
        records = self.records()
        self.assertEqual(len(records), len(causes), records)
        for record, (_, said), (_, _, _, repair) in zip(records, readings, list_effect.CLOSE_CAUSES):
            self.assertEqual(record["writer"], "rimflow_close")
            self.assertEqual(record["ticket"], ITEM)
            self.assertEqual(record["outcome"], "refused")
            self.assertEqual(record["reason"], "close-refused")
            self.assertEqual(record["evidence"], said.strip())
            self.assertIn(repair.format(item=ITEM), record["next_act"])
            self.assertEqual(record["route_row"], "close-refused-first")
        self.assertEqual(len(handoff.inbox("list_dispatch", path=str(self.journal))), len(causes))
        self.assertFalse(self.conductor_log.exists())

    def test_a_close_writes_one_done_record(self):
        rc, said = self.close()
        self.assertNotEqual(rc, 0, said)
        self.assertEqual(len(handoff.inbox("list_dispatch", path=str(self.journal))), 1)
        rc, said = self.close(*NO_CODE)
        self.assertEqual(rc, 0, said)
        self.assertIn("closed at", said)
        rc, said = self.close(*NO_CODE)
        self.assertNotEqual(rc, 0, said)
        first, done, refused = self.records()
        self.assertEqual((done["kind"], done["outcome"], done["ticket_state"], done["to"]),
                         ("ticket closed", "done", "done", "nobody"))
        self.assertEqual((refused["outcome"], refused["ticket_state"], refused["to"]),
                         ("refused", "done", "nobody"))
        self.assertIsNotNone(first["settled"])
        self.assertFalse(handoff.inbox("list_dispatch", path=str(self.journal)))

    def test_a_pending_live_promise_records_its_repair(self):
        changes = SimpleNamespace(ok=True, value=[("rm-fixture.timer", "1234567", 0, "M")])
        with patch.dict(os.environ, RM_ROLE_UNIT=list_effect.UNIT), \
                patch.object(list_effect, "live_changes", return_value=changes), \
                patch.object(list_effect, "sdir", return_value=str(self.journal.parent)):
            rc, said = self.close(*NO_CODE, "--live", "invalid-fixture-line")
        self.assertEqual(rc, 0, said)  # the note may be published, but the ticket stays open
        self.assertIn(list_effect.LIVE_WAIT_PREFIX, said)
        record, = self.records()
        self.assertEqual((record["outcome"], record["ticket_state"]), ("refused", "open"))
        self.assertIn("To pass once it holds, run `rimflow close", record["next_act"])

    def test_a_close_after_reopening_starts_a_new_episode(self):
        self.assertNotEqual(self.close()[0], 0)
        self.assertEqual(self.close(*NO_CODE)[0], 0)
        with patch.dict(os.environ, RIMFLOW_SEAT="RUNNER"), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["live", ITEM, "--result", "broken", "--detail", "fixture outage"]), 0)
        self.assertNotEqual(self.close()[0], 0)
        with patch.object(cli.model, "guard_owed", return_value=False):
            self.assertEqual(self.close(*NO_CODE)[0], 0)
        first, done, later, done_again = self.records()
        self.assertEqual((first["try"], later["try"]), (1, 1))
        self.assertEqual((done["outcome"], done_again["outcome"]), ("done", "done"))
        self.assertFalse(handoff.inbox("list_dispatch", path=str(self.journal)))


if __name__ == "__main__":
    unittest.main()
