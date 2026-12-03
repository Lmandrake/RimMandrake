#!/usr/bin/env python3
"""selftest: offline account-plan double-switch simulator.

Item: RIMMANDRAKE_STOP_ACCOUNT_PLAN_DOUBLE_SWITCH_FIVE_SEQUENCES_SIM_FOUND (and
RIMMANDRAKE_CLOSE_SWITCH_REQUEST_ONCE_MET_OLD_ONE_REFIRED).

Drives the real account_plan.decide() (plus legacy_view, change_of, _close_met_requests and
account_actuator.pull_waits / manual_switch) against a fake clock at 300 s passes across a noon Pacific
account reset. Offline only: fake clock, scratch temp dir, zero live reads or writes.

Modes:
  python3 src/RimMandrake/Utils/selftest_account_plan_double_switch.py           # fast targeted suite (< 5 s, ./publish door)
  python3 src/RimMandrake/Utils/selftest_account_plan_double_switch.py --grid    # 1,440-scenario Cartesian sweep (526 s on
                                                                                 # SteveDesktop, 2026-12-03); exit 1 when any
                                                                                 # double switch inside 1 h was not asked for
  python3 src/RimMandrake/Utils/selftest_account_plan_double_switch.py --probes  # owner-choice / stop-at-test probes
"""
import argparse
import atexit
import copy
import itertools
import os
# Live-read guard (rimflow/selftest_live_read_guard.py): fixed quiet load so no verdict moves with host load.
os.getloadavg = lambda: (0.5, 0.5, 0.5)
import shutil
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
TMP = Path(tempfile.mkdtemp(prefix="selftest_account_plan_double_switch_"))
atexit.register(lambda: shutil.rmtree(TMP, ignore_errors=True))
os.environ["RM_UNDER_SELFTEST"] = "1"
os.environ["RM_ACCOUNT_PLAN_DIR"] = str(TMP / "plan")
os.environ["RM_SWITCH_PLAN_DIR"] = str(TMP / "out")
os.environ["RM_ACCOUNTS_DIR"] = str(TMP / "accounts")
os.environ["RM_CONTROL_DB"] = str(TMP / "control.db")
os.environ["RM_DISPATCHER_STATE"] = str(TMP / "state")
os.environ["RM_OPS_WATCH_DIR"] = str(TMP / "ops_watch")
os.environ.pop("RM_ACCOUNT_PLAN_FRAME", None)

sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "rimflow"))
import account_actuator as ACT  # noqa: E402
import account_plan as AP  # noqa: E402

WEEK = 7 * 86400
NOON = AP.stamp("2026-12-02T12:00:00-08:00")
RUN = ["rm-detached-sim-1"]
FAILS = []


def check(name, ok, detail=""):
    print(("ok    " if ok else "FAIL  ") + name + ("" if ok or not detail else ": " + str(detail)[:500]))
    if not ok:
        FAILS.append(name)


def make_plan(kind="BASE"):
    p = AP.first_plan()
    p.pop("ledger_item", None)
    if kind == "OPEN":
        s = p["steps"][AP.find_step(p, "steven")]
        s["leave"] = 5
        s.pop("when", None)
    elif kind == "TEMP_LINE":
        s = p["steps"][AP.find_step(p, "system")]
        s["leave"] = 50
        p["steps"].insert(0, {
            "name": "system.tmp", "use": "system", "leave": 5,
            "from": AP.iso(NOON - 6 * 3600), "ends": AP.iso(NOON),
        })
    return p


def add_cli_switch(plan, account, at, now_flag=False, ends=None, why="sim"):
    class A:
        pass
    a = A()
    a.cmd = "switch"
    a.account = account
    a.now = now_flag
    a.for_ = None
    a.until = AP.iso(ends) if ends is not None else None
    a.until_reset = None
    a.why = why
    a.owner_said = None
    a.by_card = None
    a.per_ruling = None
    fn, _ = AP.change_of(a, at)
    return fn(copy.deepcopy(plan))


