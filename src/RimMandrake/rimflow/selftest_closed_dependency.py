#!/usr/bin/env python3
"""Unit tests for the promises of design/specs/2026-12-07-one-decider/closed_dependency_boundary.md.

Item: RIMMANDRAKE_CLEAR_BLOCK_ON_FINISHED_TICKET_BY_PROGRAM.
One test function per stated promise, plus stays-green checks for valid blocks and waits. Never writes live state.
"""
import atexit
import contextlib
import io
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.abspath(os.path.join(HERE, ".."))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, SRC, os.path.join(SRC, "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

os.environ["RM_UNDER_SELFTEST"] = "1"
_TMP = tempfile.mkdtemp(prefix="rm-unit-closed-dep-")
atexit.register(lambda: shutil.rmtree(_TMP, ignore_errors=True))
os.environ["RM_CONTROL_DB"] = os.path.join(_TMP, "control.db")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(_TMP, "state")
os.environ["RM_LIST_DISPATCH_DIR"] = os.path.join(_TMP, "ld")
os.environ["RM_WORK_BUNDLE_DIR"] = os.path.join(_TMP, "wb")
os.environ["RM_HANDOFF_JOURNAL"] = os.path.join(_TMP, "handoffs.jsonl")
os.environ["RM_CONDUCTOR_LOG"] = os.path.join(_TMP, "conductor.log")

import handoff_record as HR  # noqa: E402
import list_dispatch as LD  # noqa: E402
import model as LM  # noqa: E402
import start_check as SC  # noqa: E402

NOW = LM.epoch("2026-12-07T18:00:00Z")
CFG = {"enabled": True, "seat": "BENCH"}


def _world(evs):
    op = LD.Openings()
    w = LM.replay(evs, observe=op.observe)
    open_ = {i: x for i, x in w.items.items() if x.state not in LD.CLOSED}
    return w, open_, op


def _file(iid, ts="2026-12-06T00:00:00Z", tsn=1, needs="offline", **extra):
    ev = {"seat": "BENCH", "event": "file", "id": iid, "for": "BENCH", "title": iid,
          "kind": "task", "needs": needs, "ts": ts, "tsn": tsn}
    ev.update(extra)
    return ev


def t_block_on_closed_item_is_cleared():
    """Promise: block_on_closed_item_is_cleared."""
    evs = [
        _file("P_DONE", tsn=1),
        {"seat": "BENCH", "event": "close", "id": "P_DONE", "sha": "0123456789", "noCode": "done",
         "reason": "done", "ts": "2026-12-06T06:00:00Z", "tsn": 2},
        _file("P_OPEN", tsn=3),
        _file("C_READY", tsn=4),
        {"seat": "BENCH", "event": "block", "id": "C_READY", "on": "P_DONE", "kind": "item",
         "reason": "follows P_DONE", "ts": "2026-12-06T01:00:00Z", "tsn": 5},
        _file("C_STILL_OPEN", tsn=6),
        {"seat": "BENCH", "event": "block", "id": "C_STILL_OPEN", "on": "P_OPEN", "kind": "item",
         "reason": "follows P_OPEN", "ts": "2026-12-06T01:00:00Z", "tsn": 7},
    ]
    w, open_, op = _world(evs)
    bw = LD.block_wait_scan(w, open_, op, NOW)
    clear_ids = [c["item"] for c in bw["clear"]]
    assert clear_ids == ["C_READY"], f"expected only C_READY in clear, got {bw}"
    assert "P_DONE" in bw["clear"][0]["note"], bw["clear"][0]
    assert bw["dropped"] == [] and bw["no_end"] == [], bw

    # Dry step writes nothing.
    calls = []
    st = {}
    dry = LD.block_wait_step(CFG, st, bw, NOW, fx={"unblock": lambda *a: calls.append(a) or (0, "")}, write=False)
    assert calls == [] and dry["would_unblock"] == ["C_READY"], (calls, dry)

    # Applied step unblocks C_READY with a note naming P_DONE.
    applied = LD.block_wait_step(CFG, st, bw, NOW, fx={"unblock": lambda *a: calls.append(a) or (0, "")}, write=True)
    assert applied["unblocked"] == ["C_READY"], applied
    assert len(calls) == 1 and calls[0][0] == "C_READY" and "P_DONE" in calls[0][2], calls


def t_block_level_is_respected():
    """Promise: block_level_is_respected."""
    evs = [
        _file("P_BUILT", tsn=1),
        {"seat": "BENCH", "event": "claim", "id": "P_BUILT", "ts": "2026-12-06T02:00:00Z", "tsn": 2},
        {"seat": "BENCH", "event": "start", "id": "P_BUILT", "ts": "2026-12-06T03:00:00Z", "tsn": 3},
        {"seat": "BENCH", "event": "implemented", "id": "P_BUILT", "sha": "0123456789", "needs": "bridge",
         "ts": "2026-12-06T05:00:00Z", "tsn": 4,
         "criteria": [{"id": "C1", "level": "L1", "text": "live"}, {"id": "C2", "level": "L2", "text": "live2"}]},
        _file("W_UNTIL_BUILT", tsn=5),
        {"seat": "BENCH", "event": "block", "id": "W_UNTIL_BUILT", "on": "P_BUILT", "until": "built",
         "kind": "item", "reason": "needs built", "ts": "2026-12-06T01:00:00Z", "tsn": 6},
        _file("W_UNTIL_VALIDATED", tsn=7),
        {"seat": "BENCH", "event": "block", "id": "W_UNTIL_VALIDATED", "on": "P_BUILT", "until": "validated",
         "kind": "item", "reason": "needs validated", "ts": "2026-12-06T01:00:00Z", "tsn": 8},
        _file("W_UNTIL_DONE", tsn=9),
        {"seat": "BENCH", "event": "block", "id": "W_UNTIL_DONE", "on": "P_BUILT",
         "kind": "item", "reason": "needs done", "ts": "2026-12-06T01:00:00Z", "tsn": 10},
    ]
    w, open_, op = _world(evs)
    bw = LD.block_wait_scan(w, open_, op, NOW)
    assert [c["item"] for c in bw["clear"]] == ["W_UNTIL_BUILT"], f"only until=built should clear at built: {bw}"
    assert SC.dependency_reading(w, w.items["W_UNTIL_VALIDATED"], NOW)["kind"] == "parked"
    assert SC.dependency_reading(w, w.items["W_UNTIL_DONE"], NOW)["kind"] == "parked"

    # Now P_BUILT reaches `validated`: W_UNTIL_VALIDATED clears, W_UNTIL_DONE still holds.
    evs.append({"seat": "BENCH", "event": "verify", "id": "P_BUILT", "result": "pass", "config": "min-13",
                "level": "L1", "criterion": "C1", "sha": "0123456789", "ts": "2026-12-06T08:00:00Z", "tsn": 9})
    w2, open2, op2 = _world(evs)
    assert w2.items["P_BUILT"].state == "validated"
    bw2 = LD.block_wait_scan(w2, open2, op2, NOW)
    clear2 = sorted(c["item"] for c in bw2["clear"])
    assert clear2 == ["W_UNTIL_BUILT", "W_UNTIL_VALIDATED"], clear2
    assert SC.dependency_reading(w2, w2.items["W_UNTIL_DONE"], NOW)["kind"] == "parked"


def t_dropped_dependency_is_handed_to_the_conductor():
    """Promise: dropped_dependency_is_handed_to_the_conductor."""
    journal = os.path.join(_TMP, "dropped_unit_handoffs.jsonl")
    if os.path.exists(journal):
        os.remove(journal)
    os.environ["RM_HANDOFF_JOURNAL"] = journal

    evs = [
        _file("P_DROPPED", tsn=1),
        {"seat": "BENCH", "event": "drop", "id": "P_DROPPED", "reason": "obsolete",
         "ts": "2026-12-06T04:00:00Z", "tsn": 2},
        _file("P_DROPPED_REL", tsn=3),
        {"seat": "BENCH", "event": "drop", "id": "P_DROPPED_REL", "reason": "not needed",
         "release_dependents": True, "ts": "2026-12-06T04:05:00Z", "tsn": 4},
        _file("C_DEAD_DEP", tsn=5),
        {"seat": "BENCH", "event": "block", "id": "C_DEAD_DEP", "on": "P_DROPPED", "kind": "item",
         "reason": "follows P_DROPPED", "ts": "2026-12-06T05:00:00Z", "tsn": 6},
        _file("C_REL_DEP", tsn=7),
        {"seat": "BENCH", "event": "block", "id": "C_REL_DEP", "on": "P_DROPPED_REL", "kind": "item",
         "reason": "follows P_DROPPED_REL", "ts": "2026-12-06T05:00:00Z", "tsn": 8},
    ]
    w, open_, op = _world(evs)
    bw = LD.block_wait_scan(w, open_, op, NOW)
    assert [c["item"] for c in bw["clear"]] == ["C_REL_DEP"], bw
    assert [d["item"] for d in bw["dropped"]] == ["C_DEAD_DEP"], bw
    assert bw["dropped"][0]["blocker"] == "P_DROPPED", bw["dropped"]

    # Applied pass writes ONE hand-off record to Conductor; second pass writes none.
    unblocked = []
    st = {}
    res1 = LD.block_wait_step(CFG, st, bw, NOW, fx={"unblock": lambda *a: unblocked.append(a) or (0, "")}, write=True)
    assert res1["dropped_handoffs"] == ["C_DEAD_DEP"], res1
    assert [u[0] for u in unblocked] == ["C_REL_DEP"], unblocked
    recs = list(HR.state(HR.read_events(journal)).values())
    assert len(recs) == 1 and recs[0]["to"] == "Conductor" and recs[0]["route_row"] == "dropped-dependency", recs
    assert recs[0]["ticket"] == "C_DEAD_DEP" and "P_DROPPED" in recs[0]["next_act"], recs[0]

    res2 = LD.block_wait_step(CFG, st, bw, NOW + 600, fx={"unblock": lambda *a: (0, "")}, write=True)
    assert res2["dropped_handoffs"] == [], f"second pass must not re-send dropped dependency: {res2}"
    recs2 = list(HR.state(HR.read_events(journal)).values())
    assert len(recs2) == 1 and recs2[0]["repeats"] == 0, recs2


def t_wait_without_end_event_is_shown():
    """Promise: wait_without_end_event_is_shown."""
    evs = [
        _file("B_NO_END", tsn=1),
        {"seat": "BENCH", "event": "block", "id": "B_NO_END", "reason": "legacy block with no lift",
         "ts": "2026-12-06T06:00:00Z", "tsn": 2},
        _file("B_BAD_TIME", tsn=3),
        {"seat": "BENCH", "event": "block", "id": "B_BAD_TIME", "kind": "time", "lift_at": "not-a-date",
         "reason": "bad lift date", "ts": "2026-12-06T12:00:00Z", "tsn": 4},
        _file("W_BAD_DATE", tsn=5),
        {"seat": "BENCH", "event": "wait", "id": "W_BAD_DATE", "until": "never",
         "reason": "bad wait date", "ts": "2026-12-07T06:00:00Z", "tsn": 6},
        # Stays-green cases: valid blocks and waits WITH end events.
        _file("B_OWNER_OK", tsn=7),
        {"seat": "BENCH", "event": "block", "id": "B_OWNER_OK", "kind": "owner", "reason": "owner decides",
         "ts": "2026-12-06T06:00:00Z", "tsn": 8},
        _file("W_FUTURE_OK", tsn=9),
        {"seat": "BENCH", "event": "wait", "id": "W_FUTURE_OK", "until": "2026-12-20T08:00:00Z",
         "reason": "until reset", "ts": "2026-12-06T06:00:00Z", "tsn": 10},
    ]
    w, open_, op = _world(evs)
    bw = LD.block_wait_scan(w, open_, op, NOW)
    rows = [
        {"item": "C_CHAIN", "decision": "chain_stop", "why": "its chain of causes already holds 2 lane runs"},
        {"item": "R_NO_RESUMES", "decision": "routed", "why": "routed to conductor: check it; resumes on: "},
        {"item": "R_HAS_RESUMES", "decision": "routed", "why": "routed to owner: check it; resumes on: owner answers"},
    ]
    facts = {
        "items": {
            "C_CHAIN": {"state": "proposed"},
            "R_NO_RESUMES": {"state": "proposed", "route": {"who": "conductor", "ask": "check it", "resumes": ""}},
            "R_HAS_RESUMES": {"state": "proposed", "route": {"who": "owner", "ask": "check it", "resumes": "owner answers"}},
        }
    }
    ks = {
        "C_CHAIN": ["chain_stop", NOW - 32 * 3600],
        "R_NO_RESUMES": ["routed", NOW - 10 * 3600],
        "R_HAS_RESUMES": ["routed", NOW - 10 * 3600],
    }
    waits = LD.collect_no_end_waits(bw, rows, facts, ks, NOW)
    by_id = {e["item"]: e for e in waits}
    assert set(by_id) == {"B_NO_END", "B_BAD_TIME", "W_BAD_DATE", "C_CHAIN", "R_NO_RESUMES"}, by_id
    assert "B_OWNER_OK" not in by_id and "W_FUTURE_OK" not in by_id and "R_HAS_RESUMES" not in by_id, by_id
    assert abs(by_id["B_NO_END"]["age_s"] - 36 * 3600) < 5, by_id["B_NO_END"]
    assert abs(by_id["C_CHAIN"]["age_s"] - 32 * 3600) < 5, by_id["C_CHAIN"]
    # Oldest first ordering
    assert waits[0]["item"] == "B_NO_END"

    # `_print` shows "no end event" and the formatted age.
    rd = {"pause": {"on": False}, "game_pause": {"on": False}, "items": {}, "counts": {},
          "at": NOW, "at_pac": LD.pac(NOW), "apply": True, "no_end_waits": waits}
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        LD._print(rd)
    out = buf.getvalue()
    assert "no end event" in out and "B_NO_END" in out and "36.0h" in out, out
    assert "C_CHAIN" in out and "32.0h" in out, out
    assert "B_OWNER_OK" not in out and "W_FUTURE_OK" not in out, out


def main():
    tests = [
        t_block_on_closed_item_is_cleared,
        t_block_level_is_respected,
        t_dropped_dependency_is_handed_to_the_conductor,
        t_wait_without_end_event_is_shown,
    ]
    failed = 0
    for fn in tests:
        try:
            fn()
            print("PASS  %s" % fn.__name__)
        except Exception as e:
            failed += 1
            print("FAIL  %s: %s: %s" % (fn.__name__, type(e).__name__, e))
    if failed:
        print("RESULT: FAIL (%d/%d failed)" % (failed, len(tests)))
        return 1
    print("RESULT: PASS (%d/%d passed)" % (len(tests), len(tests)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
