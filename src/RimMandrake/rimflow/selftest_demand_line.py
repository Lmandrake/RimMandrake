#!/usr/bin/env python3
"""Unit tests for the promises of design/specs/2026-12-07-one-decider/demand_line_boundary.md.

Runs real demand_line.py, account_plan.py and work_router.plan against fakes
(fake clock, temporary control.db, temporary plan_dir, fake snapshots and fake refreshers).
Never reads or writes live state and never starts a real probe or LLM call.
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


def _seed_env(tmp_dir: Path, *, codex_left=20.0, codex_reset=RESET_48H, codex_burn=1.0,
              codex_ok=True, codex_age=10.0, codex_state="MEASURED",
              lukas_left=60.0, lukas_reset=RESET_48H, steven_left=80.0, steven_reset=RESET_48H,
              system_left=50.0, system_reset=RESET_48H, burn_h=1.0):
    db_path = tmp_dir / "control.db"
    plan_dir = tmp_dir / "account_plan"
    switch_dir = tmp_dir / "switch_plan"
    frame_path = tmp_dir / "frame.json"
    plan_dir.mkdir(parents=True, exist_ok=True)
    switch_dir.mkdir(parents=True, exist_ok=True)
    C.init(str(db_path))
    plan = AP.first_plan()
    plan["accounts"]["agy"] = {"kind": "meter"}
    plan["steps"].append({"name": "agy", "use": "agy", "leave": 0, "why": "unit test fixture"})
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
        "left": codex_left if codex_ok else None,
        "ok": codex_ok,
        "state": codex_state,
        "reset": codex_reset,
        "reset_passed": False,
        "age_min": codex_age,
        "last_left": codex_left,
        "why": "" if codex_ok else "no weekly reading",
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
        AP.commit(lambda _old: plan, {"by": "selftest", "why": "unit fixture", "create": True})
    return env, plan, frame, plan_dir


def _snapshot(*, accounts=None, offers=None, waits=None, whole_jobs=None, errors=None, now=NOW):
    return {
        "schema": 1,
        "at": now,
        "accounts": accounts or {
            "codex": {"provider": "Codex", "state": "MEASURED", "stale": False, "left": 20.0, "line": 25.0,
                      "reset": RESET_48H, "age_min": 10.0, "why": ""},
            "lukas": {"provider": "Claude", "state": "MEASURED", "stale": False, "left": 60.0, "line": 1.0,
                      "reset": RESET_48H, "age_min": 5.0, "why": ""},
            "steven": {"provider": "Claude", "state": "MEASURED", "stale": False, "left": 80.0, "line": 52.0,
                       "reset": RESET_48H, "age_min": 5.0, "why": ""},
            "system": {"provider": "Claude", "state": "MEASURED", "stale": False, "left": 50.0, "line": 1.0,
                       "reset": RESET_48H, "age_min": 5.0, "why": ""},
            "agy": {"provider": "Gemini", "state": "MEASURED", "stale": False, "left": 70.0, "line": 0.0,
                    "reset": RESET_48H, "age_min": 5.0, "why": ""},
        },
        "machines": {
            "Archmagi": {"live_account": "lukas", "load": 2.0, "load_open": True, "free_slots": 2,
                         "slots_stale": False, "gate": True, "gemini_account": "agy"},
            "SteveDesktop": {"live_account": "lukas", "load": 2.0, "load_open": True, "free_slots": 2,
                             "slots_stale": False, "gate": True, "gemini_account": None},
            "Work Desktop": {"load": 1.0, "load_open": True, "gemini_account": "agy"},
        },
        "lanes": {
            "Claude": {"at": now, "ready": len(offers or ()), "running": 0},
            "Codex": {"states": {}, "tickets": {}, "slots": {"build": 2, "review": 2}},
            "Outside reviewer": {"open": 0, "tickets": []},
        },
        "offers": offers if offers is not None else [],
        "waits": waits if waits is not None else [],
        "whole_jobs": whole_jobs if whole_jobs is not None else [],
        "route_marks": [],
        "reservations": WR.default_reservations(),
        "errors": errors or {},
    }


def t_demand_line_lists_each_wait_with_its_end_event():
    with tempfile.TemporaryDirectory(prefix="rm-unit-demand-") as tmp:
        env, plan, frame, _plan_dir = _seed_env(Path(tmp), codex_left=20.0)
        offers = [
            # An order with the user's words (provider_user): a bare mark is a preference that the router hands away
            # while Codex is out for over a day (work_router.stale_order), and so is no wait.
            {"item": "JOB_CODEX_1", "provider_order": "codex", "provider_user": True, "codex_only": True,
             "needs": "offline", "since": NOW - 900},
            {"item": "JOB_GENERAL_1", "provider_order": None, "codex_only": False, "needs": "bridge",
             "host_no": {"Archmagi": "bridge held"}, "since": NOW - 300},
            {"item": "JOB_ART_1", "provider_order": None, "codex_only": False, "art": True, "picture": False,
             "needs": "bridge", "host_no": {"Archmagi": "bridge held"}, "since": NOW - 500},
            {"item": "JOB_ART_GEM_1", "provider_order": "gemini", "codex_only": False, "art": True, "picture": False,
             "needs": "deploy", "since": NOW - 450},
            {"item": "JOB_PIC_1", "provider_order": None, "codex_only": False, "art": True, "picture": True,
             "needs": "offline", "since": NOW - 400},
        ]
        waits = [
            {"item": "JOB_HOLD_1", "state": "waiting", "why": "held by owner", "until": NOW + 1800,
             "since": NOW - 600},
        ]
        whole_jobs = [
            {"item": "JOB_WHOLE_1", "provider": "Codex", "status": "queued", "since": NOW - 200,
             "why": "waiting for a free Codex slot"},
            {"item": "JOB_WHOLE_RUN", "provider": "Codex", "status": "running", "since": NOW - 100,
             "why": "in flight"},
        ]
        snap = _snapshot(offers=offers, waits=waits, whole_jobs=whole_jobs)
        with patch.dict(os.environ, env):
            reading = DL.build_demand_line(plan, frame, snap, now=NOW)
        by_id = {w["item"]: w for w in reading["waits"]}
        assert set(by_id) == {
            "JOB_CODEX_1", "JOB_GENERAL_1", "JOB_ART_1", "JOB_ART_GEM_1", "JOB_PIC_1", "JOB_HOLD_1", "JOB_WHOLE_1",
        }, f"unexpected waits: {by_id}"
        for iid, row in by_id.items():
            assert row.get("reason"), f"{iid} missing reason: {row}"
            assert row.get("end_event"), f"{iid} missing end_event: {row}"
            assert isinstance(row.get("age_s"), (int, float)) and row["age_s"] >= 0, f"{iid} bad age: {row}"
        assert by_id["JOB_CODEX_1"]["age_s"] == 900.0
        assert by_id["JOB_CODEX_1"]["exclusive_account"] == "codex"
        assert "codex" in by_id["JOB_CODEX_1"]["end_event"].lower()
        assert by_id["JOB_GENERAL_1"]["exclusive_account"] is None
        assert by_id["JOB_ART_1"]["exclusive_account"] is None, f"unordered art waits on Claude, not Codex: {by_id['JOB_ART_1']}"
        assert by_id["JOB_ART_GEM_1"]["exclusive_account"] == "agy", f"Gemini-ordered art belongs to agy: {by_id['JOB_ART_GEM_1']}"
        assert by_id["JOB_PIC_1"]["exclusive_account"] == "codex", f"a picture is reserved to Codex (owner ruling 2026-12-07, graphics -> codex): {by_id['JOB_PIC_1']}"
        assert by_id["JOB_HOLD_1"]["age_s"] == 600.0
        assert "hold" in by_id["JOB_HOLD_1"]["end_event"].lower() or "PST" in by_id["JOB_HOLD_1"]["end_event"] or "PDT" in by_id["JOB_HOLD_1"]["end_event"]
        assert by_id["JOB_WHOLE_1"]["age_s"] == 200.0
        assert by_id["JOB_WHOLE_1"]["exclusive_account"] == "codex"
        assert reading["accounts"]["codex"]["waiting_exclusive"] == 3  # CODEX_1, WHOLE_1 and the reserved picture
        assert reading["accounts"]["agy"]["waiting_exclusive"] == 1
        assert reading["accounts"]["lukas"]["waiting_exclusive"] == 0


def t_expiring_allowance_is_computed_from_rate_and_reset():
    # Core math: 40 left, 10 h to reset, 1 pt/h, line 0 -> 30.0 pts expire unused.
    res = DL.expiring_allowance(left=40.0, hours_to_reset=10.0, rate_pct_h=1.0, line=0.0)
    assert res["status"] == "MEASURED", res
    assert res["expiring_unused_pts"] == 30.0, res

    # Respects leave line: 40 left, line 10, 10 h, 1 pt/h -> usable 30 - 10 = 20.0.
    res_line = DL.expiring_allowance(left=40.0, hours_to_reset=10.0, rate_pct_h=1.0, line=10.0)
    assert res_line["status"] == "MEASURED" and res_line["expiring_unused_pts"] == 20.0, res_line

    # Clamps at 0 when burn consumes all usable allowance before reset (never negative).
    res_zero = DL.expiring_allowance(left=15.0, hours_to_reset=10.0, rate_pct_h=2.0, line=0.0)
    assert res_zero["status"] == "MEASURED" and res_zero["expiring_unused_pts"] == 0.0, res_zero

    # Zero burn rate is valid: all usable allowance expires unused.
    res_idle = DL.expiring_allowance(left=40.0, hours_to_reset=10.0, rate_pct_h=0.0, line=0.0)
    assert res_idle["status"] == "MEASURED" and res_idle["expiring_unused_pts"] == 40.0, res_idle

    # Integrated with account_plan: codex with 40% left, 10 h to reset (reset day -> line 0%), 1 pt/h -> 30.0.
    with tempfile.TemporaryDirectory(prefix="rm-unit-expire-") as tmp:
        env, plan, frame, _plan_dir = _seed_env(Path(tmp), codex_left=40.0, codex_reset=RESET_10H, codex_burn=1.0)
        snap = _snapshot(accounts={
            "codex": {"provider": "Codex", "state": "MEASURED", "stale": False, "left": 40.0, "line": 0.0,
                      "reset": RESET_10H, "age_min": 5.0, "why": ""},
        })
        with patch.dict(os.environ, env):
            reading = DL.build_demand_line(plan, frame, snap, now=NOW)
        cx = reading["accounts"]["codex"]
        assert cx["expiring_status"] == "MEASURED", cx
        assert cx["expiring_unused_pts"] == 30.0, cx


def t_demand_never_changes_the_plan():
    with tempfile.TemporaryDirectory(prefix="rm-unit-nochange-") as tmp:
        env, _plan, frame, plan_dir = _seed_env(Path(tmp), codex_left=20.0, codex_reset=RESET_10H, codex_burn=0.5)
        offers = [
            {"item": f"JOB_CX_{i}", "provider_order": "codex", "provider_user": True, "codex_only": True,
             "needs": "offline", "since": NOW - 600 * i}
            for i in range(1, 15)
        ]
        snap = _snapshot(offers=offers)
        with patch.dict(os.environ, env):
            plan_before, _ = AP.load_plan()
            rev_before = plan_before["rev"]
            store_rev_before = AP.plan_store_rev()
            hist_before = AP.history()
            dec_before = AP.decide(plan_before, frame)

            DL.timed_pass(plan=plan_before, frame=frame, snapshot=snap, out_dir=plan_dir,
                          now=NOW, refreshers={})

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc_dem = AP.main(["demand"])
                rc_st = AP.main(["status"])
            assert rc_dem == AP.OK, f"acct demand failed: rc={rc_dem} out={buf.getvalue()}"
            assert rc_st == AP.OK, f"acct status failed: rc={rc_st} out={buf.getvalue()}"

            plan_after, _ = AP.load_plan()
            rev_after = plan_after["rev"]
            store_rev_after = AP.plan_store_rev()
            hist_after = AP.history()
            dec_after = AP.decide(plan_after, frame)

        assert rev_after == rev_before, f"plan rev changed: {rev_before} -> {rev_after}"
        assert store_rev_after == store_rev_before, f"store rev changed: {store_rev_before} -> {store_rev_after}"
        assert plan_after == plan_before, "plan contents changed"
        assert hist_after == hist_before, "history changed"
        assert dec_after == dec_before, f"decision changed: {dec_before} -> {dec_after}"

        src = (HERE / "demand_line.py").read_text(encoding="utf-8")
        for forbidden in ("AP.commit(", "account_plan.commit(", "C.txn(", "claude-account"):
            assert forbidden not in src, f"demand_line.py must not write plan or switch: found {forbidden!r}"


def t_stale_meter_is_refreshed_without_ready_work():
    with tempfile.TemporaryDirectory(prefix="rm-unit-stale-") as tmp:
        env, plan, frame, plan_dir = _seed_env(
            Path(tmp), codex_left=56.0, codex_ok=False, codex_state="ESTIMATE", codex_age=180.0,
        )
        snap = _snapshot(
            offers=[],
            waits=[],
            accounts={
                "codex": {"provider": "Codex", "state": "ESTIMATE", "stale": True, "left": None, "last_left": 56.0,
                          "line": 25.0, "reset": RESET_48H, "age_min": 180.0, "why": "stale reading"},
                "lukas": {"provider": "Claude", "state": "MEASURED", "stale": False, "left": 60.0, "line": 1.0,
                          "reset": RESET_48H, "age_min": 5.0, "why": ""},
                "steven": {"provider": "Claude", "state": "MEASURED", "stale": False, "left": 80.0, "line": 52.0,
                           "reset": RESET_48H, "age_min": 5.0, "why": ""},
                "system": {"provider": "Claude", "state": "MEASURED", "stale": False, "left": 50.0, "line": 1.0,
                           "reset": RESET_48H, "age_min": 5.0, "why": ""},
                "agy": {"provider": "Gemini", "state": "MEASURED", "stale": False, "left": 70.0, "line": 0.0,
                        "reset": RESET_48H, "age_min": 5.0, "why": ""},
            },
        )
        probed = []
        with patch.dict(os.environ, env):
            reading = DL.timed_pass(
                plan=plan, frame=frame, snapshot=snap, out_dir=plan_dir, now=NOW,
                refreshers={"codex": lambda: probed.append("codex")},
            )
        assert probed == ["codex"], f"expected codex refresh with no ready work, got {probed}"
        assert any(r["account"] == "codex" and r["requested"] for r in reading["meter_refreshes"]), reading["meter_refreshes"]

        # Spacing guard: a second pass 5 minutes later does not spam the probe.
        with patch.dict(os.environ, env):
            DL.timed_pass(
                plan=plan, frame=frame, snapshot=snap, out_dir=plan_dir, now=NOW + 300,
                refreshers={"codex": lambda: probed.append("codex")},
            )
        assert probed == ["codex"], f"expected probe spacing to hold back immediate repeat: {probed}"


def t_failed_meter_refresh_respects_spacing():
    with tempfile.TemporaryDirectory(prefix="rm-unit-refresh-fail-") as tmp:
        env, plan, frame, plan_dir = _seed_env(Path(tmp), codex_age=180.0)
        snap = _snapshot()
        snap["accounts"]["codex"]["age_min"] = 180.0
        attempts = []

        def failed_refresh():
            attempts.append("codex")
            raise RuntimeError("probe unavailable")

        def codex_refresh(now):
            reading = DL.timed_pass(
                plan=plan, frame=frame, snapshot=snap, out_dir=plan_dir, now=now,
                refreshers={"codex": failed_refresh},
            )
            return next(row for row in reading["meter_refreshes"] if row["account"] == "codex")

        with patch.dict(os.environ, env):
            failed = codex_refresh(NOW)
            assert failed["requested"] is True and failed["ok"] is False, failed
            assert "probe unavailable" in failed["why"], failed

            skipped = codex_refresh(NOW + 300)
            assert attempts == ["codex"], f"failed probe repeated within five minutes: {attempts}"
            assert skipped["requested"] is False and skipped["skipped"] is True, skipped

            skipped = codex_refresh(NOW + 3599)
            assert attempts == ["codex"], f"failed probe repeated before the hour elapsed: {attempts}"
            assert skipped["requested"] is False and skipped["skipped"] is True, skipped

            retried = codex_refresh(NOW + 3600)
            assert attempts == ["codex", "codex"], attempts
            assert retried["requested"] is True and retried["ok"] is False, retried


def t_missing_meter_is_could_not_look():
    # Pure function: missing left, reset, or burn rate all return COULD NOT LOOK and None, never 0.
    for kwargs in (
        {"left": None, "hours_to_reset": 10.0, "rate_pct_h": 1.0},
        {"left": 40.0, "hours_to_reset": None, "rate_pct_h": 1.0},
        {"left": 40.0, "hours_to_reset": 10.0, "rate_pct_h": None},
        {"left": 40.0, "hours_to_reset": -1.0, "rate_pct_h": 1.0},
    ):
        res = DL.expiring_allowance(**kwargs)
        assert res["status"] == "COULD NOT LOOK", f"expected COULD NOT LOOK for {kwargs}, got {res}"
        assert res["expiring_unused_pts"] is None, f"must never return 0 for missing input {kwargs}: {res}"

    # End-to-end: codex missing, lukas readable -> codex reads COULD NOT LOOK, lukas keeps its real value.
    with tempfile.TemporaryDirectory(prefix="rm-unit-missing-") as tmp:
        env, plan, frame, plan_dir = _seed_env(
            Path(tmp), codex_left=None, codex_ok=False, codex_state="UNMEASURED", codex_reset=None,
            codex_burn=None, codex_age=None, lukas_left=40.0, lukas_reset=RESET_10H, burn_h=1.0,
        )
        snap = _snapshot(accounts={
            "codex": {"provider": "Codex", "state": "UNMEASURED", "stale": False, "left": None, "line": 25.0,
                      "reset": None, "age_min": None, "why": "missing meter"},
            "lukas": {"provider": "Claude", "state": "MEASURED", "stale": False, "left": 40.0, "line": 1.0,
                      "reset": RESET_10H, "age_min": 5.0, "why": ""},
        })
        with patch.dict(os.environ, env):
            reading = DL.timed_pass(plan=plan, frame=frame, snapshot=snap, out_dir=plan_dir, now=NOW, refreshers={})
            text = DL.format_demand(reading, now=NOW)
        cx = reading["accounts"]["codex"]
        assert cx["expiring_status"] == "COULD NOT LOOK", cx
        assert cx["expiring_unused_pts"] is None, cx
        assert "COULD NOT LOOK" in text, text
        cx_line = next(ln for ln in text.splitlines() if ln.strip().startswith("codex"))
        assert "COULD NOT LOOK" in cx_line and "0 pts" not in cx_line, cx_line
        # Readable account still computed cleanly.
        lk = reading["accounts"]["lukas"]
        assert lk["expiring_status"] == "MEASURED" and lk["expiring_unused_pts"] == 29.0, lk


def t_a_slot_wait_ends_when_a_slot_frees_not_at_an_account_reset():
    """RIMMANDRAKE_FIND_WHY_STEVEDESKTOP_IDLES_WHILE_TICKETS_WAIT: a Claude wait that names a full slot count ended in
    'a Claude account opens above its leave line (next reset ...)', which sent the reader to an account reset that
    would free nothing. The plan-account wait keeps its account text."""
    meta = {"lukas": {"kind": "claude", "reset": NOW + 3600}}

    def end(reason):
        return DL._end_event(reason=reason, state="", until=None, exclusive=None, accounts_meta=meta, now=NOW)
    slots = end("wait for a Claude host with room: SteveDesktop: no free Claude slots; Archmagi: no free Claude slots")
    assert slots == "a running Claude job ends and frees a slot", slots
    assert "account" in end("wait for a Claude host with room on its plan account").lower()    # STAYS GREEN
    load = end("wait for a Claude host with room: Archmagi: 1.30 per CPU (load 18.2, 14 CPUs) is at or over the machine's line")
    assert "load" in load.lower(), load                                                        # STAYS GREEN


def t_fresh_meter_and_general_wait_stay_quiet():
    """STAYS GREEN: a fresh MEASURED meter asks for no refresh, and an unordered wait is not counted exclusive."""
    with tempfile.TemporaryDirectory(prefix="rm-unit-green-") as tmp:
        env, plan, frame, plan_dir = _seed_env(Path(tmp), codex_left=60.0, codex_ok=True, codex_age=10.0)
        snap = _snapshot(
            offers=[],
            waits=[{"item": "JOB_ANY", "state": "slots_full", "why": "all slots full", "since": NOW - 120}],
            accounts={
                "codex": {"provider": "Codex", "state": "MEASURED", "stale": False, "left": 60.0, "line": 25.0,
                          "reset": RESET_48H, "age_min": 10.0, "why": ""},
                "lukas": {"provider": "Claude", "state": "MEASURED", "stale": False, "left": 60.0, "line": 1.0,
                          "reset": RESET_48H, "age_min": 5.0, "why": ""},
                "steven": {"provider": "Claude", "state": "MEASURED", "stale": False, "left": 80.0, "line": 52.0,
                           "reset": RESET_48H, "age_min": 5.0, "why": ""},
                "system": {"provider": "Claude", "state": "MEASURED", "stale": False, "left": 50.0, "line": 1.0,
                           "reset": RESET_48H, "age_min": 5.0, "why": ""},
                "agy": {"provider": "Gemini", "state": "MEASURED", "stale": False, "left": 70.0, "line": 0.0,
                        "reset": RESET_48H, "age_min": 5.0, "why": ""},
            },
        )
        probed = []
        with patch.dict(os.environ, env):
            reading = DL.timed_pass(
                plan=plan, frame=frame, snapshot=snap, out_dir=plan_dir, now=NOW,
                refreshers={"codex": lambda: probed.append("codex"), "claude": lambda: probed.append("claude")},
            )
        assert probed == [], f"fresh meters must not trigger refresh: {probed}"
        assert reading["accounts"]["codex"]["waiting_exclusive"] == 0
        assert reading["accounts"]["lukas"]["waiting_exclusive"] == 0
        assert len(reading["waits"]) == 1 and reading["waits"][0]["exclusive_account"] is None


def t_timed_pass_reads_the_meters_once():
    """One timed pass merges the account readings once: build_demand_line reuses the pass's readings, so each
    Antigravity pool's history (gemini_lane.history_burn, a whole read of agy_readings.jsonl) is read once a pass."""
    import gemini_lane as GL
    with tempfile.TemporaryDirectory(prefix="rm-unit-demand-") as tmp:
        env, plan, frame, plan_dir = _seed_env(Path(tmp))
        frame = dict(frame, agy=dict(frame["agy"], burn_h=None))
        snap = _snapshot()
        snap["accounts"]["agy claude+gpt"] = {"provider": "Gemini", "state": "MEASURED", "stale": False,
                                              "left": 70.0, "reset": RESET_48H, "age_min": 5.0, "why": ""}
        calls = {"readings": 0, "history": 0}
        real_ar, real_hb = DL._account_readings, GL.history_burn

        def ar(*a, **k):
            calls["readings"] += 1
            return real_ar(*a, **k)

        def hb(*a, **k):
            calls["history"] += 1
            return real_hb(*a, **k)

        with patch.dict(os.environ, env), patch.object(DL, "_account_readings", ar), \
                patch.object(GL, "history_burn", hb):
            reading = DL.timed_pass(plan=plan, frame=frame, snapshot=snap, out_dir=plan_dir, now=NOW, refreshers={})
            again = DL.build_demand_line(plan, frame, snap, now=NOW, meter_refreshes=reading["meter_refreshes"],
                                         last_refresh=reading["last_refresh"])
        assert calls["readings"] == 2, f"one merge for the pass and one for the direct build, got {calls}"
        assert calls["history"] == 4, f"two pools, once each per merge, got {calls}"
        assert reading == again, "the reused readings must give the same reading as a fresh merge"


def main():
    tests = [
        t_demand_line_lists_each_wait_with_its_end_event,
        t_expiring_allowance_is_computed_from_rate_and_reset,
        t_demand_never_changes_the_plan,
        t_stale_meter_is_refreshed_without_ready_work,
        t_failed_meter_refresh_respects_spacing,
        t_missing_meter_is_could_not_look,
        t_a_slot_wait_ends_when_a_slot_frees_not_at_an_account_reset,
        t_fresh_meter_and_general_wait_stay_quiet,
        t_timed_pass_reads_the_meters_once,
    ]
    for fn in tests:
        fn()
        print(f"PASS {fn.__name__}")
    print(f"ALL {len(tests)} UNIT TESTS PASSED")


if __name__ == "__main__":
    main()
