"""validation.py -- modcheck suite for RimMandrake: Environmental Hazards Kit (mandrake.rm.environmentalhazards).

First north-star script (ENVIRONMENTAL_HAZARDS_FIRST_SCRIPT_1). Walk: design/validation_walks/RimMandrake/EnvironmentalHazards.md.
A SHARED mechanics kit: nothing here names a campaign. It ships a handful of its own defs (gas bases, contact-venom plant and
hediff, stats, jobs, think trees) plus ~50 mechanisms that content mods opt into by XML. This assembly's own surface that a
bridge can read without a generated map is: its defs, its Mod Settings (RM_EnvironmentalHazardsSettings, 60+ public static
fields incl. waterTruceRadius, waterTruceSuppressionEnabled, waterTruceRetributionEnabled), and the Harmony rules it arms at
startup. Each rule logs `rule NOT armed` and carries on when its engine target has moved, so an armed-rule read is the real
check that a mechanism is wired.

CHAINS
  defs_resolve        every concrete def under Defs/ (parsed from the XML) resolves live; a control reads notFound.
  settings_roundtrip  every `public static` bool/int/float of RM_EnvironmentalHazardsSettings (parsed from the C#): get, set to
                      a different value, read back, restore. Numerics compared numerically.
  harmony_rules_armed one component per Harmony rule the kit arms (type, method, prefix|postfix, patch method, owner id).
  contact_venom_wiring RM_VenomvineVenom is a lethal hediff (lethalSeverity 1.0, the number the lethal-off toggle holds under).
  map_mechanics_wiring each of the 12 mechanics: toggle gates its Source file (offline), toggle live-readable, kit-shipped defs resolve.
  map_mechanics       gas, area attacks, weather conditions, water truce, boles, tar, glasswalk...: UNMEASURED, each with the
                      reason (needs a generated biome map / an incident / game days; this run may not drive them).
  launch_held_colonist_warning  the gravship launch confirmation (vanilla's own dialog) names a colonist sealed in a brine
                      jacket with what holds them; it is vanilla with nobody held and with the setting off.

  rot_sweep_no_freeze the accelerated-rot sweep's largest single tick on a fresh RM_TheRot map is under 50 ms
                      (live_rot_sweep_freeze.py; UNMEASURED off an RM_TheRot map or under 1,000 filth).

STATIC: `python3 validation.py` -> `STATIC: PASS (0 findings)`; needs no game.

## anti-guessing notes
RIMMANDRAKE_ISOLATE_GAME_FREEZES_SMALLEST_LIST_BEYOND_ONE_MOD (ArchBig, 21-mod FlowWorks list, RM_TheRot quicktests,
2026-12-03). The 50-100 ms freezes that every perf row measured "mod on or off" were tick work of our mods, not the engine.
  RULED OUT: one game-wide cause. The 10- and 11-mod lists (Harmony, Core, 5 DLC, bridge, camera) showed 0 of 36 running
             5 s windows over 50 ms in the always-on TPS record; 96% of the windows with a frame over 50 ms were one slow
             TICK (the frame's sim time ~= the gap).
  RULED OUT: garbage collection as the main cause. A gen-0 GC frame is ~50 ms (32 of 39 over 40 ms), but GC frames were
             32 of 637 freezes in 122 RM_FrameProbe CSVs.
  RULED OUT: vsync. Direct3D's 'vsync is broken' line is written when another game window appears; ~140-300 fps is a
             focused window running uncapped (focused windows: fps median 221, unfocused 60).
  RULED OUT: the sweep's whole-map scan. 41k things checked for CompRottable cost ~4 ms a sweep; the outdoor test 18 ms
             over 36k filth visits. THE COST: vanilla Filth.ThinFilth, ~0.5 ms a call (mostly the filth it destroys),
             2,629 ms over 5,252 thins. It is the clearing of map-gen filth (1,232 -> 454 filth in 3,000 ticks), so a
             fresh map, which every test scene is, is the case to read.
  CAUSE: RM_MapComponent_AcceleratedRot swept everything in the one tick of 250: 185-475 ms. Fix: the sweep strided
         over the period (RM_RotSweepKernel). Contiguous slices still made a 32.9 ms tick (filth lies in spawn-order
         runs); strided, 5.9 ms.
"""
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
SETTINGS = "RimMandrake.EnvironmentalHazards.RM_EnvironmentalHazardsSettings"
HARMONY_ID = "mandrake.rm.environmentalhazards"
CONTROL_ABSENT = "ThingDef/RM_EnvironmentalHazardsNoSuchDef_ZZ"
_FIELD = re.compile(r"public\s+static\s+(bool|int|float)\s+(\w+)\s*=\s*([^;]+);")

