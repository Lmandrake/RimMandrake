#!/usr/bin/env python3
"""A launch of a model that has its own weekly meter (Fable) starts on an account that has room on that meter.

Danger guarded: 2026-12-24 5:58 PM PST `detached_helper.py launch --model fable` chose account steven, whose Fable week
stood at 0% left while its whole week stood at 17%; the run ended at once: "You've hit your Fable limit" (unit
rm-detached-bench-rimmandrake-bring-the-expert-offers-and-1798163507). Line
RIMMANDRAKE_A_FABLE_LAUNCH_GOES_TO_AN_ACCOUNT_THAT_HAS; promise a_model_with_its_own_meter_goes_where_that_meter_has_room
of design/specs/2026-12-01-work-router/boundary.md.

The real detached_helper.main and work_router run against a fake snapshot and a fake launcher; the launcher's own binding
runs against given levels. No live meter, login or vault is read.
"""
import io
import os
import subprocess
import sys
from contextlib import redirect_stdout
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import selftest_accept_step_three as S3  # noqa: E402  (sets the throwaway state folders and RM_UNDER_SELFTEST)

DH, R, RH, HQ = S3.DH, S3.R, S3.RH, __import__("hand_queue")
sys.path.insert(0, os.path.join(HERE, os.pardir, "Utils"))
import account_route as AR  # noqa: E402

FABLE = {"steven": 0.0, "system": 81.0, "lukas": 10.0}
WEEK = {"steven": 17.0, "system": 87.0, "lukas": 37.0}


def _world(fable=None, week=None, vaults=("lukas", "steven", "system")):
    """Archmagi on steven, as at the fault; SteveDesktop at its account's line, so Archmagi is the only host."""
    snap = S3._snapshot(claude_steve=False, arch_account="steven", steve_account="lukas")
    for name, left in dict(WEEK, **(week or {})).items():
        pct = dict(FABLE, **(fable or {})).get(name)
        snap["accounts"][name] = dict(state="MEASURED", left=left, stale=False, periods=[], session={}, provider="Claude",
                                      line=1.0, model_weeks={} if pct is None else {"Fable": {"pct_left": pct}})
    for m in snap["machines"].values():
        m.update(load=1.0, load_line=30.0)
    snap["machines"][R.ARCH]["vaults"] = list(vaults)
    return snap


def _launch(snap, *tail):
    """-> (rc, [(model, env)], stdout) of the real command line."""
    calls, out = [], io.StringIO()

    def fake_launch(seat, item, brief, model, *a, **kw):
        calls.append((model, dict(kw.get("env") or {})))
        return 0, "DETACHED rm-test-unit"

    fx = {"router_binds": lambda: True, "router_snapshot": snap, "on_stevedesktop": False,
          "holds": lambda _m: None, "stops": lambda _s: None}
    with patch.object(DH, "launch", side_effect=fake_launch), patch.object(DH, "OWN_LAUNCH", object()), \
         patch.object(DH, "launch_on_host", side_effect=AssertionError("expected an Archmagi launch")), \
         patch.object(DH, "pool_root", return_value=S3._TMP), patch.object(DH, "state_dir", return_value=S3._TMP), \
         patch.object(DH, "item_held", return_value=None), patch.object(DH, "order_hold", return_value=(None, None)), \
         patch.object(DH, "hand_park_hold", return_value=(None, {}, {})), \
         patch.object(DH, "hand_off_pass", return_value=(None, {})), \
         patch.object(DH, "hand_order_pass", return_value=(None, {})), \
         patch.object(DH, "hand_game_mods", return_value=(None, {})), \
         patch.object(DH, "hand_load_hold", return_value=(None, None, {})), \
         patch.object(DH, "HAND_ROUTER_FX", fx), redirect_stdout(out):
        rc = DH.main(["launch", "--seat", "CONDUCTOR", "--item", "RIMMANDRAKE_TEST_MODEL_ACCOUNT",
                      "--brief", "A known job.", "--budget-usd", "60", *tail])
    return rc, calls, out.getvalue()


def _picked(snap, model):
    rc, calls, out = _launch(snap, "--model", model)
    assert rc == 0 and len(calls) == 1, (rc, calls, out)
    return calls[0][1].get("RM_PICKED_ACCOUNT")


def t_a_fable_launch_goes_to_the_account_with_fable_room():
    assert _picked(_world(), "fable") == "system"


def t_an_opus_launch_stays_on_the_live_account():
    assert _picked(_world(), "opus") == "steven"


def t_a_fable_launch_stays_on_a_live_account_with_fable_room():
    assert _picked(_world(fable={"steven": 5.0}), "fable") == "steven"


def t_an_unmeasured_fable_meter_is_no_refusal():
    assert _picked(_world(fable={"steven": None}), "fable") == "steven", "the live account's meter is unread"
    everywhere = _world(fable={"steven": 0.0, "system": None, "lukas": 0.0})
    assert _picked(everywhere, "fable") == "system", "another account's meter is unread, the others are measured empty"


