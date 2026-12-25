#!/usr/bin/env python3
"""selftest_ops_watch_fleet_unserved.py — the Claude accounts alarm when the plan's own week ahead finds no account for
some of the burn before the first refill (OP-20261225T1515Z, accounts.fleet_unserved_pts), not when one account's own
runway reads under 1.

The one-account reading held incident accounts-20261123022952 open from 2026-11-22: the plan spends one account first
on purpose, so that account's runway reads under 1 while the pool has room. The danger the user named (2026-12-24,
"We have to survive until Wednesday's normal reset") is burn that finds no account before a refill.

Real ops_watch, account_plan.week_ahead and ops_watch.run_alarms; the plan is the settings fixture's with its steps
set per case, the meter rows and the reader's series are made here.

    python3 src/RimMandrake/Utils/selftest_ops_watch_fleet_unserved.py
"""
import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIXTURES = HERE.parent / "rimflow/fixtures/settings"
TMP = Path(tempfile.mkdtemp(prefix="selftest_fleet_unserved_"))
os.environ["RM_ACCOUNT_USAGE_DIR"] = str(TMP)
os.environ["RM_OPS_WATCH_DIR"] = str(TMP / "ops")
os.environ["RM_ACCOUNTS_DIR"] = str(TMP / "accounts")          # account_actuator's switch log: never the machine's
os.environ["RM_SWITCH_PLAN_DIR"] = str(TMP / "switch_plan")    # and its notice
os.environ["RM_ACCOUNT_PLAN_SERIES"] = str(TMP / "series.jsonl")
sys.path.insert(0, str(HERE))
import account_plan as AP  # noqa: E402
import account_usage as AU  # noqa: E402
import ops_watch as OW  # noqa: E402

KEY = "accounts.fleet_unserved_pts"
ALARM = "FLEET_UNSERVED:" + KEY
NOW = 1798218000.0
HOUR = 3600.0
RULES = OW.load_rules()
PLAN = json.loads((FIXTURES / "account_plan/plan.json").read_text())
PLAN["steps"] = [{"name": "system", "use": "system", "leave": 1}, {"name": "lukas", "use": "lukas", "leave": 1},
                 {"name": "steven", "use": "steven", "leave": 100}]
FAILS = []


def check(ok, what, detail=""):
    if not ok:
        FAILS.append(what)
    print(("PASS " if ok else "FAIL ") + what + ("" if ok else "  " + str(detail)))


def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def row(left, reset_h):
    return {"source": "MEASURED", "stale": False, "week_pct_left": left, "week_pct_used": 100 - left,
            "week_resets_at": iso(NOW + reset_h * HOUR), "hours_to_week_reset": reset_h,
            "measured_at": iso(NOW - 60)}


