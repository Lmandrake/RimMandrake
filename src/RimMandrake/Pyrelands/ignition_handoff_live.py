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
# Off-centre pad on the 250x250 site map (colonists stand near 125,125; validation.py:96).
# HARNESS_REPAIR_CAUSE_04403525 (J20261207T100741Z-90bd6a.a1): staging the smoke shelter at
# (mw//2, mh//2) via jawa/make_empty_room ran GenDebug.ClearArea over the colony centre and
# vanished colonist Human75828 without a corpse.
PAD_SMOKE_HANDOFF = (160, 160)
PAD_STEP = 5
AVOID_REACH = 2


def _parse_kv(text):
    out = {}
    for part in str(text or "").split(";"):
        if "=" in part:
            k, v = part.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def smoke_shelter_geometry(anchor):
    """Pure. Staging cells for one_ash_one_smoke_harm around `anchor` (x, z): a 7x7 steel shelter
    with 23 walls + 1 non-corner door and an outdoor subject cell inside the cleared rect."""
    x, z = anchor
    room = (x - 3, z - 3, 7, 7)
    door = (x + 3, z)
    walls = [
        (cx, cz)
        for cx in range(x - 3, x + 4)
        for cz in range(z - 3, z + 4)
        if (cx in (x - 3, x + 3) or cz in (z - 3, z + 3)) and (cx, cz) != door
    ]
    return {
        "clear": (x - 4, z - 4, 21, 9),
        "room": room,
        "walls": walls,
        "door": door,
        "outdoor": (x + 12, z),
        "sheltered": (x, z),
    }


def _fits_rect(rect, size):
    x, z, w, h = rect
    return x >= 0 and z >= 0 and x + w <= size[0] and z + h <= size[1]


def _rect_blocked(rect, avoid, reach=AVOID_REACH):
    x, z, w, h = rect
    for cx, cz in avoid or ():
        if cx is None or cz is None:
            continue
        if cx + reach >= x and cx - reach < x + w and cz + reach >= z and cz - reach < z + h:
            return True
    return False


def pick_smoke_pad(size, avoid, first=PAD_SMOKE_HANDOFF, step=PAD_STEP):
    """Pure. Pick an anchor whose clear rect fits `size` and clears every cell in `avoid` (living
    pawns and undestroyable map things). Tries `first` first, then the nearest grid point."""
    mw, mh = size
    candidates = [tuple(first)] + sorted(
        ((ax, az) for ax in range(0, mw, step) for az in range(0, mh, step)),
        key=lambda a: ((a[0] - first[0]) ** 2 + (a[1] - first[1]) ** 2, a),
    )
    seen = set()
    for anchor in candidates:
        if anchor in seen:
            continue
        seen.add(anchor)
        geo = smoke_shelter_geometry(anchor)
        if _fits_rect(geo["clear"], size) and not _rect_blocked(geo["clear"], avoid):
            return anchor
    return None


def _smoke_avoid_cells(t, V):
    """Living pawns and undestroyable map things that the smoke shelter pad must stay clear of."""
    avoid = []
    pawns_r = t.bridge_call("jawa/list_pawns", limit=500)
    if (not isinstance(pawns_r, dict) or pawns_r.get("success") is False
            or not isinstance(pawns_r.get("pawns"), list) or bool(pawns_r.get("truncated"))):
        V._unmeasured(t, "SITE: list_pawns unreadable while choosing smoke pad: %r" % (str(pawns_r)[:200],))
    for p in pawns_r["pawns"]:
        if not p.get("dead") and p.get("x") is not None and p.get("z") is not None:
            avoid.append((p["x"], p["z"]))
    for defname in getattr(V, "RUIN_NOT_A_RUIN", ()):
        r = t.bridge_call("jawa/list_things", defName=defname, limit=500)
        if (not isinstance(r, dict) or r.get("success") is False or not isinstance(r.get("things"), list)
                or ("countMatched" in r and len(r["things"]) != r["countMatched"])
                or bool(r.get("truncated"))):
            V._unmeasured(t, "SITE: list_things(%s) unreadable while choosing smoke pad: %r" % (defname, str(r)[:200]))
        for th in r["things"]:
            if th.get("x") is not None and th.get("z") is not None:
                avoid.append((th["x"], th["z"]))
    return avoid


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
            # Stage on an off-centre pad clear of living pawns and undestroyable things, and build the
            # shelter with build_batch + set_roof_batch instead of make_empty_room (GenDebug.ClearArea
            # vanishes pawns without leaving a corpse; HARNESS_REPAIR_CAUSE_04403525).
            V._isolate(t)
            V._extinguish(t)
            mw, mh = V._map_size(t)
            anchor = pick_smoke_pad((mw, mh), _smoke_avoid_cells(t, V))
            if anchor is None:
                V._unmeasured(t, "SITE: no clear smoke-shelter pad on %r away from pawns and undestroyable things" % ((mw, mh),))
            V._pad(t, anchor)
            geo = smoke_shelter_geometry(anchor)
            V._open_ground(t, geo["clear"])
            ops = ";".join(["Wall:%d,%d" % c for c in geo["walls"]] + ["Door:%d,%d" % geo["door"]])
            built = t.bridge_call("jawa/build_batch", ops=ops, stuff="Steel", faction="player")
            if not isinstance(built, dict) or built.get("success") is False or built.get("survived") != len(geo["walls"]) + 1:
                V._unmeasured(t, "the smoke shelter walls/door were not fully built: %r" % (built,))
            roof = t.bridge_call("jawa/set_roof_batch", ops="RoofConstructed:%s" % V._rs(geo["room"]))
            if (not isinstance(roof, dict) or roof.get("success") is False
                    or roof.get("cellsFailedVerify") != 0 or roof.get("cellsOutOfBounds") != 0):
                V._unmeasured(t, "the smoke shelter roof was not fully built: %r" % (roof,))
            subjects = []
            try:
                for cell in (geo["outdoor"], geo["sheltered"]):
                    pawn = V._spawn_colonist(t, *cell)
                    if not pawn:
                        V._unmeasured(t, "could not spawn smoke subject at %r" % (cell,))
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
                undraft_failures = {}
                for pawn, _ in subjects:
                    try:
                        V._session_call(t, "jawa/set_draft", pawnId=pawn, drafted=False)
                    except Exception as ex:  # noqa: BLE001 - attempt cleanup for every subject
                        undraft_failures[pawn] = str(ex)
                if undraft_failures:
                    # A complete roster can confirm a vanished subject. An unreadable roster
                    # leaves the refusal unresolved and must reach the shared teardown verdict.
                    try:
                        roster = V._session_call(t, "jawa/list_pawns", limit=500)
                        rows = roster.get("pawns")
                        present = None
                        if isinstance(rows, list) and not roster.get("truncated"):
                            present = {p["id"] for p in rows if not p.get("dead")}
                    except Exception:  # noqa: BLE001 - preserve the component verdict
                        present = None
                    for pawn, why in undraft_failures.items():
                        V._note(t, "smoke subject undraft failed (%s)" % pawn, why)
                        if present is None or pawn in present:
                            V._GEN.setdefault("teardown_bad", []).append(
                                "smoke subject %s undraft: %s" % (pawn, why))
