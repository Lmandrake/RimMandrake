#!/usr/bin/env python3
"""selftest_file_order.py: the promises of design/specs/2026-11-30-file-carries-its-order/boundary.md, one test each.

Item RIMMANDRAKE_FILE_TICKET_WITH_ITS_BLOCK_LANE_TOOK_THREE_EARLY. Each test runs the real cli.py on a throwaway ledger
and reads the item back with the real replay and the real list_home.parked.

    python3 src/RimMandrake/rimflow/selftest_file_order.py
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
TMP = tempfile.mkdtemp(prefix="selftest_file_order_")
os.environ.setdefault("RM_CONDUCTOR_LOG", os.path.join(TMP, "conductor.log"))

import model  # noqa: E402
import time_budget  # noqa: E402

FIRST = "RIMMANDRAKE_BUILD_THE_TABLE_FIRST_OF_THE_SET"
LATER = "RIMMANDRAKE_MOVE_THE_PLAN_AFTER_THE_TABLE"
OTHER = "RIMMANDRAKE_SEND_THE_ACTS_AFTER_THE_TABLE"
AHEAD = time.strftime("%Y-%m-%d", time.gmtime(time.time() + 3 * 86400))
WAIT_WHY = "the system account reset of %s: it moves live steering" % AHEAD


class Led:
    """One throwaway ledger, and the real cli on it."""
    n = 0

    def __init__(self):
        Led.n += 1
        self.dir = os.path.join(TMP, "l%d" % Led.n)
        self.items = os.path.join(self.dir, "items")
        os.makedirs(os.path.join(self.items, "closed"))
        self.path = os.path.join(self.dir, "events.jsonl")

    def cli(self, *args, seat="BENCH", unit="rm-detached-bench-some-filing-run-1796035934"):
        env = {k: v for k, v in os.environ.items()
               if k not in ("RIMFLOW_SEAT", "AGENT_SEAT", "CLAUDE_SESSION_ID", "RM_ROLE_UNIT", "RIMFLOW_GITINDEX")}
        env.update(RIMFLOW_LEDGER=self.path, RIMFLOW_ITEMS=self.items, RIMFLOW_SEAT=seat, AGENT_SEAT=seat)
        if unit:
            env["RM_ROLE_UNIT"] = unit
        r = subprocess.run([sys.executable, os.path.join(HERE, "cli.py"), *args, "--why", "selftest"], cwd=REPO, env=env,
                           capture_output=True, text=True, timeout=time_budget.CALL_S)
        return r.returncode, r.stdout + r.stderr

    def ok(self, *args, **kw):
        rc, out = self.cli(*args, **kw)
        assert rc == 0, "%s -> %d: %s" % (" ".join(args), rc, out[-800:])
        return out

    def events(self, iid=None):
        model.EVENTS = self.path
        return [e for e in model.read() if not iid or e.get("id") == iid]

    def world(self):
        model.EVENTS = self.path
        return model.replay(model.read())

    def file(self, iid, *more, **kw):
        return self.cli("file", iid, "--for", "BENCH", "--title", "a ticket of an ordered set",
                        "--not-now", "independent: a selftest filing", *more, **kw)


def OTHER_FILED(led):
    """OTHER, filed once on `led` (a predecessor with no cycle)."""
    if OTHER not in led.world().items:
        led.ok("file", OTHER, "--for", "BENCH", "--title", "the acts", "--not-now", "independent: a selftest filing")
    return OTHER


def _parked(w, iid):
    import list_home as LH
    return LH.parked(w.items, w.items[iid], time.time())


def t_a_filed_ticket_carries_its_order_in_one_act():
    led = Led()
    led.ok("file", FIRST, "--for", "BENCH", "--title", "the table", "--not-now", "independent: a selftest filing")
    rc, out = led.file(LATER, "--blocked-on", FIRST, "--wait-until", AHEAD, "--wait-reason", WAIT_WHY)
    assert rc == 0, out[-800:]
    evs = led.events(LATER)
    assert [e["event"] for e in evs] == ["file", "block", "wait"], [e["event"] for e in evs]
    shards = {e.get("seat") for e in evs}
    assert shards == {"BENCH"}, ("one seat's shard, so one publish lands all three", shards)
    w = led.world()
    it = w.items[LATER]
    assert it.blocked and it.blocked_on == FIRST and it.wait_until, (it.blocked, it.blocked_on, it.wait_until)
    why = _parked(w, LATER)
    assert why, "list_home.parked reads the new ticket as offerable"
    # a block alone parks too, and the default reason names the order (a missing reason is a fault of form)
    rc, out = led.file(OTHER, "--blocked-on", FIRST)
    assert rc == 0, out[-800:]
    w = led.world()
    assert w.items[OTHER].blocked and "follows %s" % FIRST in (w.items[OTHER].blocked_reason or ""), \
        w.items[OTHER].blocked_reason
    assert _parked(w, OTHER)
    # the publish lands the files the command wrote: every event above is in the one ledger file of this seat
    assert all(e.get("seat") == "BENCH" for e in led.events())


def t_the_order_is_the_same_as_block_and_wait_write():
    a, b = Led(), Led()
    for led in (a, b):
        led.ok("file", FIRST, "--for", "BENCH", "--title", "the table", "--not-now", "independent: a selftest filing")
        led.ok("file", OTHER, "--for", "BENCH", "--title", "the acts", "--not-now", "independent: a selftest filing")
    a.ok("file", LATER, "--for", "BENCH", "--title", "t", "--not-now", "independent: a selftest filing",
         "--blocked-on", FIRST, "--blocked-on", OTHER, "--block-until", "built", "--block-reason", "store order",
         "--wait-until", AHEAD, "--wait-reason", WAIT_WHY)
    b.ok("file", LATER, "--for", "BENCH", "--title", "t", "--not-now", "independent: a selftest filing")
    b.ok("block", LATER, "--on", FIRST, "--on", OTHER, "--until", "built", "--reason", "store order")
    b.ok("wait", LATER, "--until", AHEAD, "--reason", WAIT_WHY)
    keep = ("event", "id", "on", "also_on", "until", "reason", "kind", "lift_at")
    for verb in ("block", "wait"):
        ea = [{k: e.get(k) for k in keep} for e in a.events(LATER) if e["event"] == verb]
        eb = [{k: e.get(k) for k in keep} for e in b.events(LATER) if e["event"] == verb]
        assert ea == eb and len(ea) == 1, (verb, ea, eb)
    ia, ib = a.world().items[LATER], b.world().items[LATER]
    for f in ("blocked", "blocked_on", "blocked_until", "blocked_kind", "blocked_reason", "wait_until", "wait_reason"):
        assert getattr(ia, f) == getattr(ib, f), (f, getattr(ia, f), getattr(ib, f))


def t_a_refused_order_writes_nothing():
    led = Led()
    led.ok("file", FIRST, "--for", "BENCH", "--title", "the table", "--not-now", "independent: a selftest filing")
    # a cycle: FIRST is blocked on LATER (not filed yet); LATER filed blocked on FIRST would close it
    led.ok("block", FIRST, "--on", LATER, "--reason", "made for the cycle case")
    n = len(led.events())
    cases = ((("--blocked-on", LATER), "itself"),
             (("--blocked-on", FIRST), "cycle"),
             (("--wait-until", "next tuesday", "--wait-reason", WAIT_WHY), "not a date"),
             (("--wait-until", "2020-01-01", "--wait-reason", WAIT_WHY), "not ahead"))
    for more, want in cases:
        rc, out = led.file(LATER, *more)
        assert rc != 0, (more, "accepted", out[-400:])
        assert want in out, (more, want, out[-400:])
        assert len(led.events()) == n, (more, "wrote an event", led.events()[n:])
    assert LATER not in led.world().items
    # the model's own refusal of the order: a seat that may not block another seat's item (a file event alone would
    # stand, and its order would not; measured on the first build of this door)
    rc, out = led.cli("file", LATER, "--for", "BENCH", "--title", "t", "--blocked-on", OTHER_FILED(led),
                      seat="FOUNDRY", unit=None)
    assert rc != 0 and "Nothing was written" in out, (rc, out[-400:])
    assert LATER not in led.world().items, "the file event stood without its order"
    n = len(led.events())
    # --wait-until with no reason is returned at once with its repair, and writes nothing
    rc, out = led.file(LATER, "--wait-until", AHEAD)
    assert rc != 0 and "--wait-reason" in out and len(led.events()) == n, (rc, out[-300:])


# The promises of RIMMANDRAKE_ASK_ORDER_AT_FILING_WHEN_FACTS_SUSPECT_ONE on the same page: their tests live in
# selftest_order_signals.py (the shape checks of that item name it) and run here too, so the page has one tests file.
import selftest_order_signals as OS  # noqa: E402


def t_the_replay_counts_each_signal_and_its_true_orders():
    OS.t_the_replay_counts_each_signal_and_its_true_orders()


def t_a_suspected_order_is_returned_to_the_filer():
    OS.t_a_suspected_order_is_returned_to_the_filer()


def t_the_owner_and_conductor_file_with_a_note():
    OS.t_the_owner_and_conductor_file_with_a_note()


def t_file_prints_the_order_that_holds():
    OS.t_file_prints_the_order_that_holds()


def t_a_set_files_with_its_order_as_one_act():
    OS.t_a_set_files_with_its_order_as_one_act()


def t_a_run_with_an_unordered_set_is_held_at_its_end():
    OS.t_a_run_with_an_unordered_set_is_held_at_its_end()


def main():
    tests = (t_a_filed_ticket_carries_its_order_in_one_act, t_the_order_is_the_same_as_block_and_wait_write,
             t_a_refused_order_writes_nothing, t_the_replay_counts_each_signal_and_its_true_orders,
             t_a_suspected_order_is_returned_to_the_filer, t_the_owner_and_conductor_file_with_a_note,
             t_file_prints_the_order_that_holds, t_a_set_files_with_its_order_as_one_act,
             t_a_run_with_an_unordered_set_is_held_at_its_end)
    bad = 0
    try:
        for t in tests:
            try:
                t()
                print("PASS %s" % t.__name__)
            except Exception as e:  # noqa: BLE001 - each test reports its own failure
                bad += 1
                print("FAIL %s: %s: %s" % (t.__name__, type(e).__name__, e))
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
        shutil.rmtree(OS.TMP, ignore_errors=True)
    print("%d of %d pass" % (len(tests) - bad, len(tests)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
