#!/usr/bin/env python3
"""Drive rimflow close on a temporary ledger and read its hand-off journal."""
import contextlib
import io
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

import card_capture
import cli
import handoff_record as handoff
import list_effect


ITEM = "RIMMANDRAKE_TEST_CLOSE_HANDOFF_RECORD"
NO_CODE = ("--no-code", "fixture result")


class CloseFixture:
    def __init__(self, root):
        self.journal = str(root / "handoffs.jsonl")
        self.conductor_log = root / "conductor.log"

    def close(self, *flags):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                rc = cli.main(["close", ITEM, *flags])
            except SystemExit as exc:
                rc = exc.code
        return rc, err.getvalue() + out.getvalue()

    def records(self):
        return list(handoff.state(handoff.read_events(self.journal)).values())

    def inbox(self):
        """The unsettled refusals: a refusal calls nobody, for the closer reads it, and a close settles it."""
        return [r for r in self.records() if r["outcome"] == "refused" and not r["settled"] and r["ticket_state"] == "open"]


@contextlib.contextmanager
def scratch_close():
    with contextlib.ExitStack() as stack:
        root = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="close-handoff-")))
        fixture = CloseFixture(root)
        env = {k: v for k, v in os.environ.items() if not k.startswith(("RIMFLOW_", "GIT_"))
               and k not in ("RM_ROLE_UNIT", "RM_DETACHED_UNIT", "CLAUDE_SESSION_ID", "CLAUDE_CODE_SESSION_ID")}
        env.update(RIMFLOW_SEAT="BUILD", RIMFLOW_LEDGER=str(root / "events.jsonl"), RIMFLOW_ITEMS=str(root / "items"),
                   RM_HANDOFF_JOURNAL=fixture.journal, RM_CONDUCTOR_LOG=str(fixture.conductor_log))
        stack.enter_context(patch.dict(os.environ, env, clear=True))
        for field in ("EVENTS", "ITEMS", "CLOSED"):
            stack.enter_context(patch.object(cli.model, field, getattr(cli.model, field)))
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            rc = cli.main(["file", ITEM, "--for", "BUILD", "--title", "Close fixture",
                           "--needs", "offline", "--effect", "cmd:false"])
        assert rc == 0
        yield fixture


def t_a_close_writes_one_done_record():
    with scratch_close() as fixture:
        rc, said = fixture.close()
        assert rc != 0, said
        assert len(fixture.inbox()) == 1
        rc, said = fixture.close(*NO_CODE)
        assert rc == 0 and "closed at" in said, said
        rc, said = fixture.close(*NO_CODE)
        assert rc != 0, said
        first, done, refused = fixture.records()
        assert (done["kind"], done["outcome"], done["ticket_state"], done["to"]) == (
            "ticket closed", "done", "done", "nobody"), done
        assert (refused["outcome"], refused["ticket_state"], refused["to"]) == ("refused", "done", "nobody"), refused
        assert first["settled"] and not fixture.inbox()


def t_a_journal_failure_is_reported_and_the_close_stays_recorded():
    with scratch_close() as fixture:
        Path(fixture.journal).mkdir()
        rc, said = fixture.close(*NO_CODE)
        assert rc == 0, said
        assert "could not record the hand-off" in said, said
        item = cli.model.replay(cli.model.read()).items[ITEM]
        assert item.state == "done", item.state


