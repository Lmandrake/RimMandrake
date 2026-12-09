#!/usr/bin/env python3
"""Acceptance test for RIMMANDRAKE_SET_LIVE_RUN_COUNT_FROM_SUPPLY_AND_DEMAND.

Runs real mod_live_count.py, account_plan.py (./acct status and ./acct live-count),
maturation_dispatch.py (tick), maturation_hands.py (observe), and control_settings.py
against fakes (fake clock, temporary control.db, temporary account_plan dir, temporary
maturation_dispatch dir, fake facts/launchers). Never reads or writes live state and
never runs a real subprocess, game, or LLM call.
"""
from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from unittest.mock import patch

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
UTILS = HERE.parent / "Utils"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(UTILS))

os.environ["RM_UNDER_SELFTEST"] = "1"

import account_plan as AP  # noqa: E402
import control as C  # noqa: E402
import control_settings as CS  # noqa: E402
import maturation as M  # noqa: E402
import maturation_dispatch as MD  # noqa: E402
import maturation_hands as MH  # noqa: E402
import mod_live_count as MLC  # noqa: E402
import selftest_maturation as SM  # noqa: E402
import selftest_maturation_dispatch as SMD  # noqa: E402


NOW = SMD.CLOCK
RESET_5H = NOW + 5 * 3600.0
RESET_15H = NOW + 15 * 3600.0
RESET_48H = NOW + 48 * 3600.0
MODS = ("FlowWorks", "Pyrelands", "ExplosiveKnockback", "GimmeSomeSlack")


