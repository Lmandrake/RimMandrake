#!/usr/bin/env python3
"""selftest: the ticket lane clears its own stop on an alarm item whose ring ended by itself
(RIMMANDRAKE_CLEAR_LANE_STOP_WHEN_ALARM_RING_ENDS_WITH_NO_FIX;
page design/specs/2026-11-23-list-dispatch/boundary.md).

Failure that happened on 2026-12-07 19:02Z to 19:46Z on OPS_WORKER_CLONE_POOL_RESTORE_HMOQ_PBAL:
disk.pool_breach rang for a stranded Codex clone. No code changed, so no new guard existed to show red;
the reading-settled alarm item hit a stale-guard close refusal, had a prior close_fix attempt still in
state.json, and emitted stopped + NEEDS CONDUCTOR instead of waiting/clearing once the item was done
and ops_watch read it clear.

This selftest checks:
1. A done alarm item with a clear reading clears its lane stop (attempts moved to cleared as auto,
   close_refused and told removed), leaves no stop, launches nothing, and emits no need line;
   chain_depth still counts the cleared runs while chain_grant ignores the auto-clear.
2. A done alarm item without ops_watch's clear reading (e.g. sweep kept while metric still over line)
   keeps its lane stop until ops_watch reads it clear.
3. End-to-end gather + dry tick + applied tick: gather reports done+clear alarm items in
   alarm_clear_done, dry tick writes nothing to state.json, applied tick clears the stop on disk
   with no stop row, no launch, and no need line; non-alarm done items are untouched.
4. A reading-settled alarm item whose plain close hits a stale-guard refusal (`is not the test shown
   failing`) enters alarm_clear_wait (no close-fix run, no stop, no need line) even with a prior
   close_fix attempt or close_handoff, and closes --ring-class true-reading once ops_watch clears;
   a non-reading-settled alarm item still takes the close_fix route.
5. After auto-clear, a later ring on the same alarm item starts fresh without inheriting the old
   close_fix stop.

    python3 src/RimMandrake/rimflow/selftest_list_dispatch_alarm_stop_clear.py
"""
import contextlib
import json
import os
import shutil
import sys
import tempfile
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
sys.path[:0] = [HERE, UTILS]

TMP = tempfile.mkdtemp(prefix="selftest_ld_alarm_stop_clear_")
os.environ["RM_OPS_WATCH_DIR"] = os.path.join(TMP, "ops")
os.environ["RM_HANDOFF_JOURNAL"] = os.path.join(TMP, "handoffs.jsonl")
os.environ["RIMFLOW_LEDGER"] = os.path.join(TMP, "events.jsonl")
open(os.environ["RIMFLOW_LEDGER"], "w").close()
os.environ["RM_UNDER_SELFTEST"] = "1"
for _k, _d in (("RM_LIST_DISPATCH_DIR", "ld"), ("RM_WORK_BUNDLE_DIR", "bundles"), ("RM_DISPATCHER_STATE", "state")):
    os.environ[_k] = os.path.join(TMP, _d)
    os.makedirs(os.environ[_k], exist_ok=True)

import list_dispatch as LD  # noqa: E402
import list_effect as LE  # noqa: E402
import model  # noqa: E402
model.EVENTS = os.environ["RIMFLOW_LEDGER"]

FAILS = []
ID = "OPS_ALARM_STOP_CLEAR_TEST"
CLEAR_TEXT = "ops_watch: cleared at 2026-12-07T20:20:00Z (disk.pool_breach now 0)"
STALE_GUARD_REFUSAL = (
    "close refused (a guard): close: %s has not earned its close at 05428b7e36: "
    "guard src/RimMandrake/rimflow/selftest_codex_lane.py at 05428b7e36 is not the test shown failing "
    "(or is not committed there, nor at a pass recorded on top of it since the red; the red version grown by "
    "added lines only counts): show the new one red with `rimflow guard %s`" % (ID, ID)
)

FILED = {"event": "file", "id": ID, "for": "BENCH", "title": "Ops alarm CLONE_POOL_BREACH", "kind": "task"}
PASS1 = {"event": "verify", "id": ID, "sha": "abcdef1", "level": "L0", "result": "pass", "config": "c", "evidence": "e"}
CLOSED = {"event": "close", "id": ID, "sha": "abcdef1", "live": "hook=wired_one.py"}
GUARD = {"event": "guard", "id": ID, "test": "src/RimMandrake/rimflow/selftest_codex_lane.py",
         "testHash": "1" * 64, "redExit": 1}
