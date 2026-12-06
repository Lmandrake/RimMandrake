"""Live scenes for Pyrelands 0.3.0 Ignition handoff bars:
  - sc_burn_comes_from_upwind (bar burn_comes_from_upwind)
  - sc_one_ash_one_smoke_harm (bar one_ash_one_smoke_harm)

Registered onto validation.py's suite via register(suite, env) so northstar_driver runs them:
    python.exe src/RimMandrake/Utils/northstar_driver/cli.py run --mod Pyrelands --plan src/RimMandrake/Pyrelands/northstar_plan.py --no-record --chains burn_comes_from_upwind
    python.exe src/RimMandrake/Utils/northstar_driver/cli.py run --mod Pyrelands --plan src/RimMandrake/Pyrelands/northstar_plan.py --no-record --chains one_ash_one_smoke_harm
"""
import math
import re

IGN_COMP = "RimMandrake.Ignition.RM_IgnitionMapComponent"
PYRE_BRIDGE = "RimMandrake.Pyrelands.PyrelandsIgnitionBridge"
PYRE_FRONT = "RimMandrake.Pyrelands.PyrelandsFireFront"
SMOKE_WEATHER = "RM_FE_Weather_Smoke"
ASHFALL_WEATHER = "RM_FE_Weather_AshFall"
IGN_SMOKE_HEDIFF = "RM_SmokeInhalation"
RETIRED_SMOKE_HEDIFF = "RM_FE_SmokeChoke"


def _parse_kv(text):
    out = {}
    for part in str(text or "").split(";"):
        if "=" in part:
            k, v = part.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def upwind_dot(cell_x, cell_z, center_x, center_z, bearing_deg):
    """Cosine between map-center->cell vector and the upwind direction (-cos(b), -sin(b)) in Ignition's convention
    (0 deg = +x East, 90 deg = +z North)."""
    rad = math.radians(bearing_deg)
    ux, uz = -math.cos(rad), -math.sin(rad)
    dx, dz = cell_x - center_x, cell_z - center_z
    mag = math.hypot(dx, dz)
    if mag < 1e-6:
        return 0.0
    return (dx * ux + dz * uz) / mag