@contextlib.contextmanager
def sandbox(*, static_max_live=2, auto_enabled=True, auto_ceiling=4):
    root = Path(tempfile.mkdtemp(prefix="rm-accept-live-count-"))
    keys = (
        "RM_CONTROL_DB", "RM_MATURATION_DISPATCH_DIR", "RM_CONDUCTOR_LOG",
        "MATURATION_CLOCK", "MATURATION_BRIEF_DIR", "RM_DISPATCHER_STATE",
        "RM_CONTROL_MODS", "RM_ACCOUNT_PLAN_DIR", "RM_SWITCH_PLAN_DIR",
        "RM_ACCOUNT_PLAN_NOW", "RM_ACCOUNT_PLAN_FRAME",
    )
    saved = {k: os.environ.get(k) for k in keys}
    saved.update(SM.isolate(str(root)))
    try:
        for mod in MODS:
            for rel in SMD.COPY:
                data = SMD.fixture(mod, rel)
                if data is not None:
                    dst = root / "design" / "concepts" / mod / rel
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    dst.write_bytes(data)
        SM.stub_built()
        SM.certify_fixture(str(root), MODS)

        db = root / "control.db"
        sd = root / "dispatch_state"
        dstate = root / "dstate"
        clog = root / "conductor.log"
        bdir = root / "briefs"
        pdir = root / "account_plan"
        swdir = root / "switch_plan"
        fpath = root / "frame.json"
        for d in (sd, dstate, bdir, pdir, swdir):
            d.mkdir(parents=True, exist_ok=True)

        os.environ.update(
            RM_CONTROL_DB=str(db),
            RM_MATURATION_DISPATCH_DIR=str(sd),
            RM_CONDUCTOR_LOG=str(clog),
            MATURATION_CLOCK=str(NOW),
            MATURATION_BRIEF_DIR=str(bdir),
            RM_DISPATCHER_STATE=str(dstate),
            RM_CONTROL_MODS=",".join(MODS),
            RM_ACCOUNT_PLAN_DIR=str(pdir),
            RM_SWITCH_PLAN_DIR=str(swdir),
            RM_ACCOUNT_PLAN_NOW=str(NOW),
            RM_ACCOUNT_PLAN_FRAME=str(fpath),
        )
        C.init(str(db), seed_settings=True, seed_owner_holds=False)
        CS.migrate("mod-auto-max-live", p=str(db))
        CS.set_values(
            {
                "mod_pipeline.max_live": static_max_live,
                "mod_pipeline.auto_max_live": auto_enabled,
                "mod_pipeline.auto_max_live_ceiling": auto_ceiling,
                "ticket_lane.machine_load_per_core": 1.25,
                "ticket_lane.alarm_load_per_core": 2.0,
                "ticket_lane.load_per_run": 2.0,
            },
            "acceptance fixture setup",
            p=str(db),
        )
        plan = AP.first_plan()
        plan["steps"] = [
            {"name": "steven_test", "use": "steven", "leave": 52.0, "warn": 5.0, "why": "acceptance fixture"},
            {"name": "system", "use": "system", "leave": 1.0, "why": "standing"},
            {"name": "lukas", "use": "lukas", "leave": 1.0, "why": "standing"},
            {"name": "codex", "use": "codex", "leave": 25.0, "why": "standing"},
        ]
        AP.commit(lambda _old: plan, {"by": "selftest", "why": "acceptance fixture", "create": True})
        loaded_plan, _ = AP.load_plan()

        world = {"live": {}, "launched": [], "seq": 0}

        def make_frame(
            *,
            steven_left=70.0,
            steven_reset=RESET_15H,
            steven_ok=True,
            system_left=1.0,
            system_reset=RESET_15H,
            lukas_left=1.0,
            lukas_reset=RESET_48H,
            burn_h=0.6,
            load=4.0,
            ncpu=14,
            short_closed=False,
            now=NOW,
        ):
            def claude_row(left, reset, ok=True):
                if not ok:
                    return {"source": "ESTIMATE", "stale": True, "week_pct_left": left, "age_min": 90.0}
                r = {
                    "source": "MEASURED",
                    "stale": False,
                    "week_pct_left": left,
                    "week_resets_at": AP.iso(reset),
                    "age_min": 5.0,
                }
                if short_closed:
                    r["session_pct_left"] = 0.0
                    r["session_resets_at"] = AP.iso(now + 1800.0)
                else:
                    r["session_pct_left"] = 50.0
                return r

            fr = {
                "now": now,
                "live": "steven",
                "rows": {
                    "steven": claude_row(steven_left, steven_reset, ok=steven_ok),
                    "system": claude_row(system_left, system_reset, ok=True),
                    "lukas": claude_row(lukas_left, lukas_reset, ok=True),
                },
                "codex": {"left": 50.0, "ok": True, "state": "MEASURED", "reset": RESET_48H, "age_min": 5.0, "burn_h": 1.0},
                "agy": {"left": 80.0, "ok": True, "state": "MEASURED", "reset": RESET_48H, "age_min": 5.0, "burn_h": 0.5},
                "genai": ["absent", None],
                "notice": None,
                "published": None,
                "runs": [],
                "markers": {},
                "switches": [],
                "series": [],
                "burn_h": burn_h,
                "load": load,
                "ncpu": ncpu,
            }
            fpath.write_text(json.dumps(fr), encoding="utf-8")
            return fr

        def run_tick(now=NOW, *, mods=MODS, load=4.0):
            cfg = dict(
                MD.load_cfg(),
                advancing=list(mods),
                enabled=True,
                stage_ceiling_tokens=SMD.FIXTURE_CEILING,
                **SMD.FIXTURE_NUMBERS,
            )
            cfg.pop("build_provider", None)
            cfg.pop("steward_provider", None)

            def facts():
                out = {}
                for mod in mods:
                    f = M.build_facts(str(root), mod)
                    if not M.refused_ids(f):
                        f["owed"] = "build"
                        f["refused"] = [{"id": f"B_{mod.upper()}_UNBUILT", "kind": "build", "why": "not built yet"}]
                        f["bar_fp"] = {f"B_{mod.upper()}_UNBUILT": "fp1"}
                    f["live_units"] = list(world["live"].get(mod) or [])
                    f["last_end"] = None
                    f["stage_runs"] = {}
                    f["box_runs"] = {}
                    f["run_tokens"] = {}
                    f["ended_runs"] = []
                    f["stage_tokens"] = 0
                    f["stage_live"] = 0
                    f["stage_unmeasured"] = []
                    f["runs_seen"] = []
                    f["machine_load"] = {"load1": load, "load5": load, "load15": load, "cores": 14}
                    out[mod] = f
                return out

            def do_file(item, title, why, needs="offline", spec=None, provider=None):
                return True, "filed %s" % item

            def launch(mod, cap, item, **kw):
                world["seq"] += 1
                unit = f"rm-detached-{mod.lower()}-{world['seq']}"
                world["live"].setdefault(mod, []).append(unit)
                world["launched"].append((mod, unit))
                return 0, "DETACHED " + unit, unit

            fx = {
                "autonomy": False,
                "facts": facts,
                "account": lambda: (True, "steven open"),
                "drain": lambda _now: None,
                "holds": lambda: {},
                "pause": lambda _now: {"all": None, "mods": {}},
                "pins": lambda: {},
                "releases": lambda: ([], 0),
                "code": lambda: "a" * 40,
                "clone": lambda: (0, 0),
                "clone_head": lambda: "a" * 40,
                "running_code": lambda: "a" * 40,
                "record": lambda _u: None,
                "file": do_file,
                "launch": launch,
                "brief": lambda _r, _m, _b=None: "fixture brief",
                "page": lambda: None,
                "convergence": lambda _root, _rd: None,
                "hands": {"events": lambda: [], "known": lambda: set(), "quiet_gap": True},
                "live_count": lambda: MLC.read_live_count(pdir),
            }
            return MD.tick(str(root), cfg, True, now=now, page=False, fx=fx)

        yield {
            "root": root,
            "db": db,
            "pdir": pdir,
            "sd": sd,
            "plan": loaded_plan,
            "world": world,
            "make_frame": make_frame,
            "run_tick": run_tick,
        }
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        shutil.rmtree(root, ignore_errors=True)


