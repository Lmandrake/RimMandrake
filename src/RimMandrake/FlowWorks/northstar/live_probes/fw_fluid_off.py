"""FLUID_DISABLE_ALL_INPUTS_1 A1: water switched off -> a canal dug to a pond, left in rain, gains no liquid; standing liquid stays.
Exit 0 PASS, 1 FAIL, 2 UNMEASURED."""
import argparse
import sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "Utils"))
import rimbridge_client as rb

SFW = "RimMandrake.FlowWorks.RimMandrakeFlowWorksSettings"
X, Z = 30, 180
CH = [(X - 1 - k, Z) for k in range(6)]
SITE = (X - 9, Z - 2, 14, 6)


class _Unmeasured(Exception):
    pass


def _decode(r):
    if isinstance(r, dict) and r.get("content"):
        try:
            return json.loads(r["content"][0]["text"])
        except Exception:
            return {"success": False, "raw": r["content"][0].get("text") if isinstance(r["content"][0], dict) else r}
    return r if isinstance(r, dict) else {"success": False, "raw": r}


def run(call):
    def sset(f, v): return call("jawa/mod_settings_field", typeName=SFW, action="set", field=f, value=str(v))
    def sget(f): return (call("jawa/mod_settings_field", typeName=SFW, action="get", field=f) or {}).get("value")
    def setwater(on):
        return call("jawa/static_call", type=SFW, method="SetFluidAllowed", args="RM_Fluid_Water|" + ("true" if on else "false"))
    def chan():
        r = call("jawa/flowworks_excavation_rect", x=X - 6, z=Z, w=6, h=1, onlyNonZero=False) or {}
        return [(None if q.get("dl") is None else q["dl"] // 10000) for q in r.get("rows") or []]
    def stock():
        return ((call("jawa/flowworks_body_report", x=X, z=Z, classify=False) or {}).get("body") or {}).get("stock")
    def need(what, r):
        """A scene write that did not land makes 'gains no liquid' trivially true: refuse instead of measuring nothing."""
        if not (isinstance(r, dict) and r.get("success") is True):
            raise _Unmeasured("%s did not land: %s" % (what, str(r)[:200]))
        return r

    call("jawa/clear_area", rect="%d,%d,%d,%d" % SITE, dryRun=False)
    call("jawa/set_terrain_batch", ops="Soil:%d,%d,%d,%d" % SITE)
    call("jawa/set_roof_batch", ops="None:%d,%d,%d,%d" % SITE)
    call("jawa/set_terrain_batch", ops="WaterShallow:%d,%d,2,2" % (X, Z))
    call("jawa/flowworks_body_report", x=X, z=Z, classify=True)
    for c in CH: call("jawa/flowworks_excavation_drive", x=c[0], z=c[1], deepenLevels=3, setBodyWaterM=-1)
    orig = {f: sget(f) for f in ("rainFillsExcavationsEnabled", "rainFillPerPulse")}

    try:
        need("standing fill F=2", call("jawa/flowworks_excavation_drive", x=CH[-1][0], z=CH[-1][1], deepenLevels=0, setBodyWaterM=1.0))
        need("rainFillsExcavationsEnabled", sset("rainFillsExcavationsEnabled", True))
        need("rainFillPerPulse", sset("rainFillPerPulse", 1.0))
        need("weather Rain", call("jawa/weather_set", weather="Rain", lockWeather=True))
        print("water off", str(need("water off", setwater(False)))[:200])
        c0, s0 = chan(), stock()
        # excavation_rect emits rows in ascending x (JawaBenchFlowWorksPulseTools.cs `for dx = 0..w-1`), so the F=2 cell
        # CH[-1] = (X-6, Z) is c0[0]; c0[-1] is (X-1, Z), the freshly dug cell next to the pond
        if len(c0) != len(CH) or any(v is None for v in c0) or c0[0] != 2 or s0 is None:
            raise _Unmeasured("scene not read back: channel %s stock %s" % (c0, s0))
        need("step 5000 ticks (water off)", call("rimworld/step_game_ticks", ticks=5000, pauseFirst=True, timeoutMs=170000))
        c1, s1 = chan(), stock()
        print("OFF  before", c0, s0, " after 5000 ticks", c1, s1)
        if len(c1) != len(CH) or any(v is None for v in c1) or s1 is None:
            raise _Unmeasured("post-off read blind: channel %s stock %s" % (c1, s1))
        standing_kept = sum(c1) >= 2
        off_ok = sum(c1) == sum(c0) and s1 == s0 and standing_kept
        w_on = setwater(True)
        print("water on", str(w_on)[:200])
        if not (isinstance(w_on, dict) and w_on.get("success") is True):
            if not off_ok:
                print("RESULT", json.dumps({"off_gain": sum(c1) - sum(c0), "off_stock_delta": s1 - s0,
                                            "standing_kept": standing_kept, "on_gain": None, "pass": False}))
                return 1
            raise _Unmeasured("water on did not land: %s" % str(w_on)[:200])
        step2 = call("rimworld/step_game_ticks", ticks=1500, pauseFirst=True, timeoutMs=170000)
        if not (isinstance(step2, dict) and step2.get("success") is True):
            if not off_ok:
                print("RESULT", json.dumps({"off_gain": sum(c1) - sum(c0), "off_stock_delta": s1 - s0,
                                            "standing_kept": standing_kept, "on_gain": None, "pass": False}))
                return 1
            raise _Unmeasured("step 1500 ticks (water on) did not land: %s" % str(step2)[:200])
        c2, s2 = chan(), stock()
        print("ON   after 1500 ticks", c2, s2)
        if len(c2) != len(CH) or any(v is None for v in c2):
            if not off_ok:
                print("RESULT", json.dumps({"off_gain": sum(c1) - sum(c0), "off_stock_delta": s1 - s0,
                                            "standing_kept": standing_kept, "on_gain": None, "pass": False}))
                return 1
            raise _Unmeasured("post-on read blind: channel %s stock %s" % (c2, s2))
        ok = off_ok and (sum(c2) > sum(c1))
        print("RESULT", json.dumps({"off_gain": sum(c1) - sum(c0), "off_stock_delta": s1 - s0,
                                    "standing_kept": standing_kept, "on_gain": sum(c2) - sum(c1), "pass": ok}))
        return 0 if ok else 1
    except _Unmeasured as ex:
        print("UNMEASURED: %s" % ex)
        return 2
    finally:
        # a crash mid-run used to leave water DISABLED, rain fills on and Rain locked on the live game
        for fn in (
            lambda: setwater(True),
            *(lambda f=f, v=v: sset(f, v) for f, v in orig.items() if v is not None),
            # lockWeather=True registered a PERMANENT forcing condition: only unlock=True removes it (WeatherSet)
            lambda: call("jawa/weather_set", weather="Clear", unlock=True),
            lambda: call("jawa/clear_area", rect="%d,%d,%d,%d" % SITE, dryRun=False),
        ):
            try:
                fn()
            except Exception:
                pass


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.parse_args(argv)
    h, p, t = rb.resolve_endpoint()
    S = rb.RimBridge(host=h, port=p, token=t, timeout=180.0)
    S.connect()
    try:
        return run(lambda tool, **kw: _decode(S.call(tool, kw) or {}))
    finally:
        try:
            S.close()
        except Exception:
            pass


if __name__ == "__main__":
    sys.exit(main())