# (target type, target method, kind, patch method name, Mod Settings toggle gating the rule or None)
RULES = (
    ("GenCelestial", "CurCelestialSunGlow", "postfixes", "CurCelestialSunGlow_Postfix", "biomeGlowMultiplierEnabled"),
    ("ConditionalStatAffecter_InSunlight", "Applies", "postfixes", "InSunlightApplies_Postfix", "biomeGlowMultiplierEnabled"),
    ("PathFinder", "CreateRequest", "prefixes", "CreateRequest_Prefix", "bodySizeBarrierEnabled"),
    ("Pawn_PathFollower", "GetPawnCellBaseCostOverride", "postfixes", "GetPawnCellBaseCostOverride_Postfix", "bodySizeBarrierEnabled"),
    ("Thing", "PostApplyDamage", "postfixes", "PostApplyDamage_Postfix", "waterTruceRetributionEnabled"),
    ("FoodUtility", "IsAcceptablePreyFor", "postfixes", "IsAcceptablePreyFor_Postfix", "waterTruceSuppressionEnabled"),
    ("JobDriver_PredatorHunt", "MakeNewToils", "postfixes", "MakeNewToils_Postfix", "waterTruceSuppressionEnabled"),
    ("WildPlantSpawner", "CalculatePlantsWhichCanGrowAt", "postfixes", "CalculatePlantsWhichCanGrowAt_Postfix", "leachmossEnabled"),
    ("GenStep_GravshipMarker", "Generate", "postfixes", "Generate_Postfix", "biomeArrivalLettersEnabled"),
    ("IncidentWorker", "ChanceFactorNow", "postfixes", "ChanceFactorNow_Postfix", "crecheDespoilMemoryEnabled"),
    ("CompTemperatureRuinable", "CompTick", "prefixes", "CompTick_Prefix", "livePrepStrictViability"),
    ("JobGiver_OptimizeApparel", "ApparelScoreRaw", "transpilers", "ApparelScoreRaw_Transpiler", "hazardApparelAIAwarenessEnabled"),
    ("TradeDeal", "TryExecute", "prefixes", "TryExecute_Prefix", "treasureConscienceEnabled"),
    ("TradeDeal", "TryExecute", "postfixes", "TryExecute_Postfix", "treasureConscienceEnabled"),
    # SUMP_FREE_TIER_MOVE_BUILD_1: save back-compat for renamed defs; always armed, no toggle by design
    ("BackCompatibility", "BackCompatibleDefName", "postfixes", "BackCompatibleDefName_Postfix", None),
    ("BackCompatibility", "BackCompatibleTerrainWithShortHash", "postfixes", "BackCompatibleTerrainWithShortHash_Postfix", None),
    ("Plant", "IngestedCalculateAmounts", "postfixes", "IngestedCalculateAmounts_Postfix", "grazingSuppressionHookEnabled"),
    # LAUNCH_HELD_COLONIST_WARNING_1 A2: the launch confirmation's held-colonist postfix armed on the load
    ("GravshipUtility", "PreLaunchConfirmation", "postfixes", "PreLaunchConfirmation_Postfix",
     "launchHeldColonistWarningEnabled"),
)


def shipped_defs():
    """[(DefType, defName)] for every non-abstract top-level def under Defs/, from the XML (never a hand list)."""
    out = []
    for dp, _d, files in os.walk(os.path.join(HERE, "Defs")):
        for fn in sorted(files):
            if fn.endswith(".xml"):
                for el in ET.parse(os.path.join(dp, fn)).getroot():
                    nm = el.find("defName") if isinstance(el.tag, str) else None
                    if nm is not None and nm.text and el.get("Abstract", "").lower() != "true":
                        out.append((el.tag, nm.text.strip()))
    return sorted(set(out))


SHIPPED = shipped_defs()


def _settings_src():
    return open(os.path.join(HERE, "Source", "RM_EnvironmentalHazardsMod.cs"), encoding="utf-8").read()


def settings_fields():
    """{name: type} for every scalar `public static` field of RM_EnvironmentalHazardsSettings, read from the C#."""
    body = _settings_src().split("class RM_EnvironmentalHazardsSettings", 1)[1].split("ExposeData", 1)[0]
    return dict((m.group(2), m.group(1)) for m in _FIELD.finditer(re.sub(r"//[^\n]*", "", body)))


LIVING_MAP_CONSTS = ("ScanIntervalTicks", "MinRewriteCells", "SoffethDelayTicks", "SoffethIntervalTicks", "SoffethRingSize",
                     "SoffethRingInner", "SoffethRingOuter", "MouseRerouteDelayTicks", "CrustSetTicks", "MarginDelayTicks",
                     "MarginSproutChancePerScan", "MaxMarginSproutsPerScan")