def t_another_account_needs_its_whole_week_and_a_login_here():
    assert _picked(_world(week={"system": 1.0}), "fable") == "lukas", "system stands at its line"
    assert _picked(_world(vaults=("lukas", "steven")), "fable") == "lukas", "system has no usable login on the machine"


def t_no_fable_room_anywhere_refuses_and_names_each_percent():
    rc, calls, out = _launch(_world(fable={"system": 0.0, "lukas": 1.0}), "--model", "fable")
    assert rc == 2 and not calls, (rc, calls, out)
    for want in ("steven 0%", "system 0%", "lukas 1%", "Fable"):
        assert want in out, (want, out)
    assert not HQ.capacity_wait(out), "a week meter is no wait that machine room ends: " + out


# ---------------------------------------------------------------- the launcher binds the run to that account
def _levels(fable=None):
    return {a: {"left": WEEK[a], "line": 1.0, "model_weeks": {} if p is None else {"Fable": {"pct_left": p}}}
            for a, p in dict(FABLE, **(fable or {})).items()}


def _bind(model, picked, live="steven", fable=None, usable=lambda a: True):
    real = RH.bind_account
    with patch.object(RH, "bind_account", side_effect=lambda p: real(p, lambda: live)):
        return DH.bind_run_account(model, picked, levels=_levels(fable), usable=usable)


def t_the_launcher_binds_the_run_to_the_picked_account():
    assert _bind("claude-fable-5-2", "system") == ("system", "system", None)
    # no router asked (SteveDesktop, a continuation, a resume after a stop): the launcher finds the same account
    assert _bind("fable", None) == ("system", "system", None)
    assert _bind("fable", "steven") == ("system", "system", None)


def t_the_launcher_leaves_every_other_launch_as_it_was():
    assert _bind("opus", "steven") == ("steven", None, None)
    assert _bind("fable", "system", live="system") == ("system", None, None)
    account, alone, why = _bind("opus", "system")
    assert account is None and alone is None and "live account steven is not the picked account system" in why, why


def t_the_launcher_refuses_with_each_percent():
    account, alone, why = _bind("fable", None, fable={"system": 0.0, "lukas": 0.0})
    assert account is None and alone is None and "system 0%" in why and "lukas 0%" in why and "steven 0%" in why, why
    _, _, why = _bind("fable", None, usable=lambda a: a == "steven")
    assert "system 81%" in why and "no usable login" in why, why


def t_a_meter_that_cannot_be_read_refuses_nothing():
    real = RH.bind_account
    with patch.object(RH, "bind_account", side_effect=lambda p: real(p, lambda: "steven")), \
         patch.object(AR, "levels_for", side_effect=OSError("no meter")):
        assert DH.bind_run_account("fable", "steven") == ("steven", None, None)


def t_the_unit_carries_the_account_of_its_run():
    env = DH.run_account_env({"RM_RUN_ACCOUNT": "steven", "RM_X": "1"}, "system")
    assert env == {"RM_RUN_ACCOUNT": "system", "RM_X": "1"}, env
    assert DH.run_account_env({"RM_RUN_ACCOUNT": "steven", "RM_X": "1"}, None) == {"RM_X": "1"}, "a carried pick is dropped"


def t_a_host_launch_of_a_metered_model_passes_the_pick_to_the_host():
    """The host's login is lukas and the pick is system: the host's own launcher binds the run to system's vault."""
    seen = []

    def fake_ssh(argv, **_kw):
        seen.append(argv[-1])
        return subprocess.CompletedProcess(argv, 0, "DETACHED rm-test-host-unit\n", "")

    def facts(host, item, picked):
        return dict(reachable=True, claude="2", account="lukas", picked_account=picked, push=True, launcher=True,
                    clone="~/rm/runs/clones/T.det", free_gb=9)

    def go(model):
        args = DH.argparse.Namespace(host="SteveDesktop", item="RIMMANDRAKE_TEST_MODEL_ACCOUNT_HOST", model=model,
                                     budget_usd=5.0, seat="BENCH", next_act_owner=None, effort=None)
        with patch.object(DH, "write_record"), patch.object(DH, "_journal_detached_start"), \
             patch.object(AR, "levels_for", side_effect=lambda m, now=None: _levels() if "fable" in m else None), \
             redirect_stdout(io.StringIO()):
            return DH._launch_on_host(args, "brief", {"RM_PICKED_ACCOUNT": "system"}, fake_ssh, facts)
    assert go("fable") == 0 and len(seen) == 1 and "RM_PICKED_ACCOUNT=system" in seen[0], seen
    assert go("opus") == 2 and len(seen) == 1, "a model with no meter of its own keeps the login rule"


def main():
    for name, fn in sorted(globals().items()):
        if name.startswith("t_") and callable(fn):
            fn()
            print("ok", name)
    print("PASS selftest_model_account")


if __name__ == "__main__":
    main()
