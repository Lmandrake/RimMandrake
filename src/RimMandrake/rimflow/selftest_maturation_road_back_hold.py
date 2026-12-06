#!/usr/bin/env python3
"""selftest_maturation_road_back_hold: the promises of design/specs/2026-11-25-road-back-holds-stage-exit/boundary.md,
one test per promise, each named as the promise is. A mod sent back down a road back does not pass the forward exit of
the stage it was sent to while a repair item of that road back is open
(RIMMANDRAKE_HOLD_MOD_AT_ROAD_BACK_STAGE_AND_LET_BUNDLE_BRIEF_START: Explosive Knockback 0.2.0, 2026-11-25 10:00 AM
PST). No game, no network; every file is in a temp root."""
import json
import os
import shutil
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
TMP = tempfile.mkdtemp(prefix="mat_rbhold_")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP, "_dispatcher")
os.environ.pop("RM_ROLE_UNIT", None)
import maturation as M  # noqa: E402

FAILS = []
MOD = "RMod"
DRIVER = "RIMMANDRAKE_DRIVE_RMOD_IN_GAME_VISIT_ONE"
T0 = 1795600000000000000


def check(ok, name, got=""):
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, "" if ok else "  got: %r" % (got,)))
    if not ok:
        FAILS.append(name)


def put(root, rel, data):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(data if isinstance(data, str) else json.dumps(data))


def lines(rows):
    return "".join(json.dumps(r) + "\n" for r in rows)


def ev(k, event, i, **kw):
    return dict({"seat": "BENCH", "event": event, "id": i, "ts": "2026-11-25T15:%02d:00Z" % k, "tsn": T0 + k}, **kw)


def make(name, events, move=None, stage="offline_build"):
    """A fresh root with RMod at `stage`, its newest move `move` (default: in_game -> offline_build by the driver's
    item), and these ledger events on one shard."""
    root = os.path.join(TMP, name)
    shutil.rmtree(root, ignore_errors=True)
    c = "design/concepts/%s/" % MOD
    mv = move if move is not None else {
        "from": "in_game", "to": "offline_build", "at": "2026-11-25T09:58:04-08:00", "by": "BENCH", "item": DRIVER,
        "why": "steward act: road back for RIMMANDRAKE_FIX_RMOD_NAMED_ELSEWHERE_ONE and the scar fault"}
    put(root, c + "version/VERSION.json", {"version": "0.2.0"})
    put(root, c + "version/stage_record.json", {
        "mod": MOD, "version": "0.2.0", "stage": stage, "since": "2026-11-25T09:58:04-08:00",
        "moves": [{"from": "blind_challenge", "to": "in_game", "at": "2026-11-25T06:33:02-08:00"}, mv]})
    put(root, c + "journal.md", "# journal\n")
    put(root, "infrastructure/state/ledger/events/BENCH.jsonl", lines(events))
    return root


BASE = [ev(1, "file", DRIVER, title="visit 1"),
        ev(2, "file", "RIMMANDRAKE_RENAME_RMOD_DEFS_OPEN_ONE", caused_by=DRIVER, needs="deploy", title="rename"),
        ev(3, "file", "RIMMANDRAKE_FIX_RMOD_NAMED_ELSEWHERE_ONE", caused_by="SOMETHING_ELSE_ITEM", title="named"),
        ev(4, "file", "RIMMANDRAKE_FIND_RMOD_SCAR_LIVE_ONLY_ONE", caused_by=DRIVER, needs="game-up", title="live")]


def hold_of(root, to="blind_challenge"):
    e = M.evaluate(root, MOD, to)
    ref = [r for r in e["verdict"]["refusals"] if r["clause"] == "road_back_items"]
    passed = [p["clause"] for p in e["verdict"]["passed"]]
    return ref[0] if ref else None, passed


