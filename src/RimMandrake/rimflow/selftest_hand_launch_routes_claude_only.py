#!/usr/bin/env python3
"""A hand launch (detached_helper.py launch, with no --model) is offered only models that its launcher starts.

Danger guarded: the work router named a Gemini model for a direct worker, and the launcher, which starts only Claude
runs, refused it: `refused: model 'gemini-4-neon-high' is not one of fable, opus, sonnet` (Archmagi, 1:33 PM PST
2026-12-13). The Conductor had to state `--model sonnet` by hand. Item
RIMMANDRAKE_REPAIR_ROUTER_MODEL_ITS_LAUNCHER_REFUSES_AND_CODEX_BURST; boundary page
design/specs/2026-12-01-work-router/boundary.md, promise hand_launch_is_offered_only_claude.

Runs the real work_router and detached_helper.main against a fake snapshot (Gemini and Codex open, Claude open) and a
fake launcher. Writes no live state.
"""
import io
import os
import sys
from contextlib import redirect_stdout
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import selftest_accept_step_three as S3  # noqa: E402  (sets the throwaway state folders and RM_UNDER_SELFTEST)

DH, R, GL = S3.DH, S3.R, S3.GL


def _launch_with(snap, argv_tail):
    calls = []

    def fake_launch(seat, item, brief, model, *a, **kw):
        calls.append(model)
        return 0, "DETACHED rm-test-unit"

    router_fx = {"router_binds": lambda: True, "router_snapshot": snap, "on_stevedesktop": False,
                 "holds": lambda _m: None, "stops": lambda _s: None}
    with patch.object(DH, "launch", side_effect=fake_launch), \
         patch.object(DH, "OWN_LAUNCH", object()), \
         patch.object(DH, "launch_on_host", side_effect=AssertionError("expected an Archmagi launch")), \
         patch.object(DH, "pool_root", return_value=S3._TMP), \
         patch.object(DH, "state_dir", return_value=S3._TMP), \
         patch.object(DH, "item_held", return_value=None), \
         patch.object(DH, "order_hold", return_value=(None, None)), \
         patch.object(DH, "hand_park_hold", return_value=(None, {}, {})), \
         patch.object(DH, "hand_off_pass", return_value=(None, {})), \
         patch.object(DH, "hand_order_pass", return_value=(None, {})), \
         patch.object(DH, "hand_game_mods", return_value=(None, {})), \
         patch.object(DH, "hand_load_hold", return_value=(None, None, {})), \
         patch.object(DH, "HAND_ROUTER_FX", router_fx):
        rc = DH.main(["launch", "--seat", "CONDUCTOR", "--item", "RIMMANDRAKE_TEST_HAND_NO_MODEL",
                      "--brief", "A known job.", "--budget-usd", "60"] + argv_tail)
    return rc, calls


def _gemini_world():
    """Claude open on Archmagi only, Gemini open on Archmagi: the router's unordered Sonnet-class offline rule names
    Gemini for an offer that permits it (the reading of 2026-12-13)."""
    snap = S3._snapshot(claude_steve=False)
    for m in snap["machines"].values():
        m.setdefault("load", 1.0)
        m.setdefault("load_line", 30.0)
    return snap


def t_router_names_gemini_for_a_plain_offer():
    """The stand-in world is the one of the fault: a plain offline offer with no model goes to Gemini."""
    snap = _gemini_world()
    route = R.route_start({"item": "X", "kind": "hand_launch", "needs": "offline"}, snapshot=snap, binds=True,
                          holds=lambda _m: None, stops=lambda _s: None, game_lock=None)
    assert route.get("provider") == "Gemini", route


def t_hand_launch_without_model_is_not_refused_for_its_model():
    rc, calls = _launch_with(_gemini_world(), [])
    assert rc == 0, (rc, calls)
    assert len(calls) == 1 and calls[0] in ("fable", "opus", "sonnet"), calls


def t_hand_launch_request_orders_claude():
    """The request the launcher sends names Claude, so every path of the router (Gemini rule, Codex near a switch,
    a read-only Gemini-first read) stays off for it."""
    seen = []

    def ask(req):
        seen.append(req)
        return R.route_start(req, snapshot=_gemini_world(), binds=True, holds=lambda _m: None, stops=lambda _s: None)

    with patch.object(DH, "HAND_ROUTER_FX", {"router_binds": lambda: True, "on_stevedesktop": False, "router_route": ask}):
        args = DH.argparse.Namespace(item="X", host=None, resume=None, model=None, effort=None, despite_off=None,
                                     ordered_fix=None, despite_load=None, by_program=None)
        out = DH.route_hand_launch(args, {}, model_stated=False)
    assert seen and seen[0].get("provider_order") == "claude", seen
    assert out["ok"] and out["route"]["provider"] == "Claude", out


def t_a_stated_gemini_model_is_refused_by_the_router_with_its_reason():
    """A stated non-Claude model stays a refusal (the launcher cannot start it), and the refusal names why."""
    model = "gemini-4-neon-high"
    stdout = io.StringIO()
    with redirect_stdout(stdout):
        rc, calls = _launch_with(_gemini_world(), ["--model", model])
    assert rc != 0 and not calls, (rc, calls)
    diagnostic = stdout.getvalue().lower()
    assert model in diagnostic and "belongs to gemini" in diagnostic and "ordered provider claude" in diagnostic, diagnostic


def main():
    for name, fn in sorted(globals().items()):
        if name.startswith("t_") and callable(fn):
            fn()
            print("ok", name)
    print("PASS selftest_hand_launch_routes_claude_only")


if __name__ == "__main__":
    main()