def s_dec_seven_five_hand_edits_replaced_by_auto():
    """Scenario 1: replay 2026-12-07 supply/demand transitions (1 -> 2 -> 4 -> 2) with zero settings_edit hand acts."""
    with sandbox(static_max_live=2, auto_enabled=True, auto_ceiling=4) as sb:
        plan = sb["plan"]
        pdir = sb["pdir"]
        t = NOW

        # Step A: Tight runway (4% usable over 48h) with 4 waiting mods -> auto sets max_live=1 -> 1 launch.
        f1 = sb["make_frame"](steven_left=56.0, steven_reset=RESET_48H, system_reset=RESET_48H, load=4.0, now=t)
        mat1 = {"schema": 1, "at": t, "enabled": True, "mods": {
            m: {"decision": "slots_full", "owed": "build", "live": []} for m in MODS
        }}
        lc1 = MLC.timed_pass(plan=plan, frame=f1, mat_reading=mat1, out_dir=pdir, now=t)
        assert lc1["max_live"] == 1, lc1
        rd1 = sb["run_tick"](now=t)
        assert rd1["effective_max_live"] == 1 and len(rd1["launched"]) == 1, rd1

        # Step B: Moderate runway (18% usable over 15h -> 1.2%/h) -> auto raises to 2 -> 1 more launch (total 2 live).
        t += 300
        f2 = sb["make_frame"](steven_left=70.0, steven_reset=t + 15 * 3600, system_reset=t + 15 * 3600, load=6.0, now=t)
        lc2 = MLC.timed_pass(plan=plan, frame=f2, mat_reading=rd1, out_dir=pdir, now=t)
        assert lc2["max_live"] == 2, lc2
        rd2 = sb["run_tick"](now=t)
        assert rd2["effective_max_live"] == 2 and len(rd2["launched"]) == 1, rd2

        # Step C: High runway (40% usable, Burn Mode / high pool) with 2 live + 2 waiting -> auto raises to 4 -> 2 more launches.
        t += 300
        f3 = sb["make_frame"](steven_left=92.0, steven_reset=t + 10 * 3600, system_reset=t + 10 * 3600, load=8.0, now=t)
        lc3 = MLC.timed_pass(plan=plan, frame=f3, mat_reading=rd2, out_dir=pdir, now=t)
        assert lc3["max_live"] == 4, lc3
        rd3 = sb["run_tick"](now=t)
        assert rd3["effective_max_live"] == 4 and len(rd3["launched"]) == 2, rd3

        # Step D: Two runs finish; runway moderates back to 2 slots -> auto lowers to 2 with zero hand edits.
        sb["world"]["live"]["ExplosiveKnockback"] = []
        sb["world"]["live"]["GimmeSomeSlack"] = []
        t += 300
        f4 = sb["make_frame"](steven_left=70.0, steven_reset=t + 15 * 3600, system_reset=t + 15 * 3600, load=6.0, now=t)
        rd_mid = sb["run_tick"](now=t)
        lc4 = MLC.timed_pass(plan=plan, frame=f4, mat_reading=rd_mid, out_dir=pdir, now=t)
        assert lc4["max_live"] == 2, lc4
        rd4 = sb["run_tick"](now=t + 60)
        assert rd4["effective_max_live"] == 2, rd4

        # Outcome check: ZERO settings_edit of max_live recorded by maturation_hands.py while runs were live!
        edits = [a for a in MH.read_acts() if a.get("kind") == "settings_edit" and "max_live" in a.get("what", "")]
        assert edits == [], f"expected zero settings_edit hand acts, got: {edits}"
        assert CS.setting("mod_pipeline.max_live") == 2