def simulate(scenario: dict) -> dict:
    """Run one deterministic simulation over [t_start, t_end] at step_s (default 300 s)."""
    t_start = scenario.get("t_start", NOON - 3600)
    t_end = scenario.get("t_end", NOON + 3600)
    step_s = scenario.get("step_s", 300)

    plan = copy.deepcopy(scenario["plan"])
    live = scenario["live"]
    levels = dict(scenario["levels"])
    resets = dict(scenario["resets"])
    burn_h = scenario.get("burn_h", 4.0)
    runs_fn = scenario.get("runs_fn", lambda t, lv: [])
    events = sorted(scenario.get("events", []), key=lambda e: e["at"])
    ev_idx = 0

    switches = []
    markers = {}
    state = {}
    notice = {}
    draining = False
    plan_switches = []
    met_requests = set()
    stops = []

    class FakeACT:
        @staticmethod
        def save_state(_st):
            pass

    t = t_start
    while t <= t_end:
        while ev_idx < len(events) and events[ev_idx]["at"] <= t:
            ev = events[ev_idx]
            ev_idx += 1
            kind = ev["kind"]
            if kind == "hand_switch":
                frm, to = live, ev["to"]
                if frm != to:
                    switches.append({"op": "use", "changed": True, "from": frm, "to": to, "ts": AP.iso(ev["at"])})
                    plan_switches.append({"at": ev["at"], "from": frm, "to": to, "by": "hand",
                                          "why": ev.get("why", "hand switch")})
                    live = to
                    draining = False
                    notice = {}
            elif kind == "cli_switch":
                plan = add_cli_switch(plan, ev["to"], ev["at"], now_flag=ev.get("now", False),
                                      ends=ev.get("ends"), why=ev.get("why", "cli"))
            elif kind == "raw_request":
                plan.setdefault("requests", []).append(copy.deepcopy(ev["req"]))
            elif kind == "hold":
                plan.setdefault("holds", []).append({
                    "id": ev.get("id", "H1"), "at": AP.iso(ev["at"]),
                    "ends": AP.iso(ev["ends"]), "why": ev.get("why", "hold"),
                })
            elif kind == "release_hold":
                plan["holds"] = [h for h in plan.get("holds", []) if h not in AP.active(plan.get("holds", []), ev["at"])]
            elif kind == "pin":
                plan.setdefault("pins", []).append({
                    "account": ev["account"], "at": AP.iso(ev["at"]),
                    "ends": AP.iso(ev["ends"]), "why": ev.get("why", "pin"),
                })
            elif kind == "unpin":
                plan["pins"] = [p for p in plan.get("pins", []) if p not in AP.active(plan.get("pins", []), ev["at"])]
            elif kind == "manual_live_no_log":
                live = ev["to"]
                draining = False
                notice = {}
            elif kind == "set_burn":
                burn_h = ev["burn_h"]

        for a in list(resets):
            while resets[a] is not None and resets[a] <= t:
                levels[a] = 100.0
                resets[a] += WEEK
                if (state.get("account_end") or {}).get("account") == a:
                    state.pop("account_end", None)

        rows = {}
        for a in ("steven", "system", "lukas"):
            rs = resets[a]
            rows[a] = {
                "source": "MEASURED",
                "week_pct_left": round(levels[a], 2),
                "week_pct_used": round(100.0 - levels[a], 2),
                "hours_to_week_reset": round((rs - t) / 3600.0, 4) if rs is not None else None,
                "week_resets_at": AP.iso(rs) if rs is not None else None,
                "stale": False,
                "age_min": 1.0,
            }

        runs = runs_fn(t, live)
        active_requests = AP.active(plan["requests"], t)
        met_requests.update(AP._req_key(q) for q in active_requests if q["to"] == live)
        if not AP.active(plan.get("holds", []), t):
            AP._close_met_requests(plan, live, t, state, FakeACT)

        hand = bool(ACT.manual_switch((switches or [None])[-1], markers, live, history=switches)) if switches else False
        f = {
            "now": t, "live": live, "runs": list(runs) if runs is not None else None, "rows": rows,
            "burn_h": burn_h, "burn_live": {"rate": (burn_h or 0.0) / 60.0, "stale": burn_h is None, "age_s": 0},
            "switches": list(switches), "hand": hand, "markers": copy.deepcopy(markers),
            "state": copy.deepcopy(state), "notice": copy.deepcopy(notice), "draining": draining,
            "codex": {**AP.reading(None, t), "burn_h": None}, "genai": ["absent", None], "load": 2.0, "ncpu": 14,
        }
        d = AP.decide(plan, f, polled=True)
        lv = AP.legacy_view(plan, f)

        if d["do"] == "soft" and d.get("account_end"):
            ep = state.setdefault("account_end", {"account": live, "warn_line": d.get("warn_line"), "line": d.get("line")})
            ep.setdefault("save_at", AP.iso(t))
            notice = {"state": "soft", "drain": True, "account_end": True, "account": live,
                      "since": notice.get("since") if notice.get("drain") and notice.get("account") == live else AP.iso(t),
                      "at": AP.iso(t)}
            draining = False
        elif d["do"] == "soft" and d.get("drain"):
            notice = {"state": "soft", "drain": True, "account_end": False, "account": live,
                      "since": notice.get("since") if notice.get("drain") and notice.get("account") == live else AP.iso(t),
                      "at": AP.iso(t)}
            draining = True
        elif d["do"] == "switch":
            if ACT.pull_waits(d, lv, runs):
                bound = lv["pull_drain_max_s"]
                since = AP.stamp(notice.get("since")) if notice.get("state") == "soft" and notice.get("drain") else None
                if since is None or t - since < bound:
                    notice = {"state": "soft", "drain": True, "account_end": False, "account": live,
                              "since": AP.iso(since) if since is not None else AP.iso(t), "at": AP.iso(t)}
                    draining = True
                    d = {"do": "drain", "to": d["to"], "why": d["why"]}
            if d["do"] == "switch":
                arm_delay = scenario.get("arm_delay_s", 0)
                land_t = t + arm_delay
                frm, to = live, d["to"]
                key = d.get("key") or ACT.switch_key(frm, to, rows.get(to))
                markers[key] = {
                    "phase": "done", "at": AP.iso(t), "ended": AP.iso(land_t),
                    "from": frm, "to": to, "under": d.get("under"), "line": d.get("line"),
                }
                switches.append({"op": "use", "changed": True, "from": frm, "to": to, "ts": AP.iso(land_t)})
                why = d.get("why", "")
                request_key = None
                if why.startswith("requested at "):
                    matching = [
                        q for q in active_requests if q["to"] == to and why.startswith(
                            "requested at %s: switch to %s (%s)" % (
                                AP.pacific(AP.stamp(q["at"])), to, q.get("why") or "no reason given"
                            )
                        )
                    ]
                    if matching:
                        request_key = AP._req_key(max(reversed(matching), key=lambda q: AP.stamp(q["at"])))
                plan_switches.append({
                    "at": land_t, "from": frm, "to": to, "by": "plan",
                    "under": bool(d.get("under")), "why": why,
                    "request_key": request_key, "request_already_met": request_key in met_requests,
                })
                met_requests.update(AP._req_key(q) for q in AP.active(plan["requests"], land_t) if q["to"] == to)
                live = to
                state.pop("stopped", None)
                state.pop("account_end", None)
                notice = {"state": "none", "drain": False, "account": live, "at": AP.iso(land_t)}
                draining = False
        elif d["do"] == "stop":
            stops.append(t)
            state["stopped"] = {"account": live, "at": AP.iso(t), "key": d.get("key")}
            notice = {"state": "stop", "account": live, "at": AP.iso(t)}
            draining = False
        elif d["do"] == "start":
            state.pop("stopped", None)
            notice = {"state": "none", "drain": False, "account": live, "at": AP.iso(t)}
            draining = False
        elif d["do"] == "normal":
            if not d.get("warning"):
                if (state.get("account_end") or {}).get("account") == live and (d.get("pct_left") or 0) > (d.get("warn_line") or 0) + 5:
                    state.pop("account_end", None)
            notice = {"state": "none", "drain": False, "account": live, "at": AP.iso(t)}
            draining = False

        if not state.get("stopped") and burn_h:
            levels[live] = max(0.0, levels[live] - burn_h * (step_s / 3600.0))

        t += step_s

    plan_only = [s for s in plan_switches if s["by"] == "plan"]
    double_plan = [(a, b, b["at"] - a["at"]) for a, b in zip(plan_only, plan_only[1:]) if b["at"] - a["at"] <= 3600]
    double_any = [(a, b, b["at"] - a["at"]) for a, b in zip(plan_switches, plan_switches[1:])
                  if b["at"] - a["at"] <= 3600 and (a["by"] == "plan" or b["by"] == "plan")]
    return {"name": scenario["name"], "switches": plan_switches, "stops": stops,
            "double_plan": double_plan, "double_any": double_any}


def classify(sw: dict) -> str:
    w = sw["why"]
    if "requested at" in w:
        return "request"
    if "no step uses" in w:
        return "window_closed(rl=None)"
    if "rescue:" in w:
        return "rescue"
    if "is at its" in w:
        return "account_end(line)"
    if "the step" in w and "ends:" in w:
        return "step_until"
    if "stopped on" in w:
        return "stopped_refill"
    return w[:40]


def is_operator_commanded_second(sw2: dict, sw1: dict = None) -> bool:
    """True when the second switch in a <= 1 h pair is a distinct explicit operator request, or is the exit at the
    window's end after an explicit --now into a window that the first switch's note said was closing."""
    if sw2.get("request_key") and not sw2["request_already_met"]:
        return True
    return bool(sw1) and "the plan leaves" in sw1["why"] and classify(sw2) == "window_closed(rl=None)"


def fmt_sw(s: dict) -> str:
    return "%s %s->%s (%s; %s)" % (AP.pacific(s["at"]), s["from"], s["to"], s["by"], s["why"][:90])


def check_grid_request_replay():
    from contextlib import redirect_stdout
    from io import StringIO
    from unittest.mock import patch

    requested_at = NOON - 3600
    plan = make_plan("OPEN")
    plan["requests"] = [
        {"to": "steven", "at": AP.iso(requested_at), "ends": AP.iso(NOON + 3600), "now": False, "why": "stay"},
    ]
    scenario = {
        "name": "grid_already_met_request_replay", "plan": plan, "live": "steven",
        "levels": {"steven": 85.0, "system": 80.0, "lukas": 60.0},
        "resets": {"steven": NOON + 140 * 3600, "system": NOON, "lukas": NOON + 120 * 3600},
        "t_end": NOON + 300,
    }

    def replay(_plan, frame, **_kwargs):
        if frame["now"] == NOON:
            return {"do": "switch", "to": "system", "why": "rescue: move to system"}
        if frame["now"] == NOON + 300:
            return {"do": "switch", "to": "steven",
                    "why": "requested at %s: switch to steven (stay)" % AP.pacific(requested_at)}
        return {"do": "normal"}

    output = StringIO()
    with patch.object(AP, "decide", replay), patch(
        __name__ + ".build_grid_scenarios", return_value=[scenario]
    ), redirect_stdout(output):
        rc = run_grid()
    check("grid_already_met_request_replay: grid fails on an unasked return", rc == 1, output.getvalue())


