"""Visit 1 continuation 4: how the Burn's own rain (b60237c605, MapComponent_PyrelandsBurnRain) acts on the share's start.
From the save burn_line_share_start (the burn_line scene's own start), as the share's wind-on arm: storyteller Cassandra/
Peaceful, weather lock off, the decider rolled until a dry sky, then the opening front re-armed (MapComponent_BurnLine.RearmOpeningFront, as the scene's walk does); then BURNRAIN_TICKS ticks read every 2,500: fires
(list_things Fire countMatched), the burned share outside the suite's fire pads (CountBurnedOutside / 42,552, burn_line's
denominator), the weather and MapComponent_PyrelandsBurnRain.Probe(). BURNRAIN_HOURS sets burnRainHours first (put back
after). A probe, never a verdict.
BURNRAIN_HOURS=<h> python.exe burnrain_probe.py   (runner: BURNRAIN_HOURS=<h>:+script:<this file>@burnrain_<label>)"""
import json, os, sys, time
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), *[".."] * 7))
for p in ("Utils", "Utils/modcheck"):
    sys.path.insert(0, os.path.join(ROOT, "src", "RimMandrake", *p.split("/")))
import reviewmap as RM  # noqa: E402

PYRE = "RimMandrake.Pyrelands.RM_PyrelandsSettings"
ASH_FIELD = "RimMandrake.Pyrelands.MapComponent_PyrelandsAshField"
RAIN = "RimMandrake.Pyrelands.MapComponent_PyrelandsBurnRain"
PADS = "60,60;60,190;190,190;190,60;60,125;190,125;125,30;30,100;220,100;220,160"   # validation.FIRE_PADS
GROUND = 42552
WET = ("RM_FE_BlackRain", "Rain", "FoggyRain", "RainyThunderstorm", "TorrentialRain")
hours = os.environ.get("BURNRAIN_HOURS")
label = os.environ.get("BURNRAIN_LABEL", "s%s" % (hours or "default"))
B = RM.LiveBridge(); c = B.call
out = {"hours": hours, "reads": []}


def tick():
    v = c("jawa/read_paths", reads=json.dumps([{"of": "game", "path": "tickManager.ticksGameInt"}]))["values"]
    return int(v[0]["v"])


def read(lab):
    f = c("jawa/list_things", defName="Fire", limit=1)
    n = c("jawa/static_call", type=ASH_FIELD, method="CountBurnedOutside", args="%s|18" % PADS).get("result")
    pr = c("jawa/static_call", type=RAIN, method="Probe").get("result")
    row = {"at": lab, "tick": tick(), "fires": f.get("countMatched"),
           "share": round(int(str(n).strip()) / float(GROUND), 4) if str(n).strip().lstrip("-").isdigit() else None,
           "probe": pr}
    out["reads"].append(row)
    print(json.dumps(row), flush=True)


prior = c("jawa/mod_settings_field", typeName=PYRE, action="get", field="burnRainHours").get("value")
out["prior"] = prior
try:
    out["load"] = c("rimworld/load_game", saveName="burn_line_share_start")
    t0 = time.time()
    while time.time() - t0 < 300:
        time.sleep(3)
        try:
            g = c("rimworld/get_game_info")
            if g.get("programState") == "Playing" and g.get("hasCurrentGame"):
                break
        except Exception:   # noqa: BLE001 - the bridge is busy during the load
            pass
    time.sleep(5)
    if hours:
        c("jawa/mod_settings_field", typeName=PYRE, action="set", field="burnRainHours", value=str(hours))
    out["storyteller"] = c("jawa/storyteller_swap", storytellerDef="Cassandra", difficultyDef="Peaceful").get("after")
    c("jawa/weather_set", unlock=True)
    rolled = []
    for _ in range(30):
        rolled.append(((c("jawa/weather_roll_next") or {}).get("after") or {}).get("weather"))
        if rolled[-1] not in WET:
            break
    out["rolled"] = rolled
    for k in ("burnLineEnabled", "fireClockEnabled"):
        c("jawa/mod_settings_field", typeName=PYRE, action="set", field=k, value="True")
    c("jawa/map_fire", action="extinguish", rect="0,0,250,250")
    out["rearm"] = c("jawa/static_call", type="RimMandrake.Pyrelands.MapComponent_BurnLine", method="RearmOpeningFront").get("result")
    c("jawa/safe_advance", ticks=360, stopOn="default", timeoutMs=250000)
    out["opening"] = c("jawa/static_call", type="RimMandrake.Pyrelands.MapComponent_BurnLine", method="ProbeOpeningFront").get("result")
    read("start")
    t0 = time.time(); start = tick(); end = start + int(os.environ.get("BURNRAIN_TICKS", "60000"))
    while tick() < end and time.time() - t0 < 2400:
        r = c("jawa/safe_advance", ticks=2500, stopOn="default", timeoutMs=250000)
        if (r or {}).get("state") not in ("done",):
            out.setdefault("slow", []).append({"tick": tick(), "message": str((r or {}).get("message"))[:120]})
        read("+%d" % (tick() - start))
    out["secs"] = round(time.time() - t0, 1)
finally:
    if prior is not None:
        c("jawa/mod_settings_field", typeName=PYRE, action="set", field="burnRainHours", value=str(prior))
    json.dump(out, open(os.path.join(ROOT, "design/concepts/Pyrelands/version/in_game/visit_1/evidence/burnrain_%s.json" % label), "w"),
              indent=1)
last = out["reads"][-1] if out["reads"] else {}
print("RESULT %s: share %s at %s, fires %s" % (label, last.get("share"), last.get("at"), last.get("fires")))
