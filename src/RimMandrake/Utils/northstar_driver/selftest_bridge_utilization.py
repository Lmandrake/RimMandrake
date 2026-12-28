#!/usr/bin/env python3
"""Selftest for bridge_utilization.py: fixture ledger + two fake results files."""
import io
import json
import os
import sys
import tempfile
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bridge_utilization as U  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print("%s  %s %s" % ("PASS" if ok else "FAIL", name, detail))
    if not ok:
        fails.append(name)


with tempfile.TemporaryDirectory() as d:
    led = os.path.join(d, "ledger")
    os.makedirs(led)
    evs = [
        {"seat": "FOUNDRY", "event": "bridge", "state": "taken", "purpose": "run A", "ts": "2026-10-01T10:00:00Z"},
        {"seat": "FOUNDRY", "event": "game", "state": "LOADING", "ts": "2026-10-01T10:05:00Z"},
        {"seat": "FOUNDRY", "event": "bridge", "state": "released", "ts": "2026-10-01T11:00:00Z"},
        {"seat": "FOUNDRY", "event": "note", "id": "X", "ts": "2026-10-01T10:30:00Z"},
    ]
    with open(os.path.join(led, "FOUNDRY.jsonl"), "w") as fh:
        fh.write("\n".join(json.dumps(e) for e in evs) + "\n")
    mc = os.path.join(d, "mc.jsonl")
    # naive local (America/Los_Angeles, PDT = UTC-7): 03:20-03:40 local = 10:20-10:40Z
    with open(mc, "w") as fh:
        fh.write(json.dumps({"job": "j", "started": "2026-10-01T03:20:00", "finished": "2026-10-01T03:40:00"}) + "\n")
        fh.write(json.dumps({"job": "dry", "dry_run": True, "started": "2026-10-01T03:00:00",
                             "finished": "2026-10-01T03:59:00"}) + "\n")
    ns = os.path.join(d, "ns")
    os.makedirs(ns)
    json.dump({"mod": "M", "mode": "live", "started_utc": "2026-10-01T10:45:00Z", "timing": {"total_ms": 300000}},
              open(os.path.join(ns, "M_1.json"), "w"))
    json.dump({"mod": "Mock", "mode": "mock", "started_utc": "2026-10-01T10:00:00Z", "timing": {"total_ms": 3600000}},
              open(os.path.join(ns, "Mock_1.json"), "w"))
    sess = os.path.join(d, "sessions.jsonl")
    with open(sess, "w") as fh:   # 10:55-10:58Z, overlaps nothing else; plus one junk line
        fh.write(json.dumps({"started": "2026-10-01T10:55:00Z", "finished": "2026-10-01T10:58:00Z", "script": "s.py"}) + "\nnot json\n")
    from zoneinfo import ZoneInfo
    tz = ZoneInfo("America/Los_Angeles")
    e = U.read_events(led)
    held = U.held_intervals(e, U._utc("2026-10-02T00:00:00Z"))
    act = U.active_intervals([mc], os.path.join(ns, "*.json"), tz)
    check("one hold read", len(held) == 1 and held[0][2] == "FOUNDRY", str(held))
    check("dry run and mock skipped", len(act) == 2, str(act))
    act3 = U.active_intervals([mc], os.path.join(ns, "*.json"), tz, sess)
    r3 = U.report(held, act3, [], U.dt.date(2026, 10, 1), 5)
    check("session log adds 3 active min", r3["active_min"] == 28.0, str(r3["active_min"]))
    r = U.report(held, act, [x for x in e if x["event"] == "game"], U.dt.date(2026, 10, 1), 5)
    check("held 60 min", r["held_min"] == 60.0, str(r["held_min"]))
    check("active 25 min (20 modcheck + 5 northstar)", r["active_min"] == 25.0, str(r["active_min"]))
    check("utilization 25/60", abs(r["utilization"] - 25 / 60) < 1e-3, str(r["utilization"]))
    g = r["gaps"]
    check("two gaps > 5 min (10:00-10:20, 10:50-11:00)", [x["minutes"] for x in g] == [20.0, 10.0], str(g))
    check("first gap attributed to the LOADING event", g and g[0]["cause"].startswith("cold load"), str(g[:1]))
    r2 = U.report(held, act, [], U.dt.date(2026, 10, 2), 5)
    check("other day is empty", r2["held_min"] == 0 and r2["utilization"] is None, str(r2))