# ------------------------------------------------------------------ Order 10 targeted checks (fast default suite)
def run_default():
    t0 = time.monotonic()

    check_grid_request_replay()

    # T01: exact production fault (2026-12-02 12:11:08 PM PST)
    p = make_plan("OPEN")
    p["requests"] = [
        {"to": "steven", "at": AP.iso(NOON - 22 * 3600 - 300), "ends": AP.iso(NOON + 2 * 3600 - 300), "now": False, "why": "old steven"},
        {"to": "system", "at": AP.iso(NOON - 600), "ends": AP.iso(NOON + 23 * 3600), "now": False, "why": "move to system"},
    ]
    r = simulate({
        "name": "T01_prod_fault_already_live_plus_newer_req_raw", "plan": p, "live": "steven",
        "levels": {"steven": 85.0, "system": 95.0, "lukas": 60.0},
        "resets": {"steven": NOON + 140 * 3600, "system": NOON, "lukas": NOON + 120 * 3600}, "burn_h": 4.0,
    })
    check("T01_prod_fault_already_live_plus_newer_req_raw: no double-switch", not r["double_any"], r["switches"])

    # T02: CLI switch A (already live) then CLI switch B
    r = simulate({
        "name": "T02_already_live_plus_newer_req_cli", "plan": make_plan("OPEN"), "live": "steven",
        "levels": {"steven": 85.0, "system": 95.0, "lukas": 60.0},
        "resets": {"steven": NOON + 140 * 3600, "system": NOON, "lukas": NOON + 120 * 3600}, "burn_h": 4.0,
        "events": [
            {"kind": "cli_switch", "at": NOON - 3600, "to": "steven", "why": "old"},
            {"kind": "cli_switch", "at": NOON - 600, "to": "system", "why": "new"},
        ],
    })
    check("T02_already_live_plus_newer_req_cli: no double-switch", not r["double_any"], r["switches"])

    # T03: two pending raw requests from third account queued while run live
    p = make_plan("OPEN")
    p["requests"] = [
        {"to": "steven", "at": AP.iso(NOON - 1800), "ends": AP.iso(NOON + 22 * 3600), "now": False, "why": "first"},
        {"to": "system", "at": AP.iso(NOON - 900), "ends": AP.iso(NOON + 23 * 3600), "now": False, "why": "second"},
    ]
    r = simulate({
        "name": "T03_two_pending_requests_from_third_acct_raw", "plan": p, "live": "lukas",
        "levels": {"steven": 85.0, "system": 80.0, "lukas": 60.0},
        "resets": {"steven": NOON + 100 * 3600, "system": NOON + 120 * 3600, "lukas": NOON + 140 * 3600},
        "burn_h": 4.0, "runs_fn": lambda t, lv: RUN if t < NOON else [],
    })
    check("T03_two_pending_requests_from_third_acct_raw: single direct switch to newest",
          not r["double_any"] and len(r["switches"]) == 1 and r["switches"][0]["to"] == "system", r["switches"])

    # T04: old 24h req + newer 1h --now req expiry
    p = make_plan("OPEN")
    p["requests"] = [
        {"to": "steven", "at": AP.iso(NOON - 3600), "ends": AP.iso(NOON + 23 * 3600), "now": False, "why": "old 24h"},
        {"to": "system", "at": AP.iso(NOON - 1800), "ends": AP.iso(NOON + 1800), "now": True, "why": "new 1h now"},
    ]
    r = simulate({
        "name": "T04_old_24h_req_plus_1h_now_req_expiry", "plan": p, "live": "steven",
        "levels": {"steven": 85.0, "system": 80.0, "lukas": 60.0},
        "resets": {"steven": NOON + 100 * 3600, "system": NOON + 120 * 3600, "lukas": NOON + 140 * 3600},
        "burn_h": 4.0, "t_start": NOON - 3600, "t_end": NOON + 7200,
    })
    check("T04_old_24h_req_plus_1h_now_req_expiry: old 24h never resurrects after 1h expiry",
          not r["double_any"] and len(r["switches"]) == 1 and r["switches"][0]["to"] == "system", r["switches"])

    # T05: single met req(steven) -> hits 52% line -> steven resets at noon -> must not refire
    p = make_plan("OPEN")
    p["steps"][AP.find_step(p, "steven")]["leave"] = 52
    p["requests"] = [
        {"to": "steven", "at": AP.iso(NOON - 3600), "ends": AP.iso(NOON + 23 * 3600), "now": False, "why": "stay on steven"},
    ]
    r = simulate({
        "name": "T05_single_met_req_account_end_then_noon_reset", "plan": p, "live": "steven",
        "levels": {"steven": 53.5, "system": 80.0, "lukas": 60.0},
        "resets": {"steven": NOON, "system": NOON + 120 * 3600, "lukas": NOON + 140 * 3600}, "burn_h": 4.0,
    })
    check("T05_single_met_req_account_end_then_noon_reset: met req never refires at noon reset",
          not r["double_any"], r["switches"])

    # T06: single met req(steven) -> operator hand-switch away -> must not fight hand switch
    p = make_plan("OPEN")
    p["requests"] = [
        {"to": "steven", "at": AP.iso(NOON - 3600), "ends": AP.iso(NOON + 23 * 3600), "now": False, "why": "old met"},
    ]
    r = simulate({
        "name": "T06_single_met_req_then_hand_switch_away", "plan": p, "live": "steven",
        "levels": {"steven": 85.0, "system": 80.0, "lukas": 60.0},
        "resets": {"steven": NOON + 100 * 3600, "system": NOON + 120 * 3600, "lukas": NOON + 140 * 3600},
        "burn_h": 4.0, "events": [{"kind": "hand_switch", "at": NOON - 600, "to": "system"}],
    })
    check("T06_single_met_req_then_hand_switch_away: met req never undoes hand switch",
          not r["double_any"] and all(s["by"] == "hand" for s in r["switches"]), r["switches"])

    # T07: single met req(lukas) -> rescue moves lukas->steven -> must not refire back to lukas
    p = make_plan("OPEN")
    p["requests"] = [
        {"to": "lukas", "at": AP.iso(NOON - 3600), "ends": AP.iso(NOON + 23 * 3600), "now": False, "why": "old met lukas"},
    ]
    r = simulate({
        "name": "T07_single_met_req_then_rescue_switch_away", "plan": p, "live": "lukas",
        "levels": {"steven": 90.0, "system": 3.0, "lukas": 60.0},
        "resets": {"steven": NOON + 15 * 3600, "system": NOON + 100 * 3600, "lukas": NOON + 150 * 3600}, "burn_h": 4.0,
    })
    check("T07_single_met_req_then_rescue_switch_away: met req never fights rescue",
          not r["double_any"] and len(r["switches"]) == 1, r["switches"])

    # T08: single met req(steven) -> unlogged credential move -> closed_requests prevents refire
    p = make_plan("OPEN")
    p["requests"] = [
        {"to": "steven", "at": AP.iso(NOON - 3600), "ends": AP.iso(NOON + 23 * 3600), "now": False, "why": "old met"},
    ]
    r = simulate({
        "name": "T08_single_met_req_then_unlogged_live_move", "plan": p, "live": "steven",
        "levels": {"steven": 85.0, "system": 80.0, "lukas": 60.0},
        "resets": {"steven": NOON + 100 * 3600, "system": NOON + 120 * 3600, "lukas": NOON + 140 * 3600},
        "burn_h": 4.0, "events": [{"kind": "manual_live_no_log", "at": NOON - 600, "to": "system"}],
    })
    check("T08_single_met_req_then_unlogged_live_move: closed_requests stops refire without switch log",
          len(r["switches"]) == 0, r["switches"])

    # T09: hold lifted at noon with two raw requests queued during hold
    p = make_plan("OPEN")
    p["holds"] = [{"id": "H1", "at": AP.iso(NOON - 3600), "ends": AP.iso(NOON), "why": "maintenance"}]
    p["requests"] = [
        {"to": "steven", "at": AP.iso(NOON - 2400), "ends": AP.iso(NOON + 22 * 3600), "now": False, "why": "r1"},
        {"to": "system", "at": AP.iso(NOON - 1200), "ends": AP.iso(NOON + 22 * 3600), "now": False, "why": "r2"},
    ]
    r = simulate({
        "name": "T09_hold_lifted_with_two_queued_requests_raw", "plan": p, "live": "lukas",
        "levels": {"steven": 85.0, "system": 80.0, "lukas": 60.0},
        "resets": {"steven": NOON + 100 * 3600, "system": NOON + 120 * 3600, "lukas": NOON + 140 * 3600}, "burn_h": 4.0,
    })
    check("T09_hold_lifted_with_two_queued_requests_raw: hold lift executes only newest request",
          not r["double_any"] and len(r["switches"]) == 1 and r["switches"][0]["to"] == "system", r["switches"])

    # T22: hold + pin + noon reset + two standing requests combined
    p = make_plan("BASE")
    p["holds"] = [{"id": "H1", "at": AP.iso(NOON - 3600), "ends": AP.iso(NOON - 1800), "why": "hold"}]
    p["pins"] = [{"account": "system", "at": AP.iso(NOON - 3600), "ends": AP.iso(NOON + 1800), "why": "pin"}]
    p["requests"] = [
        {"to": "steven", "at": AP.iso(NOON - 3000), "ends": AP.iso(NOON + 20 * 3600), "now": False, "why": "old steven"},
        {"to": "system", "at": AP.iso(NOON - 2400), "ends": AP.iso(NOON + 20 * 3600), "now": False, "why": "new system"},
    ]
    r = simulate({
        "name": "T22_hold_pin_reset_two_requests_combined", "plan": p, "live": "steven",
        "levels": {"steven": 85.0, "system": 70.0, "lukas": 60.0},
        "resets": {"steven": NOON + 140 * 3600, "system": NOON, "lukas": NOON + 120 * 3600}, "burn_h": 4.0,
    })
    check("T22_hold_pin_reset_two_requests_combined: no double-switch across hold+pin+reset",
          not r["double_any"], r["switches"])

    # T23: two raw requests stamped in the same second
    p = make_plan("OPEN")
    p["requests"] = [
        {"to": "steven", "at": AP.iso(NOON - 1800), "ends": AP.iso(NOON + 22 * 3600), "now": False, "why": "first same-sec"},
        {"to": "system", "at": AP.iso(NOON - 1800), "ends": AP.iso(NOON + 22 * 3600), "now": False, "why": "second same-sec"},
    ]
    r = simulate({
        "name": "T23_two_requests_same_second_raw", "plan": p, "live": "steven",
        "levels": {"steven": 85.0, "system": 80.0, "lukas": 60.0},
        "resets": {"steven": NOON + 100 * 3600, "system": NOON + 120 * 3600, "lukas": NOON + 140 * 3600}, "burn_h": 4.0,
    })
    check("T23_two_requests_same_second_raw: list-order tiebreak avoids bounce",
          not r["double_any"] and len(r["switches"]) == 1 and r["switches"][0]["to"] == "system", r["switches"])

    # F1: commanded() retains protection when a switch decided before req.ends lands slightly after req.ends (slow arm)
    p = make_plan("OPEN")
    req_at = NOON - 3600
    p["requests"] = [
        {"to": "lukas", "at": AP.iso(req_at), "ends": AP.iso(req_at + 3600), "now": True, "why": "stay on lukas"},
    ]
    r = simulate({
        "name": "F1_commanded_switch_lands_past_req_ends", "plan": p, "live": "steven",
        "levels": {"steven": 90.0, "system": 3.0, "lukas": 60.0},
        "resets": {"steven": NOON + 15 * 3600, "system": NOON + 100 * 3600, "lukas": NOON + 150 * 3600},
        "burn_h": 4.0, "t_start": NOON - 10, "t_end": NOON + 1800, "step_s": 300, "arm_delay_s": 20,
    })
    check("F1_commanded_switch_lands_past_req_ends: slow arm past req.ends is not undone by rescue",
          not r["double_any"] and len(r["switches"]) == 1 and r["switches"][0]["to"] == "lukas", r["switches"])
    # Negative guard: an unrelated switch that started AFTER req.ends is NOT commanded
    late_log = [{"op": "use", "changed": True, "from": "steven", "to": "lukas", "ts": AP.iso(NOON + 610)}]
    late_mk = {"use_steven_to_lukas_x": {"phase": "done", "from": "steven", "to": "lukas",
                                         "at": AP.iso(NOON + 600), "ended": AP.iso(NOON + 610)}}
    check("F1_unrelated_switch_after_req_ends: switch started after req.ends is not commanded",
          not AP.commanded(p, {"live": "lukas", "switches": late_log, "markers": late_mk}), (late_log, late_mk))

    # F3: 1-hour post-switch cooldown for non-urgent rescue switches
    # F3a: lukas ends at 11:40 -> system; steven resets at 12:00 (48h window) -> must wait past 1h cooldown
    r = simulate({
        "name": "F3a_account_end_then_steven_noon_reset_rescue_cooldown", "plan": make_plan("BASE"), "live": "lukas",
        "levels": {"steven": 98.0, "system": 95.0, "lukas": 2.0},
        "resets": {"steven": NOON, "system": NOON + 150 * 3600, "lukas": NOON + 160 * 3600},
        "burn_h": 1.5, "t_start": NOON - 3600, "t_end": NOON + 5400,
    })
    check("F3a_account_end_then_steven_noon_reset: no double-switch within 1h (waits past cooldown then rescues)",
          not r["double_any"] and len(r["switches"]) == 2 and r["switches"][1]["to"] == "steven"
          and r["switches"][1]["at"] - r["switches"][0]["at"] > 3600, r["switches"])

    # F3b: rescue -> rescue across steven noon reset (moderate burn 2.0%/h)
    p = make_plan("BASE")
    p["pins"] = [{"account": "lukas", "at": AP.iso(NOON - 3600), "ends": AP.iso(NOON - 2400), "why": "pin"}]
    r = simulate({
        "name": "F3b_double_rescue_across_steven_noon_reset", "plan": p, "live": "lukas",
        "levels": {"steven": 95.0, "system": 60.0, "lukas": 95.0},
        "resets": {"steven": NOON, "system": NOON + 4 * 3600, "lukas": NOON + 150 * 3600},
        "burn_h": 2.0, "t_start": NOON - 3600, "t_end": NOON + 5400,
    })
    check("F3b_double_rescue_across_steven_noon_reset: second rescue waits past 1h cooldown",
          not r["double_any"] and len(r["switches"]) == 2 and r["switches"][1]["at"] - r["switches"][0]["at"] > 3600,
          r["switches"])

    # F3c: account_end lands on pinned system, pin expires 30 min later -> rescue still waits past 1h cooldown
    p = make_plan("BASE")
    p["pins"] = [{"account": "system", "at": AP.iso(NOON - 3600), "ends": AP.iso(NOON + 600), "why": "pin system"}]
    r = simulate({
        "name": "F3c_account_end_to_pinned_system_then_pin_expires", "plan": p, "live": "lukas",
        "levels": {"steven": 98.0, "system": 95.0, "lukas": 2.0},
        "resets": {"steven": NOON, "system": NOON + 150 * 3600, "lukas": NOON + 160 * 3600},
        "burn_h": 1.5, "t_start": NOON - 3600, "t_end": NOON + 5400,
    })
    check("F3c_account_end_to_pinned_system_then_pin_expires: no double-switch within 1h",
          not r["double_any"], r["switches"])

    # F3d: urgent rescue (target resets in 1.5 h <= 2 h) is NOT blocked by cooldown
    p = make_plan("OPEN")
    urgent_rows = {
        "steven": {"source": "MEASURED", "week_pct_left": 90.0, "week_pct_used": 10.0,
                   "week_resets_at": AP.iso(NOON + 5400), "stale": False, "age_min": 1.0},
        "system": {"source": "MEASURED", "week_pct_left": 3.0, "week_pct_used": 97.0,
                   "week_resets_at": AP.iso(NOON + 100 * 3600), "stale": False, "age_min": 1.0},
        "lukas": {"source": "MEASURED", "week_pct_left": 60.0, "week_pct_used": 40.0,
                  "week_resets_at": AP.iso(NOON + 150 * 3600), "stale": False, "age_min": 1.0},
    }
    urgent_d = AP.decide(p, {
        "now": NOON, "live": "lukas", "runs": [], "rows": urgent_rows, "burn_h": 10.0,
        "burn_live": {"rate": 10.0 / 60.0, "stale": False, "age_s": 0},
        "switches": [{"op": "use", "changed": True, "from": "system", "to": "lukas", "ts": AP.iso(NOON - 600)}],
        "hand": False, "markers": {}, "state": {}, "notice": {}, "draining": False,
        "codex": {**AP.reading(None, NOON), "burn_h": None}, "genai": ["absent", None], "load": 2.0, "ncpu": 14,
    })
    check("F3d_urgent_rescue_under_2h_not_blocked_by_cooldown: urgent rescue still goes",
          urgent_d["do"] == "switch" and urgent_d["to"] == "steven", urgent_d)

    # F4c (guard): when a healthy alternative exists alongside a thin target (6% > 5% entry_line), week_ahead picks healthy
    r = simulate({
        "name": "F4c_thin_target_skipped_when_healthy_exists", "plan": make_plan("OPEN"), "live": "lukas",
        "levels": {"steven": 90.0, "system": 6.0, "lukas": 1.5},
        "resets": {"steven": NOON + 150 * 3600, "system": NOON + 20 * 3600, "lukas": NOON + 120 * 3600}, "burn_h": 8.0,
    })
    check("F4c_thin_target_skipped_when_healthy_exists: chooses steven over thin system (no double-switch)",
          not r["double_any"] and len(r["switches"]) == 1 and r["switches"][0]["to"] == "steven", r["switches"])

    # F5a: with burn_h=None, skip a target whose calendar-dated temporary step expires within 1 h above its level
    # when a non-expiring target (lukas) is available
    p_f5 = make_plan("TEMP_LINE")
    p_f5["steps"][AP.find_step(p_f5, "steven")].pop("when", None)
    r = simulate({
        "name": "F5a_expiring_temp_line_skipped_when_healthy_exists_no_burn", "plan": p_f5, "live": "steven",
        "levels": {"steven": 52.0, "system": 40.0, "lukas": 80.0},
        "resets": {"steven": NOON + 140 * 3600, "system": NOON + 120 * 3600, "lukas": NOON + 150 * 3600},
        "burn_h": None,
    })
    check("F5a_expiring_temp_line_skipped_when_healthy_exists_no_burn: picks lukas directly (no noon bounce)",
          not r["double_any"] and len(r["switches"]) == 1 and r["switches"][0]["to"] == "lukas", r["switches"])

    # ------------------------------------------------------------------ ORDER 18 rulings (F2a-F2d, F4a, F4b, F5b)
    # (1) F2: no entry into steven in the last hour of its 48 h window; 48 h cutoff stays exact; never held past 48 h.
    r = simulate({
        "name": "F2a_account_end_into_steven_closing_48h_window", "plan": make_plan("BASE"), "live": "lukas",
        "levels": {"steven": 80.0, "system": 80.0, "lukas": 3.0},
        "resets": {"steven": NOON + 120 * 3600, "system": NOON + 140 * 3600, "lukas": NOON + 150 * 3600},
        "burn_h": 4.0,
    })
    check("F2a_account_end_no_entry_into_steven_last_hour: switches directly to system (no steven entry, no double-switch)",
          not r["double_any"] and len(r["switches"]) == 1 and r["switches"][0]["to"] == "system", r["switches"])

    p_f2b = make_plan("BASE")
    p_f2b["pins"] = [{"account": "lukas", "at": AP.iso(NOON - 4 * 3600), "ends": AP.iso(NOON - 1800), "why": "pin"}]
    r = simulate({
        "name": "F2b_pin_expires_rescue_into_steven_closing_48h_window", "plan": p_f2b, "live": "lukas",
        "levels": {"steven": 95.0, "system": 80.0, "lukas": 80.0},
        "resets": {"steven": NOON + 120 * 3600, "system": NOON + 140 * 3600, "lukas": NOON + 150 * 3600},
        "burn_h": 20.0,
    })
    check("F2b_pin_expires_no_rescue_into_steven_last_hour: accepts ~10-pt cost and stays on lukas (no steven entry)",
          not r["double_any"] and len(r["switches"]) == 0, r["switches"])

    p_f2c = make_plan("BASE")
    p_f2c["holds"] = [{"id": "H1", "at": AP.iso(NOON - 3600), "ends": AP.iso(NOON - 1500), "why": "hold"}]
    r = simulate({
        "name": "F2c_hold_lifted_drain_into_steven_closing_48h_window", "plan": p_f2c, "live": "lukas",
        "levels": {"steven": 85.0, "system": 80.0, "lukas": 1.0},
        "resets": {"steven": NOON + 120 * 3600, "system": NOON + 140 * 3600, "lukas": NOON + 150 * 3600},
        "burn_h": 4.0, "runs_fn": lambda t, lv: RUN if t < NOON - 900 else [],
    })
    check("F2c_hold_lifted_drain_no_entry_into_steven_last_hour: switches directly to system after drain",
          not r["double_any"] and len(r["switches"]) == 1 and r["switches"][0]["to"] == "system", r["switches"])

    r = simulate({
        "name": "F2d_request_into_steven_closing_48h_window", "plan": make_plan("BASE"), "live": "system",
        "levels": {"steven": 85.0, "system": 80.0, "lukas": 60.0},
        "resets": {"steven": NOON + 120 * 3600, "system": NOON + 140 * 3600, "lukas": NOON + 150 * 3600},
        "burn_h": 2.0, "events": [{"kind": "cli_switch", "at": NOON - 1800, "to": "steven", "now": True, "why": "use steven"}],
    })
    # An explicit --now is never refused (ORDER 18 part 2; the landing brief of 2026-12-02 9:16 PM PST): it enters
    # steven with a note that the window closes, and the plan still leaves steven at the exact 48 h cutoff.
    check("F2d_now_into_steven_last_hour_obeyed_with_window_note_and_left_at_cutoff: the --now is obeyed with a note; "
          "steven is left at the first pass past its 48h window",
          len(r["switches"]) == 2 and r["switches"][0]["to"] == "steven" and r["switches"][0]["at"] < NOON
          and "requested at" in r["switches"][0]["why"] and "step window of steven closes" in r["switches"][0]["why"]
          and r["switches"][1]["from"] == "steven" and NOON < r["switches"][1]["at"] <= NOON + 300
          and is_operator_commanded_second(r["switches"][1], r["switches"][0]),
          r["switches"])
    import io
    from contextlib import redirect_stdout
    cli_frame_f2d = TMP / "f2d_cli_frame.json"
    AP.write_atomic(cli_frame_f2d, {
        "now": NOON, "live": "system", "runs": list(RUN), "rows": {
            "steven": {"source": "MEASURED", "week_pct_left": 85.0, "week_pct_used": 15.0,
                       "week_resets_at": AP.iso(NOON + 120.5 * 3600), "stale": False, "age_min": 1.0},
            "system": {"source": "MEASURED", "week_pct_left": 80.0, "week_pct_used": 20.0,
                       "week_resets_at": AP.iso(NOON + 140 * 3600), "stale": False, "age_min": 1.0},
            "lukas": {"source": "MEASURED", "week_pct_left": 60.0, "week_pct_used": 40.0,
                      "week_resets_at": AP.iso(NOON + 150 * 3600), "stale": False, "age_min": 1.0},
        }, "burn_h": 2.0, "burn_live": {"rate": 2.0 / 60.0, "stale": False, "age_s": 0}, "switches": [],
        "hand": False, "markers": {}, "state": {}, "notice": {}, "draining": False,
        "codex": {**AP.reading(None, NOON), "burn_h": None}, "genai": ["absent", None], "load": 2.0, "ncpu": 14,
    })
    os.environ["RM_ACCOUNT_PLAN_FRAME"] = str(cli_frame_f2d)
    os.environ["RM_ACCOUNT_PLAN_NOW"] = str(NOON)
    try:
        AP.commit(lambda _o: make_plan("BASE"), {"why": "seed f2d", "create": True})
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc_f2d = AP.main(["switch", "steven", "--now", "--why", "use steven"])
        out_f2d = buf.getvalue()
    finally:
        os.environ.pop("RM_ACCOUNT_PLAN_FRAME", None)
        os.environ.pop("RM_ACCOUNT_PLAN_NOW", None)
    check("F2d_cli_now_prints_window_note: ./acct switch steven --now 30 min before the window closes prints the note "
          "and the decision switches", rc_f2d == 0 and "step window of steven closes" in out_f2d.splitlines()[0]
          and "SWITCH:" in out_f2d, out_f2d)
    r_plain = simulate({
        "name": "F2d_plain_request_into_steven_closing_48h_window", "plan": make_plan("BASE"), "live": "system",
        "levels": {"steven": 85.0, "system": 80.0, "lukas": 60.0},
        "resets": {"steven": NOON + 120 * 3600, "system": NOON + 140 * 3600, "lukas": NOON + 150 * 3600},
        "burn_h": 2.0, "events": [{"kind": "cli_switch", "at": NOON - 1800, "to": "steven", "now": False, "why": "use steven"}],
    })
    check("F2d_plain_request_no_entry_into_steven_last_hour: a request without --now makes no entry into steven in the "
          "last hour of its 48h window", len(r_plain["switches"]) == 0, r_plain["switches"])

    # F2e: exact 48 h cutoff when already on steven (never held past 48 h) + 2026-12-01 card (hours_to_reset <= 62 stays open across reset)
    r_hold = simulate({
        "name": "F2e_steven_already_live_exact_48h_cutoff", "plan": make_plan("BASE"), "live": "steven",
        "levels": {"steven": 85.0, "system": 80.0, "lukas": 60.0},
        "resets": {"steven": NOON + 120 * 3600, "system": NOON + 140 * 3600, "lukas": NOON + 150 * 3600},
        "burn_h": 4.0, "t_start": NOON - 5400, "t_end": NOON + 1800,
    })
    p_card = make_plan("BASE")
    p_card["steps"][AP.find_step(p_card, "steven")]["when"] = "hours_since_reset <= 48 or hours_to_reset <= 62"
    rows_47_5 = {
        "steven": {"source": "MEASURED", "week_pct_left": 85.0, "week_pct_used": 15.0,
                   "week_resets_at": AP.iso(NOON + 120.5 * 3600), "stale": False, "age_min": 1.0},
        "system": {"source": "MEASURED", "week_pct_left": 80.0, "week_pct_used": 20.0,
                   "week_resets_at": AP.iso(NOON + 140 * 3600), "stale": False, "age_min": 1.0},
        "lukas": {"source": "MEASURED", "week_pct_left": 1.0, "week_pct_used": 99.0,
                  "week_resets_at": AP.iso(NOON + 150 * 3600), "stale": False, "age_min": 1.0},
    }
    rows_pre_reset = copy.deepcopy(rows_47_5)
    rows_pre_reset["steven"]["week_resets_at"] = AP.iso(NOON + 1800)
    d_47_5 = AP.decide(p_card, {"now": NOON, "live": "lukas", "runs": [], "rows": rows_47_5, "burn_h": None,
                                "burn_live": {"rate": None, "stale": True, "age_s": None}, "switches": [],
                                "hand": False, "markers": {}, "state": {}, "notice": {}, "draining": False,
                                "codex": {**AP.reading(None, NOON), "burn_h": None}, "genai": ["absent", None],
                                "load": 2.0, "ncpu": 14})
    d_pre_reset = AP.decide(p_card, {"now": NOON, "live": "lukas", "runs": [], "rows": rows_pre_reset, "burn_h": 4.0,
                                     "burn_live": {"rate": 4.0 / 60.0, "stale": False, "age_s": 0}, "switches": [],
                                     "hand": False, "markers": {}, "state": {}, "notice": {}, "draining": False,
                                     "codex": {**AP.reading(None, NOON), "burn_h": None}, "genai": ["absent", None],
                                     "load": 2.0, "ncpu": 14})
    check("F2e_steven_48h_cutoff_exact_and_card_window: stays until 48h when already live, leaves at first pass past 48h, "
          "blocks 47.5h on 2026-12-01 card, allows 30m before weekly reset",
          len(r_hold["switches"]) == 1 and r_hold["switches"][0]["from"] == "steven"
          and r_hold["switches"][0]["at"] == NOON + 300
          and d_47_5["do"] == "switch" and d_47_5["to"] == "system"
          and d_pre_reset["do"] == "switch" and d_pre_reset["to"] == "steven",
          (r_hold["switches"], d_47_5, d_pre_reset))

    # (2) F4a: sole thin target — USE the account rather than stopping idle; leave line still ends runs.
    r_f4a = simulate({
        "name": "F4a_thin_sole_target_above_entry_line_burns_out_within_1h", "plan": make_plan("BASE"), "live": "lukas",
        "levels": {"steven": 50.0, "system": 6.0, "lukas": 5.0},
        "resets": {"steven": NOON + 100 * 3600, "system": NOON + 120 * 3600, "lukas": NOON},
        "burn_h": 8.0,
    })
    r_f4a_sole_after_f2 = simulate({
        "name": "F4a_sole_thin_target_when_steven_48h_closing", "plan": make_plan("BASE"), "live": "lukas",
        "levels": {"steven": 85.0, "system": 6.0, "lukas": 5.0},
        "resets": {"steven": NOON + 120 * 3600, "system": NOON + 140 * 3600, "lukas": NOON},
        "burn_h": 8.0,
    })
    check("F4a_sole_thin_target_used_and_ends_at_leave_line: uses sole thin system (never idle) and leaves at 1% line",
          len(r_f4a["switches"]) == 2 and r_f4a["switches"][0]["to"] == "system"
          and r_f4a["switches"][1]["from"] == "system" and r_f4a["switches"][1]["to"] == "lukas"
          and r_f4a["switches"][1]["under"] is True
          and len(r_f4a_sole_after_f2["switches"]) == 2 and r_f4a_sole_after_f2["switches"][0]["to"] == "system"
          and r_f4a_sole_after_f2["switches"][1]["to"] == "lukas",
          (r_f4a["switches"], r_f4a_sole_after_f2["switches"]))
    for result in (r_f4a, r_f4a_sole_after_f2):
        switches = result["switches"]
        check(result["name"] + ": no stop before using the sole thin target",
              bool(switches) and all(at >= switches[0]["at"] for at in result["stops"]), result)

    # (2) F4b: explicit `--now` — OBEY it always (even inside entry_line when above leave line), and print thin-runway note beside switch.
    r_f4b = simulate({
        "name": "F4b_req_to_thin_system_burns_to_line_within_1h", "plan": make_plan("OPEN"), "live": "lukas",
        "levels": {"steven": 85.0, "system": 5.5, "lukas": 60.0},
        "resets": {"steven": NOON + 100 * 3600, "system": NOON + 120 * 3600, "lukas": NOON + 140 * 3600},
        "burn_h": 8.0, "events": [{"kind": "cli_switch", "at": NOON - 1800, "to": "system", "now": True, "why": "thin"}],
    })
    p_now_inside = add_cli_switch(make_plan("OPEN"), "system", NOON - 60, now_flag=True, why="conductor now")
    rows_inside_entry = {
        "steven": {"source": "MEASURED", "week_pct_left": 85.0, "week_pct_used": 15.0,
                   "week_resets_at": AP.iso(NOON + 100 * 3600), "stale": False, "age_min": 1.0},
        "system": {"source": "MEASURED", "week_pct_left": 3.5, "week_pct_used": 96.5,
                   "week_resets_at": AP.iso(NOON + 120 * 3600), "stale": False, "age_min": 1.0},
        "lukas": {"source": "MEASURED", "week_pct_left": 60.0, "week_pct_used": 40.0,
                  "week_resets_at": AP.iso(NOON + 140 * 3600), "stale": False, "age_min": 1.0},
    }
    d_now_inside = AP.decide(p_now_inside, {
        "now": NOON, "live": "lukas", "runs": list(RUN), "rows": rows_inside_entry, "burn_h": 8.0,
        "burn_live": {"rate": 8.0 / 60.0, "stale": False, "age_s": 0}, "switches": [], "hand": False,
        "markers": {}, "state": {}, "notice": {}, "draining": False,
        "codex": {**AP.reading(None, NOON), "burn_h": None}, "genai": ["absent", None], "load": 2.0, "ncpu": 14,
    })
    cli_frame = TMP / "f4b_cli_frame.json"
    AP.write_atomic(cli_frame, {
        "now": NOON, "live": "lukas", "runs": list(RUN), "rows": {
            **rows_inside_entry, "system": {**rows_inside_entry["system"], "week_pct_left": 5.5, "week_pct_used": 94.5},
        }, "burn_h": 8.0, "burn_live": {"rate": 8.0 / 60.0, "stale": False, "age_s": 0}, "switches": [],
        "hand": False, "markers": {}, "state": {}, "notice": {}, "draining": False,
        "codex": {**AP.reading(None, NOON), "burn_h": None}, "genai": ["absent", None], "load": 2.0, "ncpu": 14,
    })
    import io
    from contextlib import redirect_stdout
    os.environ["RM_ACCOUNT_PLAN_FRAME"] = str(cli_frame)
    os.environ["RM_ACCOUNT_PLAN_NOW"] = str(NOON)
    try:
        AP.commit(lambda _o: make_plan("OPEN"), {"why": "seed f4b", "create": True})
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc_cli = AP.main(["switch", "system", "--now", "--why", "thin"])
        cli_out = buf.getvalue()
    finally:
        os.environ.pop("RM_ACCOUNT_PLAN_FRAME", None)
        os.environ.pop("RM_ACCOUNT_PLAN_NOW", None)
    check("F4b_explicit_now_obeyed_always_with_thin_runway_note: obeys --now (5.5% and 3.5%), prints thin-runway note beside switch",
          len(r_f4b["switches"]) == 2 and r_f4b["switches"][0]["to"] == "system"
          and "thin runway" in r_f4b["switches"][0]["why"]
          and d_now_inside["do"] == "switch" and d_now_inside["to"] == "system"
          and "thin runway" in d_now_inside["why"]
          and rc_cli == 0 and "thin runway" in cli_out.splitlines()[0] and "SWITCH:" in cli_out,
          (r_f4b["switches"], d_now_inside, cli_out))

    # (2) F4a, every target thin: the thin-target skip never empties the list (two thin targets, none healthier):
    # one of them is used, the fleet is not stopped idle.
    p_two_thin = make_plan("OPEN")
    r_two_thin = simulate({
        "name": "F4a_every_target_thin_one_is_used", "plan": p_two_thin, "live": "lukas",
        "levels": {"steven": 14.0, "system": 6.0, "lukas": 5.0},
        "resets": {"steven": NOON + 100 * 3600, "system": NOON + 120 * 3600, "lukas": NOON},
        "burn_h": 12.0,
    })
    check("F4a_every_target_thin_one_is_used: with two thin targets and no healthier one, the plan switches to one",
          len(r_two_thin["switches"]) >= 1 and r_two_thin["switches"][0]["from"] == "lukas"
          and r_two_thin["switches"][0]["to"] in ("steven", "system"), r_two_thin["switches"])

    # (3) F5b, every target on an expiring temporary line: the expiring-line skip never empties the list.
    p_two_tmp = make_plan("TEMP_LINE")
    p_two_tmp["steps"][AP.find_step(p_two_tmp, "steven")].pop("when", None)
    p_two_tmp["steps"].insert(0, {"name": "steven.tmp", "use": "steven", "leave": 5,
                                  "from": AP.iso(NOON - 6 * 3600), "ends": AP.iso(NOON)})
    r_two_tmp = simulate({
        "name": "F5b_every_target_on_expiring_temp_line_one_is_used", "plan": p_two_tmp, "live": "lukas",
        "levels": {"steven": 40.0, "system": 40.0, "lukas": 3.0},
        "resets": {"steven": NOON + 120 * 3600, "system": NOON + 140 * 3600, "lukas": NOON + 150 * 3600},
        "burn_h": 4.0, "t_end": NOON - 600,
    })
    check("F5b_every_target_on_expiring_temp_line_one_is_used: with every target on a temporary line that expires "
          "within the hour, the plan uses one of them",
          len(r_two_tmp["switches"]) >= 1 and r_two_tmp["switches"][0]["from"] == "lukas"
          and r_two_tmp["switches"][0]["to"] in ("steven", "system"), r_two_tmp["switches"])

    # (3) F5b: sole target whose temporary line expires in 30 min — USE the 30 min; runs get usual save order at the line.
    r_f5b = simulate({
        "name": "F5b_sole_expiring_temp_line_at_noon", "plan": make_plan("TEMP_LINE"), "live": "lukas",
        "levels": {"steven": 80.0, "system": 40.0, "lukas": 3.0},
        "resets": {"steven": NOON, "system": NOON + 120 * 3600, "lukas": NOON + 150 * 3600},
        "burn_h": 4.0, "runs_fn": lambda t, lv: RUN if NOON - 600 <= t <= NOON else [],
    })
    f5b_noon_rows = {
        "steven": {"source": "MEASURED", "week_pct_left": 100.0, "week_pct_used": 0.0,
                   "week_resets_at": AP.iso(NOON + WEEK), "stale": False, "age_min": 1.0},
        "system": {"source": "MEASURED", "week_pct_left": 38.0, "week_pct_used": 62.0,
                   "week_resets_at": AP.iso(NOON + 120 * 3600), "stale": False, "age_min": 1.0},
        "lukas": {"source": "MEASURED", "week_pct_left": 1.0, "week_pct_used": 99.0,
                  "week_resets_at": AP.iso(NOON + 150 * 3600), "stale": False, "age_min": 1.0},
    }
    d_f5b_noon = AP.decide(make_plan("TEMP_LINE"), {
        "now": NOON, "live": "system", "runs": list(RUN), "rows": f5b_noon_rows, "burn_h": 4.0,
        "burn_live": {"rate": 4.0 / 60.0, "stale": False, "age_s": 0}, "switches": [], "hand": False,
        "markers": {}, "state": {}, "notice": {}, "draining": False,
        "codex": {**AP.reading(None, NOON), "burn_h": None}, "genai": ["absent", None], "load": 2.0, "ncpu": 14,
    })
    r_f5b_sole_after_f2 = simulate({
        "name": "F5b_sole_expiring_temp_line_when_steven_48h_closing", "plan": make_plan("TEMP_LINE"), "live": "lukas",
        "levels": {"steven": 85.0, "system": 40.0, "lukas": 3.0},
        "resets": {"steven": NOON + 120 * 3600, "system": NOON + 140 * 3600, "lukas": NOON},
        "burn_h": 4.0,
    })
    check("F5b_sole_expiring_temp_line_uses_30m_and_warns_at_line: uses 30m window, sends save order at line with runs live",
          len(r_f5b["switches"]) == 2 and r_f5b["switches"][0]["to"] == "system"
          and r_f5b["switches"][0]["at"] == NOON - 1800
          and r_f5b["switches"][1]["to"] == "steven" and r_f5b["switches"][1]["at"] == NOON + 300
          and d_f5b_noon["do"] == "soft" and d_f5b_noon.get("account_end") is True
          and len(r_f5b_sole_after_f2["switches"]) == 2 and r_f5b_sole_after_f2["switches"][0]["to"] == "system",
          (r_f5b["switches"], d_f5b_noon, r_f5b_sole_after_f2["switches"]))

    elapsed = time.monotonic() - t0
    print("\nselftest_account_plan_double_switch: %d FAIL (%.2f s)" % (len(FAILS), elapsed))
    for f in FAILS:
        print("  FAIL " + f)
    return 1 if FAILS else 0