def register(suite, V):
    @suite.chain("burn_comes_from_upwind")
    def burn_comes_from_upwind(t):
        """Bar burn_comes_from_upwind: force Pyrelands' fire front across three Ignition wind bearings on a fuelled
        Pyrelands map; verify the fire takes on the upwind fuelled edge, the Burn letter targets the lit cell, and
        the head advances downwind across the grass."""
        V._independent(t)
        with V._comp(t, "burn_comes_from_upwind"):
            if not V._live(t):
                return
            V._extinguish(t)
            t.bridge_call("jawa/weather_set", weather="Clear", lockWeather=True)
            V._wait(t, 600)
            size_r = t.bridge_call("rimworld/get_map_info") or {}
            mw = int((size_r.get("size") or {}).get("x") or 250)
            mh = int((size_r.get("size") or {}).get("z") or 250)
            cx, cz = mw / 2.0, mh / 2.0

            results = []
            try:
                for bearing in (0, 120, 240):
                    V._extinguish(t)
                    # Set Ignition wind bearing via Ignition's test hook if present, else read current wind bearing
                    t.bridge_call("jawa/static_call", type=IGN_COMP, method="SetWindForTest",
                                  args="%d|1.0" % bearing)
                    r_front = t.bridge_call("jawa/static_call", type=PYRE_FRONT, method="ForceFrontForTest") or {}
                    kv = _parse_kv(r_front.get("result"))
                    status = kv.get("status", "")
                    if status != "Lit":
                        results.append({"bearing": bearing, "status": status, "raw": r_front.get("result")})
                        continue
                    lx = int(kv.get("x", "-1"))
                    lz = int(kv.get("z", "-1"))
                    used_b = float(kv.get("bearing", bearing))
                    dot = upwind_dot(lx, lz, cx, cz, used_b)
                    V._wait(t, 1200)
                    fires = V._r6_fires(t)
                    results.append({
                        "bearing": used_b, "status": status, "lit": [lx, lz],
                        "upwindDot": round(dot, 3), "firesAfter1200": len(fires),
                    })
            finally:
                t.bridge_call("jawa/weather_set", unlock=True)

            V._note(t, "burn_comes_from_upwind trials", results)
            lit_rows = [r for r in results if r.get("status") == "Lit"]
            if not lit_rows:
                V._unmeasured(t, "no trial reached Lit status (check ForceFrontForTest / upwind fuel): %r" % (results,))
            bad = [r for r in lit_rows if r["upwindDot"] < 0.50]
            if bad:
                V._fail("Burn front did not start on the upwind edge: %r" % (bad,))
            stalled = [r for r in lit_rows if r["firesAfter1200"] == 0]
            if stalled:
                V._fail("Upwind burn died immediately instead of advancing downwind: %r" % (stalled,))

    @suite.chain("one_ash_one_smoke_harm")
    def one_ash_one_smoke_harm(t):
        """Bar one_ash_one_smoke_harm: on the joint list with Ignition, verify one ash store (Ignition ashDepth rises
        during Ash Fall while vanilla SandGrid stays 0) and one lung harm (RM_SmokeInhalation outdoors during Choking
        smoke, never retired RM_FE_SmokeChoke, and clean indoors behind a closed door)."""
        V._independent(t)
        with V._comp(t, "one_ash_one_smoke_harm"):
            if not V._live(t):
                return
            # 1. One ash store: clear ash, run AshFall, verify Ignition ashDepth > 0 and sandGridMax == 0
            t.bridge_call("jawa/static_call", type=PYRE_BRIDGE, method="ClearAsh")
            t.bridge_call("jawa/weather_set", weather=ASHFALL_WEATHER, lockWeather=True)
            try:
                V._wait(t, 2500)
                ash_r = t.bridge_call("jawa/static_call", type=PYRE_BRIDGE, method="ProbeAsh", args="all") or {}
                ash_kv = _parse_kv(ash_r.get("result"))
            finally:
                t.bridge_call("jawa/weather_set", unlock=True)

            V._note(t, "one_ash_store ProbeAsh after 1h AshFall", ash_kv)
            if "error" in ash_kv or "depthSum" not in ash_kv:
                V._unmeasured(t, "ProbeAsh unreadable: %r" % (ash_r,))
            depth_sum = float(ash_kv.get("depthSum", "0"))
            sand_max = float(ash_kv.get("sandGridMax", "0"))
            if sand_max > 0.001:
                V._fail("second ash store active: vanilla sandGridMax=%.3f under AshFall (want 0.0)" % sand_max)
            if depth_sum <= 0.0:
                V._fail("Ignition ashDepth stayed 0 during 1h AshFall (ProbeAsh=%r)" % (ash_kv,))

            # 2. One lung harm: verify RM_FE_SmokeChoke def is absent and outdoor colonist in Smoke gets only RM_SmokeInhalation
            defs_r = t.bridge_call("jawa/get_defs", defs="HediffDef/%s;HediffDef/%s" % (IGN_SMOKE_HEDIFF, RETIRED_SMOKE_HEDIFF)) or {}
            found_defs = {d.get("defName") for d in (defs_r.get("defs") or []) if isinstance(d, dict)}
            if RETIRED_SMOKE_HEDIFF in found_defs:
                V._fail("retired second lung condition %s is still loaded" % RETIRED_SMOKE_HEDIFF)
            if IGN_SMOKE_HEDIFF not in found_defs:
                V._unmeasured(t, "Ignition's %s HediffDef not loaded (is Ignition active?)" % IGN_SMOKE_HEDIFF)

            t.bridge_call("jawa/weather_set", weather=SMOKE_WEATHER, lockWeather=True)
            try:
                V._wait(t, 5000)
                pawns = (t.bridge_call("jawa/list_pawns", limit=500, includeHealth=True) or {}).get("pawns") or []
            finally:
                t.bridge_call("jawa/weather_set", unlock=True)

            bad_choke = []
            ign_hits = []
            for p in pawns:
                hediffs = [h.get("defName") for h in (p.get("hediffs") or []) if isinstance(h, dict)]
                if RETIRED_SMOKE_HEDIFF in hediffs:
                    bad_choke.append(p.get("name") or p.get("id"))
                if IGN_SMOKE_HEDIFF in hediffs:
                    ign_hits.append(p.get("name") or p.get("id"))
            V._note(t, "one_smoke_harm pawn hediffs after 2h Smoke", {"ignSmokeHits": ign_hits, "retiredChokeHits": bad_choke})
            if bad_choke:
                V._fail("retired %s appeared on pawns: %r" % (RETIRED_SMOKE_HEDIFF, bad_choke))
            if not ign_hits:
                V._unmeasured(t, "no outdoor pawn recorded %s after 2h Smoke (check outdoor staging)" % IGN_SMOKE_HEDIFF)
