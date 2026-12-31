#!/usr/bin/env python3
"""selftest: the account plan (RIMMANDRAKE_DESIGN_ACCOUNT_PLAN_ONE_FILE_COMMANDED_IN_ONE_LINE; page
design/specs/2026-11-24-account-plan-one-file/boundary.md). One check per promise, by its name. Planted readings, a
fake switcher, a fake clock and scratch dirs only: it never reads the live meter, the live runs, the live plan file or
the real switcher. The planted faults: account_plan_mutants.py.

    python3 src/RimMandrake/Utils/selftest_account_plan.py
"""
import contextlib
import copy
import io
import itertools
import json
import os
import re
# The door refuses a read of the live load (rimflow/test_process.DOOR_MARK; selftest_live_read_guard.py): this test
# brings a quiet machine, so no verdict here moves with the load.
os.getloadavg = lambda: (0.5, 0.5, 0.5)
import stat
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch
from pathlib import Path

HERE = Path(__file__).resolve().parent
TMP = Path(tempfile.mkdtemp(prefix="selftest_account_plan_"))
__import__("atexit").register(__import__("shutil").rmtree, TMP, True)   # one scratch folder per run, removed at exit
os.environ["RM_ACCOUNT_PLAN_DIR"] = str(TMP / "plan")
os.environ["RM_ACCOUNT_PLAN_FRAME"] = str(TMP / "frame.json")
os.environ["RM_ACCOUNT_PLAN_SERIES"] = str(TMP / "series.jsonl")
os.environ["RM_SWITCH_PLAN_DIR"] = str(TMP / "out")
os.environ["RM_ACCOUNTS_DIR"] = str(TMP / "accounts")
os.environ["RM_CONTROL_DB"] = str(TMP / "control.db")
os.environ["RM_DISPATCHER_STATE"] = str(TMP / "state")
os.environ["RM_OPS_WATCH_DIR"] = str(TMP / "ops_watch")   # the gate's refusals go here, never into the live log
os.environ.setdefault("RM_UNDER_SELFTEST", "1")
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "rimflow"))
import account_actuator as ACT  # noqa: E402
import account_plan as AP  # noqa: E402
import machine_limits as ML  # noqa: E402
from rule_prose import warning  # noqa: E402

FAILS = []
NOW = AP.stamp("2026-11-24T14:00:00-08:00")
os.environ["RM_ACCOUNT_PLAN_NOW"] = repr(NOW)      # the clock of every command here
BASE = AP.first_plan()      # steven (52, 48 h window), system, lukas, codex 25
SRC = (HERE / "account_plan.py").read_text()
RUN = ["rm-detached-bench-some-builder-1"]
(TMP / "series.jsonl").write_text("")


def check(name, ok, detail=""):
    print(("ok    " if ok else "FAIL  ") + name + ("" if ok or not detail else ": " + str(detail)[:500]))
    if not ok:
        FAILS.append(name)


def R(left, h, src="MEASURED", age=1.0, stale=False, now=NOW):
    return {"source": src, "week_pct_left": left, "week_pct_used": None if left is None else 100 - left,
            "hours_to_week_reset": h, "week_resets_at": AP.iso(now + h * 3600), "stale": stale, "age_min": age}


def F(live, rows, runs=(), burn_h=4.0, now=NOW, **kw):
    f = {"now": now, "live": live, "runs": None if runs is None else list(runs), "rows": rows, "burn_h": burn_h,
         "burn_live": {"rate": (burn_h or 0) / 60, "stale": burn_h is None, "age_s": 0}, "switches": [], "hand": False,
         "markers": {}, "state": {}, "codex": {**AP.reading(None, now), "burn_h": None}, "genai": ["absent", None],
         "load": 2.0, "ncpu": 14}
    f.update(kw)
    return f


def plan(order=None, **steps):
    """BASE with the Claude steps in `order`, and fields of steps changed: plan(steven={"leave": 5, "when": None})."""
    p = copy.deepcopy(BASE)
    if order:
        p["steps"].sort(key=lambda s: order.index(s["use"]) if s["use"] in order else 99)
    for name, ch in steps.items():
        s = p["steps"][AP.find_step(p, name)]
        for k, v in ch.items():
            if v is None:
                s.pop(k, None)
            else:
                s[k] = v
    return p


FAR = {"steven": R(90, 100), "system": R(80, 110), "lukas": R(18, 120)}      # steven outside his 48 h window
OPEN = plan(steven={"leave": 5, "when": None})                              # steven usable down to 5%, any time


def rescue_frame(runs=(), **kw):
    """lukas live with a week to its reset; steven has 90% that his reset erases in 20 h: a rescue worth 60 points."""
    return F("lukas", {"steven": R(90, 20), "system": R(3, 100), "lukas": R(60, 150)}, runs=runs, **kw)


def acct(*argv, frame=None, cwd=None):
    """One ./acct command in this process (or, with cwd, in a new one). -> (exit, text)."""
    if frame is not None:
        (TMP / "frame.json").write_text(json.dumps(frame))
    if cwd is not None:
        r = subprocess.run([sys.executable, str(HERE / "account_plan.py"), *argv], capture_output=True, text=True, cwd=cwd)
        return r.returncode, r.stdout + r.stderr
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = AP.main(list(argv))
    return rc, buf.getvalue()


def fresh(p=None, frame=None):
    """A new control store holding p (default BASE), and the frame that the commands read."""
    import control as C
    d = TMP / "plan"
    if d.exists():
        os.chmod(d, 0o700)
        for x in d.iterdir():
            x.unlink()
    for name in ("control.db", "control.db-wal", "control.db-shm"):
        dbp = TMP / name
        if dbp.exists():
            dbp.unlink()
    C.init(TMP / "control.db", seed_settings=False)
    AP.commit(lambda _old: copy.deepcopy(p or BASE), {"why": "selftest", "create": True}, base=None)
    (TMP / "frame.json").write_text(json.dumps(frame or F("lukas", FAR)))


def on_disk():
    p, why = AP.load_plan()
    assert p is not None, why
    return p


def store_snap():
    import sqlite3
    with sqlite3.connect(TMP / "control.db") as conn:
        rows = conn.execute("SELECT name, value, rev, act FROM settings ORDER BY name").fetchall()
        rev = conn.execute("SELECT v FROM meta WHERE k='rev'").fetchone()[0]
    return rev, rows


def tamper_store(name, raw_value):
    import sqlite3
    with sqlite3.connect(TMP / "control.db") as conn:
        conn.execute("UPDATE settings SET value=? WHERE name=?", (raw_value, name))
        conn.commit()


def clear_store_plan():
    import sqlite3
    with sqlite3.connect(TMP / "control.db") as conn:
        conn.execute("DELETE FROM settings WHERE name LIKE 'account_plan.%'")
        conn.commit()


def rule(p, a, f):
    rd = AP.readings_of(f)
    rd["codex"] = f["codex"]
    env = AP.Env(f["now"], lambda x: (rd.get(x) or {}).get("left"), lambda x: (rd.get(x) or {}).get("reset"),
                 entry=lambda x: (f.get("entry") or {}).get(x))
    return AP.rule_of(p, a, env)


# ------------------------------------------------------------------ the decision
def t_live_account_stays_until_its_own_line():
    n = "live_account_stays_until_its_own_line"
    for order in itertools.permutations(["steven", "system", "lukas"]):
        for burn in (None, 1.0, 4.0):
            for runs in ((), RUN):
                d = AP.decide(plan(list(order), steven={"when": None}), F("lukas", FAR, runs=runs, burn_h=burn))
                check("%s: order %s, burn %s, %d runs" % (n, "/".join(order), burn, len(runs)),
                      d["do"] == "normal" and d["to"] is None and not d.get("pending"), d)
    d = AP.decide(BASE, F("lukas", {**FAR, "lukas": R(4, 120)}, runs=RUN))
    check(n + ": one point above the warning zone it still stays", d["do"] == "normal", d)


def t_order_only_answers_which_account_is_next():
    n = "order_only_answers_which_account_is_next"
    rows = {"steven": R(90, 150), "system": R(80, 110), "lukas": R(1, 120)}
    for first in ("steven", "system"):
        p = plan([first, "system" if first == "steven" else "steven", "lukas"], steven={"when": None})
        d = AP.decide(p, F("lukas", rows, burn_h=None))
        check("%s: lukas finished, %s first -> %s" % (n, first, first), d["do"] == "switch" and d["to"] == first, d)
    a = AP.decide(plan(["steven", "system", "lukas"], steven={"when": None}), F("lukas", FAR, burn_h=None))
    b = AP.decide(plan(["lukas", "system", "steven"], steven={"when": None}), F("lukas", FAR, burn_h=None))
    check(n + ": with lukas unfinished a change of order changes no act", (a["do"], a["to"]) == (b["do"], b["to"]) ==
          ("normal", None), (a, b))


def t_no_start_is_refused_for_a_preference():
    n = "no_start_is_refused_for_a_preference"
    small = F("lukas", {"steven": R(12, 20), "system": R(3, 100), "lukas": R(60, 150)}, runs=RUN)   # 7 points at risk
    d = AP.decide(OPEN, small)
    check(n + ": a rescue too small for a drain reads normal", d["do"] == "normal" and not d.get("drain"), d)
    fresh(OPEN, rescue_frame(RUN))
    acct("switch", "steven", "--why", "t")
    d = AP.decide(on_disk(), rescue_frame(RUN, burn_h=None, now=NOW + 60))
    check(n + ": a request that waits for no live run reads normal", d["do"] == "normal" and d.get("pending"), d)
    d = AP.decide(BASE, F("lukas", {"steven": R(90, 100), "system": R(100, 0.1), "lukas": R(40, 120)}, runs=RUN))
    check(n + ": a reset that is near reads normal", d["do"] == "normal", d)
    d = AP.decide(BASE, F("lukas", {**FAR, "lukas": R(4, 120)}, runs=RUN))
    check(n + ": the zone above the warning line reads normal", d["do"] == "normal", d)
    d = AP.decide(BASE, F("lukas", {**FAR, "lukas": R(2, 120)}, runs=RUN))
    check(n + ": inside the warning zone it reads normal, with the warning and no drain",
          d["do"] == "normal" and d.get("warning") and not d.get("drain"), d)
    d = AP.decide(BASE, F("lukas", {**FAR, "lukas": R(1, 120)}, runs=RUN))
    check(n + ": at its 1% line with a run live: the emergency, then the switch", d["do"] == "switch" and d.get("emergency"), d)


def t_a_rescue_switch_needs_points_worth_a_switch():
    n = "a_rescue_switch_needs_points_worth_a_switch"
    d = AP.decide(OPEN, rescue_frame())
    check(n + ": 60 points at risk, no run live -> the switch", d["do"] == "switch" and d["to"] == "steven"
          and not d.get("under"), d)
    d = AP.decide(OPEN, F("lukas", {"steven": R(9, 20), "system": R(3, 100), "lukas": R(60, 150)}))
    check(n + ": 1 point at risk -> it stays", d["do"] == "normal" and not d.get("pending"), d)
    p = copy.deepcopy(OPEN)
    p["numbers"]["switch_cost_pts"] = 500
    d = AP.decide(p, rescue_frame())
    check(n + ": the cost of a switch is the plan's number", d["do"] == "normal", d)
    today = F("lukas", {"steven": R(97, 24), "system": R(3, 22), "lukas": R(18, 25)})      # 2026-11-24, 2:13 PM
    gain = AP.week_ahead(OPEN, today)["cost"] - AP.week_ahead(OPEN, today, first="steven")["cost"]
    d = AP.decide(OPEN, today)
    check(n + ": leaving would better the week by %s points, under a switch's 3: it stays, nothing pending" % AP.g(gain),
          0 < gain < 3 and d["do"] == "normal" and not d.get("pending"), (gain, d))
    two = F("lukas", {"steven": R(90, 20), "system": R(3, 100), "lukas": R(60, 22)})
    st, sw = AP.week_ahead(OPEN, two), AP.week_ahead(OPEN, two, first="steven")
    d = AP.decide(OPEN, two)
    check(n + ": both reset in a day: leaving saves nothing, so it stays", d["do"] == "normal"
          and st["cost"] - sw["cost"] < OPEN["numbers"]["switch_cost_pts"], (st["cost"], sw["cost"], d))


def t_a_rescue_switch_waits_for_no_live_run():
    n = "a_rescue_switch_waits_for_no_live_run"
    p = copy.deepcopy(OPEN)
    p["numbers"]["rescue"]["drain_h"] = None
    for runs, label in ((RUN, "a run live"), (None, "runs unreadable")):
        d = AP.decide(p, rescue_frame(runs))
        check("%s: %s, no drain allowed -> normal, with the points and the command" % (n, label),
              d["do"] == "normal" and (d.get("pending") or {}).get("to") == "steven" and "./acct switch steven --now" in d["why"], d)
    d = AP.decide(p, rescue_frame(()))
    check(n + ": no run live -> the switch", d["do"] == "switch" and d["to"] == "steven", d)
    d = AP.decide(OPEN, rescue_frame(RUN))
    check(n + ": with the drain number, a rescue worth more than the work delayed goes as a drain that the reason names",
          d["do"] == "switch" and not d.get("under") and "at most 2 h" in d["why"], d)
    v = AP.legacy_view(OPEN, rescue_frame(RUN))
    check(n + ": the drain is bounded by the plan's number", v["pull_drain_max_s"] == 7200, v["pull_drain_max_s"])
    f = F("lukas", {"steven": R(14, 20), "system": R(3, 100), "lukas": R(95, 150)}, runs=RUN)
    q = copy.deepcopy(OPEN)
    q["numbers"]["rescue"]["drain_h"] = 5
    d, gain = AP.decide(q, f), AP.week_ahead(q, f)["cost"] - AP.week_ahead(q, f, first="steven")["cost"]
    check(n + ": a rescue worth %s points, under 3 + 5 h of burn (23): no start is refused" % AP.g(gain),
          3 <= gain < 23 and d["do"] == "normal" and (d.get("pending") or {}).get("to") == "steven", d)


def t_an_unknown_burn_never_causes_a_switch():
    n = "an_unknown_burn_never_causes_a_switch"
    d = AP.decide(OPEN, rescue_frame((), burn_h=None))
    check(n, d["do"] == "normal" and "No burn rate" in d["why"], d)


def t_a_hand_switch_is_respected():
    n = "a_hand_switch_is_respected"
    d = AP.decide(OPEN, rescue_frame((), hand=True))
    check(n + ": the last switch was by hand -> no rescue", d["do"] == "normal" and "by hand" in d["why"], d)
    p = copy.deepcopy(OPEN)
    p["pins"] = [{"account": "lukas", "at": AP.iso(NOW - 60), "ends": AP.iso(NOW + 3600), "why": "t"}]
    d = AP.decide(p, rescue_frame(()))
    check(n + ": a pin -> no rescue", d["do"] == "normal" and "pinned" in d["why"], d)
    d = AP.decide(p, rescue_frame((), now=NOW + 7200))
    check(n + ": after the pin's end the rescue goes", d["do"] == "switch", d)
    d = AP.decide(p, F("lukas", {"steven": R(90, 20), "system": R(3, 100), "lukas": R(1, 150)}))
    check(n + ": a pinned account still ends at its line", d["do"] == "switch" and d.get("under"), d)
    fresh(OPEN, rescue_frame(()))
    acct("switch", "lukas", "--now", "--why", "t")
    p = on_disk()
    at = AP.stamp(p["requests"][0]["at"])
    log = [{"op": "use", "changed": True, "from": "steven", "to": "lukas", "ts": AP.iso(at + 120)}]
    d = AP.decide(p, rescue_frame((), now=at + 420, switches=log))
    check(n + ": a switch that a command asked for is not undone 5 min later by a rescue", d["do"] == "normal"
          and "by command" in d["why"], d)
    log += [{"op": "use", "changed": True, "from": "lukas", "to": "steven", "ts": AP.iso(at + 500)},
            {"op": "use", "changed": True, "from": "steven", "to": "lukas", "ts": AP.iso(at + 900)}]
    d = AP.decide(p, rescue_frame((), now=at + 4600, switches=log))
    check(n + ": a later switch to the same account is the plan's own, and a rescue may leave it", d["do"] == "switch", d)


def t_the_reason_is_one_checkable_line():
    n = "the_reason_is_one_checkable_line"
    for label, d in (("stay", AP.decide(OPEN, F("lukas", {"steven": R(90, 60), "system": R(80, 110), "lukas": R(18, 120)},
                                                 runs=RUN))),
                     ("rescue", AP.decide(OPEN, rescue_frame()))):
        w = d["why"]
        check("%s: %s" % (n, label), "\n" not in w and "lukas" in w and "erased" in w and "switch" in w
              and ("Next:" in w or "rescue" in w), w)
    w = AP.decide(OPEN, F("lukas", {"steven": R(90, 60), "system": R(80, 110), "lukas": R(18, 120)}, runs=RUN))["why"]
    check(n + ": the level, the line, the next account and both choices are in it",
          "18%" in w and "line 1%" in w and "Next: s" in w and "Best other choice" in w and "a switch counts 3" in w, w)


def t_the_forecast_is_the_pick():
    n = "the_forecast_is_the_pick"
    rows = {"steven": R(90, 30), "system": R(80, 160), "lukas": R(1, 120)}
    for mk in ({}, {"use_lukas_to_steven_x": {"phase": "done", "under": True, "from": "steven", "at": AP.iso(NOW - 9e4)}}):
        f = F("lukas", rows, markers=mk)
        d, w = AP.decide(OPEN, f), AP.week_ahead(OPEN, f)
        first = next(e["to"] for e in w["events"] if e["kind"] == "switch")
        check("%s: finished, two can take over%s" % (n, ", a marker present" if mk else ""),
              d["do"] == "switch" and d["to"] == first, (d["to"], first))
        f = rescue_frame(markers=mk)
        d, st, sw = AP.decide(OPEN, f), AP.week_ahead(OPEN, f), AP.week_ahead(OPEN, f, first="steven")
        check("%s: the rescue is the cheaper week ahead%s" % (n, ", a marker present" if mk else ""),
              d["to"] == "steven" and sw["cost"] < st["cost"] and d["week"]["cost"] == sw["cost"], (st["cost"], sw["cost"]))
    p2 = plan(["system", "steven", "lukas"], steven={"leave": 5, "when": None})
    f = F("lukas", rows)
    d, w = AP.decide(p2, f), AP.week_ahead(p2, f)
    first = next(e["to"] for e in w["events"] if e["kind"] == "switch")
    check(n + ": system is first in the order, Steve's reset is sooner: both say steven", d["to"] == first == "steven", (d["to"], first))
    f = F("lukas", FAR)
    check(n + ": staying, the week ahead starts on the live account", AP.week_ahead(OPEN, f)["first"] == "lukas"
          and AP.decide(OPEN, f)["do"] == "normal")
    text, rc = AP.forecast_text(OPEN, F("lukas", rows))
    check(n + ": the forecast command prints that same first switch", rc == 0 and "lukas -> %s" % first in text, text)


def t_no_marker_decides():
    n = "no_marker_decides"
    old = {"use_steven_to_system_20261125": {"phase": "done", "under": True, "from": "steven", "to": "system",
                                             "at": AP.iso(NOW - 3 * 86400), "line": 5}}
    for label, f in (("finished", F("lukas", {"steven": R(97, 24), "system": R(3, 22), "lukas": R(1, 25)})),
                     ("unfinished", F("lukas", FAR)), ("rescue", rescue_frame())):
        a, b = AP.decide(OPEN, f), AP.decide(OPEN, {**f, "markers": old})
        check("%s: %s, the same with and without a done marker" % (n, label), (a["do"], a["to"]) == (b["do"], b["to"]), (a, b))
    f = F("lukas", {"steven": R(97, 24), "system": R(3, 22), "lukas": R(1, 25)})
    key = AP.decide(OPEN, f)["key"]
    d = AP.decide(OPEN, {**f, "markers": {key: {"phase": "pending", "at": AP.iso(NOW - 60), "from": "lukas", "to": "steven"}}})
    check(n + ": a switcher call in flight is not repeated", d["do"] in ("stop", "hold", "soft") and d["do"] != "switch", d)
    d = AP.decide(OPEN, {**f, "markers": {key: {"phase": "pending", "at": AP.iso(NOW - 3 * 3600), "from": "lukas", "to": "steven"}}})
    check(n + ": a pending marker over 40 min old changes nothing", d["do"] == "switch", d)
    d = AP.decide(OPEN, {**f, "markers": {key: {"phase": "failed", "at": AP.iso(NOW - 60), "from": "lukas", "to": "steven"}}})
    check(n + ": a failed switch off a finished account is the old stop", d["do"] == "stop", d)


def t_an_account_left_at_its_line_is_no_target():
    n = "an_account_left_at_its_line_is_no_target"
    for lv in (5, 6, 8):         # line 5: warning 6, entry line 8
        d = AP.decide(OPEN, F("lukas", {"steven": R(lv, 60), "system": R(80, 110), "lukas": R(1, 120)}, burn_h=None))
        check("%s: steven at %s%% (line 5) is passed over" % (n, lv), d["do"] == "switch" and d["to"] == "system", d)
    d = AP.decide(OPEN, F("lukas", {"steven": R(9, 60), "system": R(80, 110), "lukas": R(1, 120)}, burn_h=None))
    check(n + ": above its entry line it is the target", d["to"] == "steven", d)
    for lv in (10, 15, 17):      # line 5, warn 10 points before: its own warning is at 15, its entry line 17
        d = AP.decide(plan(steven={"leave": 5, "when": None, "warn": 10}), F("lukas", {
            "steven": R(lv, 60), "system": R(80, 110), "lukas": R(1, 120)}, burn_h=None))
        check("%s: steven at %s%% inside the 10-point leeway of its own step is passed over" % (n, lv), d["to"] == "system", d)
    ended = plan(steven={"leave": 5, "when": None, "until": "left <= 50"}, system={"until": "left <= 50"})
    rows = {"steven": R(40, 100), "system": R(45, 110), "lukas": R(1, 120)}
    for burn in (None, 4.0):
        t0 = time.time()
        d = AP.decide(ended, F("steven", rows, burn_h=burn))
        check("%s: two steps ended by `until` do not hand the machine to and fro (burn %s)" % (n, burn), d["do"] == "normal"
              and not d.get("pending") and time.time() - t0 < 1, d)
    d = AP.decide(ended, F("steven", {**rows, "lukas": R(60, 120)}, burn_h=None))
    check(n + ": the account whose step has not ended is the target", d["do"] == "switch" and d["to"] == "lukas", d)
    d = AP.decide(ended, F("lukas", rows, burn_h=None))
    check(n + ": at the live account's own line an ended step above its leave line is better than a stop",
          d["do"] == "switch" and d["to"] == "steven", d)


def t_a_refilled_account_is_a_target_at_once():
    n = "a_refilled_account_is_a_target_at_once"
    rows = {"steven": R(5, 60), "system": R(3, 22), "lukas": R(1, 120)}
    d = AP.decide(OPEN, F("lukas", rows))
    check(n + ": before the refill nobody can take over", d["do"] in ("soft", "stop") and d["to"] is None, d)
    left_at_line = {"use_steven_to_system_x": {"phase": "done", "under": True, "from": "steven", "to": "system",
                                               "at": AP.iso(NOW - 3 * 86400), "line": 5}}
    d = AP.decide(OPEN, F("lukas", {**rows, "steven": R(97, 60)}, markers=left_at_line))
    check(n + ": after it, with no command, whatever record says that it was left at its line", d["do"] == "switch"
          and d["to"] == "steven", d)


def t_unknown_never_gives_permission():
    n = "unknown_never_gives_permission"
    env = AP.Env(NOW, lambda a: None, lambda a: None)
    tr = AP.parse("left > 5")
    check(n + ": an unknown level is unknown, and so is its negation",
          AP.truth(tr, env, "x") is None and AP.truth(AP.parse("not left > 5"), env, "x") is None)
    check(n + ": false and unknown is false; true or unknown is true",
          AP.truth(AP.parse("clock > 23:59 and left > 5"), env, "x") is False
          and AP.truth(AP.parse("clock >= 00:00 or left > 5"), env, "x") is True)
    rows = {"steven": {**R(90, 100), "week_resets_at": None}, "system": R(80, 110), "lukas": R(1, 120)}
    d = AP.decide(BASE, F("lukas", rows, burn_h=None))
    check(n + ": a window on an unknown reset is not alive", d["to"] == "system", d)
    for src, stale in (("ESTIMATE", False), ("MEASURED", True)):
        d = AP.decide(OPEN, F("lukas", {"steven": R(90, 60, src=src, stale=stale), "system": R(80, 110), "lukas": R(1, 120)},
                              burn_h=None))
        check("%s: a %s%s level makes no target" % (n, src, " stale" if stale else ""), d["to"] == "system", d)
    p = plan(lukas={"until": "left:steven > 95"})
    d = AP.decide(p, F("lukas", {"steven": R(None, 60, src="UNMEASURED"), "system": R(80, 110), "lukas": R(40, 120)}))
    check(n + ": an `until` that is unknown does not end a step", d["do"] == "normal", d)
    q = plan(steven={"leave": 5, "when": None, "from": AP.iso(NOW - 3600), "ends_at_reset_of": "steven"})
    check(n + ": a step that ends at an unknown reset is not alive",
          rule(q, "steven", F("lukas", {"steven": {**R(90, 60), "week_resets_at": None}})) is None)


def t_an_unread_account_is_no_reason_to_stop_the_fleet():
    # 2026-12-21 08:00:48 PST [measured] on Archmagi: system at 2.0%, lukas (53% at its last reading) and steven read
    # ESTIMATE after a poll (the meter could not look); the plan said "no account can take over" and fleet-stopped
    # every window. Danger guarded: COULD NOT LOOK read as "spent" stops the whole fleet while an account has room.
    n = "an_unread_account_is_no_reason_to_stop_the_fleet"
    rows = {"steven": R(60, 60, src="ESTIMATE"), "system": R(2.0, 110), "lukas": R(53, 120, src="ESTIMATE")}
    d = AP.decide(OPEN, F("system", rows), polled=True)
    check(n + ": the others unread after a poll -> no stop; it holds (no new start) and waits for a reading",
          d["do"] == "soft" and d.get("unread") is True and d.get("drain") and "ESTIMATE" in d["why"], d)
    d = AP.decide(OPEN, F("system", {**rows, "system": R(0.8, 110)}), polled=True)
    check(n + ": at the emergency line the brake still stops, unread or not", d["do"] == "stop", d)
    spent = {"steven": R(0.5, 60, src="ESTIMATE"), "system": R(2.0, 110), "lukas": R(0.5, 120, src="ESTIMATE")}
    d = AP.decide(OPEN, F("system", spent), polled=True)
    check(n + ": the others unread and last read under their lines -> the stop stands", d["do"] == "stop", d)
    thin = {"steven": R(7.0, 60, src="ESTIMATE"), "system": R(2.0, 110), "lukas": R(3.0, 120, src="ESTIMATE")}
    d = AP.decide(OPEN, F("system", thin), polled=True)
    check(n + ": the others unread and last read above leave but under entry line -> the stop stands", d["do"] == "stop", d)


def t_the_last_account_waits_at_its_wait_floor():
    n = "the_last_account_waits_at_its_wait_floor"
    alone = {"steven": R(90, 100), "system": R(1, 110), "lukas": R(10, 120)}
    d = AP.decide(BASE, F("lukas", alone))
    check(n + ": nobody can take over -> the line is the wait floor", d["line"] == 2, d)
    d = AP.decide(BASE, F("lukas", {**alone, "system": R(60, 110)}))
    check(n + ": somebody can -> the line is the floor", d["line"] == 1, d)
    d = AP.decide(BASE, F("lukas", {**alone, "lukas": R(1, 120)}))
    check(n + ": at the wait floor with no run live the old stop is due", d["do"] == "stop" and d.get("key"), d)
    d = AP.decide(BASE, F("lukas", {**alone, "lukas": R(3, 120)}, runs=RUN, burn_h=None))
    check(n + ": warned above it with nowhere to go: it keeps working, new work starts, no stop yet",
          d["do"] == "normal" and d.get("warning") and d.get("last_account") and not d.get("drain"), d)


def t_a_protected_line_can_keep_a_named_window_alive():
    """RIMMANDRAKE_HOLD_ACCOUNT_LINE_FOR_NEW_RUNS_KEEP_CONDUCTOR_WINDOW: steven at 18% under a 20% line with no
    account to take over holds the line for new runs, tells live runs to save and end, makes no fleet-stop call, and
    does not signal the kept window; at emergency_pct (1%) the brake still acts."""
    import detached_helper as DH
    n = "a_protected_line_can_keep_a_named_window_alive"
    hook = HERE.parent.parent.parent / ".claude" / "hooks" / "switch_checkpoint_signal.py"
    p = plan(steven={"leave": 20, "when": None, "keep_window": "fable-conductor"})
    alone18 = {"steven": R(18, 26), "system": R(1, 24), "lukas": R(1, 27)}

    def window_hook():
        env = dict(os.environ, RM_SWITCH_PLAN_DIR=str(ACT.OUT), RM_SWITCH_SIGNAL_DIR=str(TMP / "keep_win_sig"),
                   CLAUDE_CODE_ENTRYPOINT="cli")
        env.pop("RM_DETACHED_UNIT", None)
        return subprocess.run([sys.executable, str(hook)], input=json.dumps({"session_id": "fable-conductor-1"}),
                              capture_output=True, text=True, env=env)

    # 1. Pure decision + actuator pass with steven at 18% under 20% line, no account to take over, no detached runs
    d = AP.decide(p, F("steven", alone18, runs=[]))
    check(n + ": decide holds the line as soft drain with keep_window (not stop)",
          d["do"] == "soft" and d.get("drain") is True and d.get("account_end") is True
          and d.get("under") is True and d.get("keep_window") == "fable-conductor", d)
    m = fake("steven", runs=[])
    try:
        nums = AP.legacy_view(p, {"now": NOW, "rows": alone18})
        ACT.check(lambda meter, live, now, _p, state, markers, polled=False, manual=None, live_runs=(), burn=None:
                  AP.decide(p, AP.frame_for_pass(ACT, meter, live, now, state, markers, manual,
                                                 None if live_runs is None else list(live_runs), burn, p), polled=polled),
                  lambda: nums, now=NOW, meter_fn=lambda: alone18, poll_fn=lambda: None,
                  runs_fn=lambda: list(m.runs), burn_fn=lambda *a: {"rate": 0.05, "stale": False, "age_s": 0},
                  orders=m, passes=1)
        nt = m.notice()
        check(n + ": actuator makes no fleet-stop call when keep_window holds the line",
              "fleet-stop" not in m.acts() and m.acts() == [], m.acts())
        check(n + ": notice marks soft drain at account_end with keep_window and switch_pending false",
              nt.get("state") == "soft" and nt.get("drain") is True and nt.get("account_end") is True
              and nt.get("keep_window") == "fable-conductor" and nt.get("switch_pending") is False, nt)
        rc_new, txt_new = AP.new_run_gate(p, F("steven", alone18, runs=[], notice=nt), "steven", carried=False)
        rc_car, txt_car = AP.new_run_gate(p, F("steven", alone18, runs=[], notice=nt), "steven", carried=True)
        rc_dir, txt_dir = AP.new_run_gate(p, F("steven", alone18, runs=[], notice=None), "steven", carried=False)
        check(n + ": new_run_gate says NO for new runs, carried runs, and direct decide",
              rc_new == AP.NO and rc_car == AP.NO and rc_dir == AP.NO and "fable-conductor" in txt_new,
              (rc_new, txt_new, rc_car, txt_car, rc_dir, txt_dir))
        check(n + ": detached_helper.drain_refusal refuses new and carried launches",
              bool(DH.drain_refusal(NOW, {}, None, path=str(ACT.OUT / "notice.json")))
              and bool(DH.drain_refusal(NOW, {"continued_from": "rm-x"}, None, path=str(ACT.OUT / "notice.json"))),
              nt)
        if hook.exists():
            hr = window_hook()
            check(n + ": the window is not signalled by switch_checkpoint_signal",
                  hr.returncode == 0 and hr.stdout.strip() == "", (hr.returncode, hr.stdout, hr.stderr))
    finally:
        m.close()

    # 2. Control store + CLI round-trip, live runs told to save and end, emergency brake at 1%
    fresh(BASE, F("steven", alone18))
    rc_cli, txt_cli = acct("line", "steven", "20", "--until-reset", "--keep-window", "fable-conductor",
                           "--why", "keep conductor window alive", frame=F("steven", alone18))
    check(n + ": ./acct line --keep-window persists through control.db",
          rc_cli == 0 and "fable-conductor" in txt_cli, (rc_cli, txt_cli))
    if rc_cli == 0:
        p_disk = on_disk()
        rc_pl, txt_pl = acct("plan", frame=F("steven", alone18))
        rc_st, txt_st = acct("status", frame=F("steven", alone18))
        check(n + ": plan and status show keep window and no fleet stop at the line",
              rc_pl == 0 and "keep window fable-conductor" in txt_pl
              and rc_st == 0 and "fable-conductor" in txt_st and "no fleet stop" in txt_st, (txt_pl, txt_st))
        m = fake("steven", runs=RUN)
        try:
            m.go(alone18)
            check(n + ": live detached runs receive at_easy_spot save order and no fleet-stop runs",
                  any(o["mode"] == "at_easy_spot" and RUN[0] in o["units"] for o in m.sent)
                  and "fleet-stop" not in m.acts(), (m.sent, m.acts()))
            # Even past rescue.drain_h (3 h later, steven at 15%), the kept window is still not fleet-stopped
            m.t += 3 * 3600
            m.go({**alone18, "steven": R(15, 23, now=m.t)})
            check(n + ": past rescue.drain_h at 15% the kept window still gets no fleet-stop",
                  "fleet-stop" not in m.acts(), m.acts())
            # passes=5 at 15% does not spin 5x (only 1 pass)
            ticks = []
            m.go(lambda: (ticks.append(m.t), {**alone18, "steven": R(15, 23, now=m.t)})[1], passes=5)
            check(n + ": passes=5 far above emergency_pct does not spin repeats", len(ticks) <= 2, ticks)
            # Near emergency_pct (4%) the fleet-stop at 1% is near: the kept window is told to publish and hand off
            # (switch_pending true, so switch_checkpoint_signal.py signals it) before the stop closes it unwarned
            m.go({**alone18, "steven": R(4, 23, now=m.t)})
            nt4 = m.notice()
            check(n + ": near emergency_pct the notice tells the kept window a stop is near (switch_pending true)",
                  nt4.get("state") == "soft" and nt4.get("keep_window") == "fable-conductor"
                  and nt4.get("switch_pending") is True and "fleet-stop" not in m.acts(), nt4)
            if hook.exists():
                hr = window_hook()
                signal = json.loads(hr.stdout or "{}").get("hookSpecificOutput", {})
                context = signal.get("additionalContext", "")
                check(n + ": at 4% the kept window is told to publish and write its handoff",
                      hr.returncode == 0 and signal.get("hookEventName") == "PostToolUse"
                      and "./publish" in context and "handoff" in context, (hr.returncode, hr.stdout, hr.stderr))
            # At emergency_pct (1%), the brake STILL ACTS (both with live runs and without)
            alone1 = {"steven": R(1, 20, now=m.t), "system": R(1, 18, now=m.t), "lukas": R(1, 21, now=m.t)}
            d_em = AP.decide(p_disk, F("steven", alone1, runs=[], now=m.t))
            check(n + ": at emergency_pct (1%) decide returns stop", d_em["do"] == "stop", d_em)
            m.runs = []
            m.calls.write_text("")
            m.go(alone1)
            check(n + ": at emergency_pct (1%) the actuator calls fleet-stop",
                  "fleet-stop" in m.acts() and (ACT.load_state().get("stopped") or {}).get("account") == "steven",
                  (m.acts(), ACT.load_state()))
        finally:
            m.close()

        # Stays green: above the 20% line, new_run_gate allows runs; when system refills, switch goes normally
        above = {**alone18, "steven": R(25, 26)}
        rc_ok, txt_ok = AP.new_run_gate(p_disk, F("steven", above, runs=[]), "steven")
        check(n + ": above the 20% line new_run_gate says OK", rc_ok == AP.OK, (rc_ok, txt_ok))
        taker = {**alone18, "system": R(80, 110)}
        d_sw = AP.decide(p_disk, F("steven", taker, runs=[]))
        check(n + ": when another account can take over, switch goes normally",
              d_sw["do"] == "switch" and d_sw["to"] == "system" and not d_sw.get("keep_window"), d_sw)
        # Blind reading (<= blind_pct) at emergency still stops
        blind_rows = {**alone18, "steven": R(0.8, 26, src="ESTIMATE")}
        d_bl = AP.decide(p_disk, F("steven", blind_rows, runs=[]))
        check(n + ": blind reading still triggers stop brake", d_bl["do"] == "stop", d_bl)

        # Clear keep_window with step set and verify without keep_window steven at 18% under 20% stops as before
        step_name = p_disk["steps"][AP.first_of(p_disk, "steven")]["name"]
        rc_clr, txt_clr = acct("step", "set", step_name, "keep_window=", frame=F("steven", alone18))
        p_plain = on_disk()
        d_plain = AP.decide(p_plain, F("steven", alone18, runs=[]))
        check(n + ": clearing keep_window restores stop at 18% under 20% line",
              rc_clr == 0 and d_plain["do"] == "stop", (rc_clr, txt_clr, d_plain))

        # Validation: meter account and empty keep_window are refused
        rc_bad_m, txt_bad_m = acct("line", "codex", "25", "--keep-window", "fable-conductor", frame=F("steven", alone18))
        check(n + ": keep_window on a meter account is refused", rc_bad_m == AP.REFUSED, (rc_bad_m, txt_bad_m))
        p_blank = plan(steven={"leave": 20, "when": None, "keep_window": "   "})
        check(n + ": blank keep_window is refused by problems", any("keep_window" in x for x in AP.problems(p_blank)),
              AP.problems(p_blank))


