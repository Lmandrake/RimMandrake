#!/usr/bin/env python3
"""selftest_ops_watch_fleet_runway.py — the fleet-moved runway and the fleet-stop alarm, replayed from the recorded
account readings of 2026-11-17 (RIMMANDRAKE_READ_FLEET_MOVED_RUNWAY_IDLE_ACCOUNT_READS_TEN).

runway() judges each account by its own burn, so an account not in use read 10 and nothing warned before the fleet
stops of 2026-11-17 03:35 and 05:50 PST. Replays selftest_ops_watch_fleet_runway_20261117.json through the real
ops_watch.fleet_readings, the real slot_allocator.slope (on a series file cut at each replay instant), the real
account plan's week ahead (the plan pinned in the fixture) and the real ops_watch_rules.json targets (andon):
  1. the FLEET_STOP_NEAR alarm stands at least an hour before the 03:35 stop;
  2. it stands before the 05:50 stop;
  3. at 00:10 the idle system account's plain runway reads 10 while its fleet-moved runway reads under 1;
  4. a quiet day (2026-11-12, every 30 min) raises no FLEET_STOP_NEAR, and every fleet_stop_h there is MEASURED;
  5. an account that the plan reserves at a 100% line (its own runs on its own config folder, the HanSolo
     reservations of 2026-12-18) adds nothing to the fleet's burn: the fleet is never moved there, and that burn
     never draws on the fleet's accounts (fleet_stop_h read 16.6 h on 2026-12-19 from that burn alone).

    python3 src/RimMandrake/Utils/selftest_ops_watch_fleet_runway.py      -> "N of 4"
"""
import json
import os
import sys
import tempfile
from pathlib import Path

FIXTURE_ROOT = Path(__file__).resolve().parents[1] / "rimflow/fixtures/settings"

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
TMP = Path(tempfile.mkdtemp(prefix="selftest_fleet_runway_"))
os.environ["RM_ACCOUNT_USAGE_DIR"] = str(TMP)        # slot_allocator.slope reads the cut series here, never the live one
os.environ["RM_OPS_WATCH_DIR"] = str(TMP / "ops")
import account_usage as AU  # noqa: E402
import ops_watch as OW  # noqa: E402
import slot_allocator as SA  # noqa: E402

FIX = json.loads((HERE / "selftest_ops_watch_fleet_runway_20261117.json").read_text())
RULES = json.loads((FIXTURE_ROOT / "Utils/ops_watch_rules.json").read_text())
PLAN, LIVE = FIX["plan"], FIX["live"]
ROWS = sorted(({**r, "_t": OW.epoch(r["ts"])} for r in FIX["rows"]), key=lambda r: r["_t"])
STOP1, STOP2 = (OW.epoch(s) for s in FIX["stops"])
Q0, Q1 = (OW.epoch(s) for s in FIX["quiet_day"])
HOUR = 3600.0
RESULTS = []


def case(ok, what, detail=""):
    RESULTS.append(ok)
    print(("PASS " if ok else "FAIL ") + what + ("" if ok else "  " + str(detail)))


def at(t):
    """-> (points, FLEET_STOP_NEAR alarm flags, meter) as ops_watch would read them at t."""
    sub = [r for r in ROWS if r["_t"] <= t]
    (TMP / "series.jsonl").write_text("".join(json.dumps({k: v for k, v in r.items() if k != "_t"}) + "\n"
                                              for r in sub))
    latest = {}
    for r in sub:
        latest[r["account"]] = r
    meter = {n: AU.derive_record({k: v for k, v in r.items() if k != "_t"}, t) for n, r in latest.items()}
    pts = OW.fleet_readings(meter, LIVE, t, RULES, SA.slope, PLAN)
    al = [f for f in OW.andon(pts, {}, {}, RULES, t) if f.get("tag") == "FLEET_STOP_NEAR" and f.get("alarm")]
    return pts, al, meter


def grid(t0, t1, step=1800):
    t = t0
    while t < t1:
        yield t
        t += step


# 1. the alarm stands an hour or more before the 03:35 stop
fired = [t for t in grid(STOP1 - 12 * HOUR, STOP1, 900) if at(t)[1]]
case(bool(fired) and fired[0] <= STOP1 - HOUR,
     "FLEET_STOP_NEAR stands before the 03:35 stop (first at %s, %.1f h ahead)" % (
         OW.iso(fired[0]) if fired else None, (STOP1 - fired[0]) / HOUR if fired else 0), fired[:3])

# 2. it stands before the 05:50 stop (the plan was already stopped: the forecast reads 0, the pool has no room)
pts2, al2, _m = at(STOP2 - 5 * 60)
case(bool(al2) and pts2["accounts.fleet_stop_h"]["v"] == 0.0,
     "FLEET_STOP_NEAR stands 5 min before the 05:50 stop, fleet_stop_h 0", pts2["accounts.fleet_stop_h"])

