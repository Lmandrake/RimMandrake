#!/usr/bin/env python3
"""selftest_judge_loop_launch_room.py: a judge loop that cannot look is never launched, and one that ends with no look
is a stopped launch (RIMMANDRAKE_FIX_JUDGE_LOOP_LAUNCHES_THAT_CANNOT_LOOK_PIN_CLOSED).

Ignition, 2026-12-10 6:31-7:14 PM PST: the tick launched five card-look loops; each made a pool clone on Archmagi, found
Archmagi over its load line (the loop pinned a blind cycle look to its own machine) while SteveDesktop had room, and ended
`wait`, looks [], spend 0. The tick had asked the router with no pin and read room.

Offline: fake snapshot, fake router, a temporary records folder. No model call, no network, no game.

    python3 src/RimMandrake/rimflow/selftest_judge_loop_launch_room.py
"""
import json
import os
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import selftest_step_three as S3       # noqa: E402  (sets the selftest control store and gives the fake snapshot)
import judge_beside as JB              # noqa: E402
import maturation_dispatch as MD       # noqa: E402
import pipeline_control as PC          # noqa: E402
import work_router as R                # noqa: E402

ARCH, STEVE = S3.ARCH, S3.STEVE
FAILS = []
SHA = "a" * 40


def check(cond, what):
    print("%s  %s" % ("PASS" if cond else "FAIL", what))
    if not cond:
        FAILS.append(what)


class Stop(Exception):
    """Raised once the look has passed its room question: nothing after it is under test."""


def _closed_archmagi(why):
    snap = S3._snapshot(arch_load_open=False)
    snap["machines"][ARCH]["load_why"] = why
    return snap


def _routing_fx(snap, seen):
    def route(req):
        seen.append(req)
        return R.route_start(req, snapshot=snap, binds=True, holds={}, stops="", game_lock={})
    return {"router_binds": lambda: True, "router_route": route}


def _loop_asks(fx):
    """-> ("started" | "waited: <why>") as the judge loop's own first room question answers it."""
    with patch.object(JB, "_local_machine", return_value=ARCH), \
            patch.object(JB, "look_inputs", side_effect=Stop("room question passed")):
        try:
            JB.look("/nonexistent", "Ignition", "blind_round", SHA, "opus", None, cycle=1, router_fx=fx)
        except Stop:
            return "started"
        except JB.RouteWait as exc:
            return "waited: %s" % exc
    return "ended without asking"


def _tick_asks(fx):
    """-> (rc, text, unit) of the tick's launch of the card look, with every start (clone, unit) recorded as a call."""
    starts = []
    with patch.object(JB, "_local_machine", return_value=ARCH), \
            patch.object(MD.RC, "git_head", lambda root: SHA), \
            patch.object(MD.subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=0)), \
            patch.object(JB, "built_or_refuse", lambda *a, **k: None), \
            patch.object(JB, "dry_room_or_refuse", lambda *a, **k: starts.append("dry room")), \
            patch.object(JB, "look_store", lambda: tempfile.mkdtemp(prefix="look-store-")):
        import control as C
        with patch.object(C, "launch_unit", lambda *a, **k: starts.append("unit") or SimpleNamespace(returncode=0)):
            rc, text, unit = MD.launch_card_look("/nonexistent", "Ignition", "opus", 1, 1000, S3.NOW, router_fx=fx)
    return rc, text, unit, starts


def t_the_loop_does_not_pin_a_cycle_look_to_its_machine():
    seen = []
    snap = _closed_archmagi("class C start line: load 19.2241 >= 0.88 x machine line 17.5")
    got = _loop_asks(_routing_fx(snap, seen))
    check(got == "started", "a blind cycle look with Archmagi over its load line and SteveDesktop open starts its judge on "
          "SteveDesktop (got %s)" % got)
    pins = (seen[0] if seen else {}).get("pins")
    check(pins == {}, "the cycle look's route request pins no machine (pins %r)" % (pins,))


