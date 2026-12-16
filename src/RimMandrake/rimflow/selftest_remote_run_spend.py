#!/usr/bin/env python3
"""selftest_remote_run_spend.py - a run on another host keeps the host's measured spend in this machine's record.

Page: design/specs/2026-11-29-remote-run-spend/boundary.md. Measured 2026-11-29 12:30 AM PST on Archmagi: all 84
SteveDesktop runs that finished in the 3 days before read cost_usd UNMEASURED ("no result file (backfilled ...)") in
Archmagi's record, while each host record held weighted_v2 tokens and a measured total_cost_usd. The stage ceiling
(maturation_dispatch.view_tokens) then charges such a run at its launch cap. Offline: a temp state folder, a patched
run_host.remote_status.
"""
import os
import shutil
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
import detached_helper as DH  # noqa: E402

FAILS = []
UNIT = "rm-detached-bench-remote-spend-1795940000"
HOST_REC = {"unit": UNIT, "status": "finished", "ended": 1000.0, "result": "success (exited 0)", "tokens": 264745,
            "token_unit": "weighted_v2", "cost_usd": 1.0589764, "cost_how": "total_cost_usd",
            "model_seconds": 222.0, "tool_seconds": 448.0, "out": "/home/x/not-on-this-machine.out.json"}


def ok(cond, msg):
    print(("ok    " if cond else "FAIL  ") + msg)
    if not cond:
        FAILS.append(msg)


def _local(root):
    DH.write_record({"unit": UNIT, "item": "RIMMANDRAKE_X", "host": "SteveDesktop", "status": "running", "at": 900.0,
                     "model": "opus", "budget_usd": 120.0, "seat": "BENCH", "remote": True}, root)