def t_a_pending_live_promise_records_its_repair():
    with scratch_close() as fixture:
        changes = SimpleNamespace(ok=True, value=[("rm-fixture.timer", "1234567", 0, "M")])
        with patch.dict(os.environ, RM_ROLE_UNIT=list_effect.UNIT), \
                patch.object(list_effect, "live_changes", return_value=changes), \
                patch.object(list_effect, "sdir", return_value=str(fixture.conductor_log.parent)):
            rc, said = fixture.close(*NO_CODE, "--live", "invalid-fixture-line")
        # The note may be published, but the ticket stays open.
        assert rc == 0 and list_effect.LIVE_WAIT_PREFIX in said, said
        record, = fixture.records()
        assert (record["outcome"], record["ticket_state"]) == ("refused", "open"), record
        retry = next(line.removeprefix(list_effect.LIVE_WAIT_PREFIX) for line in said.splitlines()
                     if line.startswith(list_effect.LIVE_WAIT_PREFIX))
        instruction = "To pass once it holds, run "
        _, marker, command = retry.partition(instruction)
        assert marker and command and record["next_act"].endswith(marker + command), record
        item = cli.model.replay(cli.model.read()).items[ITEM]
        assert item.open, item.state


def t_a_close_after_reopening_starts_a_new_episode():
    with scratch_close() as fixture:
        assert fixture.close()[0] != 0
        assert fixture.close(*NO_CODE)[0] == 0
        with patch.dict(os.environ, RIMFLOW_SEAT="RUNNER"), contextlib.redirect_stdout(io.StringIO()):
            assert cli.main(["live", ITEM, "--result", "broken", "--detail", "fixture outage"]) == 0
        assert fixture.close()[0] != 0
        with patch.object(cli.model, "guard_owed", return_value=False):
            assert fixture.close(*NO_CODE)[0] == 0
        first, done, later, done_again = fixture.records()
        assert (first["try"], later["try"]) == (1, 1), (first, later)
        assert (done["outcome"], done_again["outcome"]) == ("done", "done"), (done, done_again)
        assert not fixture.inbox()


def t_each_close_refusal_names_its_repair():
    with scratch_close() as fixture:
        with patch.object(card_capture, "item_cards", return_value=[{}]), \
                patch.object(card_capture, "close_missing", return_value=["needs fixture work"]):
            readings = [fixture.close(*NO_CODE)]
        readings += [
            fixture.close(*NO_CODE, "--live", "invalid-fixture-line"),
            fixture.close(*NO_CODE, "--remainder", "MISSING_FIXTURE_ITEM"),
            fixture.close(),
        ]
        with patch.object(cli.model, "guard_owed", return_value=True), \
                patch.object(cli.model, "guard_why", return_value="guard this fix died 2 time(s)"):
            readings.append(fixture.close(*NO_CODE))
        with patch.object(cli.model, "close_refusals", return_value=[("owed", "still owes C1 L1")]):
            readings.append(fixture.close(*NO_CODE))

        causes = [cause for cause, *_ in list_effect.CLOSE_CAUSES]
        actual = [(list_effect.close_repair(ITEM, list_effect.refusal_line(said)) or (None,))[0] for _, said in readings]
        assert actual == causes, actual
        assert all(rc != 0 for rc, _ in readings), readings
        records = fixture.records()
        assert len(records) == len(causes), records
        for record, (_, said), (cause, _, _, repair) in zip(records, readings, list_effect.CLOSE_CAUSES):
            assert record["writer"] == "rimflow_close", record
            assert record["ticket"] == ITEM, record
            assert record["outcome"] == "refused" and record["reason"] == "close-refused", record
            assert record["evidence"] == said.strip(), record
            expected = repair.format(item=ITEM)
            if cause == "an operational item needs its live line":
                expected = f"rimflow close {ITEM} --no-code '<evidence>' --live invalid-fixture-line"
                assert expected in said, said
            assert expected in record["next_act"], record
            assert record["route_row"] == "close-refused-first", record
        assert len(fixture.inbox()) == len(causes)
        assert not fixture.conductor_log.exists()


def main():
    for test in (t_a_close_writes_one_done_record,
                 t_a_journal_failure_is_reported_and_the_close_stays_recorded,
                 t_a_pending_live_promise_records_its_repair, t_a_close_after_reopening_starts_a_new_episode,
                 t_each_close_refusal_names_its_repair):
        test()
        print("PASS", test.__name__)
    return 0


if __name__ == "__main__":
    sys.exit(main())
