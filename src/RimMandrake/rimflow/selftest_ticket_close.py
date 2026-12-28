#!/usr/bin/env python3
"""selftest for ticket_close.py: one check per tickets_* promise of design/specs/2026-12-27-stop-idle-machinery/boundary.md.
Offline: stand-in tickets and calls, a temporary folder; no live ledger, store or unit."""
import os
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ticket_close as T  # noqa: E402

FAILS = []


def check(ok, msg):
    print(("ok    " if ok else "FAIL  ") + msg)
    if not ok:
        FAILS.append(msg)


def ticket(effect=None, state="ready", rang=0, note=None, kept=None, other=True, live=None, history=()):
    return types.SimpleNamespace(effect=effect, state=state, live_repeats=rang, ring_clear_note=note, ring_kept=kept,
                                 ring_other=other, live=live, history=list(history), lease=None)


def beat(tickets, answers, d, rc=0, holders=dict, said="refused: no evidence"):
    closed, told = [], []
    rd = T.one_pass(True, types.SimpleNamespace(items=tickets), lambda texts: {t: (answers[t], "out") for t in texts}, holders,
                    lambda iid, text, why, publish, **extra: (closed.append((iid, extra)), (rc, said))[1],
                    lambda text, now: told.append(text), 1000.0, d)
    return {i: r["decision"] for i, r in rd["tickets"].items()}, closed, told


def t_tickets_close_only_when_done(d):
    got, closed, _ = beat({"DONE": ticket("a"), "NOT": ticket("b"), "BLIND": ticket("c"), "PLAIN": ticket(),
                           "OLD": ticket("a", state="done")}, {"a": "holds", "b": "fails", "c": "unmeasured"}, d)
    check(got == {"DONE": "closed", "NOT": "open", "BLIND": "blind"}, "only a check that holds closes its ticket: %s" % got)
    check(closed == [("DONE", {})], "one close, with no alarm words")


def t_tickets_an_alarm_closes_on_its_clear_reading(d):
    clear, ringing = ("ts", "ops_watch: cleared at 5"), ticket("a", rang=2)
    got, closed, _ = beat({"CLEAR": ticket(rang=1, note=clear), "RINGS": ringing, "SWEEP": ticket(rang=1, kept=("t", "ok"),
                           other=False, live="unit=x"), "FAILS": ticket("b", rang=1, note=clear)},
                          {"a": "holds", "b": "fails"}, d)
    check(got == {"CLEAR": "closed", "SWEEP": "closed", "FAILS": "open", "RINGS": "open"}, "an alarm that still rings, or a "
          "check that fails, keeps its ticket open: %s" % got)
    check(dict(closed) == {"CLEAR": {"ring_class": "true-reading", "live": T.ALARM_ONCE_LINE},
                           "SWEEP": {"ring_class": "true-reading"}}, "the ring is closed as a true reading: %s" % closed)


def t_tickets_a_run_owns_its_close(d):
    got, closed, _ = beat({"A": ticket("a")}, {"a": "holds"}, d, holders=lambda: {"A": "rm-detached-x"})
    check(got == {"A": "held"} and not closed, "a live run on the ticket: no close")

    leased = ticket("a")
    leased.lease = {"expires": "1970-01-01T00:17:00Z"}
    got, closed, _ = beat({"A": leased}, {"a": "holds"}, d)
    check(got == {"A": "held"} and not closed, "a live lease alone owns the close")

    def torn():
        raise OSError("store gone")
    got, closed, _ = beat({"A": ticket("a")}, {"a": "holds"}, d, holders=torn)
    check(got == {"A": "blind"} and not closed, "a run store that cannot be read: no close")


def t_tickets_a_refused_close_is_said_once(d):
    one = {"A": ticket("a")}
    got, closed, told = beat(one, {"a": "holds"}, d, rc=2)
    check(got == {"A": "refused"} and len(closed) == len(told) == 1 and "no evidence" in told[0], "a refusal is told: %s" % told)
    got, closed, told = beat(one, {"a": "holds"}, d, rc=2)
    check(got == {"A": "refused"} and not closed and not told, "the unchanged ticket is not sent or told again")
    got, closed, told = beat(one, {"a": "unmeasured"}, d)
    check(got == {"A": "blind"} and not closed and not told, "an unmeasured check is reported as blind")
    got, closed, told = beat(one, {"a": "holds"}, d, rc=2)
    check(got == {"A": "refused"} and not closed and not told, "a blind pass preserves the unchanged refusal")
    got, closed, told = beat({"A": ticket("a", history=["note"])}, {"a": "holds"}, d)
    check(got == {"A": "closed"}, "a changed ticket is tried again")


def main():
    for t in (t_tickets_close_only_when_done, t_tickets_an_alarm_closes_on_its_clear_reading, t_tickets_a_run_owns_its_close,
              t_tickets_a_refused_close_is_said_once):
        with tempfile.TemporaryDirectory(prefix="selftest_ticket_close_") as d:
            t(d)
    print("%d failure(s)" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
