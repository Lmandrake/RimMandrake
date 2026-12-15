"""validation.py -- modcheck suite for the Explosive Plant Growth engine, a composed member of
RimMandrake: Baroque Biomes (mandrake.rm.biomes) since EXPLOSIVE_GROWTH_MERGE_COMES_HOME; its old
standalone packageId mandrake.rm.explosivegrowth is retired. Walk:
design/validation_walks/RimMandrake/ExplosiveGrowth.md (`## must be true`, every line ends in
`-> chain.component` or `-> UNCOVERED: why`).

Never deployed (deploy_custom_mods.py excludes `.py`). Drive it on the `explosivegrowth_solo`
tier (Baroque Biomes + the bridge, all five DLCs):

    python.exe src/RimMandrake/Utils/northstar_driver/cli.py run --mod ExplosiveGrowth \\
        --plan src/RimMandrake/ExplosiveGrowth/northstar_plan.py

Grounded in the mod's own source (`Source/`): `ExplosiveGrowthMod.cs` (26 settings fields, all
`public static` on `RimMandrake.ExplosiveGrowth.ExplosiveGrowthSettings`), the Harmony patches
in `RM_ExplosiveGrowthPatches.cs`, the registry (`RM_ExplosiveGrowthRegistry.cs`), the per-map
component (`RM_MapComponent_ExplosiveGrowth.cs`: soak grid, suppression grid, the charge clock,
the pass every 250 ticks) and `RM_TopResolver.cs` (the six tops).

THE OBSERVATION CHANNEL. The engine has no bridge `[Tool]`. Its only live read-out is the debug
menu (`Source/Debug/RM_ExplosiveGrowthDebugActions.cs`), driven through
`rimworld/execute_debug_action` with the paths MEASURED in `Transient/livesession_20261001/actions.json`:
`Actions\\T: Soak 5x5 here`, `Actions\\T: Suppress r2 here`, `Actions\\T: Fire top of plant here`
(all three read `UI.MouseCell()`; the call's x/z only place the virtual mouse), and
`Actions\\Charge all charging plants to 0.9`, `Actions\\Report state (current map)` (Direct).
Each prints one `[RMExplosiveGrowthDebug]` line. The line is read from THAT CALL'S OWN
`effects.logs` (skills/rimbridge/references/map-authoring.md: `jawa/drain_log contains=` returns a
STALE first message), never from `drain_log`. 🔴 RimWorld stops ALL logging after 10,000
messages (`Reached max messages limit`; Transient/bridge_debugaction_noop_report.md): an action
that ran but logged nothing is UNMEASURED here, never a pass and never a mod failure.

UNPROVEN SHAPES (first live run settles them; each degrades to UNMEASURED, never PASS):
the `effects.logs` row shape (str or {text|message}); the plant inspect line `Growth rate: N%`;
`jawa/pawn_get` carrying `hediffs`; `jawa/harmony_patches` `methods[].postfixes[].owner`.

SITE VS MOD. A plant that cannot grow right now (night, cold, no fertility) is wet but dormant and
correctly never charges (`StepCharge`, fixed 2026-09-26). Every chain that needs growth first reads
the control plant's own GrowthRate and records UNMEASURED (a SITE fault) when it is 0.

THE TOPS. Burst / Tinder / Slime / Rupture / Flush plants are roster rows naming Alpha Biomes (`AB_`),
`RG_` and Pyrelands (`RM_FE_`) plants: a chain whose donor def is not loaded probes for it and records
UNMEASURED ("donor not loaded"). Churn, the default top, is proven with vanilla Rice.

THE SCOPE IS A BIOME (owner, 2026-10-16, PLANT_GROWTH_MERGE_NEVER_MEANT_APART). The everyday bands
(the former Jawa Plant Growth, now in this engine) and the soak run only on maps whose biome Baroque
Biomes ships; a quicktest map's biome is rarely one. So every chain first puts every biome in scope
through the TEST-ONLY, never-Scribed override (`_suite_scope` -> RM_ExplosiveGrowthProof.ProofTestScopeAllOn),
never by writing the player's `nativesSameRuleInOtherBiomes`: a run that dies part-way cannot leave the option on in
a settings file. `scope_native_only` clears the override and proves the default (a foreign biome is out of
scope). The option's ON state has NO row, by the owner's ruling: "we won't test or support that."
`settings_restored` clears the override too.

A FAIL turns the rest of a chain UNMEASURED, so every independent proof has its OWN chain, and
every settings arm restores the shipped default in a `finally` that bypasses the guard.
"""
import contextlib
import json
import os
import re
import sys
import time
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))    # so `python3 validation.py` finds modcheck

from modcheck import Suite, ExpectationFailed

suite = Suite("ExplosiveGrowth")

# HARNESS 2026-10-16: soak (5000 ticks), suppression (60000) and rupture state outlive their chain, the mod has no clear
# verb and the Report counts are MAP-GLOBAL, so every chain after the first starts from a fresh load of the calm site.
_CHAINS_RUN = [0]
_orig_chain = suite.chain


def _fresh_site_chain(name):
    reg = _orig_chain(name)

    def deco(fn):
        import functools

        @functools.wraps(fn)
        def run(t):
            if getattr(t, "session", None) is not None:
                if _CHAINS_RUN[0] > 0:
                    from modcheck import test_site_saves as TS
                    rec = TS.load_site(t.session.call, "calm")
                    if not rec.get("verified"):
                        _unmeasured(t, "SITE: the calm site did not reload cleanly for this chain: %r" % (rec.get("problems"),))
                _CHAINS_RUN[0] += 1
            return fn(t)
        return reg(run)
    return deco


suite.chain = _fresh_site_chain

SETTINGS = "RimMandrake.ExplosiveGrowth.ExplosiveGrowthSettings"
TAG = "[RMExplosiveGrowthDebug]"
HARMONY_ID = "mandrake.rm.explosivegrowth"

# field -> shipped default (ExplosiveGrowthMod.cs). The suite restores exactly these.
DEFAULTS = [
    ("enabled", True),
    ("dryWetMultiplier", 10.0), ("dryDryMultiplier", 0.1), ("fireDryMultiplier", 1.0), ("wetNativeMultiplier", 4.0), ("treeRatio", 0.625),
    ("stuntedMultiplier", 0.4), ("vanillaCropsNeedWater", True), ("vanillaDryMultiplier", 0.1), ("nearbyRadius", 2),
    ("nativesSameRuleInOtherBiomes", False), ("defaultRuptureChance", 0.3333), ("wetFruitFactor", 2.0),
    ("cropSelfFruitEnabled", True), ("waterUseEnabled", True), ("cropDrawLevels", 1), ("dormancyEnabled", True),
    ("tidalLockNoRest", True), ("sealedGrowersVanilla", True), ("waveStaggerEnabled", False),
    ("minGrowDaysToSoak", 1.0), ("cavePlantsNeverSoak", True),
    ("naturalWaterEnabled", True), ("spillWaterEnabled", True), ("irrigationSoakEnabled", True), ("sprinklersEnabled", True),
    ("rainWaterEnabled", True), ("rainLingerHours", 3.0), ("rainPuddlesEnabled", True), ("snowmeltEnabled", True),
    ("gradientSurgeSoakEnabled", True), ("ashFreshEnabled", True), ("ashFlushDays", 3.0),
    ("chargeHours", 6.0), ("maxOvergrowthScale", 2.0), ("reprintIntervalTicks", 250),
    ("hueShiftEnabled", True), ("tellSoundsEnabled", True), ("groundTellEnabled", True),
    ("churnEnabled", True), ("burstEnabled", True), ("burstHurtsPawns", True), ("tinderEnabled", True),
    ("slimeEnabled", True), ("ruptureEnabled", True), ("ruptureMutationChance", 0.08),
    ("flushEnabled", True), ("harvestJackpotEnabled", True), ("lastSwingGambleEnabled", True),
    ("suppressionEnabled", True),
    ("treeDrinkEnabled", True), ("treeLitresPerDayOfLife", 40.0), ("treeDrinkLitresPerDay", 40.0),
    ("treeBurstEnabled", True), ("treeBurstDefaultLogs", 10),
]
DEFAULT_OF = dict(DEFAULTS)
suite.toggles = [f for f, _ in DEFAULTS]

P_SOAK = "Actions\\T: Soak 5x5 here"
P_SUPPRESS = "Actions\\T: Suppress r2 here"
P_CHARGE = "Actions\\Charge all charging plants to 0.9"
P_REPORT = "Actions\\Report state (current map)"
P_FIRE = "Actions\\T: Fire top of plant here"

# EXPLOSIVE_GROWTH_RULED_REWRITE (2026-10-16): a VANILLA plant never cycles now (it obeys setting A only), so the cycle
# chains stage a DRY NATIVE the live registry picks (RM_ExplosiveGrowthProof.ProofRules `dry=` / `dryProduce=`, a plant of
# ours with a harvest that can be planted near the map centre), never a hard-coded name. _native() reads it once.
SOAKER = "Plant_Bush"             # vanilla, growDays 3: setting A's subject (x0.1 dry, x1 with water nearby)
SOAK_DISK_MIN, SOAK_DISK_MAX = 25, 37    # RadialCellsAround(c, 2.9, true) is 29 cells; wide band on purpose
EXEMPT_PLANTS = ["Plant_TreeAnima", "Plant_Ambrosia", "Plant_MagmaCactus"]   # builtin exempt x2 + roster NONE row
CAVE_PLANT = "Agarilux"           # Core CavePlantBase fungus: cavePlantsNeverSoak
SOUND_DEFS = ["RM_EG_Creak", "RM_EG_Split", "RM_EG_Pop", "RM_EG_Rupture"]
PATCHED = [  # (method, kinds of patch that must carry our owner id)
    ("get_GrowthRate", ("postfixes",)), ("TickLong", ("prefixes",)), ("get_Resting", ("postfixes",)),
    ("Print", ("prefixes", "finalizers")),
    ("get_Graphic", ("postfixes",)), ("YieldNow", ("postfixes",)), ("PlantCollected", ("prefixes",)),
]


# --------------------------------------------------------------------------- helpers

def _remove_pawns_in(call, rect):
    """Vanish every living pawn in rect ('x,z,w,h'): no death, no corpse. jawa/destroy_batch never removes
    pawns and refuses categories=Pawn (DESTROY_BATCH_NEVER_KILLS_PAWNS_1). Returns how many were removed."""
    r = call("jawa/list_pawns", rect=rect, limit=500)
    n = 0
    for p in ((r or {}).get("pawns") or []) if isinstance(r, dict) else []:
        if p.get("dead") or not p.get("id"):
            continue
        call("jawa/pawn_force_incapacitate", pawn=p["id"], action="vanish")
        n += 1
    return n


def _live(t):
    """True only against a real Session and an unfailed chain; False for the offline probe."""
    return t.session is not None and not t.upstream_failed


def _fail(msg):
    raise ExpectationFailed(msg)


class _Unmeasured(Exception):
    pass


def _unmeasured(t, why):
    """Stop this component and record it UNMEASURED with `why` (never a pass)."""
    t._why = why
    t._record("UNMEASURED", why)
    t.upstream_failed = True        # the grader's only route to an UNMEASURED verdict
    raise _Unmeasured(why)


@contextlib.contextmanager
def _comp(t, name, **kw):
    """t.component() plus the `_unmeasured` fix-up: verdict stays UNMEASURED, detail names the
    reason, and the chain is not poisoned for an independent next component."""
    before = t.upstream_failed
    t._why = None
    with t.component(name, **kw) as tt:
        yield tt
    why = getattr(t, "_why", None)
    if why and not before:
        t.components[-1].detail = "UNMEASURED: %s" % why
        t.upstream_failed = False
    t._why = None
    if t.session is not None:
        c = t.components[-1]
        print("[eg] %s %s %s" % (time.strftime("%H:%M:%S"), c.name, c.verdict),
              str(c.detail or "")[:300], file=sys.stderr, flush=True)


def _note(t, label, data):
    t._record(label, data)
    if t.session is not None:
        print("[eg-note] %s: %s" % (label, json.dumps(data, default=str)[:1200]),
              file=sys.stderr, flush=True)


def _ok(r, what):
    if not isinstance(r, dict) or r.get("success") is False:
        _fail("%s failed: %r" % (what, r))
    return r


def _rs(r):
    return "%d,%d,%d,%d" % tuple(r)


# ---- settings: arms restore the shipped default with the guard BYPASSED (a FAIL sets upstream_failed)

def _sv(v):
    if isinstance(v, bool):
        return "True" if v else "False"
    if isinstance(v, float):
        return "%g" % v
    return str(v)


def _same(got, want):
    if str(got).strip().lower() == str(want).strip().lower():
        return True
    try:
        return abs(float(got) - float(want)) < 1e-6
    except (TypeError, ValueError):
        return False