def t_the_tick_asks_the_question_the_loop_asks():
    for why in ("class C start line: load 19.2241 >= 0.88 x machine line 17.5",
                "waiting behind class A mod:Pyrelands:0.1.0: the host has a free Claude slot and its live plan account has room"):
        loop_seen, tick_seen = [], []
        snap = _closed_archmagi(why)
        loop = _loop_asks(_routing_fx(snap, loop_seen))
        rc, text, unit, starts = _tick_asks(_routing_fx(snap, tick_seen))
        check(bool(loop_seen) and bool(tick_seen) and loop_seen[0] == tick_seen[0],
              "tick and loop send the router one request (%s)" % ("same" if loop_seen == tick_seen else
                                                                  "tick %r vs loop %r" % (tick_seen, loop_seen)))
        check((loop == "started") == (unit is not None), "the tick launches exactly when the loop would start (tick unit %s; "
              "loop %s)" % (unit, loop))
    # both machines closed: the loop waits, so the tick launches nothing, starts no clone or unit, and words the wait
    both = S3._snapshot(arch_load_open=False, steve_load_open=False)
    seen = []
    rc, text, unit, starts = _tick_asks(_routing_fx(both, seen))
    check(unit is None and not starts and text.startswith(MD.M.WAIT_MARK) and "load line" in text,
          "no room anywhere: the tick makes no clone, starts no unit, and returns the wait with its reason (%s, %s)" % (starts, text))


def t_a_wait_with_no_look_is_a_stopped_launch():
    wait = {"kind": "judge_loop", "look_kind": "blind_round", "cause": "wait", "looks": [], "unit": "rm-card-look-ignition-1-aa",
            "why": "pinned machine Archmagi is closed", "spend_tokens": 0}
    with tempfile.TemporaryDirectory(prefix="launch-room-") as root:
        rec = os.path.join(root, MD.LOOK_RECORD % "Ignition")
        os.makedirs(os.path.dirname(rec))
        ends = [wait,
                dict(wait, unit="rm-card-look-ignition-1-bb"),
                dict(wait, unit="rm-card-look-ignition-1-cc", cause="validated", looks=["LOOK-1"])]
        with open(rec, "w", encoding="utf-8") as fh:
            fh.write("".join(json.dumps(e) + "\n" for e in ends))
        entry = lambda u: {"visit_id": "1.0#1", "program_look": True, "unit": u, "at": 1.0}      # noqa: E731
        state = {"blind_auto": [entry("rm-card-look-ignition-1-aa"), entry("rm-card-look-ignition-1-bb"),
                                entry("rm-card-look-ignition-1-cc")]}
        ctx = SimpleNamespace(root=root, _imp=lambda: None, stage=lambda mod: "blind_challenge",
                              facts=lambda mod, kind: {"version": "1.0", "visit_first": 1}, mstate=lambda mod: state,
                              cfg=lambda: {"blind_auto_cycles_per_visit": 2})
        got = PC.m_blind_visit(ctx, "Ignition")
        check(got == (1, 2), "./pipe counts the visit's looks without the two stopped launches (got %r)" % (got,))

    check(MD.stopped_launch(wait), "a loop that ended on a wait with no look is a stopped launch")
    check(not MD.stopped_launch(dict(wait, looks=["LOOK-1"])), "a wait after a look is not a stopped launch")
    check(not MD.stopped_launch(dict(wait, cause="validated")), "a validated end is not a stopped launch")
    check(not MD.stopped_launch(None), "no end record is not a stopped launch")


def main():
    for fn in (t_the_loop_does_not_pin_a_cycle_look_to_its_machine, t_the_tick_asks_the_question_the_loop_asks,
               t_a_wait_with_no_look_is_a_stopped_launch):
        try:
            fn()
        except Exception as exc:  # noqa: BLE001
            check(False, "%s raised %s: %s" % (fn.__name__, type(exc).__name__, exc))
    print("\n%s" % ("%d FAILED" % len(FAILS) if FAILS else "all passed"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
