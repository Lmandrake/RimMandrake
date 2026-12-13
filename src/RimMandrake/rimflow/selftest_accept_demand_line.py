#!/usr/bin/env python3
"""Acceptance test for RIMMANDRAKE_SHOW_ACCOUNT_PLAN_THE_WAITING_WORK.

Runs real demand_line.py, account_plan.py (./acct demand and ./acct status),
and work_router.plan against fakes (fake clock, temporary control.db,
temporary account_plan dir, fake snapshots and fake meter refreshers).
Never reads or writes live state and never runs a real LLM call or probe.
"""
from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
UTILS = HERE.parent / "Utils"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(UTILS))

import account_plan as AP
import control as C
import demand_line as DL
import work_router as WR


NOW = 1796700000.0
RESET_10H = NOW + 10 * 3600.0
RESET_48H = NOW + 48 * 3600.0


@contextlib.contextmanager
def sandbox(*, codex_left=20.0, codex_reset=RESET_48H, codex_burn=1.0,
            codex_ok=True, codex_state="MEASURED", codex_age=10.0, codex_stale=False,
            lukas_left=60.0, lukas_reset=RESET_48H,
            steven_left=80.0, steven_reset=RESET_48H,
            system_left=50.0, system_reset=RESET_48H,
            burn_h=1.0):
    with tempfile.TemporaryDirectory(prefix="rm-accept-demand-") as tmp:
        base = Path(tmp)
        db_path = base / "control.db"
        plan_dir = base / "account_plan"
        switch_dir = base / "switch_plan"
        frame_path = base / "frame.json"
        plan_dir.mkdir(parents=True, exist_ok=True)
        switch_dir.mkdir(parents=True, exist_ok=True)

        C.init(str(db_path))
        plan = AP.first_plan()
        plan["accounts"]["agy"] = {"kind": "meter"}
        plan["steps"].append({"name": "agy", "use": "agy", "leave": 0, "why": "acceptance fixture"})
        env = {
            "RM_CONTROL_DB": str(db_path),
            "RM_ACCOUNT_PLAN_DIR": str(plan_dir),
            "RM_SWITCH_PLAN_DIR": str(switch_dir),
            "RM_ACCOUNT_PLAN_NOW": str(NOW),
            "RM_ACCOUNT_PLAN_FRAME": str(frame_path),
        }

        def claude_row(left, reset):
            if left is None:
                return None
            return {
                "source": "MEASURED",
                "stale": False,
                "week_pct_left": left,
                "week_resets_at": AP.iso(reset),
                "age_min": 5.0,
            }

        rows = {}
        for name, lv, rs in (("lukas", lukas_left, lukas_reset), ("steven", steven_left, steven_reset),
                             ("system", system_left, system_reset)):
            r = claude_row(lv, rs)
            if r is not None:
                rows[name] = r

        codex_reading = {
            "left": codex_left if (codex_ok and not codex_stale) else None,
            "ok": bool(codex_ok and not codex_stale),
            "state": codex_state,
            "reset": codex_reset,
            "reset_passed": False,
            "age_min": codex_age,
            "last_left": codex_left,
            "why": "" if (codex_ok and not codex_stale) else "meter unreadable or stale",
            "burn_h": codex_burn,
        }
        agy_reading = {
            "left": 70.0,
            "ok": True,
            "state": "MEASURED",
            "reset": RESET_48H,
            "reset_passed": False,
            "age_min": 5.0,
            "last_left": 70.0,
            "why": "",
            "burn_h": 0.5,
        }
        frame = {
            "now": NOW,
            "live": "lukas",
            "rows": rows,
            "codex": codex_reading,
            "agy": agy_reading,
            "genai": ["absent", None],
            "notice": None,
            "published": None,
            "runs": [],
            "markers": {},
            "switches": [],
            "series": [],
            "burn_h": burn_h,
            "load": 2.0,
            "ncpu": 14,
        }
        frame_path.write_text(json.dumps(frame), encoding="utf-8")
        with patch.dict(os.environ, env):
            AP.commit(lambda _old: plan, {"by": "selftest", "why": "acceptance fixture", "create": True})
            loaded_plan, _ = AP.load_plan()

            def run_acct(*args):
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rc = AP.main(list(args))
                return rc, buf.getvalue()

            def make_snapshot(*, offers=None, waits=None, whole_jobs=None, codex_line=25.0):
                return {
                    "schema": 1,
                    "at": NOW,
                    "accounts": {
                        "codex": {
                            "provider": "Codex",
                            "state": codex_state,
                            "stale": codex_stale,
                            "left": codex_left if (codex_ok and not codex_stale) else None,
                            "last_left": codex_left,
                            "line": codex_line,
                            "reset": codex_reset,
                            "age_min": codex_age,
                            "why": codex_reading["why"],
                        },
                        "lukas": {"provider": "Claude", "state": "MEASURED", "stale": False, "left": lukas_left,
                                  "line": 1.0, "reset": lukas_reset, "age_min": 5.0, "why": ""},
                        "steven": {"provider": "Claude", "state": "MEASURED", "stale": False, "left": steven_left,
                                   "line": 52.0, "reset": steven_reset, "age_min": 5.0, "why": ""},
                        "system": {"provider": "Claude", "state": "MEASURED", "stale": False, "left": system_left,
                                   "line": 1.0, "reset": system_reset, "age_min": 5.0, "why": ""},
                        "agy": {"provider": "Gemini", "state": "MEASURED", "stale": False, "left": 70.0,
                                "line": 0.0, "reset": RESET_48H, "age_min": 5.0, "why": ""},
                    },
                    "machines": {
                        "Archmagi": {"live_account": "lukas", "load": 2.0, "load_open": True, "free_slots": 2,
                                     "slots_stale": False, "gate": True, "gemini_account": "agy"},
                        "SteveDesktop": {"live_account": "lukas", "load": 2.0, "load_open": True, "free_slots": 2,
                                         "slots_stale": False, "gate": True, "gemini_account": None},
                        "Work Desktop": {"load": 1.0, "load_open": True, "gemini_account": "agy"},
                    },
                    "lanes": {
                        "Claude": {"at": NOW, "ready": len(offers or ()), "running": 0},
                        "Codex": {"states": {}, "tickets": {}, "slots": {"build": 2, "review": 2}},
                        "Outside reviewer": {"open": 0, "tickets": []},
                    },
                    "offers": offers if offers is not None else [],
                    "waits": waits if waits is not None else [],
                    "whole_jobs": whole_jobs if whole_jobs is not None else [],
                    "route_marks": [],
                    "reservations": WR.default_reservations(),
                    "errors": {},
                }

            yield {
                "plan": loaded_plan,
                "frame": frame,
                "plan_dir": plan_dir,
                "run_acct": run_acct,
                "make_snapshot": make_snapshot,
            }