def t_a_level_not_confirmed_near_the_line_refuses_starts():
    n = "a_level_not_confirmed_near_the_line_refuses_starts"
    near = {**FAR, "lukas": R(4, 120, age=30.0)}        # warning at 2: within 3 points, on a 30-min-old reading
    d = AP.decide(BASE, F("lukas", near, runs=RUN), polled=False)
    check(n + ": first the pass asks for a fresh reading", d["do"] == "poll", d)
    d = AP.decide(BASE, F("lukas", near, runs=RUN), polled=True)
    check(n + ": still old after the poll -> soft, and the reason says that the level is not confirmed",
          d["do"] == "soft" and "confirm" in d["why"], d)
    d = AP.decide(BASE, F("lukas", {**FAR, "lukas": R(4, 120, age=2.0)}, runs=RUN), polled=True)
    check(n + ": a fresh reading at the same level reads normal", d["do"] == "normal", d)
    d = AP.decide(BASE, F("lukas", {**FAR, "lukas": R(40, 120, age=30.0)}, runs=RUN), polled=True)
    check(n + ": far from the line an old reading refuses nothing", d["do"] == "normal", d)


def t_a_level_not_read_is_no_pending_switch():
    """2026-11-25 2:00 PM PST: one second after steven's reset its level was not read; the pass decided soft and its
    notice said 'switch pending', and the hook told every run and window so. No switch was pending."""
    n = "a_level_not_read_is_no_pending_switch"
    reset = {"steven": R(60, -1 / 3600), "system": R(80, 110), "lukas": R(18, 120)}   # its reset 1 s ago, not read since
    near = {**FAR, "lukas": R(4, 120, age=30.0)}
    cases = (("reset passed", AP.decide(OPEN, F("steven", reset, runs=RUN), polled=True), "steven"),
             ("stale near the line", AP.decide(BASE, F("lukas", near, runs=RUN), polled=True), "lukas"))
    for tag, d, acc in cases:
        nt = ACT.notice_of(d, NOW, {})
        check(n + ": %s: the decision is soft, as before (no new start until the level is read)" % tag,
              d["do"] == "soft" and d.get("unread"), d)
        check(n + ": %s: its notice does not say that a switch is pending" % tag,
              nt["switch_pending"] is False and not nt["drain"] and "switch" not in nt["message"].lower()
              and "drain" not in nt["message"].lower(), nt)
        check(n + ": %s: its notice says what is true: no new run until the level is read; live runs go on" % tag,
              "not read" in nt["message"] and acc in nt["message"] and "live runs" in nt["message"], nt["message"])
    f = F("lukas", {"steven": R(None, 20, src="UNMEASURED"), "system": R(80, 110), "lukas": R(18, 120)})
    nt = AP.machine_notice(NEW(), f, "steven", NOW, "box2")
    why = AP.notice_refusal(nt, NOW) or ""
    check(n + ": another machine on an account whose level is unread: no new run there, and no switch said",
          nt["drain"] and nt["switch_pending"] is False and "not read" in why and "switch" not in why
          and "switch" not in nt["message"].lower(), (nt, why))
    # the sweep, 2026-11-25: no account readable while system's last reading sat at its 2% wait floor; the deciding machine
    # read soft and unread, and SteveDesktop's notice said 'at its line: save your work now', switch pending
    blind = {a: R(lv, h, src="UNMEASURED", age=50.0) for a, lv, h in (("steven", 99, 140), ("system", 2, 110),
                                                                      ("lukas", 60, 120))}
    f = F("lukas", blind)
    dm = AP.decide(NEW(), AP.machine_facts(f, "system"))
    nt = AP.machine_notice(NEW(), f, "system", NOW, "box2")
    check(n + ": another machine on an account whose last reading is at its line and that is not read now: no new run "
              "there, no save order and no switch said", dm.get("unread") and nt["drain"] and not nt["account_end"]
          and nt["switch_pending"] is False and "not read" in nt["message"], (dm.get("do"), nt))
    real = ACT.notice_of({"do": "soft", "drain": True, "account": "steven", "pct_left": 52, "line": 52,
                         "why": "the switch to system waits while live runs finish"}, NOW, {})
    check(n + ": a real drain before a switch still says that a switch is pending",
          real["switch_pending"] is True and real["drain"] and "switches" in real["message"], real)
    pre = ACT.notice_of({"do": "soft", "to": "system", "account": "steven", "pct_left": 60, "line": 52,
                        "why": "planted switch before its poll"}, NOW, {})
    check(n + ": a switch due before its poll (soft, no drain) still says that a switch is pending",
          pre["switch_pending"] is True and "switch pending" in pre["message"], pre)
    check(n + ": a notice that is not soft has no switch pending",
          ACT.notice_of({"do": "normal", "account": "steven"}, NOW, {})["switch_pending"] is False)


def t_a_rescue_drain_in_flight_goes_on():
    n = "a_rescue_drain_in_flight_goes_on"
    f = F("lukas", {"steven": R(14, 20), "system": R(3, 100), "lukas": R(95, 150)}, runs=RUN)
    q = copy.deepcopy(OPEN)
    q["numbers"]["rescue"]["drain_h"] = 5
    gain = AP.week_ahead(q, f)["cost"] - AP.week_ahead(q, f, first="steven")["cost"]
    a, b = AP.decide(q, f), AP.decide(q, {**f, "draining": True})
    check(n + ": a rescue worth %s points starts no drain (it needs 23), but a drain in flight goes on" % AP.g(gain),
          3 <= gain < 23 and a["do"] == "normal" and b["do"] == "switch" and b["to"] == "steven" and not b.get("under"), (a, b))
    small = F("lukas", {"steven": R(97, 24), "system": R(3, 22), "lukas": R(18, 25)}, runs=RUN, draining=True)
    d = AP.decide(OPEN, small)
    check(n + ": a drain in flight ends when the rescue is no longer worth a switch", d["do"] == "normal", d)
    rows = {"steven": R(90, 20), "system": R(3, 100), "lukas": R(60, 150)}
    p = copy.deepcopy(OPEN)
    p["numbers"]["rescue"]["drain_h"] = 2
    rate, gain = 4.0, AP.week_ahead(p, F("lukas", rows, burn_h=4.0))["cost"] - AP.week_ahead(
        p, F("lukas", rows, burn_h=4.0), first="steven")["cost"]
    p["numbers"]["switch_cost_pts"] = 1         # the drain went down to a gain that only a drain in flight keeps
    p["numbers"]["rescue"]["drain_h"] = 1000.0
    fresh(p)
    m, real = fake("lukas", RUN), AP.fleet_burn
    AP.fleet_burn = lambda *a, **k: rate
    try:
        ACT.write_atomic(ACT.OUT / "notice.json", {"state": "soft", "drain": True, "account_end": False, "account": "lukas",
                                                 "since": AP.iso(NOW - 1001 * 3600), "at": AP.iso(NOW - 300)})
        m.go(rows)
        check(n + ": at the drain's bound with a run still live the switch goes; the recheck under way (its own notice says "
              "that nothing starts inside the switch) does not end it (worth %s points)" % AP.g(gain), m.acts() == ["use"],
              (m.acts(), list(ACT.read_markers().values())))
    finally:
        AP.fleet_burn = real
        m.close()


def t_a_reserved_account_burn_is_not_the_fleets():
    """An account that the plan holds at a 100% line (runs on its own config folder: the HanSolo reservations of
    2026-12-18) never takes the fleet and its burn never draws on the fleet's accounts, so it stays out of the fleet's
    burn (./acct forecast read 87.3 points with no account on 2026-12-19 from that burn alone, the fleet idle)."""
    import account_live as AL
    import account_usage as AU
    n = "a_reserved_account_burn_is_not_the_fleets"
    rows = {"steven": R(90, 100), "system": R(27, 100), "lukas": R(86, 100)}
    held = plan(lukas={"leave": 100})
    f = F("system", rows)
    check(n + ": lukas held at 100% leaves the fleet's accounts", AP.fleet_accounts(held, f) == {"steven", "system"},
          AP.fleet_accounts(held, f))
    check(n + ": with no reservation every account is the fleet's",
          AP.fleet_accounts(BASE, f) == {"steven", "system", "lukas"}, AP.fleet_accounts(BASE, f))
    t0 = NOW - 6 * 3600
    series = [{"account": a, "source": "MEASURED", "measured_at": AP.iso(t0 + k * 3600), "week_pct_used": u0 + k * d,
               "week_resets_at": rows[a]["week_resets_at"]}
              for a, u0, d in (("lukas", 10, 1.0), ("system", 73, 0.0)) for k in range(7)]
    burn = AP.fleet_burn(series, NOW, 24, accounts=AP.fleet_accounts(held, f))
    check(n + ": the fleet's burn reads system's flat meter (0), not lukas's 1 point an hour", burn == 0.0, burn)
    burn_all = AP.fleet_burn(series, NOW, 24, accounts=AP.fleet_accounts(BASE, f))
    check(n + ": with no reservation the same series reads lukas's 1 point an hour", burn_all == 1.0, burn_all)
    fresh(BASE, f)
    rc, txt = acct("line", "lukas", "100", "--until-reset", "--why", "solo reservation")
    temp_held = on_disk()
    check(n + ": a temporary --until-reset 100% reservation over the standing step also leaves the fleet's accounts",
          rc == 0 and AP.fleet_accounts(temp_held, f) == {"steven", "system"}, (rc, txt, AP.fleet_accounts(temp_held, f)))
    with patch.dict(os.environ), contextlib.ExitStack() as stack:
        os.environ.pop("RM_ACCOUNT_PLAN_FRAME", None)
        stack.enter_context(patch.object(AL, "read", return_value={}))
        stack.enter_context(patch.object(AL, "status_of", return_value={"live": "system"}))
        stack.enter_context(patch.object(AU, "read_now", return_value={"accounts": rows}))
        for name, result in (("live_detached_runs", []), ("read_markers", {}), ("switches", []),
                             ("load_state", {}), ("burn_now", None)):
            stack.enter_context(patch.object(ACT, name, return_value=result))
        stack.enter_context(patch.object(AP, "series_rows", return_value=series))
        stack.enter_context(patch.object(AP, "gather_meters", return_value={}))
        stack.enter_context(patch.object(AP, "plan_store_rev", return_value=7))
        with patch.object(AP, "load_plan", return_value=(temp_held, None)):
            g_held = AP.gather(NOW)
        with patch.object(AP, "load_plan", return_value=(BASE, None)):
            g_base = AP.gather(NOW)
        p_held = AP.frame_for_pass(ACT, rows, "system", NOW, {}, {}, False, [], None, temp_held)
        p_base = AP.frame_for_pass(ACT, rows, "system", NOW, {}, {}, False, [], None, BASE)
    check(n + ": gather wires fleet_accounts into fleet_burn (0 reserved, 1 unreserved)",
          g_held["burn_h"] == 0.0 and g_base["burn_h"] == 1.0, (g_held["burn_h"], g_base["burn_h"]))
    check(n + ": frame_for_pass wires fleet_accounts into fleet_burn (0 reserved, 1 unreserved)",
          p_held["burn_h"] == 0.0 and p_base["burn_h"] == 1.0, (p_held["burn_h"], p_base["burn_h"]))
    check(n + ": gather and frame_for_pass give the held account its own burn (1 an hour), none unreserved",
          g_held.get("held_burn_h") == {"lukas": 1.0} == p_held.get("held_burn_h") and g_base.get("held_burn_h") == {}
          == p_base.get("held_burn_h"), (g_held.get("held_burn_h"), p_held.get("held_burn_h"), g_base.get("held_burn_h")))


def t_a_held_account_drains_by_its_own_burn_in_the_week_ahead():
    """A held account keeps being spent by the runs that hold it, whatever the fleet does. The week ahead drains it at
    its own burn (held_burn_h) until its reset. On 2026-12-20 ./acct forecast read 53 points erased at a held account's
    reset while that account's own runway read 0.87 (empty before the reset): the forecast had kept it flat."""
    n = "a_held_account_drains_by_its_own_burn_in_the_week_ahead"
    held = plan(lukas={"leave": 100})
    rows = {"system": R(20, 60), "lukas": R(60, 70), "steven": R(5, 100)}
    flat = AP.week_ahead(held, F("system", rows, burn_h=0.5))
    own = AP.week_ahead(held, F("system", rows, burn_h=0.5, held_burn_h={"lukas": 0.8}))
    check(n + ": with no own burn the held account is kept flat (48 points erased at its reset)",
          flat["erased"].get("lukas") == 48.0, flat["erased"])
    check(n + ": with its own burn of 0.8 an hour it is near empty at its reset, nothing erased",
          own["erased"].get("lukas") == 0.0, own["erased"])
    sw = next((e for e in own["events"] if e["kind"] == "switch" and e["to"] == "lukas"), {"left": {}})
    check(n + ": at the fleet's switch the held account has its own burn taken off (60 - 0.8 x 48 h = 21.6)",
          sw["left"].get("lukas") == 21.6, sw)


def t_an_account_outside_the_plan_is_left_alone():
    n = "an_account_outside_the_plan_is_left_alone"
    rows = {**FAR, "fourth": R(50, 100)}
    for runs in ((), RUN):
        d = AP.decide(BASE, F("fourth", rows, runs=runs))
        check("%s: %d runs live: no switch, no stop, no refusal, and the reason names the repair" % (n, len(runs)),
              d["do"] == "normal" and d["to"] is None and "./acct step add" in d["why"], d)
    d = AP.decide(BASE, F("steven", {**FAR, "steven": R(90, 100)}, runs=RUN))
    check(n + ": an account of the plan outside its window is not that case: it is left when its runs end",
          d["do"] == "soft" and d.get("drain") and not d.get("account_end"), d)


def t_a_stopped_fleet_switches_when_an_account_refills():
    """RIMMANDRAKE_SWEEP_ACCOUNT_BURN_REGIMES_TWO_FAULTS_ONE_DAY (the sweep, 2026-11-25): the fleet stopped on system at its
    2% wait floor; lukas reset to 100% an hour later, and the fleet stayed stopped ('no start inside its warning zone')
    until system's own reset, 70 h on."""
    n = "a_stopped_fleet_switches_when_an_account_refills"
    st = {"stopped": {"account": "system", "at": AP.iso(NOW - 3600), "key": "stop_system"}}
    rows = {"steven": R(54, 100), "system": R(2.5, 70), "lukas": R(100, 168)}
    d = AP.decide(BASE, F("system", rows, runs=[], state=st))
    check(n + ": stopped on system inside its warning zone, lukas refilled: the switch to lukas",
          d["do"] == "switch" and d["to"] == "lukas" and "stopped" in d["why"], d)
    d = AP.decide(BASE, F("system", {**rows, "lukas": R(100, 168, age=30.0)}, runs=[], state=st))
    check(n + ": lukas refilled but not confirmed after a poll: the fleet stays stopped, it does not start on system",
          d["do"] == "stopped", d)
    d = AP.decide(BASE, F("system", {**rows, "lukas": R(1, 100)}, runs=[], state=st))
    check(n + ": no account can take over: it stays stopped", d["do"] == "stopped", d)
    d = AP.decide(BASE, F("system", {**rows, "system": R(30, 70)}, runs=[], state=st))
    check(n + ": the stopped account itself has headroom again: the fleet starts on it", d["do"] == "start", d)


def t_a_failed_switch_off_an_account_above_its_line_stops_nothing():
    """RIMMANDRAKE_SWEEP_ACCOUNT_BURN_REGIMES_TWO_FAULTS_ONE_DAY (the sweep, 2026-11-25): steven at 59%, its 48 h window
    over, was left for system; the switcher failed once and the pass stopped the whole fleet, though steven was 7
    points above its line and system could take over (the stop is the brake for a spent account)."""
    n = "a_failed_switch_off_an_account_above_its_line_stops_nothing"
    rows = {"steven": R(59, 100), "system": R(80, 110), "lukas": R(20, 140)}
    key = ACT.switch_key("steven", "system", rows["system"])
    mk = {key: {"phase": "failed", "at": AP.iso(NOW - 300), "from": "steven", "to": "system", "under": True}}
    d = AP.decide(BASE, F("steven", rows, runs=RUN, markers=mk, burn_h=None))
    check(n + ": the switch is tried again, and the fleet is not stopped", d["do"] != "stop" and d.get("above_line"), d)
    d = AP.decide(BASE, F("steven", rows, runs=[], markers=mk, burn_h=None))
    check(n + ": with no live run the failed switch is asked again", d["do"] == "switch" and d.get("to") == "system", d)
    spent = {**rows, "system": R(1, 110), "steven": R(90, 100)}
    k2 = ACT.switch_key("system", "lukas", spent["lukas"])
    d = AP.decide(BASE, F("system", spent, runs=RUN, markers={k2: {"phase": "failed", "at": AP.iso(NOW - 300),
                                                                   "from": "system", "to": "lukas", "under": True}}))
    check(n + ": a failed switch off a spent account still stops the fleet (the brake), and the switch is tried "
              "again from the stop", d["do"] == "stop" or (d["do"] == "soft" and d.get("drain_of") == "stop"), d)
    src = (HERE / "account_actuator.py").read_text()
    check(n + ": the actuator's brake after a failed switch skips an account above its line",
          'd.get("under") and not d.get("above_line")' in src, "the brake reads no above_line")


def t_an_account_end_drain_ends_at_its_bound():
    """RIMMANDRAKE_SWEEP_ACCOUNT_BURN_REGIMES_TWO_FAULTS_ONE_DAY (the sweep, 2026-11-25): steven at its 52% line with a run
    that did not end after its save order held every new run for 30 h while system and lukas could take over, and the
    run burned steven to 1%. Owner 2026-10-28: 'Make sure not to overshoot and get stuck even if there is a surprise
    long-running subagent.'"""
    n = "an_account_end_drain_ends_at_its_bound"
    rows = {"steven": R(51, 150), "system": R(80, 110), "lukas": R(40, 120)}
    def ep(h):
        return {"account_end": {"account": "steven", "warn_line": 53, "line": 52, "save_at": AP.iso(NOW - h * 3600)}}
    d = AP.decide(BASE, F("steven", rows, runs=RUN, state=ep(0.5)))
    check(n + ": half an hour after the save order the switch waits for the live run (a drain at the line)",
          d["do"] == "soft" and d.get("drain") and d.get("account_end"), d)
    d = AP.decide(BASE, F("steven", rows, runs=RUN, state=ep(2.5)))
    check(n + ": past rescue.drain_h after the save order the switch goes, with the run still live",
          d["do"] == "switch" and d.get("to") in ("system", "lukas") and "drain_h" in d["why"], d)
    no_target = {**rows, "system": R(1, 110), "lukas": R(1, 120)}
    d = AP.decide(BASE, F("steven", no_target, runs=RUN, state=ep(2.5)), polled=True)
    check(n + ": past rescue.drain_h with no replacement and a run still live, the fleet stops",
          d["do"] == "stop" and d["to"] is None and d["line"] == 52 and "drain_h" in d["why"], d)
    d = AP.decide(BASE, F("steven", rows, runs=None, state=ep(2.5)))
    check(n + ": runs that cannot be read count as live, and the bound ends their drain too", d["do"] == "switch", d)
    p = copy.deepcopy(BASE)
    p["numbers"]["rescue"]["drain_h"] = None
    d = AP.decide(p, F("steven", rows, runs=RUN, state=ep(9)))
    check(n + ": with rescue.drain_h null the drain at the line waits for its runs, as before",
          d["do"] == "soft" and d.get("drain"), d)
    low = {"steven": R(90, 100), "system": R(4, 110), "lukas": R(40, 120)}
    st = {"account_end": {"account": "system", "warn_line": 6, "line": 5, "save_at": AP.iso(NOW - 9 * 3600)}}
    d = AP.decide(plan(system={"leave": 5}), F("system", low, runs=RUN, state=st))
    check(n + ": an account with an emergency step (a line under 10%) keeps its own end: no switch on the bound above "
              "the emergency percent", d["do"] == "soft" and d.get("drain"), d)
    d = AP.decide(BASE, F("steven", rows, runs=RUN, state={"account_end": {"account": "system", "save_at": AP.iso(
        NOW - 9 * 3600)}}))
    check(n + ": a save order on another account is no start of this drain", d["do"] == "soft" and d.get("drain"), d)
    # the same run with steven's 48 h window over before its line: the drain is 'past its window', with no save order
    past = {**rows, "steven": R(47, 100)}
    def nt(h, acc="steven"):
        return {"state": "soft", "drain": True, "account": acc, "since": AP.iso(NOW - h * 3600), "at": AP.iso(NOW - 60)}
    d = AP.decide(BASE, F("steven", past, runs=RUN, notice=nt(0.5)))
    check(n + ": past its window, half an hour into the drain: the switch waits for the live run", d["do"] == "soft"
          and d.get("drain") and not d.get("account_end"), d)
    d = AP.decide(BASE, F("steven", past, runs=RUN, notice=nt(2.5)))
    check(n + ": past its window, rescue.drain_h into the drain (by the notice's since): the switch goes",
          d["do"] == "switch" and "drain_h" in d["why"], d)
    d = AP.decide(BASE, F("steven", past, runs=RUN, notice=nt(9, "system")))
    check(n + ": a drain notice of another account is no start of this drain", d["do"] == "soft", d)


# ------------------------------------------------------------------ the plan file and the commands
def t_a_step_that_is_not_alive_says_so():
    n = "a_step_that_is_not_alive_says_so"
    blind = F("lukas", {**FAR, "steven": {**R(60, 30), "week_resets_at": None}})
    fresh(BASE, blind)
    rc, text = acct("line", "steven", "20", "--until-reset")
    check(n + ": a line until a reset that nobody can read is written, and the answer says that it is not alive",
          rc == 0 and "NOT ALIVE NOW" in text.splitlines()[0] and len(text.strip().splitlines()) <= 3, text)
    fresh(BASE, F("lukas", {**FAR, "steven": R(60, 30)}))
    rc, text = acct("line", "steven", "20", "--until-reset")
    check(n + ": with the reset known it is alive, and the answer does not say so", rc == 0 and "NOT ALIVE" not in text, text)
    rc, text = acct("step", "add", "night", "--use", "steven", "--leave", "25", "--when", "clock >= 22:00 or clock < 06:00")
    check(n + ": a step for the night, added at 2 PM, says that it is not alive now", rc == 0 and "NOT ALIVE NOW" in text, text)


def t_one_file_binds_at_the_next_read():
    n = "one_file_binds_at_the_next_read"
    rows = {"steven": R(90, 150), "system": R(80, 110), "lukas": R(1, 120)}
    fresh(plan(steven={"when": None}), F("lukas", rows, burn_h=None))
    rc, a = acct("next", cwd="/tmp")
    acct("order", "system", "steven", "lukas", "--why", "t")
    rc2, b = acct("next", cwd="/tmp")
    check(n + ": a write changes the next decision of another process", "Next: steven" in a and "Next: system" in b
          and rc == rc2 == 0, (a, b))
    f = rescue_frame()
    p = copy.deepcopy(OPEN)
    fresh(p, f)
    before = acct("next")[1]
    acct("set", "numbers.switch_cost_pts=500")
    after = acct("next")[1]
    check(n + ": a number of the plan file decides", "SWITCH" in before and "NORMAL" in after, (before, after))
    thin = F("lukas", {"steven": R(30, 150), "system": R(3, 110), "lukas": R(1, 120)}, burn_h=None)
    fresh(OPEN, thin)
    before = acct("next")[1]
    acct("set", "numbers.entry_margin_pct=50")
    after = acct("next")[1]
    check(n + ": the entry margin is the plan file's number, not the code's", "Next: steven" in before
          and "steven" not in after.split("Next:")[-1][:12] and "SWITCH" not in after, (before, after))
    real = AP.SEED
    AP.SEED = TMP / "no-seed.json"
    try:
        rc4, _ = acct("next")
    finally:
        AP.SEED = real
    check(n + ": with a plan file the seed is never read", rc4 == 0)


def t_a_bad_write_keeps_the_old_plan():
    n = "a_bad_write_keeps_the_old_plan"
    fresh()
    before, hist = store_snap(), (TMP / "plan" / "history.jsonl").read_bytes()
    for argv in (["line", "lukas", "-5"], ["line", "lukas", "0"], ["line", "nobody", "5"], ["order", "lukas", "codex"],
                 ["step", "add", "x", "--use", "lukas", "--leave", "5", "--when", "left >> 3"],
                 ["step", "add", "x", "--use", "lukas", "--leave", "5", "--until", "moon > 3"],
                 ["step", "add", "system", "--use", "lukas", "--leave", "5"], ["hold", "--why", "no end"],
                 ["set", "numbers.switch_cost_pts=-1"], ["set", "numbers.nonesuch=1"], ["step", "rm", "nonesuch"],
                 ["step", "add", "y", "--use", "lukas", "--leave", "5", "--ends-at-reset", "nobody"],
                 ["line", "lukas", "9", "--until", "tomorrow"], ["step", "set", "lukas", "colour=red"]):
        rc, text = acct(*argv)
        check("%s: %s" % (n, " ".join(argv)), rc == AP.REFUSED and text.startswith("REFUSED") and store_snap() == before
              and (TMP / "plan" / "history.jsonl").read_bytes() == hist, (rc, text))
    rc, text = acct("frobnicate")
    check(n + ": a word that is no command is REFUSED, exit 3, not could-not-look", rc == AP.REFUSED and "repair" in text, (rc, text))
    rc, text = acct("hold", "--why", "no end")
    check(n + ": the refusal names its repair", "repair: ./acct hold --for 2h" in text, text)
    for argv in (["step", "rm", "steven"], ["step", "rm", "system"], ["step", "rm", "lukas"]):
        rc, text = acct(*argv)
    check(n + ": the last Claude step cannot be removed", rc == AP.REFUSED and any(
        s["use"] == "lukas" for s in on_disk()["steps"]), (rc, text))
    tamper_store("account_plan.steps", json.dumps([{"name": "bad", "use": "nobody", "leave": 5}]))
    rc, text = acct("next")
    check(n + ": a plan broken by hand is refused at the read, with the repair", rc == AP.REFUSED and "./acct undo" in text, text)
    rc, text = acct("undo")
    check(n + ": and undo restores the last good plan", rc == 0 and acct("next")[0] == 0, text)


def t_two_writers_lose_no_change():
    n = "two_writers_lose_no_change"
    fresh()
    rev = on_disk()["rev"]
    ps = [subprocess.Popen([sys.executable, str(HERE / "account_plan.py"), "step", "add", "w%d" % i, "--use", "lukas",
                            "--leave", str(10 + i), "--for", "1h", "--why", "writer %d" % i],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT) for i in range(8)]
    outs = [p.communicate()[0].decode() for p in ps]
    p = on_disk()
    names = {s["name"] for s in p["steps"]}
    hist = [json.loads(x) for x in (TMP / "plan" / "history.jsonl").read_text().splitlines()]
    check(n + ": 8 writers at once, 8 steps", all("w%d" % i in names for i in range(8)), (sorted(names), outs))
    check(n + ": 8 revisions and 8 history lines", p["rev"] == rev + 8 and len(hist) == 1 + 8
          and sorted(h["rev"] for h in hist) == list(range(rev, rev + 9)), (p["rev"], len(hist)))


WRITES = (["order", "lukas", "system", "steven"], ["order", "system", "lukas", "steven", "--for", "2h", "--line", "steven=9"],
          ["line", "steven", "40"], ["line", "steven", "5", "--until-reset"], ["line", "codex", "10", "--for", "3h"],
          ["step", "add", "night", "--use", "steven", "--leave", "25", "--when", "clock >= 22:00 or clock < 06:00"],
          ["step", "set", "steven", "warn=4", "until=hours_to_reset < 2"], ["step", "move", "lukas", "--first"],
          ["step", "rm", "codex"], ["set", "numbers.switch_cost_pts=7", "numbers.burn_mode.window_h=12"],
          ["switch", "system"], ["pin", "lukas", "--for", "2h"], ["hold", "--for", "30m"])


def t_every_write_has_an_undo():
    n = "every_write_has_an_undo"
    for argv in WRITES:
        fresh()
        before = on_disk()
        rc, text = acct(*argv, "--why", "t")
        lines = text.strip().splitlines()
        rev = on_disk()["rev"]
        ok = rc == 0 and len(lines) <= 3 and lines[-1] == "undo: ./acct undo %d" % rev and on_disk() != before
        rc2, text2 = acct("undo", str(rev))
        after = on_disk()
        after.pop("rev")
        before.pop("rev")
        check("%s: %s" % (n, " ".join(argv)), ok and rc2 == 0 and after == before, (rc, text, rc2, text2))
    fresh()
    acct("hold", "--for", "1h")
    rc, _ = acct("release")
    rc2, text = acct("undo")
    check(n + ": release, and its undo brings the hold back", rc == 0 and rc2 == 0 and on_disk()["holds"], text)


def t_a_write_is_never_refused_for_a_missing_flag():
    n = "a_write_is_never_refused_for_a_missing_flag"
    fresh()
    rc, text = acct("line", "steven", "40")
    h = AP.history()[-1]
    check(n + ": no flag at all: done, and the history says so", rc == 0 and h["why"] == "no reason given", (rc, text, h))
    said = "why not 40? do it"
    rc, _ = acct("line", "steven", "41", "--owner-said", said)
    h = AP.history()[-1]
    check(n + ": his words are kept as typed, a question included, and owed to the ledger",
          rc == 0 and h["owner_said"] == said and h.get("ledger") == "owed", h)
    rc, _ = acct("line", "steven", "42", "--per-ruling", "SOME_RULING")
    check(n + ": a ruling alone is enough", rc == 0 and AP.history()[-1]["per_ruling"] == "SOME_RULING")


def t_every_step_flag_changes_its_field_or_is_refused():
    """2026-12-22: `./acct step set steven_gift_burn --ends "2026-12-24 21:00"` printed DONE and changed nothing."""
    n = "every_step_flag_changes_its_field_or_is_refused"
    base = plan()
    base["steps"].insert(0, {"name": "gift", "use": "steven", "leave": 9, "warn": 1, "until": "left < 3",
                             "when": "left > 2", "from": "2026-11-24T13:00", "ends": "2026-11-26T00:00", "keep_window": "w1"})
    fresh(base)

    def gift():
        return on_disk()["steps"][AP.find_step(on_disk(), "gift")]

    # each flag of the parser is in one of these tables: a flag that is added later fails here until it is decided
    sets = {"--use": ("use", "system", "system"), "--leave": ("leave", "12", 12), "--warn": ("warn", "4", 4),
            "--until": ("until", "hours_to_reset < 2", "hours_to_reset < 2"), "--when": ("when", "left > 7", "left > 7"),
            "--ends": ("ends", "2026-12-24 21:00", "2026-12-24 21:00"), "--from": ("from", "2026-11-24 12:00", "2026-11-24 12:00"),
            "--keep-window": ("keep_window", "w2", "w2")}
    life = {"--for", "--until-reset", "--ends-at-reset"}
    place = {"--before": ["lukas"], "--after": ["lukas"], "--first": [], "--last": []}
    who = {"--why", "--owner-said", "--by-card", "--per-ruling", "--help", "-h"}
    meter = {"--reserve-for"}       # a meter account's step only: set below on codex
    sub = next(x for x in AP.parser()._actions if getattr(x, "choices", None) and "step" in x.choices).choices["step"]
    flags = {o for x in sub._actions for o in x.option_strings}
    check(n + ": each flag of `step` has its row in this test", flags == set(sets) | meter | life | set(place) | who,
          flags ^ (set(sets) | meter | life | set(place) | who))
    for flag, (field, text_, want) in sets.items():
        was = gift()
        rc, text = acct("step", "set", "gift", flag, text_)
        got = gift()
        check("%s: set %s changes `%s` and no other field" % (n, flag, field), rc == 0 and text.startswith("DONE rev")
              and got == {**was, field: want}, (rc, text, got))
    was = on_disk()["steps"][AP.find_step(on_disk(), "codex")]
    rc, text = acct("step", "set", "codex", "--reserve-for", "audio")
    check(n + ": set --reserve-for changes `reserve_for` of a meter account's step and no other field", rc == 0
          and on_disk()["steps"][AP.find_step(on_disk(), "codex")] == {**was, "reserve_for": "audio"}, (rc, text))
    rc, text = acct("step", "set", "gift", "--use", "steven", "--warn", "", "--until", "", "--when", "", "--ends", "", "--keep-window", "")
    check(n + ": an empty text clears a field, and several flags go in one write", rc == 0 and gift() == {
        "name": "gift", "use": "steven", "leave": 12, "from": "2026-11-24 12:00"}, (rc, text, gift()))
    rc, text = acct("step", "set", "gift", "--for", "2h")
    got = gift()
    check(n + ": set --for 2h is a life from now", rc == 0 and AP.stamp(got["from"]) == NOW and AP.stamp(got["ends"]) == NOW + 7200,
          (rc, text, got))
    acct("step", "set", "gift", "--from", "2026-11-24 12:00")
    for argv, start_ in ((["--until-reset"], AP.iso(NOW)), (["--ends-at-reset", "system", "--from", "2026-11-25T09:00", "--ends", ""], "2026-11-25T09:00"),
                         (["--ends-at-reset", "steven"], "2026-11-25T09:00")):
        rc, text = acct("step", "set", "gift", *argv)
        got = gift()
        check("%s: set %s ends the step at that reset; a past `from` becomes now, a given or a future one stays" % (
            n, " ".join(argv)), rc == 0 and got.get("ends_at_reset_of") == ("system" if "system" in argv else "steven")
            and got["from"] == start_, (rc, text, got))
    was = gift()
    rc, text = acct("step", "set", "gift", "--ends-at-reset", "")
    check(n + ": an empty --ends-at-reset clears that end and nothing else", rc == 0 and gift() == {
        k: v for k, v in was.items() if k != "ends_at_reset_of"}, (rc, text, gift()))
    before, hist = store_snap(), (TMP / "plan" / "history.jsonl").read_bytes()

    def same():
        return store_snap() == before and (TMP / "plan" / "history.jsonl").read_bytes() == hist

    refused = [(["step", "set", "gift", f, *v], f) for f, v in place.items()]
    refused += [(["step", "set", "gift", "--until", "2026-12-24 21:00"], "--ends"),      # rev 68 of the live plan
                (["step", "set", "gift", "until=2026-12-24T21:00"], "--ends"),
                (["step", "add", "x", "--use", "lukas", "--leave", "5", "--until", "2026-12-24 21:00"], "--ends"),
                (["step", "set", "gift", "--ends", "tomorrow"], "ends"), (["step", "set", "gift", "--warn", "some"], "warn"),
                (["step", "set", "gift", "leave=5", "--leave", "6"], "leave"), (["step", "set", "gift", "leave=5", "leave=6"], "leave"),
                (["step", "set", "gift", "--for", "2h", "--ends", "2026-12-24 21:00"], "ends"),
                (["step", "set", "gift", "leave=5", "--for", ""], "duration"),
                (["step", "add", "x", "--use", "lukas", "--leave", "5", "warn=4"], "warn=4"),
                (["step", "add", "x", "--use", "lukas", "--leave", "5", "--warn", "some"], "warn"),
                (["step", "add", "x", "--use", "lukas", "--leave", "5", "--for", "2h", "--ends", "2026-12-24 21:00"], "--for"),
                (["step", "add", "x", "--use", "lukas", "--leave", "5", "--first", "--after", "lukas"], "--after"),
                (["step", "move", "gift", "--last", "--leave", "5"], "--leave"), (["step", "rm", "gift", "--ends", "2026-12-24"], "--ends"),
                (["step", "rm", "gift", "leave=5"], "leave=5"),
                (["line", "steven", "30", "--when", "left > 7"], "--when"),
                (["line", "steven", "30", "--for", "2h", "--until", "2026-11-26T00:00"], "--until")]
    for argv, word in refused:
        rc, text = acct(*argv)
        check("%s: refused by name: %s" % (n, " ".join(argv)), rc == AP.REFUSED and text.startswith("REFUSED") and word in text
              and "repair" in text and same(), (rc, text))


def t_a_write_that_changes_nothing_says_no_change():
    n = "a_write_that_changes_nothing_says_no_change"
    fresh()
    rev, before, hist = on_disk()["rev"], store_snap(), (TMP / "plan" / "history.jsonl").read_bytes()
    leave = next(s for s in on_disk()["steps"] if s["name"] == "lukas")["leave"]
    cost = on_disk()["numbers"]["switch_cost_pts"]
    for argv in (["step", "set", "lukas", "leave=%s" % leave], ["step", "set", "lukas", "--leave", str(leave)],
                 ["step", "set", "lukas"], ["step", "set", "lukas", "ends="], ["set", "steps.lukas.ends="],
                 ["set", "numbers.switch_cost_pts=%s" % cost], ["line", "lukas", str(leave)]):
        rc, text = acct(*argv, "--why", "t")
        check("%s: %s" % (n, " ".join(argv)), rc == 0 and text.startswith("NO CHANGE") and "DONE" not in text
              and "rev %d" % rev in text and "undo" not in text and store_snap() == before
              and (TMP / "plan" / "history.jsonl").read_bytes() == hist, (rc, text))
    rc, text = acct("step", "set", "lukas", "--leave", str(leave + 1))
    check(n + ": the next write that changes a field is DONE at the next revision", rc == 0
          and text.startswith("DONE rev %d" % (rev + 1)), (rc, text))


def t_a_hold_needs_an_end_and_ends_by_itself():
    n = "a_hold_needs_an_end_and_ends_by_itself"
    fresh(OPEN, rescue_frame())
    rc, text = acct("hold", "--why", "stop the switching")
    check(n + ": no end -> refused, with the repair", rc == AP.REFUSED and "--for 2h" in text, text)
    rc, text = acct("hold", "--for", "1h", "--why", "stop the switching")
    p = on_disk()
    at = AP.stamp(p["holds"][0]["at"])
    d = AP.decide(p, rescue_frame(now=at + 60))
    check(n + ": while it stands the decision is passive, with its why", rc == 0 and d["do"] == "passive"
          and "stop the switching" in d["why"], d)
    d = AP.decide(p, rescue_frame(now=at + 3700))
    check(n + ": after its end the plan acts again with no command", d["do"] == "switch", d)


