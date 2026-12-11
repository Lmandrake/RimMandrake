"""Visit 1 continuation 4: why the game crawls while black rain puts out a big Burn (burn_line_g4: a 60 s safe_advance
stop at tick 771,240 three thousand ticks after the Burn's rain was drawn over ~4,000 fires; burnrain_s3: two 2,500-tick
chunks past 250 s while 3,357 fires were doused). From the save burn_line_walking (the walk's own save, the front burning),
ONE change named by DOUSE_CASE, the sky forced by a weather lock, then DOUSE_TICKS ticks in 100-tick chunks, each timed
against the wall clock, with the fire count. A probe, never a verdict. Settings are put back at the end.
DOUSE_CASE=<case> python.exe douse_probe.py   (runner: DOUSE_CASE=<case>:+script:<this file>@douse_<case>)
cases: clear (no rain: the control) | base (black rain) | nodouse (blackRainDousingEnabled off) | nofruit (scorchFruitEnabled
off) | noash (ambient/fire ash off: Ignition ashEnabled off)
| volcanic (RM_VolcanicAsh forced) | drawn (no lock, burnRainHours 1: the mechanic draws the rain itself)"""
import json, os, sys, time
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), *[".."] * 7))
for p in ("Utils", "Utils/modcheck"):
    sys.path.insert(0, os.path.join(ROOT, "src", "RimMandrake", *p.split("/")))
import reviewmap as RM  # noqa: E402

PYRE = "RimMandrake.Pyrelands.RM_PyrelandsSettings"
IGN = "RimMandrake.Ignition.RM_IgnitionSettings"
CASES = {"clear": ("Clear", {}, {}), "base": ("RM_FE_BlackRain", {}, {}),
         "nodouse": ("RM_FE_BlackRain", {"blackRainDousingEnabled": False}, {}),
         "nofruit": ("RM_FE_BlackRain", {"scorchFruitEnabled": False}, {}),
         "noash": ("RM_FE_BlackRain", {}, {"ashEnabled": False}),
         "rain": ("Rain", {}, {}),
         "drawn": (None, {"burnRainHours": 1}, {}),
         "volcanic": ("RM_VolcanicAsh", {}, {})}   # the ash storm UtinniPatches adds to the table (g3, g4 rolled it, then stalled)   # the lock lifted: the Burn's own rain draws itself after an hour
case = os.environ.get("DOUSE_CASE", "base")
sky, pyre_change, ign_change = CASES[case]
B = RM.LiveBridge(); c = B.call
out = {"case": case, "sky": sky, "pyrelands": pyre_change, "ignition": ign_change, "chunks": []}
prior = {}


def setf(typ, field, value):
    g = c("jawa/mod_settings_field", typeName=typ, action="get", field=field)
    prior[(typ, field)] = g.get("value")
    c("jawa/mod_settings_field", typeName=typ, action="set", field=field, value=str(value))
    return c("jawa/mod_settings_field", typeName=typ, action="get", field=field).get("value")


def fires():
    return c("jawa/list_things", defName="Fire", limit=1).get("countMatched")


try:
    out["load"] = c("rimworld/load_game", saveName="burn_line_walking")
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
    out["set"] = {}
    for k, v in pyre_change.items():
        out["set"][k] = setf(PYRE, k, v)
    for k, v in ign_change.items():
        out["set"][k] = setf(IGN, k, v)
    if sky is None:
        out["sky_set"] = c("jawa/weather_set", unlock=True)
        c("jawa/storyteller_swap", storytellerDef="Cassandra", difficultyDef="Peaceful")
    else:
        out["sky_set"] = c("jawa/weather_set", weather=sky, lockWeather=True)
    out["fires0"] = fires()
    w0, done, end = time.time(), 0, int(os.environ.get("DOUSE_TICKS", "3000"))
    while done < end and time.time() - w0 < 600:
        a = time.time()
        r = c("jawa/safe_advance", ticks=100, stopOn="default", timeoutMs=240000)
        row = {"after": done + 100, "secs": round(time.time() - a, 2), "state": r.get("state"), "executed": r.get("executed"),
               "fires": fires(), "weather": ((c("jawa/weather_get") or {}).get("weather") or {}).get("current"),
               "msg": str(r.get("message") or "")[:160]}
        out["chunks"].append(row)
        print(json.dumps(row), flush=True)
        if r.get("state") != "done":
            break
        done += 100
    out["wall"] = round(time.time() - w0, 1)
finally:
    for (typ, f), v in prior.items():
        if v is not None:
            c("jawa/mod_settings_field", typeName=typ, action="set", field=f, value=str(v))
    try:
        c("jawa/weather_set", unlock=True)
    except Exception:   # noqa: BLE001
        pass
    json.dump(out, open(os.path.join(ROOT, "design/concepts/Pyrelands/version/in_game/visit_1/evidence/douse_%s.json" % case), "w"),
              indent=1)
ch = out["chunks"]
print("RESULT %s: fires %s -> %s over %s ticks in %s s; slowest chunk %s s" % (
    case, out.get("fires0"), ch[-1]["fires"] if ch else None, sum(100 for _ in ch), out.get("wall"),
    max((x["secs"] for x in ch), default=None)))