# Each game has its own hold timeline (bridge review 2026-12-13, bridge-utilization-one-timeline-for-all-games): a take
# or release on SteveDesktop's game neither closes nor opens a hold of the default game.
two = [
    {"seat": "FOUNDRY", "event": "bridge", "state": "taken", "purpose": "a", "ts": "2026-10-01T10:00:00Z"},
    {"seat": "BENCH", "event": "bridge", "state": "taken", "purpose": "b", "host": "stevedesktop", "ts": "2026-10-01T10:10:00Z"},
    {"seat": "BENCH", "event": "bridge", "state": "released", "host": "stevedesktop", "ts": "2026-10-01T10:20:00Z"},
    {"seat": "FOUNDRY", "event": "bridge", "state": "released", "ts": "2026-10-01T11:00:00Z"},
]
h2 = sorted((a.isoformat(), b.isoformat(), who) for a, b, who, _ in U.held_intervals(two, U._utc("2026-10-02T00:00:00Z")))
check("one hold timeline per game", h2 == [("2026-10-01T10:00:00+00:00", "2026-10-01T11:00:00+00:00", "FOUNDRY"),
                                           ("2026-10-01T10:10:00+00:00", "2026-10-01T10:20:00+00:00", "BENCH@stevedesktop")],
      str(h2))

overlap = [(U._utc("2026-10-01T10:12:00Z"), U._utc("2026-10-01T10:15:00Z"))]
down = {"event": "game", "state": "DOWN", "host": "stevedesktop", "ts": "2026-10-01T10:11:00Z"}
r = U.report(U.held_intervals(two, U._utc("2026-10-02T00:00:00Z"), include_host=True), overlap, [down], gap_min=0)
check("overlapping holds count per game", (r["held_min"], r["active_min"]) == (70.0, 6.0), str(r))
check("game down only explains gaps on that game",
      [(g["holder"], g["game_events"]) for g in r["gaps"] if g["game_events"]] == [("BENCH@stevedesktop", ["DOWN"])],
      str(r["gaps"]))

# the size bound of the session log: the older rows are in .1, and time before the dropped rows is not measured
with tempfile.TemporaryDirectory() as d:
    led = os.path.join(d, "ledger")
    os.makedirs(led)
    with open(os.path.join(led, "F.jsonl"), "w") as fh:
        fh.write("\n".join(json.dumps({"seat": "F", "event": "bridge", "state": s, "ts": t}) for s, t in
                           (("taken", "2026-10-01T10:00:00Z"), ("released", "2026-10-01T12:00:00Z"))) + "\n")
    sess = os.path.join(d, "s.jsonl")
    for path, a, b in ((sess + ".1", "11:10", "11:20"), (sess, "11:30", "11:40")):
        with open(path, "w") as fh:
            fh.write(json.dumps({"started": "2026-10-01T%s:00Z" % a, "finished": "2026-10-01T%s:00Z" % b}) + "\n")

    def run():
        out = io.StringIO()
        with redirect_stdout(out):
            U.main(["--json", "--ledger", led, "--sessions", sess, "--modcheck", os.path.join(d, "none*"),
                    "--northstar", os.path.join(d, "none*")])
        return json.loads(out.getvalue())

    r = run()
    check("rows of .1 and of the live file count", (r["held_min"], r["active_min"]) == (120.0, 20.0), str(r))
    with open(sess + ".trimmed", "w") as fh:
        fh.write("2026-10-01T11:00:00Z\n")
    r = run()
    check("hold time before the dropped rows is not counted",
          (r["held_min"], r["active_min"], r.get("sessions_dropped_up_to")) == (60.0, 20.0, "2026-10-01T11:00:00Z"), str(r))

print("%d/%d" % (14 - len(fails), 14))
sys.exit(1 if fails else 0)
