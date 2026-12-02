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


def main():
    t_legacy_preflight_is_quiet()
    t_historical_timing_rows_still_read()
    return subprocess.call([sys.executable, str(HERE / "acceptance/preflight_enforce_accept.py")],
                           timeout=600)  # budget: class=rimflow


if __name__ == "__main__":
    sys.exit(main())