def scenario_probe_empty():
    """No ready ticket and a meter reading 3 hours old -> a new reading is asked for."""
    with sandbox(codex_left=56.0, codex_ok=True, codex_state="MEASURED", codex_age=180.0, codex_stale=False) as ctx:
        snap = ctx["make_snapshot"](offers=[], waits=[])
        asked = []
        reading = DL.timed_pass(
            plan=ctx["plan"],
            frame=ctx["frame"],
            snapshot=snap,
            out_dir=ctx["plan_dir"],
            now=NOW,
            refreshers={"codex": lambda: asked.append("codex")},
        )
        assert asked == ["codex"], f"expected a fresh meter reading to be asked for codex, got {asked}"
        refreshes = [r for r in reading["meter_refreshes"] if r["account"] == "codex"]
        assert len(refreshes) == 1 and refreshes[0]["requested"] is True, refreshes
        assert refreshes[0]["age_min"] == 180.0, refreshes
        rc, out = ctx["run_acct"]("demand")
        assert rc == AP.OK, f"./acct demand failed: rc={rc}\n{out}"
        assert "codex" in out and "180" in out, out


def _codex_offers(*, provider_user):
    return [
        {
            "item": f"RIMMANDRAKE_CODEX_WAIT_{i}",
            "provider_order": "codex",
            "provider_user": provider_user,
            "codex_only": True,
            "needs": "offline",
            "since": NOW - 600 * i,
        }
        for i in range(1, 8)
    ]