def t_a_request_is_done_by_the_switchers_log():
    n = "a_request_is_done_by_the_switchers_log"
    rows = {"steven": R(90, 150), "system": R(80, 160), "lukas": R(60, 150)}
    fresh(OPEN, F("lukas", rows))
    acct("switch", "system", "--why", "t")
    p = on_disk()
    at = AP.stamp(p["requests"][0]["at"])
    d = AP.decide(p, F("lukas", rows, runs=RUN, now=at + 60))
    check(n + ": a run is live -> it waits, and no start is refused", d["do"] == "normal" and d["pending"]["to"] == "system", d)
    d = AP.decide(p, F("lukas", rows, runs=None, now=at + 60))
    check(n + ": unreadable runs count as live", d["do"] == "normal", d)
    d = AP.decide(p, F("lukas", rows, now=at + 60))
    check(n + ": no run live -> the switch", d["do"] == "switch" and d["to"] == "system" and not d.get("under"), d)
    log = [{"op": "use", "changed": True, "from": "lukas", "to": "system", "ts": AP.iso(at + 120)},
           {"op": "use", "changed": True, "from": "system", "to": "lukas", "ts": AP.iso(at + 900)}]
    d = AP.decide(p, F("lukas", rows, now=at + 1000, switches=log, hand=True))
    check(n + ": after the log shows that switch, the request causes no second one", d["do"] == "normal"
          and not d.get("pending"), d)
    d = AP.decide(p, F("lukas", rows, now=at + 25 * 3600))
    check(n + ": an ended request causes none", d["do"] == "normal" and not d.get("pending"), d)
    fresh(OPEN, F("lukas", rows, runs=RUN))
    acct("switch", "system", "--now", "--why", "t")
    p = on_disk()
    at = AP.stamp(p["requests"][0]["at"])
    d = AP.decide(p, F("lukas", rows, runs=RUN, now=at + 60))
    v = AP.legacy_view(p, F("lukas", rows, runs=RUN, now=at + 60))
    check(n + ": --now goes with a run live, and with no drain", d["do"] == "switch" and v["pull_drain_max_s"] == 0, (d, v))
    v = AP.legacy_view(p, F("system", rows, runs=RUN, now=at + 600, switches=log[:1]))
    check(n + ": a --now request that is done takes no later rescue's drain away", v["pull_drain_max_s"] == 7200, v["pull_drain_max_s"])
    rc, text = acct("switch", "codex")
    check(n + ": a meter account is no switch target", rc == AP.REFUSED, text)


def t_whatif_writes_nothing():
    n = "whatif_writes_nothing"
    fresh(OPEN, rescue_frame(RUN))
    d = TMP / "plan"
    snap = {x.name: x.read_bytes() for x in d.iterdir()}
    s_snap = store_snap()
    rc, text = acct("whatif", "--", "set", "numbers.rescue.drain_h=null")
    check(n + ": the answer has now and then", rc == 0 and "nothing is written" in text and "now:" in text
          and "then:" in text and "SWITCH" in text.split("then:")[0] and "NORMAL" in text.split("then:")[1], text)
    check(n + ": no file changed and none appeared", {x.name: x.read_bytes() for x in d.iterdir()} == snap and store_snap() == s_snap)
    rc, text = acct("whatif", "--", "line", "lukas", "-3")
    check(n + ": a bad change is refused there too", rc == AP.REFUSED, text)
    rc, text = acct("whatif", "--", "status")
    check(n + ": it takes a write only", rc == AP.REFUSED, text)


def t_the_four_answers_stay_apart():
    n = "the_four_answers_stay_apart"
    rows = {"steven": {"source": "UNMEASURED", "why": "token needs a refresh"}, "system": R(80, 110), "lukas": R(18, 120)}
    codex0 = {**AP.reading(None, NOW), "left": 0.0, "ok": True, "state": "MEASURED", "reset": NOW + 90 * 3600,
              "age_min": 3.0, "last_left": 0.0, "burn_h": 0.2}
    fresh(BASE, F("lukas", rows, codex=codex0))
    rc, text = acct("readings")
    st = next(x for x in text.splitlines() if x.strip().startswith("steven"))
    cx = next(x for x in text.splitlines() if x.strip().startswith("codex"))
    check(n + ": a level that was not read says UNMEASURED and its cause, never a number",
          "UNMEASURED" in st and "token needs a refresh" in st and "%" not in st.split("[")[0], st)
    check(n + ": a measured zero prints 0 and exits 0", rc == 0 and "0% left" in cx, cx)
    rc, text = acct("can-use", "codex")
    check(n + ": can-use on a measured zero answers NO, exit 1", rc == AP.NO and text.startswith("NO"), (rc, text))
    rc, text = acct("can-use", "codex", frame=F("lukas", rows))
    check(n + ": can-use on an unread meter is COULD NOT LOOK, exit 2", rc == AP.COULD_NOT_LOOK and "COULD NOT LOOK" in text, text)
    rc, text = acct("status", frame=F("lukas", {**rows, "lukas": R(18, 120, src="ESTIMATE")}))
    check(n + ": status with the live level unread exits 2", rc == AP.COULD_NOT_LOOK, (rc, text[:200]))
    rc, text = acct("status", frame=F(None, rows, live_why="the switcher did not answer"))
    check(n + ": status with the live account unknown exits 2 and says why", rc == AP.COULD_NOT_LOOK
          and "the switcher did not answer" in text, text[:300])
    rc, text = acct("release")
    check(n + ": nothing to release is NONE, exit 5", rc == AP.NONE and text.startswith("NONE"), (rc, text))
    rc, text = acct("measures", frame={**F("lukas", rows), "series": [], "switches": []})
    check(n + ": measures with no reset and no switch is NONE, exit 5", rc == AP.NONE, (rc, text))
    os.chmod(TMP / "control.db", 0o400)
    try:
        rc, text = acct("line", "steven", "40", frame=F("lukas", rows))
    finally:
        for dbp in TMP.glob("control.db*"):
            os.chmod(dbp, 0o644)
    check(n + ": a write that broke is FAILED, exit 4", rc == AP.FAILED and text.startswith("FAILED"), (rc, text))
    clear_store_plan()
    for x in (TMP / "plan").iterdir():
        x.unlink()
    rc, text = acct("next")
    check(n + ": no plan in store is NONE with the repair", rc == AP.NONE and "./acct init" in text, (rc, text))


def t_every_account_is_listed_as_left():
    n = "every_account_is_listed_as_left"
    codex = {**AP.reading(None, NOW), "left": 99.0, "ok": True, "state": "MEASURED", "reset": NOW + 160 * 3600,
             "age_min": 4.0, "last_left": 99.0, "burn_h": 0.2}
    fresh(BASE, F("lukas", FAR, codex=codex))
    for cmd in ("status", "readings"):
        rc, text = acct(cmd)
        body = text.split("ACCOUNTS (what is LEFT)")[1]
        lines = {a: next((x for x in body.splitlines() if x.strip().startswith(a)), "") for a in
                 ("system", "lukas", "steven", "codex", "jpl-genai")}
        check("%s: %s has a line for each of the five" % (n, cmd), all(lines.values()), lines)
        check("%s: %s says left, a Pacific reset and an age, never used" % (n, cmd), all(
            "% left" in lines[a] and ("PST" in lines[a] or "PDT" in lines[a]) and "min old" in lines[a]
            for a in ("system", "lukas", "steven", "codex")) and "used" not in body, body)
        check("%s: %s says that jpl-genai is not on this machine" % (n, cmd), "not on this machine" in lines["jpl-genai"])
    rc, text = acct("readings", frame=F("lukas", FAR, codex=codex, genai=["failed", "exit 3: no session"]))
    check(n + ": a genai read that failed is UNMEASURED with its cause", "UNMEASURED: exit 3: no session" in text, text)
    # each Claude account's own per-model weekly meter (Fable) prints beside the all-models one, as LEFT
    fw = lambda p, h: {"Fable": {"pct_left": p, "hours_to_reset": h, "resets_at": None if h is None else AP.iso(NOW + h * 3600)}}
    rows = {"system": {**R(25, 96), "model_weeks": fw(10, 96)}, "lukas": {**R(85, 99), "model_weeks": fw(None, None)},
            "steven": {**R(86, 98, stale=True), "model_weeks": fw(98, 98)}}
    est_rows = {**rows, "steven": {**R(86, 98, src="ESTIMATE"), "model_weeks": fw(98, 98)}}
    for cmd in ("status", "readings"):
        rc, text = acct(cmd, frame=F("system", rows, codex=codex))
        body = text.split("ACCOUNTS (what is LEFT)")[1]
        ln = {a: next((x for x in body.splitlines() if x.strip().startswith(a)), "") for a in rows}
        check("%s: %s: a measured Fable meter prints as left with its Pacific reset" % (n, cmd),
              re.search(r"25% left.*\]  Fable week 10% left, resets .*(PST|PDT) \(in 96 h\)  step", ln["system"]), ln["system"])
        check("%s: %s: a Fable meter whose window reset since is UNMEASURED by name, never full or empty" % (n, cmd),
              "Fable week UNMEASURED: its window reset since the reading" in ln["lukas"], ln["lukas"])
        check("%s: %s: a Fable meter of a stale reading is UNMEASURED now, at most its last level" % (n, cmd),
              "Fable week UNMEASURED now (STALE): at most 98% left" in ln["steven"] and "used" not in body, ln["steven"])
        rc_e, text_e = acct(cmd, frame=F("system", est_rows, codex=codex))
        body_e = text_e.split("ACCOUNTS (what is LEFT)")[1]
        st_e = next((x for x in body_e.splitlines() if x.strip().startswith("steven")), "")
        check("%s: %s: a Fable meter of a non-MEASURED (ESTIMATE) reading is UNMEASURED, never measured" % (n, cmd),
              "Fable week UNMEASURED now (ESTIMATE): at most 98% left" in st_e and "Fable week 98% left" not in st_e, st_e)


def t_status_reads_no_slow_source():
    n = "status_reads_no_slow_source"
    import account_live
    import account_usage
    called = []
    saved = (account_usage.read_codex_points, account_usage.read_genai_status, account_usage.read_now, account_usage.poll,
             account_live.read, ACT.live_detached_runs, ACT.switches, ACT.read_markers, ACT.load_state)
    account_usage.read_codex_points = lambda: called.append("codex") or {}
    account_usage.read_genai_status = lambda: called.append("genai") or ("absent", None)
    account_usage.poll = lambda *a, **k: called.append("poll")
    account_usage.read_now = lambda now=None: {"accounts": FAR}

    class Ans:
        kind, value = "value", {"live": "lukas"}
    account_live.read = lambda **k: Ans()
    ACT.live_detached_runs = lambda: []
    ACT.switches, ACT.read_markers, ACT.load_state = (lambda path=None: []), (lambda: {}), (lambda: {})
    fresh()
    del os.environ["RM_ACCOUNT_PLAN_FRAME"]
    try:
        for cmd in (["status"], ["next"], ["plan"], ["readings"], ["forecast", "--rate", "4"],
                    ["whatif", "--", "line", "steven", "40"], ["hold", "--for", "1m"]):
            rc, text = acct(*cmd)
        check(n + ": seven commands, no Codex reader, no GenAI reader, no poll", called == [], called)
        AP.gather(slow=True)
        check(n + ": only the timed pass reads the slow sources, and keeps them for status", called == ["codex", "genai"]
              and (TMP / "plan" / "frame.json").exists(), called)
    finally:
        os.environ["RM_ACCOUNT_PLAN_FRAME"] = str(TMP / "frame.json")
        (account_usage.read_codex_points, account_usage.read_genai_status, account_usage.read_now, account_usage.poll,
         account_live.read, ACT.live_detached_runs, ACT.switches, ACT.read_markers, ACT.load_state) = saved
    big = copy.deepcopy(OPEN)
    for i in range(12):
        big["steps"].insert(0, {"name": "t%d" % i, "use": ("steven", "system", "lukas")[i % 3], "leave": 3 + i,
                                "when": "clock >= %02d:00 and clock < %02d:30 or hours_to_reset < %d" % (i, i + 1, i)})
    f = F("lukas", {"steven": R(90, 30), "system": R(80, 100), "lukas": R(40, 160)}, runs=RUN)
    t0 = time.time()
    AP.decide(big, f)
    AP.forecast_text(big, f)
    dt = time.time() - t0
    check(n + ": a decision and a forecast on 16 steps with conditions take under a second (%.3f s)" % dt, dt < 1.0)
    check(n + ": the code calls no model and runs no subprocess", "import subprocess" not in SRC and "claude -p" not in SRC
          and "anthropic" not in SRC.lower())


def t_the_tool_never_touches_a_credential():
    n = "the_tool_never_touches_a_credential"
    low = SRC.lower()
    for word in ("credential", "token", "oauth", ".claude.json", "password", "secret"):
        body = "\n".join(ln for ln in low.splitlines() if "never" not in ln and "t_the_tool" not in ln)
        check("%s: the code has no `%s`" % (n, word), word not in body)
    check(n + ": it calls no switcher verb itself", "fleet-stop" not in SRC and "armed_call" not in SRC
          and "--confirm" not in SRC and "ACT.run(" not in SRC)


# ------------------------------------------------------------------ Burn Mode and the measures
def CX(left, h, burn=0.5, ok=True):
    return {**AP.reading(None, NOW), "left": left if ok else None, "ok": ok, "state": "MEASURED" if ok else "ESTIMATE",
            "reset": NOW + h * 3600, "age_min": 5.0, "last_left": left, "burn_h": burn}


def t_burn_mode_enters_on_measured_allowance_at_risk():
    n = "burn_mode_enters_on_measured_allowance_at_risk"
    b = AP.burn_mode(BASE, F("lukas", FAR, codex=CX(60, 20)))["accounts"]["codex"]
    check(n + ": 60 usable points, 20 h, 0.5 an hour -> on, target 3 an hour, 50 at risk",
          b["state"] == "on" and b["target_burn_pct_h"] == 3.0 and b["at_risk_pts"] == 50.0, b)
    b = AP.burn_mode(BASE, F("lukas", FAR, codex=CX(60, 20, burn=None)))["accounts"]["codex"]
    check(n + ": an unknown burn is unmeasured, never on", b["state"] == "unmeasured", b)
    b = AP.burn_mode(BASE, F("lukas", FAR, codex=CX(60, 20, ok=False)))["accounts"]["codex"]
    check(n + ": an estimated level is unmeasured", b["state"] == "unmeasured", b)
    b = AP.burn_mode(BASE, F("lukas", FAR, codex=CX(60, 100)))["accounts"]["codex"]
    check(n + ": a reset 100 h away is off", b["state"] == "off", b)
    b = AP.burn_mode(BASE, F("lukas", FAR, codex=CX(60, 20, burn=2.9)))["accounts"]["codex"]
    check(n + ": 2 points at risk is under the minimum: off", b["state"] == "off", b)
    bm = AP.burn_mode(BASE, F("lukas", {**FAR, "lukas": R(60, 10)}, burn_h=1.0))
    check(n + ": the live Claude account has it too, on its floor line, and the others do not",
          bm["accounts"]["lukas"]["state"] == "on" and bm["accounts"]["lukas"]["usable_pts"] == 59.0
          and "steven" not in bm["accounts"] and bm["on"] == ["lukas"], bm)


def t_burn_mode_never_counts_under_a_leave_line():
    n = "burn_mode_never_counts_under_a_leave_line"
    p = copy.deepcopy(BASE)
    p["numbers"]["reset_day"]["accounts"] = ["system", "lukas"]
    b = AP.burn_mode(p, F("lukas", FAR, codex=CX(30, 20, burn=0.0)))["accounts"]["codex"]
    check(n + ": codex at 30 with a 25 line: 5 usable, target 0.25 an hour", b["usable_pts"] == 5.0
          and b["target_burn_pct_h"] == 0.25 and b["line"] == 25, b)
    b = AP.burn_mode(p, F("lukas", FAR, codex=CX(20, 20, burn=0.0)))["accounts"]["codex"]
    check(n + ": under its line there is nothing to burn: off", b["state"] == "off" and b["usable_pts"] == 0.0, b)
    q = plan(steven={"when": None})
    b = AP.burn_mode(q, F("steven", {**FAR, "steven": R(90, 10)}, burn_h=1.0))["accounts"]["steven"]
    check(n + ": Steve's account at 90 with a 52 line: 38 usable", b["usable_pts"] == 38.0, b)


def t_burn_mode_does_not_raise_on_a_loaded_machine():
    n = "burn_mode_does_not_raise_on_a_loaded_machine"
    for load, want in ((41.0, False), (5.0, True), (None, False)):
        bm = AP.burn_mode(BASE, F("lukas", FAR, codex=CX(60, 20), load=load))
        check("%s: load %s on 14 cores -> raise_ok %s" % (n, load, want), bm["raise_ok"] is want
              and ("41" in bm["load_why"] if load == 41.0 else True) and bm["accounts"]["codex"]["state"] == "on", bm)


def t_burn_mode_ends_at_the_reset():
    n = "burn_mode_ends_at_the_reset"
    cx = CX(60, 20)
    check(n + ": on before it", AP.burn_mode(BASE, F("lukas", FAR, codex=cx))["on"] == ["codex"])
    late = AP.burn_mode(BASE, F("lukas", FAR, codex={**cx, "left": 100.0, "last_left": 100.0, "reset": NOW + 167 * 3600,
                                                     "burn_h": 0.1}))
    check(n + ": the first reading of the new week is off, with no command", late["on"] == []
          and late["accounts"]["codex"]["state"] == "off", late)
    f = F("lukas", {**FAR, "lukas": R(60, 10)}, burn_h=1.0)
    check(n + ": the live account, on before its reset", AP.burn_mode(BASE, f)["on"] == ["lukas"])
    f2 = F("lukas", {**FAR, "lukas": R(60, 10)}, burn_h=1.0, now=NOW + 11 * 3600)
    check(n + ": with a reading from before a reset that has passed it is not on",
          AP.burn_mode(BASE, f2)["accounts"]["lukas"]["state"] != "on", AP.burn_mode(BASE, f2))


def t_burn_mode_reads_a_passed_reset_as_unmeasured():
    n = "burn_mode_reads_a_passed_reset_as_unmeasured"
    for h in (0, -2):
        b = AP.burn_mode(BASE, F("lukas", FAR, codex=CX(60, h)))["accounts"]["codex"]
        check("%s: a codex reset %s h from now is unmeasured, never on (it crashed `./acct status` on 2026-12-20)" % (n, h),
              b["state"] == "unmeasured" and "passed" in b["why"], b)


def t_the_reset_day_rule_is_plan_data():
    n = "the_reset_day_rule_is_plan_data"
    p = plan(system={"leave": 3})
    f = F("lukas", {"steven": R(90, 10), "system": R(80, 10), "lukas": R(18, 120)}, codex=CX(60, 10))
    check(n + ": codex inside the day: line 0", rule(p, "codex", f)["line"] == 0 and rule(p, "codex", f)["reset_day"])
    check(n + ": a Claude account inside the day: its floor, never 0", rule(p, "system", f)["line"] == 1)
    check(n + ": outside the day: its own line", rule(p, "system", F("lukas", FAR, codex=CX(60, 100)))["line"] == 3
          and rule(p, "codex", F("lukas", FAR, codex=CX(60, 100)))["line"] == 25)
    q = plan(steven={"when": None})
    check(n + ": Steve's account is not in the list and keeps 52", rule(q, "steven", f)["line"] == 52)
    fresh(p, f)
    rc, _ = acct("set", "numbers.reset_day.hours=0")
    check(n + ": the hours are a number of the plan: 0 turns the rule off", rc == 0 and rule(on_disk(), "codex", f)["line"] == 25)
    rc, text = acct("can-use", "codex", frame=F("lukas", FAR, codex=CX(20, 10)))
    fresh(p, f)
    rc2, text2 = acct("can-use", "codex", frame=F("lukas", FAR, codex=CX(20, 10)))
    check(n + ": can-use follows it: 20% left is NO without the rule and yes on the reset day", rc == AP.NO and rc2 == 0
          and "reset day" in text2, (text, text2))


def t_measured_short_window_exhaustion_refuses_a_new_run():
    n = "measured_short_window_exhaustion_refuses_a_new_run"
    after = NOW + 300
    current = {**R(70, 50), "session_pct_left": 0, "session_resets_at": AP.iso(after)}
    frame = F("system", {**FAR, "system": current})
    code, reason = AP.can_use(BASE, frame, "system")
    check(n + ": the real start gate refuses a measured exhausted short window", code == AP.NO and "5-hour" in reason,
          (code, reason))
    notice = AP.machine_notice(BASE, frame, "system", NOW, "SteveDesktop")
    check(n + ": the follower gets the refusal without a save order", "5-hour" in (AP.notice_refusal(notice, NOW) or "")
          and not notice.get("account_end"), notice)
    check(n + ": that short-window refusal cannot outlive its reset", AP.notice_refusal(notice, after) is None, notice)

    available = F("system", {**FAR, "system": dict(current, session_pct_left=20)})
    code, reason = AP.can_use(BASE, available, "system")
    check(n + ": the start gate permits a run with 20% left in the active short window", code == AP.OK, (code, reason))
    notice = AP.machine_notice(BASE, available, "system", NOW, "SteveDesktop")
    check(n + ": the follower also permits a run with 20% left", AP.notice_refusal(notice, NOW) is None, notice)
    for row in (dict(current, stale=True), dict(current, session_pct_left=None),
                dict(current, session_resets_at=AP.iso(NOW - 1))):
        code, reason = AP.can_use(BASE, dict(frame, rows={**FAR, "system": row}), "system")
        check(n + ": unread or past-window evidence cannot claim measured exhaustion", "5-hour" not in reason, reason)


def t_a_dated_line_overrides_the_default_reset_day_line():
    n = "a_dated_line_overrides_the_default_reset_day_line"
    current = AP.stamp("2026-12-01T12:29:00-08:00")
    reset = AP.stamp("2026-12-02T11:59:00-08:00")
    end = AP.stamp("2026-12-01T23:59:00-08:00")
    p = plan()
    p["steps"].insert(0, {"name": "system.T10", "use": "system", "leave": 3,
                          "from": "2026-12-01T11:34:58-08:00", "ends": AP.iso(end)})
    env = AP.Env(current, lambda _: 4, lambda _: reset)
    rl = AP.rule_of(p, "system", env)
    check(n + ": the Dec 1 3% order is in force inside reset day", rl["line"] == 3 and not rl["reset_day"], rl)
    env = AP.Env(end + 1, lambda _: 4, lambda _: reset)
    check(n + ": the default reset-day floor returns after expiry", AP.rule_of(p, "system", env)["line"] == 1)


def t_measures_count_erased_points_and_switches():
    n = "measures_count_erased_points_and_switches"
    r1, r2, r3 = NOW, NOW + AP.WEEK, NOW + 2 * AP.WEEK

    def row(a, t, used, rs):
        return {"account": a, "source": "MEASURED", "measured_at": AP.iso(t), "week_pct_used": used, "week_resets_at": AP.iso(rs)}
    rows = [row("lukas", r1 - 7200, 70, r1), row("lukas", r1 - 600, 80, r1 + 60), row("lukas", r1 + 600, 0, r2),
            row("system", r1 - 10 * 3600, 50, r1), row("system", r1 + 600, 1, r2),
            row("steven", r1 - 600, 30, r1), row("steven", r1 + 900, 2, r2),
            {**row("lukas", r1 - 300, 99, r1), "source": "ESTIMATE"}]
    sws = [{"ts": AP.iso(r1 - 5000), "from": "system", "to": "lukas"}, {"ts": AP.iso(r1 + 5000), "from": "lukas", "to": "steven"}]
    m = AP.measures(rows, sws, lambda a, t: {"lukas": 1, "system": 1, "steven": 52}[a])
    w = m[AP.week_of(r1)]
    check(n + ": 20% left at the reset, line 1 -> 19 points erased", w["erased"]["lukas"] == 19.0
          and w["left_at_reset"]["lukas"] == 20.0, w)
    check(n + ": 70% left on a 52 line -> 18 erased, not 70", w["erased"]["steven"] == 18.0, w)
    check(n + ": no reading inside 6 h before the reset is UNMEASURED, never 0",
          str(w["erased"]["system"]).startswith("UNMEASURED"), w)
    check(n + ": both switches of the week are counted", w["switches"] == 2, w)
    check(n + ": no reading at all is an empty answer, not zeros", AP.measures([], [], lambda a, t: 1) == {})
    log = [{"at": AP.iso(r1 - 5000), "do": "switch", "to": "lukas", "runs": 0}, {"at": AP.iso(r1 + 5000), "do": "switch",
           "to": "steven", "runs": 3}, {"at": AP.iso(r1 + 5300), "do": "normal", "runs": 4},
           {"at": AP.iso(r1 + 5600), "do": "switch", "to": "x", "runs": None}, {"at": AP.iso(r1), "do": "switch", "shadow": True, "runs": 9}]
    got = AP.runs_at_switches(log)
    check(n + ": the runs live at the plan's own switches are summed by week from its log; a shadow pass and an unread "
              "count are not counted as runs", got.get(AP.week_of(r1)) == {"switches": 3, "runs": 3, "unread": 1}, got)
    fresh(BASE, {**F("lukas", FAR), "series": rows, "switches": sws})
    (TMP / "plan" / "log.jsonl").write_text("\n".join(json.dumps(x) for x in log) + "\n")
    os.environ["RM_ACCOUNT_PLAN_NOW"] = repr(r1 + 6000)
    try:
        rc, text = acct("measures", frame={**F("lukas", FAR, now=r1 + 6000), "series": rows, "switches": sws})
    finally:
        os.environ["RM_ACCOUNT_PLAN_NOW"] = repr(NOW)
    check(n + ": the command prints them beside the switches", rc == 0 and "3 live runs at the plan's 3 switches" in text
          and "1 of them with the runs unread" in text, text)


# ------------------------------------------------------------------ the actuator, driven by tick
class Fake:
    """The machine: a switcher that records its calls, live runs, the order channel, and a clock that only sleep moves."""

    def __init__(self, live="system", runs=RUN):
        self.live, self.runs, self.sent, self.t = live, list(runs), [], NOW
        for k in list(ACT.read_markers()):
            (ACT.OUT / "markers" / f"{k}.json").unlink()
        ACT.OUT.mkdir(parents=True, exist_ok=True)
        for f in ("notice.json", "state.json", "log.jsonl", "HOLD"):
            (ACT.OUT / f).unlink(missing_ok=True)
        self.calls = TMP / "calls.txt"
        self.calls.write_text("")
        sw = TMP / "claude-account"
        sw.write_text("#!/bin/sh\necho \"$@\" >> %s\n[ \"$1\" = use ] && echo \"$2\" > %s\nif [ \"$1\" = \"--json\" ]; then "
                      "echo '{\"live\": \"'$(cat %s)'\", \"machine\": \"testbox\", \"armed\": true}'; fi\nexit 0\n"
                      % (self.calls, TMP / "live.txt", TMP / "live.txt"))
        sw.chmod(sw.stat().st_mode | stat.S_IEXEC)
        (TMP / "live.txt").write_text(live)
        self.restore = ACT.CA, ACT.clock, ACT.sleep
        ACT.CA, ACT.clock, ACT.sleep = str(sw), (lambda: self.t), self.sleep

    def close(self):
        ACT.CA, ACT.clock, ACT.sleep = self.restore

    def store_runs(self):
        return list(self.runs)

    def send(self, units, mode, text, deadline=None):
        self.sent.append({"units": units, "mode": mode, "text": text})
        return "ct_%d" % len(self.sent), None

    def withdraw(self, acts, why):
        return len(acts), None

    def saved(self, unit, since):
        return "ended by itself before the switch"

    def sleep(self, s):
        self.t += s

    def go(self, meter, **kw):
        seams = {"now": self.t, "meter_fn": meter if callable(meter) else (lambda: meter), "poll_fn": lambda: None,
                 "runs_fn": lambda: list(self.runs), "burn_fn": lambda *a: {"rate": 0.05, "stale": False, "age_s": 0},
                 "orders": self, "passes": 1, **kw}
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = AP.tick(seams=seams)
        return rc, buf.getvalue()

    def acts(self):
        return [ln.split()[0] for ln in self.calls.read_text().splitlines() if ln.split() and ln.split()[0] != "--json"]

    def notice(self):
        return json.loads((ACT.OUT / "notice.json").read_text())


def fake(live, runs=RUN):
    return Fake(live, runs)


def t_tick_drives_the_actuator():
    n = "tick_drives_the_actuator"
    rows = {"steven": R(90, 100), "system": R(1, 110), "lukas": R(60, 120)}
    fresh()
    m = fake("system", runs=[])
    try:
        m.go(rows)
        check(n + ": finished, no run live -> arm-free `use lukas` through the actuator", m.acts() == ["use"]
              and (TMP / "live.txt").read_text().strip() == "lukas", m.acts())
        mk = ACT.read_markers()
        check(n + ": the actuator wrote its act record", any(v.get("phase") == "done" and v.get("to") == "lukas"
                                                             for v in mk.values()), mk)
    finally:
        m.close()
    warned = {**rows, "system": R(2, 110)}
    m = fake("system", runs=RUN)
    try:
        m.go(warned)
        nt = m.notice()
        check(n + ": at the warning line with a run live: the actuator's warning, a notice that refuses nothing, no switch",
              m.acts() == [] and nt["state"] in ("none", "soft") and not nt["drain"] and nt["warning"] and m.sent
              and m.sent[0]["mode"] == "warn", (m.acts(), nt))
        m.runs = []
        m.t += 60
        m.go(warned)
        check(n + ": the run ended above the line -> no switch", m.acts() == [], m.acts())
        m.t += 60
        m.go(rows)
        check(n + ": at the line -> the switch goes", m.acts() == ["use"], m.acts())
    finally:
        m.close()
    polls = []
    m = fake("system", runs=RUN)
    try:
        for _ in range(4):
            m.go(warned, poll_fn=lambda: polls.append(m.t))
            m.t += 60
        check(n + ": while the account ends the live level is read again at each pass (poll_min), not each 6 min",
              len(polls) == 4, polls)
    finally:
        m.close()
    d = AP.decide(BASE, F("system", {**rows, "system": R(1, 110, age=1.0)}, runs=RUN), polled=False)
    check(n + ": at its line on a reading older than poll_min the pass reads the level again before it acts",
          d["do"] == "poll", d)
    two = {"steven": R(90, 100), "system": R(1, 110), "lukas": R(60, 120)}
    for old, want in (("steven", "lukas"), ("lukas", "steven")):
        d = AP.decide(plan([old, want, "system"], steven={"leave": 5, "when": None}),
                      F("system", {**two, old: R(80, 100, age=20.0)}, burn_h=None))
        check("%s: %s cannot be confirmed after a poll -> the confirmed %s, not a stop of the fleet" % (n, old, want),
              d["do"] == "switch" and d["to"] == want, d)
    d = AP.decide(BASE, F("steven", {"steven": R(90, 100), "system": R(80, 110, age=8.0), "lukas": R(3, 120)}))
    check(n + ": past its window with 90% left and the next account not confirmed: it waits, the fleet is not stopped",
          d["do"] == "normal" and "after a poll" in d["why"], d)
    m = fake("lukas", runs=RUN)
    try:
        m.go({"steven": R(90, 100), "system": R(80, 110), "lukas": R(40, 120)})
        check(n + ": unfinished -> no act, and a notice that refuses nothing", m.acts() == [] and m.notice()["state"] == "none",
              (m.acts(), m.notice()))
        log = [json.loads(x) for x in (TMP / "plan" / "log.jsonl").read_text().splitlines()]
        check(n + ": the pass is in the tool's log with its reason and the count of live runs",
              log and log[-1]["do"] == "normal" and log[-1]["runs"] == 1 and "it stays" in log[-1]["why"], log[-1:])
        check(n + ": the published decision is rewritten", json.loads((TMP / "plan" / "decision.json").read_text())["do"] == "normal")
    finally:
        m.close()


def near_world(m, left, read_at):
    """lukas live near its line (warning 2%, within fresh.near_pct), steven and system far; the meter on the fake clock:
    lukas's reading is as old as the fake clock says. -> (meter, level): level["left"], level["at"] are the reading."""
    lv = {"left": left, "at": read_at}

    def meter():
        return {"steven": R(90, 100), "system": R(80, 110), "lukas": R(lv["left"], 120, age=(m.t - lv["at"]) / 60.0)}
    return meter, lv


def published():
    return json.loads((TMP / "plan" / "decision.json").read_text())


def t_a_level_near_the_line_is_read_before_it_goes_old():
    """2026-11-29 12:10 AM PST: the pass saw system at 5% on a reading under max_age_min old and did not poll; the reading
    then went old before the next pass, `status` read SOFT, and his full reset (about 12:07) went unread by the pass."""
    n = "a_level_near_the_line_is_read_before_it_goes_old"
    fresh()
    m = fake("lukas", runs=RUN)
    polls = []
    try:
        meter, lv = near_world(m, 5, NOW - 270)         # 4.5 min old: fresh now, older than max_age_min at the next pass
        m.go(meter, poll_fn=lambda: (polls.append(m.t), lv.update(at=m.t)))
        check(n + ": a reading 4.5 min old near the line is read at this pass, not left to go old before the next",
              len(polls) == 1, polls)
        m.t += 290                                      # 10 s before the next pass: what status and the gate read
        d = AP.decide(BASE, F("lukas", meter(), runs=RUN, now=m.t), polled=True)
        check(n + ": between two passes the level stays confirmed (no SOFT for an old reading)", d["do"] == "normal", d)
    finally:
        m.close()
    fresh()
    m = fake("lukas", runs=RUN)
    polls = []
    try:
        meter, lv = near_world(m, 5, NOW - 300)         # the last pass polled 5 min ago; his reset came since
        ACT.save_state({"last_poll": ACT.iso(NOW - 300)})
        m.go(meter, poll_fn=lambda: (polls.append(m.t), lv.update(left=100, at=m.t)))
        d = published()
        check(n + ": a full reset since the last pass is read at the next pass", polls == [NOW] and d.get("pct_left") == 100,
              (polls, d.get("do"), d.get("pct_left")))
    finally:
        m.close()
    far = []
    m = fake("lukas", runs=RUN)
    try:
        fresh()
        meter = lambda: {"steven": R(90, 100), "system": R(80, 110), "lukas": R(40, 120, age=4.5)}  # noqa: E731
        m.go(meter, poll_fn=lambda: far.append(m.t))
        check(n + ": far from the line a reading of the same age is not read again", far == [], far)
    finally:
        m.close()


def t_a_soft_unread_level_is_polled_at_each_pass():
    """A pass whose poll gave no fresh reading leaves SOFT; the next pass, 5 min later, polls again and leaves SOFT when
    the meter answers. The SOFT reason says what the pass tries."""
    n = "a_soft_unread_level_is_polled_at_each_pass"
    fresh()
    m = fake("lukas", runs=RUN)
    polls, answers = [], {"on": False}
    try:
        meter, lv = near_world(m, 5, NOW - 420)         # 7 min old, within near_pct of the warning line

        def poll():
            polls.append(m.t)
            if answers["on"]:
                lv.update(at=m.t)
        m.go(meter, poll_fn=poll)
        d = published()
        check(n + ": the meter did not answer: SOFT, and the reason names the next try",
              d["do"] == "soft" and "polls again" in d["why"] and AP.pacific(NOW + 300) in d["why"], (polls, d))
        m.t += 300
        answers["on"] = True
        m.go(meter, poll_fn=poll)
        d = published()
        check(n + ": the next pass polls again and, with the meter answering, leaves SOFT",
              len(polls) == 2 and d["do"] == "normal", (polls, d.get("do"), d.get("why")))
    finally:
        m.close()
    f = F("lukas", {"steven": R(90, 100), "system": R(80, 110), "lukas": R(5, 120, age=8.0)}, runs=RUN,
          state={"last_poll": AP.iso(NOW - 60)})
    d = AP.decide(BASE, f)
    check(n + ": the status line of SOFT names the last poll and the next pass",
          d["do"] == "soft" and AP.pacific(NOW - 60) in d["why"] and AP.pacific(NOW + 300) in d["why"], d)


def t_the_account_burns_to_its_line():
    """RIMMANDRAKE_BURN_TO_LINE_WARNING_SWITCHED_AT_THREE (2026-11-24 4:56 PM PST: lukas switched away at 3%, line 1%)."""
    import detached_helper as DH
    n = "the_account_burns_to_its_line"
    rows = lambda left: {"steven": R(90, 100), "system": R(left, 110), "lukas": R(60, 120)}     # noqa: E731
    for burn in (None, 1.0, 4.0, 15.0):
        for left in (3, 2):
            d = AP.decide(BASE, F("system", rows(left), runs=[], burn_h=burn))
            check("%s: at %s%%, burn %s, no run live, lukas with headroom: no switch, starts allowed" % (n, left, burn),
                  d["do"] not in ("switch", "stop", "stopped") and not d.get("drain"), d)
    d = AP.decide(BASE, F("system", rows(1), runs=[], burn_h=4.0))
    check(n + ": at its 1% line: the switch", d["do"] == "switch" and d["to"] == "lukas", d)
    fresh()
    m = fake("system", runs=[])
    try:
        m.go(rows(3))
        p = str(ACT.OUT / "notice.json")
        check(n + ": at 3% with no run live the pass switches nothing", m.acts() == [], m.acts())
        check(n + ": and refuses no new start", DH.drain_refusal(m.t + 30, {}, None, path=p) is None, m.notice())
        m.runs = list(RUN)
        m.t += 60
        m.go(rows(2))
        check(n + ": a live run is warned, not told to end", [s["mode"] for s in m.sent] == ["warn"]
              and "keep working" in m.sent[0]["text"], m.sent)
        m.runs = []
        m.t += 60
        m.go(rows(1))
        check(n + ": at the 1% line the switch goes", m.acts() == ["use"], m.acts())
    finally:
        m.close()