def s_overloaded_machine_halts_new_mod_slots():
    """Scenario 2: high supply + 4 waiting mods + load over line -> max_live=0, zero launches; recovers when load drops."""
    with sandbox(static_max_live=2, auto_enabled=True, auto_ceiling=4) as sb:
        plan, pdir = sb["plan"], sb["pdir"]
        mat = {"schema": 1, "at": NOW, "enabled": True, "mods": {
            m: {"decision": "slots_full", "owed": "build", "live": []} for m in MODS
        }}
        f_over = sb["make_frame"](steven_left=95.0, steven_reset=RESET_15H, system_reset=RESET_15H, load=20.0, now=NOW)
        lc_over = MLC.timed_pass(plan=plan, frame=f_over, mat_reading=mat, out_dir=pdir, now=NOW)
        assert lc_over["max_live"] == 0 and lc_over["limiting_factor"] == "load", lc_over
        rd_over = sb["run_tick"](now=NOW, load=20.0)
        assert rd_over["effective_max_live"] == 0 and rd_over["launched"] == [], rd_over

        # Load drops to 4.0 -> automatically reopens and launches.
        t2 = NOW + 300
        f_ok = sb["make_frame"](steven_left=95.0, steven_reset=t2 + 15 * 3600, system_reset=t2 + 15 * 3600, load=4.0, now=t2)
        lc_ok = MLC.timed_pass(plan=plan, frame=f_ok, mat_reading=rd_over, out_dir=pdir, now=t2)
        assert lc_ok["max_live"] == 4, lc_ok
        rd_ok = sb["run_tick"](now=t2, load=4.0)
        assert rd_ok["effective_max_live"] == 4 and len(rd_ok["launched"]) == 4, rd_ok