def build_grid_scenarios():
    """1,440-scenario Cartesian sweep across resets, holds, pins, requests, burn rates, and live accounts."""
    grid = []
    idx = 0
    for plan_kind, live, reset_cfg, req_cfg, hold_cfg, pin_cfg, burn_h in itertools.product(
        ("BASE", "OPEN"),
        ("steven", "system", "lukas"),
        ("sys_noon", "steven_noon_opens", "steven_48h_closes_noon", "sys_noon_steven_14"),
        ("none", "two_raw_live_then_other", "two_raw_other_pair", "single_met_live", "req_to_resetting"),
        ("none", "hold_11_12"),
        ("none", "pin_live_to_1145", "pin_other_to_1200"),
        (2.0, 12.0),
    ):
        idx += 1
        p = make_plan(plan_kind)
        if reset_cfg == "sys_noon":
            resets = {"steven": NOON + 140 * 3600, "system": NOON, "lukas": NOON + 150 * 3600}
            levels = {"steven": 85.0, "system": 45.0, "lukas": 50.0}
        elif reset_cfg == "steven_noon_opens":
            resets = {"steven": NOON, "system": NOON + 140 * 3600, "lukas": NOON + 150 * 3600}
            levels = {"steven": 85.0, "system": 90.0, "lukas": 2.5 if live == "lukas" else 50.0}
        elif reset_cfg == "steven_48h_closes_noon":
            resets = {"steven": NOON + 120 * 3600, "system": NOON + 140 * 3600, "lukas": NOON + 150 * 3600}
            levels = {"steven": 85.0, "system": 80.0, "lukas": 3.0 if live == "lukas" else 50.0}
        else:
            resets = {"steven": NOON + 2 * 3600, "system": NOON, "lukas": NOON + 150 * 3600}
            levels = {"steven": 65.0, "system": 40.0, "lukas": 70.0}

        others = [a for a in ("steven", "system", "lukas") if a != live]
        if req_cfg == "two_raw_live_then_other":
            p["requests"] = [
                {"to": live, "at": AP.iso(NOON - 7200), "ends": AP.iso(NOON + 20 * 3600), "now": False, "why": "r0"},
                {"to": others[0], "at": AP.iso(NOON - 1800), "ends": AP.iso(NOON + 20 * 3600), "now": False, "why": "r1"},
            ]
        elif req_cfg == "two_raw_other_pair":
            p["requests"] = [
                {"to": others[0], "at": AP.iso(NOON - 2400), "ends": AP.iso(NOON + 20 * 3600), "now": False, "why": "r0"},
                {"to": others[1], "at": AP.iso(NOON - 1200), "ends": AP.iso(NOON + 20 * 3600), "now": False, "why": "r1"},
            ]
        elif req_cfg == "single_met_live":
            p["requests"] = [
                {"to": live, "at": AP.iso(NOON - 7200), "ends": AP.iso(NOON + 20 * 3600), "now": False, "why": "met"},
            ]
        elif req_cfg == "req_to_resetting":
            tgt = "steven" if "steven" in reset_cfg else "system"
            if tgt != live:
                p["requests"] = [
                    {"to": tgt, "at": AP.iso(NOON - 1200), "ends": AP.iso(NOON + 20 * 3600), "now": True, "why": "to_reset"},
                ]

        if hold_cfg == "hold_11_12":
            p["holds"] = [{"id": "H1", "at": AP.iso(NOON - 3600), "ends": AP.iso(NOON), "why": "hold"}]
        if pin_cfg == "pin_live_to_1145":
            p["pins"] = [{"account": live, "at": AP.iso(NOON - 3600), "ends": AP.iso(NOON - 900), "why": "pin_live"}]
        elif pin_cfg == "pin_other_to_1200":
            p["pins"] = [{"account": others[0], "at": AP.iso(NOON - 3600), "ends": AP.iso(NOON), "why": "pin_other"}]

        grid.append({
            "name": "G%04d_%s_%s_%s_%s_%s_%s_b%d" % (idx, plan_kind, live, reset_cfg, req_cfg, hold_cfg, pin_cfg, int(burn_h)),
            "plan": p, "live": live, "levels": levels, "resets": resets, "burn_h": burn_h,
            "t_start": NOON - 3600, "t_end": NOON + 3600,
        })
    return grid