def scenario_codex_preferences_are_not_counted_as_waiting():
    """Seven bare Codex marks (no words of the user) while Codex is under its line for 48 hours: the router hands them to
    a provider with room, so the demand line counts none of them as waiting for Codex."""
    with sandbox(codex_left=20.0, codex_reset=RESET_48H, codex_burn=1.0) as ctx:
        snap = ctx["make_snapshot"](offers=_codex_offers(provider_user=False), codex_line=25.0)
        reading = DL.timed_pass(
            plan=ctx["plan"], frame=ctx["frame"], snapshot=snap, out_dir=ctx["plan_dir"], now=NOW, refreshers={},
        )
        assert reading["waits_status"] == "MEASURED", reading
        assert reading["accounts"]["codex"]["waiting_exclusive"] == 0, reading["accounts"]["codex"]
        assert reading["waits"] == [], reading["waits"]


def scenario_seven_jobs_wait_for_one_account():
    """Seven jobs ordered to Codex with the user's words wait for Codex above its line -> the demand line shows 7 for Codex.
    The order carries his words (provider_user): a bare mark is a preference that the router hands away while Codex is
    out for over a day (work_router.stale_order; scenario_codex_preferences_are_not_counted_as_waiting)."""
    with sandbox(codex_left=20.0, codex_reset=RESET_48H, codex_burn=1.0) as ctx:
        offers = _codex_offers(provider_user=True)
        snap = ctx["make_snapshot"](offers=offers, codex_line=25.0)
        reading = DL.timed_pass(
            plan=ctx["plan"], frame=ctx["frame"], snapshot=snap, out_dir=ctx["plan_dir"], now=NOW, refreshers={},
        )
        assert reading["accounts"]["codex"]["waiting_exclusive"] == 7, reading["accounts"]["codex"]
        assert len(reading["waits"]) == 7, reading["waits"]
        for row in reading["waits"]:
            assert row["reason"], row
            assert row["end_event"], row
            assert row["age_s"] >= 600, row

        rc_d, out_d = ctx["run_acct"]("demand")
        assert rc_d == AP.OK, f"./acct demand failed: rc={rc_d}\n{out_d}"
        cx_line = next(ln for ln in out_d.splitlines() if ln.strip().startswith("codex"))
        waiting_count = cx_line.split("|", 1)[0].split("waiting (exclusive): ", 1)[1].strip()
        assert waiting_count == "7", f"expected 7 for codex in ./acct demand: {cx_line}"
        for i in range(1, 8):
            assert f"RIMMANDRAKE_CODEX_WAIT_{i}" in out_d, out_d

        rc_s, out_s = ctx["run_acct"]("status")
        assert rc_s == AP.OK, f"./acct status failed: rc={rc_s}\n{out_s}"
        demand_wait_line = next((ln for ln in out_s.splitlines() if ln.startswith("DEMAND waiting:")), "")
        demand_exp_line = next((ln for ln in out_s.splitlines() if ln.startswith("DEMAND expiring:")), "")
        assert demand_wait_line and "codex 7" in demand_wait_line, out_s
        assert demand_exp_line, out_s


def scenario_allowance_about_to_expire_is_shown():
    """An account with 40 points left and 10 hours to its reset, at 1 point an hour, shows 30 points expiring unused."""
    with sandbox(codex_left=40.0, codex_reset=RESET_10H, codex_burn=1.0) as ctx:
        snap = ctx["make_snapshot"](offers=[], codex_line=0.0)
        reading = DL.timed_pass(
            plan=ctx["plan"], frame=ctx["frame"], snapshot=snap, out_dir=ctx["plan_dir"], now=NOW, refreshers={},
        )
        cx = reading["accounts"]["codex"]
        assert cx["expiring_status"] == "MEASURED", cx
        assert cx["expiring_unused_pts"] == 30.0, cx

        rc_d, out_d = ctx["run_acct"]("demand")
        assert rc_d == AP.OK, out_d
        cx_line = next(ln for ln in out_d.splitlines() if ln.strip().startswith("codex"))
        assert "30 pts" in cx_line, cx_line

        rc_s, out_s = ctx["run_acct"]("status")
        assert rc_s == AP.OK, out_s
        demand_exp_line = next((ln for ln in out_s.splitlines() if ln.startswith("DEMAND expiring:")), "")
        assert "codex 30 pts" in demand_exp_line, demand_exp_line