def _put(t, field, value):
    s = t.session
    if s is None:
        return
    sv = _sv(value)
    r = s.call("jawa/mod_settings_field", typeName=SETTINGS, action="set", field=field, value=sv)
    if not (r or {}).get("success"):
        raise ExpectationFailed("mod_settings_field set %s=%s failed: %r" % (field, sv, r))
    g = s.call("jawa/mod_settings_field", typeName=SETTINGS, action="get", field=field)
    if not (g or {}).get("success") or not _same((g or {}).get("value"), sv):
        raise ExpectationFailed("mod_settings_field %s did not take: wrote %s, read back %r"
                                % (field, sv, (g or {}).get("value")))


def _get(t, field):
    g = t.session.call("jawa/mod_settings_field", typeName=SETTINGS, action="get", field=field)
    if not (g or {}).get("success"):
        raise ExpectationFailed("mod_settings_field get %s failed: %r" % (field, g))
    return g.get("value")


@contextlib.contextmanager
def _arm(t, **values):
    """Set settings for the body; ALWAYS restore each to its shipped default."""
    try:
        for f, v in values.items():
            _put(t, f, v)
        yield
    finally:
        for f in values:
            try:
                _put(t, f, DEFAULT_OF[f])
            except Exception as e:      # never mask the body's own exception
                print("[eg] RESTORE FAILED %s: %s" % (f, e), file=sys.stderr, flush=True)


# ---- the soak's scope (EXPLOSIVE_GROWTH_MERGE_COMES_HOME)

def _rebuild(t, method="ProofRebuild", unguarded=False):
    """Rebuild the live plant table (ProofRebuild, or a ProofTestScopeAll* variant); -> (parsed dict, raw).
    unguarded: call the session directly, past the failed-chain guard (restores in a `finally`)."""
    call = t.session.call if (unguarded and t.session is not None) else t.bridge_call
    r = call("jawa/static_call", type="RimMandrake.ExplosiveGrowth.RM_ExplosiveGrowthProof",
                      method=method, args="current")
    text = str((r or {}).get("result", "")) if isinstance(r, dict) else ""
    if _live(t) and "biomeInScope=" not in text:
        _unmeasured(t, "%s gave no scope read: %r" % (method, text[:200] or r))
    return dict(re.findall(r"(\w+)=([\w.\-/]+)", text)), text


def _test_scope_all(t, on, unguarded=False):
    """Set the TEST-ONLY, never-Scribed every-biome override and rebuild; -> the scope read."""
    if t.session is not None:
        t.session._eg_scope_all = None      # unknown until the read below confirms it
    v, raw = _rebuild(t, "ProofTestScopeAllOn" if on else "ProofTestScopeAllOff", unguarded=unguarded)
    if t.session is not None and v.get("testScopeAll") == str(bool(on)):
        t.session._eg_scope_all = bool(on)  # only a confirmed state is cached; anything else re-arms next time
    return v, raw


def _suite_scope(t):
    """A quicktest map's biome is outside the default scope: every biome in scope for the suite (once per session)."""
    if t.session is not None and getattr(t.session, "_eg_scope_all", None) is not True:
        _test_scope_all(t, True)


# ---- site

_N = {"plant": "UNRESOLVED_DRY_NATIVE", "produce": "UNRESOLVED_PRODUCE"}


def _rules(t, fresh=False):
    """RM_ExplosiveGrowthProof.ProofRules -> (parsed key=value dict, raw). Cached per session (it stages and removes
    its own plants near the map centre)."""
    s = t.session
    if s is not None and not fresh and getattr(s, "_eg_rules", None):
        return s._eg_rules
    r = t.bridge_call("jawa/static_call", type="RimMandrake.ExplosiveGrowth.RM_ExplosiveGrowthProof", method="ProofRules",
                      args="current")
    text = str((r or {}).get("result", "")) if isinstance(r, dict) else ""
    v = dict(re.findall(r"(\w+)=([\w.\-/]+)", text))
    if s is not None and text and not text.startswith("ERROR"):
        s._eg_rules = (v, text)
    return v, text


def _native(t):
    """The dry native the cycle chains stage (a plant OF OURS: a vanilla plant never cycles). UNMEASURED when the tier
    carries none that can be planted here."""
    if t.session is None:
        return
    v, raw = _rules(t)
    if _live(t):
        if v.get("dry", "NONE") == "NONE" or v.get("dryProduce", "NONE") == "NONE":
            _unmeasured(t, "SITE: no dry native with a harvest can be planted near the map centre: %s" % raw[:300])
        _N["plant"], _N["produce"] = v["dry"], v["dryProduce"]


def _prep(t, size=40):
    """Everything true before the first assertion: cleared, open fertile soil, clear weather, noon."""
    _suite_scope(t)
    _native(t)
    t.clear_area(size=size)
    x, z = t.anchor
    h = size // 2
    rect = "%d,%d,%d,%d" % (x - h, z - h, size, size)
    t.bridge_call("jawa/set_terrain_batch", ops="Soil:%s" % rect)
    t.bridge_call("jawa/set_roof_batch", ops=rect, roofDef="None")
    t.bridge_call("jawa/set_fog", action="unfog", rect=rect)
    t.bridge_call("jawa/weather_set", weather="Clear", lockWeather=True)
    t.bridge_call("jawa/log_autoopen_suppress")
    t.bridge_call("jawa/static_call", type="Verse.Log", method="Clear")   # HARNESS 2026-10-16: the 10,000-message cap silenced the debug-action log reads
    _noon(t)