def t_an_open_repair_item_holds_the_stage_exit():
    r, passed = hold_of(make("open", BASE))
    check(r is not None and "road_back_items" not in passed, "an open item of the road back refuses the forward exit",
          passed)
    obs = (r or {}).get("observed") or ""
    check("RIMMANDRAKE_RENAME_RMOD_DEFS_OPEN_ONE (needs deploy)" in obs,
          "the refusal names the item filed by the move's item with its needs", obs)
    check("RIMMANDRAKE_FIX_RMOD_NAMED_ELSEWHERE_ONE" in obs, "the refusal names the item the move's why names", obs)
    root = make("unit", BASE, move={"from": "in_game", "to": "offline_build", "at": "2026-11-25T09:58:04-08:00",
                                    "unit": "rm-detached-bench-test-unit-1", "why": "road back"})
    import detached_helper as DH
    old = DH.read_record
    DH.read_record = lambda u: {"item": DRIVER} if u == "rm-detached-bench-test-unit-1" else None
    try:
        r, _ = hold_of(root)
    finally:
        DH.read_record = old
    check(r is not None and "RIMMANDRAKE_RENAME_RMOD_DEFS_OPEN_ONE" in (r.get("observed") or ""),
          "a move that names only its run's unit finds the item through the run record", r)


def t_closed_or_dropped_items_do_not_hold():
    done = BASE + [ev(5, "close", "RIMMANDRAKE_RENAME_RMOD_DEFS_OPEN_ONE"),
                   ev(6, "drop", "RIMMANDRAKE_FIX_RMOD_NAMED_ELSEWHERE_ONE")]
    r, passed = hold_of(make("closed", done))
    check(r is None and "road_back_items" in passed, "with each offline item closed or dropped the clause passes", r)
    superseded = BASE + [ev(5, "supersede", "RIMMANDRAKE_RENAME_RMOD_DEFS_OPEN_ONE"),
                         ev(6, "drop", "RIMMANDRAKE_FIX_RMOD_NAMED_ELSEWHERE_ONE")]
    r, passed = hold_of(make("superseded", superseded))
    check(r is None and "road_back_items" in passed, "a superseded repair does not hold", r)
    reopened = done + [ev(7, "live", "RIMMANDRAKE_RENAME_RMOD_DEFS_OPEN_ONE", result="broken")]
    r, _ = hold_of(make("reopened", reopened))
    check(r is not None and "RIMMANDRAKE_RENAME_RMOD_DEFS_OPEN_ONE" in (r.get("observed") or ""),
          "a reopened item holds again", r)
    # an offline item that reaches done by a verify pass, with no close event (the ledger's own fold
    # reads it done), does not hold
    v = "RIMMANDRAKE_FIX_RMOD_VERIFIED_DONE_ONE"
    verified = done + [ev(8, "file", v, caused_by=DRIVER, title="verified", kind="task", **{"for": "BENCH"}),
                       ev(9, "implemented", v, sha="b" * 40, needs="offline",
                          criteria=[{"id": "c1", "text": "it works", "level": "L0"}]),
                       ev(10, "verify", v, sha="b" * 40, result="pass", level="L0", config="x", evidence="e")]
    r, passed = hold_of(make("verified", verified))
    check(r is None and "road_back_items" in passed, "an item done by a verify pass, with no close, does not hold", r)