def t_a_dry_pass_acts_on_nothing():
    n = "a_dry_pass_acts_on_nothing"
    fresh()
    m = fake("system", runs=[])
    try:
        rows = {"steven": R(90, 100), "system": R(1, 110), "lukas": R(60, 120)}
        seams = {"now": m.t, "meter_fn": lambda: rows, "poll_fn": lambda: None, "runs_fn": lambda: [],
                 "burn_fn": lambda *a: {"rate": 0.05, "stale": False, "age_s": 0}, "orders": m, "passes": 1}
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            AP.tick(dry=True, seams=seams)
        log = [json.loads(x) for x in (TMP / "plan" / "log.jsonl").read_text().splitlines()]
        check(n + ": a switch is due, and a dry pass calls no switcher verb", m.acts() == [] and log
              and log[-1]["do"] == "switch" and log[-1]["to"] == "lukas", (m.acts(), log[-1:]))
        check(n + ": no notice and no marker", not (ACT.OUT / "notice.json").exists() and not ACT.read_markers())
        check(n + ": nor Burn Mode nor a published decision", not (TMP / "plan" / "decision.json").exists()
              and not (TMP / "plan" / "burn_mode.json").exists())
    finally:
        m.close()


def t_a_hold_makes_the_pass_passive():
    n = "a_hold_makes_the_pass_passive"
    rows = {"steven": R(90, 100), "system": R(1, 110), "lukas": R(60, 120)}
    fresh()
    acct("hold", "--for", "1h", "--why", "t")
    m = fake("system", runs=[])
    try:
        rc, text = m.go(rows)
        check(n + ": a plan hold: no switcher call at all", m.calls.read_text() == "" and "PASSIVE" in text, (m.calls.read_text(), text))
        acct("release")
        (ACT.OUT / "HOLD").write_text("by hand")
        m.go(rows)
        check(n + ": a hand-made HOLD file is still obeyed", m.acts() == [], m.acts())
        (ACT.OUT / "HOLD").unlink()
        m.go(rows)
        check(n + ": with neither, the pass acts", m.acts() == ["use"], m.acts())
    finally:
        m.close()


def t_the_pass_reads_an_unknown_account_again():
    n = "the_pass_reads_an_unknown_account_again"
    import account_actuator as ACT
    fresh(plan(["lukas"]))
    m, asked = fake("lukas", runs=[]), []
    try:
        seams = {"now": m.t, "meter_fn": lambda: {"lukas": R(60, 120)}, "poll_fn": lambda: None, "runs_fn": lambda: [],
                 "burn_fn": lambda *a: {"rate": 0.05, "stale": False, "age_s": 0}, "orders": m, "passes": 1,
                 "unknown_fn": lambda: asked.append(1)}
        with contextlib.redirect_stdout(io.StringIO()):
            rc = AP.timer_pass(seams=seams)
        check(n + ": once a pass, after its own work", asked == [1] and rc == 0, (asked, rc))
        ran = []
        with patch.object(ACT, "run", lambda argv, **kw: ran.append(argv) or (1, "refused")), patch.object(ACT, "log", lambda r: None), contextlib.redirect_stdout(io.StringIO()):
            AP.read_unknown_again()
        check(n + ": by the read that starts no model call; a failed read does not fail the pass", ran and ran[0][-2:] == ["poll", "--unknown"], ran)
    finally:
        m.close()


def t_the_pass_always_has_rules():
    n = "the_pass_always_has_rules"
    rows = {"steven": R(90, 100), "system": R(80, 110), "lukas": R(40, 120)}

    def go(m):
        seams = {"now": m.t, "meter_fn": lambda: rows, "poll_fn": lambda: None, "runs_fn": lambda: [],
                 "burn_fn": lambda *a: {"rate": 0.05, "stale": False, "age_s": 0}, "orders": m, "passes": 1}
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = AP.timer_pass(seams=seams)
        return rc, buf.getvalue()
    fresh(NEW(plan(["lukas", "system", "steven"])))
    acct("line", "lukas", "30", "--why", "a revision that history accepts")
    m = fake("lukas", runs=[])
    try:
        go(m)
        check(n + ": the store plan decides: lukas above its line stays", m.acts() == [], m.acts())
        tamper_store("account_plan.steps", json.dumps([{"name": "bad", "use": "nobody", "leave": 5}]))
        rc, text = go(m)
        log = [json.loads(x) for x in (TMP / "plan" / "log.jsonl").read_text().splitlines()]
        fb = [r for r in log if r.get("do") == "fallback"]
        check(n + ": a store plan that is refused: the pass runs on the last revision that history accepted, and says so",
              m.acts() == [] and "FALLBACK" in text and fb and "refused" in fb[-1]["why"]
              and "last revision that history.jsonl accepted" in fb[-1]["why"] and log[-1].get("line") == 30,
              (m.acts(), text[-300:], log[-1:]))
        clear_store_plan()
        (TMP / "plan" / "history.jsonl").unlink()
        rc, text = go(m)
        log = [json.loads(x) for x in (TMP / "plan" / "log.jsonl").read_text().splitlines()]
        check(n + ": missing store plan and no history: the pass runs on the code safety brake floor (no new run starts)",
              "SAFETY BRAKE" in text and log[-1].get("safety_brake") is True and log[-1]["do"] == "soft"
              and log[-1].get("line") == AP.SAFETY_LAST_ACCOUNT_FLOOR_PCT, (m.acts(), text[-300:], log[-1:]))
    finally:
        m.close()
    fresh(dict(BASE, driver="old"))
    rc, text = acct("line", "lukas", "9", "--why", "t")
    check(n + ": the key of the retired engine switch is dropped at the next write",
          rc == 0 and "driver" not in on_disk() and not any("driver" in (h.get("after") or {}) for h in AP.history()),
          (on_disk().get("driver"), [h.get("rev") for h in AP.history() if "driver" in (h.get("after") or {})]))
    rc, text = acct("driver", "old")
    check(n + ": there is no engine switch", rc != 0, (rc, text))


def t_the_act_is_the_actuators():
    n = "the_act_is_the_actuators"
    for word in ("def drained", "def warn_step", "def emergency_step", "def send_orders", "def armed_call", "systemctl",
                 "os.kill", "SIGTERM", "def pause_s", "def write_notice"):
        check("%s: account_plan.py has no `%s`" % (n, word), word not in SRC)
    check(n + ": it calls the actuator's drain and pass", "ACT.drained(" in SRC and "ACT.check(" in SRC)
    check(n + ": no old engine is left", not (HERE / "switching_plan.py").exists()
          and not (HERE / "switching_plan.json").exists() and "switching_plan" not in SRC
          and "switching_plan" not in (HERE / "account_actuator.py").read_text().replace("rimmandrake/switching_plan", ""))


# ------------------------------------------------------------------ the census: each row is one command
def one(argv, p=None, frame=None):
    fresh(p, frame)
    rc, text = acct(*argv)
    return rc, text, on_disk()


def t_census_lent_account_window_and_leave_line():
    n = "census_lent_account_window_and_leave_line"
    rc, text, p = one(["step", "set", "steven", "leave=50", "when=hours_since_reset <= 24", "--owner-said",
                       "Dispatcher can use Steve up to 50% after a fresh reset only"])
    inside = F("lukas", {"steven": R(90, 150), "system": R(80, 110), "lukas": R(1, 120)}, burn_h=None)
    outside = F("lukas", {"steven": R(90, 100), "system": R(80, 110), "lukas": R(1, 120)}, burn_h=None)
    mid = F("lukas", {"steven": R(90, 138), "system": R(80, 110), "lukas": R(1, 120)}, burn_h=None)
    check(n + ": 30 h after his reset is outside the new 24 h window", rule(p, "steven", mid) is None, rule(p, "steven", mid))
    check(n, rc == 0 and rule(p, "steven", inside)["line"] == 50 and rule(p, "steven", outside) is None
          and AP.decide(p, inside)["to"] == "steven" and AP.decide(p, outside)["to"] == "system", text)


def t_census_fixed_priority_order():
    n = "census_fixed_priority_order"
    rows = {"steven": R(90, 150), "system": R(80, 110), "lukas": R(1, 120)}
    rc, text, p = one(["order", "system", "steven", "lukas", "--why", "t"], plan(steven={"when": None}), F("lukas", rows, burn_h=None))
    check(n, rc == 0 and [s["use"] for s in p["steps"]][:3] == ["system", "steven", "lukas"]
          and AP.decide(p, F("lukas", rows, burn_h=None))["to"] == "system", text)


def t_census_set_floor_and_leave_line():
    n = "census_set_floor_and_leave_line"
    rc, text, p = one(["set", "numbers.last_account_floor_pct=3", "steps.steven.leave=45", "--by-card", "Floor -> 3; Steven -> 45"])
    check(n, rc == 0 and p["numbers"]["last_account_floor_pct"] == 3 and p["steps"][AP.find_step(p, "steven")]["leave"] == 45
          and AP.history()[-1]["by_card"], text)


def t_census_hold_with_why_and_end():
    n = "census_hold_with_why_and_end"
    rc, text, p = one(["hold", "--for", "2h", "--owner-said", "STOP KILLING THESE WINDOWS NOW"])
    h = p["holds"][0]
    check(n, rc == 0 and h["why"] == "STOP KILLING THESE WINDOWS NOW" and AP.stamp(h["ends"]) - AP.stamp(h["at"]) == 7200
          and AP.history()[-1]["by"], (text, h))


def t_census_one_week_allowance_ends_at_reset():
    n = "census_one_week_allowance_ends_at_reset"
    f = F("lukas", {"steven": R(60, 30), "system": R(80, 110), "lukas": R(1, 120)}, burn_h=None)
    rc, text, p = one(["line", "steven", "20", "--until-reset", "--owner-said", "He has authorized using another 20%"], frame=f)
    at = AP.stamp(p["steps"][0]["from"])
    live = F("lukas", {"steven": R(60, 30, now=at), "system": R(80, 110), "lukas": R(1, 120)}, burn_h=None, now=at + 60)
    after = F("lukas", {"steven": R(100, 30 + 168 - 1, now=at), "system": R(80, 110), "lukas": R(1, 120)}, burn_h=None,
              now=at + 31 * 3600)
    check(n + ": this week the line is 20", rc == 0 and rule(p, "steven", live)["line"] == 20, (text, rule(p, "steven", live)))
    check(n + ": after his reset the 52 line and the window stand again, with no command",
          rule(p, "steven", after)["line"] == 52, rule(p, "steven", after))


def t_census_leave_line_relative_to_entry_level():
    n = "census_leave_line_relative_to_entry_level"
    f = F("steven", {"steven": R(70, 30), "system": R(80, 110), "lukas": R(1, 120)}, entry={"steven": 88.0})
    rc, text, p = one(["line", "steven", "entry-50", "--until-reset", "--owner-said", "use up to 50% lower than where it is now"], frame=f)
    at = AP.stamp(p["steps"][0]["from"])
    f = {**f, "now": at + 60, "rows": {**f["rows"], "steven": R(70, 30, now=at)}}
    check(n + ": 50 points under the level at switch-in (88) is 38", rc == 0 and rule(p, "steven", f)["line"] == 38, rule(p, "steven", f))
    check(n + ": an unknown level at switch-in gives no permission: the standing line", rule(p, "steven", {**f, "entry": {}}) is None
          or rule(p, "steven", {**f, "entry": {}})["line"] == 52)


def t_census_pin_account_now_plan_does_not_fight():
    n = "census_pin_account_now_plan_does_not_fight"
    rc, text, p = one(["pin", "--owner-said", "you know you're on Lukas account now, right? And that's how it should be."],
                      OPEN, rescue_frame())
    at = AP.stamp(p["pins"][0]["at"])
    d = AP.decide(p, rescue_frame(now=at + 60))
    check(n, rc == 0 and p["pins"][0]["account"] == "lukas" and d["do"] == "normal" and "pinned" in d["why"], (text, d))


def t_census_temporary_order_and_line_until_reset():
    n = "census_temporary_order_and_line_until_reset"
    f = F("system", {"steven": R(52, 30), "system": R(1, 110), "lukas": R(60, 120)}, burn_h=None)
    rc, text, p = one(["order", "system", "steven", "lukas", "--until-reset", "steven", "--line", "steven=35",
                       "--owner-said", "Use this account, then switch to Steve"], frame=f)
    at = AP.stamp(p["steps"][0]["from"])
    f = F("system", {"steven": R(52, 30, now=at), "system": R(1, 110, now=at), "lukas": R(60, 120, now=at)}, burn_h=None, now=at + 60)
    d = AP.decide(p, f)
    check(n + ": Steve is next, down to 35, outside his window", rc == 0 and d["to"] == "steven" and rule(p, "steven", f)["line"] == 35, (text, d))
    later = F("system", {"steven": R(100, 30 + 167, now=at), "system": R(1, 110, now=at), "lukas": R(60, 120, now=at)},
              burn_h=None, now=at + 31 * 3600)
    check(n + ": after his reset the standing order and line are back", rule(p, "steven", later)["line"] == 52
          and AP.order_now(p, {a: rule(p, a, later) for a in ("steven", "system", "lukas")})[0] == "steven", rule(p, "steven", later))


def t_census_line_by_time_of_day():
    n = "census_line_by_time_of_day"
    rc, text, p = one(["step", "add", "steven-overnight", "--use", "steven", "--leave", "25", "--when",
                       "clock >= 22:00 or clock < 06:00", "--until-reset", "--owner-said", "Steven keeps 25% overnight"],
                      plan(steven={"when": None, "leave": 5}))
    night, day = AP.stamp("2026-11-24T23:30:00-08:00"), AP.stamp("2026-11-25T10:00:00-08:00")

    def at_(t):
        return rule(p, "steven", F("lukas", {"steven": R(60, 60), "system": R(80, 110), "lukas": R(40, 120)}, now=t))
    check(n + ": at 11:30 PM Pacific the line is 25", rc == 0 and at_(night)["line"] == 25, (text, at_(night)))
    check(n + ": at 10 AM Pacific it is 5", at_(day)["line"] == 5, at_(day))


def t_census_switch_now_when_no_run_is_live():
    n = "census_switch_now_when_no_run_is_live"
    rows = {"steven": R(55, 150), "system": R(80, 110), "lukas": R(40, 120)}
    rc, text, p = one(["switch", "system", "--owner-said", "please switch to the.mandrake.system. Don't lose work. When you can"],
                      plan(steven={"when": None}), F("steven", rows, runs=RUN))
    at = AP.stamp(p["requests"][0]["at"])
    busy, idle = AP.decide(p, F("steven", rows, runs=RUN, now=at + 60)), AP.decide(p, F("steven", rows, now=at + 60))
    check(n + ": with runs live it waits and refuses nothing; with none it goes", rc == 0 and busy["do"] == "normal"
          and idle["do"] == "switch" and idle["to"] == "system", (text, busy, idle))
    check(n + ": no leave line was moved to force it", p["steps"] == plan(steven={"when": None})["steps"])


def t_census_use_until_pct_then_next():
    n = "census_use_until_pct_then_next"
    rc, text, p = one(["line", "system", "4", "--owner-said", "Switch to Lukas when you get to 4% on the.mandrake.system account."])
    rows = {"steven": R(90, 100), "system": R(6, 110), "lukas": R(60, 120)}
    a = AP.decide(p, F("system", rows, burn_h=None))
    b = AP.decide(p, F("system", {**rows, "system": R(4, 110)}, burn_h=None))
    check(n, rc == 0 and a["do"] == "normal" and b["do"] == "switch" and b["to"] == "lukas", (text, a, b))


def t_census_reorder_and_lower_line_until_reset():
    n = "census_reorder_and_lower_line_until_reset"
    rc, text, p = one(["order", "system", "steven", "lukas", "--until-reset", "steven", "--line", "steven=3", "--line", "system=3",
                       "--owner-said", "we do NOT switch to lukas.mandrake next, we switch back to Steven"])
    names = [s["name"] for s in p["steps"]][:3]
    at = AP.stamp(p["steps"][0]["from"])
    f = F("system", {"steven": R(97, 100, now=at), "system": R(3, 110, now=at), "lukas": R(60, 120, now=at)}, burn_h=None, now=at + 60)
    d = AP.decide(p, f)
    check(n + ": one command makes the order and both lines, together", rc == 0 and len(names) == 3
          and rule(p, "steven", f)["line"] == 3 and rule(p, "system", f)["line"] == 3 and d["to"] == "steven", (text, d))
    check(n + ": one history line, one undo", len(AP.history()) == 2 and "undo: ./acct undo" in text)


def t_census_no_rule_lives_in_prose():
    n = "census_no_rule_lives_in_prose"
    fresh()
    rc, text = acct("plan")
    check(n + ": the plan prints the evening share as a number (0: run to the line)", rc == 0 and '"evening_share_pct": 0' in text, text[-600:])
    rc, _t, p = one(["set", "numbers.evening_share_pct=10", "--by-card", "Keep a share for his evenings? -> 10"])
    check(n + ": and one command changes what the decision does with it",
          rule(p, "lukas", F("lukas", FAR))["line"] == 11 and rule(p, "codex", F("lukas", FAR))["line"] == 25)


def t_census_set_warn_and_emergency_numbers():
    n = "census_set_warn_and_emergency_numbers"
    rc, text, p = one(["set", "numbers.account_end.warn_pct=4", "numbers.account_end.warn_fast_pct=5", "numbers.account_end.pause_max_s=120",
                       "--owner-said", "At 4% no new work is started"])
    d = AP.decide(p, F("lukas", {**FAR, "lukas": R(4, 120)}, runs=RUN))
    check(n, rc == 0 and d["warn_line"] == 4 and d.get("warning") and AP.legacy_view(p, F("lukas", FAR))["account_end"]["pause_max_s"] == 120, (text, d))


def t_census_refill_is_seen_from_the_meter_no_marker():
    n = "census_refill_is_seen_from_the_meter_no_marker"
    marker = {"use_steven_to_system_20261125": {"phase": "done", "under": True, "from": "steven", "to": "system",
                                                "at": "2026-11-21T17:45:00-08:00", "line": 5}}
    d = AP.decide(OPEN, F("lukas", {"steven": R(97, 24), "system": R(3, 22), "lukas": R(1, 25)}, markers=marker))
    check(n + ": 97% left and the 11-21 marker present: Steve's account is the target, with no command",
          d["do"] == "switch" and d["to"] == "steven", d)


def t_census_codex_leave_line_in_the_same_plan():
    n = "census_codex_leave_line_in_the_same_plan"
    f = F("lukas", FAR, codex=CX(28, 100))
    rc, text, p = one(["line", "codex", "30", "--owner-said", "preserve 30% for personal use"], frame=f)
    rc1, t1 = acct("can-use", "codex")
    acct("line", "codex", "25")
    rc2, t2 = acct("can-use", "codex")
    check(n + ": the line is a step of the same file, and can-use answers from it", rc == 0 and rc1 == AP.NO and rc2 == 0, (t1, t2))
    rc3, t3 = acct("status")
    check(n + ": codex is in the same status", "codex" in t3 and "28% left" in t3 and "line 25%" in t3, t3)


def t_status_shows_pool_pace_not_sets_it():
    n = "status_shows_pool_pace_not_sets_it"
    fresh(BASE, F("lukas", {**FAR, "lukas": R(60, 10)}, burn_h=1.0))
    rc, text = acct("status")
    check(n + ": status shows the measured burn and the target", "points an hour" in text and "BURN MODE lukas: ON" in text, text)
    check(n + ": the code names no allocator write", "slot_allocator" not in SRC)


# ------------------------------------------------------------------ the faults of 2026-11-24
def t_fault_stale_marker_kept_a_refilled_account_out():
    marker = {"use_steven_to_system_20261125": {"phase": "done", "under": True, "from": "steven", "to": "system",
                                                "at": "2026-11-21T17:45:00-08:00", "line": 5}}
    d = AP.decide(OPEN, F("lukas", {"steven": R(97, 24), "system": R(3, 22), "lukas": R(1, 25)}, markers=marker))
    check("fault_stale_marker_kept_a_refilled_account_out: the 11-21 marker and 97% left: Steve's account is next",
          d["do"] == "switch" and d["to"] == "steven", d)


def t_fault_forecast_disagreed_with_the_pick():
    n = "fault_forecast_disagreed_with_the_pick"
    marker = {"use_steven_to_system_20261125": {"phase": "done", "under": True, "from": "steven", "to": "system",
                                                "at": "2026-11-21T17:45:00-08:00", "line": 5}}
    f = F("lukas", {"steven": R(97, 24), "system": R(3, 22), "lukas": R(1, 25)}, markers=marker)
    d, w = AP.decide(OPEN, f), AP.week_ahead(OPEN, f)
    first = next(e["to"] for e in w["events"] if e["kind"] == "switch")
    check(n, d["to"] == first == "steven", (d["to"], first))


def t_fault_preference_switch_drained_at_eighteen_percent():
    n = "fault_preference_switch_drained_at_eighteen_percent"
    rows = {"steven": R(97, 24), "system": R(3, 22), "lukas": R(18, 25)}
    p = plan(["steven", "system", "lukas"], steven={"leave": 5, "when": None})
    d = AP.decide(p, F("lukas", rows, runs=RUN * 5))
    check(n + ": lukas at 18%, steven first in the order at 97%, runs live: it stays, with no switch pending",
          d["do"] == "normal" and d["to"] is None and not d.get("pending"), d)
    fresh(p)
    m = fake("lukas", runs=RUN * 5)
    try:
        m.go(rows)
        log = [json.loads(x) for x in (ACT.OUT / "log.jsonl").read_text().splitlines()]
        check(n + ": the pass writes a notice that refuses no start, drains nothing and calls no switcher verb",
              m.acts() == [] and m.notice()["state"] == "none" and not any(r.get("do") == "drain" for r in log), (m.acts(), m.notice()))
    finally:
        m.close()


def t_fault_plan_change_needed_edit_publish_pull():
    n = "fault_plan_change_needed_edit_publish_pull"
    rows = {"steven": R(90, 150), "system": R(80, 110), "lukas": R(1, 120)}
    fresh(plan(steven={"when": None}), F("lukas", rows, burn_h=None))
    t0 = time.time()
    rc, text = acct("order", "system", "lukas", "steven", "--owner-said", "use up Lukas first", cwd=str(TMP))
    dt = time.time() - t0
    rc2, nxt = acct("next", cwd="/")
    check(n + ": one command from one folder, and a process in another follows it (%.2f s)" % dt,
          rc == 0 and rc2 == 0 and "Next: system" in nxt and dt < 3, (text, nxt))
    kept, kept_db, kept_unseeded, under = (
        os.environ.pop("RM_ACCOUNT_PLAN_DIR"), os.environ.pop("RM_CONTROL_DB"),
        os.environ.get("RM_CONTROL_UNSEEDED"), os.environ.pop("RM_UNDER_SELFTEST"))
    try:
        home = AP.plan_dir()
        os.environ["RM_UNDER_SELFTEST"] = under
        os.environ["RM_CONTROL_UNSEEDED"] = "1"
        check(n + ": a test child that names no folder reads no plan and can write none (%s)" % AP.plan_dir(),
              not AP.plan_dir().exists() and AP.load_plan()[0] is None and "nonexistent" in str(AP.plan_dir()))
    finally:
        os.environ["RM_ACCOUNT_PLAN_DIR"], os.environ["RM_CONTROL_DB"], os.environ["RM_UNDER_SELFTEST"] = kept, kept_db, under
        if kept_unseeded is None:
            os.environ.pop("RM_CONTROL_UNSEEDED", None)
        else:
            os.environ["RM_CONTROL_UNSEEDED"] = kept_unseeded
    check(n + ": the plan file's home is outside every clone (%s)" % home,
          home == Path.home() / ".local/state/rimmandrake/account_plan" and HERE.parents[2] not in home.parents, home)


def t_fault_hand_hold_six_seconds_before_a_pass():
    n = "fault_hand_hold_six_seconds_before_a_pass"
    rows = {"steven": R(90, 100), "system": R(1, 110), "lukas": R(60, 120)}
    fresh(BASE, F("system", rows))
    t0 = time.time()
    rc, text = acct("whatif", "--", "hold", "--for", "1h", cwd="/tmp")
    dt = time.time() - t0
    check(n + ": the what-if of a hold answers in under a second (%.2f s) and shows the pass going passive" % dt,
          rc == 0 and dt < 1.5 and "PASSIVE" in text.split("then:")[1], text)
    m = fake("system", runs=[])
    calls = {"n": 0}

    def meter():
        calls["n"] += 1
        if calls["n"] == 3:      # the pass has decided the switch; the hold lands before the switcher is called
            AP.commit(lambda p: {**p, "holds": [{"id": "H", "at": AP.iso(NOW - 5), "ends": AP.iso(NOW + 3600), "why": "t"}]},
                      {"why": "t"})
        return rows
    try:
        m.go(meter)
        check(n + ": a hold written while the pass runs is seen before the pass acts", "use" not in m.acts() and calls["n"] >= 3,
              (m.acts(), calls))
    finally:
        m.close()


def t_fault_stop_and_undo_crossed():
    n = "fault_stop_and_undo_crossed"
    rows = {"steven": R(90, 150), "system": R(80, 160), "lukas": R(60, 150)}
    fresh(OPEN, F("lukas", rows))
    rc, text = acct("switch", "system", "--why", "t")
    rev = on_disk()["rev"]
    rc2, text2 = acct("undo", str(rev))
    p = on_disk()
    d = AP.decide(p, F("lukas", rows, now=NOW + 60))
    hist = AP.history()
    check(n + ": the request and its undo leave one plan with no request, and one history line each",
          rc == 0 and rc2 == 0 and p["requests"] == [] and len(hist) == 3 and hist[-1]["undoes"] == rev, (text, text2))
    check(n + ": no act follows the withdrawn request", d["do"] == "normal" and not d.get("pending"), d)


def t_fault_met_request_never_refires():
    """RIMMANDRAKE_CLOSE_SWITCH_REQUEST_ONCE_MET_OLD_ONE_REFIRED (2026-12-02 12:11:08 PM PST): a switch request to A
    while A is already live (no switch logged) must be closed and superseded by a newer request to B, so moving to B
    never refires the old request to A."""
    n = "fault_met_request_never_refires"
    t0, t1 = NOW, NOW + 600
    rows = {"steven": R(90, 150, now=t0), "system": R(80, 160, now=t0), "lukas": R(60, 150, now=t0)}
    # 1. Raw plan with old request to A (already live, no switch logged) + newer request to B (including 1h --now expiry)
    p = copy.deepcopy(OPEN)
    p["requests"] = [
        {"to": "steven", "at": AP.iso(t0), "ends": AP.iso(t0 + 24 * 3600), "now": False, "why": "old"},
        {"to": "system", "at": AP.iso(t1), "ends": AP.iso(t1 + 3600), "now": True, "why": "new"},
    ]
    d1 = AP.decide(p, F("steven", rows, now=t1 + 60, switches=[]))
    check(n + ": pass 1 switches to B (system)", d1["do"] == "switch" and d1["to"] == "system", d1)
    log_ab = [{"op": "use", "changed": True, "from": "steven", "to": "system", "ts": AP.iso(t1 + 60)}]
    d2 = AP.decide(p, F("system", rows, now=t1 + 360, switches=log_ab))
    check(n + ": pass 2 on B does not switch back to A", d2["do"] == "normal" and not d2.get("pending"), d2)
    d3 = AP.decide(p, F("system", rows, now=t1 + 2 * 3600, switches=[]))
    check(n + ": after B's 1h request expires, A's older 24h request still never refires",
          d3["do"] == "normal" and not d3.get("pending"), d3)
    # 2. CLI `./acct switch B` ends any older standing request in the plan
    fresh(OPEN, F("steven", rows, now=t0))
    os.environ["RM_ACCOUNT_PLAN_NOW"] = repr(t0)
    try:
        acct("switch", "steven", "--why", "old")
        os.environ["RM_ACCOUNT_PLAN_NOW"] = repr(t1)
        acct("switch", "system", "--why", "new")
    finally:
        os.environ["RM_ACCOUNT_PLAN_NOW"] = repr(NOW)
    p2 = on_disk()
    check(n + ": a newer CLI switch request ends each older active request",
          p2["requests"][0]["ends"] == AP.iso(t1) and [q["to"] for q in AP.active(p2["requests"], t1)] == ["system"],
          p2["requests"])
    d4 = AP.decide(p2, F("system", rows, now=t1 + 360, switches=[]))
    check(n + ": after CLI superseding switch, pass 2 on B stays normal", d4["do"] == "normal" and not d4.get("pending"), d4)
    # 3. Single request met because A is already live (no second request): closed on pass AND by switch-from log
    p_one = copy.deepcopy(OPEN)
    p_one["requests"] = [{"to": "steven", "at": AP.iso(t0), "ends": AP.iso(t0 + 24 * 3600), "now": False, "why": "already live"}]
    d5 = AP.decide(p_one, F("system", rows, now=t1 + 360, switches=log_ab, hand=True))
    check(n + ": single met request does not refire after switching away from A in the log",
          d5["do"] == "normal" and not d5.get("pending"), d5)
    fresh(p_one, F("steven", rows, now=t0))
    m = fake("steven", runs=[])
    try:
        m.t = t0 + 60
        m.go(rows)
        st = ACT.load_state()
        check(n + ": pass seeing A already live records the met request closed",
              m.acts() == [] and bool(st.get("closed_requests")), (m.acts(), st))
        (TMP / "live.txt").write_text("system")
        m.t = t0 + 360
        m.go(rows)
        check(n + ": after moving away with no switch log entry, the closed met request never refires",
              m.acts() == [], m.acts())
    finally:
        m.close()


# ------------------------------------------------------------------ the gate, the machines, the readers' door
def NT(state="soft", age_s=60, **kw):
    n = {"state": state, "since": AP.iso(NOW - 600), "at": AP.iso(NOW - age_s), "account": "lukas", "why": "planted",
         "drain": False, "account_end": False, "warning": None, "message": "planted"}
    n.update(kw)
    return n


def NEW(p=None):
    return copy.deepcopy(p or OPEN)


LVL = {"steven": R(90, 100), "system": R(80, 110), "lukas": R(18, 120)}


def t_a_carried_run_goes_until_the_line():
    n = "a_carried_run_goes_until_the_line"
    p = NEW()
    f = F("lukas", LVL, notice=NT("soft", drain=True))
    check(n + ": a drain above the line refuses a new run", AP.can_use(p, f, "lukas")[0] == AP.NO)
    check(n + ": and lets a carried run go (it is a live run finishing)", AP.can_use(p, f, "lukas", carried=True)[0] == AP.OK)
    f = F("lukas", LVL, notice=NT("soft", drain=True, account_end=True))
    check(n + ": at the line (account_end) a carried run is refused too", AP.can_use(p, f, "lukas", carried=True)[0] == AP.NO)
    f = F("lukas", LVL, notice=NT("stop"))
    check(n + ": a stop refuses a carried run", AP.can_use(p, f, "lukas", carried=True)[0] == AP.NO)
    pub = {"at": AP.iso(NOW - 60), "shadow": False, "rev": p.get("rev"), "account": "lukas", "do": "soft", "why": "w"}
    check(n + ": a published drain that is no account end lets a carried run go",
          AP.can_use(p, F("lukas", LVL, published=pub), "lukas", carried=True)[0] == AP.OK)
    check(n + ": a published account end does not",
          AP.can_use(p, F("lukas", LVL, published={**pub, "account_end": True}), "lukas", carried=True)[0] == AP.NO)
    check(n + ": a published stop does not",
          AP.can_use(p, F("lukas", LVL, published={**pub, "do": "stop"}), "lukas", carried=True)[0] == AP.NO)
    line = {**LVL, "lukas": R(1, 120)}
    d = AP.decide(p, F("lukas", line))
    rc, text = AP.can_use(p, F("lukas", line), "lukas", carried=True)
    check(n + ": at its line with no run live the decision is a switch (no account_end on it), and a carried run is "
          "still refused (decided now)", d["do"] == "switch" and d.get("under") and rc == AP.NO, (d.get("do"), rc, text))
    rc, text = AP.can_use(p, F("lukas", line, published={**pub, "do": "switch", "under": True, "pct_left": 1,
                                                         "line": 1}), "lukas", carried=True)
    check(n + ": and so is one under a published switch at the line", rc == AP.NO, (rc, text))


def t_each_machine_on_the_account_gets_its_decision():
    n = "each_machine_on_the_account_gets_its_decision"
    p = NEW()
    f = F("lukas", {"steven": R(60, 20), "system": R(80, 110), "lukas": R(18, 120)})
    nt = AP.machine_notice(p, f, "steven", NOW, "box2")
    check(n + ": a machine on another account, above its line: nothing is refused there",
          nt["state"] == "none" and nt["account"] == "steven" and not nt["drain"] and nt["machine"] == "box2", nt)
    f = F("lukas", {"steven": R(5, 20), "system": R(80, 110), "lukas": R(18, 120)})
    nt = AP.machine_notice(p, f, "steven", NOW, "box2")
    check(n + ": the same machine with its account at its 5% line: no new run, save and publish (account_end)",
          nt["state"] == "soft" and nt["drain"] and nt["account_end"] and nt["line"] == 5, nt)
    check(n + ": and the notice it gets refuses a new run and a carried one", AP.notice_refusal(nt, NOW)
          and AP.notice_refusal(nt, NOW, carried=True), nt)
    f = F("steven", {"steven": R(60, 20), "system": R(80, 110), "lukas": R(2, 120)})
    d = AP.decide(p, {**f, "live": "lukas"})
    nt = AP.machine_notice(p, f, "lukas", NOW, "box2")
    check(n + ": inside the warning zone it carries the warning for a run that starts, and refuses nothing",
          d.get("warning") and nt["state"] == "none" and "ACCOUNT WARNING" in str(nt["warning"]) and not nt["drain"], (d, nt))
    f = F("steven", {"steven": R(5, 20), "system": R(80, 110), "lukas": R(18, 120)}, runs=[])
    d = AP.decide(p, f)
    nt = AP.machine_notice(p, f, "steven", NOW, "box2")
    check(n + ": from one reading: this machine switches (no run live here), the other machine on the account drains",
          d["do"] == "switch" and nt["state"] == "soft" and nt["account_end"], (d["do"], nt))
    nt = AP.machine_notice(p, f, None, NOW, "box2", why_unread="ssh: timed out")
    check(n + ": a machine whose account could not be read gets COULD NOT LOOK and no new run",
          nt["could_not_look"] and "COULD NOT LOOK" in AP.notice_refusal(nt, NOW) and "timed out" in nt["message"], nt)
    f = F("lukas", {"steven": R(None, 20, src="UNMEASURED"), "system": R(80, 110), "lukas": R(18, 120)})
    nt = AP.machine_notice(p, f, "steven", NOW, "box2")
    check(n + ": a machine on an account whose level is unread: no new run there (unknown never gives permission)",
          nt["state"] == "soft" and nt["drain"], nt)
    held = copy.deepcopy(p)
    held["holds"] = [{"id": "H1", "at": AP.iso(NOW - 60), "ends": AP.iso(NOW + 3600), "why": "t"}]
    nt = AP.machine_notice(held, f, "steven", NOW, "box2")
    check(n + ": under a hold the plan acts on nothing and refuses nothing, on each machine", nt["state"] == "none", nt)
    # the timed pass sends it
    sent, asked, kicked = [], [], []
    ms = {"account_of": lambda alias: (asked.append(alias) or ("steven", None)),
          "send": lambda alias, nt: (sent.append((alias, nt)) or (True, "")),
          "kick": lambda alias: (kicked.append(alias) or (True, "left_open: none waits"))}
    pm = NEW()
    pm["machines"] = {"box2": {"ssh": "box2-wsl"}}
    fresh(pm)
    m = fake("lukas", runs=RUN)
    try:
        m.go({"steven": R(5, 20), "system": R(80, 110), "lukas": R(18, 120)}, machines=ms)
        check(n + ": the timed pass asks the machine for its account and sends it the notice", asked == ["box2-wsl"]
              and len(sent) == 1 and sent[0][0] == "box2-wsl" and sent[0][1]["account_end"], (asked, sent))
        check(n + ": this machine, on another account, is left as it is", m.acts() == [], m.acts())
        check(n + ": the pass's log names what each machine got", (AP.own_log()[-1].get("machines") or {}).get(
            "box2", {}).get("ok") is True, AP.own_log()[-1])
        rc, text = acct("status", frame=F("lukas", LVL, now=m.t + 60))
        check(n + ": status has a line for the machine", "MACHINE box2: on steven" in text, text)
        sent.clear()
        acct("hold", "--for", "1h", "--why", "t")
        m.go({"steven": R(5, 20), "system": R(80, 110), "lukas": R(18, 120)}, machines=ms)
        check(n + ": under a hold the machine is told that nothing is refused", len(sent) == 1 and sent[0][1]["state"] == "none", sent)
        check(n + ": a hold starts no waiting continuation there (no kick)", kicked == [], kicked)
    finally:
        m.close()