def t_a_finished_remote_run_keeps_the_hosts_spend():
    root = tempfile.mkdtemp(prefix="remote_spend_")
    try:
        _local(root)
        rec = DH.read_record(UNIT, root)
        with patch("run_host.remote_status", return_value=("finished", dict(HOST_REC))):
            st = DH.remote_live_status(rec, root=root)
        got = DH.read_record(UNIT, root) or {}
        ok(st == "finished", "a-finished-remote-run-keeps-the-hosts-spend: the status reads finished (%s)" % st)
        ok((got.get("tokens"), got.get("token_unit")) == (264745, "weighted_v2"),
           "a-finished-remote-run-keeps-the-hosts-spend: the record carries the host's weighted_v2 tokens (%r, %r)"
           % (got.get("tokens"), got.get("token_unit")))
        ok(got.get("cost_usd") == 1.0589764 and "host" in str(got.get("cost_how")),
           "a-finished-remote-run-keeps-the-hosts-spend: cost_usd is the host's measurement, and cost_how says so "
           "(%r, %r)" % (got.get("cost_usd"), got.get("cost_how")))
        DH.backfill_cost(apply=True, root=root, now=1000.0 + 7200)
        got2 = DH.read_record(UNIT, root) or {}
        ok(got2.get("cost_usd") == 1.0589764 and got2.get("tokens") == 264745,
           "a-finished-remote-run-keeps-the-hosts-spend: the backfill leaves the host's measurement (%r)"
           % got2.get("cost_usd"))
        # a host record with no measurement writes no number: nothing is guessed
        _local(root)
        bare = {k: v for k, v in HOST_REC.items() if k not in ("tokens", "token_unit", "cost_usd", "cost_how")}
        with patch("run_host.remote_status", return_value=("finished", bare)):
            DH.remote_live_status(DH.read_record(UNIT, root), root=root)
        got3 = DH.read_record(UNIT, root) or {}
        ok("tokens" not in got3 and "cost_usd" not in got3,
           "a-finished-remote-run-keeps-the-hosts-spend: a host record with no spend adds none (%r, %r)"
           % (got3.get("tokens"), got3.get("cost_usd")))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def t_the_backfill_reads_a_remote_runs_host_end():
    root = tempfile.mkdtemp(prefix="remote_spend_")
    try:
        DH.write_record({"unit": UNIT, "host": "SteveDesktop", "remote": True, "status": "finished", "at": 900.0,
                         "budget_usd": 120.0, "host_end": {"status": "finished", "ended": 1000.0, "cost_usd": 2.0855},
                         "cost_usd": "UNMEASURED", "cost_how": "UNMEASURED: no result file (backfilled 2026-11-28)"},
                        root)
        DH.write_record({"unit": UNIT + "1", "status": "finished", "ended": 1000.0, "cost_usd": "UNMEASURED",
                         "cost_how": "UNMEASURED: no result file (backfilled 2026-11-28)"}, root)
        rc, said = DH.backfill_cost(apply=True, root=root, now=1000.0 + 7200)
        got = DH.read_record(UNIT, root) or {}
        ok(rc == 0 and got.get("cost_usd") == 2.0855 and "host_end" in str(got.get("cost_how")),
           "the-backfill-reads-a-remote-runs-host-end: an UNMEASURED remote record takes its host_end's cost (%r, %r)"
           % (got.get("cost_usd"), got.get("cost_how")))
        other = DH.read_record(UNIT + "1", root) or {}
        ok(other.get("cost_usd") == "UNMEASURED" and other.get("cost_how").endswith("(backfilled 2026-11-28)"),
           "the-backfill-reads-a-remote-runs-host-end: a local UNMEASURED record is left as it was (%r)"
           % other.get("cost_how"))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def t_a_remote_dead_record_with_a_live_host_end_is_read_again():
    """Delayed host finish: repeated ticks recover the measured end in the same reading; no real store or SSH."""
    import maturation_now as MN
    with tempfile.TemporaryDirectory(prefix="remote_dead_") as root, \
            patch.object(DH, "state_dir", return_value=root), \
            patch("fleet_mods.ledger", side_effect=OSError("isolated ledger")):
        for host_status in ("launching", "running"):
            _local(root)
            rec = dict(DH.read_record(UNIT, root), status="dead", host_end={"status": host_status})
            DH.write_record(rec, root)
            before = Path(DH.record_path(UNIT, root)).read_bytes()
            with patch("run_host.remote_status", return_value=(DH.UNIT_COULD_NOT_LOOK, None)) as host:
                out = DH.status()
                ok(host.called and "COULD NOT LOOK" in out,
                   "a-remote-dead-record-with-a-live-host-end-is-read-again: an unread host is named")
                ok(Path(DH.record_path(UNIT, root)).read_bytes() == before,
                   "a-remote-dead-record-with-a-live-host-end-is-read-again: unread host changes no record")
                host.reset_mock()
                facts = MN.live_facts([], tick=True)
                ok(host.called and facts["records"][0]["live_state"] == DH.UNIT_COULD_NOT_LOOK,
                   "a-remote-dead-record-with-a-live-host-end-is-read-again: Dispatch reports the unread host")
                ok(Path(DH.record_path(UNIT, root)).read_bytes() == before,
                   "a-remote-dead-record-with-a-live-host-end-is-read-again: Dispatch preserves the unread record")
            # The host's unit is gone but finish is still working. The next tick must still ask.
            with patch("run_host.remote_status", return_value=("dead", {"status": host_status})) as host:
                MN.live_facts([], tick=True)
                MN.live_facts([], tick=True)
                ok(host.call_count == 2,
                   "a-remote-dead-record-with-a-live-host-end-is-read-again: each tick retries the contradiction")
            with patch("run_host.remote_status", return_value=("finished", dict(HOST_REC))) as host:
                facts = MN.live_facts([], tick=True)
                got = facts["records"][0]
                ok(host.called and got.get("live_state") == "finished" and got.get("tokens") == HOST_REC["tokens"]
                   and got.get("token_unit") == "weighted_v2" and got.get("host_end", {}).get("ended") == 1000.0
                   and facts["records_raw"][0].get("tokens") == HOST_REC["tokens"],
                   "a-remote-dead-record-with-a-live-host-end-is-read-again: tick copies host end and weighted tokens")
                MN.live_facts([], tick=True)
                ok(host.call_count == 1,
                   "a-remote-dead-record-with-a-live-host-end-is-read-again: settled end is not polled again")
        # A real dead host record and a local dead run are terminal, even when the host goes away.
        for terminal in (dict(rec, host_end={"status": "dead"}), dict(rec, host=None)):
            with patch("run_host.remote_status", side_effect=AssertionError("terminal record polled")):
                ok(DH.live_status(terminal) == "dead",
                   "a-remote-dead-record-with-a-live-host-end-is-read-again: genuine terminal record stays terminal")


def main():
    t_a_remote_dead_record_with_a_live_host_end_is_read_again()
    t_a_finished_remote_run_keeps_the_hosts_spend()
    t_the_backfill_reads_a_remote_runs_host_end()
    if FAILS:
        print("FAIL remote run spend: %d" % len(FAILS))
        raise SystemExit(1)
    print("PASS remote run spend")


if __name__ == "__main__":
    main()