# 3. the idle system account: plain runway 10, fleet-moved runway under 1 (the fleet's burn empties it first)
t3 = OW.epoch("2026-11-17T00:10:13-08:00")
pts3, _al, m3 = at(t3)
sysr = m3["system"]
own, _n, _span = SA.slope("system", sysr["week_resets_at"], t3, {"fit": RULES["accounts_fit"]})
plain = OW.runway(sysr["week_pct_left"], own, sysr["hours_to_week_reset"])
moved = pts3["accounts.system.moved_runway"]
case(plain == 10.0 and moved["m"] == "MEASURED" and moved["v"] < 1.0,
     "idle system at 00:10: plain runway %s, fleet-moved runway %s" % (plain, moved.get("v")), (plain, moved))

# 4. a quiet day: no alarm, and the instrument saw (every forecast MEASURED, not blind)
quiet = [(t, at(t)) for t in grid(Q0, Q1)]
loud = [OW.iso(t) for t, (p, al, _m) in quiet if al]
blind = [OW.iso(t) for t, (p, al, _m) in quiet if p["accounts.fleet_stop_h"]["m"] != "MEASURED"]
case(len(quiet) == 48 and not loud and not blind,
     "quiet day 2026-11-12: %d readings, %d alarms, %d not MEASURED" % (len(quiet), len(loud), len(blind)),
     (loud[:3], blind[:3]))

# 5. a reserved account's burn is not the fleet's: reserve the account burning most at 00:10, and the burn drops to the
#    other accounts' rate; reserve every burning account with an idle fleet on system, and neither fleet_stop_h nor
#    system's moved_runway draws down (and FLEET_STOP_NEAR does not fire)
_pts, _al, m5 = at(t3)
ff5 = RULES["fleet_fit"]
short5 = {"window_h": ff5["short_window_h"], "slope_min_points": ff5["slope_min_points"],
          "slope_min_span_h": ff5["slope_min_span_h"]}
slopes = {n: SA.slope(n, r["week_resets_at"], t3, {"fit": RULES["accounts_fit"]})[0] for n, r in m5.items()}
hot = max((n for n in slopes if slopes[n]), key=lambda n: slopes[n])
reserved_plan = {**PLAN, "steps": [{"name": hot + ".T99", "use": hot, "leave": 100, "why": "selftest reservation"}]
                 + [s for s in PLAN["steps"] if s["use"] != hot]}
base = OW.fleet_readings(m5, LIVE, t3, RULES, SA.slope, PLAN)["accounts.fleet_burn_pct_h"]
res5 = OW.fleet_readings(m5, LIVE, t3, RULES, SA.slope, reserved_plan)["accounts.fleet_burn_pct_h"]
how5 = str((res5.get("x") or {}).get("rate_from"))
exp_res = round(max(
    sum(b for n, r in m5.items() if n != hot
        for b in (SA.slope(n, r["week_resets_at"], t3, {"fit": fit})[0],) if b is not None)
    for fit in (short5, RULES["accounts_fit"])
), 3)
burning = [n for n, r in sorted(m5.items()) if n != "system" and any(
    (SA.slope(n, r["week_resets_at"], t3, {"fit": fit})[0] or 0) > 0 for fit in (short5, RULES["accounts_fit"]))]
only_res_plan = {**PLAN, "steps": [{"name": n + ".T99", "use": n, "leave": 100, "why": "selftest reservation"}
                                   for n in burning] + [s for s in PLAN["steps"] if s["use"] not in burning]}
m_idle = {**m5, "system": {**m5["system"], "week_pct_left": 15.0, "week_pct_used": 85.0}}
pts5 = OW.fleet_readings(m_idle, "system", t3, RULES, SA.slope, only_res_plan)
al5 = [f for f in OW.andon(pts5, {}, {}, RULES, t3) if f.get("tag") == "FLEET_STOP_NEAR" and f.get("alarm")]
burn5, stop5, sys5 = (pts5["accounts.fleet_burn_pct_h"], pts5["accounts.fleet_stop_h"],
                      pts5["accounts.system.moved_runway"])
case(res5["m"] == "MEASURED" and res5["v"] < base["v"] and abs(res5["v"] - exp_res) <= 0.002
     and "%s %.2f" % (hot, slopes[hot]) not in how5 and "reserved" in how5
     and burn5["m"] == "MEASURED" and burn5["v"] == 0.0
     and stop5["m"] == "MEASURED" and stop5["v"] == float(ff5["horizon_h"])
     and sys5["m"] == "MEASURED" and sys5["v"] == 10.0 and not al5,
     "reserved %s (slope %.2f) leaves the fleet burn (%s -> %s, exp %s) and reserved-only burn leaves idle system "
     "at stop_h=%s, moved_runway=%s, alarms=%d" % (
         hot, slopes[hot], base["v"], res5["v"], exp_res, stop5.get("v"), sys5.get("v"), len(al5)),
     (base, res5, burn5, stop5, sys5, al5))

print("%d of %d" % (sum(RESULTS), len(RESULTS)))
sys.exit(0 if all(RESULTS) and len(RESULTS) == 5 else 1)