def s_burn_mode_scales_up_for_waiting_mods():
    """Scenario 3: Burn Mode opens up to ceiling for 4 waiting mods, but sizes to 2 when only 2 mods wait."""
    with sandbox(static_max_live=2, auto_enabled=True, auto_ceiling=4) as sb:
        plan, pdir = sb["plan"], sb["pdir"]
        f_burn = sb["make_frame"](steven_left=77.0, steven_reset=RESET_5H, system_reset=RESET_48H, burn_h=0.5, load=4.0)
        mat4 = {"schema": 1, "at": NOW, "enabled": True, "mods": {
            m: {"decision": "slots_full", "owed": "build", "live": []} for m in MODS
        }}
        lc4 = MLC.timed_pass(plan=plan, frame=f_burn, mat_reading=mat4, out_dir=pdir, now=NOW)
        assert lc4["max_live"] == 4 and lc4["supply"]["burn_mode"] == "on", lc4

        mat2 = {"schema": 1, "at": NOW, "enabled": True, "mods": {
            "FlowWorks": {"decision": "slots_full", "owed": "build", "live": []},
            "Pyrelands": {"decision": "slots_full", "owed": "build", "live": []},
            "ExplosiveKnockback": {"decision": "pipeline_paused", "live": []},
            "GimmeSomeSlack": {"decision": "pipeline_paused", "live": []},
        }}
        lc2 = MLC.timed_pass(plan=plan, frame=f_burn, mat_reading=mat2, out_dir=pdir, now=NOW)
        assert lc2["max_live"] == 2 and lc2["limiting_factor"] == "demand", lc2


def s_account_drain_or_stop_sets_zero():
    """Scenario 4: account at leave line or 5h short window closed sets max_live=0."""
    with sandbox(static_max_live=2, auto_enabled=True, auto_ceiling=4) as sb:
        plan, pdir = sb["plan"], sb["pdir"]
        mat = {"schema": 1, "at": NOW, "enabled": True, "mods": {
            m: {"decision": "slots_full", "owed": "build", "live": []} for m in MODS
        }}
        f_stop = sb["make_frame"](steven_left=50.0, steven_reset=RESET_15H, load=4.0)
        lc_stop = MLC.timed_pass(plan=plan, frame=f_stop, mat_reading=mat, out_dir=pdir, now=NOW)
        assert lc_stop["max_live"] == 0 and lc_stop["limiting_factor"] == "supply", lc_stop

        f_short = sb["make_frame"](steven_left=90.0, steven_reset=RESET_15H, load=4.0, short_closed=True)
        lc_short = MLC.timed_pass(plan=plan, frame=f_short, mat_reading=mat, out_dir=pdir, now=NOW)
        assert lc_short["max_live"] == 0 and lc_short["limiting_factor"] == "supply", lc_short


def s_unmeasured_meter_or_stale_file_falls_back_safely():
    """Scenario 5: unmeasured meter yields COULD NOT LOOK (never 0) and stale file falls back to static max_live."""
    with sandbox(static_max_live=2, auto_enabled=True, auto_ceiling=4) as sb:
        plan, pdir = sb["plan"], sb["pdir"]
        mat = {"schema": 1, "at": NOW, "enabled": True, "mods": {
            m: {"decision": "slots_full", "owed": "build", "live": []} for m in MODS
        }}
        f_unm = sb["make_frame"](steven_left=70.0, steven_ok=False, load=4.0)
        d_unm = {"do": "normal", "account": "steven", "can_now": []}
        lc_unm = MLC.timed_pass(plan=plan, frame=f_unm, decision=d_unm, mat_reading=mat, out_dir=pdir, now=NOW)
        assert lc_unm["status"] == "COULD NOT LOOK" and lc_unm["max_live"] is None, lc_unm
        rd_unm = sb["run_tick"](now=NOW)
        assert rd_unm["effective_max_live"] == 2 and rd_unm["live_count"]["source"] == "fallback_unmeasured", rd_unm

        # Write fresh reading saying 4, then advance clock past LIVE_COUNT_FRESH_S -> falls back to static 2.
        f_hi = sb["make_frame"](steven_left=95.0, steven_reset=RESET_15H, system_reset=RESET_15H, load=4.0)
        MLC.timed_pass(plan=plan, frame=f_hi, mat_reading=mat, out_dir=pdir, now=NOW)
        rd_stale = sb["run_tick"](now=NOW + MLC.LIVE_COUNT_FRESH_S + 60)
        assert rd_stale["effective_max_live"] == 2 and rd_stale["live_count"]["source"] == "fallback_stale", rd_stale


