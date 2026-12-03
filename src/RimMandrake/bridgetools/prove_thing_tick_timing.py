#!/usr/bin/env python3
"""Live proof of jawa/thing_tick_timing (RIMMANDRAKE_ISOLATE_GAME_FREEZES_SMALLEST_LIST_BEYOND_ONE_MOD): per-ThingDef tick
timing names the def behind a slow `tl:Normal` tick, which the TPS record can only show as one stage.

Run under Windows python.exe, after build.py --gm --apply and a restart, on a quicktest map with colonists (never a
campaign save). It changes the speed for the timed rows and puts the prior speed back.
  paused_is_unmeasured     paused, ticks=60 maxSeconds=3: success=false and the error says UNMEASURED (no tick ran)
  running_names_defs       Normal speed, ticks=300: success, coverage ok, ticksElapsed >= 300, the colonists' def
                           (Human) is among the timed defs with calls > 0, every row has maxMs <= totalMs, and the
                           spikes are the worst calls, largest first
  second_session_runs      the same call again answers success: the first session let go of its timer and lock
Exit 0 = every row PASS, 1 = a FAIL, 2 = UNMEASURED (no bridge or no map).
`--selftest` checks the running_ok rule on synthetic replies, with no game (a reply that lost its worst call is refused).
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Utils"))
import rimbridge_client as rb  # noqa: E402

rows = []
SPEEDS = {"Paused": 0, "Normal": 1, "Fast": 2, "Superfast": 3, "Ultrafast": 4}
# budget: danger=none: a number the test feeds to the tool under test; on a paused game the tool waits this long and
# budget: must answer UNMEASURED, so it ends no work
PAUSED_MAX_S = 3
# budget: danger=a game paused or gone mid-timing keeps Thing.DoTick patched and the proof waiting; evidence=300 ticks at
# budget: Normal speed took about 6 s (ArchBig, 2026-12-03); longest=6 s; 120 s is over 10 times it
RUN_MAX_S = 120
# budget: danger=a bridge that never answers holds the proof with no end; evidence=the longest call answered in about 6 s
# budget: (ArchBig, 2026-12-03); longest=6 s; 400 s is over the calls' own bounds
CALL_TIMEOUT_S = 400.0


def row(name, verdict, detail):
    rows.append((name, verdict))
    print("%-24s %-10s %s" % (name, verdict, str(detail)[:400]))


def running_ok(r):
    """The checks of a timed run on a moving clock -> list of breaches (empty = PASS). Pure."""
    bad = []
    if r.get("success") is not True:
        bad.append("success %r (%s)" % (r.get("success"), r.get("error") or r.get("_error") or r.get("message")))
        return bad
    if r.get("coverage") != "ok":
        bad.append("coverage %r" % r.get("coverage"))
    if not isinstance(r.get("ticksElapsed"), int) or r["ticksElapsed"] < 300:
        bad.append("ticksElapsed %r" % r.get("ticksElapsed"))
    defs = r.get("defs") or []
    human = [d for d in defs if d.get("def") == "Human"]
    if not human or not human[0].get("calls"):
        bad.append("no Human row among %d defs" % len(defs))
    for d in defs:
        if d.get("maxMs") is None or d.get("totalMs") is None or d["maxMs"] > d["totalMs"] + 0.01:
            bad.append("row %s maxMs %r > totalMs %r" % (d.get("def"), d.get("maxMs"), d.get("totalMs")))
            break
    ms = [s.get("ms") for s in r.get("spikes") or []]
    if not ms or ms != sorted(ms, reverse=True):
        bad.append("spikes not the worst calls largest first: %r" % ms[:8])
    worst_def = max((d.get("maxMs") or 0 for d in defs), default=0)
    if ms and ms[0] + 0.01 < worst_def:
        bad.append("the first spike %.2f ms is smaller than a def's single call %.2f ms: the worst call is missing" % (ms[0], worst_def))
    return bad


def selftest():
    """running_ok on synthetic replies, no game -> 0 when it passes the good one and refuses each bad one."""
    good = {"success": True, "coverage": "ok", "ticksElapsed": 300,
            "defs": [{"def": "Human", "calls": 30, "totalMs": 50.0, "maxMs": 40.0}],
            "spikes": [{"ms": 40.0}, {"ms": 3.0}]}
    cases = [("good", good, True),
             ("worst call missing", dict(good, spikes=[{"ms": 1.0}]), False),
             ("spikes out of order", dict(good, spikes=[{"ms": 3.0}, {"ms": 40.0}]), False),
             ("no Human", dict(good, defs=[{"def": "Steel", "calls": 3, "totalMs": 1.0, "maxMs": 1.0}]), False),
             ("degraded", dict(good, coverage="degraded"), False)]
    failed = 0
    for name, reply, want in cases:
        got = not running_ok(reply)
        print("%-4s %s (want %s)" % ("ok" if got == want else "FAIL", name, "pass" if want else "refused"))
        failed += got != want
    return 1 if failed else 0


def main():
    host, port, token = rb.resolve_endpoint()
    if not token:
        print("UNMEASURED: no bridge token in Player.log")
        return 2
    S = rb.RimBridge(host=host, port=port, token=token, timeout=CALL_TIMEOUT_S)
    S.connect()

    def call(tool, **p):
        try:
            r = S.call(tool, p, check=False) or {}
        except Exception as e:  # noqa: BLE001 - a refusal may arrive as a transport error; it is the reading
            return {"_error": "%s: %s" % (type(e).__name__, e)}
        return r if isinstance(r, dict) else {"_raw": r}

    if call("jawa/map_info").get("success") is not True:
        print("UNMEASURED: no map")
        return 2
    clock = call("jawa/time_clock")
    before = "Paused" if clock.get("paused") else str(clock.get("curTimeSpeed"))
    try:
        call("rimworld/pause_game", pause=True)
        r = call("jawa/thing_tick_timing", ticks=60, maxSeconds=PAUSED_MAX_S, top=3)
        row("paused_is_unmeasured", "PASS" if r.get("success") is False and "UNMEASURED" in str(r.get("error")) else "FAIL",
            {k: r.get(k) for k in ("success", "error", "ticksElapsed", "_error", "message")})
        call("rimworld/set_time_speed", speed=1)
        r = call("jawa/thing_tick_timing", ticks=300, maxSeconds=RUN_MAX_S, top=15)
        bad = running_ok(r)
        row("running_names_defs", "FAIL" if bad else "PASS",
            bad or {"defs": [(d["def"], d["calls"], d["maxMs"]) for d in r["defs"][:6]], "spikes": r["spikes"][:3]})
        r2 = call("jawa/thing_tick_timing", ticks=60, maxSeconds=RUN_MAX_S, top=3)
        row("second_session_runs", "PASS" if r2.get("success") is True else "FAIL",
            {k: r2.get(k) for k in ("success", "error", "ticksElapsed", "_error", "message")})
    finally:
        if before in SPEEDS:
            call("rimworld/set_time_speed", speed=SPEEDS[before])
    verdicts = [v for _, v in rows]
    return 1 if "FAIL" in verdicts else 0


if __name__ == "__main__":
    sys.exit(selftest() if "--selftest" in sys.argv[1:] else main())
