#!/usr/bin/env python3
"""Pickup compatibility through the old Shadow API and the current rimflow CLI."""

import json
import os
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

    with TemporaryDirectory(prefix="selftest-preflight-create-") as tmp:
        items = Path(tmp, "items")
        items.mkdir()
        env = {k: v for k, v in os.environ.items() if not k.startswith(("RIMFLOW_", "GIT_"))
               and k not in ("RM_ROLE_UNIT", "RM_DETACHED_UNIT", "AGENT_SEAT", "RM_FILING_PROGRAM")}
        env.update(RIMFLOW_LEDGER=str(Path(tmp, "events.jsonl")), RIMFLOW_ITEMS=str(items),
                   RIMFLOW_PREFLIGHT_RUNS=str(Path(tmp, "runs.jsonl")), RIMFLOW_SEAT="BENCH",
                   RIMFLOW_PROBE="no-reading", RM_UNDER_SELFTEST="1")
        proofs = Path(tmp, "infrastructure", "state", "live_proofs")
        proofs.mkdir(parents=True)
        env["PYTHONPATH"] = os.pathsep.join(filter(None, (str(HERE), env.get("PYTHONPATH"))))
        # The proof directory is repo-relative even when the ledger and items are redirected.
        cli = ("import runpy, sys, ticket_preflight; "
               "ticket_preflight.REPO = sys.argv.pop(1); "
               "runpy.run_path(sys.argv.pop(1), run_name='__main__')")
        cases = [("offline", False), *((needs, False) for needs in sorted(TP.LIVE_NEEDS)), ("offline", True)]
        for n, (needs, live_proof) in enumerate(cases):
            iid = "RIMMANDRAKE_TEST_CREATE_PROSE_REQUIREMENTS_%s" % chr(ord("A") + n)
            if live_proof:
                (proofs / (iid + ".txt")).write_text("true\n", encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "-c", cli, tmp, str(HERE / "cli.py"), "file", iid, "--for", "BENCH", "--title",
                 "test create prose requirements", "--kind", "build", "--needs", needs, "--why", "sandbox"],
                cwd=HERE.parents[2], env=env, capture_output=True, text=True, timeout=300)  # budget: class=rimflow
            assert result.returncode == 0, (needs, live_proof, result.stdout, result.stderr)
            rows = [json.loads(line) for line in Path(env["RIMFLOW_PREFLIGHT_RUNS"]).read_text().splitlines()]
            found = {c["id"]: c["status"] for c in rows[-1]["checks"] if c["id"] in ("E1", "E12")}
            want = {"E1": "FAIL", "E12": "FAIL"} if needs != "offline" or live_proof else {}
            assert found == want, (needs, live_proof, found, want, result.stdout)



def main():
    t_legacy_preflight_is_quiet()
    t_historical_timing_rows_still_read()
    t_filing_asks_prose_only_of_the_expensive_list()
    return subprocess.call([sys.executable, str(HERE / "acceptance/preflight_enforce_accept.py")],
                           timeout=600)  # budget: class=rimflow


if __name__ == "__main__":
    sys.exit(main())
