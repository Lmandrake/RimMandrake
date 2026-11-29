"""python.exe, from the repo root, on the map that the burn_line chain just left (no reload).
RIMMANDRAKE_SEPARATE_PYRE_OFF_CONTROL_RED_TWICE_AFTER_REPAIR: burn_line_off_control read 9 and 10 fires right after
burn_line_burned_share burned 0.68 of the map (2026-11-25). Name the source: hold every switch that the scene holds
(burnLineEnabled, fireClockEnabled, fireHawkSpreadEnabled, furnaceThermalEnabled), lock the weather Clear, extinguish
the whole map, then step 250 ticks at a time through the scene's window (10,360 ticks, OFF_TICKS overrides). Print every
new fire (cell, parent, terrain, the things on its cell, the pawns within 6 cells) the first time each is seen.
Every switch is put back to its prior value at the end."""
import json, os, sys
sys.path.insert(0, r"src\RimMandrake\Utils")
from rimbridge_client import RimBridge, resolve_endpoint  # noqa: E402
T = "RimMandrake.Pyrelands.RM_PyrelandsSettings"
HOLDS = ["burnLineEnabled", "fireClockEnabled", "fireHawkSpreadEnabled", "furnaceThermalEnabled"]
WAIT = int(os.environ.get("OFF_TICKS") or 10360)
h, p, tk = resolve_endpoint()
with RimBridge(h, p, tk) as rb:
    c = lambda tool, **kw: rb.call(tool, kw)  # noqa: E731
    fires = lambda: c("jawa/list_things", defName="Fire", limit=2000).get("things") or []  # noqa: E731
    pawns = lambda: c("jawa/list_pawns", limit=2000).get("pawns") or []  # noqa: E731
    prior = dict((f, c("jawa/mod_settings_field", typeName=T, action="get", field=f).get("value")) for f in HOLDS)
    print("prior", prior)
    fs0 = fires()
    print("fires before the extinguish", len(fs0), "attached", sum(1 for f in fs0 if f.get("parent")))
    for f in HOLDS:
        c("jawa/mod_settings_field", typeName=T, action="set", field=f, value="False")
    seen = set()
    counts = []
    try:
        c("jawa/weather_set", weather="Clear", lockWeather=True)
        r = c("jawa/map_fire", action="extinguish", rect="0,0,400,400")
        print("extinguish", {k: r.get(k) for k in ("success", "firesExtinguished", "cellsFailed")})
        print("fires after the extinguish", len(fires()))
        for i in range(WAIT // 250 + 1):
            r = c("jawa/safe_advance", ticks=250)
            if not r.get("success"):
                print(i, "advance", str(r.get("message"))[:300])
            fs = fires()
            counts.append(len(fs))
            new = [f for f in fs if (f.get("x"), f.get("z")) not in seen]
            if new:
                ps = pawns()
                for f in new[:8]:
                    x, z = f.get("x"), f.get("z")
                    seen.add((x, z))
                    cell = c("jawa/list_things", rect="%d,%d,1,1" % (x, z), limit=20)
                    terr = c("jawa/get_terrain_batch", rects="%d,%d,1,1" % (x, z)).get("ops")
                    near = [(q.get("kindDef"), q.get("x"), q.get("z"), q.get("faction"), q.get("dead"))
                            for q in ps if abs((q.get("x") or 999) - x) <= 6 and abs((q.get("z") or 999) - z) <= 6]
                    print("NEW fire at tick +%d" % ((i + 1) * 250), json.dumps({
                        "cell": [x, z], "parent": f.get("parent"), "terrain": terr,
                        "onCell": [(t.get("defName"), t.get("parent")) for t in (cell.get("things") or [])],
                        "near": near}))
                for f in new[8:]:
                    seen.add((f.get("x"), f.get("z")))
        print("fire counts per 250 ticks", counts)
        print("END fires after the window", len(fires()))
    finally:
        for f in HOLDS:
            v = "True" if str(prior.get(f)) == "True" else "False"
            print(f, "->", c("jawa/mod_settings_field", typeName=T, action="set", field=f, value=v).get("valueAfter"))
        c("jawa/weather_set", unlock=True)