def run_grid():
    t0 = time.monotonic()
    scenarios = build_grid_scenarios()
    total_double, unasked_double, op_double = 0, 0, 0
    unasked_causes, op_causes = {}, {}
    for sc in scenarios:
        r = simulate(sc)
        if not r["double_plan"]:
            continue
        total_double += 1
        has_unasked = False
        has_op = False
        for a, b, dt in r["double_plan"]:
            pair = (classify(a), classify(b))
            if is_operator_commanded_second(b, a):
                has_op = True
                op_causes.setdefault(pair, []).append((r["name"], a, b, dt))
            else:
                has_unasked = True
                unasked_causes.setdefault(pair, []).append((r["name"], a, b, dt))
        if has_unasked:
            unasked_double += 1
        if has_op:
            op_double += 1
    elapsed = time.monotonic() - t0
    print("grid: %d scenarios in %.2f s" % (len(scenarios), elapsed))
    print("  total double-switch (<=3600s):              %d" % total_double)
    print("  unasked / automatic double-switch (<=3600s): %d" % unasked_double)
    print("  operator-commanded 2nd switch (<=3600s):     %d" % op_double)
    print("unasked cause pairs:")
    for k, lst in sorted(unasked_causes.items(), key=lambda kv: -len(kv[1])):
        print("  %s -> %s: %d (e.g. %s, dt=%ds)" % (k[0], k[1], len(lst), lst[0][0], int(lst[0][3])))
    print("operator-commanded 2nd switch cause pairs:")
    for k, lst in sorted(op_causes.items(), key=lambda kv: -len(kv[1])):
        print("  %s -> %s: %d (e.g. %s, dt=%ds)" % (k[0], k[1], len(lst), lst[0][0], int(lst[0][3])))
    if unasked_double:
        print("grid: FAIL, %d scenarios switch twice inside 1 h with no operator asking for the second switch"
              % unasked_double)
        return 1
    print("grid: 0 FAIL, no double switch inside 1 h that no operator asked for")
    return 0


def run_probes():
    """Owner-choice / stop-at-test probes: all 7 (F2a-F2d, F4a, F4b, F5b) ruled by Conductor ORDER 18
    (RIMMANDRAKE_RULE_ACCOUNT_PLAN_SOLE_TARGET_AND_STEVEN_WINDOW_CHOICES) and checked in run_default()."""
    print("probes: 0 open (F2a-F2d, F4a, F4b, F5b ruled in ORDER 18 and promoted to default suite)")
    return run_default()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--grid", action="store_true", help="run the 1,440-scenario Cartesian grid sweep")
    ap.add_argument("--probes", action="store_true", help="run owner-choice / stop-at-test probes")
    a = ap.parse_args(argv)
    if a.grid:
        return run_grid()
    if a.probes:
        return run_probes()
    return run_default()


if __name__ == "__main__":
    sys.exit(main())