def scenario_demand_never_switches():
    """With heavy demand on one account, the account plan revision does not change and no switch is decided."""
    with sandbox(codex_left=20.0, codex_reset=RESET_10H, codex_burn=0.5, lukas_left=60.0, steven_left=90.0) as ctx:
        rev_before = ctx["plan"]["rev"]
        store_rev_before = AP.plan_store_rev()
        hist_before = AP.history()
        dec_before = AP.decide(ctx["plan"], ctx["frame"])

        offers = [
            {
                "item": f"RIMMANDRAKE_HEAVY_{i}",
                "provider_order": "codex",
                "codex_only": True,
                "needs": "offline",
                "since": NOW - 3600,
            }
            for i in range(1, 21)
        ]
        snap = ctx["make_snapshot"](offers=offers, codex_line=25.0)
        DL.timed_pass(
            plan=ctx["plan"], frame=ctx["frame"], snapshot=snap, out_dir=ctx["plan_dir"], now=NOW, refreshers={},
        )
        ctx["run_acct"]("demand")
        ctx["run_acct"]("status")

        plan_after, _ = AP.load_plan()
        assert plan_after["rev"] == rev_before, f"plan rev changed: {rev_before} -> {plan_after['rev']}"
        assert AP.plan_store_rev() == store_rev_before, "control store rev changed"
        assert AP.history() == hist_before, "plan history changed"
        dec_after = AP.decide(plan_after, ctx["frame"])
        assert dec_after == dec_before, f"account plan decision changed under demand: {dec_before} -> {dec_after}"


def scenario_unreadable_meter_reads_could_not_look():
    """A missing meter gives COULD NOT LOOK, never 0 points."""
    with sandbox(
        codex_left=None, codex_reset=None, codex_burn=None,
        codex_ok=False, codex_state="UNMEASURED", codex_age=None, codex_stale=False,
    ) as ctx:
        snap = ctx["make_snapshot"](offers=[])
        reading = DL.timed_pass(
            plan=ctx["plan"], frame=ctx["frame"], snapshot=snap, out_dir=ctx["plan_dir"], now=NOW, refreshers={},
        )
        cx = reading["accounts"]["codex"]
        assert cx["expiring_status"] == "COULD NOT LOOK", cx
        assert cx["expiring_unused_pts"] is None, f"missing meter must never read 0: {cx}"

        rc_d, out_d = ctx["run_acct"]("demand")
        assert rc_d == AP.OK, out_d
        cx_line = next(ln for ln in out_d.splitlines() if ln.strip().startswith("codex"))
        assert "COULD NOT LOOK" in cx_line and "0 pts" not in cx_line, cx_line

        rc_s, out_s = ctx["run_acct"]("status")
        assert rc_s == AP.OK, out_s
        demand_exp_line = next((ln for ln in out_s.splitlines() if ln.startswith("DEMAND expiring:")), "")
        assert "codex COULD NOT LOOK" in demand_exp_line, demand_exp_line


def main():
    scenarios = [
        scenario_probe_empty,
        scenario_seven_jobs_wait_for_one_account,
        scenario_codex_preferences_are_not_counted_as_waiting,
        scenario_allowance_about_to_expire_is_shown,
        scenario_demand_never_switches,
        scenario_unreadable_meter_reads_could_not_look,
    ]
    failed = 0
    for fn in scenarios:
        try:
            fn()
            print(f"PASS {fn.__name__}")
        except Exception as exc:
            failed += 1
            print(f"FAIL {fn.__name__}: {type(exc).__name__}: {exc}", file=sys.stderr)
    if failed:
        print(f"FAILED {failed} of {len(scenarios)} scenarios", file=sys.stderr)
        sys.exit(1)
    print(f"ALL {len(scenarios)} ACCEPTANCE SCENARIOS PASSED")


if __name__ == "__main__":
    main()