def t_a_machine_at_its_end_is_switched_when_its_runs_end():
    """RIMMANDRAKE_AUTOMATE_STEVEDESKTOP_ACCOUNT_SWITCH_PLAN_SAYS_NEVER: SteveDesktop's switch was by hand, so at its
    line it started nothing until someone typed a command."""
    n = "a_machine_at_its_end_is_switched_when_its_runs_end"
    pm = NEW()
    pm["machines"] = {"box2": {"ssh": "box2-wsl"}}
    end = {"steven": R(5, 20), "system": R(80, 110), "lukas": R(18, 120)}
    calls = []

    def sw(alias, name, acct):
        calls.append((alias, name, acct))
        return True, "switched"
    fresh(pm)
    out = AP.push_machines(pm, F("lukas", end), NOW, account_of=lambda a: ("steven", None), send=lambda a, nt: (True, ""),
                           runs_of=lambda a: (1, None), switch=sw)
    check(n + ": a machine at its end with one live run is not switched; the pass says it waits",
          calls == [] and "waits" in (out["box2"].get("switch") or ""), (calls, out))
    out = AP.push_machines(pm, F("lukas", end), NOW + 60, account_of=lambda a: ("steven", None),
                           send=lambda a, nt: (True, ""), runs_of=lambda a: (0, None), switch=sw)
    check(n + ": with no live run it is switched once, to the plan's next account",
          len(calls) == 1 and calls[0][:2] == ("box2-wsl", "box2") and calls[0][2] not in (None, "steven"), (calls, out))
    AP.push_machines(pm, F("lukas", end), NOW + 120, account_of=lambda a: ("steven", None),
                     send=lambda a, nt: (True, ""), runs_of=lambda a: (0, None), switch=sw)
    check(n + ": the same switch is not asked again on the next pass", len(calls) == 1, calls)
    fresh(pm)
    AP.push_machines(pm, F("lukas", end), NOW, account_of=lambda a: ("steven", None), send=lambda a, nt: (True, ""),
                     runs_of=lambda a: (None, "ssh: no route"), switch=sw)
    check(n + ": runs that cannot be read switch nothing", len(calls) == 1, calls)
    AP.push_machines(pm, F("lukas", LVL), NOW, account_of=lambda a: ("steven", None), send=lambda a, nt: (True, ""),
                     runs_of=lambda a: (0, None), switch=sw)
    check(n + ": a machine above its line is not switched", len(calls) == 1, calls)
    AP.push_machines(pm, F("lukas", end), NOW + 600, account_of=lambda a: ("steven", None),
                     send=lambda a, nt: (True, ""))
    check(n + ": a pass with test seams for the notice and none for the runs switches nothing", len(calls) == 1, calls)
    # 2026-11-25 fresh read: steven past his 48 h window at 70%, above his 52% line. No step uses him now, so his
    # decision is to leave him when the runs end; the machine was told "then it switches", refused every new run, and
    # was never switched (it waited for a reset days away).
    pw = copy.deepcopy(BASE)
    pw.update(machines={"box2": {"ssh": "box2-wsl"}})
    past = {"steven": R(70, 100), "system": R(80, 110), "lukas": R(60, 120)}
    calls.clear()
    fresh(pw)
    out = AP.push_machines(pw, F("lukas", past), NOW, account_of=lambda a: ("steven", None),
                           send=lambda a, nt: (True, ""), runs_of=lambda a: (1, None), switch=sw)
    check(n + ": a machine on an account that no step uses now, with a live run: not switched, the pass says it waits",
          calls == [] and "waits" in (out["box2"].get("switch") or ""), (calls, out))
    out = AP.push_machines(pw, F("lukas", past), NOW + 60, account_of=lambda a: ("steven", None),
                           send=lambda a, nt: (True, ""), runs_of=lambda a: (0, None), switch=sw)
    check(n + ": the same machine with no live run is switched to the plan's next account, as its notice says",
          len(calls) == 1 and calls[0][2] not in (None, "steven"), (calls, out))
    calls.clear()
    fresh(pw)
    unread = {**past, "steven": R(None, 150, src="UNMEASURED")}        # inside his window: his step gives a line
    AP.push_machines(pw, F("lukas", unread), NOW, account_of=lambda a: ("steven", None),
                     send=lambda a, nt: (True, ""), runs_of=lambda a: (0, None), switch=sw)
    check(n + ": a machine whose account has a step and a level that is not read is never switched", calls == [], calls)


HOLDER = "rm-detached-bench-rimmandrake-kill-live-holder-resume-afte-1795681443"   # the run of 2026-11-26


def machine_world(pm):
    """The seams of push_machines that record each act on the other machine. -> (seams, log, runs: a list the test
    edits, the units that the machine lists as running)."""
    log, runs, on = [], [], ["steven"]

    def runs_of(alias):
        log.append(("runs", alias))
        return (None, "ssh: systemd could not be read") if runs == [None] else (list(runs), None)
    seams = {"account_of": lambda a: (on[0], None), "send": lambda a, nt: (True, ""), "runs_of": runs_of,
             "order": lambda a, units, text: (log.append(("order", list(units or []), text)) or (True, "act-1")),
             "stop": lambda a, units, why: (log.append(("stop", list(units or []), why)) or (True, "stop written")),
             "switch": lambda a, name, acct: (log.append(("switch", acct)) or runs.clear() or on.__setitem__(0, acct)
                                              or (True, "switched")),
             "kick": lambda a: (log.append(("kick", a)) or (True, "left_open: none waits"))}
    return seams, log, runs


def acts(log, kind):
    return [x for x in log if x[0] == kind]


def push(pm, f, now, **seams):
    """push_machines with the seams that it takes (on code from before a seam, the test fails for what the code does)."""
    import inspect
    ok = inspect.signature(AP.push_machines).parameters
    if "order" not in ok and "runs_of" in seams:     # that code counts the runs; it never names them
        names = seams["runs_of"]
        seams = dict(seams, runs_of=lambda a: (lambda r: (r[0] if r[0] is None else len(r[0]), r[1]))(names(a)))
    return AP.push_machines(pm, f, now, **{k: v for k, v in seams.items() if k in ok})


def t_a_machine_at_its_end_orders_its_runs_to_save():
    """RIMMANDRAKE_SWITCH_STEVEDESKTOP_PAST_A_RUN_THAT_ONLY_WAITS: on 2026-11-26 the run on SteveDesktop heard only the
    checkpoint text ("Carry on and finish your work") once, at 3:45 AM PST, and no save order ever reached it."""
    n = "a_machine_at_its_end_orders_its_runs_to_save"
    pm = NEW(plan(steven={"leave": 52, "when": None}))
    pm["machines"] = {"box2": {"ssh": "box2-wsl"}}
    t0 = AP.stamp("2026-11-26T03:13:25-08:00")
    rows = lambda t: {"steven": R(51, 60, now=t), "system": R(80, 110, now=t), "lukas": R(93, 120, now=t)}  # noqa: E731
    fresh(pm)
    s, log, runs = machine_world(pm)
    runs[:] = ["rm-detached-bench-a-run-that-saves-1"]
    out = push(pm, F("lukas", rows(t0), now=t0), t0, **s)
    nt = json.loads((TMP / "plan" / "machine.box2.json").read_text())
    check(n + ": the notice does not say that systemd could not be read (no run is read in its decision)",
          "systemd could not be read" not in json.dumps(nt) and "counted by the pass" in nt["why"], nt.get("why"))
    o = acts(log, "order")
    check(n + ": at the end with a run live, the save order goes to that run, once, in the words of the order at the line",
          len(o) == 1 and o[0][1] == runs and "ACCOUNT END" in o[0][2] and not acts(log, "switch")
          and not acts(log, "stop") and "waits" in (out["box2"].get("switch") or ""), (log, out))
    push(pm, F("lukas", rows(t0 + 300), now=t0 + 300), t0 + 300, **s)
    check(n + ": the next pass does not order it again", len(acts(log, "order")) == 1, log)
    runs.clear()
    push(pm, F("lukas", rows(t0 + 1800), now=t0 + 1800), t0 + 1800, **s)
    check(n + ": a run that ends in time is not stopped: the switch waits for it, then goes",
          not acts(log, "stop") and len(acts(log, "switch")) == 1, log)
    fresh(pm)
    s, log, runs = machine_world(pm)
    runs[:] = [None]
    out = push(pm, F("lukas", rows(t0), now=t0), t0, **s)
    check(n + ": runs that could not be read: no order, no stop, no switch, and the line says could not look",
          not acts(log, "order") and not acts(log, "stop") and not acts(log, "switch")
          and "COULD NOT LOOK" in (out["box2"].get("switch") or ""), (log, out))
    fresh(pm)
    s, log, runs = machine_world(pm)
    runs[:] = [HOLDER]
    far = {"steven": R(90, 60, now=t0), "system": R(80, 110, now=t0), "lukas": R(93, 120, now=t0)}
    for k in range(30):
        push(pm, F("lukas", far, now=t0 + 300 * k), t0 + 300 * k, **s)
    check(n + ": a machine whose account is not at its end: no order, no stop, no switch in 2.5 h of passes",
          not acts(log, "order") and not acts(log, "stop") and not acts(log, "switch"), log)
    check(n + ": there each pass carries on the runs that waited for a switch (left_open_continue on that machine)",
          len(acts(log, "kick")) == 30, len(acts(log, "kick")))


def t_a_machine_at_its_end_stops_a_run_that_does_not_end():
    """The records of 2026-11-26: steven at its 52% line from 3:13 AM PST, Archmagi on lukas, one run on SteveDesktop
    that from 3:45 AM waited in one foreground command for an event that never came. The pass wrote "1 live run(s)
    there; the switch waits" each 5 min until the Conductor switched by hand at 7:10 AM."""
    n = "a_machine_at_its_end_stops_a_run_that_does_not_end"
    pm = NEW(plan(steven={"leave": 52, "when": None}))
    pm["machines"] = {"box2": {"ssh": "box2-wsl"}}
    t0 = AP.stamp("2026-11-26T03:13:25-08:00")
    hand = AP.stamp("2026-11-26T07:10:00-08:00")
    rows = lambda t: {"steven": R(51, 60, now=t), "system": R(80, 110, now=t), "lukas": R(93, 120, now=t)}  # noqa: E731
    fresh(pm)
    s, log, runs = machine_world(pm)
    runs[:] = [HOLDER]
    t, at = t0, {}
    while t < hand:
        before = len(log)
        push(pm, F("lukas", rows(t), now=t), t, **s)
        for x in log[before:]:
            at.setdefault(x[0], t)
        t += 300
    bound = pm["numbers"]["rescue"]["drain_h"] * 3600
    st = acts(log, "stop")
    check(n + ": the run that never ends is stopped once, after the bound (rescue.drain_h) from the save order",
          len(st) == 1 and st[0][1] == [HOLDER] and at.get("stop") is not None
          and bound <= at["stop"] - at["order"] < bound + 300, (st, {k: AP.pacific(v) for k, v in at.items()}))
    check(n + ": the stop names the account end and asks the run to write where it is",
          bool(st) and "steven" in st[0][2] and "write" in st[0][2], st)
    sw = acts(log, "switch")
    import control as C
    grace = 2 * C.ACCOUNT_STOP_DEADLINE_S
    check(n + ": with the run still live, the switch goes once at the first pass after the stop grace",
          len(sw) == 1 and sw[0][1] not in (None, "steven") and at.get("stop") is not None
          and grace <= at["switch"] - at["stop"] < grace + 300,
          (sw, {k: AP.pacific(v) for k, v in at.items()}))
    keep = json.loads((TMP / "plan" / "machine.box2.json").read_text())
    check(n + ": the machine's record keeps the switch", "switched" in str((keep.get("switch") or {}).get("line")), keep)
    rc, text = acct("status", frame=F("lukas", rows(hand), now=hand))
    check(n + ": status shows the pass's last step on the machine line", "MACHINE box2:" in text and "switched" in text,
          text)
    # a floor account (line 1, an emergency step): at 1% the run is stopped at once, and the switch goes a pause later
    pe = NEW(plan(steven={"leave": 1, "when": None}))
    pe["machines"] = {"box2": {"ssh": "box2-wsl"}}
    fresh(pe)
    s, log, runs = machine_world(pe)
    runs[:] = [HOLDER]
    low = lambda t: {"steven": R(1, 60, now=t), "system": R(80, 110, now=t), "lukas": R(93, 120, now=t)}  # noqa: E731
    push(pe, F("lukas", low(t0), now=t0), t0, **s)
    check(n + ": at the emergency percent of an account with an emergency step the stop goes at once",
          len(acts(log, "stop")) == 1 and not acts(log, "switch"), log)
    push(pe, F("lukas", low(t0 + 300), now=t0 + 300), t0 + 300, **s)
    check(n + ": and the switch at the next pass after the pause", len(acts(log, "switch")) == 1, log)
    # a stop that did not reach the machine: tried again, and no switch until a stop is written
    fresh(pm)
    s, log, runs = machine_world(pm)
    runs[:] = [HOLDER]
    s["stop"] = lambda a, units, why: (log.append(("stop", list(units or []), why)) or (False, "ssh: no route"))
    t = t0
    while t < t0 + bound + 3600:
        push(pm, F("lukas", rows(t), now=t), t, **s)
        t += 300
    check(n + ": a stop that failed is tried again each pass, and nothing is switched while no stop is written",
          len(acts(log, "stop")) >= 2 and not acts(log, "switch"), log)
    import account_plan_machines as MS
    rem_db = TMP / "remote_stop.db"
    if rem_db.exists():
        rem_db.unlink()
    C.init(rem_db, seed_settings=False)
    ad_res = C.admit({"family": "detached", "unit": "rm-detached-box2-admitted-1", "item": "RIMMANDRAKE_PROBE"}, p=rem_db)
    old_ms_run = MS.subprocess.run
    try:
        def local_remote_py(argv, *, input=None, **kw):
            payload = argv[-1].split("python3 - ", 1)[1]
            env_r = {**os.environ, "RM_CONTROL_DB": str(rem_db)}
            return old_ms_run(
                ["/bin/sh", "-c", "%s - %s" % (__import__("shlex").quote(sys.executable), payload)],
                input=input, cwd=str(HERE.parent.parent.parent), env=env_r, **kw)
        MS.subprocess.run = local_remote_py
        ok_sm, said_sm = MS.stop_machine_runs("box2-wsl", ["rm-detached-box2-admitted-1"], "account end stop")
        check(n + ": stop_machine_runs reports ok when an admitted unstarted unit is cancelled before start",
              ad_res["ok"] and ok_sm and "rm-detached-box2-admitted-1" in said_sm, (ad_res, ok_sm, said_sm))
    finally:
        MS.subprocess.run = old_ms_run


def t_a_push_that_fails_leaves_the_pass_whole():
    n = "a_push_that_fails_leaves_the_pass_whole"
    pm = NEW()
    pm["machines"] = {"box2": {"ssh": "box2-wsl"}, "box3": {"ssh": "box3-wsl"}}
    f = F("lukas", LVL)
    got = []

    def boom(alias):
        raise OSError("no route")
    out = AP.push_machines(pm, f, NOW, account_of=boom, send=lambda a, nt: (True, ""))
    check(n + ": a reader that raises is could not look for that machine, by name, and the next machine is tried",
          set(out) == {"box2", "box3"} and all(not v["ok"] and "COULD NOT LOOK" in v["line"] for v in out.values()), out)
    fresh(pm)
    out = AP.push_machines(pm, f, NOW, account_of=lambda a: ("steven", None), send=lambda a, nt: (
        got.append(a) or (a == "box3-wsl", "Connection timed out")))
    check(n + ": a send that fails is could not look; the other machine still gets its notice",
          got == ["box2-wsl", "box3-wsl"] and not out["box2"]["ok"] and "did not reach" in out["box2"]["line"]
          and out["box3"]["ok"], out)
    check(n + ": only a notice that arrived is kept as the machine's last", not (TMP / "plan" / "machine.box2.json").exists()
          and (TMP / "plan" / "machine.box3.json").exists())
    m = fake("lukas", runs=RUN)
    try:
        rc, _text = m.go(LVL, machines={"account_of": boom, "send": boom})
        check(n + ": the pass ends as it would with no machine (exit 0), and its log says could not look",
              rc == 0 and "COULD NOT LOOK" in AP.own_log()[-1]["machines"]["box2"]["line"], (rc, AP.own_log()[-1]))
    finally:
        m.close()
    rc, text = acct("machine", "add", "box4")
    check(n + ": a machine with no ssh name is refused with its repair", rc == AP.REFUSED and "--ssh" in text, text)
    rc, text = acct("machine", "add", "box4", "--ssh", "box4-wsl")
    check(n + ": one command adds a machine, with its undo", rc == 0 and "box4" in on_disk()["machines"] and "undo:" in text, text)
    rc, text = acct("machine", "rm", "nobody")
    check(n + ": removing a machine that is not listed is NONE, exit 5", rc == AP.NONE, (rc, text))
    rc, text = acct("plan")
    check(n + ": the plan lists its machines", "box4 (ssh box4-wsl)" in text, text[-600:])


def t_a_following_machine_that_cannot_look_refuses():
    n = "a_following_machine_that_cannot_look_refuses"
    import detached_helper as DH
    out, pd = TMP / "follower_out", TMP / "follower_plan"
    for d in (out, pd):
        d.mkdir(exist_ok=True)
        for x in d.iterdir():
            x.unlink()
    import control as C
    empty_db = TMP / "follower_empty.db"
    if empty_db.exists():
        empty_db.unlink()
    C.init(empty_db, seed_settings=False)
    saved = {k: os.environ.get(k) for k in ("RM_SWITCH_PLAN_DIR", "RM_ACCOUNT_PLAN_DIR", "RM_CONTROL_DB")}
    os.environ.update(RM_SWITCH_PLAN_DIR=str(out), RM_ACCOUNT_PLAN_DIR=str(pd), RM_CONTROL_DB=str(empty_db))
    try:
        rc, text, role = AP.launch_gate(NOW)
        check(n + ": a machine with no plan and no mark follows nothing: NONE, and its launcher refuses nothing",
              rc == AP.NONE and role == "none" and DH.drain_refusal(NOW, {}, None) is None, (rc, text))
        (out / "follows.json").write_text(json.dumps({"of": "archmagi", "at": AP.iso(NOW)}))
        rc, text, role = AP.launch_gate(NOW)
        check(n + ": a following machine with no notice cannot look: exit 2, and the line names the deciding machine",
              rc == AP.COULD_NOT_LOOK and role == "follower" and "COULD NOT LOOK" in text and "archmagi" in text, (rc, text))
        r = DH.drain_refusal(NOW, {}, None)
        check(n + ": its launcher starts no new run, and says could not look", bool(r) and "COULD NOT LOOK" in r, r)
        (out / "notice.json").write_text(json.dumps(NT("none", age_s=60)))
        rc, text, role = AP.launch_gate(NOW)
        check(n + ": with a fresh notice that refuses nothing it starts runs", rc == AP.OK and DH.drain_refusal(NOW, {}, None) is None, text)
        (out / "notice.json").write_text(json.dumps(NT("none", age_s=21 * 60)))
        rc, text, role = AP.launch_gate(NOW)
        check(n + ": a notice older than 20 min is could not look again", rc == AP.COULD_NOT_LOOK and "21 min old" in text
              and "COULD NOT LOOK" in (DH.drain_refusal(NOW, {}, None) or ""), text)
        (out / "notice.json").write_text(json.dumps(NT("none", age_s=-301)))
        rc, text, role = AP.launch_gate(NOW)
        check(n + ": an open notice over 5 min in the future cannot permit a launch",
              rc == AP.COULD_NOT_LOOK and "ahead" in text and "archmagi" in text, (rc, text, role))
        (out / "notice.json").write_text(json.dumps(NT("none", age_s=-60)))
        check(n + ": a one-minute clock step keeps the open notice usable", AP.launch_gate(NOW)[0] == AP.OK)
        (out / "notice.json").write_text(json.dumps(NT("soft", drain=True, account_end=True, account="steven")))
        rc, text, role = AP.launch_gate(NOW)
        r = DH.drain_refusal(NOW, {}, None)
        check(n + ": a fresh notice at the line refuses a new run by its reason", rc == AP.NO and bool(r) and "steven" in r, (text, r))
        (out / "notice.json").write_text("{broken")
        check(n + ": a notice that cannot be read is could not look", AP.launch_gate(NOW)[0] == AP.COULD_NOT_LOOK)
        rc, text = acct("can-use")
        check(n + ": `./acct can-use` answers on a machine with no plan file (exit 2 here)", rc == AP.COULD_NOT_LOOK, (rc, text))
        # the deciding machine: a broken gate never opens for a follower, and never closes the decider
        (out / "follows.json").unlink()
        (out / "notice.json").write_text(json.dumps(NT("soft", drain=True, age_s=21 * 60)))
        check(n + ": on a machine that follows nothing an old notice refuses nothing (a stopped timer holds no launch)",
              DH.drain_refusal(NOW, {}, None) is None)
        import account_plan_machines as MS
        ssh_cmds = []
        old_run, old_dir = MS.subprocess.run, MS.REMOTE_DIR
        remote_d = TMP / "remote_sw"
        MS.REMOTE_DIR = str(remote_d)
        try:
            def fake_ssh_notice(argv, *, input=None, **kw):
                ssh_cmds.append(argv[-1])
                return old_run(["/bin/sh", "-c", argv[-1]], input=input, **kw)
            MS.subprocess.run = fake_ssh_notice
            ok_sn, _ = MS.send_notice("box2-wsl", {"state": "none", "at": AP.iso(NOW), "follows": "archmagi"})
            check(n + ": send_notice writes both follows.json and notice.json atomically via .new + mv (no in-place truncate)",
                  ok_sn and "follows.json.new" in ssh_cmds[-1] and "> " + str(remote_d) + "/follows.json " not in ssh_cmds[-1]
                  and not ssh_cmds[-1].endswith("> " + str(remote_d) + "/follows.json")
                  and json.loads((remote_d / "follows.json").read_text())["of"] == "archmagi"
                  and json.loads((remote_d / "notice.json").read_text())["state"] == "none", ssh_cmds)
            MS.subprocess.run = lambda argv, **kw: __import__("subprocess").CompletedProcess(argv, 255, "", "")
            ok_fg, why_fg = MS.forget_machine("box2-wsl")
            check(n + ": forget_machine names exit status on silent non-zero ssh exit",
                  not ok_fg and "exit 255" in why_fg, (ok_fg, why_fg))
        finally:
            MS.subprocess.run, MS.REMOTE_DIR = old_run, old_dir
    finally:
        for k, v in saved.items():
            os.environ[k] = v


def t_readers_take_the_rules_through_one_door():
    n = "readers_take_the_rules_through_one_door"
    import account_usage
    saved = account_usage.read_now
    account_usage.read_now = lambda now=None: {"accounts": {"steven": R(90, 150), "system": R(80, 110), "lukas": R(18, 120)}}
    try:
        p = NEW(plan(["lukas", "system", "steven"], steven={"leave": 40}))
        fresh(p)
        v, src = AP.rules_now(now=NOW)
        check(n + ": the order and the lines are the plan file's", "rev" in src
              and v["order"] == ["lukas", "system", "steven"] and v["accounts"]["steven"]["leave_pct_left"] == 40
              and v["exceptions"] == [], (src, v))
        acct("line", "lukas", "9")
        check(n + ": a write binds at the readers' next read", AP.rules_now(now=NOW)[0]["accounts"]["lukas"]["leave_pct_left"] == 9)
        import slot_allocator as SA
        pi = SA.plan_inputs({"steven": R(90, 150), "system": R(80, 110), "lukas": R(18, 120)}, "lukas", NOW)
        check(n + ": the allocator's pool is computed from the plan file's lines (lukas down to 9, not to 1)",
              pi.get("pool") and not pi.get("plan_error") and any(abs(pt["spend_pct"] - 9.0) < 0.01 for pt in
                                                                   pi["pool"]["parts"] if pt["account"] == "lukas"), pi)
        sys.path.insert(0, str(HERE.parent / "rimflow"))
        import account_pick as PK
        # load_priority reads rules_now() at the real clock; the fixture's steps live at NOW. Pinned to NOW, the check
        # no longer turns red when the real date passes a step's end (it did on 2026-11-25:
        # RIMMANDRAKE_MEND_ACCOUNT_PLAN_SELFTEST_RED_ON_MAIN_AT_PUBLISH)
        real_rules = AP.rules_now
        AP.rules_now = lambda rows=None, now=None: real_rules(rows, NOW if now is None else now)
        try:
            prio = PK.load_priority({})
        finally:
            AP.rules_now = real_rules
        check(n + ": the Dispatcher's priority is the plan's order", prio == ["lukas", "system", "steven"], prio)
        tamper_store("account_plan.steps", json.dumps([{"name": "bad", "use": "nobody", "leave": 5}]))
        v, src = AP.rules_now(now=NOW)
        check(n + ": a store plan that is refused: the readers get the last revision that history accepted, said by name",
              v["accounts"]["lukas"]["leave_pct_left"] == 9 and "refused" in src and "history.jsonl accepted" in src, src)
        pi = SA.plan_inputs({"steven": R(90, 150), "system": R(80, 110), "lukas": R(18, 120)}, "lukas", NOW)
        check(n + ": and so does the allocator's pool", pi.get("pool") and "history.jsonl accepted" in pi.get("plan_source", ""),
              pi.get("plan_source"))
        for name in ("slot_allocator.py", "ops_watch.py", "account_end.py"):
            code = (HERE / name).read_text()
            check("%s: %s reads no rule of its own (no old engine)" % (n, name), "switching_plan" not in code, name)
        check(n + ": account_pick.py names no old engine",
              "switching_plan" not in (HERE.parent / "rimflow" / "account_pick.py").read_text())
    finally:
        account_usage.read_now = saved


def t_the_allocator_raises_its_pace_to_the_target_burn():
    n = "the_allocator_raises_its_pace_to_the_target_burn"
    import slot_allocator as SA
    p = NEW()
    f = F("steven", {"steven": R(90, 20), "system": R(3, 100), "lukas": R(3, 150)}, burn_h=2.0)
    fresh(p, f)
    AP.publish_state(p, f, AP.decide(p, f))
    bm = SA.burn_mode_input()
    row = (bm or {}).get("accounts", {}).get("steven") or {}
    check(n + ": the pass publishes Burn Mode on with its target, and the allocator reads that file",
          row.get("state") == "on" and row.get("target_burn_pct_h") == 4.25 and bm.get("raise_ok") is True, bm)
    t, why = SA.burn_target({"account": "steven", "burn_mode": bm}, NOW + 60)
    check(n + ": the target that the allocator paces to is the plan's (4.25 points an hour)", t == 4.25 and why is None, (t, why))
    t, why = SA.burn_target({"account": "steven", "burn_mode": bm}, NOW + 21 * 60)
    check(n + ": a record older than 20 min raises nothing", t is None and "old" in why, (t, why))
    f2 = {**f, "load": 99.0}
    AP.publish_state(p, f2, AP.decide(p, f2))
    t, why = SA.burn_target({"account": "steven", "burn_mode": SA.burn_mode_input()}, NOW + 60)
    check(n + ": on a loaded machine the plan says raise_ok false, and the allocator raises nothing and says why",
          t is None and "load" in why, (t, why))
    t, why = SA.burn_target({"account": "lukas", "burn_mode": bm}, NOW + 60)
    check(n + ": Burn Mode of another account raises nothing", t is None, (t, why))
    check(n + ": the tool itself calls no allocator write", "slot_allocator" not in SRC)


def t_codex_door_asks_the_plan():
    n = "codex_door_asks_the_plan"
    import codex_advice as CA
    fresh(BASE, F("lukas", FAR, codex=CX(20, 100)))
    a = CA.advice()
    check(n + ": Codex at 20% with a 25% line: the door's answer is LINE, with the plan's line", a["state"] == "LINE"
          and "25% line" in a["why"], a)
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        rc = CA.gate("a caller", "a rule that requires it", adv=a)
    check(n + ": the gate refuses (exit 4), required or not, and names the command that changes the line",
          rc == CA.EXIT_LINE == 4 and "./acct line codex" in err.getvalue(), err.getvalue())
    err = io.StringIO()
    with patch.dict(os.environ), contextlib.redirect_stderr(err):
        os.environ.pop("RM_CODEX_REQUIRED", None)     # gate reads it: this caller must be one that nothing requires
        rc = CA.gate("a caller", adv=a)
    check(n + ": a caller that no rule requires is refused too (exit 4)",
          rc == CA.EXIT_LINE and "./acct line codex" in err.getvalue(), (rc, err.getvalue()))
    check(n + ": the test's refusal is recorded in the test's folder, never in the live refusal log",
          TMP in CA.refusals_path().parents and CA.refusals_path().is_file(), CA.refusals_path())
    (TMP / "frame.json").write_text(json.dumps(F("lukas", FAR, codex=CX(20, 10))))
    check(n + ": on Codex's reset day the same level is OK", CA.advice()["state"] == "OK", CA.advice())
    (TMP / "frame.json").write_text(json.dumps(F("lukas", FAR)))
    a = CA.advice()
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        rc = CA.gate("a caller", adv=a)
    check(n + ": a meter that is not read: UNMEASURED, the gate says COULD NOT LOOK and sends (exit 0)",
          a["state"] == "UNMEASURED" and rc == 0 and "COULD NOT LOOK" in err.getvalue(), (a, err.getvalue()))
    clear_store_plan()
    a = CA.advice()
    check(n + ": no plan in store: UNMEASURED with the cause, never a refusal", a["state"] == "UNMEASURED" and "no account plan" in a["why"], a)
    src = (HERE / "codex_advice.py").read_text()
    check(n + ": the door holds no line and no runway rule of its own", "codex_conserve_runway" not in src
          and "runway" not in src.split('"""')[2])


def t_status_and_help_are_the_operators_page():
    n = "status_and_help_are_the_operators_page"
    p = NEW()
    p["machines"] = {"box2": {"ssh": "box2-wsl"}}
    fresh(p)
    (TMP / "plan" / "machine.box2.json").write_text(json.dumps({"at": AP.iso(NOW - 60), "account": "lukas", "state": "none",
                                                                "message": ""}))
    rc, text = acct("status", frame=F("lukas", LVL, runs=RUN))
    end = text[text.index("END OF lukas"):] if "END OF lukas" in text else ""
    check(n + ": status says what the pass does at the end of the live account: the warning zone, the line, the emergency percent",
          "from 2% to 1%" in end and "at 1%: no new run starts" in end and "save and end" in end and "paused" in end, text)
    nxt = AP.decide(p, F("lukas", LVL, runs=RUN))["next"]
    check(n + ": it names the next account, the one of the decision (%s)" % nxt, nxt and "next account: %s" % nxt in end, end)
    check(n + ": it names each machine on the same account and its hand switch",
          "box2 is on lukas too" in end and "ssh -t box2-wsl claude-account-switch box2 <account>" in end, end)
    check(n + ": it gives the hand commands with the names filled in", "./acct switch %s --now" % nxt in end
          and "./acct hold --for 2h" in end and "./acct line lukas <percent> --until-reset" in end, end)
    alone = {"steven": R(3, 100), "system": R(2, 110), "lukas": R(18, 120)}
    rc, text = acct("status", frame=F("lukas", alone, runs=RUN))
    end = text[text.index("END OF lukas"):] if "END OF lukas" in text else ""
    check(n + ": with no account that can take over it says that the fleet stops at the wait floor, and until which reset",
          "no account can take over" in end and "at 2%" in end and "stops" in end and "reset of steven" in end
          and "next account" not in end and "./acct switch <account> --now" in end, end)
    (TMP / "plan" / "machine.box2.json").write_text(json.dumps({"at": AP.iso(NOW - 60), "account": "system", "state": "none",
                                                                "message": ""}))
    rc, text = acct("status", frame=F("lukas", LVL, runs=RUN))
    check(n + ": a machine on another account is not said to be on this one", "box2 is on lukas too" not in text
          and "MACHINE box2: on system" in text, text)
    rc, text = acct("status", frame=F("codex9", LVL))
    check(n + ": with a live account outside the plan there is no END block, and status still answers", "END OF" not in text
          and "no account of the plan" in text, text)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.suppress(SystemExit):
        AP.parser().parse_args(["--help"])
    help_text = buf.getvalue()
    cmds = [c for c in AP.parser()._subparsers._group_actions[0].choices]
    missing = [c for c in cmds if c not in ("tick", "pass", "init") and ("./acct %s" % c) not in help_text]
    check(n + ": --help shows each command an operator types as a line `./acct <command>`", not missing, missing)
    for words in ("WHAT THE TIMED PASS DOES BY ITSELF", "at the line", "ANOTHER MACHINE", "WHEN IT LOOKS WRONG", "EXIT",
                  "claude-account-switch", "./acct undo"):
        check("%s: --help has `%s`" % (n, words), words in help_text, help_text[:200])
    check(n + ": --help states no percent and no account name (the numbers are the plan's: status prints them)",
          not any(w in help_text for w in ("steven", "lukas", " 5%", " 1%", "25%", "52%")), help_text)
    skill = (HERE.parent.parent.parent / "skills" / "rimflow-operations" / "SKILL.md")
    if skill.exists():      # a copy of the two code folders has no skill: the page is checked in the repo
        st = skill.read_text()
        rel = "skills/rimflow-operations/SKILL.md"
        for text in ("switching_plan", "acct driver", "52%", "steven > system > lukas", "leave line of 25"):
            if text in st:
                print(warning(rel, f"obsolete command or hard-coded account plan detail: {text}"))


# ------------------------------------------------------------------ the line schedule (page
# design/specs/2026-11-27-account-line-schedule/boundary.md; each check's name starts ls_)
GOLDEN = HERE / "account_plan_replay.golden.jsonl"
REPLAY_T0 = AP.stamp("2026-11-26T12:00:00-08:00")      # the dated steps of the live plan end inside this week


def replay_frames(plan_):
    """A simulated week of inputs for the live plan of 2026-11-27 (open loop: the levels and the live account follow
    a script, so the old code and the new code see the same frames). One frame each 30 min, and each 5 min within 3
    points of a line or 1 h of a reset. Deterministic."""
    resets = {"steven": AP.stamp("2026-12-02T13:59:00-08:00"), "system": AP.stamp("2026-12-02T12:00:00-08:00"),
              "lukas": AP.stamp("2026-12-02T14:59:00-08:00")}
    codex_reset = AP.stamp("2026-12-01T13:36:00-08:00")
    used = {"steven": 40.0, "system": 20.0, "lukas": 99.0}
    codex_used = 30.0
    script = ((0, "system"), (40, "steven"), (70, "system"), (100, "lukas"), (150, "system"))
    out, t, k = [], REPLAY_T0, 0
    while t < REPLAY_T0 + 7 * 86400:
        h = (t - REPLAY_T0) / 3600
        live = [a for at, a in script if h >= at][-1]
        for a, rs in resets.items():
            if rs <= t:
                used[a], resets[a] = 0.0, rs + 7 * 86400
        if codex_reset <= t:
            codex_used, codex_reset = 0.0, codex_reset + 7 * 86400
        age = 30.0 if k % 7 == 3 else 1.0
        src = "ESTIMATE" if k % 23 == 11 else "MEASURED"
        rows = {a: R(round(100 - used[a], 1), (resets[a] - t) / 3600, src=src if a == live else "MEASURED", age=age, now=t)
                for a in resets}
        cx = {**AP.reading(None, t), "left": round(100 - codex_used, 1), "ok": True, "state": "MEASURED",
              "reset": codex_reset, "age_min": 5.0, "last_left": round(100 - codex_used, 1), "burn_h": 0.8}
        out.append(F(live, rows, runs=RUN if k % 2 else [], burn_h=None if k % 13 == 5 else 4.0, now=t, codex=cx))
        near = any(abs((100 - used[live]) - x) <= 3 for x in (1, 3, 5, 52)) or abs(codex_used - 75) <= 3 or any(
            0 <= rs - t <= 3600 for rs in list(resets.values()) + [codex_reset])
        dt = 300 if near else 1800
        used[live] = min(100.0, used[live] + 2.0 * dt / 3600)
        codex_used = min(100.0, codex_used + 0.8 * dt / 3600)
        t += dt
        k += 1
    return out


def replay_row(plan_, f):
    """What one pass decides and what each reader gives: the fields that make an act (not the wording of a reason)."""
    d = AP.decide(plan_, f)
    keep = ("do", "to", "account", "line", "warn_line", "pct_left", "under", "drain", "drain_of", "account_end",
            "warning", "last_account", "unread", "poll")
    rc, _t = AP.can_use(plan_, f, "codex")
    bm = AP.burn_mode(plan_, f)["accounts"]
    lv = AP.legacy_view(plan_, f)
    pp = AP.pool_pace(plan_, f)
    return {"now": AP.iso(f["now"]), "decision": {k: d.get(k) for k in keep if d.get(k) is not None},
            "can_use_codex": rc, "burn_mode": {a: [v.get("state"), v.get("usable_pts"), v.get("line")] for a, v in bm.items()},
            "lines": {a: v.get("leave_pct_left") for a, v in lv["accounts"].items()}, "order": lv["order"],
            "pool_rate": pp.get("rate_pct_h")}