def t_the_fold_runs_only_when_an_item_could_end_by_it():
    """The ledger's own fold (model.replay over the whole ledger, seconds on the live one) runs only for an item that
    is not ended by a close, drop or supersede line and has a verify, implemented or live line: only those three verbs
    end an item in the fold with no close line. `./pipe show <mod at in_game>` read 3.5 s on every call while it ran
    for every open item (tip_red-20261205212252, 2026-12-06)."""
    import model as MO
    real, calls = MO.replay, []

    def counted(*a, **kw):
        calls.append(1)
        return real(*a, **kw)
    MO.replay = counted
    try:
        root = make("fold_skip", BASE)
        M._FOLDS.clear()
        ended = M.ledger_ended(root, ["RIMMANDRAKE_RENAME_RMOD_DEFS_OPEN_ONE", "RIMMANDRAKE_FIND_RMOD_SCAR_LIVE_ONLY_ONE"])
        check(ended == set() and not calls, "open items with no verify, implemented or live line need no fold",
              {"ended": ended, "folds": len(calls)})
        v = "RIMMANDRAKE_FIX_RMOD_VERIFIED_DONE_ONE"
        verified = BASE + [
            ev(8, "file", v, caused_by=DRIVER, title="verified", kind="task", **{"for": "BENCH"}),
            ev(9, "implemented", v, sha="b" * 40, needs="offline",
               criteria=[{"id": "c1", "text": "it works", "level": "L0"}]),
            ev(10, "verify", v, sha="b" * 40, result="pass", level="L0", config="x", evidence="e")]
        root = make("fold_needed", verified)
        M._FOLDS.clear()
        ended = M.ledger_ended(root, [v, "RIMMANDRAKE_RENAME_RMOD_DEFS_OPEN_ONE"])
        check(ended == {v} and len(calls) == 1, "an item with a verify line still gets the fold, and ends by it",
              {"ended": ended, "folds": len(calls)})
        calls.clear()
        root = make("fold_explicit_close", verified + [ev(11, "close", v)])
        M._FOLDS.clear()
        ended = M.ledger_ended(root, [v])
        check(ended == {v} and not calls, "an explicitly closed item needs no fold even with verification events",
              {"ended": ended, "folds": len(calls)})
        # an item closed in the legacy head file (ledger/events.jsonl, read by the fold, not by the shard scan) is
        # ended: five such items read open on the live ledger when the gate looked at the shards alone
        h = "RIMMANDRAKE_FIX_RMOD_CLOSED_IN_HEAD_ONE"
        root = make("fold_head", BASE)
        put(root, "infrastructure/state/ledger/events.jsonl", lines([
            ev(11, "file", h, caused_by=DRIVER, title="old", kind="task", ts="2026-09-20T10:00:00Z", **{"for": "BENCH"}),
            ev(12, "close", h, sha="c" * 12, ts="2026-09-20T11:00:00Z")]))   # the head file's era: before the close gate
        M._FOLDS.clear()
        ended = M.ledger_ended(root, [h])
        check(ended == {h}, "an item closed in the legacy head file reads ended", {"ended": ended})
    finally:
        MO.replay = real


def t_a_live_only_item_does_not_hold_an_offline_stage():
    live_id = "RIMMANDRAKE_FIND_RMOD_SCAR_LIVE_ONLY_ONE"
    closes = [ev(5, "close", "RIMMANDRAKE_RENAME_RMOD_DEFS_OPEN_ONE"),
              ev(6, "close", "RIMMANDRAKE_FIX_RMOD_NAMED_ELSEWHERE_ONE")]
    for needs in ("game-up", "bridge"):
        events = BASE[:-1] + [dict(BASE[-1], needs=needs)]
        r, passed = hold_of(make("live_only", events + closes))
        check(r is None and "road_back_items" in passed, f"an item that needs {needs} does not hold offline", r)
        r, _ = hold_of(make("open_names_live", events))
        obs = (r or {}).get("observed", "")
        check(live_id in obs.partition("Stage 6 work")[2],
              f"the refusal names the item that needs {needs} as Stage 6 work", r)
    for later, stage, exit_to in (("pre_human", "in_game", "pre_human"), ("his_walk", "pre_human", "his_walk")):
        mv = {"from": later, "to": stage, "at": "2026-11-25T09:58:04-08:00", "item": DRIVER, "why": "back"}
        r, _ = hold_of(make(stage, BASE + closes, move=mv, stage=stage), to=exit_to)
        check(r is not None and live_id in (r.get("observed") or ""), f"a live-only item holds at {stage}", r)