def series(rate, meter, account="system", span_h=10):
    """The reader's series: `account` burned `rate` points an hour over the last span_h (none when rate is None)."""
    rows = []
    if rate is not None:
        used = meter[account]["week_pct_used"]
        rows = [{"account": account, "source": "MEASURED", "measured_at": iso(NOW - h * HOUR),
                 "week_pct_used": max(0.0, used - rate * h), "week_resets_at": meter[account]["week_resets_at"]}
                for h in range(span_h, -1, -1)]
    (TMP / "series.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))


def read(meter, rate, live="system"):
    series(rate, meter)
    return OW.fleet_unserved_reading(meter, live, NOW, PLAN)[KEY]


def state(point):
    return OW.target_state({KEY: point}, RULES).get(ALARM)


def whole_week(meter, rate):
    """The same forecast over its full length (what `./acct forecast` prints)."""
    f = {"now": NOW, "live": "system", "rows": meter, "burn_h": rate, "entry": {}, "held_burn_h": {}}
    return AP.week_ahead(PLAN, f)


SHORT = {"system": row(30, 100), "lukas": row(60, 102)}


def t_burn_with_no_account_before_the_first_refill_alarms():
    p = read(SHORT, 2.0)
    # 88 points above the lines last 44 h at 2/h; the first refill is in 100 h: about 112 points find no account
    check(p["m"] == "MEASURED" and 105 < p["v"] < 120, "unserved: about 112 points before the first refill", p)
    check(state(p) is True, "unserved: the alarm stands", (p, state(p)))
    x = p.get("x") or {}
    check(x.get("first_refill") == iso(NOW + 100 * HOUR) and x.get("first_refill_account") == "system"
          and x.get("idle_from") and x.get("rate_pct_h") == 2.0,
          "unserved: the point names the first refill, the stop and the rate", x)


def t_a_pool_that_lasts_to_the_refill_is_quiet_though_one_account_runs_short():
    # system alone: 29 points at 0.5/h last 58 h of its 100 h (its runway reads under 1); lukas carries the rest
    p = read(SHORT, 0.5)
    check(p["m"] == "MEASURED" and p["v"] == 0 and state(p) is False, "lasts: 0 points, no alarm", (p, state(p)))


def t_a_stop_after_the_first_refill_does_not_count():
    meter = {"system": row(30, 10), "lukas": row(100, 150)}
    check(whole_week(meter, 4.0)["idle_pts"] > 0, "after: the case is real, the whole week ahead has a later stop",
          whole_week(meter, 4.0))
    p = read(meter, 4.0)
    check(p["m"] == "MEASURED" and p["v"] == 0 and state(p) is False, "after: nothing before the first refill", p)


def t_a_non_live_spendable_account_can_be_the_first_refill():
    # 88 usable points last 44 h at 2/h; non-live lukas refilling at 40 h avoids any stop before the first refill
    p = read({"system": row(30, 100), "lukas": row(60, 40)}, 2.0)
    x = p.get("x") or {}
    check(p["m"] == "MEASURED" and p["v"] == 0 and state(p) is False
          and x.get("first_refill_account") == "lukas" and x.get("first_refill") == iso(NOW + 40 * HOUR),
          "non-live refill before stop: lukas at 40 h avoids the alarm", (p, state(p)))
    # lukas refilling at 50 h cuts the unserved window there (~12 pts), not at live system's 130 h reset (~73 pts)
    p = read({"system": row(30, 130), "lukas": row(60, 50)}, 2.0)
    x = p.get("x") or {}
    check(p["m"] == "MEASURED" and 5 < p["v"] < 20 and state(p) is True
          and x.get("first_refill_account") == "lukas" and x.get("first_refill") == iso(NOW + 50 * HOUR),
          "non-live refill after stop: about 12 points before lukas's 50 h refill", (p, state(p)))


def t_the_reset_of_a_held_account_is_not_the_refill():
    # steven is held at a 100% line: even when partly spent (80% left), its reset in 5 h gives the fleet nothing
    p = read(dict(SHORT, steven=row(80, 5)), 2.0)
    check(p["m"] == "MEASURED" and p["v"] > 100 and (p.get("x") or {}).get("first_refill_account") == "system",
          "held: the first refill is the fleet's", p)


def t_what_cannot_be_read_is_unmeasured_and_holds_the_alarm():
    for what, p in (("no burn rate", read(SHORT, None)), ("no live account", read(SHORT, 2.0, live=None))):
        check(p["m"] == "UNMEASURED" and p.get("v") is None and state(p) is None,
              "%s: UNMEASURED, never 0" % what, (p, state(p)))


def t_one_accounts_short_runway_no_longer_rings():
    pts = {"accounts.system.runway": OW.M(0.49, "x"), "accounts.lukas.runway": OW.M(0.49, "x"),
           "codex.runway": OW.M(0.49, "x")}
    st = OW.target_state(pts, RULES)
    check(not [a for a in st if a.startswith("RUNWAY_LOW:accounts.")] and st.get("RUNWAY_LOW:codex.runway") is True,
          "runway: no Claude account's own runway rings; Codex's still does", st)
    ap = OW.ops_dir() / "alarms.json"
    ap.parent.mkdir(parents=True, exist_ok=True)
    ap.write_text(json.dumps({"RUNWAY_LOW:accounts.system.runway": {
        "state": "OPEN", "since": "x", "for": "Operations", "item": None}}))
    st = OW.run_alarms(pts, RULES, NOW, set(), lambda todo, conf: {a["name"]: None for a in todo})
    check("RUNWAY_LOW:accounts.system.runway" not in st,
          "runway: the alarm that holds the incident open leaves with its row", sorted(st))


def t_the_account_rows_of_the_rules():
    rows = {t["key"]: t for t in RULES["targets"] if t.get("alarm") and t["key"].startswith("accounts.")}
    u, s = rows.get(KEY) or {}, rows.get("accounts.fleet_stop_h") or {}
    check("accounts.*.runway" not in rows and (u.get("op"), u.get("value"), u.get("tag")) == (">", 0, "FLEET_UNSERVED")
          and u in OW.good_targets(RULES) and (s.get("op"), s.get("value")) == ("<", 4.0),
          "rules: unserved points ring, one account's runway does not, fleet_stop_h stays", sorted(rows))


def t_the_watch_reads_the_point():
    series(2.0, SHORT)
    keep = AU.read_now, OW.live_label, AP.plan_in_force
    AU.read_now = lambda now=None: {"accounts": SHORT}
    OW.live_label = lambda au: "system"
    AP.plan_in_force = lambda snapshot=None: (PLAN, None)
    try:
        out = OW.c_accounts(NOW, RULES, {})
    finally:
        AU.read_now, OW.live_label, AP.plan_in_force = keep
    check((out.get(KEY) or {}).get("m") == "MEASURED" and out[KEY]["v"] > 100, "wired: c_accounts reads the point",
          out.get(KEY))


def main():
    for name, t in list(globals().items()):
        if name.startswith("t_"):
            try:
                t()
            except Exception as e:  # noqa: BLE001  a raise is a red, named, never a crash that hides the rest
                check(False, "%s raised %s: %s" % (name, type(e).__name__, e))
    print("FAIL %d: %s" % (len(FAILS), "; ".join(FAILS)) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
