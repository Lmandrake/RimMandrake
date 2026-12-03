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
    return bad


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
    sys.exit(main())
