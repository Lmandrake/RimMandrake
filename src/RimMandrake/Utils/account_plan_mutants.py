#!/usr/bin/env python3
"""Planted faults for selftest_account_plan.py (page design/specs/2026-11-24-account-plan-one-file/boundary.md): each
is one realistic fault in a COPY of the code, and the selftest must print a FAIL line that names the promise it breaks.
A control (no fault) must pass. A plant whose anchor is gone is an error by name, never a catch. Exit 0: every fault
caught. One fault may be listed under several promises: each of them must name it.

    python3 src/RimMandrake/Utils/account_plan_mutants.py [promise ...]
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parent
sys.path.insert(0, str(HERE))
import time_budget  # noqa: E402

P = "Utils/account_plan.py"
L = "Utils/account_limits.py"
MARKER = ('        if not r["ok"]:\n            return False, False, "its level reads %s" % r["state"]',
          '        if any(m.get("from") == a and m.get("under") for m in markers.values()):\n'
          '            return False, False, "a marker says that it was left at its line"\n'
          '        if not r["ok"]:\n            return False, False, "its level reads %s" % r["state"]')
PULL = ('    until = ended(rl, env, live)',
        '    until = bool(can) and bool(order) and order[0] != live      # the old rule: the first in the order pulls')
UNDO = ('commit(lambda _old: copy.deepcopy(h["before"]),', 'commit(lambda _old: copy.deepcopy(h["after"]),')
# (promise its FAIL line must name, file, old, new)
PLANTS = [
    ("live_account_stays_until_its_own_line", P, *PULL),
    # the fault of 2026-11-24 4:56 PM PST (RIMMANDRAKE_BURN_TO_LINE_WARNING_SWITCHED_AT_THREE): finished at the warning line
    ("the_account_burns_to_its_line", P, '    under = rl is None or (pl is not None and pl <= line)',
     '    under = rl is None or (pl is not None and warn is not None and pl <= warn)'),
    ("order_only_answers_which_account_is_next", P, 'nxt = best_of(ch, order) if ch else (can[0] if can else None)',
     'nxt = best_of(ch, order) if ch else (sorted(can)[0] if can else None)'),
    ("no_start_is_refused_for_a_preference", P, '    eta = None if not rate else (pl - warn) / rate\n',
     '    if pl <= warn + 2:\n        return {**base, "do": "soft", "why": "inside the soft zone: publish and finish"}\n'
     '    eta = None if not rate else (pl - warn) / rate\n'),
    ("a_rescue_switch_needs_points_worth_a_switch", P, '    if gain < N["switch_cost_pts"]:     # leaving', '    if gain <= 1e-9:     # leaving'),
    ("a_rescue_switch_waits_for_no_live_run", P, '    idle = runs is not None and not runs\n    delayed', '    idle = not runs\n    delayed'),
    ("an_unknown_burn_never_causes_a_switch", P, '    if rate is None or not live:\n        return None',
     '    if not live:\n        return None\n    rate = 4.0 if rate is None else rate'),
    ("a_hand_switch_is_respected", P, '    if pin or f.get("hand") or commanded(plan, f):', '    if pin or commanded(plan, f):'),
    ("a_hand_switch_is_respected", P, '    if pin or f.get("hand") or commanded(plan, f):', '    if pin or f.get("hand"):'),
    ("the_reason_is_one_checkable_line", P, '    if alt is not None and stay:\n        gain = stay["cost"] - others[alt]["cost"]',
     '    if False:\n        gain = stay["cost"] - others[alt]["cost"]'),
    ("the_forecast_is_the_pick", P, 'nxt = best_of(ch, order) if ch else (can[0] if can else None)', 'nxt = can[0] if can else None'),
    ("no_marker_decides", P, *MARKER),
    ("an_account_left_at_its_line_is_no_target", P,
     '    return max(AE.warning_line(rl["line"], None, N["account_end"]), rl["line"] + (rl["warn"] or 0)) + N["entry_margin_pct"]', '    return rl["line"]'),
    ("an_account_left_at_its_line_is_no_target", P, 'rl["line"] + (rl["warn"] or 0)) + N[', 'rl["line"]) + N['),
    ("an_account_left_at_its_line_is_no_target", P, 'if not ended(rules[a], env, a)] or (can if under else [])', ']'),
    ("a_refilled_account_is_a_target_at_once", P, *MARKER),
    ("unknown_never_gives_permission", P, '        return None if v is None else not v', '        return not v'),
    ("the_last_account_waits_at_its_wait_floor", P,
     '        line = rl["line"] if can else max(rl["line"], N["last_account_floor_pct"], SAFETY_LAST_ACCOUNT_FLOOR_PCT)\n        warn = max(',
     '        line = rl["line"]\n        warn = max('),
    ("a_level_not_confirmed_near_the_line_refuses_starts", P,
     '    if near_old and lr["age_min"] is not None and lr["age_min"] > fr["max_age_min"]:', '    if False:'),
    ("a_rescue_drain_in_flight_goes_on", P, 'f["draining"] or bool(last.get("draining"))', 'f["draining"]'),
    # the sweep of 2026-11-25: a run that did not end after its save order held the fleet at steven's line for 30 h
    ("a_level_not_read_is_no_pending_switch", P, ' and d["pct_left"] <= d["line"] and not d.get("unread")', ' and d["pct_left"] <= d["line"]'),
    ("a_failed_switch_off_an_account_above_its_line_stops_nothing", P, 'is_under and not stopped_here and not above:',
     'is_under and not stopped_here:'),
    ("a_stopped_fleet_switches_when_an_account_refills", P, '    under = under or stopped_end\n', ''),
    ("an_account_end_drain_ends_at_its_bound", P, 'and now - since >= bound * 3600 and not AE.has_emergency',
     'and False and not AE.has_emergency'),
    ("a_request_is_done_by_the_switchers_log", P, 'for q in open_requests(plan, f))\n', 'for q in active(plan["requests"], f["now"]))\n'),
    ("tick_drives_the_actuator", P, '        if near_end and not polled:', '        if False:'),
    ("tick_drives_the_actuator", P, '            can = [a for a in can if take(a)[1]] or can\n', '            pass\n'),
    ("tick_drives_the_actuator", P, 'if is_under and not (rl is None and pl is not None and pl > line):', 'if is_under:'),
    ("a_rescue_drain_in_flight_goes_on", P, '(0.0 if f.get("draining") else delayed):', 'delayed:'),
    ("an_account_outside_the_plan_is_left_alone", P, '    if live not in accts:       # somebody', '    if False:       # somebody'),
    ("a_step_that_is_not_alive_says_so", P, '" (NOT ALIVE NOW: %s)" % dead if dead else ""', '""'),
    ("one_file_binds_at_the_next_read", P,
     '    return max(AE.warning_line(rl["line"], None, N["account_end"]), rl["line"] + (rl["warn"] or 0)) + N["entry_margin_pct"]',
     '    return AE.warning_line(rl["line"], None, N["account_end"]) + 2'),
    ("a_bad_write_keeps_the_old_plan", P,
     '            bad = problems(new, writing=True)\n            if bad:\n                raise Refused("; ".join(bad))\n            new["rev"]',
     '            bad = problems(new, writing=True)\n            if bad:\n                with open(d / "history.jsonl", "a") as _mf:\n                    _mf.write("{}\\n")\n                raise Refused("; ".join(bad))\n            new["rev"]'),
    ("two_writers_lose_no_change", P,
     '        with C.txn(timeout=10.0) as conn:\n            cur = _store_read_in_txn(conn, S)',
     '        _pre = _store_read_plan()\n        with C.txn(timeout=10.0) as conn:\n            cur = {**_pre, "vals": _plan_to_settings(_pre["plan"], S)} if _pre["ok"] else _pre'),
    ("every_write_has_an_undo", P, *UNDO),
    ("a_write_is_never_refused_for_a_missing_flag", P,
     '            if not any(meta.get(k) for k in ("why", "owner_said", "by_card", "per_ruling")):\n                rec["why"] = "no reason given"',
     '            if not any(meta.get(k) for k in ("why", "per_ruling")):\n                raise Refused("a write needs --why")'),
    ("a_hold_needs_an_end_and_ends_by_itself", P, '<= now < stamp_or(h.get("ends"), 0)]', '<= now]'),
    ("a_request_is_done_by_the_switchers_log", P, 'stamp_or(s.get("ts"), 0) >= at for s in log)', 'False for s in log)'),
    ("whatif_writes_nothing", P, '        f = gather(now)\n        wa, wb = week_ahead(plan, f), week_ahead(new, f)',
     '        commit(fn, {"why": "mutant"})\n        f = gather(now)\n        wa, wb = week_ahead(plan, f), week_ahead(new, f)'),
    ("the_four_answers_stay_apart", P, '            lvl, mark = "UNMEASURED: %s" % (r.get("why") or r["state"]), age',
     '            lvl, mark = "0% left", age'),
    ("every_account_is_listed_as_left", P, '                out.append("  %-10s not on this machine" % a)', '                pass'),
    ("status_reads_no_slow_source", P, '    if slow:\n        try:\n            codex = meter_reading(', '    if True:\n        try:\n            codex = meter_reading('),
    ("the_tool_never_touches_a_credential", P, 'OK, NO, COULD_NOT_LOOK, REFUSED, FAILED, NONE = 0, 1, 2, 3, 4, 5',
     'OK, NO, COULD_NOT_LOOK, REFUSED, FAILED, NONE = 0, 1, 2, 3, 4, 5\nCRED = Path.home() / ".claude" / ".credentials.json"'),
    ("burn_mode_enters_on_measured_allowance_at_risk", P, '                on = risk >= bm["min_at_risk_pts"]', '                on = True'),
    ("burn_mode_never_counts_under_a_leave_line", P, '            usable = max(0.0, r["left"] - rl["line"])', '            usable = r["left"]'),
    ("burn_mode_does_not_raise_on_a_loaded_machine", P, '    raise_ok = load is not None and load <= cap', '    raise_ok = True'),
    ("burn_mode_ends_at_the_reset", P, '        elif h > bm["window_h"]:', '        elif False:'),
    ("the_reset_day_rule_is_plan_data", P, 'h is not None and 0 < h <= rd["hours"]', 'h is not None and 0 < h <= 24'),
    ("measures_count_erased_points_and_switches", P, '            if ra - ta > 6 * 3600:', '            if False:'),
    ("tick_drives_the_actuator", P,
     '    rc = ACT.check(decide_now, numbers_now, dry=dry,\n',
     '    rc = (lambda *a, **kw: 0)(decide_now, numbers_now, dry=dry,\n'),
    ("the_pass_always_has_rules", P, '    for h in reversed(history()):', '    for h in ():'),
    ("the_pass_always_has_rules", P, '            new.pop("driver", None)     # the key', '            pass     # the key'),
    ("a_dry_pass_acts_on_nothing", P, '        if not dry:\n            bm = publish_state(last["plan"], f, d)',
     '        if True:\n            bm = publish_state(last["plan"], f, d)'),
    ("a_hold_makes_the_pass_passive", P, '    if active(plan["holds"], clock()):\n        h = active(plan["holds"], clock())[0]',
     '    if False:\n        h = active(plan["holds"], clock())[0]'),
    ("the_act_is_the_actuators", P, 'def log(rec: dict) -> None:',
     'def drained(d, plan, live_runs):\n    return d\n\n\ndef log(rec: dict) -> None:'),
    ("census_lent_account_window_and_leave_line", P, '                        s[k] = value(v) if k in ("leave", "warn") else v',
     '                        s[k] = value(v) if k in ("leave", "warn") else s.get(k, v)'),
    ("census_fixed_priority_order", P, '                rank = {x: i for i, x in enumerate(a.accounts)}', '                rank = {x: 0 for x in a.accounts}'),
    ("census_set_floor_and_leave_line", P, '                        st[parts[2]] = value(v)', '                        pass'),
    ("census_hold_with_why_and_end", P, '"ends": lf["ends"], "why": words(a)})', '"ends": lf["ends"], "why": ""})'),
    ("census_one_week_allowance_ends_at_reset", P, '        if rs is not None:\n            end = rs if end is None else min(end, rs)',
     '        if rs is not None and end is not None:\n            end = min(end, rs)'),
    ("census_leave_line_relative_to_entry_level", P, '"line": clamp(max(plan["numbers"]["floor_pct"], e - entry_points(s)))',
     '"line": clamp(max(plan["numbers"]["floor_pct"], (e if env.left(a) is None else env.left(a)) - entry_points(s)))'),
    ("census_pin_account_now_plan_does_not_fight", P, '    pin = [p for p in active(plan["pins"], now) if p["account"] == live]', '    pin = []'),
    ("census_temporary_order_and_line_until_reset", P, '                    if acc in lines:\n                        s["leave"] = value(lines[acc])',
     '                    if acc in lines:\n                        pass'),
    ("census_line_by_time_of_day", P, '        d = datetime.fromtimestamp(self.now, TZ)\n        return d.hour * 60',
     '        d = datetime.fromtimestamp(self.now, timezone.utc)\n        return d.hour * 60'),
    ("census_switch_now_when_no_run_is_live", P, '        if q.get("now") or (runs is not None and not runs):', '        if True:'),
    ("census_use_until_pct_then_next", P, '                s["leave"] = lv\n            if sched is not None:', '                pass\n            if sched is not None:'),
    ("census_reorder_and_lower_line_until_reset", P, '                p["steps"] = new + p["steps"]', '                p["steps"] = p["steps"] + new'),
    ("census_no_rule_lives_in_prose", P, '        line = ln["line"] + (N["evening_share_pct"] if kind == "claude" else 0)', '        line = ln["line"]'),
    ("census_set_warn_and_emergency_numbers", P, '    cfg, fr = N["account_end"], N["fresh"]\n    hold = active(',
     '    cfg, fr = {**N["account_end"], "warn_pct": 2, "warn_fast_pct": 3}, N["fresh"]\n    hold = active('),
    ("census_refill_is_seen_from_the_meter_no_marker", P, *MARKER),
    ("census_codex_leave_line_in_the_same_plan", P, '    if r["left"] > rl["line"]:\n        return OK, "yes', '    if r["left"] > 25:\n        return OK, "yes'),
    ("status_shows_pool_pace_not_sets_it", P, '        out.append("BURN MODE %s: %s. %s" % (a, v["state"].upper(), v["why"]))', '        pass'),
    ("fault_stale_marker_kept_a_refilled_account_out", P, *MARKER),
    ("fault_forecast_disagreed_with_the_pick", P, *MARKER),
    ("fault_preference_switch_drained_at_eighteen_percent", P, *PULL),
    ("fault_plan_change_needed_edit_publish_pull", P, 'Path.home() / ".local/state/rimmandrake/account_plan")', 'HERE / "account_plan_state")'),
    ("fault_hand_hold_six_seconds_before_a_pass", P, '        p, w = plan_in_force(snapshot)\n        if p is None:',
     '        p, w = plan, None\n        if p is None:'),
    ("fault_stop_and_undo_crossed", P, *UNDO),
    # the gate, the machines, the readers' door (RIMMANDRAKE_WIRE_PLAN_READERS_NOBODY_READS_BURN_MODE_YET)
    ("can_use_is_the_one_answer_for_a_new_run", P, '    if a != live:\n        return NO, "NO: %s is not the live account', '    if False:\n        return NO, "NO: %s is not the live account'),
    ("can_use_is_the_one_answer_for_a_new_run", P, '    why = notice_refusal(f.get("notice"), now, carried)\n    if why:', '    why = notice_refusal(f.get("notice"), now, carried)\n    if False:'),
    ("can_use_is_the_one_answer_for_a_new_run", P, '    return at is not None and -NOTICE_FUTURE_S <= now - at <= NOTICE_FRESH_S', '    return at is not None'),
    ("can_use_is_the_one_answer_for_a_new_run", P, 'if (fresh_record(pd, now) and not pd.get("shadow") and pd.get("account") == account',
     'if (fresh_record(pd, now) and pd.get("account") == account'),
    ("can_use_is_the_one_answer_for_a_new_run", P, '            and pd.get("rev") == plan.get("rev") and (store_rev is None',
     '            and (store_rev is None'),
    ("can_use_is_the_one_answer_for_a_new_run", P, 'REFUSES = ("soft", "stop", "stopped", "switch", "hold")', 'REFUSES = ("stop", "stopped", "switch", "hold")'),
    ("can_use_is_the_one_answer_for_a_new_run", "rimflow/detached_helper.py", '        rc, text, role = AP.launch_gate(now, carried)\n',
     '        rc, text, role = AP.launch_gate(now, carried)\n        draining = "draining"  # noqa: F841\n'),
    ("a_carried_run_goes_until_the_line", P, 'and n.get("drain") and not (carried and not n.get("account_end")):', 'and n.get("drain") and not carried:'),
    ("a_carried_run_goes_until_the_line", P, 'if d["do"] in REFUSES and not (carried and not at_line and d["do"] != "stop" and d["do"] != "stopped"):',
     'if d["do"] in REFUSES and not (carried and not at_line):'),
    ("each_machine_on_the_account_gets_its_decision", P, '    return {**f, "live": account, "runs": None,', '    return {**f, "runs": None,'),
    ("each_machine_on_the_account_gets_its_decision", P, '        dm = {**d, "do": "soft", "drain": True, "account_end": under}', '        dm = {**d, "do": "soft", "drain": True, "account_end": False}'),
    ("each_machine_on_the_account_gets_its_decision", P, '    if not account:\n        msg = "COULD NOT LOOK: the live account of %s', '    if False:\n        msg = "COULD NOT LOOK: the live account of %s'),
    ("each_machine_on_the_account_gets_its_decision", P, '        if plan.get("machines"):    # a hold acts on nothing', '        if False:    # a hold acts on nothing'),
    ("each_machine_on_the_account_gets_its_decision", P, '        if d.get("warning"):\n            dm["warning_text"]', '        if False:\n            dm["warning_text"]'),
    ("a_push_that_fails_leaves_the_pass_whole", P, '        except Exception as e:  # noqa: BLE001  the pass goes on; the machine\'s own gate handles a missing notice',
     '        except ZeroDivisionError as e:  # noqa: BLE001  the pass goes on; the machine\'s own gate handles a missing notice'),
    ("a_push_that_fails_leaves_the_pass_whole", P, '            if ok:\n                rec = dict(n)', '            if True:\n                rec = dict(n)'),
    # RIMMANDRAKE_SWITCH_STEVEDESKTOP_PAST_A_RUN_THAT_ONLY_WAITS: the run that only waited, 2026-11-26
    ("a_machine_at_its_end_orders_its_runs_to_save", P, 'and not end.get("ordered_at") and bound > 0:', 'and bound > 0:'),
    ("a_machine_at_its_end_orders_its_runs_to_save", P, '            if carry and ok and n["state"] == "none":', '            if False:'),
    ("a_machine_at_its_end_orders_its_runs_to_save", P, 'return max(floor, h * 3600 if is_num(h) else 0), (', 'return 0, ('),
    ("a_machine_at_its_end_stops_a_run_that_does_not_end", P,
     '    if live and not (stopped is not None and now - stopped >= grace):', '    if live:'),
    ("a_machine_at_its_end_stops_a_run_that_does_not_end", P,
     'if stop is not None and stopped is None and now - since >= bound:', 'if False:'),
    ("a_machine_at_its_end_stops_a_run_that_does_not_end", P,
     'if AE.has_emergency(line, cfg) and is_num(pct) and pct <= cfg["emergency_pct"]:', 'if False:'),
    ("a_machine_at_its_end_stops_a_run_that_does_not_end", P,
     '            if ok:\n                end.update(stopped_at=iso(now)', '            if True:\n                end.update(stopped_at=iso(now)'),
    ("a_following_machine_that_cannot_look_refuses", P, '        if not fresh_record(n, now):\n            at = stamp(n.get("at")) if isinstance(n, dict) else None',
     '        if False:\n            at = stamp(n.get("at")) if isinstance(n, dict) else None'),
    ("a_following_machine_that_cannot_look_refuses", "rimflow/detached_helper.py", '    if rc == AP.NO or (rc == AP.COULD_NOT_LOOK and role == "follower"):', '    if rc == AP.NO:'),
    ("can_use_is_the_one_answer_for_a_new_run", "rimflow/detached_helper.py", '    if rc == AP.NO or (rc == AP.COULD_NOT_LOOK and role == "follower"):', '    if rc == AP.NO or rc == AP.COULD_NOT_LOOK:'),
    ("readers_take_the_rules_through_one_door", P, '    plan, why = plan_in_force()\n    if plan is None:\n        return None, why\n    now = time.time() if now is None else now',
     '    plan, why = load_plan()\n    if plan is None:\n        return None, why\n    now = time.time() if now is None else now'),
    ("readers_take_the_rules_through_one_door", "Utils/slot_allocator.py", '        out["pool"] = AP.pool_pace(plan, {"now": now, "rows": meter, "switches": None})',
     '        out["pool"] = AP.pool_pace(AP.first_plan(), {"now": now, "rows": meter, "switches": None})'),
    ("readers_take_the_rules_through_one_door", "rimflow/account_pick.py", '            order = (account_plan.rules_now()[0] or {}).get("order")', '            order = ["steven", "system", "lukas"]'),
    ("the_allocator_raises_its_pace_to_the_target_burn", "Utils/slot_allocator.py", '    if bm.get("raise_ok") is not True:', '    if False:'),
    ("the_allocator_raises_its_pace_to_the_target_burn", "Utils/slot_allocator.py", '    if at is None or not -300 <= now - at <= BURN_MODE_FRESH_S:', '    if at is None:'),
    ("the_allocator_raises_its_pace_to_the_target_burn", "Utils/slot_allocator.py", '(bm.get("accounts") or {}).get(inp.get("account"))', '(bm.get("accounts") or {}).get("steven")'),
    ("codex_door_asks_the_plan", "Utils/codex_advice.py", '    return {"state": {AP.OK: "OK", AP.NO: "LINE"}.get(rc, "UNMEASURED"), "why": line}', '    return {"state": {AP.OK: "OK", AP.NO: "OK"}.get(rc, "UNMEASURED"), "why": line}'),
    ("codex_door_asks_the_plan", "Utils/codex_advice.py", '    return {"state": {AP.OK: "OK", AP.NO: "LINE"}.get(rc, "UNMEASURED"), "why": line}', '    return {"state": {AP.OK: "OK", AP.NO: "LINE"}.get(rc, "LINE"), "why": line}'),
    ("codex_door_asks_the_plan", "Utils/codex_advice.py", '    if adv["state"] == "LINE":\n        print(', '    if adv["state"] == "LINE" and not required:\n        print('),
    ("status_and_help_are_the_operators_page", P, '                if a and (can is None or a in can)), None) or (can[0] if can else None)', '                if a), None) or (can[0] if can else None)'),
    ("status_and_help_are_the_operators_page", P, '        if isinstance(n, dict) and n.get("account") == live:\n            out.append("      %s is on %s too', '        if isinstance(n, dict):\n            out.append("      %s is on %s too'),
    ("status_and_help_are_the_operators_page", P, 'epilog=PAGE,', 'epilog=None,'),
    ("status_and_help_are_the_operators_page", P, '    if AE.has_emergency(line, cfg):\n        out.append("      at %s%%: each Claude process is paused', '    if False:\n        out.append("      at %s%%: each Claude process is paused'),
    ("status_and_help_are_the_operators_page", P, '    out += end_lines(plan, f, d)\n', ''),
    # the line schedule (design/specs/2026-11-27-account-line-schedule/boundary.md)
    ("ls_hold_and_ramp_give_the_line_of_the_moment", P,
     '        pct = pts[j - 1]["pct"] + (pts[j]["pct"] - pts[j - 1]["pct"]) * (t - a) / (b - a)', '        pct = pts[j]["pct"]'),
    ("ls_a_point_at_the_reset_is_its_end", P, '        if raw > reset and raw - reset <= SNAP_S:', '        if False:'),
    ("ls_a_point_past_the_reset_is_dropped_and_said", P, '        if x["outside"]:\n            notes.append(', '        if False:\n            notes.append('),
    ("ls_a_point_at_the_reset_is_its_end", P, '        raw = next_moment(p, start - SNAP_S if i == 0 else prev)', '        raw = next_moment(p, start if i == 0 else prev)'),
    ("ls_an_unreadable_schedule_uses_its_highest_percent", P, '        hi = clamp(lv if is_num(lv) else 100.0)', '        hi = 0.0'),
    ("ls_an_unreadable_schedule_uses_its_highest_percent", P, '            elif writing:\n                try:\n                    pts = parse_schedule(',
     '            else:\n                try:\n                    pts = parse_schedule('),
    ("ls_a_schedule_is_set_in_one_line", P, '    s["leave"] = max(x["pct"] for x in pts)', '    s["leave"] = pts[-1]["pct"]'),
    ("ls_a_schedule_is_set_in_one_line", P, '    elif k == "schedule":\n        put_schedule(p, s, v)\n', ''),
    ("ls_a_bad_schedule_is_refused_at_the_command", P, '        if i == 0 and how == "ramp":', '        if False:'),
    ("ls_a_bad_schedule_is_refused_at_the_command", P, '        if pct < floor:', '        if False:'),
    ("ls_a_bad_schedule_is_refused_at_the_command", P, '                if out:\n                    raise Refused("%s falls outside the week',
     '                if False:\n                    raise Refused("%s falls outside the week'),
    ("ls_a_flat_line_clears_the_schedule", P, '            else:\n                s.pop("schedule", None)     # a flat number again',
     '            else:\n                pass     # a flat number again'),
    ("ls_a_schedule_replaces_the_reset_day_rule", P, '        day = not specific_line and a in rd["accounts"]', '        day = a in rd["accounts"]'),
    ("ls_the_live_plan_replays_pass_for_pass", P, '        day = not specific_line and a in rd["accounts"]',
     '        day = specific_line and a in rd["accounts"]'),
    ("ls_the_live_plan_replays_pass_for_pass", P, '        line = ln["line"] + (N["evening_share_pct"] if kind == "claude" else 0)',
     '        line = ln["line"] + (N["evening_share_pct"] if kind == "claude" else 0) + (0.5 if kind == "meter" else 0)'),
    ("ls_every_reader_gets_the_line_from_one_function", P, '            ln = line_of_step(plan, s, a, env, numeric_only=True)\n            if ln is not None:\n                return ln["line"]',
     '            if not isinstance(s["leave"], str):\n                return s["leave"]'),
    ("ls_the_week_ahead_follows_the_schedule", P, '            if rl.get("schedule"):      # a line schedule: what the reset erases is above the line at the reset',
     '            if False:      # a line schedule: what the reset erases is above the line at the reset'),
    ("ls_status_plan_forecast_show_the_schedule", P, '    out += schedule_lines(plan, f)\n    if f.get("slow_at"):', '    if f.get("slow_at"):'),
    ("ls_measures_count_the_reserve", P, '                    um[a] += round(min(tb - ta, 6 * 3600) / 60)', '                    um[a] += 0'),
    ("ls_measures_count_the_reserve", P, '            w["dark_s"] += min(nxt - t, 900)', '            w["dark_s"] += 0'),
    # the faults of 2026-11-29 12:10 AM PST (RIMMANDRAKE_READ_ACCOUNT_LEVEL_AT_ONCE_AFTER_RESET_SOFT_HELD_STARTS): the
    # pass judged freshness only at its own time, and its poll gap (6 min) was longer than its beat (5 min)
    ("a_level_near_the_line_is_read_before_it_goes_old", P,
     '        ahead = 0 if pl <= warn + 1 else ACT.PASS_BEAT_S / 60.0\n', '        ahead = 0\n'),
    ("a_soft_unread_level_is_polled_at_each_pass", "Utils/account_actuator.py",
     'else min(plan["fresh"]["max_age_min"] * 60, PASS_BEAT_S - REPEAT_S)', 'else plan["fresh"]["max_age_min"] * 60'),
    ("a_soft_unread_level_is_polled_at_each_pass", P, 'it is read; %s" % (live,', 'it is read%.0s" % (live,'),
    # RIMMANDRAKE_HOLD_ACCOUNT_LINE_FOR_NEW_RUNS_KEEP_CONDUCTOR_WINDOW: hold line for new runs, keep named window alive
    ("a_protected_line_can_keep_a_named_window_alive", P, '        if keep_win and pl is not None and pl > em_pct:', '        if False:'),
    ("a_protected_line_can_keep_a_named_window_alive", P, '        if keep_win and pl is not None and pl > em_pct:', '        if keep_win and pl is not None:'),
    ("a_protected_line_can_keep_a_named_window_alive", "Utils/account_actuator.py", '"switch_pending": state == "soft" and not unread and not (keep_win and not d.get("near_emergency")),', '"switch_pending": state == "soft" and not unread,'),
    ("a_protected_line_can_keep_a_named_window_alive", "Utils/account_actuator.py", '"switch_pending": state == "soft" and not unread and not (keep_win and not d.get("near_emergency")),', '"switch_pending": state == "soft" and not unread and not keep_win,'),
    # the fault of 2026-12-22: `step set NAME --ends ...` printed DONE and changed nothing
    ("every_step_flag_changes_its_field_or_is_refused", P, '    out += [(k, getattr(a, attr)) for _flag, attr, k in STEP_FIELD_FLAGS if getattr(a, attr) is not None]',
     '    out += [(k, getattr(a, attr)) for _flag, attr, k in STEP_FIELD_FLAGS if getattr(a, attr) is not None and a.act == "add"]'),
    ("a_write_that_changes_nothing_says_no_change", P, '            if not meta.get("create") and {**new, "rev": 0} == {**old, "rev": 0}:',
     '            if False:'),
    ("plan_lists_no_step_that_has_ended", P, 'over = [s["name"] for s in plan["steps"] if step_over(s, env)]', 'over = []'),
    ("plan_lists_no_step_that_has_ended", P, 'return any(e is not None and e <= env.now for e in ends)', 'return any(e is not None and e < env.now for e in ends)'),
    ("the_pass_takes_ended_steps_out_of_the_plan", P, '            gone = drop_ended_steps(f)\n', '            gone = []\n'),
    ("the_pass_takes_ended_steps_out_of_the_plan", P, 'p["steps"] = [s for s in p["steps"] if s["name"] not in gone]',
     'p["steps"] = [s for s in p["steps"] if not s.get("ends")]'),
    ("limits_name_each_limit_in_force", L, '"old": ends is None or (at is not None and now - at > OLD_DAYS * 86400)', '"old": ends is None'),
    ("limits_name_each_limit_in_force", L, '        if h.get("undoes") or str(h.get("cmd", "")).startswith("restore"):\n            continue\n        if _def(', '        if _def('),
    ("limits_name_each_limit_in_force", L, 'return PROVIDER_ACCOUNTS.get(str(provider).lower()) or', 'return'),
    ("limits_name_each_limit_in_force", L, 'stop_at = max(N["account_end"]["emergency_pct"], N["floor_pct"])', 'stop_at = N["floor_pct"]'),
    ("limits_name_each_limit_in_force", L, 'out[a][-1]["old"] = out[a][-1]["old"] and stop_at > N["floor_pct"]', 'pass'),
    ("a_share_is_kept_for_kinds_of_work_by_a_field", P, '    if kind in kept and r["left"] > 0:', '    if False:'),
    ("a_share_is_kept_for_kinds_of_work_by_a_field", P, '    if kind in kept and r["left"] > 0:', '    if kept and r["left"] > 0:'),
    ("a_share_is_kept_for_kinds_of_work_by_a_field", P, '    if kind in kept and r["left"] > 0:', '    if kind in kept:'),
    ("a_share_is_kept_for_kinds_of_work_by_a_field", P, '                    s["reserve_for"] = kept\n', '                    pass\n'),
    ("a_share_is_kept_for_kinds_of_work_by_a_field", P, '    elif k == "why" and kind_in_words(v):', '    elif False:'),
    ("a_share_is_kept_for_kinds_of_work_by_a_field", "rimflow/codex_art_only.py", '(k in DOOR_KIND.values() and door == "ask")', '(k == "art" and door == "ask")'),
    # the fault of 2026-12-30: a new field blinded each older copy
    ("a_field_that_a_reader_does_not_know_blinds_no_gate", P, '        if extra and writing:', '        if extra:'),
    ("a_field_that_a_reader_does_not_know_blinds_no_gate", P, '        if extra and writing:', '        if False:'),
    ("a_field_that_a_reader_does_not_know_blinds_no_gate", P, '            elif writing and (not reserved_kinds(s)', '            elif (not reserved_kinds(s)'),
    ("a_field_that_a_reader_does_not_know_blinds_no_gate", P, '    if rl.get("unknown") and r["left"] <= rl["line"]:', '    if False:'),
    ("a_field_that_a_reader_does_not_know_blinds_no_gate", "rimflow/control_settings.py", '            if not extra or unknown is not None:', '            if not extra:'),
    # the fault of 2026-12-30: the gate refused what the screen did not say
    ("limits_show_each_refusal_of_the_gate", L, '        refused = [k for k in every if AP.can_use(plan, f, a, kind=k)[0] == AP.NO]', '        refused = []'),
    ("limits_show_each_refusal_of_the_gate", L, '            out[a] += refused_unnamed(plan, f, a, out[a], live)', '            pass'),
    ("limits_show_each_refusal_of_the_gate", L, '        return word\n    return W.none_of', '        return None\n    return W.none_of'),
    ("limits_show_each_refusal_of_the_gate", L, 'if rc == AP.NO and not any(k in r.get("refuses", ()) and r.get("sign") for r in rows):', 'if False:'),
    ("limits_say_where_each_account_is_live", L, 'ok = AP.fresh_record(n, f["now"]) and n.get("account")', 'ok = n and n.get("account")'),
    ("limits_say_where_each_account_is_live", L, '"notice": x["notice"]} if "notice" in x else f, a)', '"notice": None} if "notice" in x else f, a)'),
    ("a_limit_that_cannot_be_read_is_said", L, 'blind[a].append("the stops of the control store: %s: %s" % (type(e).__name__, e))', 'pass'),
    ("a_limit_that_cannot_be_read_is_said", L, 'return AP.COULD_NOT_LOOK if blind else AP.OK', 'return AP.OK'),
    ("readings_say_when_a_run_saves", P, 'return AE.warning_line(N["floor_pct"], burn, {**E', 'return AE.warning_line(N["floor_pct"], None, {**E'),
    ("the_pass_reads_an_unknown_account_again", P, "    if again:\n        again()\n", ""),
    ("readings_say_when_a_run_saves", P, 'up = max(0, E["emergency_pct"] - N["floor_pct"])', 'up = 0'),
]


def run(plant=None):
    """-> (rc, output) of the selftest in a copy of src/RimMandrake's code folders, with the plant in."""
    tmp = Path(tempfile.mkdtemp(prefix="account_plan_mutant_"))
    try:
        root = tmp / "src" / "RimMandrake"
        for d in ("Utils", "rimflow", "contracts"):     # contracts: account_pick imports role_launch, which reads it
            shutil.copytree(SRC / d, root / d, ignore=shutil.ignore_patterns("__pycache__", "*.png", "*.dll"))
        if plant:
            p = root / plant[1]
            s = p.read_text(encoding="utf-8")
            if s.count(plant[2]) != 1:
                return None, "anchor found %d times" % s.count(plant[2])
            p.write_text(s.replace(plant[2], plant[3]), encoding="utf-8")
        r = subprocess.run([sys.executable, str(root / "Utils" / "selftest_account_plan.py")], capture_output=True, text=True,
                           timeout=time_budget.CALL_S, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=""))
        return r.returncode, r.stdout + r.stderr
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv=None):
    from concurrent.futures import ThreadPoolExecutor
    raw = list(sys.argv[1:] if argv is None else argv)
    if "-h" in raw or "--help" in raw:
        print(__doc__)
        return 0
    only = {x.replace("-", "_") for x in raw}
    known = {p[0] for p in PLANTS}
    unknown = sorted(only - known)
    if unknown:
        print("REFUSED: unknown promise(s): %s" % ", ".join(unknown))
        return 2
    plants = [p for p in PLANTS if not only or p[0] in only]
    rc, out = run()
    if rc != 0 or "selftest_account_plan: 0 FAIL" not in out:
        print("CONTROL RED: the harness proves nothing:\n" + out)
        return 3
    bad = 0
    with ThreadPoolExecutor(3) as ex:     # each run has its own copy and its own scratch dirs
        for p, (rc, out) in zip(plants, ex.map(run, plants)):
            fails = [x for x in out.splitlines() if x.startswith("FAIL  ")]
            named = [x for x in fails if x[6:].startswith(p[0])]
            ok = rc == 1 and bool(named)
            bad += not ok
            print("%s %s: %s -> %s" % ("caught " if ok else "MISSED ", p[0], p[2].strip().splitlines()[0][:70],
                                       named[0][6:] if named else (out if rc is None else "%d other FAIL(s): %s" % (
                                           len(fails), fails[:1]))))
    print("account_plan_mutants: %s (%d of %d caught, control green)" % ("FAIL" if bad else "PASS", len(plants) - bad, len(plants)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