def write_golden(plan_path):
    """Run by the code BEFORE a change of the leave line (it was: commit 34121b95c6): the old code's answers."""
    p = json.loads(Path(plan_path).read_text())
    p.pop("driver", None)
    rows = [replay_row(p, f) for f in replay_frames(p)]
    GOLDEN.write_text(json.dumps({"plan": p, "written_by": "the code before the line schedule (34121b95c6)"},
                                 sort_keys=True) + "\n" + "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows))
    print("wrote %s: %d passes" % (GOLDEN, len(rows)))


EX = "Sat 23:59=40 hold; Tue 13:30=0 ramp"          # the owner's example of 2026-11-27, as the brief typed it
CR = AP.stamp("2026-12-01T13:30:00-08:00")          # Codex's reset in the example: Tuesday afternoon
WED = AP.stamp("2026-11-25T12:00:00-08:00")
SAT = AP.stamp("2026-11-28T23:59:00-08:00")
MON = AP.stamp("2026-11-30T13:30:00-08:00")          # 24 h before the reset, on the ramp: 40 x 24 / 61.5 = 15.6


def SP(acct_="codex", text=EX, p=None, **more):
    """A plan whose standing step of acct_ holds the line schedule text (leave = its highest percent, as the command
    writes it)."""
    p = copy.deepcopy(p or BASE)
    s = p["steps"][AP.find_step(p, acct_)]
    nums = [float(x) for x in __import__("re").findall(r"=\s*(\d+(?:\.\d+)?)", text)] or [s["leave"]]
    s.update(schedule=text, leave=max(nums), **more)
    return p


def LN(p, t, reset, acct_="codex"):
    """The rule of acct_ at t with its next reset at `reset`."""
    env = AP.Env(t, lambda x: None, lambda x: reset if x == acct_ else None)
    return AP.rule_of(p, acct_, env)


def near(x, y, tol=0.15):
    return x is not None and y is not None and abs(x - y) <= tol


def t_ls_hold_and_ramp_give_the_line_of_the_moment():
    n = "ls_hold_and_ramp_give_the_line_of_the_moment"
    p = SP()
    got = {k: (LN(p, t, CR) or {}).get("line") for k, t in (("wed", WED), ("sat", SAT), ("mon", MON), ("end", CR - 1))}
    check(n + ": the owner's example: 40 on Wednesday, 40 at Saturday 11:59 PM, 15.6 on Monday 1:30 PM, 0 at the reset",
          near(got["wed"], 40) and near(got["sat"], 40) and near(got["mon"], 15.6) and near(got["end"], 0, 0.05), got)
    q = SP(text="Thu 12:00=30 hold; Sat 23:59=40 hold")
    got = {k: (LN(q, t, CR) or {}).get("line") for k, t in (("wed", WED), ("fri", WED + 2 * 86400), ("mon", MON))}
    check(n + ": from the reset to the first point the first percent applies; after the last point the last one",
          got == {"wed": 30, "fri": 40, "mon": 40}, got)
    q = SP(text="Wed 00:00=50 hold; Sat 12:00=20 ramp; Mon 12:00=20 hold; Tue 13:30=5 hold")
    got = {k: (LN(q, t, CR) or {}).get("line") for k, t in (
        ("tue", CR - 6.9 * 86400), ("thu", AP.stamp("2026-11-26T12:00:00-08:00")),
        ("sun", AP.stamp("2026-11-29T12:00:00-08:00")), ("mon_pm", AP.stamp("2026-11-30T18:00:00-08:00")))}
    check(n + ": hold is the point's percent up to it, ramp a straight line from the point before",
          got["tue"] == 50 and near(got["thu"], 50 - 30 * (36 / 84)) and got["sun"] == 20 and got["mon_pm"] == 5, got)


def t_ls_a_point_at_the_reset_is_its_end():
    n = "ls_a_point_at_the_reset_is_its_end"
    p = SP()
    for label, rs in (("5 min early", CR - 300), ("6 min late", CR + 360), ("1 h late", CR + 3600), ("1 h early", CR - 3600)):
        got = (LN(p, WED, rs) or {}).get("line"), (LN(p, MON, rs) or {}).get("line"), (LN(p, rs - 1, rs) or {}).get("line")
        check(n + ": the reset %s: Tue 13:30 is still the end of the week (40 on Wednesday, the ramp on Monday, near 0 "
                  "at the reset)" % label, near(got[0], 40) and near(got[1], 15.6, 0.6) and got[2] is not None
              and got[2] <= 0.8, got)
    rl = LN(p, CR - 3600 - 1, CR - 3600) or {}
    check(n + ": the reset 1 h early: the ramp ends at the reset (0 there), not an hour after it (0.65)",
          near(rl.get("line"), 0, 0.05), rl)
    q = SP(text="Tue 14:00=50 hold; Sat 23:59=40 hold; Tue 13:00=0 ramp")
    rl = LN(q, WED, CR + 2700) or {}       # the reset 45 min late: the first point is 15 min before the week begins
    check(n + ": a first point just after the reset survives a reset that comes late (40 on Wednesday, nothing outside)",
          rl.get("line") == 40 and "outside" not in str(rl.get("note")), rl)
    # 2026-11-01: a reset fixed in UTC comes one hour earlier on the Pacific clock after daylight saving ends
    rs = AP.stamp("2026-11-03T12:30:00-08:00")
    got = (LN(p, AP.stamp("2026-10-28T12:00:00-07:00"), rs) or {}).get("line"), (LN(p, rs - 1, rs) or {}).get("line")
    check(n + ": a week with the daylight-saving change: the reset an hour earlier on the clock is still the end",
          near(got[0], 40) and near(got[1], 0, 0.8), got)


def t_ls_a_reset_read_a_week_ahead_is_the_week_start():
    n = "ls_a_reset_read_a_week_ahead_is_the_week_start"
    # 2026-12-13 11:27:12 AM PST: Codex's reset read Sun Dec 20 11:27:30 AM, 18 s more than a week ahead (plan rev 39)
    now, rs = AP.stamp("2026-12-13T11:27:12-08:00"), AP.stamp("2026-12-20T11:27:30-08:00")
    for text, want in (("Mon 00:00=88 hold; Sun 08:00=10 ramp", 88), ("Sun 11:26=90 hold; Sun 10:00=10 ramp", 90),
                       ("Sun 12:00=90 hold; Sun 10:00=10 ramp", 90)):
        rl = LN(SP(text=text), now, rs) or {}
        check(n + ": %s, 18 s before the week of the reset read: the week's first line (%s), not its last (10)"
              % (text, want), rl.get("line") == want, rl)
        check(n + ": %s: the line's note says the moment is taken as the week's start" % text,
              "taken as the start of the week" in str(rl.get("note")), rl)
    rl = LN(SP(text="Mon 00:00=88 hold; Sun 08:00=10 ramp"), rs - AP.WEEK - AP.SNAP_S - 60, rs) or {}
    check(n + ": a moment more than SNAP_S before that week is still in the week before (near its end, the ramp's 10)",
          rl.get("line") is not None and rl["line"] <= 11 and "taken as the start" not in str(rl.get("note")), rl)


def t_ls_a_point_past_the_reset_is_dropped_and_said():
    n = "ls_a_point_past_the_reset_is_dropped_and_said"
    p = SP()
    rs = CR - 86400       # the reset came a day earlier than the schedule assumed
    rl = LN(p, rs - 1, rs) or {}
    check(n + ": the line at the reset is where the ramp has got to (about 15.6), not 0 and not 40",
          near(rl.get("line"), 15.6, 0.3), rl)
    check(n + ": the line's note says that a point is outside the week", "outside the week" in str(rl.get("note")), rl)


def t_ls_an_unreadable_schedule_uses_its_highest_percent():
    n = "ls_an_unreadable_schedule_uses_its_highest_percent"
    p = SP(text="Sat 23:59=40 hold; Tue 25:99=0 ramp")      # a hand edit broke the second point
    rl = LN(p, MON, CR) or {}
    check(n + ": a schedule that cannot be read gives its highest percent and says COULD NOT LOOK",
          rl.get("line") == 40 and str(rl.get("note")).startswith("COULD NOT LOOK"), rl)
    rl = LN(SP(), MON, None) or {}
    check(n + ": a reset that is not measured: the highest percent, COULD NOT LOOK", rl.get("line") == 40
          and str(rl.get("note")).startswith("COULD NOT LOOK"), rl)
    fresh()
    tamper_store("account_plan.steps", json.dumps(p["steps"]))
    got, why = AP.load_plan()
    check(n + ": the plan file is not refused for it (the pass keeps every other rule)", got is not None, why)
    rc, text = acct("status", frame=F("lukas", FAR, codex=CX(30, (MON - NOW) / 3600 + 24)))
    check(n + ": status says COULD NOT LOOK for the schedule", "COULD NOT LOOK" in text and "codex" in text, text)
    rc, text = AP.can_use(p, F("lukas", FAR, codex=CX(30, 24, burn=0.5)), "codex")
    check(n + ": the account is not free to burn under it (30% left, the line 40)", rc == AP.NO, text)


def t_ls_a_schedule_is_set_in_one_line():
    n = "ls_a_schedule_is_set_in_one_line"
    f = F("lukas", FAR, codex=CX(60, (CR - NOW) / 3600))
    rc, text, p = one(["line", "codex", "--schedule", EX, "--why", "the owner's example"], frame=f)
    s = p["steps"][AP.find_step(p, "codex")]
    check(n + ": one write: the text as typed, leave = its highest percent", rc == 0 and s.get("schedule") == EX
          and s.get("leave") == 40, (rc, text, s))
    h = AP.history()[-1]
    check(n + ": the history line keeps the why", h.get("why") == "the owner's example", h)
    check(n + ": the output prints each point with its hours before the reset", "Sat 23:59" in text and
          "h before the reset" in text and "61.5 h before the reset" in text, text)
    rc2, t2 = acct("undo")
    s2 = on_disk()["steps"][AP.find_step(on_disk(), "codex")]
    check(n + ": undo gives the plan as it was", rc2 == 0 and "schedule" not in s2 and s2["leave"] == 25, (t2, s2))
    rc, text, p = one(["line", "codex", "--schedule", "saturday 11:59 PM=40%; TUE 1:30pm=0% ramp"], frame=f)
    s = p["steps"][AP.find_step(p, "codex")]
    check(n + ": full day names, a 12-hour clock and % are read", rc == 0 and near((LN(p, MON, CR) or {}).get("line"), 15.6),
          (text, s))


def t_ls_a_bad_schedule_is_refused_at_the_command():
    n = "ls_a_bad_schedule_is_refused_at_the_command"
    f = F("lukas", FAR, codex=CX(60, (CR - NOW) / 3600))
    fifteen_points = "; ".join(f"Wed {hour:02d}:00=40 hold" for hour in range(15))
    bad = (("a percent under 0", "codex", "Sat 23:59=-5", "0 to 100"), ("a percent over 100", "codex", "Sat 23:59=140", "0 to 100"),
           ("a weekday that does not exist", "codex", "Sax 23:59=40", "weekday"),
           ("a time that does not exist", "codex", "Sat 25:00=40", "no time"),
           ("a point that cannot be read", "codex", "Sat 23:59 40 hold", "cannot be read"), ("no point", "codex", " ; ", "no point"),
           ("a ramp on the first point", "codex", "Sat 23:59=40 ramp; Tue 13:30=0 hold", "no point before it"),
           ("two points at the same moment", "codex", "Sat 23:59=40; Sat 23:59=10", "same moment"),
           ("a fifteenth point", "codex", fifteen_points, "more than 14; repair: fewer points"),
           ("points that run past a week", "codex", "Sat 23:59=40; Fri 12:00=30; Thu 12:00=20", "past a week"),
           ("a Claude point under the floor", "lukas", "Wed 12:00=30 hold; Tue 13:30=0.5 ramp", "floor"),
           ("a point outside the measured week", "codex", "Mon 12:00=40 hold; Wed 12:00=0 ramp", "outside the week"))
    for label, a, text, why in bad:
        fresh(frame=f)
        before = store_snap()
        history = TMP / "plan" / "history.jsonl"
        history_before = history.read_bytes()
        rc, out = acct("line", a, "--schedule", text)
        check(n + ": %s is refused with its reason (%s) and repair, nothing written" % (label, why), rc == AP.REFUSED
              and why in out and "repair" in out and store_snap() == before and history.read_bytes() == history_before, out)


def t_ls_a_schedule_is_the_same_write_by_step_set_and_set():
    n = "ls_a_schedule_is_set_in_one_line"
    f = F("lukas", FAR, codex=CX(60, (CR - NOW) / 3600))
    history = TMP / "plan" / "history.jsonl"
    for label, argv in (("step set", lambda text: ["step", "set", "codex", "schedule=" + text]),
                        ("set", lambda text: ["set", "steps.codex.schedule=" + text])):
        fresh(frame=f)
        rc, out = acct(*argv(EX))
        s = on_disk()["steps"][AP.find_step(on_disk(), "codex")]
        check(n + ": `%s` keeps the text and writes leave = its highest percent" % label,
              rc == 0 and s.get("schedule") == EX and s.get("leave") == 40, (rc, out, s))
        before, history_before = store_snap(), history.read_bytes()
        rc, out = acct(*argv("Sat 23:59=140"))
        check(n + ": `%s` refuses a percent over 100, nothing written" % label, rc == AP.REFUSED and "0 to 100" in out
              and store_snap() == before and history.read_bytes() == history_before, (rc, out))


def t_ls_a_flat_line_clears_the_schedule():
    n = "ls_a_flat_line_clears_the_schedule"
    f = F("lukas", FAR, codex=CX(60, (CR - NOW) / 3600))
    one(["line", "codex", "--schedule", EX], frame=f)
    had = on_disk()["steps"][AP.find_step(on_disk(), "codex")].get("schedule")
    rc, text = acct("line", "codex", "25")
    s = on_disk()["steps"][AP.find_step(on_disk(), "codex")]
    check(n, had == EX and rc == 0 and "schedule" not in s and s["leave"] == 25, (had, s))


def t_ls_a_schedule_replaces_the_reset_day_rule():
    n = "ls_a_schedule_replaces_the_reset_day_rule"
    t = CR - 3.5 * 3600         # inside the 24 reset-day hours
    rl = LN(SP(text="Sat 23:59=40 hold; Tue 13:30=20 hold"), t, CR) or {}
    check(n + ": a step with a schedule keeps the schedule's line on the reset day", rl.get("line") == 20
          and not rl.get("reset_day"), rl)
    rl = LN(BASE, t, CR) or {}
    check(n + ": a flat step keeps the reset-day rule", rl.get("line") == 0 and rl.get("reset_day"), rl)


def t_ls_every_reader_gets_the_line_from_one_function():
    n = "ls_every_reader_gets_the_line_from_one_function"
    LR = CR + 1800      # lukas resets at 2:00 PM, Codex at 1:30 PM
    p = SP("lukas", "Thu 12:00=30 hold; Tue 14:00=2 ramp", p=SP(p=OPEN))
    want = {}
    for label, t in (("wed", WED), ("mon", MON)):
        want[label] = ((LN(p, t, CR) or {}).get("line"), (LN(p, t, LR, "lukas") or {}).get("line"))
    check(n + ": the two moments have different lines (the check can see)", want["wed"] != want["mon"]
          and None not in want["wed"] + want["mon"], want)
    for label, t in (("wed", WED), ("mon", MON)):
        cx_line, lk_line = want[label]
        rows = {"steven": R(90, (t + 3 * 86400 - t) / 3600, now=t), "system": R(80, 110, now=t),
                "lukas": R(lk_line + 20, (LR - t) / 3600, now=t)}
        f = F("lukas", rows, now=t, codex={**CX(30, 0), "reset": CR, "age_min": 5.0})
        d = AP.decide(p, f)
        check(n + ": decide (%s): the live account's line is the schedule's" % label, near(d.get("line"), lk_line), d)
        rc, why = AP.can_use(p, f, "codex")
        check(n + ": can_use codex (%s): 30%% left against the line %s" % (label, g_(cx_line)),
              rc == (AP.OK if 30 > cx_line else AP.NO), why)
        lv = AP.legacy_view(p, f)
        check(n + ": legacy_view, the actuator's and account_end's lines (%s)" % label,
              near(lv["accounts"]["lukas"].get("leave_pct_left"), lk_line), lv["accounts"])
        pp = AP.pool_pace(p, f)
        part = [x["spend_pct"] for x in pp["parts"] if x["account"] == "lukas"]
        check(n + ": pool_pace, the allocator's pool (%s): lukas spends down to its line now (20 now, or 100 less the "
                  "line at its refill)" % label, part and all(near(x, 20, 0.2) or near(x, 100 - lk_line, 0.2) for x in part),
              pp["parts"])
        v, _src = AP.rules_now(rows, t) if (TMP / "plan").exists() and fresh(p) is None else (None, None)
        check(n + ": rules_now, the Dispatcher's priority (%s)" % label,
              v and near(v["accounts"]["lukas"].get("leave_pct_left"), lk_line), v)
        lines = AP.account_lines(p, f)
        cl = next((x for x in lines if x.strip().startswith("codex")), "")
        check(n + ": account_lines, status (%s): codex line %s" % (label, g_(cx_line)), "line %s%%" % g_(cx_line) in cl, cl)
        os.environ["RM_ACCOUNT_PLAN_NOW"] = repr(t)
        (TMP / "frame.json").write_text(json.dumps(f))
        try:
            import codex_advice as CA
            adv = CA.advice(t, slow=False)
        finally:
            os.environ["RM_ACCOUNT_PLAN_NOW"] = repr(NOW)
        check(n + ": codex_advice, Codex's door and the Codex lane (%s)" % label,
              adv["state"] == ("OK" if 30 > cx_line else "LINE"), adv)
    tp = copy.deepcopy(p)
    s = copy.deepcopy(tp["steps"][AP.find_step(tp, "lukas")])
    s.update(name="lukas.T9", **{"from": AP.iso(NOW), "ends_at_reset_of": "lukas"})
    tp["steps"].insert(AP.first_of(tp, "lukas"), s)
    tl = AP.temporary_line(tp, "lukas", MON, (LR - MON) / 3600)
    check(n + ": temporary_line, the allocator's line of a temporary step", tl and near(tl[2], want["mon"][1]), tl)
    wa = AP.week_ahead(p, F("lukas", {"steven": R(90, 100, now=MON), "system": R(80, 110, now=MON),
                                      "lukas": R(60, (LR - MON) / 3600, now=MON)}, now=MON, burn_h=0.1))
    ev = [e for e in (wa or {}).get("events", []) if e["kind"] == "reset" and e["account"] == "lukas"]
    check(n + ": week_ahead erases at lukas's reset above the schedule's line there (2)",
          ev and near(ev[0]["line"], 2, 0.1), wa)
    src = (HERE / "account_plan.py").read_text()
    import re as _re
    body = {m.group(1): m.group(2) for m in _re.finditer(r"\ndef (\w+)\(.*?\n(.*?)(?=\ndef |\nclass |\Z)", src, _re.S)}
    allowed = {"problems", "line_of_step", "entry_points", "change_of", "plan_text", "put_schedule"}
    readers = sorted(k for k, v in body.items() if _re.search(r"""\[["']leave["']\]|get\(["']leave["']\)""", v) and k not in allowed)
    check(n + ": no function of account_plan.py but line_of_step reads a step's leave to make a line", not readers, readers)
    for name in ("slot_allocator.py", "ops_watch.py", "account_end.py", "account_actuator.py", "codex_advice.py",
                 "../rimflow/codex_lane.py", "../rimflow/account_pick.py"):
        code = (HERE / name).read_text()
        check("%s: %s reads no step's leave" % (n, name), not _re.search(r"""\[["']leave["']\]|get\(["']leave["']\)""", code))
    check(n + ": ops_watch's runway takes its lines from rule_of", "AP.rule_of(" in (HERE / "ops_watch.py").read_text())


def g_(x):
    return AP.g(x) if x is not None else "?"


def t_ls_the_week_ahead_follows_the_schedule():
    n = "ls_the_week_ahead_follows_the_schedule"
    t = MON
    SR = t + 30 * 3600                               # system resets in 30 h
    p = SP("system", "Wed 00:00=30 hold; Thu 12:00=30 hold", p=OPEN)
    rows = {"steven": R(90, 100, now=t), "system": R(70, 30, now=t), "lukas": R(60, 150, now=t)}
    wa = AP.week_ahead(p, F("lukas", rows, now=t, burn_h=0.1))
    ev = [e for e in (wa or {}).get("events", []) if e["kind"] == "reset" and e["account"] == "system"]
    check(n + ": the reset erases the points above the schedule's line at the reset (70 - 30 = 40)",
          ev and ev[0]["line"] == 30 and near(ev[0]["erased"], 40, 0.5), ev)
    # system has a high line now that falls to 10 at its reset: it becomes a target before its reset
    q = SP("system", "%s=80 hold; %s=10 ramp" % (AP.pacific_point(t + 3600), AP.pacific_point(SR)), p=OPEN)
    q["steps"][AP.find_step(q, "steven")]["when"] = "left < 0"     # steven out of the plan
    rows = {"steven": R(90, 100, now=t), "system": R(60, 30, now=t), "lukas": R(6, 150, now=t)}
    wa = AP.week_ahead(q, F("lukas", rows, now=t, burn_h=1.0))
    sw = [e for e in (wa or {}).get("events", []) if e["kind"] == "switch" and e["to"] == "system"]
    check(n + ": a falling line makes an account a target in the week ahead before its reset",
          sw and sw[0]["at"] < SR - 3600, (sw, wa and wa["events"][:4]))
    b = AP.burn_mode(SP(), F("lukas", FAR, now=CR - 17.5 * 3600, codex={**CX(50, 0, burn=0.5), "reset": CR}))
    b = b["accounts"]["codex"]
    check(n + ": Burn Mode counts at risk against the line at the reset (0), not the line now (11.4)",
          b.get("line") == 0 and b.get("usable_pts") == 50, b)


def t_ls_status_plan_forecast_show_the_schedule():
    n = "ls_status_plan_forecast_show_the_schedule"
    f = F("lukas", {"steven": R(90, 100), "system": R(80, 110), "lukas": R(40, 120)}, codex=CX(60, (CR - NOW) / 3600))
    fresh(SP(), frame=f)
    for cmd in ("status", "plan", "forecast"):
        rc, text = acct(cmd)
        check(n + ": %s prints the line now, its next change with its Pacific time, and each point's hours" % cmd,
              "SCHEDULE codex" in text and "40% now" in text and "Sat Nov 28 11:59 PM" in text
              and "61.5 h before the reset" in text and "0 h before the reset" in text, text)
    fresh(frame=f)
    before = store_snap()
    rc, text = acct("whatif", "--", "line", "codex", "--schedule", EX)
    check(n + ": whatif takes a schedule, shows the line before and after, writes nothing", rc == 0
          and "codex line 25% -> 40%" in text and store_snap() == before, text)


def with_t29(days_ago):
    """BASE with codex.T29, a line that began so many days ago and ends at the next reset of Codex."""
    p = copy.deepcopy(BASE)
    p["steps"].insert(0, {"name": "codex.T29", "use": "codex", "leave": 0, "from": AP.iso(NOW - days_ago * 86400),
                          "ends_at_reset_of": "codex"})
    return p


def t_plan_lists_no_step_that_has_ended():
    n = "plan_lists_no_step_that_has_ended"

    def seen(p, f):
        text = AP.plan_text(p, f)
        return ("codex.T29" in text.split("HOLDS")[0].split("ENDED, not listed")[0],
                any(x.startswith("ENDED, not listed") and "codex.T29" in x for x in text.splitlines()))
    # the reset reads 2 days ahead: the last one was 5 days ago, after the step's `from` (6 days ago) -> ended
    check(n + ": a step whose reset has passed is no step of the list, and is named as ended",
          seen(with_t29(6), F("lukas", FAR, codex=CX(60, 48))) == (False, True))
    check(n + ": a step whose reset is still ahead is listed", seen(with_t29(1), F("lukas", FAR, codex=CX(60, 48))) == (True, False))
    # The meter now reports the next weekly reset, so the reset that ended this step is exactly NOW.
    check(n + ": a step at the instant of its reset has ended", seen(with_t29(1), F("lukas", FAR, codex=CX(100, 168))) == (False, True))
    check(n + ": a reset that is not measured ends no step", seen(with_t29(6), F("lukas", FAR)) == (True, False))
    p = copy.deepcopy(BASE)
    p["steps"].insert(0, {"name": "x", "use": "lukas", "leave": 9, "ends": AP.iso(NOW - 60)})
    text = AP.plan_text(p, F("lukas", FAR))
    check(n + ": a step past its calendar end has ended", ": x" in text and "use lukas until 9%" not in text, text)


def t_the_pass_takes_ended_steps_out_of_the_plan():
    n = "the_pass_takes_ended_steps_out_of_the_plan"
    p = with_t29(1)
    p["steps"][:0] = [{"name": "old", "use": "lukas", "leave": 9, "ends": AP.iso(NOW - 60)},
                      {"name": "live", "use": "lukas", "leave": 9, "ends": AP.iso(NOW + 9e5)},
                      {"name": "later", "use": "lukas", "leave": 8, "from": AP.iso(NOW + 9e4), "ends": AP.iso(NOW + 9e5)}]
    names = lambda: [s["name"] for s in on_disk()["steps"]]
    fresh(p)
    before = names()
    m = fake("lukas", runs=[])
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            AP.tick(dry=True, seams={"now": NOW, "meter_fn": lambda: FAR, "poll_fn": lambda: None, "runs_fn": lambda: [],
                                     "burn_fn": lambda *a: {"rate": 0.05, "stale": False, "age_s": 0}, "orders": m, "passes": 1})
        check(n + ": a dry pass writes nothing", names() == before, names())
        rev = on_disk()["rev"]
        m.go(FAR)
        check(n + ": only the ended step goes, whether or not another account's reset is measured",
              names() == [x for x in before if x != "old"], names())
        check(n + ": it is one change of the history, with its undo", on_disk()["rev"] == rev + 1
              and "ended steps" in AP.history()[-1]["cmd"], AP.history()[-1].get("cmd"))
        m.go(FAR)
        check(n + ": a pass with nothing ended writes nothing", on_disk()["rev"] == rev + 1, on_disk()["rev"])
        acct("undo")
        check(n + ": the undo gives the step back", names() == before, names())
    finally:
        m.close()


MACHINES = {"machines": {}, "holds": {"rows": [], "could_not_look": None}}      # machine_limits.every; its own test: selftest_machine_limits.py


def t_a_share_is_kept_for_kinds_of_work_by_a_field():
    n = "a_share_is_kept_for_kinds_of_work_by_a_field"
    fresh(plan(codex={"leave": 25}))
    f = F("lukas", FAR, codex=CX(20, 48))
    ask = lambda k, f=f: AP.meter_answer("codex", NOW, plan=on_disk(), kind=k, door=AP.door_of(k), f=f)
    check(n + ": the control: under the line no kind goes", {ask(k)[0] for k in AP.job_kinds()} == {AP.NO}, ask("audio"))
    rc, said = acct("step", "set", "codex", "reserve_for=audio", "--owner-said", "partly reserved for Audio work, yes.")
    got = {k: ask(k)[0] for k in AP.job_kinds()}
    check(n + ": the kind that the share is kept for goes, and no other", rc == AP.OK and got.pop("audio") == AP.OK
          and set(got.values()) == {AP.NO}, (said, got))
    check(n + ": the refusal says what the share is kept for", "kept for audio jobs only" in ask("other")[1], ask("other"))
    check(n + ": a question that its caller names audio is no audio job", AP.meter_answer(
        "codex", NOW, plan=on_disk(), kind="audio", door="ask", f=f)[0] == AP.NO)
    check(n + ": an empty account is empty for every kind", ask("audio", F("lukas", FAR, codex=CX(0, 48)))[0] == AP.NO)
    check(n + ": over the line every kind goes", {ask(k, F("lukas", FAR, codex=CX(60, 48)))[0] for k in AP.job_kinds()} == {AP.OK})
    # the command asks with the kind, and `./acct plan` says it
    (TMP / "frame.json").write_text(json.dumps(f))
    check(n + ": ./acct can-use codex --kind audio, and with no kind", (acct("can-use", "codex", "--kind", "audio")[0],
          acct("can-use", "codex")[0]) == (AP.OK, AP.NO))
    check(n + ": ./acct plan names the kinds", "under the line only for audio jobs" in acct("plan")[1])
    # another line for a while keeps what the share is for
    acct("line", "codex", "40", "--until-reset", "--why", "an agent")
    check(n + ": a temporary line keeps the kinds", ask("audio")[0] == AP.OK and ask("other")[0] == AP.NO
          and next(x for x in on_disk()["steps"] if x["name"].startswith("codex.T"))["leave"] == 40, on_disk()["steps"])
    for bad, why in ((("codex", "reserve_for=singing"), "names kinds of job from"), (("lukas", "reserve_for=audio"), "only for a meter account"),
                     (("codex", "why=for audio: a part is kept for sound work"), "step set codex reserve_for=audio")):
        before = store_snap()
        try:
            rc, said = acct("step", "set", *bad, "--why", "an agent")
        except AP.Refused as e:
            rc, said = AP.REFUSED, str(e)
        check(n + ": refused with its repair, nothing written: %s" % (bad,), rc == AP.REFUSED and why in said and store_snap() == before, (rc, said))
    rc, said = acct("step", "set", "codex", "why=for the week of the big redraw", "--why", "an agent")
    check(n + ": a `why` that names no kind of work is a note", rc == AP.OK, said)


# A new optional field of a step: a case where it matters, as {step fields}. The contract is in AP.unknown_fields.
OPTIONAL_SINCE_FROZEN_COPIES = {"reserve_for": "audio"}
FIELDS_THAT_EVERY_COPY_KNOWS = {"name", "use", "leave", "schedule", "warn", "until", "when", "from", "ends", "ends_at_reset_of",
                                "keep_window", "why", "by"}


def t_a_field_that_a_reader_does_not_know_blinds_no_gate():
    """2026-12-30: `reserve_for` came into the plan, and each copy with older code answered COULD NOT LOOK for every account."""
    n = "a_field_that_a_reader_does_not_know_blinds_no_gate"
    low, high = F("lukas", FAR, codex=CX(20, 48)), F("lukas", FAR, codex=CX(60, 48))
    ask = lambda f, k="other", p=None: AP.meter_answer("codex", NOW, plan=p, kind=k, door=AP.door_of(k), f=f)
    fresh(plan(codex={"leave": 25}))
    steps = on_disk()["steps"]
    steps[AP.find_step(on_disk(), "codex")]["from_newer_code"] = "x"
    tamper_store("account_plan.steps", json.dumps(steps))
    with contextlib.redirect_stderr(io.StringIO()):
        p, why = AP.load_plan()
        check(n + ": the plan is read", p is not None, why)
        if p is None:
            return
        check(n + ": over the line a job goes", ask(high)[0] == AP.OK, ask(high))
        check(n + ": at the line it stops, and the answer names the field", ask(low)[0] == AP.NO and "from_newer_code" in ask(low)[1], ask(low))
        check(n + ": an account whose step has no such field reads as before", "from_newer_code" not in str(AP.can_use(p, high, "lukas")),
              AP.can_use(p, high, "lukas"))
        before = store_snap()
        try:
            rc, said = acct("line", "codex", "30", "--why", "an agent")
        except AP.Refused as e:
            rc, said = AP.REFUSED, str(e)
        check(n + ": this copy writes no plan that it does not know whole", rc == AP.REFUSED and "level with main" in said
              and store_snap() == before, (rc, said))
    # a kind of work that this code does not know
    fresh(plan(codex={"leave": 25, "reserve_for": "audio"}))
    tamper_store("account_plan.steps", json.dumps(on_disk()["steps"]).replace('"audio"', '"audio,singing"'))
    p, why = AP.load_plan()
    check(n + ": a kept kind that this code does not know blinds nothing", p is not None and ask(low, "audio", p)[0] == AP.OK
          and ask(low, "other", p)[0] == AP.NO, why)
    # the contract: a reader without the field never says yes where a reader with the field says no
    news = AP.STEP_KEYS - FIELDS_THAT_EVERY_COPY_KNOWS
    check(n + ": each new field has its case in OPTIONAL_SINCE_FROZEN_COPIES", news == set(OPTIONAL_SINCE_FROZEN_COPIES), news)
    for field in sorted(news & set(OPTIONAL_SINCE_FROZEN_COPIES)):
        fresh(plan(codex={"leave": 25, field: OPTIONAL_SINCE_FROZEN_COPIES[field]}))
        p = on_disk()
        grid = [(left, k) for left in (0, 1, 20, 25, 26, 60, 100) for k in AP.job_kinds()]
        knows = {c: ask(F("lukas", FAR, codex=CX(c[0], 48)), c[1], p)[0] for c in grid}
        with patch.object(AP, "STEP_KEYS", AP.STEP_KEYS - {field}), patch.object(AP, "reserved_kinds", lambda s: []):
            lacks = {c: ask(F("lukas", FAR, codex=CX(c[0], 48)), c[1], p)[0] for c in grid}
        wrong = [c for c in grid if lacks[c] == AP.OK and knows[c] != AP.OK]
        check(n + ": a reader without `%s` lets nothing through that the field stops" % field, not wrong and lacks != knows, (wrong, knows, lacks))


def t_limits_show_each_refusal_of_the_gate():
    """The gate is asked for each kind of work on each account, over a made-up plan for each kind of rule that can refuse; each
    refusal must have a limit that names the kind and carries a sign. Page: ~/dev/Ops draws `sign`."""
    import account_limits as AL
    n = "limits_show_each_refusal_of_the_gate"
    C = AP._rimflow_mods()[0]
    db = str(TMP / "control.db")
    low, week = CX(20, 48), {"leave": 25}
    cases = {       # name: (plan, frame, provider stop's kinds let through or None, {account: signs})
        "nothing refuses": (plan(), F("lukas", FAR, codex=CX(60, 48)), None, {}),
        "a meter at its line": (plan(codex=week), F("lukas", FAR, codex=low), None, {"codex": ["PAUSED AT RES"]}),
        "a meter at its line, its share kept for sound": (plan(codex=dict(week, reserve_for="audio")), F("lukas", FAR, codex=low), None, {"codex": ["AUDIO ONLY"]}),
        "the same over the line": (plan(codex=dict(week, reserve_for="audio")), F("lukas", FAR, codex=CX(60, 48)), None, {"codex": ["RES FOR AUDIO"]}),
        "a stop for some kinds": (plan(codex=week), F("lukas", FAR, codex=CX(60, 48)), ["art"], {"codex": ["ART ONLY"]}),
        "a stop and the line": (plan(codex=week), F("lukas", FAR, codex=low), ["art"], {"codex": ["PAUSED AT RES", "ART ONLY"]}),
        "a stop for most kinds": (plan(codex=week), F("lukas", FAR, codex=CX(60, 48)), ["art", "audio", "pipeline", "other"], {"codex": ["NO DESIGN"]}),
        "a stop for every kind": (plan(codex=week), F("lukas", FAR, codex=CX(60, 48)), [], {"codex": ["STOPPED"]}),
        "a meter that is empty": (plan(codex={"leave": 0}), F("lukas", FAR, codex=CX(0, 48)), None, {"codex": ["USED UP"]}),
        "a Claude account at its line": (plan(lukas={"leave": 20}), F("lukas", FAR), None, {"lukas": ["PAUSED AT RES"]}),
        "a Claude account under the floor": (plan(), F("lukas", {**FAR, "lukas": R(1, 120)}), None, {"lukas": ["USED UP"]}),
        "a drain": (plan(), F("lukas", FAR, notice=NT("soft", drain=True)), None, {"lukas": ["NO NEW RUNS"]}),
        "a fleet stop": (plan(), F("lukas", FAR, notice=NT("stop")), None, {"lukas": ["NO NEW RUNS"]}),
        "the 5-hour window": (plan(), F("lukas", {**FAR, "lukas": dict(R(18, 120), session_pct_left=0, session_resets_at=AP.iso(NOW + 3600))}),
                              None, {"lukas": ["5-HOUR LIMIT"]}),
        "an account that no step uses now": (plan(codex={"when": "hours_to_reset <= 2"}), F("lukas", FAR, codex=CX(60, 48)), None, {"codex": ["CLOSED"]}),
    }
    for name, (p, f, through, signs) in cases.items():
        fresh(p, f)
        if through is not None:
            C.switch("all", True, "planted", until=NOW + 3600, p=db, now=NOW, extra={"provider": "codex", **({"except_kind": through} if through else {})})
        try:
            p = on_disk()
            got = AL.gather(p, f)
            bad = AL.unshown(got, p, ask=lambda a, k: acct("can-use", a, "--kind", k))
            check(n + ": %s: the gate refuses nothing that no limit shows" % name, not bad, bad)
            seen = {a: [r["sign"] for r in rows if r.get("sign")] for a, rows in got["accounts"].items() if any(r.get("sign") for r in rows)}
            check(n + ": %s: the signs" % name, {a: v for a, v in seen.items() if a in signs or a in ("codex", "lukas")} == signs, seen)
        finally:
            C.switch("all", False, "cleanup", p=db, now=NOW)
    # a rule of a kind that nobody knew: the gate refuses design work by itself, and the reading shows it with the gate's own words
    real = AP.can_use
    fresh(plan(codex=week), F("lukas", FAR, codex=CX(60, 48)))

    def odd(plan_, f, a, carried=False, kind=None):
        return (AP.NO, "NO: no design work on a full moon") if a == "codex" and kind == "design" else real(plan_, f, a, carried, kind)
    with patch.object(AP, "can_use", odd):
        got = AL.gather(on_disk(), F("lukas", FAR, codex=CX(60, 48)), read_stops=lambda p, now: [])
    row = [r for r in got["accounts"]["codex"] if r.get("refuses")]
    check(n + ": a new kind of rule shows by itself", len(row) == 1 and row[0]["refuses"] == ["design"] and row[0]["sign"] == "NO DESIGN", row)
    with patch.object(AP, "can_use", lambda plan_, f, a, carried=False, kind=None: (AP.NO, "NO: a rule nobody named") if a == "codex" else real(plan_, f, a, carried, kind)):
        got = AL.gather(on_disk(), F("lukas", FAR, codex=CX(60, 48)), read_stops=lambda p, now: [])
    row = [r for r in got["accounts"]["codex"] if r.get("refuses")]
    check(n + ": a refusal of every kind by a rule nobody named has a sign and names every kind", len(row) == 1
          and row[0]["refuses"] == list(AP.job_kinds()) and row[0].get("sign"), row)
    # the check itself goes red
    got["accounts"]["codex"] = []
    check(n + ": ./acct limits --check names a refusal with no limit, for each kind", len(AL.unshown(
        got, on_disk(), ask=lambda a, k: (AP.NO, "NO") if a == "codex" else (AP.OK, "yes"))) == len(AP.job_kinds()))
    check(n + ": ./acct limits --check: a gate that breaks is said", len(AL.unshown(
        got, on_disk(), ask=lambda a, k: (77, "Traceback") if a == "codex" else (AP.OK, "yes"))) == len(AP.job_kinds()))


def t_limits_say_where_each_account_is_live():
    import account_limits as AL
    n = "limits_say_where_each_account_is_live"
    p = plan()
    p["machines"] = {"stevedesktop": {"ssh": "nowhere"}}
    here, there = AP.GN.show_machine(AP.GN.machine()), AP.GN.show_machine("stevedesktop")
    at = lambda note, **kw: AL.gather(p, F("lukas", FAR, **kw), hist=[], read_stops=lambda p, now: [], notice_of=lambda m: note)
    if here == there:
        there = here        # the test runs on that machine: one row
    got = at(NT("none", account="system"))["live"]
    check(n + ": this machine by its reading, another by its last notice", got.get(there) == {"account": "system"} and (
        here == there or got.get(here) == {"account": "lukas"}), got)
    got = at(NT("none", account="system", age_s=3600))["live"]
    check(n + ": an old notice is not known, and never an account", "account" not in got[there] and "no notice" in got[there]["why"], got)
    got = AL.gather(p, F(None, FAR, live_why="the switcher is silent"), hist=[],
                                                                      read_stops=lambda p, now: [], notice_of=lambda m: None)["live"]
    check(n + ": a machine whose account cannot be read says why", "account" not in got[here] and got[here]["why"], got)
    got = at(NT("soft", drain=True, account="system"))["accounts"]["system"]
    check(n + ": a drain on another machine shows on its account", any(r.get("sign") == "NO NEW RUNS" for r in got), got)


def t_limits_name_each_limit_in_force():
    import account_limits as AL
    n = "limits_name_each_limit_in_force"
    fresh(plan(steven={"leave": 52, "when": None}, codex={"leave": 0}))
    acct("line", "system", "30", "--until-reset", "--owner-said", "keep some")
    acct("line", "lukas", "1", "--why", "the floor")
    f = F("lukas", FAR, codex=CX(60, 48))
    got = AL.gather(on_disk(), f, read_stops=lambda p, now: [])
    one = lambda a: got["accounts"][a][0] if got["accounts"][a] else None
    check(n + ": a line that keeps a share: what, his word, its end at the reset", one("system") and one("system")["what"] == "keep 30%"
          and one("system")["who"] == "Lukas" and one("system")["ends"] is not None and not one("system")["old"], got)
    check(n + ": a line with no end is OLD", one("steven") and one("steven")["ends"] is None and one("steven")["old"], got)
    check(n + ": a meter's 0 is no limit", one("codex") is None and re.search(r"(?m)^codex +no limit$", AL.text(got)), AL.text(got))
    check(n + ": a Claude account at the plan's floor keeps no share, and its runs stop at the floor; that is never OLD",
          [(x["what"], x["old"]) for x in got["accounts"]["lukas"]] == [("runs stop at 1%", False)], got)
    # an undo that brings an older line back does not change who set it, nor when
    name = next(x["name"] for x in on_disk()["steps"] if x["use"] == "system")
    acct("step", "set", name, "leave=40", "--why", "an agent")
    check(n + ": the control: a change of the line sets it", AL.set_by(AP.history(), next(
        x for x in on_disk()["steps"] if x["name"] == name))[0] == "agent")
    acct("undo", "--why", "an agent took it back")
    check(n + ": an undo sets nothing itself", AL.gather(on_disk(), f, read_stops=lambda p, now: [])["accounts"]["system"][0]["who"] == "Lukas")
    old = [AL.limit("x", "Lukas", NOW - d * 86400, NOW + 86400, "", NOW)["old"] for d in (6, 8)]
    check(n + ": a limit older than 7 days is OLD, whatever its end", old == [False, True], old)
    acct("set", "numbers.account_end.emergency_pct=2", "--owner-said", "not lower than 2")
    got = AL.gather(on_disk(), f, read_stops=lambda p, now: [])
    check(n + ": a stop percent over the floor is a limit of each Claude account that it stops",
          [x["what"] for x in got["accounts"]["lukas"]] == ["runs stop at 2%"]
          and "runs stop at 2%" not in [x["what"] for x in got["accounts"]["steven"]], got)
    # the window of a lent account is shut: closed, with the moment it opens
    p = plan(steven={"leave": 52, "when": "hours_to_reset <= 62"})
    got = AL.gather(p, F("lukas", FAR), hist=[], read_stops=lambda p, now: [])["accounts"]["steven"]
    check(n + ": an account that no step uses now is closed until its step opens", got[0]["what"] == "closed to us now"
          and got[0]["ends"] and 37 <= (got[0]["ends"] - NOW) / 3600 <= 39, got)
    # a window that only opens at the reset (68 h after it now, the next one 100 h ahead) ends there, not never
    p2 = plan(steven={"leave": 52, "when": "hours_since_reset <= 24"})
    got = AL.gather(p2, F("lukas", FAR), hist=[], read_stops=lambda p, now: [])["accounts"]["steven"]
    check(n + ": a window that opens at the reset gives the reset as the end of the closed limit, not `no end; OLD`",
          got[0]["what"] == "closed to us now" and got[0]["ends"] is not None and abs(got[0]["ends"] - NOW - 100 * 3600)
          <= AP.LOAN_SCAN_S and not got[0]["old"], got)
    # a hold and a pin: what, who set it (from the history; an undo sets nothing), when, and its end
    fresh()
    acct("hold", "--for", "2h", "--owner-said", "STOP KILLING THESE WINDOWS NOW")
    acct("pin", "lukas", "--for", "3h", "--why", "an agent")

    def held_pinned():
        rows = AL.gather(on_disk(), f, read_stops=lambda p, now: [])["accounts"]["lukas"]
        return {r["what"]: (r["who"], r["set_at"], r["ends"]) for r in rows}
    got = held_pinned()
    check(n + ": a hold says who set it, when, and its end", got.get("no switch by itself")
          == ("Lukas", NOW, NOW + 2 * 3600), got)
    check(n + ": a pin says who set it, when, and its end", got.get("pinned: we stay on it")
          == ("agent", NOW, NOW + 3 * 3600), got)
    acct("release", "--why", "an agent took it back")
    acct("undo", "--why", "an agent put it back")
    got = held_pinned()
    check(n + ": a hold that an undo brought back is still his", got.get("no switch by itself", ("",))[0] == "Lukas", got)
    acct("unpin", "--why", "an agent")
    acct("pin", "lukas", "--for", "3h", "--owner-said", "stay")
    got = held_pinned()
    check(n + ": the pin that stands names its own writer, not an earlier pin's", got.get("pinned: we stay on it",
          ("",))[0] == "Lukas", got)
    C = AP._rimflow_mods()[0]
    db, until = str(TMP / "limits_control.db"), time.time() + 3600
    C.init(db)
    C.switch("all", True, "kept for art", until=until, p=db, extra={"provider": "codex", "except_kind": ["art"]})
    with patch.dict(os.environ, {"RM_CONTROL_DB": db}):
        rows = AL.stops(p, time.time())
    check(n + ": a stop of one provider is read from the control store, for that provider's account only",
          [(a, r["what"], r["who"], r["ends"]) for a, r in rows] == [(["codex"], "art only", "agent", until)], rows)
    C.switch("all", True, "kept for art", until=NOW + 3600, p=str(TMP / "control.db"), now=NOW,
             extra={"provider": "codex", "except_kind": ["art"]})
    try:
        before, hist_before = store_snap(), (TMP / "plan" / "history.jsonl").read_bytes()
        with patch.object(ML, "every", lambda p, now: MACHINES):
            rc, out = acct("limits", frame=f)
        check(n + ": ./acct limits prints text with control-store stops wired into gather, exits 0, and writes nothing",
              rc == AP.OK and re.search(r"(?m)^codex +\[ART ONLY\] art only;", out)
              and not re.search(r"(?m)^(lukas|system|steven) .*art only", out)
              and re.search(r"(?m)^lukas +\[PINNED\] pinned: we stay on it", out)
              and store_snap() == before and (TMP / "plan" / "history.jsonl").read_bytes() == hist_before, (rc, out))
    finally:
        C.switch("all", False, "cleanup", p=str(TMP / "control.db"), now=NOW)


def t_a_limit_that_cannot_be_read_is_said():
    import account_limits as AL
    n = "a_limit_that_cannot_be_read_is_said"
    fresh()

    def broken(p, now):
        raise OSError("no store")
    got = AL.gather(on_disk(), F("lukas", FAR), read_stops=broken)
    check(n + ": each account says it, none reads `no limit`", all("no store" in got["could_not_look"][a][0] for a in got["accounts"])
          and "no limit" not in AL.text(got), AL.text(got))
    with patch.object(AL, "stops", broken), patch.object(AL.gather, "__defaults__", (None, broken, None)), \
            patch.object(ML, "every", lambda p, now: MACHINES):
        rc, text = acct("limits", "--json", frame=F("lukas", FAR))
    check(n + ": the command ends with 2 and the program reads the cause", rc == 2 and json.loads(text)["could_not_look"], text)
    # one account's leave line cannot be read; no stop percent over the floor, so only the line speaks of the account
    p = on_disk()
    p["numbers"]["account_end"]["emergency_pct"] = p["numbers"]["floor_pct"]
    real = AL.line_limits

    def bad_line(plan_, a, f, env, hist):
        if a == "lukas":
            raise ValueError("bad line")
        return real(plan_, a, f, env, hist)
    with patch.object(AL, "line_limits", bad_line):
        got = AL.gather(p, F("lukas", FAR), read_stops=lambda p, now: [])
    check(n + ": a leave line that cannot be read is said for its account, never `no limit`",
          list(got["could_not_look"]) == ["lukas"] and "bad line" in got["could_not_look"]["lukas"][0]
          and re.search(r"(?m)^lukas +COULD NOT LOOK", AL.text(got))
          and not re.search(r"(?m)^lukas +no limit", AL.text(got)), AL.text(got))


def t_readings_say_when_a_run_saves():
    n = "readings_say_when_a_run_saves"
    fresh(plan(steven={"leave": 52, "when": None}))
    _rc, text = acct("readings", frame=F("lukas", FAR))
    ln = {x.split()[0]: x for x in text.splitlines()[1:]}
    E = BASE["numbers"]["account_end"]
    check(n + ": an account whose burn is not known saves at the safe percent, whatever its leave line",
          "save at %s%%" % AP.g(E["warn_fast_pct"]) in ln["steven"] and "line 52%" in ln["steven"], ln["steven"])
    check(n + ": the live account by its burn", "save at %s%%" % AP.g(E["warn_pct"]) in ln["lukas"], ln["lukas"])
    check(n + ": a meter account has none", "save at" not in ln.get("codex", ""), ln.get("codex"))
    acct("set", "numbers.account_end.emergency_pct=3", "--why", "a higher stop")
    p = on_disk()
    check(n + ": the save comes before the stop when the stop is raised", AP.save_line(p, {"rate": 0.001, "stale": False, "age_s": 0}) == E["warn_pct"] + 3 - p["numbers"]["floor_pct"]
          and AP.save_line(p, {"rate": 0.001, "stale": False, "age_s": 0}) > 3, AP.save_line(p, {"rate": 0.001, "stale": False, "age_s": 0}))


def t_ls_measures_count_the_reserve():
    n = "ls_measures_count_the_reserve"
    r1 = NOW + 3 * 86400

    def row(t, used):
        return {"account": "lukas", "source": "MEASURED", "measured_at": AP.iso(t), "week_pct_used": used,
                "week_resets_at": AP.iso(r1)}
    rows = [row(NOW, 90), row(NOW + 1800, 96), row(NOW + 3600, 97), row(NOW + 5400, 94), row(NOW + 7200, 94)]
    m = AP.measures(rows, [], lambda a, t: 5, line_now=lambda a, t, rs: 5)
    w = m.get(AP.week_of(NOW)) or {}
    check(n + ": 60 min under the line of 5 (4% and 3% left, each until the next reading), lowest gap -2",
          w.get("under_line_min", {}).get("lukas") == 60 and w.get("lowest_gap", {}).get("lukas") == -2, w)
    log = [{"at": AP.iso(NOW + k * 300), "do": d, "runs": r} for k, (d, r) in enumerate(
        [("normal", 3), ("soft", 3), ("stop", 0), ("stopped", 0), ("normal", 2), ("stopped", None)])]
    dk = AP.dark_hours(log)
    check(n + ": dark hours from the plan's own log: 4 passes of 5 min refused new runs, 1 of them with the runs unread",
          dk.get(AP.week_of(NOW)) == {"dark_h": round(4 * 5 / 60, 2), "passes": 6, "unread": 1}, dk)


    # One reading below Monday's 40% line, followed by readings above the 20% line and across Tuesday's reset.
    early = AP.stamp("2026-11-30T09:00:00-08:00")
    late = early + 5400
    pre = CR - 600
    post = CR + 600
    schedule = SP(text="Mon 10:00=40 hold; Tue 13:30=20 hold")
    series = [{"account": "codex", "source": "MEASURED", "measured_at": AP.iso(t),
               "week_pct_used": 70, "week_resets_at": AP.iso(CR)} for t in (early, late, pre)] + [
        {"account": "codex", "source": "MEASURED", "measured_at": AP.iso(post),
         "week_pct_used": 0, "week_resets_at": AP.iso(CR + AP.WEEK)},
    ]
    f = F("lukas", FAR, now=post, series=series, switches=[])
    fresh(schedule, f)
    rc, out = acct("measures")
    check(n + ": the command counts only the 90 min under the schedule's line",
          rc == AP.OK and "codex 90 min under its line, lowest gap -10" in out, (rc, out))
    check(n + ": the command erases points against the schedule's line at the reset",
          rc == AP.OK and "erased: codex 10 points (30% left at its reset)" in out, (rc, out))


def t_ls_the_live_plan_replays_pass_for_pass():
    n = "ls_the_live_plan_replays_pass_for_pass"
    lines = GOLDEN.read_text().splitlines()
    g = {**json.loads(lines[0]), "rows": [json.loads(x) for x in lines[1:]]}
    p = g["plan"]
    rows = [json.loads(json.dumps(replay_row(p, f), sort_keys=True)) for f in replay_frames(p)]
    diff = [(a, b) for a, b in zip(g["rows"], rows) if a != b]
    check(n + ": %d passes of a simulated week, the same act, target, lines and readers as the old code" % len(rows),
          len(rows) == len(g["rows"]) and len(rows) > 300 and not diff, diff[:2])
    acts = {r["decision"].get("do") for r in rows}
    check(n + ": the week holds more than one act (the replay is not one state)", len(acts) >= 3, acts)


def t_scan_named_gate_keeps_its_target():
    n = "scan_named_gate_keeps_its_target"
    f = F("lukas", {"lukas": R(50, 100)}, codex={**AP.reading(R(0, 24), NOW), "burn_h": None})
    with patch.object(AP, "load_plan", return_value=(None, "refused stored plan")), \
         patch.object(AP, "plan_in_force", return_value=(BASE, "history fallback")), \
         patch.object(AP, "gather", return_value=f), \
         patch.object(AP, "launch_gate", return_value=(AP.OK, "yes: lukas", "decider")) as gate:
        with contextlib.redirect_stdout(io.StringIO()) as out:
            rc = AP.run(["can-use", "codex"])
        check(n + ": fallback judges codex at zero, never lukas", rc == AP.NO and "codex" in out.getvalue()
              and gate.call_count == 0, (rc, out.getvalue(), gate.call_count))
    with patch.object(AP, "load_plan", return_value=(None, "COULD NOT LOOK: store unreadable")), \
         patch.object(AP, "plan_in_force", return_value=(None, "COULD NOT LOOK: store unreadable")), \
         patch.object(AP, "launch_gate", return_value=(AP.NO, "NO: unreadable", "decider")):
        with contextlib.redirect_stdout(io.StringIO()):
            rc = AP.run(["can-use", "codex"])
        check(n + ": named unreadable store stays could-not-look", rc == AP.COULD_NOT_LOOK, rc)


def t_scan_tick_publishes_agy(measure_cost=False):
    import account_usage as AU
    n = "scan_tick_reads_only_needed_fields" if measure_cost else "scan_tick_publishes_agy"
    p = copy.deepcopy(BASE)
    p["accounts"]["agy"] = {"kind": "meter"}
    p["steps"].append({"name": "agy", "use": "agy", "leave": 0})
    rows = {"steven": R(90, 100), "system": R(80, 110), "lukas": R(60, 120)}
    slow = F("lukas", rows, slow_at=NOW, agy={**AP.reading(R(80, 2), NOW), "burn_h": 1})

    def one_pass(decider, numbers, **kw):
        decider(rows, "lukas", NOW, {}, {}, {}, polled=True, live_runs=[])
        return AP.OK

    with patch.dict(os.environ), contextlib.ExitStack() as stack:
        if measure_cost:
            os.environ.pop("RM_ACCOUNT_PLAN_FRAME", None)
        stack.enter_context(patch.object(AP, "plan_in_force", return_value=(p, None)))
        stack.enter_context(patch.object(AP, "_close_met_requests"))
        stack.enter_context(patch.object(ACT, "check", side_effect=one_pass))
        gather = stack.enter_context(patch.object(AP, "gather", return_value=slow))
        srev = stack.enter_context(patch.object(AP, "plan_store_rev", return_value=7))
        stack.enter_context(patch.object(AP, "_store_read_plan", return_value={"ok": True, "plan": p, "store_rev": 7}))
        stack.enter_context(patch.object(AP, "flush_ledger"))
        stack.enter_context(patch.object(AP, "agy_reading", return_value=slow["agy"]))
        stack.enter_context(patch.object(AP.os, "cpu_count", return_value=14))
        import machine_line
        stack.enter_context(patch.object(machine_line, "loadavg", return_value=(2, 2, 2)))
        codex = stack.enter_context(patch.object(AU, "read_codex_points", return_value={}))
        genai = stack.enter_context(patch.object(AU, "read_genai_status", return_value=["absent", None]))
        bm = stack.enter_context(patch.object(AP, "burn_mode", wraps=AP.burn_mode))
        AP.tick()
        if measure_cost:
            check(n + ": no discarded gather, no revision reread, one Burn Mode", gather.call_count == 0
                  and srev.call_count == 0 and bm.call_count == 1,
                  (gather.call_count, srev.call_count, bm.call_count))
            cache = AP.read_json(AP.plan_dir() / "frame.json", {})
            check(n + ": both slow probes and their cache write survive", codex.call_count == 1
                  and genai.call_count == 1 and cache.get("at") == NOW and cache.get("genai") == ["absent", None],
                  (codex.call_count, genai.call_count, cache))
    published = AP.read_json(AP.plan_dir() / "burn_mode.json")
    check(n + ": published pool agrees with the direct burn-mode answer", published == AP.burn_mode(p, slow), published)
    check(n + ": the published burn mode includes agy on", "agy" in published["on"], published)


def t_scan_requested_target_outside_choices():
    n = "scan_requested_target_outside_choices"
    p = copy.deepcopy(OPEN)
    p["numbers"]["entry_margin_pct"] = 2
    p["accounts"]["fourth"] = {"kind": "claude"}
    p["steps"].append({"name": "fourth", "use": "fourth", "leave": 5})
    rows = {"steven": R(80, 100), "system": R(0.5, 110), "lukas": R(80, 120), "fourth": R(6, 130)}
    for immediate, left in ((True, 6), (False, 12)):
        p["requests"] = [{"to": "fourth", "at": AP.iso(NOW - 60), "ends": AP.iso(NOW + 3600), "now": immediate}]
        f = F("system", {**rows, "fourth": R(left, 130)}, burn_h=10)
        try:
            d = AP.decide(p, f)
        except KeyError as exc:
            check(n + ": requested fourth account is obeyed (%s)" % immediate, False, repr(exc))
        else:
            check(n + ": requested fourth account is obeyed (%s)" % immediate,
                  d["do"] == "switch" and d["to"] == "fourth" and d.get("week") is None, d)
    p["requests"] = []
    d = AP.decide(p, F("system", rows))
    check(n + ": automatic healthy choice retains its forecast", d["to"] in ("steven", "lukas") and d.get("week"), d)


def t_scan_launch_gate_uses_fresh_decision():
    import account_live as AL
    import account_usage as AU
    n = "scan_launch_gate_uses_fresh_decision"
    p = copy.deepcopy(OPEN)
    pd = {"at": AP.iso(NOW), "account": "lukas", "rev": p["rev"], "store_rev": 7,
          "do": "normal", "why": "recorded healthy account", "pct_left": 60, "line": 1}
    rows = {"lukas": R(60, 120)}
    data = {"decision.json": pd, "notice.json": {"at": AP.iso(NOW), "state": "none"}}
    expected = AP.can_use(p, F("lukas", rows, published=pd, notice=data["notice.json"], store_rev=7), "lukas")
    with patch.dict(os.environ), contextlib.ExitStack() as stack:
        os.environ.pop("RM_ACCOUNT_PLAN_FRAME", None)
        stack.enter_context(patch.object(AL, "read", return_value={}))
        stack.enter_context(patch.object(AL, "status_of", return_value={"live": "lukas"}))
        stack.enter_context(patch.object(AU, "read_now", return_value={"accounts": rows}))
        for name, result in (("live_detached_runs", []), ("read_markers", {}), ("switches", []),
                             ("load_state", {}), ("burn_now", None)):
            stack.enter_context(patch.object(ACT, name, return_value=result))
        stack.enter_context(patch.object(AP, "agy_reading", return_value=AP.reading(None, NOW)))
        reads = stack.enter_context(patch.object(AP, "read_json", side_effect=lambda path, default=None:
                                                data.get(Path(path).name, default)))
        store = stack.enter_context(patch.object(AP, "_store_read_plan", return_value={
            "ok": True, "plan": p, "store_rev": 7}))
        gather = stack.enter_context(patch.object(AP, "gather", wraps=AP.gather))
        series = stack.enter_context(patch.object(AP, "series_rows", return_value=[]))
        with contextlib.redirect_stdout(io.StringIO()) as out:
            rc = AP.run(["can-use"])
        check(n + ": cached answer is unchanged", (rc, out.getvalue().strip()) == expected, out.getvalue())
        notice_reads = sum(Path(c.args[0]).name == "notice.json" for c in reads.call_args_list)
        check(n + ": one store snapshot, one notice, no full gather or series", store.call_count == 1
              and notice_reads == 1 and gather.call_count == 0 and series.call_count == 0,
              (store.call_count, notice_reads, gather.call_count, series.call_count))
        # A changed store revision must invalidate the published permission.
        pd["store_rev"] = 6
        gather.reset_mock()
        AP.launch_gate(NOW)
        check(n + ": stale store revision falls back to a full decision", gather.call_count == 1, gather.call_count)


def t_scan_tick_reads_only_needed_fields():
    t_scan_tick_publishes_agy(measure_cost=True)


def t_scan_history_reads_only_owed_or_latest():
    n = "scan_history_reads_only_owed_or_latest"
    fresh()
    hp = AP.plan_dir() / "history.jsonl"
    with hp.open("a") as fh:
        for rev in range(2, 1002):
            fh.write(json.dumps({"rev": rev, "probe": "scan-history-cost", "after": {**BASE, "rev": rev},
                                 "ledger": "owed" if rev == 1001 else "none", "cmd": "fixture",
                                 "padding": "é" * (70000 if rev == 1001 else 0)}) + "\n")
        fh.write("invalid trailing record\n")
    with patch.object(AP, "history", wraps=AP.history) as hist:
        AP.flush_ledger(BASE)
        check(n + ": no item means zero history reads", hist.call_count == 0, hist.call_count)
        AP.write_atomic(AP.plan_dir() / "ledger_sent.json", {"rev": 1001})
        AP.flush_ledger({**BASE, "rev": 1001, "ledger_item": "fixture"})
        check(n + ": a fully sent revision means zero history reads", hist.call_count == 0, hist.call_count)
    size = hp.stat().st_size
    with patch.object(AP.json, "loads", wraps=json.loads) as loads:
        rev, p = AP.commit(lambda p: p, {"why": "history cost fixture", "create": True})
        parsed = sum("scan-history-cost" in str(c.args[0]) for c in loads.call_args_list)
    check(n + ": commit reads only the latest historical revision", parsed == 1, (parsed, size))
    check(n + ": revision never reuses history ahead of the store", rev == 1002 and p["rev"] == 1002, rev)
    full = AP.history()
    check(n + ": history for undo stays complete and ordered", len(full) == 1002
          and [r["rev"] for r in full] == list(range(1, 1003)), len(full))
    check(n + ": owed suffix has the same records as full history", AP.history(after_rev=1000) == full[-2:])
    from types import SimpleNamespace
    notes = []
    ing = SimpleNamespace(rimflow=lambda *a: (notes.append(a) or (0, "noted")), publish=lambda *a, **k: "published")
    AP.write_atomic(AP.plan_dir() / "ledger_sent.json", {"rev": 1000})
    with patch.dict(sys.modules, ledger_publish=ing):
        AP.flush_ledger({**p, "ledger_item": "fixture"})
    check(n + ": owed note survives and unowned revisions are marked sent", len(notes) == 1
          and "rev 1001" in notes[0][3] and AP.read_json(AP.plan_dir() / "ledger_sent.json")["rev"] == 1002, notes)


def t_scan_gather_retains_entry_readings():
    import account_live as AL
    import account_usage as AU
    n = "scan_gather_retains_entry_readings"
    p = copy.deepcopy(OPEN)
    p["steps"][AP.find_step(p, "steven")]["leave"] = "entry-10"
    at = NOW - 1200
    series = [{"source": "MEASURED", "account": "steven", "measured_at": AP.iso(at), "week_pct_used": 10}]
    with patch.dict(os.environ), contextlib.ExitStack() as stack:
        os.environ.pop("RM_ACCOUNT_PLAN_FRAME", None)
        stack.enter_context(patch.object(AP, "load_plan", return_value=(p, None)))
        stack.enter_context(patch.object(AL, "read", return_value={}))
        stack.enter_context(patch.object(AL, "status_of", return_value={"live": "lukas"}))
        stack.enter_context(patch.object(AU, "read_now", return_value={"accounts": FAR}))
        for name, result in (("live_detached_runs", []), ("read_markers", {}), ("load_state", {}), ("burn_now", None)):
            stack.enter_context(patch.object(ACT, name, return_value=result))
        stack.enter_context(patch.object(ACT, "switches", return_value=[{"ts": AP.iso(at), "to": "steven"}]))
        stack.enter_context(patch.object(AP, "series_rows", return_value=series))
        stack.enter_context(patch.object(AP, "gather_meters", return_value={}))
        stack.enter_context(patch.object(AP, "plan_store_rev", return_value=7))
        frame = AP.gather(NOW)
    check(n + ": frame carries the entry level used by relative leave lines", frame.get("entry") == {"steven": 90},
          frame.get("entry"))


def t_scan_push_machines_reuses_decision():
    n = "scan_push_machines_reuses_decision"
    pm = copy.deepcopy(BASE)
    pm["machines"] = {"box2": {"ssh": "box2-wsl"}, "box3": {"ssh": "box3-wsl"}, "box4": {"ssh": "box4-wsl"}}
    fresh(pm)
    rows = {"steven": R(50, 100), "system": R(80, 110), "lukas": R(60, 120)}
    f = F("lukas", rows, burn_h=2.0)
    accts = {"box2-wsl": ("lukas", None), "box3-wsl": ("steven", None), "box4-wsl": (None, "ssh timeout")}
    sent, switched = {}, []
    with patch.object(AP, "decide", wraps=AP.decide) as dec:
        out = AP.push_machines(
            pm, f, NOW,
            account_of=lambda ssh: accts[ssh],
            send=lambda ssh, nt: (sent.setdefault(ssh, nt) and False) or (True, ""),
            runs_of=lambda ssh: ([], None),
            switch=lambda ssh, name, nxt: (switched.append((ssh, name, nxt)) or (True, "ok")),
            kick=lambda ssh: (True, "kicked"),
        )
    check(n + ": one decide call per readable remote machine (none for unreadable)",
          dec.call_count == 2, dec.call_count)
    check(n + ": normal machine stays unswitched, ended machine switches, unreadable machine reports could-not-look",
          out["box2"]["ok"] and out["box2"]["state"] == "none" and "switch" not in out["box2"]
          and out["box3"]["ok"] and out["box3"]["state"] == "soft"
          and switched == [("box3-wsl", "box3", "system")]
          and out["box4"]["ok"] and sent["box4-wsl"].get("could_not_look") is True,
          (out, switched))
    nt_direct = AP.machine_notice(pm, f, "steven", NOW, "box3")
    sw_direct = AP.machine_switch(pm, f, NOW, "box3", pm["machines"]["box3"], "steven", nt_direct, {},
                                  lambda ssh: ([], None), lambda ssh, name, nxt: (True, "ok"))
    check(n + ": direct machine_notice and machine_switch callers still compute decide without d",
          nt_direct.get("account_end") is True and sw_direct and sw_direct.get("ok") is True and sw_direct.get("to") == "system",
          (nt_direct, sw_direct))


def t_scan_own_log_reads_only_window():
    n = "scan_own_log_reads_only_window"
    fresh()
    lp = AP.plan_dir() / "log.jsonl"
    now = AP.stamp("2026-12-10T12:00:00-08:00")          # Thursday; 2 weeks ago is Thu Nov 26 (Monday Nov 23)
    since = now - 2 * AP.WEEK
    mon_early = AP.stamp("2026-11-23T08:00:00-08:00")    # Monday of week_of(since), before `since`
    in_win = AP.stamp("2026-12-08T10:00:00-08:00")
    old_t0 = AP.stamp("2026-09-01T00:00:00-07:00")
    pad = "x" * 1000
    with lp.open("w") as fh:
        for i in range(1200):
            fh.write(json.dumps({"at": AP.iso(old_t0 + i * 300), "do": "normal", "runs": 0,
                                 "probe": "scan-log-old", "pad": pad}) + "\n")
        fh.write(json.dumps({"at": AP.iso(mon_early), "do": "switch", "runs": 2}) + "\n")
        fh.write(json.dumps({"at": AP.iso(mon_early + 300), "do": "soft", "runs": 1}) + "\n")
        fh.write(json.dumps({"at": AP.iso(mon_early + 600), "do": "normal", "runs": 0}) + "\n")
        fh.write(json.dumps({"at": AP.iso(in_win), "do": "switch", "runs": 3}) + "\n")
        fh.write("invalid trailing log line\n")
    size = lp.stat().st_size
    r1 = AP.stamp("2026-11-27T12:00:00-08:00")
    r2 = r1 + AP.WEEK
    series = [
        {"account": "lukas", "source": "MEASURED", "measured_at": AP.iso(r1 - 1800), "week_pct_used": 90, "week_resets_at": AP.iso(r1)},
        {"account": "lukas", "source": "MEASURED", "measured_at": AP.iso(r1 + 600), "week_pct_used": 10, "week_resets_at": AP.iso(r2)},
        {"account": "lukas", "source": "MEASURED", "measured_at": AP.iso(in_win), "week_pct_used": 20, "week_resets_at": AP.iso(r2 + AP.WEEK)},
    ]
    full = AP.own_log()
    want_sw, want_dk = AP.runs_at_switches(full), AP.dark_hours(full)
    f = {**F("lukas", FAR, now=now), "series": series, "switches": []}
    with patch.object(AP.json, "loads", wraps=json.loads) as loads:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = AP.measures_cmd(BASE, f, 2)
        old_parsed = sum("scan-log-old" in str(c.args[0]) for c in loads.call_args_list)
    out = buf.getvalue()
    check(n + ": measures_cmd reads only the tail window instead of all old log lines",
          rc == AP.OK and old_parsed <= 1, (rc, old_parsed, size))
    check(n + ": Monday passes before `since` in the earliest reported week stay counted",
          "2 live runs at the plan's 1 switches" in out and "3 live runs at the plan's 1 switches" in out
          and "0.2 h in which the pass refused a new run (3 passes; 0 of them with the runs unread)" in out, out)
    tail = AP.own_log(since=AP.stamp(AP.week_of(since) + "T00:00:00"))
    check(n + ": own_log(since) matches full log for every week in the window",
          AP.runs_at_switches(tail) == want_sw and AP.dark_hours(tail).get(AP.week_of(since)) == want_dk.get(AP.week_of(since)),
          (AP.runs_at_switches(tail), want_sw))
    check(n + ": own_log() with no since keeps all 1204 valid records in append order",
          len(full) == 1204 and full[0]["at"] == AP.iso(old_t0) and full[-1]["at"] == AP.iso(in_win), len(full))


def t_scan_cli_gathers_only_when_needed():
    import account_live as AL
    import account_usage as AU
    n = "scan_cli_gathers_only_when_needed"
    p = copy.deepcopy(BASE)
    p["accounts"]["agy"] = {"kind": "meter"}
    p["steps"].append({"name": "agy", "use": "agy", "leave": 10})
    fresh(p)
    frame_file = AP.plan_dir() / "frame.json"
    if frame_file.exists():
        frame_file.unlink()
    agy_ok = {**AP.reading(R(60, 48), NOW), "burn_h": 1.0}
    r1 = NOW - 3600
    series = [
        {"account": "lukas", "source": "MEASURED", "measured_at": AP.iso(r1 - 1800), "week_pct_used": 90, "week_resets_at": AP.iso(r1)},
        {"account": "lukas", "source": "MEASURED", "measured_at": AP.iso(r1 + 600), "week_pct_used": 10, "week_resets_at": AP.iso(r1 + AP.WEEK)},
    ]

    with patch.dict(os.environ), contextlib.ExitStack() as stack:
        os.environ.pop("RM_ACCOUNT_PLAN_FRAME", None)
        stack.enter_context(patch.object(AP, "load_plan", return_value=(p, None)))
        stack.enter_context(patch.object(AL, "read", return_value={}))
        stack.enter_context(patch.object(AL, "status_of", return_value={"live": "lukas"}))
        stack.enter_context(patch.object(AU, "read_now", return_value={"accounts": FAR}))
        for name, result in (("live_detached_runs", []), ("read_markers", {}), ("switches", []),
                             ("load_state", {}), ("burn_now", None)):
            stack.enter_context(patch.object(ACT, name, return_value=result))
        stack.enter_context(patch.object(AP, "plan_store_rev", return_value=7))
        agy = stack.enter_context(patch.object(AP, "agy_reading", return_value=agy_ok))
        codex = stack.enter_context(patch.object(AU, "read_codex_points", return_value={}))
        genai = stack.enter_context(patch.object(AU, "read_genai_status", return_value=["absent", None]))
        gather = stack.enter_context(patch.object(AP, "gather", wraps=AP.gather))
        srows = stack.enter_context(patch.object(AP, "series_rows", return_value=series))

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = AP.run(["can-use", "agy"])
        check(n + ": can-use agy answers yes without gather, slow probes, or frame.json write",
              rc == AP.OK and "yes: agy" in buf.getvalue() and gather.call_count == 0
              and codex.call_count == 0 and genai.call_count == 0 and agy.call_count == 1
              and not frame_file.exists(),
              (rc, buf.getvalue(), gather.call_count, codex.call_count, genai.call_count, agy.call_count, frame_file.exists()))

        srows.reset_mock()
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = AP.run(["measures", "--weeks", "2"])
        check(n + ": measures reads series.jsonl once instead of twice",
              rc == AP.OK and "ALLOWANCE ERASED" in buf.getvalue() and srows.call_count == 1,
              (rc, srows.call_count, buf.getvalue()[:120]))


def t_a_failed_switch_of_another_machine_is_asked_again_at_the_next_pass():
    """RIMMANDRAKE_AFTER_AN_ACCOUNT_SWITCH_THE_OTHER_MACHINE_AND_AN: on 2026-12-14 the pass switched SteveDesktop at
    10:25 AM PST, claude-account answered "could not stop Claude pids [...]; nothing switched", and the pass of 10:30
    said "not asked again yet": SteveDesktop stayed on the finished account, its three games without a driver, until a
    hand switch at 10:34 that went at once. Red reading: one switch asked in 10 min. Green: two."""
    n = "a_failed_switch_of_another_machine_is_asked_again_at_the_next_pass"
    pm = NEW()
    pm["machines"] = {"box2": {"ssh": "box2-wsl"}}
    end = {"steven": R(5, 20), "system": R(80, 110), "lukas": R(18, 120)}
    calls, answers = [], [(False, "claude-account: could not stop Claude pids [2257861]; nothing switched")] * 2 + [
        (True, "switched")]

    def sw(alias, name, acct):
        calls.append((alias, name, acct))
        return answers[len(calls) - 1]
    fresh(pm)

    def push(t):
        return AP.push_machines(pm, F("lukas", end), t, account_of=lambda a: ("steven", None),
                                send=lambda a, nt: (True, ""), runs_of=lambda a: (0, None), switch=sw,
                                readback=lambda a: ({"login": calls[-1][2], "route": None, "usable": False}, None))
    push(NOW)
    out = push(NOW + 300)
    check(n + ": a switch that failed is asked again at the next pass (red: once in 5 min)",
          len(calls) == 2 and calls[1] == calls[0], (calls, out))
    push(NOW + 600)
    check(n + ": after two failures in a row it waits SWITCH_RETRY_S (each try closes every Claude window there)",
          len(calls) == 2, calls)
    out = push(NOW + 300 + AP.SWITCH_RETRY_S)
    check(n + ": after SWITCH_RETRY_S it is asked again", len(calls) == 3 and "switched to" in out["box2"]["switch"],
          (calls, out))
    to = calls[0][2]
    nt = AP.machine_notice(pm, F("lukas", end), to, NOW + 900 + AP.SWITCH_RETRY_S, "box2")
    check(n + ": once on the account it was switched to, its notice lets runs start", nt["state"] == "none"
          and not nt["drain"] and not AP.notice_refusal(nt, NOW + 900 + AP.SWITCH_RETRY_S), nt)


def t_a_switch_is_recorded_only_after_its_login_is_read_back():
    """RIMMANDRAKE_SWITCH_STEVEDESKTOP_TO_LUKAS_AND_FIX_FALSE_RECORD: on 2026-12-21 at 14:00 PST the plan's switch of
    SteveDesktop wrote only its route (new processes on lukas) and recorded "switched to lukas"; `./acct status` said
    "on lukas; its last switch: switched to lukas", while its login and both Fleet windows stayed on system at 1% left.
    Red (the old code): the record says "switched to lukas" with the login never read. Green: the record carries the
    login read back, and "switched to X" only when that login is X."""
    n = "a_switch_is_recorded_only_after_its_login_is_read_back"
    end = {"steven": R(5, 20), "system": R(80, 110), "lukas": R(18, 120)}

    def push(pm, readback, t=NOW):
        return AP.push_machines(pm, F("lukas", end), t, account_of=lambda a: ("steven", None),
                                send=lambda a, nt: (True, ""), runs_of=lambda a: (0, None),
                                switch=lambda a, nm, acct: (True, "route: new Claude processes on box2 start on %s" % acct),
                                **({"readback": readback} if readback else {}))
    for case, rb, want in (
            ("a pass with no read-back seam (red on the old code: it said switched with nothing read)", None, "unread"),
            ("a route-only switch (login stays on the old account)",
             lambda nxt: (lambda a: ({"login": "steven", "route": nxt, "usable": True}, None)), "route"),
            ("a switch whose login is read back on the new account",
             lambda nxt: (lambda a: ({"login": nxt, "route": None, "usable": False}, None)), "login"),
            ("a switch whose login could not be read back", lambda nxt: (lambda a: (None, "ssh: timed out")), "unread"),
            ("a switch that did not take", lambda nxt: (lambda a: ({"login": "steven", "route": None, "usable": False},
                                                                     None)), "none")):
        pm = NEW()
        pm["machines"] = {"box2": {"ssh": "box2-wsl"}}
        fresh(pm)
        probe = push(pm, None)     # learns the account the plan switches to
        rec = AP.read_json(AP.plan_dir() / "machine.box2.json", {}).get("switch") or {}
        nxt = rec.get("to")
        fresh(pm)
        out = push(pm, rb(nxt) if rb else None)
        rec = AP.read_json(AP.plan_dir() / "machine.box2.json", {}).get("switch") or {}
        line = (out["box2"].get("switch") or "")
        rec_line = rec.get("line") or ""
        said = "switched to %s" % nxt
        if want == "login":
            phrases = (said,)
            good = nxt and rec.get("login") == nxt and rec.get("ok") is True
        elif want == "route":
            phrases = ("route set to %s" % nxt, "login stays steven")
            good = (nxt and said not in line and said not in rec_line
                    and rec.get("login") == "steven" and rec.get("ok") is True)
        elif want == "unread":
            phrases = ("NOT READ BACK",)
            good = nxt and said not in line and said not in rec_line and rec.get("login") is None
        else:
            phrases = ("did not take",)
            good = (nxt and said not in line and said not in rec_line
                    and rec.get("login") == "steven" and rec.get("ok") is False)
        good = good and all(p in line and p in rec_line for p in phrases)
        check(n + ": " + case, bool(good), (line, rec, probe["box2"].get("switch")))
        status = "\n".join(AP.machine_lines(pm, NOW + 60))
        check(n + ": the status line of " + case + " says what was read back",
              (said in status) == (want == "login") and all(p in status for p in phrases),
              status)

    # account_plan_machines.machine_readback: reads remote login + route (and reports login read failure)
    import account_live as AL
    import account_plan_machines as MS
    import probe_result as PR
    seen_targets = []
    with patch.object(AL, "read", side_effect=lambda target=None, timeout=None: (
            seen_targets.append(target) or PR.value({"live": "steven"}))), \
         patch.object(MS.subprocess, "run", return_value=subprocess.CompletedProcess(
             ["ssh"], 0, 'REMOTE_STEP {"ok": true, "route": {"account": "lukas"}, "usable": true}\n', "")):
        rb_ok, rb_why = MS.machine_readback("box2-wsl")
    check(n + ": machine_readback reads remote login, route, and usable flag",
          seen_targets == ["box2-wsl"] and rb_why is None
          and rb_ok == {"login": "steven", "route": "lukas", "usable": True}, (seen_targets, rb_ok, rb_why))
    with patch.object(AL, "read", return_value=PR.value({"live": "steven"})), \
         patch.object(MS.subprocess, "run", return_value=subprocess.CompletedProcess(
             ["ssh"], 0, 'REMOTE_STEP {"ok": true, "route": {"account": "lukas"}, "usable": false}\n', "")):
        rb_un, rb_why_un = MS.machine_readback("box2-wsl")
    check(n + ": machine_readback marks an unusable route usable=False",
          rb_why_un is None and rb_un == {"login": "steven", "route": "lukas", "usable": False}, (rb_un, rb_why_un))
    with patch.object(AL, "read", return_value=PR.value({"live": "steven"})), \
         patch.object(MS.subprocess, "run", return_value=subprocess.CompletedProcess(
             ["ssh"], 0, "not a remote step\n", "")):
        rb_bad, rb_why_bad = MS.machine_readback("box2-wsl")
    check(n + ": machine_readback falls back to route=None when the remote route step fails",
          rb_why_bad is None and rb_bad == {"login": "steven", "route": None, "usable": False}, (rb_bad, rb_why_bad))
    with patch.object(AL, "read", return_value=PR.could_not_look("ssh: timed out")):
        rb_fail, rb_why_fail = MS.machine_readback("box2-wsl")
    check(n + ": machine_readback reports a failed login read",
          rb_fail is None and "timed out" in (rb_why_fail or ""), (rb_fail, rb_why_fail))


def t_the_fleet_windows_leave_an_account_at_its_end_line():
    """RIMMANDRAKE_MOVE_FLEET_WINDOWS_OFF_AN_ACCOUNT_AT_ITS_END: on 2026-12-21 at 14:00 PST the plan switched
    SteveDesktop by its route only; its login and both Fleet windows (SteveDesktop-Server, SteveDesktop-Runner, which
    start with no route) stayed on system at 1% left for about 3 h. The Conductor's decision: when the plan leaves an
    account because it is at its end line, every Fleet window still on that login moves too (`claude-account use`),
    and the move is done only when the login reads back on the new account; a route-only switch for another reason
    moves no window. Red (the old code): no Fleet act at all (push_machines has no `fleet` seam)."""
    n = "the_fleet_windows_leave_an_account_at_its_end_line"
    end = {"steven": R(5, 20), "system": R(80, 110), "lukas": R(18, 120)}

    def world(login, runs=0, takes=True):
        w = {"login": login, "route": None, "fleet": [], "orders": [], "stops": [], "runs": runs}

        def switch(a, nm, acct):
            w["route"] = acct
            return True, "route: new Claude processes on box2 start on %s" % acct

        def fleet(a, nm, acct):
            w["fleet"].append(acct)
            if takes:
                w["login"] = acct
            return True, "claude-account use %s: Fleet relaunched" % acct

        def order(a, u, t):
            w["orders"].append((list(u or []), t))
            return True, "ordered"

        def stop(a, u, why):
            w["stops"].append((list(u or []), why))
            return True, "stopped"

        w["seams"] = dict(send=lambda a, nt: (True, ""), runs_of=lambda a: (w["runs"], None), switch=switch,
                          fleet=fleet, readback=lambda a: ({"login": w["login"], "route": w["route"], "usable": True},
                                                           None),
                          order=order, stop=stop)
        return w

    def push(pm, w, account, t=NOW, rows=None):
        try:
            return AP.push_machines(pm, F("lukas", rows or end), t, account_of=lambda a: (account, None), **w["seams"])
        except TypeError as e:
            return {"box2": {"line": "TypeError: %s" % e}}

    def rec():
        return AP.read_json(AP.plan_dir() / "machine.box2.json", {})

    def new_world():
        pm = NEW()
        pm["machines"] = {"box2": {"ssh": "box2-wsl"}}
        fresh(pm)
        return pm

    # a route-only switch off steven at its end line: the Fleet windows on the steven login move in the same pass
    pm, w = new_world(), world("steven")
    out = push(pm, w, "steven")
    r = rec()
    nxt = (r.get("switch") or {}).get("to")
    check(n + ": a route-only switch off an account at its end line moves the Fleet windows to the route account",
          bool(nxt) and w["fleet"] == [nxt] and w["route"] == nxt, (w["fleet"], w["route"], out["box2"]))
    check(n + ": the move is recorded as the switch only once the login reads back on " + str(nxt),
          bool(nxt) and r["switch"].get("login") == nxt and r["switch"].get("ok") is True
          and ("switched to %s" % nxt) in (r["switch"].get("line") or "") and not r.get("fleet"), r)
    status = "\n".join(AP.machine_lines(pm, NOW + 60))
    check(n + ": the status line says the Fleet windows moved", "the Fleet windows: switched to %s" % nxt in status,
          status)

    # the incident's shape: a pass after a route-only switch, the machine read as its route account, the login stays on
    # steven at its end line
    pm = new_world()
    w = world("steven")
    w["route"] = "lukas"
    AP.write_atomic(AP.plan_dir() / "machine.box2.json", {"switch": {
        "to": "lukas", "at": AP.iso(NOW - 3 * 3600), "ok": True, "end": None, "fails": 0, "login": "steven",
        "route": "lukas", "line": "route set to lukas (read back): ... the login stays steven"}})
    out = push(pm, w, "lukas")
    check(n + ": a pass after a route-only switch moves the Fleet windows still on an account at its end line",
          w["fleet"] == ["lukas"] and (rec().get("switch") or {}).get("login") == "lukas", (w["fleet"], out["box2"]))
    out = push(pm, w, "lukas", NOW + 600)
    check(n + ": the next pass moves nothing more", w["fleet"] == ["lukas"], (w["fleet"], out["box2"]))

    # a route-only switch whose old login is not at its end line: no window moves (the 2026-12-20 ruling)
    pm = new_world()
    w = world("system")
    w["route"] = "lukas"
    AP.write_atomic(AP.plan_dir() / "machine.box2.json", {"switch": {
        "to": "lukas", "at": AP.iso(NOW - 3600), "ok": True, "end": None, "fails": 0, "login": "system",
        "route": "lukas", "line": "route set to lukas (read back): ... the login stays system"}})
    out = push(pm, w, "lukas", rows={"steven": R(90, 100), "system": R(80, 110), "lukas": R(60, 120)})
    check(n + ": a route-only switch off an account above its line moves no window", w["fleet"] == []
          and "fleet" not in out["box2"], (w["fleet"], out["box2"]))

    # a route-only switch off a draining account ABOVE its leave line (past its when window: drain=True, account_end=False)
    pm_win = copy.deepcopy(BASE)
    pm_win["machines"] = {"box2": {"ssh": "box2-wsl"}}
    fresh(pm_win)
    w = world("steven")
    past = {"steven": R(70, 100), "system": R(80, 110), "lukas": R(60, 120)}
    nt_past = AP.machine_notice(pm_win, F("lukas", past), "steven", NOW, "box2")
    out = push(pm_win, w, "steven", rows=past)
    check(n + ": a route-only switch past a when window (drain=True, above leave line) moves no Fleet window",
          nt_past.get("drain") is True and not nt_past.get("account_end")
          and w["route"] not in (None, "steven") and w["login"] == "steven"
          and w["fleet"] == [] and "fleet" not in out["box2"],
          (nt_past, w["route"], w["login"], w["fleet"], out["box2"]))

    # the act answers but the login reads back on the old account: no switch recorded, asked again as a failed switch
    pm, w = new_world(), world("steven", takes=False)
    out = push(pm, w, "steven")
    r = rec()
    nxt = (r.get("switch") or {}).get("to")
    fr = (r.get("fleet") or {}).get("switch") or {}
    check(n + ": a Fleet move whose login stays old is a failed move, never \"switched\"",
          bool(nxt) and w["fleet"] == [nxt] and fr.get("ok") is False and "did not take" in (fr.get("line") or "")
          and ("switched to %s" % nxt) not in (r["switch"].get("line") or ""), (r, out["box2"]))
    push(pm, w, "lukas", NOW + 600)
    check(n + ": a failed Fleet move is asked again at the next pass", w["fleet"] == [nxt, nxt], w["fleet"])

    # live helper runs there after the route switch: save order first, write-now stop at machine_bound_s, then move after grace
    pm = new_world()
    w = world("steven", runs=["rm-detached-x"])
    w["route"] = "lukas"
    AP.write_atomic(AP.plan_dir() / "machine.box2.json", {"switch": {
        "to": "lukas", "at": AP.iso(NOW - 600), "ok": True, "end": None, "fails": 0, "login": "steven",
        "route": "lukas", "line": "route set to lukas (read back): ... the login stays steven"}})
    rows_at = lambda t: {"steven": R(5, 20, now=t), "system": R(80, 110, now=t), "lukas": R(18, 120, now=t)}  # noqa: E731
    out = push(pm, w, "lukas", t=NOW, rows=rows_at(NOW))
    check(n + ": with live runs there the Fleet move waits and sends one save order",
          w["fleet"] == [] and "waits" in (out["box2"].get("fleet") or "")
          and len(w["orders"]) == 1 and w["orders"][0][0] == ["rm-detached-x"]
          and "ACCOUNT END" in w["orders"][0][1] and w["stops"] == [],
          (w["fleet"], w["orders"], w["stops"], out["box2"]))
    bound = pm["numbers"]["rescue"]["drain_h"] * 3600
    t_stop = NOW + bound
    out_stop = push(pm, w, "lukas", t=t_stop, rows=rows_at(t_stop))
    check(n + ": at machine_bound_s a run still live gets one write-now stop before the Fleet move",
          len(w["orders"]) == 1 and len(w["stops"]) == 1 and w["stops"][0][0] == ["rm-detached-x"]
          and "steven" in w["stops"][0][1] and w["fleet"] == [],
          (w["orders"], w["stops"], w["fleet"], out_stop["box2"]))
    t_move = t_stop + AP.stop_grace_s()
    out_move = push(pm, w, "lukas", t=t_move, rows=rows_at(t_move))
    r_move = rec()
    check(n + ": after stop_grace_s() the Fleet move runs once and records the login read-back",
          w["fleet"] == ["lukas"] and len(w["stops"]) == 1
          and (r_move.get("switch") or {}).get("login") == "lukas"
          and (r_move.get("switch") or {}).get("ok") is True
          and "switched to lukas" in ((r_move.get("switch") or {}).get("line") or "")
          and not r_move.get("fleet"),
          (w["fleet"], r_move, out_move["box2"]))

    # account_plan_machines.fleet_machine: calls `claude-account use <acct> --confirm <name>` with stdin=DEVNULL
    import account_plan_machines as MS
    seen_fleet = []

    def fake_fleet_run(argv, **kw):
        seen_fleet.append((argv, kw))
        return subprocess.CompletedProcess(argv, 0, "Fleet relaunched\n", "")

    with patch.object(MS.subprocess, "run", side_effect=fake_fleet_run):
        ok_fl, words_fl = MS.fleet_machine("box2-wsl", "box2", "lukas")
    check(n + ": fleet_machine runs `claude-account use <acct> --confirm <name>` with stdin=DEVNULL",
          ok_fl is True and words_fl == "Fleet relaunched" and len(seen_fleet) == 1
          and seen_fleet[0][0][-2] == "box2-wsl"
          and "claude-account use lukas --confirm box2" in seen_fleet[0][0][-1]
          and seen_fleet[0][1].get("stdin") == subprocess.DEVNULL,
          (ok_fl, words_fl, seen_fleet))
    with patch.object(MS.subprocess, "run", return_value=subprocess.CompletedProcess(["ssh"], 1, "", "could not stop pids\n")):
        ok_fl_err, words_fl_err = MS.fleet_machine("box2-wsl", "box2", "lukas")
    check(n + ": fleet_machine reports failure on non-zero exit",
          ok_fl_err is False and "could not stop pids" in words_fl_err, (ok_fl_err, words_fl_err))
    with patch.object(MS.subprocess, "run", side_effect=OSError("no route")):
        ok_fl_exc, words_fl_exc = MS.fleet_machine("box2-wsl", "box2", "lukas")
    check(n + ": fleet_machine catches subprocess errors and returns False with the cause",
          ok_fl_exc is False and "OSError: no route" in words_fl_exc, (ok_fl_exc, words_fl_exc))


def t_status_on_a_following_machine_says_its_notice():
    """RIMMANDRAKE_AFTER_AN_ACCOUNT_SWITCH_THE_OTHER_MACHINE_AND_AN: on 2026-12-14 at 10:35 AM PST SteveDesktop's
    notice from Archmagi read state none (steven at 97%) and `./acct can-use` there said yes, while `./acct status` there
    printed "NOW   STOP: no account can take over (...); steven at ?% is finished" from its own unmeasured readings,
    and the Conductor read a stop. Red: the NOW line is the local decision. Green: the NOW line is the gate's answer."""
    n = "status_on_a_following_machine_says_its_notice"
    fresh()
    out = Path(os.environ["RM_SWITCH_PLAN_DIR"])
    out.mkdir(parents=True, exist_ok=True)
    nt = {"state": "none", "since": AP.iso(NOW - 60), "at": AP.iso(NOW - 60), "account": "steven", "line": 2,
          "pct_left": 97.0, "message": "", "why": "steven live at 97%", "drain": False, "account_end": False,
          "switch_pending": False, "warning": None, "machine": "box2", "follows": "Archmagi"}
    (out / "notice.json").write_text(json.dumps(nt))
    (out / "follows.json").write_text(json.dumps({"of": "Archmagi", "at": nt["at"]}))
    try:
        rc, text = acct("status", frame=F("steven", {"steven": R(None, 20, src="UNMEASURED"),
                                                     "system": R(None, 110, src="UNMEASURED"),
                                                     "lukas": R(None, 120, src="UNMEASURED")}))
        first = text.splitlines()[0] if text else ""
        check(n + ": the NOW line is the notice's answer, named as from the deciding machine",
              first.startswith("NOW") and "Archmagi" in first and "refuses nothing" in first, first)
        here = next((ln for ln in text.splitlines()[1:] if ln.startswith("HERE")), "")
        check(n + ": HERE names the local STOP and distinguishes it from the plan",
              "STOP" in here and "not the plan's decision" in here, text[:400])
        check(n + ": the machine's own decision is not printed as NOW", not any(
            ln.startswith("NOW") and "STOP" in ln for ln in text.splitlines()), text[:400])
    finally:
        for x in ("notice.json", "follows.json"):
            (out / x).unlink(missing_ok=True)


def t_scan_machine_switch_handles_unmeasured_stop():
    n = "scan_machine_switch_handles_unmeasured_stop"
    pw = copy.deepcopy(BASE)
    pw["steps"][AP.find_step(pw, "steven")]["when"] = "clock < 00:00"    # steven past its step window (rl is None)
    pw["machines"] = {"box2": {"ssh": "box2-wsl"}}
    fresh(pw)
    # steven is unmeasured with last_left=None; system can take over
    rows = {"system": R(80, 110), "lukas": R(60, 120)}
    f = F("lukas", rows, burn_h=2.0)
    nt = AP.machine_notice(pw, f, "steven", NOW, "box2")
    prev = {"end": {"account": "steven", "since": AP.iso(NOW - 3 * 3600), "ordered_at": AP.iso(NOW - 3 * 3600)}}
    stops = []
    try:
        sw = AP.machine_switch(
            pw, f, NOW, "box2", pw["machines"]["box2"], "steven", nt, prev,
            runs_of=lambda ssh: (["rm-detached-1.service"], None),
            switch=lambda ssh, name, nxt: (True, "ok"),
            order=lambda ssh, units, text: (True, "ordered"),
            stop=lambda ssh, units, why: (stops.append((ssh, units, why)) or (True, "stopped")),
        )
    except TypeError as exc:
        check(n + ": past-window unmeasured stop does not crash on round(None)", False, repr(exc))
    else:
        check(n + ": past-window unmeasured stop issues write-now stop with ?% left",
              len(stops) == 1 and "?% left" in stops[0][2] and sw and sw.get("end", {}).get("stopped_at") == AP.iso(NOW),
              (stops, sw))


def t_a_copied_clock_time_never_blocks_the_ledger():
    """An order whose words hold a clock time goes to the ledger with the time marked as copied, and the orders after it
    follow. One refused note held 31 orders back from 2026-12-15 to 2026-12-28."""
    from types import SimpleNamespace
    import clock_times as CT
    n = "a-copied-clock-time-never-blocks-the-ledger"
    fresh()
    rows = [{"rev": 1, "ledger": "owed", "cmd": "./acct line x 15 --why read at 1:57 PM PST: 22% left", "owner_said": "at 2:10 PM PST"},
            {"rev": 2, "ledger": "owed", "cmd": "./acct line x 40", "owner_said": "lower it"}]
    notes = []

    def rimflow(*a):                                    # the ledger's own form check, on the text it is given
        if CT.unmarked(a[3]):
            return 2, "REFUSED (form)"
        notes.append(a[3])
        return 0, "noted"
    ing = SimpleNamespace(rimflow=rimflow, publish=lambda *a, **k: "published")
    with patch.object(AP, "history", lambda after_rev=0: [r for r in rows if r["rev"] > after_rev]), \
         patch.dict(sys.modules, ledger_publish=ing):
        AP.flush_ledger({**BASE, "rev": 2, "ledger_item": "fixture"})
    check(n + ": both orders are written, in order", ["rev 1:" in notes[0], "rev 2:" in notes[1]] == [True, True]
          if len(notes) == 2 else False, notes)
    check(n + ": the words stand as typed beside the marker", notes and "read at 1:57 PM PST [UNMEASURED: copied]: 22% left"
          in notes[0] and "at 2:10 PM PST [UNMEASURED: copied]" in notes[0], notes)
    check(n + ": nothing stays owed", AP.read_json(AP.plan_dir() / "ledger_sent.json", {}).get("rev") == 2)


def t_scan_flush_ledger_isolates_progress_write_error():
    n = "scan_flush_ledger_isolates_progress_write_error"
    fresh()
    err = io.StringIO()
    with patch.object(AP, "history", return_value=[]), \
         patch.object(AP, "write_atomic", side_effect=OSError("disk full")), \
         contextlib.redirect_stderr(err):
        try:
            AP.flush_ledger({**BASE, "rev": 5, "ledger_item": "fixture"})
        except OSError as exc:
            check(n + ": flush_ledger never raises when ledger_sent.json write fails", False, repr(exc))
        else:
            check(n + ": flush_ledger isolates write error and logs to stderr",
                  "ledger notes not written: OSError: disk full" in err.getvalue(), err.getvalue())


def t_a_cached_codex_reading_is_aged_when_read():
    """The timed pass's codex reading (frame.json) carries its age at the pass; a later read gives its age now. On
    SteveDesktop 2026-12-17 `./acct status` showed a reading of 88 h before as "100% left [measured, 11 min old]" while
    the meter read 8% (RIMMANDRAKE_FIX_NIGHTLY_DOOR_C00D1C47F2165)."""
    d = Path(os.environ["RM_ACCOUNT_PLAN_DIR"])
    d.mkdir(parents=True, exist_ok=True)
    at = NOW - 88 * 3600
    row = {"left": 100.0, "ok": True, "state": "MEASURED", "reset": NOW + 79 * 3600, "reset_passed": False,
           "age_min": 11.0, "last_left": 100.0, "why": "", "burn_h": 0.0, "read_at": at}
    keep, frame = os.environ.pop("RM_ACCOUNT_PLAN_FRAME", None), d / "frame.json"
    old = frame.read_bytes() if frame.exists() else None
    try:
        frame.write_text(json.dumps({"codex": row, "genai": [], "at": at}))
        got = AP.gather_meters(NOW, None)["codex"]
        check("a-cached-codex-reading-is-aged-when-read: 88 h after the pass the row is 88 h + 11 min old",
              got.get("age_min") == round(11.0 + 88 * 60, 1), got.get("age_min"))
        legacy = {k: v for k, v in row.items() if k != "read_at"}
        frame.write_text(json.dumps({"codex": legacy, "genai": [], "at": at}))
        got_legacy = AP.gather_meters(NOW, None)["codex"]
        check("a-cached-codex-reading-is-aged-when-read: a cached row without read_at still ages from frame.at",
              got_legacy.get("age_min") == round(11.0 + 88 * 60, 1), got_legacy.get("age_min"))
        unmeasured = {**AP.reading(None, at), "burn_h": None}
        frame.write_text(json.dumps({"codex": unmeasured, "genai": [], "at": at}))
        got_unm = AP.gather_meters(NOW, None)["codex"]
        check("a-cached-codex-reading-is-aged-when-read: an unmeasured cached row (age_min None) stays unmeasured without error",
              got_unm.get("age_min") is None and got_unm.get("ok") is False, got_unm)
    finally:
        if keep is not None:
            os.environ["RM_ACCOUNT_PLAN_FRAME"] = keep
        if old is None:
            frame.unlink()
        else:
            frame.write_bytes(old)


def t_can_use_is_the_one_answer_for_a_new_run():
    n = "can_use_is_the_one_answer_for_a_new_run"
    p = NEW()
    rc, text = AP.can_use(p, F("lukas", LVL), "lukas")
    check(n + ": the live account above its line, no notice: yes", rc == AP.OK and text.startswith("yes"), text)
    rc, text = AP.can_use(p, F("lukas", LVL), "steven")
    check(n + ": an account that is not live on this machine: NO, and the line names the live one",
          rc == AP.NO and "lukas is" in text, text)
    rc, text = AP.can_use(p, F(None, LVL, live_why="the switcher is silent"), "lukas")
    check(n + ": the live account unknown: COULD NOT LOOK, never yes", rc == AP.COULD_NOT_LOOK and "COULD NOT LOOK" in text, text)
    rc, text = AP.can_use(p, F("lukas", LVL, notice=NT("stop")), "lukas")
    check(n + ": the actuator's fresh stop notice: NO", rc == AP.NO and "stopped" in text, text)
    rc, text = AP.can_use(p, F("lukas", LVL, notice=NT("soft", drain=True)), "lukas")
    check(n + ": the actuator's fresh drain notice: NO", rc == AP.NO and "draining" in text, text)
    rc, text = AP.can_use(p, F("lukas", LVL, notice=NT("soft", drain=True, age_s=21 * 60)), "lukas")
    check(n + ": a drain notice older than 20 min refuses nothing: the plan decides now", rc == AP.OK and "decided now" in text, text)
    rc, text = AP.can_use(p, F("lukas", LVL, notice=NT("none", warning="ACCOUNT WARNING, not a stop")), "lukas")
    check(n + ": the warning zone's notice refuses nothing", rc == AP.OK, text)
    zone = {**LVL, "lukas": R(2, 120)}
    d = AP.decide(p, F("lukas", zone))
    rc, text = AP.can_use(p, F("lukas", zone), "lukas")
    check(n + ": inside the warning zone a new run starts", d.get("warning") and rc == AP.OK, (d, text))
    line = {**LVL, "lukas": R(1, 120)}
    rc, text = AP.can_use(p, F("lukas", line, runs=RUN), "lukas")
    check(n + ": at its line with a run live (decided now): NO, with the reason line", rc == AP.NO and "line" in text, text)
    near = {**LVL, "lukas": R(4, 120, age=30.0)}
    rc, text = AP.can_use(p, F("lukas", near, runs=RUN), "lukas")
    check(n + ": a level not confirmed near the line, decided now: NO", rc == AP.NO and "confirm" in text, text)
    pub = {"at": AP.iso(NOW - 120), "shadow": False, "rev": p.get("rev"), "account": "lukas", "do": "normal",
           "why": "lukas live at 4%: it stays (the pass read it after its poll)"}
    rc, text = AP.can_use(p, F("lukas", near, runs=RUN, published=pub), "lukas")
    check(n + ": the decision that the last pass published is the answer while it is fresh", rc == AP.OK and "the pass of" in text, text)
    rc, text = AP.can_use(p, F("lukas", LVL, published={**pub, "do": "soft", "why": "planted soft"}), "lukas")
    check(n + ": a published soft decision: NO", rc == AP.NO and "planted soft" in text, text)
    rc, text = AP.can_use(p, F("lukas", near, runs=RUN, published={**pub, "at": AP.iso(NOW - 21 * 60)}), "lukas")
    check(n + ": a published decision older than 20 min is not the answer", rc == AP.NO and "decided now" in text, text)
    rc, text = AP.can_use(p, F("lukas", near, runs=RUN, published={**pub, "account": "steven"}), "lukas")
    check(n + ": nor one for another account", rc == AP.NO, text)
    rc, text = AP.can_use(p, F("lukas", near, runs=RUN, published={**pub, "shadow": True}), "lukas")
    check(n + ": nor a shadow pass's", rc == AP.NO, text)
    rc, text = AP.can_use(p, F("lukas", near, runs=RUN, published={**pub, "rev": 999}), "lukas")
    check(n + ": nor one of another plan revision (a write binds at the next read)", rc == AP.NO, text)
    rc, text = AP.can_use(copy.deepcopy(OPEN), F("lukas", line, runs=RUN, notice=NT("soft", drain=True)), "lukas")
    check(n + ": the actuator's fresh notice of a drain refuses", rc == AP.NO and "draining" in text, text)
    fresh(NEW(), F("lukas", line, runs=RUN))
    rc, text = acct("can-use")
    check(n + ": `./acct can-use` with no account asks for the live account of this machine: exit 1 at its line",
          rc == AP.NO and text.startswith("NO"), (rc, text))
    rc, text = acct("can-use", frame=F("lukas", LVL))
    check(n + ": and exit 0 above it", rc == AP.OK and text.startswith("yes"), (rc, text))
    import detached_helper as DH
    (TMP / "frame.json").write_text(json.dumps(F(None, LVL, live_why="the switcher is silent")))
    rc, text, role = AP.launch_gate(NOW)
    check(n + ": on the deciding machine a gate that cannot look says so (exit 2) and its launcher refuses nothing",
          rc == AP.COULD_NOT_LOOK and role == "decider" and DH.drain_refusal(NOW, {}, None) is None, (rc, text, role))
    (TMP / "frame.json").write_text(json.dumps(F("lukas", line, runs=RUN)))
    r = DH.drain_refusal(NOW, {}, None)
    check(n + ": the launcher refuses a new run at the line, with the gate's mark and the reason",
          bool(r) and r.startswith("refused: ACCOUNT GATE (./acct can-use): ") and "line" in r, r)
    check(n + ": the launcher's gate has no notice reader of its own (one definition)",
          "notice_refusal" in Path(DH.__file__).read_text() and '"draining"' not in Path(DH.__file__).read_text())


def main():
    for t in (t_a_copied_clock_time_never_blocks_the_ledger, t_a_switch_is_recorded_only_after_its_login_is_read_back, t_the_fleet_windows_leave_an_account_at_its_end_line, t_scan_flush_ledger_isolates_progress_write_error, t_scan_machine_switch_handles_unmeasured_stop, t_scan_cli_gathers_only_when_needed, t_scan_own_log_reads_only_window, t_scan_push_machines_reuses_decision, t_scan_gather_retains_entry_readings, t_scan_history_reads_only_owed_or_latest, t_scan_tick_reads_only_needed_fields, t_scan_launch_gate_uses_fresh_decision, t_scan_requested_target_outside_choices, t_scan_tick_publishes_agy, t_scan_named_gate_keeps_its_target, t_live_account_stays_until_its_own_line, t_order_only_answers_which_account_is_next,
              t_no_start_is_refused_for_a_preference, t_a_rescue_switch_needs_points_worth_a_switch,
              t_a_rescue_switch_waits_for_no_live_run, t_an_unknown_burn_never_causes_a_switch,
              t_a_hand_switch_is_respected, t_the_reason_is_one_checkable_line, t_the_forecast_is_the_pick,
              t_no_marker_decides, t_an_account_left_at_its_line_is_no_target, t_a_refilled_account_is_a_target_at_once,
              t_unknown_never_gives_permission, t_the_last_account_waits_at_its_wait_floor,
              t_an_unread_account_is_no_reason_to_stop_the_fleet,
              t_a_protected_line_can_keep_a_named_window_alive,
              t_a_level_not_confirmed_near_the_line_refuses_starts, t_a_level_not_read_is_no_pending_switch,
              t_a_rescue_drain_in_flight_goes_on, t_an_account_end_drain_ends_at_its_bound,
              t_a_stopped_fleet_switches_when_an_account_refills,
              t_a_failed_switch_off_an_account_above_its_line_stops_nothing,
              t_an_account_outside_the_plan_is_left_alone, t_a_reserved_account_burn_is_not_the_fleets, t_a_held_account_drains_by_its_own_burn_in_the_week_ahead, t_a_step_that_is_not_alive_says_so,
              t_one_file_binds_at_the_next_read, t_a_bad_write_keeps_the_old_plan, t_two_writers_lose_no_change,
              t_every_write_has_an_undo, t_every_step_flag_changes_its_field_or_is_refused,
              t_a_write_that_changes_nothing_says_no_change, t_a_write_is_never_refused_for_a_missing_flag,
              t_a_hold_needs_an_end_and_ends_by_itself, t_a_request_is_done_by_the_switchers_log, t_whatif_writes_nothing,
              t_the_four_answers_stay_apart, t_every_account_is_listed_as_left, t_status_reads_no_slow_source,
              t_the_tool_never_touches_a_credential, t_burn_mode_enters_on_measured_allowance_at_risk,
              t_burn_mode_never_counts_under_a_leave_line, t_burn_mode_does_not_raise_on_a_loaded_machine,
              t_burn_mode_ends_at_the_reset, t_burn_mode_reads_a_passed_reset_as_unmeasured,
              t_the_reset_day_rule_is_plan_data,
              t_a_dated_line_overrides_the_default_reset_day_line, t_measured_short_window_exhaustion_refuses_a_new_run,
              t_measures_count_erased_points_and_switches,
              t_tick_drives_the_actuator, t_a_level_near_the_line_is_read_before_it_goes_old,
              t_a_soft_unread_level_is_polled_at_each_pass, t_the_account_burns_to_its_line, t_a_dry_pass_acts_on_nothing, t_a_hold_makes_the_pass_passive,
              t_the_pass_reads_an_unknown_account_again, t_the_pass_always_has_rules, t_the_act_is_the_actuators,
             
              t_census_lent_account_window_and_leave_line, t_census_fixed_priority_order, t_census_set_floor_and_leave_line,
              t_census_hold_with_why_and_end, t_census_one_week_allowance_ends_at_reset,
              t_census_leave_line_relative_to_entry_level, t_census_pin_account_now_plan_does_not_fight,
              t_census_temporary_order_and_line_until_reset, t_census_line_by_time_of_day,
              t_census_switch_now_when_no_run_is_live, t_census_use_until_pct_then_next,
              t_census_reorder_and_lower_line_until_reset, t_census_no_rule_lives_in_prose,
              t_census_set_warn_and_emergency_numbers, t_census_refill_is_seen_from_the_meter_no_marker,
              t_census_codex_leave_line_in_the_same_plan, t_status_shows_pool_pace_not_sets_it,
              t_fault_stale_marker_kept_a_refilled_account_out, t_fault_forecast_disagreed_with_the_pick,
              t_fault_preference_switch_drained_at_eighteen_percent, t_fault_plan_change_needed_edit_publish_pull,
              t_fault_hand_hold_six_seconds_before_a_pass, t_fault_stop_and_undo_crossed,
              t_fault_met_request_never_refires,
              t_a_carried_run_goes_until_the_line,
              t_each_machine_on_the_account_gets_its_decision, t_a_machine_at_its_end_is_switched_when_its_runs_end,
              t_a_failed_switch_of_another_machine_is_asked_again_at_the_next_pass,
              t_status_on_a_following_machine_says_its_notice,
              t_a_machine_at_its_end_orders_its_runs_to_save, t_a_machine_at_its_end_stops_a_run_that_does_not_end,
              t_a_push_that_fails_leaves_the_pass_whole,
              t_a_following_machine_that_cannot_look_refuses, t_readers_take_the_rules_through_one_door,
              t_the_allocator_raises_its_pace_to_the_target_burn, t_codex_door_asks_the_plan,
              t_status_and_help_are_the_operators_page,
              t_ls_the_live_plan_replays_pass_for_pass, t_ls_hold_and_ramp_give_the_line_of_the_moment,
              t_ls_a_point_at_the_reset_is_its_end, t_ls_a_point_past_the_reset_is_dropped_and_said,
              t_ls_an_unreadable_schedule_uses_its_highest_percent, t_ls_a_schedule_is_set_in_one_line,
              t_ls_a_schedule_is_the_same_write_by_step_set_and_set,
              t_ls_a_bad_schedule_is_refused_at_the_command, t_ls_a_flat_line_clears_the_schedule,
              t_ls_a_schedule_replaces_the_reset_day_rule, t_ls_every_reader_gets_the_line_from_one_function,
              t_ls_the_week_ahead_follows_the_schedule, t_ls_status_plan_forecast_show_the_schedule,
              t_ls_measures_count_the_reserve, t_ls_a_reset_read_a_week_ahead_is_the_week_start,
              t_plan_lists_no_step_that_has_ended, t_the_pass_takes_ended_steps_out_of_the_plan,
              t_a_share_is_kept_for_kinds_of_work_by_a_field, t_a_field_that_a_reader_does_not_know_blinds_no_gate, t_limits_show_each_refusal_of_the_gate,
              t_limits_say_where_each_account_is_live, t_limits_name_each_limit_in_force, t_a_limit_that_cannot_be_read_is_said, t_readings_say_when_a_run_saves,
              t_a_cached_codex_reading_is_aged_when_read,
                 t_can_use_is_the_one_answer_for_a_new_run):
        try:
            t()
        except Exception as e:  # noqa: BLE001  a check that broke is a FAIL of its promise, by name
            import traceback
            check(t.__name__[2:] + ": the check itself broke", False, "%s: %s | %s" % (
                type(e).__name__, e, traceback.format_exc().strip().splitlines()[-3:]))
    print("\n%s: %d FAIL" % ("selftest_account_plan", len(FAILS)))
    for f in FAILS:
        print("  FAIL " + f)
    return 1 if FAILS else 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["--write-golden"]:
        write_golden(sys.argv[2])
        sys.exit(0)
    sys.exit(main())