def _living_map_findings(comp_src=None, dread_src=None, mod_src=None):
    """SUMP_TAR_LIVING_SYSTEMS_1 part 1 first script (offline): the responders are wired, gated, PROVISIONAL-marked and
    their pacing is internally consistent. Red on any of those, so a toggle that gates nothing, a mouse-line that never
    re-routes, or a margin that can never reach the crust before it sets is caught without a game."""
    src = os.path.join(HERE, "Source")
    rd = lambda f: open(os.path.join(src, f), encoding="utf-8").read()
    comp_src = comp_src if comp_src is not None else rd("RM_MapComponent_SumpLivingMap.cs")
    dread_src = dread_src if dread_src is not None else rd("RM_MapComponent_DreadField.cs")
    mod_src = mod_src if mod_src is not None else _settings_src()
    bad, vals = [], {}
    for name in LIVING_MAP_CONSTS:
        m = re.search(r"public const (?:int|float) %s = ([0-9.]+)f?;([^\n]*)" % name, comp_src)
        if not m:
            bad.append("living map: constant %s not found" % name)
            continue
        vals[name] = float(m.group(1))
        if "PROVISIONAL" not in m.group(2):
            bad.append("living map: %s is not marked PROVISIONAL (owner ruling 2026-10-03)" % name)
    if len(vals) == len(LIVING_MAP_CONSTS):
        if not 1 <= vals["SoffethRingSize"] <= 12:
            bad.append("living map: SoffethRingSize %g outside 1..12" % vals["SoffethRingSize"])
        if not 0 < vals["SoffethRingInner"] < vals["SoffethRingOuter"]:
            bad.append("living map: soffeth ring inner/outer radius not 0 < inner < outer")
        if not 0 < vals["MouseRerouteDelayTicks"] < vals["CrustSetTicks"]:
            bad.append("living map: fresh crust sets before mice ever re-route (MouseRerouteDelayTicks >= CrustSetTicks)")
        if not vals["MarginDelayTicks"] < vals["CrustSetTicks"]:
            bad.append("living map: mirrelin can never reach new glass before the crust drops out (MarginDelayTicks >= CrustSetTicks)")
        if not 0 < vals["MarginSproutChancePerScan"] <= 1:
            bad.append("living map: MarginSproutChancePerScan not in (0,1]")
        if vals["ScanIntervalTicks"] <= 0 or vals["MinRewriteCells"] < 1:
            bad.append("living map: scan interval / rewrite threshold not positive")
    tick = comp_src.split("MapComponentTick", 1)[1].split("public void Step", 1)[0] if "MapComponentTick" in comp_src else ""
    if "sumpLivingMapEnabled" not in tick or "BiomeCarriesSumpFlora" not in tick:
        bad.append("living map: MapComponentTick is not gated on sumpLivingMapEnabled AND the Sump-flora biome gate")
    isd = dread_src.split("public bool IsDreaded", 1)[1].split("private void Rebuild", 1)[0] if "public bool IsDreaded" in dread_src else ""
    if "IsFreshCrust" not in isd:
        bad.append("living map: DreadField.IsDreaded never consults IsFreshCrust -- mouse-lines cannot re-route")
    ui = mod_src.split("DoWindowContents", 1)[-1]
    m = re.search(r'"Sump living map pace: "[^;]*;\s*list\.Label\(([^;]*)\);', ui)
    if not m or "PROVISIONAL" not in m.group(1):
        bad.append("living map: the pace setting's explanation does not say PROVISIONAL")
    if "public static string ProofRewrite(string mode)" not in comp_src:
        bad.append("living map: live proof hook RM_SumpLivingMapProof.ProofRewrite missing")
    return bad


# map_mechanics wiring: (component, Mod Settings toggle, Source file that must consult it in a branch, defs that must resolve live)
MECHANICS = (
    ("gas_emitters", "gasEmittersEnabled", "CompActiveGasEmitter.cs", ()),
    ("gas_screened_by_aerosol_screen", "screenStopsSporesEnabled", "Gas_Damaging.cs", ()),
    ("periodic_area_attack", "areaAttacksEnabled", "HediffComp_PeriodicAreaAttack.cs", ()),
    ("environmental_weather", "environmentalDamageEnabled", "GameCondition_EnvironmentalWeather.cs", ()),
    ("scaled_explosion_death_action", "scaledExplosionsEnabled", "DeathActionWorker_ScaledExplosion.cs", ()),
    ("water_truce_retribution", "waterTruceRetributionEnabled", "RM_MapComponent_WaterTruce.cs",
     ("MentalStateDef/RM_WaterTruceRetribution",)),
    ("living_boles_regrowth", "livingRegrowthEnabled", "RM_MapComponent_LivingRegrowth.cs", ()),
    ("stranding_pools", "strandingPoolsEnabled", "RM_MapComponent_StrandingPools.cs",
     ("ThinkTreeDef/RM_ThinkTree_StrandingBehaviors",)),
    ("tar_coating", "tarCoatingEnabled", "RM_Comp_TarCoatingSource.cs", ()),
    ("accelerated_rot", "acceleratedRotEnabled", "RM_MapComponent_AcceleratedRot.cs", ()),
    ("sheen_scald", "sheenExposureEnabled", "RM_HediffComp_SheenExposure.cs",
     ()),
    ("venomvine_scratch", "contactVenomEnabled", "MapComponent_ContactVenom.cs",
     ("DamageDef/RM_VenomvineScratch", "ThingDef/RM_Venomvine", "ThingDef/RM_VenomvineThicket", "HediffDef/RM_VenomvineVenom")),
    ("living_boles_genstep", "livingBolesEnabled", "RM_GenStep_LivingBoles.cs", ()),
)


def _crackfall_findings(src=None):
    """MIRRELBOLE_FIX_TICK_NRE_THIRTY_FIVE_TIMES: vanilla Plant.TickLong reads base.Map after base.TickLong() with no second
    Destroyed check, so a comp must never destroy its plant in CompTickLong: the fall waits for the map's next tick."""
    if src is None:
        with open(os.path.join(HERE, "Source", "RM_CompCrackFall.cs"), encoding="utf-8") as fh:
            src = fh.read()
    bad = []
    comp, _, rest = src.partition("class RM_MapComponent_DeferredTreeFall")
    body = "\n".join(line.split("//", 1)[0] for line in comp.splitlines())
    if "FellTree(" in body:
        bad.append("crack fall: RM_CompCrackFall calls FellTree inside the tick (the Plant.TickLong NRE)")
    if "RM_MapComponent_DeferredTreeFall>()?.Enqueue(tree)" not in body:
        bad.append("crack fall: RM_CompCrackFall never queues its tree")
    if "Mathf.Max(0, warnTicksRemaining - elapsedTicks)" not in body:
        bad.append("crack fall: the countdown can go negative, and a lost queue entry forgets the crack")
    drain = rest.partition("class RM_CrackFallProof")[0]
    if "MapComponentTick" not in drain or "RM_TreeFallUtility.FellTree(" not in drain:
        bad.append("crack fall: the deferred queue never fells")
    if "public static string Stage(string unused)" not in rest or "public static string Read(string unused)" not in rest:
        bad.append("crack fall: live proof hook RM_CrackFallProof missing")
    return bad


