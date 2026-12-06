"""measure_pyrelands.py -- Ignition beside Pyrelands: is fire spread, ash or smoke harm doubled? (a find-out measurement,
item RIMMANDRAKE_MEASURE_IGNITION_BESIDE_PYRELANDS_AND_KNOCKBACK_DOUBLED_EFFECTS; page doubled_effects.md beside this file).

Run with python.exe on a game that holds the Ignition+Pyrelands joint small list:
    python.exe design/specs/2026-12-05-ignition-handoffs/measure_pyrelands.py <config> [--game ArchSmall]
config: both (no overlay) | ign_alone (Pyrelands master switch off) | pyre_alone (Ignition movingFireEnabled off)
Writes <run_dir>/measure.json and prints its path. Every raw call stamps the run EXPLORED: this counts for no bar.

Staged on one 48 x 32 Soil station of the stage save:
  strip   10 lanes of grass, z 2..11, x 6..43; one vanilla Fire at x 6 of each lane after 120 ticks.
          Ignition's wind: RM_IgnitionFixture_WindScript_Steady (bearing 0 = toward +x). Pyrelands' burn-line wind is set
          to compass 90 (toward +x) through MapComponent_BurnLine.SetWindForTest, so both producers push the same way.
  breath  an Ignition SmokeField (declared OrdinaryFire smoke, 7 x 5) centred (24, 24) with colonist pin it; colonist
          pclr in clear air at (4, 24). Phase 1 weather Clear (locked), phase 2 weather RM_FE_Weather_Smoke (locked).
Readings, written before the run (the page's verdict rules):
  spread  burned cells per lane (grass gone) and the furthest x that held a fire at each sample; per strip cell
          litTick / spreadLitTick / emberLitTick (Ignition's own records); Pyrelands' carried count (ProbeWind).
          A cell burned with spreadLitTick -1 and emberLitTick -1 beyond the ignition column was lit by a producer other
          than Ignition's edge.
  ash     Ignition ashDepth on burned cells; Pyrelands' sand-grid ash over the strip (PyrelandsAsh.ProbeAsh).
  breath  pin's and pclr's Ignition lung dose and RM_FE_SmokeChoke severity after each phase.
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Ignition", "scenes"))
import scene  # noqa: E402
from scene import cond as c  # noqa: E402
import surface as S  # noqa: E402

CONFIG = sys.argv[1] if len(sys.argv) > 1 else "both"
GAME = sys.argv[sys.argv.index("--game") + 1] if "--game" in sys.argv else "ArchSmall"
PYRE_SETTINGS = "RimMandrake.Pyrelands.RM_PyrelandsSettings"
BURN = "RimMandrake.Pyrelands.MapComponent_BurnLine"
ASH = "RimMandrake.Pyrelands.PyrelandsAsh"
OVERLAYS = {
    "both": None,
    "ign_alone": {"name": "pyrelands_off", "entries": [{"typeName": PYRE_SETTINGS, "field": "pyrelandsEnabled", "value": "False"}]},
    "pyre_alone": {"name": "movingFireEnabled_off", "entries": [{"typeName": S.SETTINGS, "field": "movingFireEnabled", "value": "False"}]},
    "cross": None,     # both on; Pyrelands' wind north (compass 0), Ignition's east; only lane z 2 lit
    "breath": None,    # both on; no fire; a long smoke-weather phase with reads every 1000 ticks
}
PYRE_BEARING = "0" if CONFIG == "cross" else "90"
LIT_LANES = [2] if CONFIG == "cross" else None
X0, X1 = 6, 43
LANES = list(range(2, 12))
STRIP = [(x, z) for z in LANES for x in range(X0, X1 + 1)]
FIELD, PIN, PCLR = (24, 24), (24, 24), (4, 24)
SAMPLES = (1500, 3000, 4500, 6000)


def val(v):
    st = getattr(v, "state", "error")
    return getattr(v, "v", None) if st == "ok" else {"state": st, "detail": str(getattr(v, "detail", ""))[:300]}


def raw(s, tool, **args):
    try:
        r = s.raw(tool, **args)
        return getattr(r, "result", None) if hasattr(r, "result") else (r.get("result") if isinstance(r, dict) else str(r))
    except Exception as e:  # a failed raw call is a reading that could not be taken, never a number
        return {"state": "error", "detail": "%s: %s" % (type(e).__name__, e)}


def static(s, typ, method, args=""):
    return raw(s, "jawa/static_call", type=typ, method=method, args=args)


def main():
    out = {"config": CONFIG, "game": GAME, "started": time.strftime("%Y-%m-%dT%H:%M:%S"), "samples": {}, "breath": {}}
    con = scene.contract(claim="Ignition beside Pyrelands: who spreads, ashes and charges breath (%s)" % CONFIG, kind="A",
                         exposure=[c.state("stub", "positionInt") == "ok"],
                         success=[c.played(60), c.state("stub", "positionInt") == "ok"],
                         forbidden=[c.state("stub", "positionInt") == "gone"], end=60, limit=120)
    needs = {"mods": [S.MOD], "map": "RM_Stage_%s_settlement" % GAME, "calm": "standard"}
    if OVERLAYS[CONFIG]:
        needs["overlay"] = OVERLAYS[CONFIG]
    with scene.open(GAME, contract=con, needs=needs) as s:
        got = s.stage(station=dict(size=(48, 32), margin=4),
                      terrain={"ground": dict(rect=(0, 0, 48, 32), terrain="Soil")},
                      things={"stub": dict(thing="Wall", stuff="BlocksGranite", at=(47, 31)),
                              "grass": dict(thing="Plant_Grass", at=STRIP),
                              "wind": dict(thing="RM_IgnitionFixture_WindScript_Steady", at=(0, 31)),
                              "home": dict(thing="RM_IgnitionFixture_OutsideHome", at=(24, 16))},
                      cast={"pin": dict(kind="Colonist", at=PIN, faction="player"),
                            "pclr": dict(kind="Colonist", at=PCLR, faction="player")})
        made = got.get("stub") if hasattr(got, "get") else None
        cell = getattr(made, "cell", None)
        ox, oz = int(cell[0]) - 47, int(cell[1]) - 31
        at = lambda p: (ox + p[0], oz + p[1])  # noqa: E731
        out["origin"] = (ox, oz)
        out["pyre_wind_set"] = static(s, BURN, "SetWindForTest", PYRE_BEARING)
        out["weather_clear"] = raw(s, "jawa/weather_set", weather="Clear", lockWeather=True)
        s.run(until=120, limit=200)
        out["pyre_wind0"] = static(s, BURN, "ProbeWind")
        out["ign_wind0"] = {k: val(s.read("map", S.mp(k))) for k in ("windStrength", "windBearingDeg")}
        if CONFIG == "breath":
            return breath_only(s, at, out)
        with s.act.batch() as b:
            for z in (LIT_LANES or LANES):
                b.place("Fire", at((X0, z)))
            b.place("RM_IgnitionFixture_SmokeField", at(FIELD))
        s.act.job("pin", "Wait", cell=at(PIN))
        s.act.job("pclr", "Wait", cell=at(PCLR))
        t = 0
        rect = (ox + X0, oz + LANES[0], X1 - X0 + 1, len(LANES))
        for ts in SAMPLES:
            s.run(until=ts - t, limit=ts - t + 300)
            t = ts
            defs = s.read_many(rect=rect, path="def.defName")
            poss = s.read_many(rect=rect, path="positionInt")
            pos_of = {getattr(p, "of", None): getattr(p, "v", None) for p in poss if getattr(p, "state", "") == "ok"}
            fires, grass = [], []
            for d in defs:
                if getattr(d, "state", "") != "ok":
                    continue
                p = pos_of.get(getattr(d, "of", None))
                if d.v == "Fire":
                    fires.append(p)
                elif d.v == "Plant_Grass":
                    grass.append(p)
            out["samples"][ts] = {"fires": fires, "grass": grass, "pyre_wind": static(s, BURN, "ProbeWind"),
                                  "pyre_ash": static(s, ASH, "ProbeAsh", "%d,%d,%d,%d" % rect)}
            if ts == 3000:   # breath phase 1 (clear) has run since the ignition: read it, then turn the smoke weather on
                out["breath"]["clear"] = breath(s, at)
                out["weather_smoke"] = raw(s, "jawa/weather_set", weather="RM_FE_Weather_Smoke", lockWeather=True)
                s.act.job("pin", "Wait", cell=at(PIN))
                s.act.job("pclr", "Wait", cell=at(PCLR))
            if ts == 4500:
                out["breath"]["smoke"] = breath(s, at)
                out["weather_now"] = raw(s, "jawa/weather_get")
        names = ("litTick", "spreadLitTick", "emberLitTick", "ashDepth", "burnedTick")
        cells = [at(p) for p in STRIP]
        for n in names:
            vals = s.read_many(reads=[("map", S.mp(n, q)) for q in cells])
            out[n] = [val(v) for v in vals]
        out["carriedAt"] = [val(v) for v in s.read_many(reads=[("map", "comp<%s>.carriedAt[%d,%d]" % (BURN.split(".")[-1], q[0], q[1]))
                                                                for q in cells[:len(cells)]])]
        raw(s, "jawa/weather_set", weather="Clear", lockWeather=False)
        out["run_dir"] = s.run_dir
    if "strip" in out:
        return
    out["strip"] = STRIP
    path = os.path.join(out["run_dir"], "measure.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, default=str)
    print("WROTE", path)


def breath_only(s, at, out):
    s.act.place("RM_IgnitionFixture_SmokeField", at(FIELD))
    for p in ("pin", "pclr"):
        out["xeno_" + p] = val(s.read(p, "genes.xenotype.defName"))
    out["breath_series"] = []
    for phase, weather, n in (("clear", "Clear", 2), ("smoke", "RM_FE_Weather_Smoke", 6)):
        if phase == "smoke":
            out["weather_smoke"] = raw(s, "jawa/weather_set", weather=weather, lockWeather=True)
        for k in range(n):
            s.act.job("pin", "Wait", cell=at(PIN))
            s.act.job("pclr", "Wait", cell=at(PCLR))
            s.run(until=1000, limit=1300)
            row = breath(s, at)
            row["phase"] = phase
            row["weather"] = {f: val(s.read("map", "weatherManager." + f)) for f in
                              ("curWeather.defName", "lastWeather.defName", "curWeatherAge")}
            out["breath_series"].append(row)
    raw(s, "jawa/weather_set", weather="Clear", lockWeather=False)
    out["run_dir"] = s.run_dir
    out["strip"] = []
    path = os.path.join(out["run_dir"], "measure.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, default=str)
    print("WROTE", path)


def breath(s, at):
    r = {}
    for p in ("pin", "pclr"):
        r[p] = {"pos": val(s.read(p, "positionInt")),
                "dose": val(s.read(p, S.comp("RM_CompBreathingWatch", "dose"))),
                "stage": val(s.read(p, S.comp("RM_CompBreathingWatch", "lastStage")))}
        hs = []
        for i in range(12):
            d = s.read(p, "health.hediffSet.hediffs[%d].def.defName" % i)
            if getattr(d, "state", "") != "ok":
                break
            hs.append((d.v, val(s.read(p, "health.hediffSet.hediffs[%d].severityInt" % i))))
        r[p]["hediffs"] = hs
    for name, cell in (("pin", PIN), ("pclr", PCLR)):
        r[name]["smokeHead"] = val(s.read("map", S.mp("smokeHead", at(cell))))
        r[name]["hazardHead"] = val(s.read("map", S.mp("hazardHead", at(cell))))
    return r


if __name__ == "__main__":
    main()
