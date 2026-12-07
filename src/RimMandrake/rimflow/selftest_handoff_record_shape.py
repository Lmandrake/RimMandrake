#!/usr/bin/env python3
"""Exercise filing and Shape intake on a temporary ledger and hand-off journal."""

from contextlib import contextmanager
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

import handoff_record
import list_dispatch
import time_budget


HERE = Path(__file__).resolve().parent
ITEM = "RIMMANDRAKE_TEST_FILING_HANDOFF_INTAKE"
CFG = {"enabled": True, "max_live": 2, "seat": "BENCH", "opus_cap_usd": 12}
NOW = 1_800_000_000


@contextmanager
def fixture():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        with patch.dict(os.environ, {
            "RIMFLOW_LEDGER": str(root / "events.jsonl"),
            "RIMFLOW_ITEMS": str(root / "items"),
            "RIMFLOW_SEAT": "BENCH",
            "RM_HANDOFF_JOURNAL": str(root / "handoffs.jsonl"),
            "RM_LIST_DISPATCH_DIR": str(root / "list_dispatch"),
            "RM_DISPATCHER_STATE": str(root / "dispatcher"),
            "RM_CONDUCTOR_LOG": str(root / "conductor.log"),
        }):
            yield root


def cli(*args, expected=0):
    env = dict(os.environ)
    for key in ("RM_ROLE_UNIT", "RM_DETACHED_UNIT", "CLAUDE_SESSION_ID", "CLAUDE_CODE_SESSION_ID"):
        env.pop(key, None)
    result = subprocess.run(
        [sys.executable, str(HERE / "cli.py"), *args],
        env=env, capture_output=True, text=True, timeout=time_budget.CALL_S,
    )
    assert result.returncode == expected, result.stdout + result.stderr
    return result


def file(*args, expected=0):
    return cli("file", ITEM, "--for", "BENCH", "--title", "Exercise the Shape intake hand-off",
               "--needs", "offline", *args, expected=expected)


def t_filing_without_a_check_delivers_one_intake_record():
    with fixture():
        file()
        file(expected=2)
        inbox = handoff_record.inbox("list_dispatch")
        assert [(r["ticket"], r["reason"], r["repeats"]) for r in inbox] == [(ITEM, "no-check", 0)], inbox
        assert handoff_record.inbox("Conductor") == []
    for options in (("--effect", "cmd:false"), ("--kind", "owed"), ("--kind", "direct")):
        with fixture():
            file(*options)
            assert handoff_record.read_events() == [], options


def t_a_journal_failure_leaves_the_filing_in_place():
    with fixture() as root:
        (root / "handoffs.jsonl").mkdir()
        result = file()
        assert "state proposed" in result.stdout, result.stdout
        assert "could not write" in result.stderr, result.stderr
        assert ITEM in (root / "events" / "BENCH.jsonl").read_text()


def tick_filing_intake(launch_result, expected_decision):
    with fixture():
        file()
        records = list_dispatch.filing_handoffs({ITEM: object()})
        assert set(records) == {ITEM}, records
        assert list_dispatch.filing_handoffs({}) == {}
        item = {"state": "proposed", "shape_due": True, "needs": "offline", "title": "Shape intake"}
        facts = {"items": {ITEM: item}, "runs": {}, "intake_handoffs": records}
        launches = []

        def launch(iid, model, cap, brief, seat, mod, **kwargs):
            launches.append((iid, brief))
            return launch_result

        fx = {"facts": lambda _: facts, "account": lambda: (True, ""), "launch": launch,
              "reap_chore": lambda *_: [], "need": lambda *_: None}
        with patch.object(list_dispatch, "claude_pause_reason", return_value=None), \
                patch("codex_lane.step", return_value=(facts, [])), \
                patch("codex_lane.mod_builds_only_on", return_value=(False, "")):
            facts["paused"] = "./pipe off"
            list_dispatch.tick(CFG, True, fx=fx, now=NOW)
            assert not launches
            assert len(handoff_record.inbox("list_dispatch")) == 1
            facts.pop("paused")
            reading = list_dispatch.tick(CFG, True, fx=fx, now=NOW + 1)
        assert [iid for iid, _ in launches] == [ITEM], launches
        assert "rimflow shape" in launches[0][1], launches[0][1]
        assert reading["items"][ITEM]["decision"] == expected_decision, reading["items"][ITEM]
        return [record["key"] for record in handoff_record.inbox("list_dispatch")], records[ITEM]["key"]


def t_the_lane_settles_intake_when_it_acts():
    pending, _ = tick_filing_intake((0, "", "test-intake"), "launched")
    assert pending == [], pending
    pending, key = tick_filing_intake((1, "fixture launch failed", None), "launch_failed")
    assert pending == [key], pending
    with fixture():
        file()
        cli("close", ITEM, "--no-code", "fixture already resolved")
        assert handoff_record.inbox("list_dispatch") == []


def t_a_failed_intake_reports_its_real_cause():
    item = {"state": "proposed", "shape_due": True, "events": 1}
    failed = {"failed": "never started", "at": NOW - 1}
    with fixture():
        for attempts, ended, reason, to in (
                ([{"unit": "test-work", "kind": "work"}], ["test-work"], "fix-unknown", "list_dispatch"),
                ([dict(failed), dict(failed)], [], "launch-failed", "work_router")):
            facts = {"items": {ITEM: item}, "runs": {ITEM: {"ended": ended}}}
            state = {"items": {ITEM: {"attempts": attempts}}}
            rows, starts = list_dispatch.decide(CFG, state, facts, NOW, account=(True, ""))
            assert starts == [], rows
            list_dispatch.execute(CFG, state, rows, starts, facts, NOW, {"need": lambda *_: None})
            records = list(handoff_record.state(handoff_record.read_events()).values())
            matching = [r for r in records if r["ticket"] == ITEM and r["reason"] == reason]
            assert len(matching) == 1, records
            assert matching[0]["to"] == to, matching
            if ended:
                assert matching[0]["evidence"] == "run:test-work", matching


def main():
    t_filing_without_a_check_delivers_one_intake_record()
    t_a_journal_failure_leaves_the_filing_in_place()
    t_the_lane_settles_intake_when_it_acts()
    t_a_failed_intake_reports_its_real_cause()
    print("PASS: filing and dispatch of Shape hand-offs")


if __name__ == "__main__":
    main()