def _gnaw_fall_findings(src=None):
    """RIMMANDRAKE_FIX_KRANNOCK_GNAW_JOB_NRE_ON_ONE_SEVEN: the gnawer stands next to its tree, and FellTree's swath can kill
    or down it. A dead pawn's stances are null (PawnComponentsUtility.RemoveComponentsOnKilled), and
    JobDriver.TryActuallyStartNextToil reads pawn.stances first, so a ReadyForNextToil after the fall with no check that
    the driver still runs is the NRE 'Exception in JobDriver tick ... RM_JobDriver_GnawTreeBase (toilIndex=1)'."""
    if src is None:
        with open(os.path.join(HERE, "Source", "RM_JobDriver_GnawTreeBase.cs"), encoding="utf-8") as fh:
            src = fh.read()
    body = "\n".join(line.split("//", 1)[0] for line in src.replace("\r\n", "\n").splitlines())
    _, found, after = body.partition("RM_TreeFallUtility.FellTree(")
    if not found:
        return ["gnaw fall: RM_JobDriver_GnawTreeBase never fells its tree"]
    _, _, after_fall = after.partition(";")
    guard = (
        r"\s*if\s*\(\s*ended\s*\|\|\s*pawn\.Dead\s*\|\|\s*pawn\.Destroyed\s*\)"
        r"\s*\{\s*return\s*;\s*\}\s*ReadyForNextToil\(\)"
    )
    if not re.match(guard, after_fall):
        return ["gnaw fall: RM_JobDriver_GnawTreeBase starts its next toil after the fall with no check that the driver "
                "ended or the gnawer died (the toil-1 NRE)"]
    return []


def gate_findings(comp_name=None):
    """Offline: each mechanic's Source file consults its toggle inside a branch (if/return/&&/||), so a toggle that gates
    nothing is red. Returns [message]."""
    bad = []
    for name, toggle, fn, _defs in MECHANICS:
        if comp_name and name != comp_name:
            continue
        try:
            src = open(os.path.join(HERE, "Source", fn), encoding="utf-8").read()
        except IOError:
            bad.append("%s: Source/%s not found" % (name, fn))
            continue
        if not re.search(r"(?:if|return|while)[^;{\n]*\b%s\b|(?:&&|\|\|)[^;\n]*\b%s\b|\b%s\b[^;\n]*(?:&&|\|\||\?)"
                         % (toggle, toggle, toggle), re.sub(r"//[^\n]*", "", src)):
            bad.append("%s: Source/%s never branches on %s (the toggle gates nothing there)" % (name, fn, toggle))
    return bad


def static_checks():
    bad = []
    if len(SHIPPED) < 10:
        return ["only %d defs parsed from Defs/ (sanity probe failed)" % len(SHIPPED)]
    fields = settings_fields()
    if len(fields) < 30:
        return ["settings probe found only %d scalar fields (sanity probe failed)" % len(fields)]
    for need in ("waterTruceRadius", "waterTruceSuppressionEnabled", "waterTruceRetributionEnabled", "hazardDamageMultiplier"):
        if need not in fields:
            bad.append("settings probe did not see %s" % need)
    body = _settings_src().split("ExposeData", 1)[1]
    scribed, ui = body.split("DoWindowContents", 1)
    for n in fields:
        if '"%s"' % n not in scribed:
            bad.append("settings field %s is not Scribed" % n)
        if not re.search(r"\b%s\b" % n, ui):
            bad.append("settings field %s has no control or reset in DoWindowContents" % n)
    srcdir = os.path.join(HERE, "Source")
    allsrc = ""
    proj = open(os.path.join(srcdir, "RM_EnvironmentalHazards.csproj"), encoding="utf-8").read()
    for fn in sorted(os.listdir(srcdir)):
        if fn.endswith(".cs"):
            allsrc += open(os.path.join(srcdir, fn), encoding="utf-8").read()
            if 'Compile Include="%s"' % fn not in proj:
                bad.append("%s is not in the csproj (compiles into nothing)" % fn)
    for typ, meth, _kind, patch, toggle in RULES:
        if not re.search(r"\b%s\b" % patch, allsrc):
            bad.append("rule patch method %s not found in Source/" % patch)
        if toggle and toggle not in fields:
            bad.append("rule %s.%s names toggle %s, not a settings field" % (typ, meth, toggle))
    if ("HediffDef", "RM_VenomvineVenom") not in SHIPPED:
        bad.append("HediffDef RM_VenomvineVenom missing")
    else:
        hd = ET.parse(os.path.join(HERE, "Defs", "HediffDefs", "RM_Hediffs_ContactVenom.xml")).getroot()
        if not any(float(e.findtext("lethalSeverity") or 0) > 0 for e in hd if isinstance(e.tag, str)):
            bad.append("RM_VenomvineVenom has no lethalSeverity (the lethal-off toggle holds under it)")
    bad.extend(_living_map_findings())
    bad.extend(_crackfall_findings())
    bad.extend(_gnaw_fall_findings())
    bad.extend(gate_findings())
    if not os.path.isfile(os.path.join(HERE, "..", "..", "..", "design", "validation_walks", "RimMandrake", "EnvironmentalHazards.md")):
        bad.append("walk missing")
    return bad


try:
    _UTILS = os.path.join(HERE, "..", "Utils")
    if os.path.isdir(_UTILS) and _UTILS not in sys.path:
        sys.path.insert(0, _UTILS)
    from modcheck import Suite, ExpectationFailed, RowDone
