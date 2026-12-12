#!/usr/bin/env python3
"""selftest_host_launch_origin_gate.py -- a launch on a host is held to the gate a launch here passes: the item is
filed on origin/main (detached_helper.origin_gate, gate I6), checked on this machine before any ssh.

Item RIMMANDRAKE_REPAIR_EXPLOSIVEKNOCKBACK_FORM_REFUSAL_AT_RUN_TWO. On 2026-12-11 about 7:40 PM PST the Dispatch step
filed RIMMANDRAKE_DRIVE_EXPLOSIVEKNOCKBACK_IN_GAME_VISIT_ONE_RUN_TWO; its publish lost three non-fast-forward races
("push failed (the commit stays local; the next ingest retries)"), and the tick launched it on SteveDesktop anyway.
The host's clone synced to origin/main, which lacked the item, and its launcher refused "... is not a ledger item; file
it first": a form refusal no retry reads as transient, so the tick opened a repair run. A launch here refuses the same
state with origin_gate's "is not on origin/main" (maturation_autonomy.transient: the next tick publishes the filed item
again and relaunches it). Fixtures only: no ssh, no ledger, no launch.

    python3 src/RimMandrake/rimflow/selftest_host_launch_origin_gate.py      exit 0: every check passes
"""
import argparse
import contextlib
import io
import os
import subprocess
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import detached_helper as DH         # noqa: E402
import maturation_autonomy as AUT    # noqa: E402

FAILS = []
ITEM = "RIMMANDRAKE_DRIVE_EXPLOSIVEKNOCKBACK_IN_GAME_VISIT_ONE_RUN_TWO"
NOT_ON_ORIGIN = ("refused: %s is not on origin/main; to pass, run in /x: ./publish -m 'ledger: %s filed' "
                 "infrastructure/state/ledger/events/RUNNER.jsonl" % (ITEM, ITEM))


def chk(ok, what):
    if not ok:
        FAILS.append(what)
        print("FAIL: " + what)


def run(origin):
    """Return the status, output, and calls to the host launcher, origin gate, and runner."""
    reached = []

    def onward(*a, **k):
        reached.append(a)
        print("DETACHED rm-detached-x-1")
        return 0
    args = argparse.Namespace(host="stevedesktop", item=ITEM, model="opus", budget_usd=0, seat="bench",
                              next_act_owner="maturation_dispatch", effort=None)
    buf = io.StringIO()
    with tempfile.TemporaryDirectory() as root, patch.dict(os.environ, {
            "RM_DISPATCHER_STATE": os.path.join(root, "state"), "RM_DETACHED_POOL": os.path.join(root, "pool")}), \
            patch.object(DH, "_launch_on_host", onward), patch.object(DH, "router_claim_refusal", return_value=None), \
            patch.object(DH, "origin_gate", return_value=origin) as gate, \
            patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "null", "")) as runner, \
            contextlib.redirect_stdout(buf):
        rc = DH.launch_on_host(args, "brief", {}, runner=runner)
    return rc, buf.getvalue(), reached, [call.args[0] for call in gate.call_args_list], runner.call_args_list


def t_an_unpublished_item_is_refused_here_as_transient():
    rc, out, reached, seen, remote_calls = run(NOT_ON_ORIGIN)
    chk(seen == [ITEM], "the origin gate was not asked about the item before the host launch (asked %r)" % seen)
    chk(rc == 2, "an item not on origin/main: rc %r, not 2 (refused)" % rc)
    chk(not remote_calls, "an item not on origin/main still called the runner: %r" % remote_calls)
    chk(not reached, "an item not on origin/main still went to the host's launcher")
    chk(NOT_ON_ORIGIN in out, "the refusal printed is not the origin gate's: %r" % out)
    chk(AUT.transient(out), "the refusal does not read transient, so the tick would open a repair run: %r" % out)


def t_a_published_item_goes_on():
    rc, out, reached, seen, _ = run(None)
    chk(seen == [ITEM], "a published item skipped the origin gate (asked %r)" % seen)
    chk(rc == 0 and reached and "DETACHED" in out, "an item on origin/main did not reach the host: rc %r %r" % (rc, out))


for t in (t_an_unpublished_item_is_refused_here_as_transient, t_a_published_item_goes_on):
    try:
        t()
    except Exception as e:  # noqa: BLE001 - a test that cannot run is a FAIL
        chk(False, "%s could not run (%s: %s)" % (t.__name__, type(e).__name__, str(e)[:300]))
print("selftest_host_launch_origin_gate: %s (%d fail)" % ("PASS" if not FAILS else "FAIL", len(FAILS)))
sys.exit(1 if FAILS else 0)