def s_switch_off_and_explicit_zero_bind():
    """Scenario 6: auto_max_live=false uses static max_live; static 0 always stops launches; hand edits still detected."""
    with sandbox(static_max_live=2, auto_enabled=True, auto_ceiling=4) as sb:
        plan, pdir, db = sb["plan"], sb["pdir"], sb["db"]
        mat = {"schema": 1, "at": NOW, "enabled": True, "mods": {
            m: {"decision": "slots_full", "owed": "build", "live": []} for m in MODS
        }}
        f_hi = sb["make_frame"](steven_left=95.0, steven_reset=RESET_15H, system_reset=RESET_15H, load=4.0)
        MLC.timed_pass(plan=plan, frame=f_hi, mat_reading=mat, out_dir=pdir, now=NOW)

        # Switch off -> static 2 binds.
        CS.set_values({"mod_pipeline.auto_max_live": False}, "turn off auto_max_live", p=str(db))
        rd_off = sb["run_tick"](now=NOW)
        assert rd_off["effective_max_live"] == 2 and rd_off["live_count"]["source"] == "static", rd_off
        assert len(rd_off["launched"]) == 2, rd_off

        # Re-enable auto, set static max_live=0 -> explicit zero wins AND maturation_hands records the real hand edit.
        sb["world"]["live"].clear()
        CS.set_values({"mod_pipeline.auto_max_live": True, "mod_pipeline.max_live": 0}, "explicit zero", p=str(db))
        rd_zero = sb["run_tick"](now=NOW + 60)
        assert rd_zero["effective_max_live"] == 0 and rd_zero["live_count"]["source"] == "static_zero", rd_zero
        assert rd_zero["launched"] == [], rd_zero
        edits = [a for a in MH.read_acts() if a.get("kind") == "settings_edit" and "max_live" in a.get("what", "")]
        assert len(edits) == 1 and "2 -> 0" in edits[0]["what"], edits


def s_acct_status_and_live_count_show_supply_load_demand():
    """Scenario 7: ./acct status and ./acct live-count show supply, load, demand, and never change the plan."""
    with sandbox(static_max_live=2, auto_enabled=True, auto_ceiling=4) as sb:
        plan, pdir = sb["plan"], sb["pdir"]
        rev_before = plan["rev"]
        f = sb["make_frame"](steven_left=70.0, steven_reset=RESET_15H, system_reset=RESET_15H, load=6.0)
        mat = {"schema": 1, "at": NOW, "enabled": True, "mods": {
            "FlowWorks": {"decision": "live", "live": ["rm-detached-fw"]},
            "Pyrelands": {"decision": "slots_full", "owed": "build", "live": []},
        }}
        MLC.timed_pass(plan=plan, frame=f, mat_reading=mat, out_dir=pdir, now=NOW)

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = AP.main(["live-count"])
        assert rc == 0, buf.getvalue()
        text = buf.getvalue()
        assert "MOD LIVE COUNT" in text and "supply" in text.lower() and "load" in text.lower() and "demand" in text.lower(), text

        buf_s = io.StringIO()
        with contextlib.redirect_stdout(buf_s):
            rc_s = AP.main(["status"])
        assert rc_s == 0, buf_s.getvalue()
        assert any(ln.startswith("MOD LIVE COUNT:") for ln in buf_s.getvalue().splitlines()), buf_s.getvalue()

        loaded_after, _ = AP.load_plan()
        assert loaded_after["rev"] == rev_before


def main():
    scenarios = [
        s_dec_seven_five_hand_edits_replaced_by_auto,
        s_overloaded_machine_halts_new_mod_slots,
        s_burn_mode_scales_up_for_waiting_mods,
        s_account_drain_or_stop_sets_zero,
        s_unmeasured_meter_or_stale_file_falls_back_safely,
        s_switch_off_and_explicit_zero_bind,
        s_acct_status_and_live_count_show_supply_load_demand,
    ]
    for fn in scenarios:
        fn()
        print(f"PASS {fn.__name__}")
    print(f"ALL {len(scenarios)} ACCEPTANCE SCENARIOS PASSED")


if __name__ == "__main__":
    main()