except ImportError:
    Suite = None


def _build_suite():
    suite = Suite("EnvironmentalHazards")
    suite.toggles = sorted(settings_fields())

    def _live(t):
        return t.session is not None and not t.upstream_failed

    def _unmeasured(t, why):
        t.upstream_reason = "UNMEASURED: " + why
        t.upstream_failed = True

    def _raw(t, action, field, value=None):
        if value is not None:
            r = t.session.call("jawa/mod_settings_field", typeName=SETTINGS, action=action, field=field, value=str(value))
        else:
            r = t.session.call("jawa/mod_settings_field", typeName=SETTINGS, action=action, field=field)
        return r if isinstance(r, dict) else {}

    def _same(ty, a, b):
        if ty == "bool":
            return str(a).lower() == str(b).lower()
        return a is not None and b is not None and abs(float(a) - float(b)) <= 1e-4 * max(1.0, abs(float(b)))

    @suite.chain("defs_resolve")
    def defs_resolve(t):
        with t.component("control_probe_can_say_absent", beyond_toggle=True):
            r = t.bridge_call("jawa/get_defs", defs=CONTROL_ABSENT, fields="defName", limit=2)
            if _live(t):
                if not isinstance(r, dict) or r.get("success") is False:
                    raise ExpectationFailed("get_defs failed outright on the control: %r" % r)
                if int(r.get("foundCount", 0)) != 0 or not r.get("notFound"):
                    raise ExpectationFailed("control def reads as present: %r" % r)
        with t.component("every_shipped_def_resolves", beyond_toggle=True):
            names = ["%s/%s" % p for p in SHIPPED]
            missing, ok = [], 0
            for i in range(0, len(names), 40):      # batches: a long defs string risks the 30 s reply timeout
                chunk = names[i:i + 40]
                r = t.bridge_call("jawa/get_defs", defs=";".join(chunk), fields="defName", limit=60)
                if not _live(t):
                    continue
                if not isinstance(r, dict) or r.get("success") is False:
                    raise ExpectationFailed("get_defs failed: %r" % r)
                missing.extend(r.get("notFound") or [])
                ok += int(r.get("foundCount", 0))
            if _live(t) and (missing or ok != len(names)):
                raise ExpectationFailed("%d of %d defs resolved; notFound=%r" % (ok, len(names), missing[:8]))

    @suite.chain("settings_roundtrip")
    def settings_roundtrip(t):
        with t.component("settings_probe_finds_fields", beyond_toggle=True):
            f = settings_fields()
            if len(f) < 30 or "waterTruceRadius" not in f:
                raise ExpectationFailed("settings probe found %d fields / no waterTruceRadius (blind regex)" % len(f))
        for field, ty in sorted(settings_fields().items()):
            with t.component("%s_round_trips" % field, toggle=field):
                if not _live(t):
                    continue
                old = _raw(t, "get", field).get("value")
                if old is None:
                    raise ExpectationFailed("%s: get returned no value" % field)
                if ty == "bool":
                    new = "False" if str(old).lower() == "true" else "True"
                elif ty == "int":
                    new = str(int(float(old)) + 1)       # an Int32 field refuses "25.0" (LIVE 2026-10-03)
                else:
                    new = str(float(old) + 1.0)
                try:
                    if not _raw(t, "set", field, new).get("success"):
                        raise ExpectationFailed("%s: set failed" % field)
                    back = _raw(t, "get", field).get("value")
                    if not _same(ty, back, new):
                        raise ExpectationFailed("%s: wrote %s, read %r" % (field, new, back))
                finally:
                    _raw(t, "set", field, old)
                back = _raw(t, "get", field).get("value")
                if not _same(ty, back, old):
                    raise ExpectationFailed("%s did not restore to %r (read %r)" % (field, old, back))

    @suite.chain("harmony_rules_armed")
    def harmony_rules_armed(t):
        with t.component("control_unpatched_method_has_no_owner", beyond_toggle=True):
            r = t.bridge_call("jawa/harmony_patches", typeName="GenCelestial", methodName="NoSuchMethodZZ")
            if _live(t) and isinstance(r, dict) and r.get("success") is True and not r.get("harmonyError"):
                for m in (r.get("methods") or []):
                    for kind in ("prefixes", "postfixes"):
                        if any(p.get("owner") == HARMONY_ID for p in (m.get(kind) or [])):
                            raise ExpectationFailed("a nonexistent method reads as patched by %s" % HARMONY_ID)
            elif _live(t):
                raise ExpectationFailed("UNMEASURED: the control never got an answer, so it proved nothing: %s" % str(r)[:160])
        for typ, meth, kind, patch, toggle in RULES:
            with t.component("%s_%s_%s_armed" % (typ, meth, kind[:-2]), toggle=toggle, beyond_toggle=toggle is None):
                r = t.bridge_call("jawa/harmony_patches", typeName=typ, methodName=meth)
                if not _live(t):
                    continue
                if not isinstance(r, dict) or r.get("success") is not True or r.get("harmonyError"):
                    _unmeasured(t, "harmony_patches could not be asked for %s.%s: %s" % (typ, meth, str(r)[:160]))
                    raise RowDone
                mine = [p for m in (r.get("methods") or []) for p in (m.get(kind) or [])
                        if (p.get("patchMethod") or "").endswith(patch) and p.get("owner") == HARMONY_ID]
                if not mine:
                    raise ExpectationFailed("%s.%s lacks %s %s from %s (target moved? see the 'rule NOT armed' log line)"
                                            % (typ, meth, kind[:-2], patch, HARMONY_ID))

    @suite.chain("def_aliases_resolve")
    def def_aliases_resolve(t):
        # Every RM_DefAliasDef row, through the real patched engine entry points: a save naming
        # the old def (RUT_TarVault, RUT_Tarred, terrain by short hash...) loads as the new one.
        with t.component("saved_old_names_load_as_new_defs", beyond_toggle=True):
            r = t.bridge_call("jawa/static_call", type="RimMandrake.EnvironmentalHazards.RM_DefAliasProof",
                              method="ProofAliases", args="all")
            if not _live(t):
                return
            text = str((r or {}).get("result") or (r or {}).get("value") or r)
            if not text.startswith("PASS"):
                if "FAIL" in text[:4]:
                    raise ExpectationFailed("alias proof: %s" % text[:400])
                _unmeasured(t, "static_call did not answer: %s" % text[:200])

    @suite.chain("sump_living_map")
    def sump_living_map(t):
        # SUMP_TAR_LIVING_SYSTEMS_1: the real component on the current map, synthetic clock, terrain/plants restored.
        for mode in ("on", "off"):
            with t.component("living_map_responders_" + mode, toggle="sumpLivingMapEnabled"):
                r = t.bridge_call("jawa/static_call", type="RimMandrake.EnvironmentalHazards.RM_SumpLivingMapProof",
                                  method="ProofRewrite", args=mode)
                if not _live(t):
                    raise RowDone
                text = str((r or {}).get("result") or (r or {}).get("value") or r)
                if text.startswith("FAIL"):
                    raise ExpectationFailed("living map proof (%s): %s" % (mode, text[:400]))
                if not text.startswith("PASS"):
                    _unmeasured(t, "proof did not answer PASS/FAIL: %s" % text[:200])

    @suite.chain("contact_venom_wiring")
    def contact_venom_wiring(t):
        with t.component("venom_hediff_is_lethal_at_one", toggle="contactVenomLethal"):
            r = t.bridge_call("jawa/get_defs", defs="HediffDef/RM_VenomvineVenom", fields="lethalSeverity", limit=2)
            if _live(t):
                rows = (r or {}).get("defs") or []
                if not isinstance(r, dict) or r.get("success") is False or not rows:
                    raise ExpectationFailed("could not read RM_VenomvineVenom: %r" % r)
                try:
                    ls = float((rows[0].get("fields") or {}).get("lethalSeverity"))
                except (TypeError, ValueError):
                    _unmeasured(t, "get_defs did not return a numeric lethalSeverity: %r" % (rows[0],))
                    return
                if abs(ls - 1.0) > 1e-4:
                    raise ExpectationFailed("lethalSeverity %s, expected 1.0 (the lethal-off hold-under threshold)" % ls)

    @suite.chain("map_mechanics_wiring")
    def map_mechanics_wiring(t):
        # What a bridge CAN read for each of the 12 mechanics with no generated map: its toggle is a live, readable setting, its
        # Source file really branches on it (offline), and the kit-shipped defs the mechanism drives resolve (control proves
        # get_defs can say absent). The effect itself stays UNMEASURED in map_mechanics, each naming the instrument it lacks.
        for name, toggle, _fn, defs in MECHANICS:
            with t.component(name + "_toggle_gates_and_wiring_resolves", toggle=toggle):
                bad = gate_findings(name)
                if bad:
                    raise ExpectationFailed(bad[0])
                if not _live(t):
                    continue
                r = _raw(t, "get", toggle)
                if r.get("success") is False or str(r.get("value")).lower() not in ("true", "false"):
                    raise ExpectationFailed("%s: toggle not readable as a bool: %r" % (toggle, r))
                if defs:
                    d = t.bridge_call("jawa/get_defs", defs=";".join(defs), fields="defName", limit=len(defs) + 2)
                    if not isinstance(d, dict) or d.get("success") is False:
                        _unmeasured(t, "get_defs could not be asked for %s: %s" % (defs, str(d)[:160]))
                        raise RowDone
                    if int(d.get("foundCount", 0)) != len(defs) or d.get("notFound"):
                        raise ExpectationFailed("%s: %d of %d wiring defs resolved; notFound=%r"
                                                % (name, int(d.get("foundCount", 0)), len(defs), d.get("notFound")))

    @suite.chain("map_mechanics")
    def map_mechanics(t):
        blocked = t.upstream_failed
        for name, toggle, why in (
            ("gas_emitters_and_gas_effects", "gasEmittersEnabled",
             "missing instrument: a spawnable emitter ThingDef (this kit ships only abstract gas bases; content mods own the concrete ones) "
             "plus a gas-cell reader (no jawa tool lists Gas things per cell by gas type or concentration)"),
            ("periodic_area_attack", "areaAttacksEnabled",
             "missing instrument: a kit-owned hediff carrying HediffCompProperties_PeriodicAreaAttack (none ships) and a hediff-adder tool; "
             "damage_log could then read the pulse"),
            ("environmental_weather_and_latent_hazard", "environmentalDamageEnabled",
             "missing instrument: a kit-owned GameConditionDef using GameCondition_EnvironmentalWeather (none ships); jawa/game_condition "
             "could start a content mod's and damage_log read it, but that is the content mod's script"),
            ("scaled_explosion_death_action", "scaledExplosionsEnabled",
             "missing instrument: a kit-owned creature naming DeathActionWorker_ScaledExplosion (none ships); a static_call proof hook "
             "(like RM_SumpLivingMapProof) is the way, and does not exist yet"),
            ("water_truce_retribution_and_suppression", "waterTruceRetributionEnabled",
             "missing instrument: a map whose biome carries RM_WaterTruceExtension (the bridge cannot generate one) and a static_call proof "
             "hook that reports suppression/retribution; harmony_rules_armed covers the wiring half"),
            ("living_boles_regrowth_tree_fall", "livingRegrowthEnabled",
             "missing instrument: a static_call proof hook on RM_MapComponent_LivingRegrowth with a synthetic clock (as RM_SumpLivingMapProof does) "
             "and a Greentide map"),
            ("stranding_pools_and_gradient_axis", "strandingPoolsEnabled",
             "missing instrument: a static_call proof hook on RM_MapComponent_StrandingPools (recede/surge on a synthetic clock) and a Miasma map"),
            ("tar_coating_belch_and_glasswalk_slip", "tarCoatingEnabled",
             "missing instrument: a static_call proof hook for tar-coat/belch and a pawn-speed reader on slippery terrain "
             "(get_terrain_batch reads the floor, nothing reads the slip)"),
            ("accelerated_rot_warm_ground_living_produce", "acceleratedRotEnabled",
             "missing instrument: a static_call proof hook on RM_MapComponent_AcceleratedRot returning the rot multiplier for a cell; "
             "jawa/comp_read could read CompRottable progress but needs a Rot map and days of ticks"),
            ("sheen_scald_and_live_preparations", "sheenExposureEnabled",
             "missing instrument: a static_call proof hook on RUT_HediffComp_SheenExposure severity accrual (needs a content mod's carrier hediff and Sheen weather)"),
            ("venomvine_scratch_and_body_size_barrier", "contactVenomEnabled",
             "missing instrument: a static_call proof hook on MapComponent_ContactVenom/RM_CompBodySizeBarrier (scratch roll, barrier cost); "
             "damage_log could read the scratch but a grown stand and an hour of ticks are needed; wiring is in contact_venom_wiring"),
            ("worldgen_scatterers_and_gen_steps", "livingBolesEnabled",
             "missing instrument: map generation (no bridge tool runs a GenStep; start_debug_game_ready generates only the stock steps) "
             "and a static_call hook for RM_GenStep_*"),
        ):
            with t.component(name, toggle=toggle):
                if t.session is not None and not blocked:
                    _unmeasured(t, why)

    # ---------------------------------------------------------------- LAUNCH_HELD_COLONIST_WARNING_1
    # The gravship launch confirmation names a colonist held inside something that is not ours (A3), and is vanilla
    # with nobody held (A3) and with the setting off (A4). The dialog is vanilla's own: jawa/static_call runs
    # GravshipUtility.PreLaunchConfirmation(engine, noop), the call the takeoff ritual makes, so the launch callback
    # does nothing; jawa/window_list_close reads the Dialog_MessageBox text back and closes it. The colonist is held by
    # the real brine jacket (DivingInteraction's BrineEncasementUtility.TryEncase, the path every jacket takes).
    # The setting-off arm is the planted state of the held arm: the same instrument on the same scene must read no line.
    HELD_LINE = "Held inside something"
    JACKET_XML = os.path.join(HERE, "..", "DivingInteraction", "Defs", "ThingDefs_Buildings", "RM_BrineEncasement.xml")

    def _jacket_label():
        try:
            for d in ET.parse(JACKET_XML).getroot():
                if d.findtext("defName") == "RM_BrineEncasement":
                    return (d.findtext("label") or "").strip()
        except (OSError, ET.ParseError):
            return ""
        return ""
    TAG = re.compile(r"</?color[^>]*>")

    def _launch_text(t, engine):
        """Open vanilla's launch confirmation for `engine`, return its text, close it. UNMEASURED when no dialog came."""
        _close_boxes(t)
        r = t.session.call("jawa/static_call", type="RimWorld.GravshipUtility", method="PreLaunchConfirmation",
                           args="%s|noop" % engine)
        if not (r or {}).get("success"):
            raise ExpectationFailed("UNMEASURED: PreLaunchConfirmation could not be called: %s" % str(r)[:300])
        try:
            rows = (t.session.call("jawa/window_list_close", action="list") or {}).get("windows") or []
        finally:
            _close_boxes(t)     # on every path out of the read, a raised one too: no launch dialog stays open
        boxes = [w for w in rows if str(w.get("type", "")).endswith("Dialog_MessageBox")]
        text = boxes[-1].get("text") if boxes else None
        if not boxes:
            raise ExpectationFailed("UNMEASURED: no launch confirmation appeared (Odyssey off? windows %s)"
                                    % [w.get("type") for w in rows][:8])
        t._record("launch confirmation text (%s)" % engine, {"text": text})
        if not text:
            raise ExpectationFailed("UNMEASURED: the dialog text is unreadable (a companion without the text field?): %r"
                                    % (boxes[-1],))
        return TAG.sub("", text)

    def _close_boxes(t):
        t.session.call("jawa/window_list_close", action="close", typeName="Dialog_MessageBox", closeAll=True,
                       doCloseSound=False)

    @suite.chain("launch_held_colonist_warning")
    def launch_held_colonist_warning(t):
        state = {}
        with t.component("nobody_held_launch_dialog_is_vanilla", toggle="launchHeldColonistWarningEnabled"):
            if not _live(t):
                raise RowDone()
            t.clear_area(size=30)
            x, z = t.anchor
            ex, ez = x - 8, z
            t.session.call("jawa/set_terrain_batch", ops="Soil:%d,%d,7,7" % (ex - 3, ez - 3))
            t.session.call("jawa/set_substructure_batch", action="set", rect="%d,%d,7,7" % (ex - 3, ez - 3),
                           doLeavings=False)
            b = t.session.call("jawa/build_batch", ops="GravEngine:%d,%d" % (ex, ez), faction="PlayerColony")
            t.session.call("jawa/map_commit", full=True)
            # the engine's id from the map's own things: on a reused map jawa/gravship_status (vanilla's
            # GetPlayerGravEngine) named the engine an earlier run built and clear_area destroyed (live 2026-11-26)
            st = t.session.call("jawa/list_things", defName="GravEngine", limit=20) or {}
            engines = [e for e in (st.get("things") or [])
                       if abs((e.get("x") or -99) - ex) <= 2 and abs((e.get("z") or -99) - ez) <= 2]
            if not engines:
                raise ExpectationFailed("UNMEASURED: no grav engine stood at %d,%d (build %s, things %s)"
                                        % (ex, ez, str(b)[:200], str(st)[:200]))
            state["engine"] = engines[0]["id"]
            text = _launch_text(t, state["engine"])
            state["vanilla"] = text
            if HELD_LINE in text:
                raise ExpectationFailed("the dialog names a held colonist with nobody held: %r" % text[-400:])
        with t.component("held_colonist_named_with_what_holds_them", toggle="launchHeldColonistWarningEnabled"):
            if not _live(t):
                raise RowDone()
            x, z = t.anchor
            pid = t.spawn_pawn("Colonist", beyond=[(x + 4, z)])
            if not pid:
                raise ExpectationFailed("UNMEASURED: no colonist was spawned")
            names = [p for p in ((t.session.call("jawa/list_pawns", limit=500) or {}).get("pawns") or [])
                     if p.get("id") == pid]
            enc = t.session.call("jawa/static_call", type="RimMandrake.DivingInteraction.BrineEncasementUtility",
                                 method="TryEncase", args="%s|current" % pid)
            t._record("brine jacket takes %s" % pid, {"encase": enc, "pawn": names})
            if str((enc or {}).get("result")) != "True":
                raise ExpectationFailed("UNMEASURED: the brine jacket did not take the colonist: %s" % str(enc)[:300])
            label = _jacket_label()
            if not label:
                raise ExpectationFailed("UNMEASURED: the jacket's label is unreadable in %s" % JACKET_XML)
            state["pid"], state["label"] = pid, label
            text = _launch_text(t, state["engine"])
            state["held_text"] = text
            if HELD_LINE not in text:
                raise ExpectationFailed("the dialog does not name the held colonist: %r" % text[-500:])
            want = "(inside %s)" % label
            lines = [ln for ln in text.splitlines() if want.lower() in ln.lower()]
            name = str((names[0] if names else {}).get("name") or "")
            if not name:
                raise ExpectationFailed("UNMEASURED: the colonist's name is unreadable: %r" % (names,))
            # the dialog shows NameFullColored ('First 'Nick' Last'); list_pawns shows the short label: one of its words
            words = [w.strip("'").lower() for w in name.split() if len(w.strip("'")) > 1]
            if not any(any(w in ln.lower() for w in words) for ln in lines):
                raise ExpectationFailed("no line names %r %s: %r" % (name, want, text[-500:]))
        with t.component("setting_off_launch_dialog_is_vanilla", toggle="launchHeldColonistWarningEnabled"):
            if not _live(t):
                raise RowDone()
            r = _raw(t, "set", "launchHeldColonistWarningEnabled", "false")
            try:
                if not r.get("success"):
                    raise ExpectationFailed("UNMEASURED: the setting could not be turned off: %r" % (r,))
                text = _launch_text(t, state["engine"])
            finally:
                _raw(t, "set", "launchHeldColonistWarningEnabled", "true")
            if HELD_LINE in text:
                raise ExpectationFailed("with the setting off the dialog still names a held colonist: %r" % text[-400:])

    # ---------------------------------------------------------------- RIMMANDRAKE_ISOLATE_GAME_FREEZES_SMALLEST_LIST_BEYOND_ONE_MOD
    # The accelerated-rot sweep makes no freeze a player sees: its largest single tick on a fresh RM_TheRot map is under
    # 50 ms (one-tick sweep before the fix: 154.6-475 ms; strided sweep: 5.9 ms). The rule and its readings both ways
    # live in live_rot_sweep_freeze.py, which also runs alone (python.exe live_rot_sweep_freeze.py).
    @suite.chain("rot_sweep_no_freeze")
    def rot_sweep_no_freeze(t):
        with t.component("accelerated_rot_tick_under_freeze_line", toggle="acceleratedRotEnabled"):
            if not _live(t):
                raise RowDone()
            sys.path.insert(0, HERE)
            import live_rot_sweep_freeze as lrf

            def call(tool, **params):
                r = t.session.call(tool, **params)
                return r if isinstance(r, dict) else {}
            v, why, ev = lrf.check(call)
            t._record("rot sweep timing", ev)
            if v == lrf.UNMEASURED:
                raise ExpectationFailed("UNMEASURED: " + why)
            if v != lrf.PASS:
                raise ExpectationFailed(why)

    return suite


suite = _build_suite() if Suite is not None else None

if __name__ == "__main__":
    problems = static_checks()
    print("STATIC: %s" % ("PASS (0 findings)" if not problems else "FAIL"))
    for p in problems:
        print("  - " + p)
    sys.exit(1 if problems else 0)
