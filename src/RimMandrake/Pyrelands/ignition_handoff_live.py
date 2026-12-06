"""Live scenes for Pyrelands 0.3.0 Ignition handoff bars:
  - sc_burn_comes_from_upwind (bar burn_comes_from_upwind)
  - sc_one_ash_one_smoke_harm (bar one_ash_one_smoke_harm)

Registered onto validation.py's suite via register(suite, env) so northstar_driver runs them:
    python.exe src/RimMandrake/Utils/northstar_driver/cli.py run --mod Pyrelands --plan src/RimMandrake/Pyrelands/northstar_plan.py --no-record --chains burn_comes_from_upwind
    python.exe src/RimMandrake/Utils/northstar_driver/cli.py run --mod Pyrelands --plan src/RimMandrake/Pyrelands/northstar_plan.py --no-record --chains one_ash_one_smoke_harm
"""
import math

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


def front_evidence(origin, letter_target, bearing, fires):
    """The letter points to the ignition, and another fire sits downwind of it."""
    return letter_target == origin and any(
        upwind_dot(x, z, *origin, bearing) < -1e-6 for x, z in fires
    )


def smoke_evidence(outdoor, sheltered):
    return IGN_SMOKE_HEDIFF in outdoor and IGN_SMOKE_HEDIFF not in sheltered and (
        RETIRED_SMOKE_HEDIFF not in outdoor | sheltered
    )


def _hediffs(row):
    health = (row or {}).get("health") or {}
    rows = health.get("hediffs")
    if not isinstance(rows, list):
        return None
    return {h.get("def") or h.get("defName") for h in rows if isinstance(h, dict)}


def register(suite, V):
    @suite.chain("burn_comes_from_upwind")
    @V._teardown(fire=True, weather=True)
    def burn_comes_from_upwind(t):
        """Drive the ordinary scheduled beat under three wind bearings."""
        V._independent(t)
        with V._comp(t, "burn_comes_from_upwind"):
            if not V._live(t):
                return
            V._set(t, dict(fireClockEnabled=True, fireHawkSpreadEnabled=False,
                           furnaceThermalEnabled=False, burnLineEnabled=False))
            V._sky(t, "Clear")
            mw, mh = V._map_size(t)
            cx, cz = mw // 2, mh // 2

            def call(method, **kw):
                return V._ok(t.bridge_call("jawa/static_call", type=PYRE_FRONT, method=method, **kw), method)

            try:
                for bearing in (0, 120, 240):
                    V._extinguish(t)
                    if str(call("SetFrontWindForTest", args=str(bearing)).get("result")).lower() != "true":
                        V._unmeasured(t, "could not stage Ignition wind %d" % bearing)
                    V._wait(t, 30)
                    if str(call("ForceFrontForTest").get("result")).lower() != "true":
                        V._unmeasured(t, "could not arm the scheduled front")
                    V._wait(t, 60)
                    row = _parse_kv(call("ProbeScheduledFront").get("result"))
                    V._note(t, "scheduled front at wind %d" % bearing, row)
                    if row.get("status") != "Lit":
                        V._fail("scheduled front did not light on the fuelled fixture: %r" % row)
                    used = float(row["bearing"])
                    if abs((used - bearing + 180) % 360 - 180) > 1:
                        V._unmeasured(t, "wind fixture did not take: requested %s, read %s" % (bearing, used))
                    origin = int(row["x"]), int(row["z"])
                    target = tuple(map(int, row["letter"].split(","))) if "letter" in row else None
                    if upwind_dot(*origin, cx, cz, used) < 0.50:
                        V._fail("scheduled front started outside the upwind edge: %r" % row)
                    if target != origin:
                        V._fail("Burn letter pointed at %r, expected the ignition at %r" % (target, origin))
                    V._wait(t, 2500)
                    fires = V._r6_fires(t)
                    if not front_evidence(origin, target, used, fires):
                        V._fail("no new fire downwind of the scheduled ignition at %r" % (origin,))
            finally:
                V._session_call(t, "jawa/static_call", type=PYRE_FRONT, method="SetFrontWindForTest", args="-1")

    @suite.chain("one_ash_one_smoke_harm")
    @V._teardown(fire=True, weather=True)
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
            found_defs = {d.get("defName") for d in (defs_r.get("defs") or []) if isinstance(d, dict) and d.get("found") is True}
            if RETIRED_SMOKE_HEDIFF in found_defs:
                V._fail("retired second lung condition %s is still loaded" % RETIRED_SMOKE_HEDIFF)
            if IGN_SMOKE_HEDIFF not in found_defs:
                V._unmeasured(t, "Ignition's %s HediffDef not loaded (is Ignition active?)" % IGN_SMOKE_HEDIFF)

            # Draft both subjects in place so they stay exposed or sheltered throughout the reading.
            V._isolate(t)
            V._extinguish(t)
            mw, mh = V._map_size(t)
            x, z = mw // 2, mh // 2
            V._open_ground(t, (x - 4, z - 4, 21, 9))
            room = V._ok(t.bridge_call("jawa/make_empty_room", rect=V._rs((x - 3, z - 3, 7, 7)),
                                stuffDef="Steel", doorDef="Door", roofDef="RoofConstructed"), "smoke shelter")
            if room.get("cellsWalled") != 24 or room.get("cellsFloored") != 49:
                V._unmeasured(t, "the smoke shelter was not fully built: %r" % room)
            subjects = []
            try:
                for cell in ((x + 12, z), (x, z)):
                    pawn = V._spawn_colonist(t, *cell)
                    subjects.append((pawn, cell))
                    V._ok(t.bridge_call("jawa/set_draft", pawnId=pawn, drafted=True), "draft smoke subject")

                def read_subjects():
                    readings = []
                    for pawn, cell in subjects:
                        row = V._pawn_row(t, pawn, health=True)
                        hediffs = _hediffs(row)
                        if hediffs is None or (row.get("x"), row.get("z")) != cell:
                            V._unmeasured(t, "smoke subject %s missing health or displaced from %r" % (pawn, cell))
                        readings.append(hediffs)
                    return readings

                if any({IGN_SMOKE_HEDIFF, RETIRED_SMOKE_HEDIFF} & h for h in read_subjects()):
                    V._unmeasured(t, "smoke subjects did not start with clean lungs")
                V._sky(t, SMOKE_WEATHER)
                V._wait(t, 5000)
                outdoors, sheltered = read_subjects()
                V._note(t, "smoke hediffs after exposure", [sorted(outdoors), sorted(sheltered)])
                if not smoke_evidence(outdoors, sheltered):
                    V._fail("expected only Ignition smoke harm outdoors and clean lungs in the closed room")
            finally:
                for pawn, _ in subjects:
                    V._session_call(t, "jawa/set_draft", pawnId=pawn, drafted=False)
