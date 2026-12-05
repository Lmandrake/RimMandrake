#!/usr/bin/env python3
"""Pickup compatibility through the old Shadow API and the current rimflow CLI."""

import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import ticket_preflight as TP

HERE = Path(__file__).resolve().parent


def t_legacy_preflight_is_quiet():
    with TemporaryDirectory(prefix="selftest-preflight-pickup-") as tmp:
        log = Path(tmp) / "runs.jsonl"
        with patch.object(TP, "run_item") as run:
            for door in ("claim", "start"):
                shadow = TP.Shadow(door, "TEST_ITEM", "BENCH", runs_path=str(log))
                shadow.run()
                assert shadow.enforce("BENCH", env={"RM_ROLE_UNIT": "rm-detached-legacy"}) is None
                assert shadow.fields() == {}
                assert shadow.finish() == ""
            assert not run.called and not log.exists()


def t_historical_timing_rows_still_read():
    with TemporaryDirectory(prefix="selftest-preflight-timing-") as tmp:
        log = Path(tmp) / "runs.jsonl"
        rows = [{"door": "claim", "verdict": "refused B1", "total_ms": 30},
                {"door": "start", "verdict": "pass", "total_ms": 45}]
        log.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
        result = TP.timing(runs_path=str(log))
        doors = result["doors"]
        assert doors["claim"]["refused"] == 1 and doors["claim"]["p95_ms"] == 30, result
        assert doors["start"]["n"] == 1, result


def t_filing_asks_prose_only_of_the_expensive_list():
    """CHARTER.md §The expensive list, card 2 of 2026-12-05: at the create door an offline ticket owes no ## refs (E12);
    a ticket that needs the game, a deploy, the bridge or a harvest, or carries a live-proof file, still owes it, and
    pickup keeps its rule for every build ticket."""
    def e12(trigger, kind="build", needs="offline", proof=""):
        rep = TP.run_text("## spec\nx\n", proof, trigger=trigger, kind=kind, needs=needs, items={}, inline=True,
                          record=False)
        return [c["status"] for c in rep["checks"] if c["id"] == "E12"], rep["on_expensive_list"]
    assert e12("create") == ([], False), e12("create")
    for needs in TP.LIVE_NEEDS:
        assert e12("create", needs=needs) == (["FAIL"], True), (needs, e12("create", needs=needs))
    assert e12("create", kind="task", proof="run the proof") == (["FAIL"], True)
    assert e12("pickup") == (["FAIL"], False), e12("pickup")


def main():
    t_legacy_preflight_is_quiet()
    t_historical_timing_rows_still_read()
    t_filing_asks_prose_only_of_the_expensive_list()
    return subprocess.call([sys.executable, str(HERE / "acceptance/preflight_enforce_accept.py")],
                           timeout=600)  # budget: class=rimflow


if __name__ == "__main__":
    sys.exit(main())
