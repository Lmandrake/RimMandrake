#!/usr/bin/env python3
"""Exercise the two writers against a temporary ledger, journal and Conductor log."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import handoff_record as H
import list_effect as LE
import model as LM
import probe_result as PR
import whole_jobs as WJ

ITEM = "RIMMANDRAKE_TEST_HANDOFF_RECORD_SETTLED"
UNIT = "rm-codex-job-settled"
NOW = 1796637600
EFFECT = "path-has:check.txt::ready"


class Fixture(ExitStack):
    def __enter__(self):
        self.root = Path(self.enter_context(tempfile.TemporaryDirectory(prefix="handoff_record_settled_")))
        self.ledger = self.root / "ledger.jsonl"
        self.journal = self.root / "handoffs.jsonl"
        self.log = self.root / "conductor.log"
        self.enter_context(patch.multiple(LM, EVENTS=str(self.ledger), ITEMS=str(self.root / "items"),
                                          CLOSED=str(self.root / "items/closed")))
        self.enter_context(patch.dict(os.environ, RIMFLOW_LEDGER=str(self.ledger), RIMFLOW_ITEMS=LM.ITEMS,
                                      RM_HANDOFF_JOURNAL=str(self.journal), RM_CONDUCTOR_LOG=str(self.log),
                                      RM_LIST_EFFECT_DIR=str(self.root / "effect"), RM_UNDER_SELFTEST="1"))
        self.event("file", title="Settled handoff fixture", kind="task", effect=EFFECT, **{"for": "BENCH"})
        return self

    def event(self, verb, **fields):
        with self.ledger.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(dict(event=verb, id=ITEM, seat="BENCH", ts=LM.stamp(NOW), **fields)) + "\n")

    def job_end(self):
        result = {"outcome": "done", "result_path": "/jobs/settled/done.json"}
        return WJ.record_end(ITEM, {"unit": UNIT}, result, {}, NOW)

    def tick(self, close):
        fx = {"pause": lambda _: None, "blocked": lambda _: None, "events": LM.read,
              "live_runs": lambda _: [], "bundle_of": lambda _: None, "lane_takes": lambda _: False,
              "run_many": lambda *_a, **_k: ({EFFECT: ("holds", "ready")}, {})}
        with patch.object(LE.subprocess, "run", side_effect=close), \
                patch.object(LE, "_git", return_value=PR.value("test-head")):
            return LE.tick(apply=True, root=str(self.root), fx=fx, now=NOW)["items"][ITEM]

    def assert_handoff(self, writer, outcome, state, receiver):
        records = [record for record in H.state(H.read_events(self.journal)).values() if record["writer"] == writer]
        assert len(records) == 1, records
        record = records[0]
        assert (record["ticket"], record["outcome"], record["ticket_state"], record["to"]) == (
            ITEM, outcome, state, receiver), record
        assert record["evidence"], record

    def log_text(self):
        return self.log.read_text(encoding="utf-8") if self.log.exists() else ""


def t_a_job_end_on_a_closed_ticket_is_quiet():
    for verb, fields, state in (
        ("close", {"sha": "123abc", "noCode": "test work is finished"}, "done"),
        ("drop", {"reason": "another run settled the ticket"}, "dropped"),
    ):
        with Fixture() as fixture:
            fixture.event(verb, **fields)
            assert fixture.job_end()["outcome"] == "done", state
            assert "NEEDS CONDUCTOR" not in fixture.log_text(), (state, fixture.log_text())
            fixture.assert_handoff("whole_jobs", "done", state, "nobody")


def t_a_close_made_by_the_outcome_checker_is_quiet():
    with Fixture() as fixture:
        def close(argv, **_kwargs):
            fixture.event("close", sha="123abc", noCode="test outcome holds")
            return subprocess.CompletedProcess(argv, 0, f"{ITEM} closed at test-head.", "")

        assert fixture.tick(close)["decision"] == "closed_by_check"
        assert "NEEDS CONDUCTOR" not in fixture.log_text(), fixture.log_text()
        fixture.assert_handoff("list_effect", "done", "done", "nobody")


def t_a_close_refusal_on_a_closed_ticket_is_quiet():
    for refusal in (LE.NOTHING_TO_PUBLISH, f"close: {ITEM} has not earned its close: guard failed"):
        with Fixture() as fixture:
            def close(argv, **_kwargs):
                fixture.event("drop", reason="another run settled the ticket")
                return subprocess.CompletedProcess(argv, 1, "", refusal)

            assert fixture.tick(close)["decision"] == "close_refused", refusal
            assert "NEEDS CONDUCTOR" not in fixture.log_text(), (refusal, fixture.log_text())
            fixture.assert_handoff("list_effect", "refused", "dropped", "nobody")


def t_open_tickets_keep_their_legacy_alerts():
    with Fixture() as fixture:
        def close(argv, **_kwargs):
            return subprocess.CompletedProcess(argv, 1, "", LE.NOTHING_TO_PUBLISH)

        fixture.job_end()
        fixture.job_end()
        assert fixture.log_text().count("NEEDS CONDUCTOR") == 1, fixture.log_text()
        fixture.assert_handoff("whole_jobs", "done", "open", "nobody")
        assert fixture.tick(close)["decision"] == "close_refused"
        assert fixture.log_text().count("NEEDS CONDUCTOR") == 2, fixture.log_text()
        fixture.assert_handoff("list_effect", "refused", "open", "list_dispatch")


def main():
    tests = (t_a_job_end_on_a_closed_ticket_is_quiet, t_a_close_made_by_the_outcome_checker_is_quiet,
             t_a_close_refusal_on_a_closed_ticket_is_quiet, t_open_tickets_keep_their_legacy_alerts)
    suite = unittest.TestSuite(unittest.FunctionTestCase(test) for test in tests)
    return 0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