BROKEN = {"seat": "RUNNER", "event": "live", "id": ID, "result": "broken", "detail": "disk.pool_breach = 1"}
KEPT = {"seat": "RUNNER", "event": "live", "id": ID, "result": "kept", "detail": "sweep: running again"}
CLEARED = {"seat": "RUNNER", "event": "note", "id": ID, "text": CLEAR_TEXT}
TRUE_CLOSE = {"event": "close", "id": ID, "sha": "abcdef1", "noCode": "cleared", "ringClass": "true-reading"}

CFG = {
    "enabled": True,
    "max_live": 2,
    "max_chain_depth": 2,
    "max_runs_per_item": 2,
    "max_never_started": 2,
    "sonnet_cap_usd": 5,
    "opus_cap_usd": 12,
    "seat": "BENCH",
    "codex_lane": {"enabled": False},
}


def check(ok, msg):
    print(("ok    " if ok else "FAIL  ") + msg)
    if not ok:
        FAILS.append(msg)


def build_item(*evs):
    w = model.World()
    for i, e in enumerate(evs):
        ts = "2026-12-07T19:%02d:%02dZ" % (i // 60, i % 60)
        model._apply(dict({"ts": ts, "tsn": i + 1, "seat": "BENCH"}, **e), i, w, True)
    return w.items[ID]


def stopped_state(t0, ring_n=1):
    return {
        "items": {
            ID: {
                "attempts": [
                    {
                        "at": t0 - 86400,
                        "unit": "u-old-fix",
                        "model": "sonnet",
                        "cap": 50.0,
                        "kind": "close_fix",
                        "failed": None,
                    }
                ],
                "close_refused": {
                    "fp": ["cmd:python3 x.py", 7],
                    "why": STALE_GUARD_REFUSAL,
                    "at": t0 - 600,
                    "ring_n": ring_n,
                },
                "told": [1, 7],
            }
        }
    }


def t_done_alarm_item_with_clear_reading_clears_stop_in_decide():
    t0 = 1_796_674_000.0
    x = build_item(FILED, PASS1, CLOSED, BROKEN, CLEARED, TRUE_CLOSE, BROKEN, KEPT, CLEARED)
    af = LD.alarm_facts(x)
    check(x.state == "done" and af.get("alarm") is True and af.get("ring_clear") is True,
          "fixture item is done with alarm_facts ring_clear True (%s, %s)" % (x.state, af))

    st = stopped_state(t0, ring_n=af["ring_n"])
    it = {
        "state": x.state,
        "blocked": False,
        "effect": "cmd:python3 x.py",
        "verdict": "holds",
        "depth": 0,
        "waits_on": [],
        "out": "HOLDS",
        "title": x.title,
        "events": len(x.history),
    }
    it.update(af)
    facts = {"items": {ID: it}, "runs": {ID: {"ended": ["u-old-fix"]}}, "other_live": 0}

    closes, needs, launched = [], [], []
    fx = {
        "close": lambda *a, **k: closes.append(a) or (0, "closed"),
        "need": lambda text, now: needs.append(text) or "log",
        "launch": lambda *a, **k: launched.append(a[0]) or (0, "", "u-new"),
    }
    rows, launches = LD.decide(dict(CFG), st, facts, t0)
    LD.execute(dict(CFG), st, rows, launches, facts, t0, fx=fx)

    r = rows[0]
    s = st["items"][ID]
    check(r["decision"] == "closed" and not r.get("need") and not launches and not launched and not needs and not closes,
          "done+clear alarm item reads closed with no launch, no need, no close (%s, launches=%s, needs=%d)"
          % (r["decision"], launches, len(needs)))
    check(s.get("attempts") == [] and "close_refused" not in s and "told" not in s,
          "done+clear alarm item clears attempts, close_refused, and told (%s)" % s)
    cleared = s.get("cleared") or []
    check(len(cleared) == 1 and cleared[0].get("auto") is True
          and [a.get("unit") for a in cleared[0].get("attempts") or []] == ["u-old-fix"],
          "prior attempts are preserved under cleared with auto=True (%s)" % cleared)
    check(LD.chain_depth("CHILD", {"CHILD": ID}.get, st) == 1,
          "chain_depth still counts auto-cleared attempts")
    check(LD.chain_grant(s, []) is None,
          "auto-clear is not a hand chain_grant")


def t_done_alarm_item_without_clear_reading_keeps_stop():
    t0 = 1_796_674_000.0
    # Sweep `kept` put the reading-settled item back to done, but ops_watch has NOT noted it clear yet.
    x = build_item(FILED, PASS1, CLOSED, BROKEN, CLEARED, TRUE_CLOSE, BROKEN, KEPT)
    af = LD.alarm_facts(x)
    check(x.state == "done" and af.get("alarm") is True and af.get("ring_clear") is False,
          "fixture item is done by sweep kept with ring_clear False (%s, %s)" % (x.state, af))

    st = stopped_state(t0, ring_n=af["ring_n"])
    it = {
        "state": x.state,
        "blocked": False,
        "effect": "cmd:python3 x.py",
        "verdict": "holds",
        "depth": 0,
        "waits_on": [],
        "out": "HOLDS",
        "title": x.title,
        "events": len(x.history),
    }
    it.update(af)
    facts = {"items": {ID: it}, "runs": {ID: {"ended": ["u-old-fix"]}}, "other_live": 0}
    rows, launches = LD.decide(dict(CFG), st, facts, t0)
    s = st["items"][ID]
    check(rows[0]["decision"] == "closed" and not launches and not rows[0].get("need"),
          "done alarm without clear reading still launches nothing (%s)" % rows[0]["decision"])
    check(len(s.get("attempts") or []) == 1 and "close_refused" in s and "told" in s,
          "done alarm without ops_watch clear note does NOT clear stop prematurely (%s)" % s)


def t_gather_and_tick_clear_stop_for_done_alarm_item_and_dry_tick_writes_nothing():
    t0 = 1_796_674_000.0
    other_id = "PLAIN_DONE_ITEM_NO_ALARM"
    evs_clear = [
        dict(FILED, ts="2026-12-07T18:00:00Z", tsn=1, seat="BENCH"),
        dict(PASS1, ts="2026-12-07T18:01:00Z", tsn=2, seat="BENCH"),
        dict(CLOSED, ts="2026-12-07T18:02:00Z", tsn=3, seat="BENCH"),
        dict(BROKEN, ts="2026-12-07T18:03:00Z", tsn=4),
        dict(CLEARED, ts="2026-12-07T18:03:30Z", tsn=5),
        dict(TRUE_CLOSE, ts="2026-12-07T18:04:00Z", tsn=6, seat="BENCH"),
        dict(BROKEN, ts="2026-12-07T19:24:00Z", tsn=7),
        dict(KEPT, ts="2026-12-07T19:48:00Z", tsn=8),
        dict(CLEARED, ts="2026-12-07T20:20:00Z", tsn=9),
        {"seat": "BENCH", "ts": "2026-12-07T18:00:00Z", "tsn": 10, "event": "file",
         "id": other_id, "for": "BENCH", "title": "plain task", "kind": "task"},
        {"seat": "BENCH", "ts": "2026-12-07T18:01:00Z", "tsn": 11, "event": "verify",
         "id": other_id, "sha": "abcdef1", "level": "L0", "result": "pass", "config": "c", "evidence": "e"},
        {"seat": "BENCH", "ts": "2026-12-07T18:02:00Z", "tsn": 12, "event": "close",
         "id": other_id, "sha": "abcdef1"},
    ]
    evs_unclear = [e for e in evs_clear if e.get("tsn") != 9]

    def run_gather(evs, st):
        with contextlib.ExitStack() as es:
            es.enter_context(mock.patch.object(LE, "_world", lambda observe=None: model.replay(evs, observe=observe)))
            es.enter_context(mock.patch.object(LD, "safe_bundle_inbox", lambda now: {}))
            es.enter_context(mock.patch.object(LD, "safe_close_inbox", lambda now: ({}, {})))
            es.enter_context(mock.patch.object(LD, "filing_handoffs", lambda items: {}))
            es.enter_context(mock.patch.object(LD, "_runs_kept", lambda *a, **k: ({}, None)))
            es.enter_context(mock.patch.object(LD, "_pool", lambda: None))
            es.enter_context(mock.patch.object(LD, "load_now", lambda: type("P", (), {"ok": True, "value": 1.0})()))
            es.enter_context(mock.patch.object(LD, "host_facts", lambda *a, **k: {}))
            es.enter_context(mock.patch.object(LD, "old_facts", lambda *a, **k: {}))
            es.enter_context(mock.patch.object(LD, "_paused", lambda now=None: None))
            es.enter_context(mock.patch.object(LD, "_mods", lambda: []))
            es.enter_context(mock.patch.object(LD, "pause_reading", lambda *a, **k: {"on": False, "held": 0}))
            es.enter_context(mock.patch.object(LD, "game_pause_reading", lambda *a, **k: {"on": False, "held": 0}))
            return LD.gather(st, now=t0, load_lag_s=90, run_many=lambda *a, **k: ({}, {}))

    st_init = stopped_state(t0, ring_n=2)
    st_init["items"][other_id] = {"attempts": [{"at": t0 - 100, "unit": "u-plain", "failed": None}], "told": [1, 3]}

    facts_unclear = run_gather(evs_unclear, st_init)
    check(ID not in (facts_unclear.get("alarm_clear_done") or {}),
          "gather omits done alarm item without ops_watch clear note from alarm_clear_done (%s)"
          % facts_unclear.get("alarm_clear_done"))

    facts_clear = run_gather(evs_clear, st_init)
    acd = facts_clear.get("alarm_clear_done") or {}
    check(ID in acd and other_id not in acd,
          "gather marks done+clear alarm item in alarm_clear_done and ignores plain done item (%s)" % acd)

    # Full tick test (dry vs applied) writing to an isolated RM_LIST_DISPATCH_DIR
    tick_dir = os.path.join(TMP, "tick_test")
    os.makedirs(tick_dir, exist_ok=True)
    state_path = os.path.join(tick_dir, "state.json")
    with open(state_path, "w", encoding="utf-8") as fh:
        json.dump(st_init, fh)

    needs, launched = [], []
    fx = {
        "facts": lambda st: run_gather(evs_clear, st),
        "account": lambda: (True, ""),
        "need": lambda text, now: needs.append(text) or "log",
        "launch": lambda *a, **k: launched.append(a[0]) or (0, "", "u-new"),
        "reap_chore": lambda st, now, fx: [],
        "bundle_waits": lambda rows, facts, now: None,
        "mod_builds_only": lambda: (False, "test"),
    }

    with mock.patch.dict(os.environ, {"RM_LIST_DISPATCH_DIR": tick_dir}):
        LD.tick(dict(CFG), apply=False, fx=fx, now=t0)
        after_dry = json.load(open(state_path, encoding="utf-8"))
        check(len((after_dry["items"][ID]).get("attempts") or []) == 1 and "close_refused" in after_dry["items"][ID],
              "dry tick writes nothing to state.json")

        # --only for a different item does not clear ID's stop
        LD.tick(dict(CFG), apply=True, fx=fx, now=t0, only=["UNRELATED_ITEM"])
        after_only_other = json.load(open(state_path, encoding="utf-8"))
        check(len((after_only_other["items"][ID]).get("attempts") or []) == 1
              and "close_refused" in after_only_other["items"][ID],
              "--only for another item leaves done alarm stop untouched")

        rd = LD.tick(dict(CFG), apply=True, fx=fx, now=t0)
        after_apply = json.load(open(state_path, encoding="utf-8"))

    s_after = after_apply["items"][ID]
    check(s_after.get("attempts") == [] and "close_refused" not in s_after and "told" not in s_after,
          "applied tick clears done+clear alarm item stop in state.json (%s)" % s_after)
    check(len(after_apply["items"][other_id].get("attempts") or []) == 1,
          "applied tick leaves plain non-alarm done item state untouched")
    check(ID not in rd.get("items", {}) and not rd.get("launched") and not needs and not launched,
          "applied tick leaves no stopped row, launches nothing, and writes no need line (items=%s, needs=%d)"
          % (list(rd.get("items", {}).keys()), len(needs)))


def t_reading_settled_alarm_with_stale_guard_refusal_waits_and_closes_not_stops():
    t0 = 1_796_674_000.0
    # Reading-settled alarm with an older guard on record, reopened by a new ring.
    evs = [FILED, PASS1, CLOSED, BROKEN, GUARD, CLEARED, TRUE_CLOSE, BROKEN]
    x = build_item(*evs)
    af = LD.alarm_facts(x)
    check(x.state == "ready" and x.reading_settled is True and af.get("guard_owed") is False
          and af.get("reading_settled") is True,
          "reading-settled alarm fixture reports reading_settled=True and guard_owed=False (%s)" % af)

    closes, needs, launched = [], [], []

    def fake_close(iid, text, why, ring_class=None):
        closes.append({"ring_class": ring_class, "text": text})
        if ring_class == "true-reading":
            cur = build_item(*evs)
            if model.ring_unclear(cur):
                return 1, "close refused (a guard): close: %s" % model.ring_unclear(cur)
            return 0, "closed"
        return 1, STALE_GUARD_REFUSAL

    fx = {
        "close": fake_close,
        "need": lambda text, now: needs.append(text) or "log",
        "launch": lambda *a, **k: launched.append(a[0]) or (0, "", "u-new"),
    }

    def step(st, now, with_handoff=False):
        cur = build_item(*evs)
        f = {
            "state": cur.state,
            "blocked": False,
            "effect": "cmd:python3 x.py",
            "verdict": "holds",
            "depth": 0,
            "waits_on": [],
            "out": "HOLDS",
            "title": cur.title,
            "events": len(cur.history),
        }
        f.update(LD.alarm_facts(cur))
        facts = {"items": {ID: f}, "runs": {ID: {"ended": ["u-old-fix"]}}, "other_live": 0}
        if with_handoff:
            facts["close_handoffs"] = {
                ID: {
                    "key": "k-stale-guard",
                    "to": "list_dispatch",
                    "ticket": ID,
                    "kind": "close refused (a guard)",
                    "evidence": STALE_GUARD_REFUSAL,
                    "at": "2026-12-07T19:27:07Z",
                    "close_episode": 0,
                }
            }
        rows, launches = LD.decide(dict(CFG), st, facts, now)
        LD.execute(dict(CFG), st, rows, launches, facts, now, fx=fx)
        return rows[0], launches

    # Even with an old close_fix attempt in state, stale-guard refusal on reading-settled alarm waits (no stop, no launch).
    st = {"items": {ID: {"attempts": [{"at": t0 - 86400, "unit": "u-old-fix", "model": "sonnet", "cap": 50.0,
                                       "kind": "close_fix", "failed": None}]}}}
    r1, l1 = step(st, t0)
    check(r1["decision"] == "alarm_clear_wait" and not closes and not needs and not launched,
          "first tick sends no plain close while the settled alarm rings (%s)" % r1["decision"])
    # A stale-guard refusal that another closer (list_effect, a run) left on record waits the same.
    st["items"][ID]["close_refused"] = {"fp": ["cmd:python3 x.py", len(build_item(*evs).history)], "at": t0,
                                        "why": STALE_GUARD_REFUSAL}

    r2, l2 = step(st, t0 + 600)
    check(r2["decision"] == "alarm_clear_wait" and not needs and not launched and not l2,
          "reading-settled alarm with stale-guard refusal waits instead of stopping or launching close_fix "
          "(%s, needs=%d, launched=%s)" % (r2["decision"], len(needs), launched))

    # The inbox alone supplies the refusal, even with an older close-fix attempt.
    handoff_state = stopped_state(t0)
    del handoff_state["items"][ID]["close_refused"], handoff_state["items"][ID]["told"]
    close_count = len(closes)
    r2h, l2h = step(handoff_state, t0 + 900, with_handoff=True)
    check(r2h["decision"] == "alarm_clear_wait" and not r2h.get("need") and not needs
          and not launched and not l2h and len(closes) == close_count,
          "a handoff without a stored refusal waits with no close, launch, or need (%s, needs=%d, launched=%s)"
          % (r2h["decision"], len(needs), launched))

    # Once ops_watch clears, the lane closes --ring-class true-reading (bypassing stale guard) with no stop and no need.
    evs.append(CLEARED)
    r3, l3 = step(st, t0 + 1200)
    check(r3["decision"] == "closed_by_check" and closes[-1]["ring_class"] == "true-reading"
          and CLEAR_TEXT in closes[-1]["text"] and not needs and not launched,
          "once ops_watch clears, reading-settled alarm closes --ring-class true-reading with no need line "
          "(%s, class=%s, needs=%d)" % (r3["decision"], closes[-1]["ring_class"], len(needs)))

    # Negative check: a non-reading-settled alarm item (guard_owed=False, reading_settled=False) with a stale-guard
    # refusal still takes the close_fix route (not swallowed by alarm_clear_wait).
    st_fix = {"items": {ID: {"close_refused": {"fp": ["cmd:python3 x.py", 5], "why": STALE_GUARD_REFUSAL,
                                               "at": t0 - 300, "ring_n": 1}}}}
    f_fix = {
        "state": "ready",
        "blocked": False,
        "effect": "cmd:python3 x.py",
        "verdict": "holds",
        "depth": 0,
        "waits_on": [],
        "out": "HOLDS",
        "title": "Ops alarm",
        "events": 5,
        "alarm": True,
        "ring_clear": False,
        "ring_n": 1,
        "guard_owed": False,
        "reading_settled": False,
    }
    rows_fix, launches_fix = LD.decide(dict(CFG), st_fix, {"items": {ID: f_fix}, "runs": {}, "other_live": 0}, t0)
    check(rows_fix[0]["decision"] == "launch" and rows_fix[0].get("kind") == "close_fix" and launches_fix == [ID],
          "non-reading-settled alarm item with stale-guard refusal still launches close_fix (%s, %s)"
          % (rows_fix[0]["decision"], rows_fix[0].get("kind")))


def t_after_auto_clear_a_later_ring_does_not_inherit_old_close_fix_stop():
    t0 = 1_796_674_000.0
    evs = [FILED, PASS1, CLOSED, BROKEN, CLEARED, TRUE_CLOSE, BROKEN, KEPT, CLEARED]
    x_done = build_item(*evs)
    st = stopped_state(t0, ring_n=x_done.live_repeats)
    f_done = {
        "state": x_done.state,
        "blocked": False,
        "effect": "cmd:python3 x.py",
        "verdict": "holds",
        "depth": 0,
        "waits_on": [],
        "out": "HOLDS",
        "title": x_done.title,
        "events": len(x_done.history),
        **LD.alarm_facts(x_done),
    }
    LD.decide(dict(CFG), st, {"items": {ID: f_done}, "runs": {}, "other_live": 0}, t0)

    # New ring arrives later; state has no leftover attempts or close_refused, so even if a new refusal occurs it
    # starts fresh instead of stopping on the old close_fix run.
    evs.append(BROKEN)
    x_new = build_item(*evs)
    f_new = {
        "state": x_new.state,
        "blocked": False,
        "effect": "cmd:python3 x.py",
        "verdict": "holds",
        "depth": 0,
        "waits_on": [],
        "out": "HOLDS",
        "title": x_new.title,
        "events": len(x_new.history),
        **LD.alarm_facts(x_new),
    }
    rows, launches = LD.decide(dict(CFG), st, {"items": {ID: f_new}, "runs": {}, "other_live": 0}, t0 + 3600)
    check(rows[0]["decision"] == "alarm_clear_wait" and not rows[0].get("need") and not launches
          and st["items"][ID].get("attempts") == [] and "close_refused" not in st["items"][ID],
          "later ring after auto-clear waits for its own clear with no inherited stop (%s, %s)"
          % (rows[0]["decision"], st["items"][ID]))


def main():
    try:
        for fn in (
            t_done_alarm_item_with_clear_reading_clears_stop_in_decide,
            t_done_alarm_item_without_clear_reading_keeps_stop,
            t_gather_and_tick_clear_stop_for_done_alarm_item_and_dry_tick_writes_nothing,
            t_reading_settled_alarm_with_stale_guard_refusal_waits_and_closes_not_stops,
            t_after_auto_clear_a_later_ring_does_not_inherit_old_close_fix_stop,
        ):
            try:
                fn()
            except Exception as e:  # noqa: BLE001
                check(False, "%s died: %s: %s" % (fn.__name__, type(e).__name__, e))
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    print("selftest_list_dispatch_alarm_stop_clear: %s" % ("FAIL %d" % len(FAILS) if FAILS else "PASS"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
