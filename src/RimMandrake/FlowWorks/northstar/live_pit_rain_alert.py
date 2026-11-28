#!/usr/bin/env python3
"""Live scene (kind A): rain filling an open pit with a stranded colonist in it raises the red "Pit filling with rain" alert.

RIMMANDRAKE_WARN_WHEN_RAIN_IS_FILLING_AN_OCCUPIED_PIT_KEEP_THE_FLOOD (his card 2026-11-23: "Keep it, add a warning"). The
rule is RM_PitRoomMath.RainFillAlert / RainRising (C# case PitRain_alert_for_an_occupied_open_pit_that_rain_is_filling, decided
in T_PIT_DRAW); this scene shows the Verse half (Alert_PitFillingWithRain) in the game's own alert stack.

Contract.
- claim: a colonist in a dry 3x3 pit 4 m deep (8 notches, no ladder: it cannot leave), under open sky, in locked Rain, is named
  by the alert once rain has landed in the pit; the alert is absent under a clear sky, absent while the pit is roofed in the same
  rain (no water lands), absent with pitRainFillAlertEnabled off, and gone once the rain stops.
- entry point: the game's AlertsReadout (Alert_PitFillingWithRain.GetReport); the scene calls nothing in the mod.
- valid opportunity: the pit reads 8 notches at all nine squares, the colonist stands at its centre and is alive, no roof over
  the open phase, and the water at the centre rises during the open phase.
- Minimum Force: rainFillPerPulse is raised to 1 (one notch a pulse in full rain) so rain lands in minutes, not hours; the
  alert's window scales with that setting (RM_PitRoomMath.RainTicksPerNotch), so the decision under test is untouched.
- success: an alert of type Alert_PitFillingWithRain whose explanation names the colonist, in the open phase.
- forbidden effects: the colonist dead; the alert present in any control.
- end: rows written to the out file; rainFillPerPulse, pitRainFillAlertEnabled and the weather lock restored in finally.

Usage (Windows python, a game in Playing or --fresh-map):
  python.exe src/RimMandrake/FlowWorks/northstar/live_pit_rain_alert.py <out.json> [--fresh-map] [--origin X,Z]
Exit 0 PASS, 1 FAIL, 2 UNMEASURED (could not look; the reason is in the row).
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))

ST = "RimMandrake.FlowWorks.RimMandrakeFlowWorksSettings"
ALERT = "Alert_PitFillingWithRain"
DEEP = 8          # notches: 4 m
RAIN_TICKS = 1500  # six pulses of 250 at rainFillPerPulse 1: several notches in full rain
LOOK_TICKS = 300   # more than one look of the alert (RecheckTicks 250)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--fresh-map", action="store_true")
    ap.add_argument("--origin", default="120,120")
    a = ap.parse_args(argv)
    import proof_hose as PH    # noqa: E402  (bridge-side import on a live run only)
    B = PH.PB()
    rows = []
    res = {"script": "live_pit_rain_alert.py", "started": time.strftime("%Y-%m-%dT%H:%M:%S"), "rows": rows}

    def save():
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(res, f, indent=1, default=str)

    def row(rid, st, det):
        rows.append({"id": rid, "status": st, "detail": det})
        print("%-40s %-10s %s" % (rid, st, json.dumps(det, default=str)[:400]), flush=True)
        save()

    def call(tool, **kw):
        return B.call(tool, **kw) or {}

    def setting(field, value=None):
        if value is None:
            return call("jawa/mod_settings_field", typeName=ST, action="get", field=field).get("value")
        return call("jawa/mod_settings_field", typeName=ST, action="set", field=field, value=str(value)).get("success")

    def ours():
        """The scene's alert rows (None: the alert list could not be read)."""
        r = call("jawa/alerts_list")
        if r.get("success") is False or "alerts" not in r:
            return None
        return [x for x in r.get("alerts") or [] if ALERT in str(x.get("type"))]

    def settle_and_look(ticks):
        call("rimworld/step_game_ticks", ticks=ticks, pauseFirst=True, timeoutMs=180000)
        seen = None
        for _ in range(8):           # the readout checks a few alerts a frame: give it real frames
            time.sleep(1.5)
            seen = ours()
            if seen:
                break
        return seen

    def water(c):
        r = call("jawa/flowworks_excavation_drive", x=c[0], z=c[1], deepenLevels=0, setBodyWaterM=-1)
        return r.get("waterDl"), r.get("depth")

    if a.fresh_map:
        call("rimworld/go_to_main_menu")
        call("rimworld/start_debug_game_ready", readiness="mapData", pauseIfNeeded=True, timeoutMs=280000)
    import validation_core as V    # noqa: E402
    if not V._wait_playing(B, leave_s=0)[0]:
        row("RAIN_site", "UNMEASURED", {"why": "no game reached Playing"})
        return 2
    call("jawa/kill_hostiles")
    ox, oz = (int(v) for v in a.origin.split(","))
    pit = [(ox + dx, oz + dz) for dx in range(3) for dz in range(3)]
    mid = (ox + 1, oz + 1)
    rect = "%d,%d,3,3" % (ox, oz)
    prior_rate = prior_on = None
    try:
        prior_rate = setting("rainFillPerPulse")
        prior_on = setting("pitRainFillAlertEnabled")
        setting("pitRainFillAlertEnabled", True)
        call("jawa/weather_set", weather="Clear", lockWeather=True)
        call("jawa/static_call", type="RimMandrake.FlowWorks.RM_NorthstarProofs", method="ProofResetRect",
             args="%d;%d;%d;%d" % (ox - 4, oz - 4, 11, 11))
        call("jawa/set_roof_batch", ops="None:%d,%d,11,11" % (ox - 4, oz - 4))
        depths = [call("jawa/flowworks_excavation_drive", x=c[0], z=c[1], deepenLevels=DEEP, setBodyWaterM=-1).get("depth")
                  for c in pit]
        if any(d != DEEP for d in depths):
            row("RAIN_site", "UNMEASURED", {"why": "the pit did not dig to 4 m", "depths": depths})
            return 2
        sp = call("jawa/spawn_pawn", kindDef="Colonist", x=mid[0], z=mid[1], faction="player", count=1)
        pawn = (sp.get("pawns") or [{}])[0]
        name = str(pawn.get("label") or pawn.get("name") or "")
        if not pawn.get("id"):
            row("RAIN_site", "UNMEASURED", {"why": "no colonist spawned in the pit", "reply": str(sp)[:200]})
            return 2
        setting("rainFillPerPulse", 1)
        clear = settle_and_look(LOOK_TICKS)
        if clear is None:
            row("RAIN_site", "UNMEASURED", {"why": "jawa/alerts_list could not be read"})
            return 2
        row("RAIN_control_clear_sky", "PASS" if not clear else "FAIL", {"alert": clear, "water": water(mid)})

        call("jawa/set_roof_batch", ops="RoofConstructed:" + rect)
        call("jawa/weather_set", weather="Rain", lockWeather=True)
        roofed = settle_and_look(RAIN_TICKS)
        w_roof = water(mid)
        row("RAIN_control_roofed_pit", "PASS" if not roofed and not w_roof[0] else "FAIL",
            {"alert": roofed, "water": w_roof, "why": "a roofed pit takes no rain and raises nothing"})

        call("jawa/set_roof_batch", ops="None:" + rect)
        w0 = water(mid)
        opened = settle_and_look(RAIN_TICKS)
        w1 = water(mid)
        rose = (w1[0] or 0) > (w0[0] or 0)
        named = bool(opened) and (not name or any(name.split(" ")[0] in str(x.get("explanation")) for x in opened))
        corpses = [t for t in call("jawa/list_things", defName="Corpse_Human", limit=50).get("things") or []
                   if t.get("x") is not None and abs(t["x"] - mid[0]) <= 2 and abs(t["z"] - mid[1]) <= 2]
        alive = not corpses
        if not rose:
            row("RAIN_open_pit_alert", "UNMEASURED", {"why": "no rain landed in the open pit (no valid opportunity)", "water": [w0, w1]})
            return 2
        ok = named and alive
        row("RAIN_open_pit_alert", "PASS" if ok else "FAIL",
            {"alert": opened, "water": [w0, w1], "colonist": name, "alive": alive,
             "why": "the alert names the colonist in the filling pit" if ok else "no alert named the colonist while rain filled the pit"})

        setting("pitRainFillAlertEnabled", False)
        off = settle_and_look(LOOK_TICKS)
        row("RAIN_control_setting_off", "PASS" if not off else "FAIL", {"alert": off})
        setting("pitRainFillAlertEnabled", True)

        call("jawa/weather_set", weather="Clear", lockWeather=True)
        stopped = settle_and_look(LOOK_TICKS)
        row("RAIN_control_rain_stopped", "PASS" if not stopped else "FAIL", {"alert": stopped, "water": water(mid)})
        controls = all(r["status"] == "PASS" for r in rows)
        return 0 if ok and controls else 1
    finally:
        if prior_rate is not None:
            setting("rainFillPerPulse", prior_rate)
        if prior_on is not None:
            setting("pitRainFillAlertEnabled", prior_on)
        call("jawa/weather_set", weather="Clear", lockWeather=False)
        save()


if __name__ == "__main__":
    sys.exit(main())
