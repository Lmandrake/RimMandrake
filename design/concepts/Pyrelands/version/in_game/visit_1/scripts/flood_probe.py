"""Visit 1 continuation 2: what makes burn_line_burned_share flood (burn_line_c2: wind on 0.81 of the open ground burned
by day 1, 0.95 by day 2; wind off 0.28 by day 1)? On the freshly reloaded fixture, as the scene does: burnLineEnabled and
fireClockEnabled on, the map extinguished, the opening front re-armed (MapComponent_BurnLine.RearmOpeningFront); then ONE
change named by FLOOD_CASE, and one game day read every 5,000 ticks: burning fires (list_things Fire countMatched) and the
burned share outside the suite's fire pads (MapComponent_PyrelandsAshField.CountBurnedOutside / open ground 42,552 cells,
burn_line_c2's own denominator). A probe, never a verdict. Ignition settings are put back at the end.
FLOOD_CASE=<case> python.exe flood_probe.py   (the runner: FLOOD_CASE=<case>:script:<this file>@flood_<case>)
cases: base | windoff (RM_IgnitionSettings.windEnabled False) | pacemin (firePace 0.25) | noclock (fireClockEnabled off
after the re-arm) | movingoff (movingFireEnabled False: the scene's own wind-off arm)"""
import json, os, sys, time
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), *[".."] * 7))
for p in ("Utils", "Utils/modcheck"):
    sys.path.insert(0, os.path.join(ROOT, "src", "RimMandrake", *p.split("/")))
import reviewmap as RM  # noqa: E402

PYRE = "RimMandrake.Pyrelands.RM_PyrelandsSettings"
IGN = "RimMandrake.Ignition.RM_IgnitionSettings"
BURN_LINE = "RimMandrake.Pyrelands.MapComponent_BurnLine"
ASH_FIELD = "RimMandrake.Pyrelands.MapComponent_PyrelandsAshField"
PADS = "60,60;60,190;190,190;190,60;60,125;190,125;125,30;30,100;220,100;220,160"   # validation.FIRE_PADS
GROUND = 42552                                                                          # burn_line_c2 groundCells
CASES = {"base": ({}, {}), "windoff": ({}, {"windEnabled": False}), "pacemin": ({}, {"firePace": 0.25}),
         "noclock": ({"fireClockEnabled": False}, {}), "movingoff": ({}, {"movingFireEnabled": False}),
         "weatherfree": ({}, {}), "storyteller": ({}, {})}   # weatherfree: the site's Clear lock taken off, the biome's own weather decider runs
case = os.environ.get("FLOOD_CASE", "base")
pyre_change, ign_change = CASES[case]
B = RM.LiveBridge(); c = B.call
out = {"case": case, "pyrelands": pyre_change, "ignition": ign_change, "reads": []}


def setf(typ, field, value):
    c("jawa/mod_settings_field", typeName=typ, action="set", field=field, value=str(value))
    return c("jawa/mod_settings_field", typeName=typ, action="get", field=field).get("value")


def tick():
    v = c("jawa/read_paths", reads=json.dumps([{"of": "game", "path": "tickManager.ticksGameInt"}]))["values"]
    return int(v[0]["v"])


def read(label):
    f = c("jawa/list_things", defName="Fire", limit=1)
    n = c("jawa/static_call", type=ASH_FIELD, method="CountBurnedOutside", args="%s|18" % PADS).get("result")
    wx = c("jawa/weather_get") if hasattr(c, "__call__") else {}
    row = {"at": label, "tick": tick(), "fires": f.get("countMatched"), "burned": n,
           "weather": ((wx or {}).get("weather") or {}).get("current") if isinstance((wx or {}).get("weather"), dict) else (wx or {}).get("current"),
           "share": round(int(str(n).strip()) / float(GROUND), 4) if str(n).strip().lstrip("-").isdigit() else None}
    out["reads"].append(row)
    print(json.dumps(row), flush=True)


prior = dict((k, c("jawa/mod_settings_field", typeName=IGN, action="get", field=k).get("value"))
             for k in ("windEnabled", "firePace", "movingFireEnabled"))
out["ignitionPrior"] = prior
try:
    out["set"] = {"burnLineEnabled": setf(PYRE, "burnLineEnabled", True), "fireClockEnabled": setf(PYRE, "fireClockEnabled", True),
                  "movingFireEnabled": setf(IGN, "movingFireEnabled", True)}
    c("jawa/map_fire", action="extinguish", rect="0,0,250,250")
    read("extinguished")
    out["rearm"] = c("jawa/static_call", type=BURN_LINE, method="RearmOpeningFront").get("result")
    c("jawa/safe_advance", ticks=360, stopOn="default", timeoutMs=250000)
    out["opening"] = c("jawa/static_call", type=BURN_LINE, method="ProbeOpeningFront").get("result")
    for k, v in pyre_change.items():
        out["set"][k] = setf(PYRE, k, v)
    for k, v in ign_change.items():
        out["set"][k] = setf(IGN, k, v)
    if case == "storyteller":   # the site's Tutor storyteller holds every roll at Clear (TutorSystem.TutorialMode)
        out["storyteller"] = c("jawa/storyteller_swap", storytellerDef="Cassandra", difficultyDef="Peaceful")
    if case in ("weatherfree", "storyteller"):   # the staged Clear (commonality 0 in this biome, duration up to 160,000) handed back:
        out["unlock"] = c("jawa/weather_set", unlock=True)          # no lock, and the decider's own roll now
        out["roll"] = c("jawa/weather_roll_next")
    read("start")
    t0 = time.time()
    start = tick()
    end = start + int(os.environ.get("FLOOD_TICKS", "30000"))
    nxt = start + 5000
    while tick() < end and time.time() - t0 < 1500:
        r = c("jawa/safe_advance", ticks=2500, stopOn="default", timeoutMs=250000)
        if (r or {}).get("state") not in ("done",):   # a slow chunk (the bridge's 60 s) pauses the game: go on
            out.setdefault("slow", []).append({"tick": tick(), "message": str((r or {}).get("message"))[:120]})
        if tick() >= nxt:
            read("+%d" % (tick() - start))
            nxt += 5000
    out["secs"] = round(time.time() - t0, 1)
finally:
    for k, v in prior.items():
        if v is not None:
            setf(IGN, k, v)
    json.dump(out, open(os.path.join(ROOT, "design/concepts/Pyrelands/version/in_game/visit_1/evidence/flood_%s.json" % case), "w"),
              indent=1)
last = out["reads"][-1] if out["reads"] else {}
print("RESULT %s: share %s at %s, fires %s" % (case, last.get("share"), last.get("at"), last.get("fires")))