def _noon(t):
    """Time only moves forward: jump to the next midday so the light factor is not zero."""
    clk = t.bridge_call("jawa/time_clock")
    if not _live(t):
        return
    _ok(clk, "time_clock")
    hour = clk.get("hour")
    if hour is None and clk.get("ticksAbs") is not None:
        # time_clock carries no hour (HARNESS fix 2026-10-16): GenDate.HourInteger = ((abs + 2500*tz) // 2500) % 24, tz = round(lon/15)
        lon = t.bridge_call("jawa/time_date_at").get("longitude")
        if lon is not None:
            hour = ((int(clk["ticksAbs"]) + 2500 * int(round(float(lon) / 15.0))) // 2500) % 24
    if hour is None or clk.get("ticksGame") is None:
        _unmeasured(t, "time_clock has no hour/ticksGame: %s" % str(clk)[:120])
    if not (9 <= hour < 14):
        # timeException=True: pin to noon for light instead of simulating hours (safe-advance gate)
        t.bridge_call("jawa/time_set_ticks", ticks=int(clk["ticksGame"]) + int(((12 - hour) % 24) * 2500), timeException=True)


def _env_grows(t):
    """SITE precondition for every growth chain: the anchor must be in plant temperature."""
    x, z = t.anchor
    r = t.bridge_call("jawa/cell_temperature", cell="%d,%d" % (x, z))
    if not _live(t):
        return
    _ok(r, "cell_temperature")
    temp = r.get("temperature")
    if temp is None or not r.get("ok", True):
        _unmeasured(t, "cell_temperature unreadable at the anchor: %s" % str(r)[:140])
    if not (8.0 <= float(temp) <= 38.0):
        _unmeasured(t, "SITE: anchor is %.1f C -- plants are dormant outside ~8-38 C, so nothing can "
                       "charge here (a cold map is the 2026-09-26 false RED); use a temperate map" % float(temp))


# ---- debug-action channel

def _log_texts(r):
    eff = (r or {}).get("effects") or {}
    out = []
    for row in (eff.get("logs") or []):
        if isinstance(row, str):
            out.append(row)
        elif isinstance(row, dict):
            out.append(str(row.get("text") or row.get("message") or row.get("msg") or ""))
    return out


def _act(t, path, x=None, z=None):
    """Run a debug action and return its own `[RMExplosiveGrowthDebug]` log lines.
    success!=true is a FAIL; an action that logged nothing is UNMEASURED (the 10,000-message cap)."""
    if x is None:
        r = t.bridge_call("rimworld/execute_debug_action", path=path)
    else:
        r = t.bridge_call("rimworld/execute_debug_action", path=path, x=int(x), z=int(z))
    if not _live(t):
        return []
    if not isinstance(r, dict) or r.get("success") is not True:
        _fail("execute_debug_action %s did not succeed: %r" % (path, r))
    lines = [l for l in _log_texts(r) if TAG in l]
    if not lines and path in (P_SUPPRESS, P_FIRE):
        return []      # these two actions never log (RM_ExplosiveGrowthDebugActions.cs); the rows read the effect from Report (HARNESS 2026-10-16)
    if not lines:
        eff = r.get("effects") or {}
        _unmeasured(t, "debug action %s answered success but logged no %s line (effects.logCount=%s) -- "
                       "check Player.log for 'Reached max messages limit' before blaming the mod"
                       % (path, TAG, eff.get("logCount")))
    return lines


def _soak(t, x, z):
    """Soak around (x,z); returns the number of cells the engine says it soaked."""
    lines = _act(t, P_SOAK, x, z)
    if not _live(t):
        return 0
    m = re.search(r"soaked (\d+) cells around", lines[-1])
    if not m:
        _unmeasured(t, "soak log line unparseable: %r" % lines[-1][:200])
    return int(m.group(1))


def _report(t):
    """Parse the engine's Report line into {'head': {...}, 'tail': {...}}."""
    lines = _act(t, P_REPORT)
    if not _live(t):
        return {"head": {}, "tail": {}}
    line = [l for l in lines if "soaked=" in l]
    if not line:
        _unmeasured(t, "report line has no soaked= field: %r" % lines[-1][:200])
    head, _, tail = line[-1].partition("| soaked plants:")
    kv = re.compile(r"([A-Za-z/]+)(?:\([^)]*\))?=(\S+)")
    h, tl = dict(kv.findall(head)), dict(kv.findall(tail))
    need = ("soaked", "charging", "suppressed", "ruptures", "soaking", "none", "resolved")
    if any(k not in h for k in need) or any(k not in tl for k in ("immature", "charging", "topNone/exempt")):
        _unmeasured(t, "report line shape not understood: %r" % line[-1][:300])

    def num(v):
        try:
            return int(v)
        except ValueError:
            return v
    rep = {"head": dict((k, num(v)) for k, v in h.items()), "tail": dict((k, num(v)) for k, v in tl.items())}
    t._record("report", rep)
    return rep


# ---- reads

def _count(t, defName, rect=None):
    """Count of one def (comma list ok) over rect; a failed/truncated read raises, never reads as 0."""
    if rect:
        r = t.bridge_call("jawa/list_things", defName=defName, rect=rect, limit=1)
    else:
        r = t.bridge_call("jawa/list_things", defName=defName, limit=1)
    if not _live(t):
        return 0
    _ok(r, "list_things(%s)" % defName)
    if "countMatched" not in r or not r.get("scanned"):
        _fail("list_things(%s) unreadable (no countMatched / scanned 0): %r" % (defName, r))
    return r["countMatched"]


def _stack_total(t, defName, rect):
    """Sum of stackCount of one def over rect. countMatched counts THINGS: a Tinder burst's 8-14 hay is one stack and
    reads 1, the same as a plain Burst's 3-6 (EGROWTH_TINDER_HAY_PROVE_COMES_UP_EMPTY). An incomplete list raises."""
    r = t.bridge_call("jawa/list_things", defName=defName, rect=rect, limit=200)
    if not _live(t):
        return 0
    _ok(r, "list_things(%s)" % defName)
    if not r.get("scanned") or r.get("isCompleteList") is not True:
        _fail("list_things(%s) stack total unreadable (scanned 0 or list incomplete): %r" % (defName, str(r)[:200]))
    things = r.get("things") or []
    if any(not isinstance(x.get("stackCount"), int) for x in things):
        _fail("list_things(%s) row without an int stackCount: %r" % (defName, str(things)[:200]))
    return sum(x["stackCount"] for x in things)


def _ids(t, defName, rect):
    r = t.bridge_call("jawa/list_things", defName=defName, rect=rect, limit=50)
    if not _live(t):
        return []
    _ok(r, "list_things(%s)" % defName)
    return [x.get("id") for x in (r.get("things") or []) if x.get("id")]


def _place(t, defName, x, z, growth=1.0):
    """Place ONE plant, read back, return its thing id. Unplaceable = SITE/donor, UNMEASURED."""
    r = t.bridge_call("jawa/set_plants", ops="%s:%d,%d,1,1" % (defName, x, z), growth=growth)
    if not _live(t):
        return None
    if not isinstance(r, dict) or r.get("success") is False:
        _unmeasured(t, "set_plants %s failed: %s" % (defName, str(r)[:160]))
    ids = _ids(t, defName, "%d,%d,1,1" % (x, z))
    if len(ids) != 1:
        _unmeasured(t, "%s did not place at %d,%d (set_plants said %s) -- terrain/fertility refuses it"
                       % (defName, x, z, str(r)[:160]))
    return ids[0]


def _rate(t, tid):
    """The plant's `Growth rate: N%` inspect line as a float percent."""
    r = t.bridge_call("jawa/inspect_string", thingIds=str(tid), limit=1)
    if not _live(t):
        return 0.0
    _ok(r, "inspect_string")
    rows = r.get("things") or r.get("rows") or []
    lines = []
    for row in rows:
        ins = row.get("inspect")
        lines.extend(ins if isinstance(ins, list) else [str(ins or "")])
    for ln in lines:
        m = re.search(r"growth rate\D{0,6}?(-?[\d.]+)\s*%", ln, re.I)
        if m:
            return float(m.group(1))
    _unmeasured(t, "no `Growth rate: N%` line in the plant's inspect string: %r" % (lines[:6],))


def _wait(t, n):
    """Advance n real ticks; long waits run Ultrafast and poll the real clock (53 ticks/s paused-step)."""
    if t.session is None or t.upstream_failed or n <= 3000:
        return t.wait_ticks(n)
    s = t.session
    import helpers as H   # noqa: E402 - modcheck puts its own directory on sys.path
    # MODCHECK_ULTRAFAST_CLOCK_STALL_1: rimworld/set_time_speed left the game PAUSED (no Ultrafast wait in 47 modcheck
    # results ever moved the clock); helpers.fast_advance drives rimworld/play_for, then pauses. A refused or stalled
    # fast run is recorded and the rest is stepped exactly below.
    start, now, why = H.fast_advance(s, n)
    if start is None:
        raise ExpectationFailed("clock unreadable before a %d-tick wait" % n)
    target = start + n
    if why:
        t._record("_wait(%d): fast run stopped (%s); stepping the rest" % (n, why), now)
    now = s._ticks()
    if now < target:
        t.wait_ticks(target - now)
    t._record("_wait(%d) Ultrafast" % n, (s._ticks() or 0) - start)


def _arm_charge(t, plant_def, x, z, growth=1.0):
    """Plant mature, soak it, wait two passes; returns (thing id, report). Dormancy is a SITE fault."""
    _env_grows(t)
    tid = _place(t, plant_def, x, z, growth)
    _soak(t, x, z)
    # HARNESS 2026-10-17 (live walk): the ruled rewrite (846b07e973) arms from a FULL-MAP WAVE, one eighth of the map's
    # plants offered per 250-tick pass, so a soaked mature plant can wait up to 8 passes (2000 ticks) to arm. The old
    # 700-tick wait ("two passes") read tail all-zero (mature, wet, growing, not yet offered) as a MOD FAIL on 5 rows.
    _wait(t, 700)
    rep = _report(t)
    for _ in range(7):
        if not _live(t) or rep["tail"]["charging"] or rep["tail"]["matureDormant"]:
            break
        _wait(t, 250)
        rep = _report(t)
    if _live(t):
        if rep["tail"]["matureDormant"] and not rep["tail"]["charging"]:
            _unmeasured(t, "SITE: the soaked mature %s is dormant (GrowthRate 0: cold, dark, or no fertility) "
                           "-- correctly holds, cannot charge here" % plant_def)
    return tid, rep


# --------------------------------------------------------------------------- boot / static

def _startup_lines_from_disk():
    """(lines, errors) of this launch's `[RM ExplosiveGrowth]` Player.log lines; (None, why) if unreadable."""
    try:
        import game_paths                                          # noqa: E402 - Utils is on sys.path
        with open(game_paths.PLAYER_LOG, "r", encoding="utf-8", errors="replace") as f:
            rows = [l.rstrip("\n") for l in f if "[RM ExplosiveGrowth]" in l]
    except Exception as ex:                                        # noqa: BLE001 - reported as UNMEASURED
        return None, "%s: %s" % (type(ex).__name__, ex)
    errs = [l for l in rows if re.search(r"error|exception|failed", l, re.I) and "failed to build" not in l.lower()]
    return rows, errs


@suite.chain("boot_defs")
def boot_defs(t):
    """Def-level facts that need no map: the engine started clean and every patch is attached."""
    with _comp(t, "startup_log_clean"):
        r = t.bridge_call("jawa/drain_log", contains="[RM ExplosiveGrowth]", limit=200)
        e = t.bridge_call("jawa/drain_log", contains="[RM ExplosiveGrowth]", limit=50, errorsOnly=True)
        if _live(t):
            _ok(r, "drain_log")
            msgs = [m.get("text", "") for m in (r.get("messages") or [])]
            bad = [m for m in ((e or {}).get("messages") or [])]
            if not msgs:
                # HARNESS 2026-10-16: the startup line scrolled out of the in-game buffer. Player.log on disk is
                # per launch (Unity rotates the last one to Player-prev.log) and holds every startup line.
                disk, bad_disk = _startup_lines_from_disk()
                if disk is None:
                    _unmeasured(t, "no [RM ExplosiveGrowth] startup line in the log buffer and Player.log on disk is "
                                   "not readable (%s): cannot tell clean from absent" % bad_disk)
                if not disk:
                    _unmeasured(t, "no [RM ExplosiveGrowth] startup line in the log buffer or in this launch's "
                                   "Player.log: cannot tell clean from absent")
                msgs, bad = disk, bad + bad_disk
                _note(t, "startup lines read from Player.log on disk", {"lines": len(disk)})
            if bad:
                _fail("[RM ExplosiveGrowth] logged an error: %s" % str(bad[0])[:300])
            text = "\n".join(msgs)
            m = re.search(r"(\d+) plant defs soak", text)
            if not m or int(m.group(1)) <= 0:
                _fail("no `N plant defs soak` startup line, or N=0 (registry empty): %r" % text[:300])
            if "failed to build the plant table" in text:
                _fail("registry build failed at startup: %r" % text[:300])
            if "charge clock self-test PASS" not in text:
                _fail("the startup line `charge clock self-test PASS` is missing (FAIL line, or the deployed "
                      "DLL predates RM_ChargeSelfTest -- the 2026-09-27 deploy gap): %r" % text[:400])

    with _comp(t, "harmony_patches_attached"):
        for method, kinds in PATCHED:
            r = t.bridge_call("jawa/harmony_patches", typeName="Plant", methodName=method)
            if not _live(t):
                continue
            if not isinstance(r, dict) or r.get("success") is not True or r.get("harmonyError"):
                _unmeasured(t, "harmony_patches(Plant.%s) could not be asked: %s" % (method, str(r)[:160]))
            owners = []
            for m in (r.get("methods") or []):
                for k in kinds:
                    owners.extend(p.get("owner") for p in (m.get(k) or []))
            if HARMONY_ID not in owners:
                _fail("Plant.%s carries no %s of Harmony owner %s (owners seen: %s)"
                      % (method, "/".join(kinds), HARMONY_ID, sorted(set(o for o in owners if o))[:8]))

    with _comp(t, "sound_defs_resolve"):
        r = t.bridge_call("jawa/get_defs", defs=";".join("SoundDef/%s" % d for d in SOUND_DEFS))
        if _live(t):
            if not isinstance(r, dict) or r.get("success") is not True:
                _unmeasured(t, "get_defs SoundDef could not be asked: %s" % str(r)[:140])
            if r.get("notFound"):
                _fail("SoundDef(s) did not resolve: %r" % r.get("notFound"))
            if r.get("foundCount") != len(SOUND_DEFS):
                _fail("foundCount %r != %d" % (r.get("foundCount"), len(SOUND_DEFS)))


@suite.chain("registry_report")
def registry_report(t):
    """The registry classified plants and the roster resolved. Floors are CALIBRATING (vanilla+DLC
    ship dozens of plants); the point is that an empty/unready registry reads zero."""
    with _comp(t, "report_reads_registry"):
        _prep(t, 24)
        rep = _report(t)
        if _live(t):
            h = rep["head"]
            if h["soaking"] < 20:
                _fail("registry classifies only %d plant defs as soaking (expected dozens): %r" % (h["soaking"], h))
            if h["none"] < 3:
                _fail("registry has %d never-soak defs; the three builtin exempt plants alone make 3: %r" % (h["none"], h))
            if h["resolved"] < 1:
                _fail("no roster row resolved (the vanilla/DLC rows Plant_Reeds, Plant_MagmaCactus must): %r" % h)
            if h["biomeRefusesSoak"] != "False":
                _fail("the test map's biome refuses soak (carve-out): %r -- pick another biome" % h)


# --------------------------------------------------------------------------- the soak

@suite.chain("soak_footprint")
def soak_footprint(t):
    x, z = t.anchor
    with _comp(t, "soak_cells_registered"):
        _prep(t, 40)
        n = _soak(t, x, z)
        rep = _report(t)
        if _live(t):
            if not (SOAK_DISK_MIN <= n <= SOAK_DISK_MAX):
                _fail("soak action reports %d cells, expected ~29 (radius 2.9)" % n)
            if rep["head"]["soaked"] != n:
                _fail("Report says soaked=%r but the action soaked %d" % (rep["head"]["soaked"], n))


_LANE = [0]


def _next_z(z):
    """Soak cells outlive their chain (5000 ticks) and the registry has no clear verb: give each soak chain its own lane, 7+ cells apart (never the anchor row) (HARNESS 2026-10-16)."""
    _LANE[0] += 1
    return z + (-14, -7, 7, 14)[_LANE[0] % 4]


def _soak_ratio_chain(t, comp_name, setting, expect, prefix, subject=None, **arm):
    """Growth-rate ratio on one soaked plant vs an unsoaked control, both read from the inspect pane. subject None = the
    vanilla SOAKER; "native" = the registry's dry native."""
    x, z = t.anchor
    z = _next_z(z)
    with _comp(t, comp_name, toggle=setting):
        _prep(t, 40)
        _env_grows(t)
        subj = _N["plant"] if subject == "native" else SOAKER
        a = _place(t, subj, x - 8, z, 0.5)
        b = _place(t, subj, x + 8, z, 0.5)
        ra0, rb0 = _rate(t, a), _rate(t, b)
        if _live(t) and rb0 <= 0:
            _unmeasured(t, "SITE: the control bush's GrowthRate is 0 (night/cold/no fertility): %s" % rb0)
        with _arm(t, **arm):
            n = _soak(t, x - 8, z)
            ra1, rb1 = _rate(t, a), _rate(t, b)
        _note(t, prefix, {"rateA_before": ra0, "rateA_after": ra1, "ctrl_before": rb0, "ctrl_after": rb1, "cells": n})
        if _live(t):
            # HARNESS 2026-10-17 (live walk): an arm that lifts the dry penalty (vanillaCropsNeedWater=False, enabled=False)
            # legitimately moves EVERY plant's rate (x0.1 dry -> x1), the control too (10 -> 100 live). So a refused-soak
            # arm compares the soaked plant with the control under the SAME arm; the drift guard holds for the other arms.
            if expect is None:
                ratio = ra1 / rb1 if rb1 > 0 else 0.0
                if abs(ratio - 1.0) > 0.05:
                    _fail("soak was meant to be REFUSED (soaked = control) but soaked %s vs control %s (x%.2f); "
                          "soaked %d cells" % (ra1, rb1, ratio, n))
                return
            if abs(rb1 - rb0) > max(1.0, 0.02 * rb0):
                _fail("the UNSOAKED control's rate moved %s -> %s: the soak leaked or the site drifted" % (rb0, rb1))
            ratio = ra1 / ra0 if ra0 > 0 else 0.0
            if abs(ratio - expect) > 0.2 * expect:
                _fail("soaked growth rate x%.2f, expected x%s (rate %s -> %s)" % (ratio, expect, ra0, ra1))


# EXPLOSIVE_GROWTH_RULED_REWRITE (spec 2026-10-16 §2.5). A soak is one water source among several now (presence model):
# the debug soak is a TIMED source, as Cracked Lands's flood is. The ratios below are the ruled ones.

@suite.chain("dry_native_x100_wet_over_dry")
def dry_native_x100_wet_over_dry(t):
    """C6 x0.1 dry, W3 x10 wet: one dry native soaked vs its unsoaked twin; the soaked one's rate goes x100 (0.1 -> 10)."""
    _soak_ratio_chain(t, "dry_native_wet_is_100x_dry", "dryWetMultiplier", 100.0, "dry_native_ratio", subject="native")


@suite.chain("dry_native_rate_follows_setting")
def dry_native_rate_follows_setting(t):
    _soak_ratio_chain(t, "dry_native_wet_multiplier_follows_setting", "dryWetMultiplier", 30.0, "dry_native_x3",
                      subject="native", dryWetMultiplier=3.0)


@suite.chain("vanilla_needs_water_nearby")
def vanilla_needs_water_nearby(t):
    """Setting A default (C4, OQ-16/17): a vanilla bush grows x0.1 dry and x1 with water within 2 cells: ratio x10."""
    _soak_ratio_chain(t, "vanilla_plant_x01_dry_x1_watered", "vanillaCropsNeedWater", 10.0, "vanilla_ratio")


@suite.chain("vanilla_normal_setting")
def vanilla_normal_setting(t):
    """Setting A `normal`: water changes nothing for a vanilla plant."""
    _soak_ratio_chain(t, "vanilla_normal_ignores_water", "vanillaCropsNeedWater", None, "vanilla_normal",
                      vanillaCropsNeedWater=False)


@suite.chain("master_switch_off")
def master_switch_off(t):
    """enabled=false: the soak is refused (TrySoak) and the GrowthRate postfix is a no-op."""
    _soak_ratio_chain(t, "master_off_refuses_soak", "enabled", None, "master_off", enabled=False)


@suite.chain("soak_exempt_plants")
def soak_exempt_plants(t):
    """A soaked disk holding one soaker and the never-soak plants: the Report's `topNone/exempt`
    counts exactly the exempt ones that placed, and the control bush counts as `immature`."""
    x, z = t.anchor
    with _comp(t, "exempt_and_cave_plants_never_soak", toggle="cavePlantsNeverSoak"):
        _prep(t, 40)
        _env_grows(t)
        _place(t, _N["plant"], x, z, 0.5)   # a native: counts as immature (a vanilla plant never cycles: topNone/exempt)
        placed = 0
        for i, d in enumerate(EXEMPT_PLANTS + [CAVE_PLANT]):
            try:
                _place(t, d, x - 2 + (i % 4), z + 1 + (i // 4), 0.5)
                placed += 1
            except _Unmeasured:
                t.upstream_failed = False       # one plant refusing terrain must not hide the others
                t._why = None
        if _live(t) and placed < 2:
            _unmeasured(t, "only %d of %d never-soak plants could be placed" % (placed, len(EXEMPT_PLANTS) + 1))
        _soak(t, x, z)
        rep = _report(t)
        if _live(t):
            tl = rep["tail"]
            if tl["immature"] != 1:
                _fail("the control native should read immature=1 (a soaked growing plant); got %r -- the Report "
                      "cannot see soaked plants, so the exempt count below means nothing" % tl)
            if tl["topNone/exempt"] != placed:
                _fail("topNone/exempt=%r but %d never-soak plants are in the soaked disk" % (tl["topNone/exempt"], placed))


# EGROWTH_TREMBLE_DIAGNOSE_SIZE_JUMP_WOBBLE (2026-11-01, offline, code read plus a computed series; nothing here was
# watched live). The owner saw mushrooms jump big/small/big and asked whether a gentle swell was failing on framerate.
# CONFIRMED by code: nothing in this mod animates. No draw-loop, frame-time or real-time read exists in Source. A drawn
# plant size changes only on tick -> the 250-tick pass -> MapMeshDirty -> Plant.Print -> VisualScale. So a paused game
# does not flip, and the size is a function of TPS, never of FPS.
# CONFIRMED: the tremble band (.70 to .95) is a map-wide two-state jump of +3.5% / -3.5% (7.25% peak to peak, map-global
# wobbleParity, no per-plant phase), one flip per 250 ticks: 4.17 s at 60 TPS, 0.69 s at 360 TPS. One 6h climb is 15 flips.
# The jump is relative, so its size is the plant: Wrinklecap 8 px, Shinecap 27 px, DribblingCap 45 px at 2x.
# CONFIRMED: a larger, slower swing exists: wet/dry charge moves the 8-step swell up and down, with no hysteresis at a
# step edge (a step lasts 1594 ticks wet, 797 dry). Full 2x to 1x dry takes 7500 ticks.
# CONFIRMED defect, fixed: reprintIntervalTicks is read on the pass, so 60-259 all meant 250 and "lower = smoother" was
# false twice over. The slider now snaps to the pass grid (WobbleGapTicks) and the label says what it does.
# FALSE THEORIES, kept because each is the obvious next guess: a Sin/breathing animation at low FPS (none exists); growth
# stage art or Plant_GrowthStaged (stage plants only, and monotone); weather graphic swap (grey crown only); the
# CrackedLands flood cohort (Irqit pawns); TreeMushroom jumping (roster top None, it never charges); the resow cycle
# (the parent dies and sprouts at .05, not a seconds-scale event); immature plants (arming needs growth >= .999).
# LIVE ONLY, still unproven: which def he saw, that it held a charge in band, flip versus wet/dry on that map, the frame
# cost of a flip (up to 225 sections on a 250 map), actual TPS and FPS. Series: D:\ClaudeWork\rimmandrake\egrowth_tremble_diag
# --------------------------------------------------------------------------- the charge and the churn top

def _churn_cycle(t, comp, produce_expected, **arm):
    """Soak a mature rice plant, arm, force 0.9, wait for the top. Returns observations."""
    x, z = t.anchor
    rect = "%d,%d,10,10" % (x - 5, z - 5)
    cell = "%d,%d,1,1" % (x, z)
    _prep(t, 40)
    with _arm(t, **arm):
        tid, rep = _arm_charge(t, _N["plant"], x, z)
        if _live(t) and produce_expected and rep["tail"]["charging"] != 1:
            _fail("a mature soaked %s should be charging=1 after two passes; Report: %r" % (_N["plant"], rep))
        sprouts_armed = _count(t, _N["plant"], rect)
        _act(t, P_CHARGE)
        _wait(t, 2500)
        rep2 = _report(t)
        gone = _count(t, _N["plant"], cell) == 0
        produce = _count(t, _N["produce"], rect)
        sprouts = _count(t, _N["plant"], rect)
    _note(t, comp, {"sprouts_when_armed": sprouts_armed, "original_gone": gone, "produce_things": produce,
                    "plants_after_top": sprouts, "report_after": rep2})
    return {"gone": gone, "produce": produce, "sprouts": sprouts, "sprouts_armed": sprouts_armed,
            "report": rep2, "armed": rep}


@suite.chain("churn_cycle")
def churn_cycle(t):
    """The dry cycle (OQ-6): arm -> charge -> fruit + many sprouts, the parent dies. defaultRuptureChance 0 pins the
    outcome to Fruit (the 1-in-3 Burst share is probe_rules' row)."""
    with _comp(t, "mature_soaked_plant_charges_then_churns", toggle="churnEnabled"):
        o = _churn_cycle(t, "churn_cycle", True, defaultRuptureChance=0.0)
        if _live(t):
            if o["report"]["tail"]["charging"] != 0:   # HARNESS 2026-10-17: head is map-global; the wave arms other plants
                _fail("charge did not complete in 2500 ticks from 0.9 (0.1 of a 15000-tick clock is ~1500): %r" % o["report"])
            if not o["gone"]:
                _fail("the soaked, fully charged plant was not destroyed by its top (Churn)")
            if o["produce"] < 1:
                _fail("Churn dropped no %s (harvestedThingDef x6 x produceFactor 1)" % _N["produce"])
            if o["sprouts"] < 2:
                _fail("the dry cycle sowed %d plants near the stump; it sows 4-7 (respecting built ground)" % o["sprouts"])


@suite.chain("ground_tell_on")
def ground_tell_on(t):
    """The ground tell fires when a charge ARMS: the ground darkens (water filth). D11: NO sprout at arming any more
    (sprouts belong to the outcome)."""
    x, z = t.anchor
    rect = "%d,%d,10,10" % (x - 5, z - 5)
    with _comp(t, "ground_tell_darkens_without_sprouting", toggle="groundTellEnabled"):
        _prep(t, 40)
        _, rep = _arm_charge(t, _N["plant"], x, z)
        n = _count(t, _N["plant"], rect)
        wet = _count(t, "Filth_Water", "%d,%d,1,1" % (x, z))
        if _live(t):
            if rep["tail"]["charging"] != 1:
                _fail("the soaked mature native should be charging=1: %r" % rep)
            if n != 1:
                _fail("%d plants stand near the arming plant; D11 dropped the arming sprout (want only itself)" % n)
            if wet < 1:
                _fail("the ground tell left no Filth_Water on the arming plant's cell")


@suite.chain("ground_tell_off")
def ground_tell_off(t):
    x, z = t.anchor
    rect = "%d,%d,10,10" % (x - 5, z - 5)
    with _comp(t, "ground_tell_off_sows_nothing", toggle="groundTellEnabled"):
        _prep(t, 40)
        with _arm(t, groundTellEnabled=False):
            _, rep = _arm_charge(t, _N["plant"], x, z)
            n = _count(t, _N["plant"], rect)
        if _live(t):
            if rep["tail"]["charging"] != 1:
                _fail("with the tell off the plant must STILL charge (charging=1): %r" % rep)
            if n != 1:
                _fail("groundTellEnabled=false but %d plants stand near the charger (expected only itself)" % n)


@suite.chain("churn_off")
def churn_off(t):
    """churnEnabled=false: a fully charged plant just relaxes -- no top, no produce, it lives."""
    with _comp(t, "churn_off_plant_relaxes", toggle="churnEnabled"):
        o = _churn_cycle(t, "churn_off", False, churnEnabled=False)
        if _live(t):
            if o["gone"]:
                _fail("churnEnabled=false but the charged plant was destroyed")
            if o["produce"] != 0:
                _fail("churnEnabled=false but %d %s dropped" % (o["produce"], _N["produce"]))
            if o["report"]["tail"]["charging"] != 0:   # HARNESS 2026-10-17: head is map-global; the wave arms other plants
                _fail("the charge record should be dropped once the top resolves to nothing: %r" % o["report"])


@suite.chain("charge_hours")
def charge_hours(t):
    """chargeHours=1 -> a 2500-tick clock: the top fires on its own within ~3500 ticks of arming
    (the default 6 h clock needs ~15000). No ChargeAll shortcut."""
    x, z = t.anchor
    cell = "%d,%d,1,1" % (x, z)
    with _comp(t, "charge_hours_sets_the_clock", toggle="chargeHours"):
        _prep(t, 40)
        with _arm(t, chargeHours=1.0):
            _arm_charge(t, _N["plant"], x, z)
            _wait(t, 3600)
            gone = _count(t, _N["plant"], cell) == 0
        if _live(t) and not gone:
            _fail("chargeHours=1 but the plant is still standing ~4300 ticks after arming (clock ~2500)")


# --------------------------------------------------------------------------- suppression (the SURVIVE verb)

@suite.chain("suppression_on")
def suppression_on(t):
    """Suppress at the plant: the grid dries the cells, refuses new soak there, and a charging plant
    relaxes to zero -- alive, no top."""
    x, z = t.anchor
    rect = "%d,%d,10,10" % (x - 5, z - 5)
    with _comp(t, "suppression_dries_and_defuses", toggle="suppressionEnabled"):
        _prep(t, 40)
        _, rep0 = _arm_charge(t, _N["plant"], x, z)
        if _live(t) and rep0["tail"]["charging"] != 1:
            _fail("precondition: the plant should be charging=1: %r" % rep0)
        _act(t, P_SUPPRESS, x, z)
        rep1 = _report(t)
        n_again = _soak(t, x, z)
        _wait(t, 1800)
        rep2 = _report(t)
        alive = _count(t, _N["plant"], "%d,%d,1,1" % (x, z)) == 1
        produce = _count(t, _N["produce"], rect)
        _note(t, "suppression", {"after_suppress": rep1, "resoak_cells": n_again, "after_relax": rep2})
        if _live(t):
            if rep1["head"]["suppressed"] < 13:
                _fail("Suppress r2 marked %r cells (disk r2.5 is 21)" % rep1["head"]["suppressed"])
            if rep1["head"]["soaked"] >= rep0["head"]["soaked"]:
                _fail("suppression did not dry any soaked cell (%r -> %r)" % (rep0["head"]["soaked"], rep1["head"]["soaked"]))
            if n_again >= 29 - rep1["head"]["suppressed"] + 1:
                _fail("a re-soak over suppressed ground still took %d cells; suppressed cells must refuse" % n_again)
            if rep2["tail"]["charging"] != 0:   # HARNESS 2026-10-17: head is map-global; the wave arms other plants
                _fail("the charge did not relax to zero within ~1800 ticks of drying: %r" % rep2)
            if not alive or produce:
                _fail("a relaxed plant must live and fire no top (alive=%s, produce=%d)" % (alive, produce))


@suite.chain("suppression_off")
def suppression_off(t):
    x, z = t.anchor
    with _comp(t, "suppression_off_is_inert", toggle="suppressionEnabled"):
        _prep(t, 40)
        with _arm(t, suppressionEnabled=False):
            n = _soak(t, x, z)
            _act(t, P_SUPPRESS, x, z)
            rep = _report(t)
        if _live(t):
            if rep["head"]["suppressed"] != 0:
                _fail("suppressionEnabled=false but %r cells were suppressed" % rep["head"]["suppressed"])
            if rep["head"]["soaked"] != n:
                _fail("suppressionEnabled=false but the soak changed (%d -> %r)" % (n, rep["head"]["soaked"]))


# --------------------------------------------------------------------------- save/load round trip (Scribe)

SCRIBE_NODE_CLASS = "RimMandrake.ExplosiveGrowth.RM_MapComponent_ExplosiveGrowth"
SCRIBE_DICTS = ("soakUntil", "suppressedUntil", "ashUntil", "charges", "rainUsed")
SCRIBE_SAVE = "RM_EG_scribe_round_trip"


def _scribe_node(path):
    """(component element, ticksGame) from a .rws: the ONE map component element of ours, and the save's clock."""
    root = ET.parse(path).getroot()
    nodes = [e for e in root.iter("li") if e.get("Class") == SCRIBE_NODE_CLASS]
    if len(nodes) != 1:
        raise ExpectationFailed("%s holds %d %s elements, want 1" % (path, len(nodes), SCRIBE_NODE_CLASS))
    tick = root.find("game/tickManager/ticksGame")
    return nodes[0], (int(tick.text) if tick is not None and tick.text else None)


def _scribe_counts(node):
    """{dict label: (keys, values)} as written; a missing or IsNull node reads (None, None)."""
    out = {}
    for label in SCRIBE_DICTS:
        d = node.find(label)
        if d is None or d.get("IsNull"):
            out[label] = (None, None)
        else:
            out[label] = (len(d.findall("keys/li")), len(d.findall("values/li")))
    out["ruptures"] = (len(node.findall("ruptures/li")), None)
    return out


def _save_now(t, name):
    import validation_core as V   # noqa: E402 - lazily: the offline probe never touches the Saves folder
    r = t.session.call("rimworld/save_game", saveName=name)
    if not (r or {}).get("success", True) or not V._wait_saved(name):
        _unmeasured(t, "HARNESS: save_game %s did not write a settled .rws: %r" % (name, r))
    return os.path.join(V.SAVES, name + ".rws")


class _PollBridge(object):
    """validation_core's load helpers speak the Guarded-proxy dialect (`call(tool, _answer=True)`); a modcheck Session
    refuses any key a tool does not declare (live 2026-11-02: UnknownParameterError on jawa/map_info `_answer`). This
    drops the flag, and reads a refused poll while the load is still finishing as a not-yet answer, never a fault."""

    def __init__(self, session):
        self.session = session

    def call(self, tool, _answer=False, **kw):
        try:
            r = self.session.call(tool, **kw)
        except Exception as ex:   # noqa: BLE001 - a poll mid-load; _wait_playing keeps polling until its budget
            return {"success": False, "error": str(ex)[:200]}
        return r if isinstance(r, dict) else {}


@suite.chain("scribe_round_trip")
def scribe_round_trip(t):
    """EGROWTH_SAVELOAD_PROVE_DICT_SCRIBE_SHARE: ExposeData shares ONE tmpKeys list across five dictionaries and tmpInts
    across four. Safe by the engine (Scribe_Collections builds a non-Reference dictionary in LoadingVars, right after its
    own fresh working lists load; offline: Utils/selftest_explosivegrowth_scribe_share.py). This row is the game's word:
    populate soak, suppression and a charge with DIFFERENT counts, save A, load A, save B at the same tick: the component's
    XML node must be byte-identical (every key, value and charge record), and the Report counts must match."""
    x, z = t.anchor
    with _comp(t, "scribe_dicts_survive_save_load"):
        _prep(t, 40)
        _arm_charge(t, _N["plant"], x, z)
        _act(t, P_SUPPRESS, x + 12, z + 12)          # far from the charge: suppression must not defuse it
        rep0 = _report(t)
        if not _live(t):
            return
        import helpers as H   # noqa: E402 - modcheck puts its own directory on sys.path
        import validation_core as V   # noqa: E402
        H.pause(t.session)
        h0 = rep0["head"]
        if not (h0["soaked"] and h0["suppressed"] and h0["charging"]):
            _unmeasured(t, "SITE: precondition needs soak, suppression and a charge all populated: %r" % (h0,))
        path_a = _save_now(t, SCRIBE_SAVE)
        node_a, tick_a = _scribe_node(path_a)
        counts_a = _scribe_counts(node_a)
        ld = t.session.call("rimworld/load_game", saveName=SCRIBE_SAVE)
        ok, st = V._wait_playing(_PollBridge(t.session))
        if not ok:
            _unmeasured(t, "HARNESS: load_game %s never reached Playing (%r; reply %r)" % (SCRIBE_SAVE, st, ld))
        # live 2026-11-02: every load of this save raises VEF's Dialog_NewFactionSpawning, one per missing faction; left
        # open it blocks the next chain's preflight (no_modal). The shared broker answers "Don't ask for this faction again" (world unchanged).
        import quiet_site as QS   # noqa: E402 - modcheck dir is on sys.path wherever suite is importable
        qs = QS.QuietSite(t.session, controls=["modal_broker"])
        modals = qs.modals()
        if qs.problems:
            _unmeasured(t, "HARNESS: modal(s) after load_game %s not answered: %s" % (SCRIBE_SAVE, qs.problems))
        H.pause(t.session)
        t.bridge_call("jawa/static_call", type="Verse.Log", method="Clear")
        rep1 = _report(t)
        path_b = _save_now(t, SCRIBE_SAVE + "_b")
        node_b, tick_b = _scribe_node(path_b)
        counts_b = _scribe_counts(node_b)
        node_a.tail = node_b.tail = None
        same = ET.tostring(node_a) == ET.tostring(node_b)
        _note(t, "scribe_round_trip", {"before": h0, "after": rep1["head"], "tick_a": tick_a, "tick_b": tick_b,
                                        "counts_a": counts_a, "counts_b": counts_b, "identical": same,
                                        "modals_answered": len(modals.get("handled") or [])})
        for name in (SCRIBE_SAVE, SCRIBE_SAVE + "_b"):   # every non-canonical save is disposable (owner 2026-10-24)
            try:
                os.remove(os.path.join(V.SAVES, name + ".rws"))
            except OSError:
                pass
        for label in ("soakUntil", "suppressedUntil", "charges"):
            k, v = counts_a[label]
            if not k or k != v:
                _fail("save A wrote %s with keys=%r values=%r (want equal and non-zero)" % (label, k, v))
        if counts_a["soakUntil"][0] == counts_a["suppressedUntil"][0]:
            _unmeasured(t, "SITE: soak and suppression counts are equal (%r); a swap could not show" % (counts_a,))
        for k in ("soaked", "suppressed", "charging", "ruptures", "ashRestarts"):
            if rep1["head"].get(k) != h0.get(k):
                _fail("Report %s changed across save/load: %r -> %r" % (k, h0.get(k), rep1["head"].get(k)))
        # live 2026-11-02: the load runs ONE tick before H.pause lands (3903 -> 3904) and the node was still identical.
        # Ticks can only break identity (a decaying entry, a charge advancing), never forge it, so identity at any tick
        # is the pass; a DIFFERENCE is judged only at the same tick, and with the clock moved it is not comparable.
        if not same and (tick_a is None or tick_a != tick_b):
            _unmeasured(t, "HARNESS: the node differs and the clock moved between save A and save B (%r -> %r); "
                           "not comparable" % (tick_a, tick_b))
        if not same:
            _fail("the component node differs after save -> load -> save at the same tick: A %r, B %r"
                  % (counts_a, counts_b))


# --------------------------------------------------------------------------- the other tops (donor plants)

# Each top chain fires a plant whose ROSTER ROW carries that top (RM_ExplosiveGrowthRoster.xml and the RUT roster),
# tried in order, the first one loaded on the tier wins. Never a hard-coded single name: EGROWTH_TINDER_HAY_PROVE_COMES_UP_EMPTY
# (2026-10-22) fired RM_FE_Plant_Quickgrass, whose row is top=Churn since the 2026-10-16 C3 ruling, so "Tinder" left
# Hay=0; the other four names were Alpha Biomes / ReGrowth donors retired 2026-10-18. Only non-tree rows: a tree's
# forced top is TreeBurst, never its row's top. selftest_explosivegrowth_top_donors.py pins every name to its row.
TOP_DONORS = {
    "Burst": ("RSW_JekkaGrass", "RM_TwistingThorngrass", "RM_BloomCrop"),
    "Tinder": ("RM_FE_Plant_ScorchFruit",),
    "Slime": ("RM_Plant_SlimeGrass", "RM_Plant_Thumbstalk"),
    "Rupture": ("RM_Lashgrass", "RM_Bleedleaf"),
    "Flush": (),     # the only Flush row, RSW_Plant_HydenockTree_Wild, is a tree (TreeBurst): this chain reads UNMEASURED
}


def _top_donor(t, top):
    """The first TOP_DONORS[top] plant loaded on this tier; UNMEASURED (SITE, not a mod fault) when none is."""
    cands = TOP_DONORS[top]
    if not _live(t):
        return cands[0] if cands else "NONE"
    if not cands:
        _unmeasured(t, "no non-tree roster row has top=%s: a tree's forced top is TreeBurst, so this chain has no subject"
                       % top)
    tried = []
    for d in cands:
        r = t.bridge_call("jawa/get_defs", defs="ThingDef/%s" % d)
        if not isinstance(r, dict) or r.get("success") is not True:
            _unmeasured(t, "get_defs ThingDef/%s could not be asked: %s" % (d, str(r)[:140]))
        if not r.get("notFound"):
            return d
        tried.append(d)
    _unmeasured(t, "no top=%s donor is loaded on this tier (tried %s) -- run on a list that carries one; this is NOT a "
                   "mod fault" % (top, ", ".join(tried)))


def _top_chain(t, comp_on, comp_off, top, setting, observe, expect_on, expect_off, why, pre=None):
    """Fire a `top` donor plant's top directly (no charge needed). `observe(t, x, z)` returns a dict and reads the
    donor's name from t._eg_donor; `expect_on`/`expect_off` map a key to a predicate (True = must hold)."""
    x, z = t.anchor
    # The OFF arm falls back to the default dry cycle, which bursts 1 in 3 (C3): defaultRuptureChance 0 pins it to the
    # non-violent fallback so "no hay / no cloud" is deterministic (the share itself is probe_rules' row).
    for name, arm, expect, tog in ((comp_on, {}, expect_on, None),
                                   (comp_off, {setting: False, "defaultRuptureChance": 0.0}, expect_off, setting)):
        with _comp(t, name, toggle=tog):
            _prep(t, 40)
            donor = t._eg_donor = _top_donor(t, top)
            _place(t, donor, x, z, 1.0)
            # ARM ISOLATION (LIVE 2026-10-16): the report's counters are cumulative for the session, so the ON arm's
            # leftovers read as the OFF arm's. `pre` takes the counters BEFORE this arm fires; observers report deltas.
            t._eg_base = pre(t) if pre else None
            with _arm(t, **arm):
                _act(t, P_FIRE, x, z)
                obs = observe(t, x, z)
            _note(t, name, obs)
            if _live(t):
                for k, (pred, msg) in expect.items():
                    if not pred(obs[k]):
                        _fail("%s: %s -- observed %s=%r (%s)" % (name, msg, k, obs[k], why))


def _obs_common(t, x, z, defs):
    rect = "%d,%d,10,10" % (x - 5, z - 5)
    out = {"plant_at_cell": None}
    for d in defs:
        out[d] = _count(t, d, rect)
    return out


@suite.chain("top_burst")
def top_burst(t):
    def obs(t, x, z):
        o = _obs_common(t, x, z, ["Hay"])
        o["plant_at_cell"] = _count(t, t._eg_donor, "%d,%d,1,1" % (x, z))
        return o
    _top_chain(t, "burst_pops_leaves_chaff", "burst_off_falls_back_to_churn", "Burst", "burstEnabled", obs,
               {"plant_at_cell": ((lambda v: v == 0), "the burst plant must be gone"),
                "Hay": ((lambda v: v >= 1), "a Burst leaves hay chaff")},
               {"Hay": ((lambda v: v == 0), "burstEnabled=false falls back to Churn: no hay")},
               "RM_TopResolver.Burst (3-6 hay) vs Fallback()")


@suite.chain("top_tinder")
def top_tinder(t):
    def obs(t, x, z):
        o = _obs_common(t, x, z, ["Hay"])
        o["plant_at_cell"] = _count(t, t._eg_donor, "%d,%d,1,1" % (x, z))
        o["Hay_stack"] = _stack_total(t, "Hay", "%d,%d,10,10" % (x - 5, z - 5))
        return o
    # Hay_stack 8..14 is Burst(tinder: true)'s own range; a plain Burst leaves 3..6, so a Tinder routed to
    # Burst(tinder: false) reads red here (pinned offline by selftest_explosivegrowth_top_donors.py).
    _top_chain(t, "tinder_leaves_fuel", "tinder_off_falls_back_to_churn", "Tinder", "tinderEnabled", obs,
               {"plant_at_cell": ((lambda v: v == 0), "the tinder plant must be gone"),
                "Hay": ((lambda v: v >= 1), "a Tinder burst leaves hay (8-14)"),
                "Hay_stack": ((lambda v: 8 <= v <= 14), "a Tinder burst leaves 8-14 hay in total, not Burst's 3-6")},
               # T2: no hay alone is also what a Fire that does NOTHING leaves (this item's own fault: an Exempt donor,
               # top None). The fallback (DryFruit / Wither) kills the parent and never sows on its own cell
               # (RadialCellsAround useCenter=false), so the donor's cell must be empty too.
               {"plant_at_cell": ((lambda v: v == 0), "tinderEnabled=false falls back to the default cycle: the parent "
                                                      "fruits and is gone (a no-op Fire leaves it standing)"),
                "Hay": ((lambda v: v == 0), "tinderEnabled=false falls back to Churn: no hay")},
               "RM_TopResolver.Burst(tinder: true)")


@suite.chain("top_slime")
def top_slime(t):
    def obs(t, x, z):
        rect = "%d,%d,8,8" % (x - 4, z - 4)
        o = _obs_common(t, x, z, ["Filth_Slime"])
        tr = t.bridge_call("jawa/get_terrain_batch", rects=rect)
        o["slime_terrain_cells"] = (tr or {}).get("ops", "").count("RM_Slime_Rich") if _live(t) else 0
        o["plant_at_cell"] = _count(t, t._eg_donor, "%d,%d,1,1" % (x, z))
        o["slime_anywhere"] = o["Filth_Slime"] + o["slime_terrain_cells"]
        return o
    _top_chain(t, "slime_turns_the_ground", "slime_off_falls_back_to_churn", "Slime", "slimeEnabled", obs,
               {"plant_at_cell": ((lambda v: v == 0), "the slime plant must be gone"),
                "slime_anywhere": ((lambda v: v >= 1), "a Slime top leaves RM_Slime_Rich ground (or Filth_Slime if the terrain is absent)")},
               {"slime_anywhere": ((lambda v: v == 0), "slimeEnabled=false falls back to Churn: no slime ground or filth")},
               "RM_TopResolver.Slime: RM_Slime_Rich ring, or Filth_Slime when the terrain is absent")


@suite.chain("top_rupture")
def top_rupture(t):
    def obs(t, x, z):
        o = _obs_common(t, x, z, ["Filth_Blood"])
        o["plant_at_cell"] = _count(t, t._eg_donor, "%d,%d,1,1" % (x, z))
        base = getattr(t, "_eg_base", None) or {}
        now = _report(t)["head"].get("ruptures")
        o["ruptures"] = (now - base.get("ruptures", 0)) if isinstance(now, int) and isinstance(base.get("ruptures", 0), int) else now
        _remove_pawns_in(t.bridge_call, "%d,%d,14,14" % (x - 7, z - 7))
        return o
    _top_chain(t, "rupture_opens_a_cloud_zone", "rupture_off_falls_back_to_churn", "Rupture", "ruptureEnabled", obs,
               {"plant_at_cell": ((lambda v: v == 0), "the ruptured plant must be gone"),
                "Filth_Blood": ((lambda v: v >= 1), "a Rupture splashes blood filth (40% of 21 cells)"),
                "ruptures": ((lambda v: v == 1), "a Rupture registers one cloud zone")},
               {"ruptures": ((lambda v: v == 0), "ruptureEnabled=false falls back to Churn: no cloud zone"),
                "Filth_Blood": ((lambda v: v == 0), "ruptureEnabled=false falls back to Churn: no blood")},
               "RM_TopResolver.Rupture / AddRupture",
               pre=lambda t: {"ruptures": _report(t)["head"].get("ruptures", 0)})


@suite.chain("top_flush")
def top_flush(t):
    def obs(t, x, z):
        return {"plant_at_cell": _count(t, t._eg_donor, "%d,%d,1,1" % (x, z))}
    _top_chain(t, "flush_plant_survives", "flush_off_falls_back_to_churn", "Flush", "flushEnabled", obs,
               {"plant_at_cell": ((lambda v: v == 1), "a Flush top leaves the giant standing")},
               {"plant_at_cell": ((lambda v: v == 0), "flushEnabled=false falls back to Churn: the plant dies")},
               "RM_TopResolver.Flush")


@suite.chain("burst_hurts_pawns")
def burst_hurts_pawns(t):
    """A burst injures a pawn within 2.9 cells (a light blunt hit + a stun, never lethal); the setting off does not."""
    x, z = t.anchor
    for name, arm, hurt, tog in (("burst_bruises_nearby_pawn", {}, True, None),
                                 ("burst_hurt_off_spares_pawn", {"burstHurtsPawns": False}, False, "burstHurtsPawns")):
        with _comp(t, name, toggle=tog):
            _prep(t, 40)
            _place(t, _top_donor(t, "Burst"), x, z, 1.0)
            pid = t.spawn_pawn("Colonist", hostile=False)
            if _live(t) and not pid:
                _unmeasured(t, "could not spawn the colonist")
            t.bridge_call("jawa/set_draft", pawnId=pid, drafted=True)
            with _arm(t, **arm):
                _act(t, P_FIRE, x, z)
                r = t.bridge_call("jawa/pawn_get", pawn=pid)
            if _live(t):
                snap = (r or {}).get("pawn") or r or {}
                if not isinstance(snap, dict) or "hediffs" not in snap:
                    _unmeasured(t, "jawa/pawn_get has no hediffs list: %s" % str(r)[:160])
                n = len(snap["hediffs"])
                if hurt and n < 1:
                    _fail("a pawn on the burst plant's cell took no injury (hediffs=%d)" % n)
                if not hurt and n != 0:
                    _fail("burstHurtsPawns=false but the pawn carries %d hediff(s): %s" % (n, str(snap["hediffs"])[:200]))


# --------------------------------------------------------------------------- the scope (EXPLOSIVE_GROWTH_MERGE_COMES_HOME)

@suite.chain("scope_native_only")
def scope_native_only(t):
    """Option OFF (the shipped default), override cleared: a map whose biome Baroque Biomes does not ship is out of
    scope (no soak, no band). Can FAIL: an engine that ignored the scope would read biomeInScope=True. The option's ON
    state is deliberately untested (owner, 2026-10-16: "we won't test or support that")."""
    with _comp(t, "default_runs_only_in_baroque_biomes_biomes", toggle="nativesSameRuleInOtherBiomes"):
        try:
            v, raw = _test_scope_all(t, False)
            _note(t, "scope_off", raw)
            if _live(t):
                if v.get("forcedBy", "none") != "none":
                    _unmeasured(t, "SITE: roster %s puts every biome in scope (a campaign layer is loaded), so the "
                                   "default scope cannot be seen on this list: %s" % (v.get("forcedBy"), raw))
                if v.get("home", "NONE") != "mandrake.rm.biomes":
                    _fail("the engine's home mod is %r, not Baroque Biomes (mandrake.rm.biomes): it is not composed, "
                          "or a standalone copy loaded: %s" % (v.get("home"), raw))
                if v.get("option") != "False":
                    _unmeasured(t, "SITE: nativesSameRuleInOtherBiomes is on in this player's settings: %s" % raw)
                if int(v.get("homeBiomes", 0)) < 1:
                    _fail("no Baroque Biomes BiomeDef is in the scope table: %s" % raw)
                if v.get("mapBiomeIsHome") == "True":
                    _unmeasured(t, "SITE: the test map's biome (%s) is a Baroque Biomes biome, so it cannot stand for "
                                   "a foreign one: %s" % (v.get("mapBiome"), raw))
                if v.get("biomeInScope") != "False":
                    _fail("option off, override off, foreign biome %s, yet biomeInScope=%s: %s"
                          % (v.get("mapBiome"), v.get("biomeInScope"), raw))
        finally:
            if t.session is not None:
                try:
                    _test_scope_all(t, True, unguarded=True)    # the rest of the suite stages on this foreign-biome map
                except Exception as e:
                    print("[eg] RESTORE FAILED test scope (on): %s" % e, file=sys.stderr, flush=True)


# --------------------------------------------------------------------------- the everyday bands

# --------------------------------------------------------------------------- settings round trip

# Settings with no reachable live effect in this suite; each gets a write + read-back so a mistyped
# field name or a broken static still FAILS. (default, alternate) -- the alternate differs from the default.
FLIPS = [
    ("minGrowDaysToSoak", 1.0, 2.0),        # registry rebuild only on WriteSettings/startup: not live
    ("irrigationSoakEnabled", True, False),  # needs FlowWorks
    ("sprinklersEnabled", True, False),      # needs FlowWorks sprinklers
    ("gradientSurgeSoakEnabled", True, False),  # needs EnvironmentalHazards' gradient axis
    ("maxOvergrowthScale", 2.0, 1.5),        # visual (Plant.Print scale)
    ("reprintIntervalTicks", 250, 500),      # visual cadence / perf
    ("hueShiftEnabled", True, False),        # visual (Plant.Graphic tint)
    ("tellSoundsEnabled", True, False),      # audio
    ("ruptureMutationChance", 0.08, 0.2),    # statistical, needs Contagion hediffs + a pawn in the cloud
    ("harvestJackpotEnabled", True, False),  # needs a harvesting pawn (YieldNow)
    ("lastSwingGambleEnabled", True, False),  # needs a cutting pawn, random (PlantCollected)
    ("treeRatio", 0.625, 0.5),               # only a woody NON-tree reads it now (RM_Greatbole, tree_burst_design §0)
    ("treeLitresPerDayOfLife", 40.0, 80.0),  # probe_tree_life reads the drink at the default
    ("treeDrinkLitresPerDay", 40.0, 20.0),   # a continuous source's daily cap: needs a river tree over days
    ("treeBurstDefaultLogs", 10, 5),         # a non-wood tree's burst: probe_tree_life reads the default when it picks one
    ("stuntedMultiplier", 0.4, 0.5),         # its effect is read by probe_stalled on an RM_Cauldron map (S0-7)
    ("wetNativeMultiplier", 4.0, 3.0),       # probe_rules reads it at the default
    ("dryDryMultiplier", 0.1, 0.2),
    ("fireDryMultiplier", 1.0, 0.5),
    ("vanillaDryMultiplier", 0.1, 0.2),
    ("nearbyRadius", 2, 3),
    ("nativesSameRuleInOtherBiomes", False, True),  # UNSUPPORTED by ruling (OQ-10): round trip only, no behaviour row
    ("wetFruitFactor", 2.0, 3.0),            # needs a wet native's cycle (a wet-biome map)
    ("cropSelfFruitEnabled", True, False),   # OWED live row: a growing zone of a native crop
    ("waterUseEnabled", True, False),        # probe_rules reads consumption at the default
    ("cropDrawLevels", 1, 2),                # no effect until FlowWorks discloses a plant-use exit
    ("dormancyEnabled", True, False),        # probe_rules reads the age step at the default
    ("tidalLockNoRest", True, False),        # needs the Utinni roster (tidallyLockedWorld)
    ("sealedGrowersVanilla", True, False),   # OWED live row: a hydroponics basin
    ("waveStaggerEnabled", False, True),     # perf fallback (spec §11)
    ("naturalWaterEnabled", True, False),
    ("spillWaterEnabled", True, False),
    ("rainWaterEnabled", True, False),
    ("rainLingerHours", 3.0, 4.0),
    ("rainPuddlesEnabled", True, False),
    ("snowmeltEnabled", True, False),        # needs a biome in snowmeltBiomes (none listed since 2026-10-20: the Auroral Umbra rains propane)
    ("ashFreshEnabled", True, False),        # needs the Pyrelands ash field
    ("ashFlushDays", 3.0, 4.0),
]


def _make_flip(field, default, alt):
    def chain(t):
        with _comp(t, "%s_setting_round_trips" % field, toggle=field):
            try:
                _put(t, field, alt)
                _put(t, field, default)
            finally:
                if t.session is not None:
                    try:
                        _put(t, field, default)
                    except Exception as e:
                        print("[eg] RESTORE FAILED %s: %s" % (field, e), file=sys.stderr, flush=True)
    chain.__doc__ = "Write + read-back of %s (no live effect reachable here; see FLIPS)." % field
    return chain


for _f, _d, _a in FLIPS:
    suite.chain("flip_%s" % _f)(_make_flip(_f, _d, _a))


# --------------------------------------------------------------------------- probes (EXPLOSIVE_GROWTH_PROBE_TOOL_1)
# State reads through RM_ExplosiveGrowthProof (jawa/static_call, this mod's own assembly): each stages its own plant or
# pawn near the map centre. An "ERROR" answer (no plantable cell, no Muffalo) is a SITE fault: UNMEASURED.

def _probe(t, method):
    _suite_scope(t)     # the proofs stage vanilla plants (Plant_Corn, ...): outside the default scope
    r = t.bridge_call("jawa/static_call", type="RimMandrake.ExplosiveGrowth.RM_ExplosiveGrowthProof", method=method,
                      args="current")
    text = str((r or {}).get("result", "")) if isinstance(r, dict) else ""
    _note(t, method, text)
    if _live(t) and (not text or text.startswith("ERROR")):
        _unmeasured(t, "%s could not stage: %s" % (method, text[:160] or r))
    return dict(re.findall(r"(\w+(?:\.\d+)?)=([\w.\-/]+)", text)), text


@suite.chain("probe_jackpot_on")
def probe_jackpot_on(t):
    """Harvesting a swollen plant pays up to double at full charge: mean YieldNow at charge 1 vs uncharged."""
    with _comp(t, "harvest_jackpot_doubles_at_full_charge", toggle="harvestJackpotEnabled"):
        v, raw = _probe(t, "ProofJackpot")
        if _live(t):
            ratio = float(v.get("ratio", 0))
            if float(v.get("base", 0)) <= 0 or not 1.7 <= ratio <= 2.3:
                _fail("jackpot ratio %.2f, expected about 2 at full charge: %s" % (ratio, raw))


@suite.chain("probe_jackpot_cut_forfeits")
def probe_jackpot_cut_forfeits(t):
    """X4 (ruled S0-4, 2026-10-16): CUTTING a swollen wild plant forfeits the jackpot; harvesting keeps it.
    ProofJackpot forces the cut context (cutRatio about 1) and checks an unreserved plant reads as a harvest.
    Owed live, beyond this probe: a real pawn's CutPlant job on a charged plant drops the plain yield."""
    with _comp(t, "cut_forfeits_jackpot", toggle="harvestJackpotEnabled"):
        v, raw = _probe(t, "ProofJackpot")
        if _live(t):
            if "cutRatio" not in v:
                _unmeasured(t, "deployed DLL predates the X4 cut row (no cutRatio): %s" % raw[:160])
            elif not 0.85 <= float(v["cutRatio"]) <= 1.15 or v.get("unreservedIsHarvest") != "True":
                _fail("a cut still pays the jackpot (cutRatio %s, unreservedIsHarvest %s): %s"
                      % (v.get("cutRatio"), v.get("unreservedIsHarvest"), raw))


@suite.chain("probe_jackpot_off")
def probe_jackpot_off(t):
    with _comp(t, "jackpot_off_pays_plain", toggle="harvestJackpotEnabled"):
        with _arm(t, harvestJackpotEnabled=False):
            v, raw = _probe(t, "ProofJackpot")
        if _live(t) and not 0.85 <= float(v.get("ratio", 0)) <= 1.15:
            _fail("harvestJackpotEnabled=false but a charged plant still pays extra: %s" % raw)


@suite.chain("probe_gamble_on")
def probe_gamble_on(t):
    """Cutting a charging plant below the tremble defuses it; past the tremble the last swing is a 15-60% gamble."""
    with _comp(t, "cut_defuses_and_last_swing_is_a_gamble", toggle="lastSwingGambleEnabled"):
        v, raw = _probe(t, "ProofGamble")
        if _live(t):
            if v.get("cutBelowTrembleDefused") != "True" or v.get("plantCollected") != "True":
                _fail("a cut below the tremble did not defuse and collect: %s" % raw)
            c5, c7, c1 = (float(v.get(k, -1)) for k in ("chanceAt0.5", "chanceAt0.7", "chanceAt1"))
            if c5 != 0 or abs(c7 - 0.15) > 0.02 or abs(c1 - 0.6) > 0.02:
                _fail("gamble curve wrong (want 0 / 0.15 / 0.60): %s" % raw)


@suite.chain("probe_gamble_off")
def probe_gamble_off(t):
    with _comp(t, "gamble_off_never_fires", toggle="lastSwingGambleEnabled"):
        with _arm(t, lastSwingGambleEnabled=False):
            v, raw = _probe(t, "ProofGamble")
        if _live(t) and float(v.get("chanceAt1", -1)) != 0:
            _fail("lastSwingGambleEnabled=false but the top swing can still fire: %s" % raw)


@suite.chain("probe_rupture_on")
def probe_rupture_on(t):
    """Anyone in a rupture cloud without a vacuum seal can mutate: 200 pulses on a muffalo in the cloud."""
    with _comp(t, "rupture_cloud_mutates_the_unsealed"):
        v, raw = _probe(t, "ProofRupture")
        if _live(t):
            if int(v.get("pool", 0)) == 0:
                _unmeasured(t, "no rupture mutation hediff resolved on this list (the Contagion pool is empty): %s" % raw)
            if v.get("inZone") != "True" or int(v.get("mutations", 0)) < 1:
                _fail("a pawn in the cloud took no mutation in 200 pulses: %s" % raw)


@suite.chain("probe_rupture_off")
def probe_rupture_off(t):
    with _comp(t, "rupture_chance_zero_mutates_nobody"):
        with _arm(t, ruptureMutationChance=0.0):
            v, raw = _probe(t, "ProofRupture")
        if _live(t) and int(v.get("mutations", -1)) != 0:
            _fail("ruptureMutationChance=0 but the cloud still mutated: %s" % raw)


@suite.chain("probe_tell_ladder")
def probe_tell_ladder(t):
    """The tell ladder in order (Ground, Swell, Hue, Tremble, Creak, Silence), the swell growing toward
    maxOvergrowthScale and the hue going fully wrong at the top."""
    with _comp(t, "tell_ladder_stages_swell_and_hue"):
        v, raw = _probe(t, "ProofTell")
        if _live(t):
            want = ["Ground", "Swell", "Hue", "Tremble", "Creak", "Silence"]
            got = [v.get(k, "?/?/?").split("/")[0] for k in ("c0.10", "c0.20", "c0.50", "c0.75", "c0.90", "c0.97")]
            if got != want:
                _fail("tell stages %s, expected %s: %s" % (got, want, raw))
            top = v.get("c0.97", "?/0/0").split("/")
            if not (1.9 <= float(top[1]) <= 2.0 and float(top[2]) == 1.0):
                _fail("at charge 0.97 the plant should be ~1.96x and fully hued: %s" % raw)


@suite.chain("probe_tell_scale_off")
def probe_tell_scale_off(t):
    with _comp(t, "max_scale_one_never_swells"):
        with _arm(t, maxOvergrowthScale=1.0):
            v, raw = _probe(t, "ProofTell")
        if _live(t) and abs(float(v.get("c0.97", "?/0/0").split("/")[1]) - 1.0) > 0.001:
            _fail("maxOvergrowthScale=1 but the silent plant is still drawn swollen: %s" % raw)


# --------------------------------------------------------------------------- the ruled rules, read live (2026-10-16)

def _near(got, want, tol):
    try:
        return abs(float(got) - want) <= tol
    except (TypeError, ValueError):
        return False


@suite.chain("probe_rules")
def probe_rules(t):
    """RM_ExplosiveGrowthProof.ProofRules on a cleared, clear-weather site: the §2.5 table on real plants (r read from
    the engine, independent of light/time), water used up by a fruiting plant (OQ-8), setting A's 2-cell reach
    (OQ-17), the age step at x0.1 (WP2/OQ-16) and the dry-native Burst share (C3 1 in 3). OWED: first live run."""
    with _comp(t, "ruled_rate_table_on_live_plants"):
        _prep(t, 40)
        v, raw = _rules(t, fresh=True)
        _note(t, "rules", raw)
        if _live(t):
            if not raw or raw.startswith("ERROR"):
                _unmeasured(t, "ProofRules gave no read: %r" % raw[:200])
            biome = (t.bridge_call("jawa/map_info") or {}).get("mapBiome")
            if biome in STALLED_BIOMES:
                _unmeasured(t, "SITE: %s is a stalled biome (S0-7): every arm reads stuntedMultiplier by design; "
                               "probe_stalled measures it" % biome)
            if v.get("rain") == "1":
                _unmeasured(t, "SITE: it is raining on the map (every unroofed cell is wet): %s" % raw[:200])
            bad = []
            if v.get("dry", "NONE") == "NONE":
                _unmeasured(t, "SITE: no plantable dry native: %s" % raw[:300])
            if not _near(v.get("dryDry"), 0.1, 1e-3): bad.append("dry native on dry ground r=%s, want 0.1" % v.get("dryDry"))
            if v.get("drySpill") == "True" and not _near(v.get("dryWet"), 10.0, 1e-3): bad.append("dry native on a water spill r=%s, want 10" % v.get("dryWet"))
            if v.get("drySpill") == "True" and not _near(v.get("dryAfterUse"), 0.1, 1e-3): bad.append("after the plant drank the spill r=%s, want 0.1 (OQ-8)" % v.get("dryAfterUse"))
            # tree_burst_design_2026-10-17.md T2: a tree takes no x10 and no tree ratio; dry x0.1 kept
            if v.get("tree", "NONE") != "NONE":
                if not _near(v.get("treeDry"), 0.1, 1e-3): bad.append("dry-land tree on dry ground r=%s, want 0.1 (T2)" % v.get("treeDry"))
                if v.get("treeSpill") == "True" and not _near(v.get("treeWet"), 1.0, 1e-3):
                    bad.append("dry-land tree on a spill r=%s, want 1 (T2: no x10; the water's effect is the drink)" % v.get("treeWet"))
            if v.get("wetn", "NONE") != "NONE":
                if not (_near(v.get("wetnDry"), 4.0, 1e-3) and _near(v.get("wetnWet"), 4.0, 1e-3)):
                    bad.append("wet native r dry=%s wet=%s, want 4 both (C1)" % (v.get("wetnDry"), v.get("wetnWet")))
            if v.get("van", "NONE") != "NONE":
                if v.get("vanArch") != "Vanilla": bad.append("Plant_Rice archetype %s, want Vanilla" % v.get("vanArch"))
                if not _near(v.get("vanDry"), 0.1, 1e-3): bad.append("vanilla dry r=%s, want 0.1 (OQ-16)" % v.get("vanDry"))
                if v.get("vanSpills", "")[:1] == "1" and not _near(v.get("vanNear2"), 1.0, 1e-3): bad.append("vanilla with water 2 cells away r=%s, want 1 (OQ-17)" % v.get("vanNear2"))
                if v.get("vanSpills", "")[1:2] == "1" and not _near(v.get("vanFar3"), 0.1, 1e-3): bad.append("vanilla with water 3 cells away r=%s, want 0.1" % v.get("vanFar3"))
                if not _near(v.get("vanAgeStep"), 200, 1): bad.append("vanilla dry age step %s ticks, want 200 of 2000 (WP2)" % v.get("vanAgeStep"))
            if not _near(v.get("burstShare"), 0.3333, 0.04): bad.append("dry-native Burst share %s, want 1 in 3 (C3)" % v.get("burstShare"))
            if bad:
                _fail("; ".join(bad) + " | " + raw[:400])


# --------------------------------------------------------------------------- stalled biomes (S0-7, EXPLOSIVE_PLANT_GROWTH_1 A3)
# Live 2026-10-23 (16-mod, fresh RM_Cauldron map): ProofRules read r=0.4 for the dry, tree and wet-native arms, on a spill and
# after use - the stunted rate, no water boost: CORRECT (RM_ExplosiveGrowthKernel.MoistureFactor returns s.stunted first
# when stalled). RULED OUT: "a mod bug keeps the Cauldron dry" - the rate law is the ruled one. The "never cycles" half was
# unobserved; probe_stalled reads it: a forced charge on a mature plant of ours is dropped by one real ledger pass.

STALLED_BIOMES = ("RM_Cauldron",)   # terminatorBiomes: Cauldron/Defs/ExplosiveGrowth + the RUT roster


@suite.chain("probe_stalled")
def probe_stalled(t):
    """RM_ExplosiveGrowthProof.ProofStalled. On a stalled map: dry and wet natives read r = stuntedMultiplier, cycles=False,
    and a forced 0.5 charge is gone after one pass. On any other in-scope map the dry arm is the control (cycles=True,
    the charge survives), so the row measures on every map and can go red on both."""
    with _comp(t, "stalled_biome_never_cycles"):
        _prep(t, 40)
        _suite_scope(t)
        r = t.bridge_call("jawa/static_call", type="RimMandrake.ExplosiveGrowth.RM_ExplosiveGrowthProof", method="ProofStalled",
                          args="current")
        text = str((r or {}).get("result", "")) if isinstance(r, dict) else ""
        _note(t, "ProofStalled", text)
        if _live(t):
            if not text or text.startswith("ERROR") or "pass=MISSING" in text:
                _unmeasured(t, "ProofStalled gave no read (stale DLL?): %r" % text[:200])
            v = dict(re.findall(r"(\w+)=([\w.\-]+)", text))
            if v.get("on") != "True" or v.get("mayRun") != "True":
                _unmeasured(t, "SITE: the engine is off or this map is out of scope (on=%s mayRun=%s): a dropped charge "
                               "would prove nothing" % (v.get("on"), v.get("mayRun")))
            if v.get("dry", "NONE") == "NONE":
                _unmeasured(t, "SITE: no plantable dry native near the map centre: %s" % text[:300])
            if v.get("dryArmed") != "True":
                _unmeasured(t, "HARNESS: the forced charge did not take (DebugSetCharge): %s" % text[:300])
            stalled = v.get("stalled") == "True"
            if stalled != (v.get("biome") in STALLED_BIOMES):
                _fail("biome %s reads stalled=%s; the terminator roster says %s" % (v.get("biome"), v.get("stalled"),
                      v.get("biome") in STALLED_BIOMES))
            bad = []
            if stalled:
                stunted = 0.4
                for k in ("dry", "wetn"):
                    if v.get(k, "NONE") == "NONE":
                        continue
                    if v.get(k + "Cycles") != "False": bad.append("%s cycles=%s on a stalled map" % (k, v.get(k + "Cycles")))
                    if v.get(k + "ChargeAfterPass") != "none": bad.append("%s charge %s survived a pass on a stalled map" % (k, v.get(k + "ChargeAfterPass")))
                    if not _near(v.get(k + "R"), stunted, 1e-3): bad.append("%s r=%s, want stuntedMultiplier %s" % (k, v.get(k + "R"), stunted))
            else:
                if v.get("dryCycles") != "True": bad.append("control: dry native cycles=%s off a stalled map" % v.get("dryCycles"))
                if v.get("dryChargeAfterPass") in (None, "none"): bad.append("control: the dry native's charge was dropped off a stalled map")
            if bad:
                _fail("; ".join(bad) + " | " + text[:400])


# --------------------------------------------------------------------------- trees (TREE_BURST_BUILD_LITRES_BUY_YEARS)

def _tree_life(t, **arm):
    _prep(t, 40)
    _suite_scope(t)
    with _arm(t, **arm):
        r = t.bridge_call("jawa/static_call", type="RimMandrake.ExplosiveGrowth.RM_ExplosiveGrowthProof", method="ProofTreeLife",
                          args="current")
    text = str((r or {}).get("result", "")) if isinstance(r, dict) else ""
    _note(t, "ProofTreeLife", text)
    if _live(t) and (not text or text.startswith("ERROR")):
        _unmeasured(t, "ProofTreeLife gave no read: %r" % text[:200])
    v = dict(re.findall(r"(\w+)=([\w.\-/,:\[\]]+)", text))
    return v, text


@suite.chain("probe_tree_life")
def probe_tree_life(t):
    """tree_burst_design_2026-10-17.md, the T10 rows on real plants: a jungle tree survives maturity (never cycles; x4
    young, x1 grown) and bursts at its end of life (Q11); a dry-land tree reads x0.1 dry / x1 wet (T2), a 400 L spill buys
    400/40 = 10 days as growth (Q1/Q4), a drink past its lifespan bursts it with logs and seedlings (Q5/Q6, Q12, Q17); the
    same tree crossing its lifespan dry falls (vanilla Dying, no burst); an unlimited-life tree drinks as growth and never
    bursts (Q14). OWED: first live run."""
    with _comp(t, "trees_live_by_litres_and_burst_at_their_end"):
        v, raw = _tree_life(t)
        if _live(t):
            if v.get("rain") == "1":
                _unmeasured(t, "SITE: it is raining on the map (every unroofed cell is wet): %s" % raw[:200])
            if int(v.get("trees", "0") or 0) < 1:
                _fail("the live registry holds no trees (the size read went blind): %s" % raw[:300])
            bad, site = [], []
            if v.get("jungle", "NONE") == "NONE":
                site.append("no plantable jungle tree")
            else:
                if v.get("jungleCycles") != "False": bad.append("a grown jungle tree still cycles (Q11)")
                if not _near(v.get("jungleMatureR"), 1.0, 1e-3): bad.append("grown jungle tree r=%s, want 1 (Q11)" % v.get("jungleMatureR"))
                if not _near(v.get("jungleYoungR"), 4.0, 1e-3): bad.append("young jungle tree r=%s, want 4 (Q11)" % v.get("jungleYoungR"))
                if v.get("jungleEndBurst") != "True": bad.append("a jungle tree at its end of life did not burst (Q11)")
            if v.get("tree", "NONE") == "NONE":
                site.append("no plantable dry-land tree")
            else:
                if v.get("treeCycles") != "False": bad.append("a dry-land tree still cycles")
                if not _near(v.get("treeDryR"), 0.1, 1e-3): bad.append("dry-land tree dry r=%s, want 0.1" % v.get("treeDryR"))
                if v.get("treeSpill") == "True" and not _near(v.get("treeWetR"), 1.0, 1e-3): bad.append("dry-land tree wet r=%s, want 1 (T2)" % v.get("treeWetR"))
                try:
                    grows = float(v.get("treeGrowthRate", "0") or 0) > 0.0
                except ValueError:
                    grows = False
                if v.get("treeSpill") == "True" and grows:
                    if not _near(v.get("treeDrinkDays"), 10.0, 0.01): bad.append("a 400 L spill bought %s days, want 10 (Q1)" % v.get("treeDrinkDays"))
                    gd = float(v.get("treeGrowDays", "0") or 0)
                    if gd > 0 and not _near(v.get("treeYoungGain"), min(0.8, 10.0 / gd), 0.02):
                        bad.append("young tree grew %s from a spill, want ~%.3f (10 days of %s, from growth 0.2)" % (v.get("treeYoungGain"), min(0.8, 10.0 / gd), gd))
                    if v.get("treeSpillUsed") != "True": bad.append("the tree did not use up the spill it drank")
                    if v.get("treeWaterBurst") != "True": bad.append("a drink past the lifespan did not burst (Q5/Q6)")
                    burst = v.get("treeBurst", "")
                    # ProofTreeLife writes the burst as [logs:N,logDef:X,product:N,fruit:N,seedlings:N,waterDriven:B]
                    # a Contagion (Rupture-top) tree's burst IS its Rupture (Q15): "rupture:1", no logs by design
                    if "rupture:1" not in burst and (re.search(r"\blogs:0\b", burst) or "logs:" not in burst):
                        bad.append("the water-driven burst threw no logs (Q12): %s" % burst)
                    if re.search(r"\bseedlings:0\b", burst): site.append("no seedling found a free cell (2-4 expected, Q17)")
                elif v.get("treeSpill") == "True":
                    site.append("the dry-land tree cannot grow here now (GrowthRate 0: night or cold)")
                if v.get("natural", "") == "NONE":
                    site.append("no cell for the natural-death arm")
                elif v.get("naturalWetCell") == "True":
                    site.append("the natural-death cell is wet")
                else:
                    if v.get("naturalBurst") != "False": bad.append("a dry tree dying of plain old age burst (Q5/Q6: it should fall)")
                    if v.get("naturalDying") != "True": bad.append("a tree past its lifespan is not Dying (vanilla death)")
            if v.get("immortal", "NONE") == "NONE":
                site.append("no plantable unlimited-life tree (RM_Ollim / RM_KneelOllim)")
            else:
                if v.get("immortalBurst") != "False" or v.get("immortalAlive") != "True": bad.append("an unlimited-life tree burst (Q14)")
                if v.get("immortalSpill") == "True" and not float(v.get("immortalGain", "0") or 0) > 0.0:
                    bad.append("an unlimited-life tree gained no growth from a spill (Q14: a growth spike)")
            if bad:
                _fail("; ".join(bad) + " | " + raw[:500])
            if site:
                _unmeasured(t, "SITE: " + "; ".join(site) + " | " + raw[:300])


@suite.chain("probe_tree_burst_off")
def probe_tree_burst_off(t):
    """treeBurstEnabled=false: a drink past the lifespan no longer bursts, and a jungle tree at its end of life does not."""
    with _comp(t, "tree_burst_off_trees_die_of_age", toggle="treeBurstEnabled"):
        v, raw = _tree_life(t, treeBurstEnabled=False)
        if _live(t):
            if v.get("jungle", "NONE") != "NONE" and v.get("jungleEndBurst") == "True":
                _fail("treeBurstEnabled=false but a jungle tree burst at its end of life: %s" % raw[:300])
            if v.get("tree", "NONE") != "NONE" and v.get("treeWaterBurst") == "True":
                _fail("treeBurstEnabled=false but a water-driven death burst: %s" % raw[:300])


@suite.chain("settings_restored")
def settings_restored(t):
    """LAST: every field is back at its shipped default (a leaked arm would corrupt the next run). The suite's
    own scope arm (the test-only every-biome override) is undone here first, with a table rebuild."""
    with _comp(t, "all_settings_at_shipped_defaults"):
        cleared, clear_err = {}, None
        if t.session is not None:
            try:
                cleared, _raw = _test_scope_all(t, False)
            except Exception as e:      # still read every field back below, then FAIL on it
                clear_err = e
                t.upstream_failed = False
                t._why = None
        if _live(t):
            if clear_err is not None:
                _fail("clearing the test-only scope override failed: %s" % clear_err)
            if cleared.get("testScopeAll") != "False" or cleared.get("option") != "False":
                _fail("after clearing, the live table still reads testScopeAll=%r option=%r (want False/False)"
                      % (cleared.get("testScopeAll"), cleared.get("option")))
            bad = []
            for f, d in DEFAULTS:
                if not _same(_get(t, f), _sv(d)):
                    bad.append((f, _get(t, f), _sv(d)))
            if bad:
                _fail("settings left off their shipped default by an earlier arm: %s" % bad)


# --------------------------------------------------------------------------- defs_resolve (first-script contract chain 1)

def shipped_defs(full=False):
    """(defType, defName) for every top-level def the mod's own Defs/ XML ships (parsed, never listed by hand)."""
    out = []
    for dp, _, files in os.walk(os.path.join(HERE, "Defs")):
        for f in sorted(files):
            if f.endswith(".xml"):
                for e in ET.parse(os.path.join(dp, f)).getroot():
                    n = e.findtext("defName")
                    if n and not e.get("Abstract"):
                        out.append((e.tag if full else e.tag.split(".")[-1], n))
    return out


@suite.chain("defs_resolve")
def defs_resolve(t):
    """Every def the mod ships resolves in the running game; a control proves the probe can say absent.
    The roster def's DefType name is UNPROVEN against get_defs: a failed ask is UNMEASURED, not FAIL."""
    with _comp(t, "shipped_defs_resolve"):
        want = shipped_defs(full=True)   # get_defs wants the namespaced type (HARNESS fix 2026-10-16)
        sounds = ["%s/%s" % x for x in want if x[0] == "SoundDef"]
        others = ["%s/%s" % x for x in want if x[0] != "SoundDef"]
        r = t.bridge_call("jawa/get_defs", defs=";".join(sounds))
        if _live(t):
            if not isinstance(r, dict) or r.get("success") is not True:
                _unmeasured(t, "get_defs could not be asked: %s" % str(r)[:140])
            if r.get("notFound") or r.get("foundCount") != len(sounds):
                _fail("shipped SoundDefs did not resolve: notFound=%r foundCount=%r of %d" % (r.get("notFound"), r.get("foundCount"), len(sounds)))
        for d in others:
            r = t.bridge_call("jawa/get_defs", defs=d)
            if _live(t):
                if not isinstance(r, dict) or r.get("success") is not True:
                    _unmeasured(t, "get_defs %s could not be asked (DefType name unproven?): %s" % (d, str(r)[:140]))
                if r.get("notFound") or r.get("foundCount") != 1:
                    _fail("roster def did not load (a def with an unresolvable field is discarded silently): %s -> %r" % (d, r))
    with _comp(t, "control_absent_def_reads_absent"):
        r = t.bridge_call("jawa/get_defs", defs="SoundDef/RM_EG_NoSuchSoundForTheControl")
        if _live(t):
            if not isinstance(r, dict) or r.get("success") is not True:
                _unmeasured(t, "control ask failed: %s" % str(r)[:140])
            if r.get("foundCount") != 0 or not r.get("notFound"):
                _fail("the probe cannot say absent: control returned %r" % r)


# --------------------------------------------------------------------------- static (offline)

def static_checks():
    """Offline, no game. Returns failure strings; empty = pass."""
    bad = []
    src = open(os.path.join(HERE, "Source", "ExplosiveGrowthMod.cs"), encoding="utf-8").read()
    fields = re.findall(r"public static (?:bool|float|int) (\w+)\s*=(?!>)", src.split("class ExplosiveGrowthSettings")[1].split("ExposeData")[0]) \
        if "class ExplosiveGrowthSettings" in src else []
    if len(fields) < 1:
        bad.append("sanity probe: found no settings fields in ExplosiveGrowthMod.cs (regex broke)")
    for f in fields:
        if f not in DEFAULT_OF:
            bad.append("settings field %s is not in DEFAULTS (round-trip would skip it)" % f)
    for f in DEFAULT_OF:
        if f not in fields:
            bad.append("DEFAULTS names %s but the settings class has no such field" % f)
        if '"%s"' % f not in src:
            bad.append("settings field %s is not Scribed" % f)
    proj = open(os.path.join(HERE, "Source", "RM_ExplosiveGrowth.csproj"), encoding="utf-8").read() \
        if os.path.isfile(os.path.join(HERE, "Source", "RM_ExplosiveGrowth.csproj")) else ""
    if proj:
        for cs in re.findall(r'Compile Include="([^"]+)"', proj):
            if not os.path.isfile(os.path.join(HERE, "Source", cs.replace("\\", "/"))):
                bad.append("csproj lists missing file " + cs)
    defs = shipped_defs()
    snd = {n for k, n in defs if k == "SoundDef"}
    for s_ in SOUND_DEFS:
        if s_ not in snd:
            bad.append("SOUND_DEFS names %s but no shipped SoundDef" % s_)
    if not any(k.endswith("RosterDef") for k, _ in defs):
        bad.append("no roster def shipped")
    if not os.path.isfile(os.path.join(HERE, "Assemblies", "RimMandrake.ExplosiveGrowth.dll")) and not any(
            f.endswith(".dll") for f in os.listdir(os.path.join(HERE, "Assemblies"))):
        bad.append("no DLL in Assemblies")
    return bad


if __name__ == "__main__":
    problems = static_checks()
    print("STATIC: %s" % ("PASS (0 findings)" if not problems else "FAIL"))
    for p_ in problems:
        print("  - " + p_)
    sys.exit(1 if problems else 0)