def t_an_item_that_cannot_be_read_holds_and_says_could_not_look():
    root = make("unread", BASE)
    shutil.rmtree(os.path.join(root, "infrastructure/state/ledger/events"))
    r, _ = hold_of(root)
    check(r is not None and "could not look" in (r.get("observed") or ""), "a ledger that cannot be read holds: could "
          "not look", r)
    root = make("unit_unread", BASE, move={"from": "in_game", "to": "offline_build", "unit": "rm-gone-unit",
                                           "at": "2026-11-25T09:58:04-08:00", "why": "road back"})
    import detached_helper as DH
    old = DH.read_record
    DH.read_record = lambda u: None
    try:
        r, _ = hold_of(root)
    finally:
        DH.read_record = old
    check(r is not None and "could not look" in (r.get("observed") or "") and "rm-gone-unit" in r["observed"],
          "a run record that cannot be read for the move's item holds: could not look", r)


def t_a_forward_move_or_another_stage_holds_nothing():
    mv = {"from": "preflight", "to": "offline_build", "at": "2026-11-25T09:58:04-08:00", "item": DRIVER}
    r, passed = hold_of(make("forward", BASE, move=mv))
    check(r is None and "road_back_items" not in passed, "a record that came forward has no road-back clause", passed)
    r, passed = hold_of(make("moved_on", BASE, stage="blind_challenge"), to="in_game")
    check(r is None and "road_back_items" not in passed, "a record at another stage has no road-back clause",
          (r, passed))
    mv = {"from": "in_game", "to": "offline_build", "at": "2026-11-25T09:58:04-08:00", "why": "a Problem he saw"}
    root = make("hand", BASE, move=mv)
    shutil.rmtree(os.path.join(root, "infrastructure/state/ledger/events"))
    r, passed = hold_of(root)
    check(r is None and "road_back_items" in passed, "a hand road back that names no item reads nothing and holds "
          "nothing", r)


def t_advance_writes_the_item_of_the_run_that_moves():
    import detached_helper as DH
    item = "RIMMANDRAKE_MOVE_RMOD_TEST_ITEM_ONE"
    for env, expected in (({"RM_ROLE_UNIT": "rm-unit-x"}, item), ({}, None)):
        root = make("advance", [])
        # Isolate move persistence from exit checks and refusal accounting.
        allowed = {"ok": True, "revision": ("offline_build", "0.2.0", 2), "verdict": {"passed": []}}
        with (patch.dict(os.environ, env),
              patch.object(DH, "read_record", side_effect=lambda unit: {"item": item} if unit == "rm-unit-x" else None),
              patch.object(M, "evaluate", return_value=allowed),
              patch.object(M, "tag_new_since"),
              patch.object(M.RC, "submit", return_value={"errors": []})):
            res = M.advance(root, MOD, "preflight", "BENCH", "fixture move")
        path = os.path.join(root, f"design/concepts/{MOD}/version/stage_record.json")
        with open(path, encoding="utf-8") as f:
            moves = json.load(f)["moves"]
        check(res["ok"] and len(moves) == 3 and "item" in moves[-1] and moves[-1]["item"] == expected,
              f"advance persists item {expected!r} on the new move", moves[-1])


def main():
    try:
        for t in (t_an_open_repair_item_holds_the_stage_exit, t_closed_or_dropped_items_do_not_hold,
                  t_a_live_only_item_does_not_hold_an_offline_stage,
                  t_an_item_that_cannot_be_read_holds_and_says_could_not_look,
                  t_a_forward_move_or_another_stage_holds_nothing, t_advance_writes_the_item_of_the_run_that_moves,
                  t_the_fold_runs_only_when_an_item_could_end_by_it):
            try:
                t()
            except Exception as e:  # noqa: BLE001  a crash is a FAIL of that test, the others still run
                check(False, "%s raised" % t.__name__, "%s: %s" % (type(e).__name__, e))
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    print("selftest_maturation_road_back_hold: %s (%d failed)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
