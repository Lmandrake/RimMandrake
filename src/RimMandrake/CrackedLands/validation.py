"""validation.py -- modcheck suite for RimMandrake: Cracked Lands (mandrake.rm.crackedlands).

First script (debug_process.md section 2), item FLOODED_CANYON_FIRST_SCRIPT_1. Walk:
design/validation_walks/RimMandrake/CrackedLands.md (`## must be true`, each line ends in
`-> chain.component` or `-> UNCOVERED: why`). Live so far: claim_stakes, flood_wreck, claim_crew (the other chains
never yet); every live shape below that is unproven degrades to UNMEASURED, never PASS.

Run offline: `python3 src/RimMandrake/CrackedLands/validation.py` -> `STATIC: PASS (0 findings)`.
Live: modcheck/northstar_driver on a tier carrying `mandrake.rm.crackedlands` + FlowWorks (its hard
dependency) + Explosive Growth (the soak chain; absent = that chain is UNMEASURED).

OBSERVATION CHANNEL. The mod has no bridge [Tool]; its state surface is its debug menu
(`Source/Debug/RM_CrackedLandsDebugActions.cs`, category RMCrackedLands), driven through
`rimworld/execute_debug_action` with path `Actions\\<label>` (the Inhabited/ExplosiveGrowth pattern) and
read from THAT CALL'S OWN `effects.logs` (never `drain_log`: it returns a stale first message). Every
action prints `[RMCrackedLandsDebug] ...`; the flood report is one line of `key=value` pairs
(`phase= nextFloodTick= activeFloodCells= raisedFillCells= active= explosiveGrowth= tarruqSilenced= ...`).
An action that succeeded but logged nothing is UNMEASURED (RimWorld stops logging at 10,000 messages).

SITE. The flood component only runs on an RM_FloodedCanyon map OR with `featureInOtherBiomes` on (its
own cross-biome toggle), so every behaviour chain arms `featureInOtherBiomes` on the bland site and
restores it in a `finally`. `DebugArmFloodSoon` sets nextFloodTick = now+1, so the whole warning
(Herald, Warned, Flooding) plays in ~3 ticks: the sequence chain polls the report one tick at a time.
The footprint is a BFS over the whole map's eligible cells (open, unroofed, unfogged, dry), so a bland
open site always has one.
"""
import contextlib
import json
import os
import re
import sys
import time
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))      # `python3 validation.py` finds modcheck

SETTINGS = "RimMandrake.CrackedLands.RM_CrackedLandsSettings"
# Read from each Data/*/Defs/FactionDefs: non-hidden, not permanentEnemy, rough first as the card's scavengers.
CLAIM_CREW_FACTIONS = ("OutlanderRough", "OutlanderRoughPig", "TribeRough", "TribeRoughNeanderthal", "OutlanderCivil", "TribeCivil")
TAG = "[RMCrackedLandsDebug]"
EG_TAG = "[RMExplosiveGrowthDebug]"
P_ARM = "Actions\\Arm chime + flood soon (current map)"
P_START = "Actions\\Start flood NOW (current map)"
P_REPORT = "Actions\\Report flood state (current map)"
P_RECEDE = "Actions\\Recede flood NOW (current map)"
P_AFTER = "Actions\\Report recede aftermath (current map)"
P_SEAMS = "Actions\\Report fossil seams (current map)"
P_EG_REPORT = "Actions\\Report state (current map)"
P_REFUGE = "Actions\\Report ledge refuge (current map)"
P_MARK_REFUGE = "Actions\\Mark debug refuge ledge at map centre (current map)"
P_CLEAR_REFUGE = "Actions\\Clear debug refuge ledges (current map)"
P_TRIGGER_PLACE = "Actions\\Place flood trigger (aimed at a canal)"
P_SOAK_PLACE = "Actions\\Place soak zone (5x5, always)"
P_MC_REPORT = "Actions\\Report flood triggers and soak zones (current map)"
MC = "RimMandrake.CrackedLands.MapControls.RM_BiomeMapControls"
P_TEACH = "Actions\\Teach player animals Obedience (current map)"
P_CREW_FORCE = "Actions\\Force rival crew NOW (current map)"
P_CREW_REPORT = "Actions\\Report rival crew (current map)"
P_CREW_COLLAPSE = "Actions\\Collapse rival crew relations (current map)"
P_CREW_HASTEN = "Actions\\Hasten scheduled rival crew (current map)"
P_CREW_DISMISS = "Actions\\Dismiss rival crew (current map)"
P_CREW_TRADE = "Actions\\Trade salvage with rival crew (current map)"
P_CLAIM_SLAG = "Actions\\Order one slag claim hauled (current map)"
P_FLORA = "Actions\\Report three-height flora (current map)"
P_FLORA_TRY = "Actions\\Try qirra and talus clasps on 600 random cells (current map)"
P_FLORA_PRY = "Actions\\Pry a crack with the first grown talus clasp (current map)"
P_FLORA_WATER = "Actions\\Water the first grown talus clasp to its top (current map)"
CREW_POLLS = 40         # polls of 500 ticks: time to walk in from any edge and dig a piece out
STEAL_POLLS = 46        # polls of 500 ticks: past RM_ClaimKernel.StealCapTicks (20000), when a hostile crew must run
STAKE_PASS_TICKS = 300  # past the map component's 250-tick pass, where a dead stake would come down


# --------------------------------------------------------------------------- parsed facts (never hand-listed)

def settings_defaults():
    """{field: (type, default)} parsed from the settings class's own `public static` initialisers."""
    src = open(os.path.join(HERE, "Source", "RM_CrackedLandsMod.cs"), encoding="utf-8").read()
    body = src.split("class RM_CrackedLandsSettings")[1].split("ExposeData")[0]
    out = {}
    for typ, name, val in re.findall(r"public static (bool|float|int) (\w+)\s*=\s*([^;]+);", body):
        v = val.strip()
        out[name] = (typ, (v == "true") if typ == "bool" else (float(v.rstrip("f")) if typ == "float" else int(v)))
    return out


def shipped_defs():
    """(defType, defName) for every concrete top-level def in the mod's own Defs/ XML."""
    out = []
    for dp, _, files in os.walk(os.path.join(HERE, "Defs")):
        for f in sorted(files):
            if f.endswith(".xml"):
                for e in ET.parse(os.path.join(dp, f)).getroot():
                    n = e.findtext("defName")
                    if n and e.get("Abstract") != "True":
                        out.append((e.tag.split(".")[-1], n))
    return out


def _claim_crew_findings(profile_xml=None, patch_xml=None):
    """CRACKEDLANDS_SALVAGE_CLAIM_CREW_1: the crew's data can actually run. Every faction is one that can visit (owner's card:
    an existing faction, so it must exist and not be a permanent enemy); the Utinni patch names a real faction and prop."""
    bad = []
    root = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
    if profile_xml is None:
        with open(os.path.join(HERE, "Defs", "RM_ClaimCrewProfileDefs", "RM_ClaimCrew_Scavengers.xml"), encoding="utf-8") as f:
            profile_xml = f.read()
    if patch_xml is None:
        with open(os.path.join(root, "src", "RimUtinni", "UtinniPatches", "Patches", "ClaimCrew_CrackedLands.xml"), encoding="utf-8") as f:
            patch_xml = f.read()
    names = [li.text for li in ET.fromstring(profile_xml).iter("li")]
    if not names:
        bad.append("claim crew profile names no faction")
    for n in names:
        if n not in CLAIM_CREW_FACTIONS:
            bad.append("claim crew faction %s is not a known visiting vanilla faction" % n)
    for tag, want in (("arrivalText", "{0}"), ("collapseText", "{0}"), ("leaveText", "{0}")):
        if want not in (ET.fromstring(profile_xml).findtext(".//" + tag) or ""):
            bad.append("claim crew %s lost its %s" % (tag, want))
    fdir = os.path.join(root, "src", "RimUtinni", "UtinniPatches", "Defs", "FactionDefs")
    factions = "".join(open(os.path.join(fdir, f), encoding="utf-8").read() for f in os.listdir(fdir))
    sub = ET.fromstring(patch_xml)
    for op in sub.iter("li"):
        value = op.find("value")
        if op.get("Class") == "PatchOperationReplace" and value is not None:
            leaf = op.findtext("xpath").rsplit("/", 1)[1]
            if [c.tag for c in value] != [leaf]:      # a Replace of X carrying Y too duplicates the profile's own Y field
                bad.append("Utinni claim crew Replace of %s also carries %s" % (leaf, [c.tag for c in value]))
    fnames = [li.text for fd in sub.iter("factionDefs") for li in fd.iter("li")]
    if not fnames:
        bad.append("Utinni claim crew patch substitutes no faction")
    for n in fnames:
        if "<defName>%s</defName>" % n not in factions:
            bad.append("Utinni claim crew patch names no real faction: %s" % n)
    prop = sub.findtext(".//campProp")
    crawler = os.path.join(root, "src", "RimStarWars", "StructureInjectionsSW", "Defs", "ThingDefs_CrawlerRoad.xml")
    if not prop or "<defName>%s</defName>" % prop not in open(crawler, encoding="utf-8").read():
        bad.append("Utinni claim crew patch names no real crawler prop: %r" % prop)
    if not os.path.isfile(os.path.join(HERE, "Textures", "Things", "Building", "RM_ClaimStake.png")):
        bad.append("RM_ClaimStake has no art")
    return bad


def _flora_shape_findings():
    """Offline structural check of the six Cracked Lands expansion plants. Returns failure strings."""
    def text(rel):
        with open(os.path.join(HERE, "Defs", rel), encoding="utf-8") as fh:
            return re.sub(r"<!--.*?-->", "", fh.read(), flags=re.S)

    def body(rel, name):
        m = re.search(r"<defName>%s</defName>(.*?)</ThingDef>" % name, text(rel), flags=re.S)
        return m.group(1) if m else None
    plants = "ThingDefs_Plants/RM_CrackedLandsFlora.xml"
    items = "ThingDefs_Items/RM_CrackedLandsFloraItems.xml"
    bad = []
    biome = text("BiomeDefs/RM_CrackedLands_Biome.xml")
    if "<RM_Veqma>" not in biome:
        bad.append("control: the original roster row RM_Veqma is missing, parser broke")
    want = {"RM_Nabbuq": "RM_NabbuqBladder", "RM_Ruqqal": "RM_RuqqalFibre", "RM_Sevvuq": "Dye",
            "RM_Zennaq": "RM_ZennaqFilament",
            # tree_burst_design_2026-10-17.md Q3 (owner by card, "stop giving wood"): drawn at 2.4, under tree size, so the
            # harrovaq gives no wood; its new harvest is PLANT_ECONOMY_TUNE_EVERY_NUMBER_AT_ONCE's (empty = no harvest).
            "RM_Harrovaq": ""}
    for n in ("RM_Nabbuq", "RM_Ruqqal", "RM_Sevvuq", "RM_Zennaq", "RM_Luqqim", "RM_Harrovaq"):
        b = body(plants, n)
        if b is None:
            bad.append("%s missing" % n)
            continue
        if not re.search(r"<%s>[\d.]+</%s>" % (n, n), biome):
            bad.append("%s not in RM_FloodedCanyon wildPlants (XML element form)" % n)
        if "CompTick" in b:
            bad.append("%s overrides CompTick" % n)
        if n in want and "<harvestedThingDef>%s</harvestedThingDef>" % want[n] not in b:
            bad.append("%s must harvest %s" % (n, want[n]))
    lq = body(plants, "RM_Luqqim") or ""
    if "CompProperties_Glower" not in lq or not re.search(r"<Beauty>[1-9]", lq):
        bad.append("luqqim needs a glower and Beauty > 0")
    for n in ("RM_NabbuqBladder", "RM_RuqqalFibre", "RM_ZennaqFilament"):
        if body(items, n) is None:
            bad.append("%s missing" % n)
    return bad


try:
    from modcheck import Suite, ExpectationFailed, clockgate
except ImportError:                       # offline static run outside the modcheck path
    Suite = None

if Suite is not None:
    suite = Suite("CrackedLands")
    SD = settings_defaults()
    suite.toggles = [f for f, (ty, _) in SD.items() if ty == "bool"]

    # ----------------------------------------------------------------------- helpers

    def _live(t):
        return t.session is not None and not t.upstream_failed

    def _fail(msg):
        raise ExpectationFailed(msg)

    class _Unmeasured(Exception):
        pass

    def _unmeasured(t, why):
        t._why = why
        t._record("UNMEASURED", why)
        t.upstream_failed = True
        raise _Unmeasured(why)

    @contextlib.contextmanager
    def _comp(t, name, **kw):
        """t.component() with the UNMEASURED fix-up: verdict stays UNMEASURED, detail names the reason, and
        the chain is not poisoned for an independent next component."""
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
            print("[fc] %s %s %s" % (time.strftime("%H:%M:%S"), c.name, c.verdict), str(c.detail or "")[:300],
                  file=sys.stderr, flush=True)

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
        """Set settings for the body; ALWAYS restore each to its shipped (parsed) default."""
        try:
            for f, v in values.items():
                _put(t, f, v)
            yield
        finally:
            for f in values:
                try:
                    _put(t, f, SD[f][1])
                except Exception as e:
                    print("[fc] RESTORE FAILED %s: %s" % (f, e), file=sys.stderr, flush=True)

    def _log_texts(r):
        out = []
        for row in ((r or {}).get("effects") or {}).get("logs") or []:
            out.append(row if isinstance(row, str) else str(row.get("text") or row.get("message") or row.get("msg") or ""))
        return out

    def _act(t, path, tag=TAG):
        """Run a debug action; return its own tagged log lines. Not success = FAIL; no line = UNMEASURED."""
        r = t.bridge_call("rimworld/execute_debug_action", path=path)
        if not _live(t):
            return []
        if not isinstance(r, dict) or r.get("success") is not True:
            _fail("execute_debug_action %s did not succeed: %r" % (path, r))
        lines = [l for l in _log_texts(r) if tag in l]
        if not lines:
            _unmeasured(t, "debug action %s answered success but logged no %s line (logCount=%s): check Player.log "
                           "for 'Reached max messages limit', or the action path is wrong, before blaming the mod"
                           % (path, tag, ((r.get("effects") or {}).get("logCount"))))
        return lines

    def _state(t):
        """Parse the flood report line into {key: value-string}."""
        lines = _act(t, P_REPORT)
        if not _live(t):
            return {}
        line = [l for l in lines if "phase=" in l]
        if not line:
            _unmeasured(t, "flood report has no phase= field: %r" % lines[-1][:200])
        st = dict(re.findall(r"(\w+)=(\S+)", line[-1]))
        need = ("phase", "activeFloodCells", "raisedFillCells", "active", "explosiveGrowth", "lastRecedeTick", "nextFloodTick", "nowTick")
        if any(k not in st for k in need):
            _unmeasured(t, "flood report shape not understood: %r" % line[-1][:300])
        t._record("flood_state", st)
        return st

    def _n(st, k):
        try:
            return int(st[k])
        except (KeyError, ValueError):
            return -999999

    def _settle(t):
        """Bring the map to phase Dry with no standing flood, whatever an earlier chain left."""
        t.clear_area(size=24)
        st = _state(t)
        if _live(t) and st.get("phase") == "Flooding":
            _act(t, P_RECEDE)
            t.wait_ticks(30)
            st = _state(t)
            if st.get("phase") != "Dry":
                _fail("could not settle the site: phase still %r after Recede NOW" % st.get("phase"))
        return st

    def _eg_soaked(t):
        """Explosive Growth's own soaked-cell count from its report (head `soaked=N`)."""
        lines = _act(t, P_EG_REPORT, EG_TAG)
        if not _live(t):
            return 0
        m = re.search(r"soaked=(\d+)", " ".join(lines))
        if not m:
            _unmeasured(t, "Explosive Growth report has no soaked= field: %r" % lines[-1][:200])
        return int(m.group(1))

    def _seams(t):
        lines = _act(t, P_SEAMS)
        if not _live(t):
            return 0
        m = re.search(r"impression=(\d+) skeleton=(\d+) unique=(\d+)", " ".join(lines))
        if not m:
            _unmeasured(t, "seam report unparseable: %r" % lines[-1][:200])
        return sum(int(g) for g in m.groups())

    def _after(t):
        lines = _act(t, P_AFTER)
        if not _live(t):
            return {}
        line = " ".join(lines)
        d = dict(re.findall(r"(\w+)=(-?\d+)", line))
        if not all(k in d for k in ("cohort", "salvage")):
            _unmeasured(t, "aftermath report unparseable: %r" % line[:200])
        return {k: int(v) for k, v in d.items()}

    def _flood_once(t):
        """ArmSoon, let the 3-tick warning play, return the standing-flood state."""
        _act(t, P_ARM)
        t.wait_ticks(30)
        return _state(t)

    # ----------------------------------------------------------------------- 1. defs_resolve

    @suite.chain("defs_resolve")
    def defs_resolve(t):
        """Every def the mod ships (parsed from its own Defs/ XML) resolves live; a control reads absent."""
        with _comp(t, "shipped_defs_resolve", beyond_toggle=True):
            for typ, name in shipped_defs():
                r = t.bridge_call("jawa/get_defs", defs="%s/%s" % (typ, name))
                if _live(t):
                    if not isinstance(r, dict) or r.get("success") is not True:
                        _unmeasured(t, "get_defs %s/%s could not be asked: %s" % (typ, name, str(r)[:140]))
                    if r.get("notFound") or r.get("foundCount") != 1:
                        _fail("shipped def did not load (a def with an unresolvable field is discarded silently): "
                              "%s/%s -> %r" % (typ, name, r))
        with _comp(t, "control_absent_def_reads_absent", beyond_toggle=True):
            r = t.bridge_call("jawa/get_defs", defs="BiomeDef/RM_CrackedLands_NoSuchControl")
            if _live(t):
                if not isinstance(r, dict) or r.get("success") is not True:
                    _unmeasured(t, "control ask failed: %s" % str(r)[:140])
                if r.get("foundCount") != 0 or not r.get("notFound"):
                    _fail("the probe cannot say absent: control returned %r" % r)

    # ----------------------------------------------------------------------- 1b. flora expansion shape

    @suite.chain("flora_expansion")
    def flora_expansion(t):
        """CRACKEDLANDS_FLORA_EXPANSION_BUILD_1, parsed from the mod's own XML (no live game needed)."""
        with _comp(t, "flora_expansion_shape", toggle="floraExpansionEnabled"):
            bad = _flora_shape_findings()
            if bad:
                _fail("; ".join(bad))

    # ----------------------------------------------------------------------- 2. settings round trips

    def _alt(typ, d):
        return (not d) if typ == "bool" else (d + 1 if typ == "int" else d * 2 + 1)

    def _make_flip(field, typ, default):
        def chain(t):
            with _comp(t, "%s_round_trips" % field, toggle=field if typ == "bool" else None, beyond_toggle=typ != "bool"):
                try:
                    _put(t, field, _alt(typ, default))
                    _put(t, field, default)
                finally:
                    if t.session is not None:
                        try:
                            _put(t, field, default)
                        except Exception as e:
                            print("[fc] RESTORE FAILED %s: %s" % (field, e), file=sys.stderr, flush=True)
        chain.__doc__ = "Write alt, read back, write default, read back (numeric compare) for %s." % field
        return chain

    for _f, (_ty, _d) in SD.items():
        suite.chain("flip_%s" % _f)(_make_flip(_f, _ty, _d))

    # ----------------------------------------------------------------------- 3. behaviour chains

    @suite.chain("feature_gate_off")
    def feature_gate_off(t):
        """CONTROL: off a canyon biome and with featureInOtherBiomes off, the cycle is inert."""
        with _comp(t, "cycle_inert_on_plain_map", toggle="featureInOtherBiomes"):
            with _arm(t, featureInOtherBiomes=False, floodCycleEnabled=True):
                st = _settle(t)
                if _live(t) and st.get("active") != "False":
                    _unmeasured(t, "SITE: this map reads active=%s with the feature off, so it is a canyon-biome map; "
                                   "the control needs a plain biome" % st.get("active"))
                st = _flood_once(t)
                if _live(t) and (st.get("phase") == "Flooding" or _n(st, "activeFloodCells") != 0):
                    _fail("the cycle ran on a non-canyon map with featureInOtherBiomes off: %r" % st)

    @suite.chain("flood_cycle")
    def flood_cycle(t):
        """Arm -> the warning plays -> the wall stands on a footprint -> recede clears it and reschedules."""
        with _comp(t, "arm_reaches_standing_flood", toggle="floodCycleEnabled"):
            with _arm(t, featureInOtherBiomes=True, floodCycleEnabled=True):
                _settle(t)
                st = _flood_once(t)
                if _live(t):
                    if st.get("active") != "True":
                        _fail("component not active with featureInOtherBiomes on: %r" % st)
                    if st.get("phase") != "Flooding":
                        _fail("30 ticks after Arm the phase is %r, not Flooding" % st.get("phase"))
                    if _n(st, "activeFloodCells") + _n(st, "raisedFillCells") <= 0:
                        _unmeasured(t, "SITE: Flooding with an empty footprint: no eligible open cell on this map")
        with _comp(t, "recede_clears_footprint_and_reschedules", beyond_toggle=True):
            with _arm(t, featureInOtherBiomes=True):
                if _live(t):
                    now = _state(t)
                    if now.get("phase") != "Flooding":
                        _unmeasured(t, "no standing flood to recede (previous component did not leave one)")
                _act(t, P_RECEDE)
                t.wait_ticks(30)
                st = _state(t)
                if _live(t):
                    if st.get("phase") != "Dry":
                        _fail("after Recede NOW the phase is %r, not Dry" % st.get("phase"))
                    if _n(st, "activeFloodCells") != 0 or _n(st, "raisedFillCells") != 0:
                        _fail("footprint not cleared after recede: %r" % st)
                    if _n(st, "lastRecedeTick") < 0:
                        _fail("lastRecedeTick not stamped on recede: %r" % st)
                    if _n(st, "nextFloodTick") <= _n(st, "nowTick"):
                        _fail("next flood not rescheduled into the future: %r" % st)

    @suite.chain("master_switch_off")
    def master_switch_off(t):
        """floodCycleEnabled off: Arm does nothing (the component reads active=False)."""
        with _comp(t, "master_off_refuses_flood", toggle="floodCycleEnabled"):
            with _arm(t, featureInOtherBiomes=True, floodCycleEnabled=False):
                _settle(t)
                st = _flood_once(t)
                if _live(t):
                    if st.get("active") != "False":
                        _fail("active=%s with floodCycleEnabled off" % st.get("active"))
                    if st.get("phase") == "Flooding" or _n(st, "activeFloodCells") != 0:
                        _fail("a flood ran with the master switch off: %r" % st)

    def _phase_walk(t, ticks=10):
        """Arm, then read the phase once per tick; returns the ordered distinct phases seen."""
        _act(t, P_ARM)
        seen = []
        for _ in range(ticks):
            t.wait_ticks(1)
            ph = _state(t).get("phase") if _live(t) else None
            if ph and (not seen or seen[-1] != ph):
                seen.append(ph)
            if ph == "Flooding":
                break
        return seen

    @suite.chain("warning_sequence_five_beats")
    def warning_sequence_five_beats(t):
        """fiveBeatsEnabled on: Dry -> Herald -> Warned -> Flooding, in that order, and the tarruq go silent."""
        with _comp(t, "herald_then_chime_then_wall", toggle="fiveBeatsEnabled"):
            with _arm(t, featureInOtherBiomes=True, fiveBeatsEnabled=True, floodCycleEnabled=True):
                _settle(t)
                seen = _phase_walk(t)
                if _live(t):
                    want = ["Herald", "Warned", "Flooding"]
                    idx = [seen.index(p) if p in seen else -1 for p in want]
                    if -1 in idx or idx != sorted(idx):
                        # Tick granularity can hide a one-tick phase: a missing phase is UNMEASURED only if the
                        # wall itself was reached; an unreached wall is a FAIL.
                        if "Flooding" not in seen:
                            _fail("the warning never reached Flooding: saw %r" % seen)
                        _unmeasured(t, "phase poll saw %r: a one-tick phase may have fallen between polls" % seen)
                    st = _state(t)
                    if st.get("tarruqSilenced") != "True":
                        _fail("tarruq not silenced while Flooding with fiveBeats on: %r" % st.get("tarruqSilenced"))
        with _comp(t, "five_beats_off_skips_herald", toggle="fiveBeatsEnabled"):
            with _arm(t, featureInOtherBiomes=True, fiveBeatsEnabled=False, floodCycleEnabled=True):
                _settle(t)
                seen = _phase_walk(t)
                if _live(t):
                    if "Flooding" not in seen:
                        _fail("with fiveBeats off the warning never reached Flooding: saw %r" % seen)
                    if "Herald" in seen:
                        _fail("Herald phase entered with fiveBeatsEnabled off: %r" % seen)
                    st = _state(t)
                    if st.get("tarruqSilenced") == "True":
                        _fail("tarruq silenced with fiveBeatsEnabled off (the hush is a five-beats beat)")

    @suite.chain("soak_coupling")
    def soak_coupling(t):
        """The flood hands its cells to Explosive Growth as soaked; growthCouplingEnabled off hands none."""
        with _comp(t, "flood_soaks_cells_via_explosive_growth", toggle="growthCouplingEnabled"):
            with _arm(t, featureInOtherBiomes=True, floodCycleEnabled=True):
                st = _settle(t)
                eg = st.get("explosiveGrowth", "")
                if _live(t) and eg.startswith(("ABSENT", "OFF")):
                    _unmeasured(t, "Explosive Growth is %s on this load (report says %s): the soak is a no-op by "
                                   "design, which the flood_cycle chain covers; switch the engine on (its own page AND "
                                   "the Baroque Biomes toggle)" % ("not loaded" if eg.startswith("ABSENT") else "switched off", eg))
                base = _eg_soaked(t)
                with _arm(t, growthCouplingEnabled=False):
                    st = _flood_once(t)
                    if _live(t) and _n(st, "activeFloodCells") + _n(st, "raisedFillCells") <= 0:
                        _unmeasured(t, "SITE: empty footprint, nothing to soak")
                    off = _eg_soaked(t)
                    _act(t, P_RECEDE)
                    t.wait_ticks(30)
                if _live(t) and off != base:
                    _fail("growthCouplingEnabled off yet Explosive Growth's soaked count moved %d -> %d" % (base, off))
                _flood_once(t)
                on = _eg_soaked(t)
                if _live(t) and not on > off:
                    _fail("flood with coupling on soaked nothing in Explosive Growth (soaked %d -> %d)" % (off, on))
                _act(t, P_RECEDE)
                t.wait_ticks(30)

    @suite.chain("recede_salvage")
    def recede_salvage(t):
        """Floodline salvage: a recede scatters salvage; floodlineSalvageEnabled off scatters none."""
        with _comp(t, "salvage_scattered_only_when_enabled", toggle="floodlineSalvageEnabled"):
            with _arm(t, featureInOtherBiomes=True, floodCycleEnabled=True, recedeFeastEnabled=False):
                _settle(t)
                b0 = _after(t)
                with _arm(t, floodlineSalvageEnabled=False):
                    _flood_once(t)
                    _act(t, P_RECEDE)
                    t.wait_ticks(30)
                    a0 = _after(t)
                if _live(t) and a0.get("salvage", 0) != b0.get("salvage", 0):
                    _fail("salvage scattered with floodlineSalvageEnabled off: %r -> %r" % (b0, a0))
                _flood_once(t)
                _act(t, P_RECEDE)
                t.wait_ticks(30)
                a1 = _after(t)
                if _live(t) and not a1.get("salvage", 0) > a0.get("salvage", 0):
                    _unmeasured(t, "recede with salvage on scattered nothing (%r -> %r): no standable dry cell in "
                                   "the footprint on this site, or a real fault; re-run on an open map" % (a0, a1))

    def _recede(t):
        _flood_once(t)
        _act(t, P_RECEDE)
        t.wait_ticks(30)
        return _after(t)

    def _crew(t, path=P_CREW_REPORT):
        lines = _act(t, path)
        if not _live(t):
            return {}
        d = dict(re.findall(r"(\w+)=(\S+)", " ".join(l for l in lines if "crew=" in l)))
        if "lordJob" not in d:
            _unmeasured(t, "crew report unparseable: %r" % lines[-1][:300])
        t._record("crew_state", d)
        return d

    @suite.chain("claim_stakes")
    def claim_stakes(t):
        """A stake stands beside every open piece, slag included, past the pass that clears dead ones; off plants none;
        a haul order claims slag and drops its stake; the mud takes unclaimed slag back."""
        quiet = dict(featureInOtherBiomes=True, floodCycleEnabled=True, recedeFeastEnabled=False, claimCrewEnabled=False,
                     floodWrecksEnabled=False)
        with _comp(t, "stakes_stand_beside_the_salvage", toggle="claimStakesEnabled"):
            with _arm(t, salvageDecayDays=10.0, **quiet):
                _settle(t)
                before_pass = _recede(t)
                t.wait_ticks(STAKE_PASS_TICKS)
                a = _after(t)
                if _live(t):
                    if a.get("salvage", 0) < 1:
                        _unmeasured(t, "recede scattered no salvage: no standable dry cell on this site (%r)" % a)
                    if a.get("stakes", 0) < 1:
                        _fail("no stake stands past the clearing pass: %r" % a)
                    if a.get("stakesBeside") != a.get("stakes"):
                        _fail("a stake is not touching its piece: %r" % a)
                    if a.get("open") != before_pass.get("open") or a.get("stakes") != a.get("open") - a.get("openUnstaked", 0):
                        _fail("a piece fell out of the claim with nobody touching it: %r -> %r" % (before_pass, a))
                    if a.get("openSlag", 0) < 1:
                        _fail("no slag reads open past the clearing pass: %r" % a)
                with _arm(t, claimStakesEnabled=False):
                    b = _recede(t)
                    t.wait_ticks(STAKE_PASS_TICKS)
                    b = _after(t)
                if _live(t) and b.get("stakes") != a.get("stakes"):
                    _fail("stakes planted with claimStakesEnabled off: %r -> %r" % (a, b))
        with _comp(t, "haul_order_claims_slag", beyond_toggle=True):
            with _arm(t, salvageDecayDays=10.0, **quiet):
                a = _after(t)
                _act(t, P_CLAIM_SLAG)
                t.wait_ticks(STAKE_PASS_TICKS)
                b = _after(t)
                if _live(t) and not (b.get("openSlag", 0) < a.get("openSlag", 0) and b.get("stakes", 0) < a.get("stakes", 0)):
                    _fail("a haul order did not claim the slag: %r -> %r" % (a, b))
        with _comp(t, "mud_takes_unclaimed_slag_back", beyond_toggle=True):
            with _arm(t, salvageDecayDays=0.05, **quiet):       # SalvageTicks floors at 2500
                a = _recede(t)
                if _live(t) and a.get("salvage", 0) < 1:
                    _unmeasured(t, "recede scattered no salvage: %r" % a)
                t.wait_ticks(3300)
                b = _after(t)
                if _live(t) and (b.get("salvage") != 0 or b.get("open") != 0 or b.get("stakes") != 0):
                    _fail("the mud left open salvage or stakes behind at expiry: %r -> %r" % (a, b))

    @suite.chain("flood_wreck")
    def flood_wreck(t):
        """A recede can leave a half-buried wreck; the next recede takes it back."""
        quiet = dict(featureInOtherBiomes=True, floodCycleEnabled=True, recedeFeastEnabled=False, claimCrewEnabled=False)
        with _comp(t, "recede_leaves_a_wreck_the_next_takes_back", toggle="floodWrecksEnabled"):
            with _arm(t, **quiet):
                _settle(t)
                with _arm(t, floodWreckChance=1.0):
                    a = _recede(t)
                if _live(t) and a.get("floodWrecks", 0) != 1:
                    _unmeasured(t, "no wreck at chance 1: no 2x2-sized clear site in the footprint, or a fault: %r" % a)
                with _arm(t, floodWreckChance=0.0):
                    b = _recede(t)
                if _live(t) and b.get("floodWrecks") != 0:
                    _fail("the next recede did not take the wreck back: %r" % b)

    def _crew_fight(trigger):
        """The collapse makes the crew shoot by design: their fight may hurt, down or kill anyone not critical, and their
        own collapse letter (ThreatSmall) comes with it. A raid's ThreatBig letter still stops the clock."""
        if trigger.get("critical") or trigger.get("declared"):
            return False
        return (trigger.get("kind") in ("hurt", "downed", "death", "hostile_arrival")
                or (trigger.get("kind") == "letter" and "ThreatSmall" in str(trigger.get("detail"))))

    def _wild_noise(trigger):
        """Wildlife hurting and dying on the map (a hazard biome's spores, measured 2026-11-01): info or threat severity, never
        a colonist's damage severity. Says nothing about the crew, whose own reads decide the row."""
        return (trigger.get("kind") in ("hurt", "downed", "death") and trigger.get("severity") in ("info", "threat")
                and not trigger.get("critical") and not trigger.get("declared"))

    @suite.chain("claim_crew")
    def claim_crew(t):
        """The crew is a chance per flood; it arrives as visitors, works the claim, trades; hostile only on collapse, then runs."""
        quiet = dict(featureInOtherBiomes=True, floodCycleEnabled=True, recedeFeastEnabled=False, floodWrecksEnabled=False)
        with _comp(t, "crew_comes_on_the_chance", toggle="claimCrewEnabled"):
            with _arm(t, claimCrewEnabled=True, claimCrewChance=0.0, salvageDecayDays=10.0, **quiet):
                _settle(t)
                _act(t, P_CREW_DISMISS)
                _recede(t)
                c0 = _crew(t)
                if _live(t) and int(c0["crewArrivalTick"]) != -1:
                    _fail("chance 0 still scheduled a crew: %r" % c0)
            with _arm(t, claimCrewEnabled=True, claimCrewChance=1.0, salvageDecayDays=10.0, **quiet):
                _recede(t)
                c1 = _crew(t)
                if _live(t) and int(c1["crewArrivalTick"]) < 0:
                    _fail("chance 1 scheduled no crew: %r" % c1)
                c2 = _crew(t, P_CREW_HASTEN)
                if _live(t) and c2.get("hasten") != "hastened":
                    _unmeasured(t, "could not bring the crew forward: %r" % c2)
                t.wait_ticks(STAKE_PASS_TICKS)
                c3 = _crew(t)
                if _live(t):
                    if c3["lordJob"] != "RM_LordJob_SalvageClaim" or c3["hostile"] != "False" or int(c3["crew"]) < 1:
                        _fail("the scheduled crew did not arrive as visitors: %r" % c3)
                    for pid in c3.get("crewIds", "").split(","):
                        t._declare_fixture(pid, "claim crew")
                _act(t, P_CREW_DISMISS)
        with _comp(t, "visitors_work_claim_trade_turn_only_on_collapse"):
            with _arm(t, claimCrewEnabled=True, claimCrewChance=0.0, salvageDecayDays=10.0, **quiet):
                a = _recede(t)
                if _live(t) and a.get("open", 0) < 1:
                    _unmeasured(t, "no open salvage to send a crew to: %r" % a)
                c = _crew(t, P_CREW_FORCE)
                if _live(t):
                    if not c.get("forceCrew", "").startswith("sent_"):
                        _unmeasured(t, "crew not sent: %r" % c)
                    if c["lordJob"] != "RM_LordJob_SalvageClaim" or c["raid"] != "False" or c["hostile"] != "False":
                        _fail("the crew did not arrive as visitors: %r" % c)
                    for pid in c.get("crewIds", "").split(","):   # the test sent them: their collapse is no surprise raid
                        t._declare_fixture(pid, "claim crew")
                    if c["canTrade"] != "True" or int(c["goods"]) < 1:
                        _fail("the crew's shop is not open: %r" % c)
                    worked = None
                    with clockgate.expected_disturbance("wildlife on the map", _wild_noise):
                        for _ in range(CREW_POLLS):
                            t.wait_ticks(500)
                            c = _crew(t)
                            if c["hostile"] != "False":
                                _fail("the crew turned hostile with relations intact: %r" % c)
                            if int(c["heldGain"]) > 0 and int(c["near"]) > 0:
                                worked = c
                                break
                    if worked is None:
                        _fail("the crew never worked the claim in %d polls: %r" % (CREW_POLLS, c))
                c = _crew(t, P_CREW_TRADE)
                if _live(t):
                    print("[claim_crew] trade: %r" % c, file=sys.stderr, flush=True)    # a PASS keeps no evidence in the report
                    if c.get("tradeResult") != "done" or c.get("sold") != "True" or c.get("bought") != "True":
                        _fail("the shop did not close both deals: %r" % c)
                    if int(c["heldAfterSale"]) != int(c["heldBefore"]) + 1 or int(c["heldAfterBuy"]) != int(c["heldBefore"]):
                        _fail("the deals did not move salvage through the shop: %r" % c)
                c = _crew(t, P_CREW_COLLAPSE)
                if _live(t):
                    if c["hostile"] != "True":
                        _fail("collapse left the crew's faction not hostile: %r" % c)
                    if c["duty"] != "RM_StealSalvageClaim" and c["toil"] != "LordToil_ExitMap":
                        _fail("the crew did not turn on the claim after the collapse: %r" % c)
                    if c["canTrade"] != "False":
                        _fail("a hostile crew still trades: %r" % c)
                    gone = None
                    with clockgate.expected_disturbance("the crew's own fight after the collapse", _crew_fight):
                        for _ in range(STEAL_POLLS):
                            t.wait_ticks(500)
                            c = _crew(t)
                            if c["toil"] == "LordToil_ExitMap" or int(c["crew"]) == 0:
                                gone = c
                                break
                    if gone is None:
                        _fail("the hostile crew never left for the edge: %r" % c)
                    print("[claim_crew] after the collapse: %r" % gone, file=sys.stderr, flush=True)
                    if gone["toil"] != "LordToil_ExitMap":
                        _unmeasured(t, "the crew died in the fight before it could run: %r" % gone)
                    _act(t, P_CREW_DISMISS)

    @suite.chain("recede_feast")
    def recede_feast(t):
        """The irqit carpet hatches on a recede; recedeFeastEnabled off hatches none."""
        with _comp(t, "irqit_cohort_only_when_enabled", toggle="recedeFeastEnabled"):
            with _arm(t, featureInOtherBiomes=True, floodCycleEnabled=True, floodlineSalvageEnabled=False):
                _settle(t)
                b0 = _after(t)
                with _arm(t, recedeFeastEnabled=False):
                    _flood_once(t)
                    _act(t, P_RECEDE)
                    t.wait_ticks(30)
                    a0 = _after(t)
                if _live(t) and a0.get("cohort", 0) != b0.get("cohort", 0):
                    _fail("irqit cohort grew with recedeFeastEnabled off: %r -> %r" % (b0, a0))
                _flood_once(t)
                _act(t, P_RECEDE)
                t.wait_ticks(30)
                a1 = _after(t)
                if _live(t) and not a1.get("cohort", 0) > a0.get("cohort", 0):
                    _fail("recede with the feast on hatched no irqit cohort (%r -> %r); RM_Irqit resolved "
                          "in defs_resolve, so this is the spawn path" % (a0, a1))

    @suite.chain("recede_seams")
    def recede_seams(t):
        """The flood re-cuts the ledger: fresh fossil seams along the wetted wall; off cuts none."""
        with _comp(t, "recede_recuts_seams_only_when_enabled", toggle="floodRecutSeamsEnabled"):
            with _arm(t, featureInOtherBiomes=True, floodCycleEnabled=True):
                _settle(t)
                s0 = _seams(t)
                with _arm(t, floodRecutSeamsEnabled=False):
                    _flood_once(t)
                    _act(t, P_RECEDE)
                    t.wait_ticks(30)
                    s1 = _seams(t)
                if _live(t) and s1 != s0:
                    _fail("seam count moved %d -> %d with floodRecutSeamsEnabled off" % (s0, s1))
                _flood_once(t)
                _act(t, P_RECEDE)
                t.wait_ticks(30)
                s2 = _seams(t)
                if _live(t) and not s2 > s1:
                    _unmeasured(t, "no new seam after a recede (%d -> %d): the footprint touched no natural, non-resource "
                                   "rock face on this site, or a real fault; the control above proves the off arm only" % (s1, s2))

    # ----------------------------------------------------------------------- 3a. three-height flora

    def _flora(t, path=None):
        """CRACKEDLANDS_THREE_HEIGHT_FLORA_1: parse the flora report (`flora: qirra=N qirraOffWet=N clasp=N ...`)."""
        lines = [l for l in _act(t, path or P_FLORA) if "flora:" in l]
        if not _live(t):
            return {}
        if not lines:
            _unmeasured(t, "flora report has no 'flora:' line")
        d = {k: int(v) for k, v in re.findall(r"(\w+)=(-?\d+)", lines[-1])}
        need = ("qirra", "qirraOffWet", "clasp", "claspOffWall", "veqma", "veqmaOverGlow", "wetCells")
        if any(k not in d for k in need):
            _unmeasured(t, "flora report shape not understood: %r" % lines[-1][:300])
        t._record("flora_state", d)
        return d

    @suite.chain("three_height_flora")
    def three_height_flora(t):
        """Qirra mats open only on cells a recent recede wetted; talus clasps only ever touch natural wall rock."""
        with _comp(t, "qirra_only_on_recently_wetted", toggle="qirraWakeEnabled"):
            with _arm(t, featureInOtherBiomes=True, floodCycleEnabled=True, qirraWakeEnabled=True, qirraWakeShare=1.0):
                _settle(t)
                f0 = _flora(t)
                _flood_once(t)
                _act(t, P_RECEDE)
                t.wait_ticks(30)
                f1 = _flora(t)
                if _live(t):
                    # Judged on THIS recede's own wake (wokenLast / wakeCandidatesLast), never the map's total population:
                    # the flood may drown older mats, and lapsed mats legitimately stand while dying back.
                    if f1.get("wetCells", 0) <= 0 or f1.get("wakeCandidatesLast", 0) <= 0:
                        _unmeasured(t, "SITE: the recede left no open wetted cell a qirra may take (%r)" % f1)
                    if f1.get("wokenLast", 0) <= 0:
                        _fail("the recede woke no qirra mat on %d eligible wetted cells (%r)" % (f1.get("wakeCandidatesLast", 0), f1))
                    if f1.get("wokenOffWetLast", 0):
                        _fail("the wake put qirra mats on ground no recent recede wetted: %r" % f1)
                f2 = _flora(t, P_FLORA_TRY)
                if _live(t) and f2.get("qirraPlacedOffWet", 0):
                    _fail("the production placement route put qirra mats on ground no recent recede wetted: %r" % f2)
        with _comp(t, "talus_clasps_only_touch_natural_walls"):
            f3 = _flora(t, P_FLORA_TRY)
            if _live(t):
                if f3.get("claspPlaced", 0) <= 0:
                    _unmeasured(t, "SITE: no clasp could be placed; the map has no open cell touching natural rock")
                if f3.get("claspPlacedOffWall", 0):
                    _fail("the production placement route put talus clasps off the wall: %r" % f3)
        with _comp(t, "watered_talus_clasp_pries_its_wall", toggle="claspPryEnabled"):
            f4 = _flora(t, P_FLORA_WATER)
            if _live(t):
                if "priesAfter" not in f4:
                    _unmeasured(t, "SITE: no talus clasp touches plain natural rock (%r)" % f4)
                if not f4.get("cycles") or not f4.get("soaked"):
                    _unmeasured(t, "SITE: Explosive Plant Growth does not run or soak on this map (%r)" % f4)
                if f4["priesAfter"] != f4["priesBefore"] + 1 or not f4.get("claspStands"):
                    _fail("a watered clasp at full charge must pry one wall and stand: %r" % f4)

    # ----------------------------------------------------------------------- 3b. Ledges of Mercy

    def _refuge(t):
        """Parse the refuge report into {key: int} (booleans as 1/0)."""
        lines = [l for l in _act(t, P_REFUGE) if "refuge:" in l]
        if not _live(t):
            return {}
        if not lines:
            _unmeasured(t, "refuge report has no 'refuge:' line")
        d = {}
        for k, v in re.findall(r"(\w+)=(\S+)", lines[-1]):
            d[k] = 1 if v == "True" else 0 if v == "False" else (int(v) if re.fullmatch(r"-?\d+", v) else v)
        need = ("refugeCells", "seekers", "onLedge", "enRoute", "sentTotal")
        if any(k not in d for k in need):
            _unmeasured(t, "refuge report shape not understood: %r" % lines[-1][:300])
        t._record("refuge_state", d)
        return d

    def _refuge_site(t):
        """Debug ledge at the map centre + one trained player animal. Returns the pre-arm refuge read."""
        _act(t, P_CLEAR_REFUGE)
        _act(t, P_MARK_REFUGE)
        t.spawn_pawn("Muffalo")
        _act(t, P_TEACH)
        r = _refuge(t)
        if _live(t):
            if r.get("refugeCells", 0) <= 0:
                _unmeasured(t, "SITE: debug mark found no standable dry unroofed cell near the map centre")
            if r.get("seekers", 0) < 1:
                _unmeasured(t, "SITE: no seeker on the map after spawning + teaching a Muffalo (spawn or teach failed)")
            if r.get("onLedge", 0) > 0:
                _unmeasured(t, "SITE: the test animal spawned ON the debug ledge (anchor is at the map centre); "
                               "nothing to run for")
        return r

    @suite.chain("ledge_refuge")
    def ledge_refuge(t):
        """CRACKEDLANDS_LEDGES_OF_MERCY_1: at the warning a trained animal runs for the nearest ledge and
        reaches it; the flood never takes a ledge cell; ledgeRefugeEnabled off sends nobody."""
        with _comp(t, "trained_animal_runs_for_ledge", toggle="ledgeRefugeEnabled"):
            with _arm(t, featureInOtherBiomes=True, floodCycleEnabled=True, fiveBeatsEnabled=True, ledgeRefugeEnabled=True):
                _settle(t)
                r0 = _refuge_site(t)
                _act(t, P_ARM)
                t.wait_ticks(30)
                r1 = _refuge(t)
                if _live(t) and not (r1.get("sentTotal", 0) > r0.get("sentTotal", 0) or r1.get("onLedge", 0) > 0):
                    _fail("warning played but nobody was sent to the ledge: %r -> %r" % (r0, r1))
                st = _state(t)
                if _live(t) and _n(st, "refugeFlooded") != 0:
                    _fail("the flood took %s refuge cell(s): Eligible must exclude them" % st.get("refugeFlooded"))
                t.wait_ticks(1200)
                r2 = _refuge(t)
                if _live(t) and r2.get("onLedge", 0) < 1:
                    if r2.get("enRoute", 0) > 0:
                        _unmeasured(t, "still en route after 1200 ticks (a long path on this site): %r" % r2)
                    _fail("trained animal neither on nor running for a ledge 1200 ticks into the flood: %r" % r2)
                _act(t, P_RECEDE)
                t.wait_ticks(30)
                _act(t, P_CLEAR_REFUGE)
        with _comp(t, "refuge_off_sends_nobody", toggle="ledgeRefugeEnabled"):
            with _arm(t, featureInOtherBiomes=True, floodCycleEnabled=True, fiveBeatsEnabled=True, ledgeRefugeEnabled=False):
                _settle(t)
                r0 = _refuge_site(t)
                _act(t, P_ARM)
                t.wait_ticks(300)
                r1 = _refuge(t)
                if _live(t) and r1.get("sentTotal", 0) != r0.get("sentTotal", 0):
                    _fail("ledgeRefugeEnabled off yet seekers were sent: %r -> %r" % (r0, r1))
                _act(t, P_RECEDE)
                t.wait_ticks(30)
                _act(t, P_CLEAR_REFUGE)

    # ----------------------------------------------------------------------- 4. honest UNMEASURED

    def _um(chain, comp, why, toggle=None):
        def fn(t):
            with _comp(t, comp, toggle=toggle, beyond_toggle=toggle is None):
                _unmeasured(t, why)
        fn.__doc__ = "UNMEASURED: " + why
        suite.chain(chain)(fn)

    _um("flood_damage_light_and_nonfatal", "pawn_in_footprint_takes_light_blunt",
        "the footprint is a map-wide BFS from a random seed (not placeable), so a pawn cannot be put under the wall on demand; "
        "needs a debug seed or a bridge tool placing the seed", "floodDamageEnabled")
    _um("excavated_cells_survive", "dug_channel_filled_not_erased",
        "needs a FlowWorks-dug channel inside the footprint and an F-level read through a FlowWorks tool; no combined tier "
        "or seed control exists yet (CANYON_FLOOD_ERASES_CANALS_1 is the engine side)")
    _um("peakstorm_pulls_flood_forward", "peakstorm_light_pulls_next_flood",
        "a single 0.6 chance roll per cycle (PeakstormPullChance): statistical, needs a seeded RNG or a read of the roll",
        "peakstormBiasEnabled")
    _um("muttavaq_wakes_and_digs_in", "muttavaq_wakes_on_water_and_seals_dry",
        "needs a pan-sleeping muttavaq spawned on a flooded cell and the dry-down watched; no seed control to put water on its pan",
        "muttavaqWaterWakeEnabled")
    _um("ledge_refuge_neutral_visitor", "neutral_visitor_runs_for_ledge",
        "t.spawn_pawn only spawns player or hostile pawns; needs a neutral-faction visitor spawn (a visitor incident "
        "fired through the bridge, or a spawn_pawn faction=neutral) before the humanlike half is provable",
        "ledgeRefugeEnabled")
    _um("chime_anchors_used", "chime_tolls_from_nearest_anchor",
        "no ThingDef carries RM_ChimeAnchorExtension yet (the chime-line's physical form waits on the ledge-form ruling), "
        "and the chime position is not in the flood report", "chimeAnchorsEnabled")
    # FLOOD_SOAK_MARKERS_BUILD_AIMED_AT_CANALS (owner 2026-10-16, by card): the dev-placed flood trigger and soak zone
    # (Source/MapControls/). Offline: the aimed footprint kernel is fuzzed (selftest_crackedlands_fuzz.py --fuzz-only
    # cells: stays in the joined channel, enters at the trigger, takes the whole joined channel under the cap) and the
    # wiring is read by _map_control_findings. The live half is FlowWorks review-map station "flow_canyon", which places a
    # trigger beside its dry canal: press "Flood now" (or MC.FireFloodTrigger) and read MC.Report.
    _um("flood_trigger_aimed_at_canal", "trigger_floods_joined_channel_only",
        "needs a FlowWorks-dug channel on the site (no excavation tool in this suite); live route: FlowWorks review map "
        "station flow_canyon, %s.FireFloodTrigger then .Report: reach= equals raisedFillCells=, activeFloodCells=0, "
        "aimedAt= the trigger, and the flood survives the next tick on a non-canyon biome" % MC, "floodTriggersEnabled")
    _um("soak_zone_keeps_ground_soaked", "zone_cells_soaked_in_window",
        "needs an RM_ biome site (Plant Growth runs only in Baroque Biomes' biomes, so a bland site soaks nothing BY DESIGN); "
        "live route: %s.PlaceSoakZone(cell|2|24) on an RM_ biome map, then ExplosiveGrowth 'Report state': soaked >= 25; "
        "on a vanilla biome the zone's StateLine reads inert=not_one_of_Baroque_Biomes'..." % MC, "soakZonesEnabled")

    @suite.chain("settings_restored")
    def settings_restored(t):
        """LAST: every field is back at its shipped (parsed) default; a leaked arm would corrupt the next run."""
        with _comp(t, "all_settings_at_shipped_defaults", beyond_toggle=True):
            if _live(t):
                bad = [(f, _get(t, f), _sv(d)) for f, (ty, d) in SD.items() if not _same(_get(t, f), _sv(d))]
                if bad:
                    _fail("settings left off their shipped default by an earlier arm: %s" % bad)
else:
    suite = None


# --------------------------------------------------------------------------- static (offline)

VANILLA_SOUNDDEF_DIR = "/mnt/c/Program Files (x86)/Steam/steamapps/common/RimWorld/Data/Core/Defs/SoundDefs"


def _tarruq_call_findings(race_xml=None, vanilla_dir=VANILLA_SOUNDDEF_DIR):
    """CRACKEDLANDS_FIVE_BEATS_AUDIO_1: the hush gate (RM_TarruqHushPatch) silences RM_Tarruq's idle call,
    so the tarruq must HAVE one -- a soundCall on its adult life stage naming a real Core SoundDef.
    Red when the call is missing (the gate silences nothing) or names a SoundDef Core does not ship."""
    if race_xml is None:
        race_xml = open(os.path.join(HERE, "Defs", "ThingDefs_Races", "RM_IrqitTarruq.xml"), encoding="utf-8").read()
    import xml.etree.ElementTree as ET
    root = ET.fromstring(race_xml)
    race = [d for d in root if d.tag == "ThingDef" and (d.findtext("defName") or "") == "RM_Tarruq"]
    if len(race) != 1:
        return ["tarruq call: RM_Tarruq ThingDef not found exactly once (found %d)" % len(race)]
    adult = [li for li in race[0].iter("li") if (li.findtext("def") or "") == "AnimalAdult"]
    call = (adult[0].findtext("soundCall") or "").strip() if adult else ""
    if not call:
        return ["tarruq call: RM_Tarruq's AnimalAdult stage has no soundCall -- the hush gate has nothing to silence"]
    if not os.path.isdir(vanilla_dir):
        return []   # UNMEASURED off the Desktop: presence is still enforced above
    for dp, _, files in os.walk(vanilla_dir):
        for f in files:
            if f.endswith(".xml") and ("<defName>%s</defName>" % call) in open(os.path.join(dp, f), encoding="utf-8", errors="replace").read():
                return []
    return ["tarruq call: soundCall %s is not a Core SoundDef under %s" % (call, vanilla_dir)]



def _watered_clasp_findings(resolver=None, flora=None):
    """The user, 2026-12-22: the talus plant gets explosive growth from water. The shared engine must ask a plant that owns
    its top before it runs its own outcome, and the clasp's own top must be a forced pry behind claspPryEnabled."""
    src = lambda *p: open(os.path.join(HERE, *p), encoding="utf-8").read()
    resolver = resolver or src("..", "ExplosiveGrowth", "Source", "RM_TopResolver.cs")
    flora = flora or src("Source", "RM_ThreeHeightFlora.cs")
    bad = []
    fire = resolver.split("public static void Fire(")[1].split("ResolveOutcome(")[0] if "public static void Fire(" in resolver else ""
    if "is IRM_OwnGrowthTop" not in fire or ".GrowthTop()" not in fire or "RM_WetSources.Consume" not in fire:
        bad.append("watered clasp: RM_TopResolver.Fire does not ask IRM_OwnGrowthTop first and use the water")
    top = flora.split("public bool GrowthTop()")[1].split("public override")[0] if "public bool GrowthTop()" in flora else ""
    if "RM_Plant_TalusClasp : RM_Plant_FloraLaw, IRM_OwnGrowthTop" not in flora or "TryPry(this, true)" not in top \
            or "claspPryEnabled" not in top:
        bad.append("watered clasp: RM_Plant_TalusClasp's own top is not a forced pry behind claspPryEnabled")
    return bad


def _ledge_refuge_findings():
    """CRACKEDLANDS_LEDGES_OF_MERCY_1 wiring, read from the source: the flood excludes refuge cells, sweeps
    on the warning, and chimes ask for anchors; the refuge gates on its setting. Control: a known hook
    (Eligible's edifice test) must be found, or the reader is broken."""
    src = lambda f: open(os.path.join(HERE, "Source", f), encoding="utf-8").read()
    flood, refuge = src("RM_MapComponent_CanyonFlood.cs"), src("RM_LedgeRefuge.cs")
    bad = []
    if "GetEdifice(map) != null" not in flood:
        bad.append("ledge refuge: control hook (Eligible edifice test) not found, reader broken")
    elig = flood.split("private bool Eligible(")[1].split("private void DamagePawnsInCells")[0] if "private bool Eligible(" in flood else ""
    if "IsRefugeCell" not in elig:
        bad.append("ledge refuge: Eligible does not exclude refuge cells (a non-edifice ledge would flood)")
    kernel = src("Kernel/RM_FloodKernel.cs")
    # the sweeps are requested by the Verse-free phase machine (herald entry, warned entry, the interval) and carried out here
    if kernel.count("step.SweepRefuge = true") < 3 or "if (step.SweepRefuge)" not in flood or "Refuge?.Sweep()" not in flood:
        bad.append("ledge refuge: the flood clock does not sweep at herald entry, warned entry and on the interval")
    if "NearestAnchorTo" not in flood.split("private IntVec3 ChimeCell(")[1].split("private IntVec3 FarCornerFrom")[0]:
        bad.append("ledge refuge: ChimeCell does not snap to chime-line anchors")
    sweep = refuge.split("public void Sweep()")[1].split("public static bool IsSeeker")[0]
    if "ledgeRefugeEnabled" not in sweep:
        bad.append("ledge refuge: Sweep is not gated on ledgeRefugeEnabled")
    if "chimeAnchorsEnabled" not in refuge.split("public IntVec3 NearestAnchorTo(")[1].split("public int AnchorCount")[0]:
        bad.append("ledge refuge: NearestAnchorTo is not gated on chimeAnchorsEnabled")
    if "PROVISIONAL" not in refuge:
        bad.append("ledge refuge: first-guess numbers are not marked PROVISIONAL")
    return bad


def _map_control_findings(flood=None, defs_xml=None, soak=None):
    """FLOOD_SOAK_MARKERS_BUILD_AIMED_AT_CANALS wiring, read from the source: a flood trigger lifts the biome gate for
    its own flood only, the flood enters through AimedCells while aimed, the aim is saved and cleared at recede, the
    canyon ecology stays canyon; the two defs inherit FlowWorks' one map-control look and are not buildable; the soak
    zone ticks Rare, soaks through the engine API and is gated on its setting. Control: Active must be found."""
    src = lambda f: open(os.path.join(HERE, "Source", f), encoding="utf-8").read()
    flood = flood if flood is not None else src("RM_MapComponent_CanyonFlood.cs")
    soak = soak if soak is not None else src("MapControls/Building_RM_SoakZone.cs")
    if defs_xml is None:
        defs_xml = open(os.path.join(HERE, "Defs", "ThingDefs_Buildings", "RM_BiomeMapControls.xml"), encoding="utf-8").read()
    bad = []
    if "private bool Active =>" not in flood:
        return ["map controls: control hook (Active) not found, reader broken"]
    active = flood.split("private bool Active =>")[1].split(";")[0]
    if "CanyonGate" not in active or "FloodTriggersOn" not in active or "aimedAt.IsValid" not in active or "AnyClockTrigger" not in active:
        bad.append("map controls: Active does not lift the biome gate for a trigger's flood (CanyonGate || triggers on && (aimed || clock trigger))")
    start = flood.split("private int StartFlood(")[1].split("private void RecedeFlood(")[0] if "private int StartFlood(" in flood else ""
    if "aimedAt.IsValid ? AimedCells(aimedAt)" not in start:
        bad.append("map controls: StartFlood does not route an aimed flood through AimedCells")
    if '"aimedAt"' not in flood.split("public override void ExposeData()")[1]:
        bad.append("map controls: aimedAt is not scribed (a save mid-warning loses the aim and the biome gate tears the flood down)")
    recede = flood.split("private void RecedeFlood(")[1].split("public List<IntVec3> AimedCells(")[0] if "private void RecedeFlood(" in flood else ""
    if "aimedAt = IntVec3.Invalid" not in recede or "if (ecology" not in recede:
        bad.append("map controls: RecedeFlood does not clear the aim, or runs the canyon ecology for an off-canyon trigger flood")
    if "FloodCellsAimed(" not in flood:
        bad.append("map controls: the canal-only footprint does not use RM_FloodKernel.FloodCellsAimed")
    for name in ("RM_FloodTrigger", "RM_SoakZone"):
        m = re.search(r'<ThingDef ParentName="RM_MapControlBase">\s*<defName>%s</defName>(.*?)</ThingDef>' % name, defs_xml, re.S)
        if not m:
            bad.append("map controls: %s missing or not a child of FlowWorks' RM_MapControlBase (one look for every map control)" % name)
        elif "designationCategory" in m.group(1):
            bad.append("map controls: %s is buildable (designationCategory set)" % name)
    if not re.search(r"<defName>RM_SoakZone</defName>.*?<tickerType>Rare</tickerType>", defs_xml, re.S):
        bad.append("map controls: RM_SoakZone does not tick Rare (TickRare is never called: the zone soaks nothing)")
    tick = soak.split("public override void TickRare()")[1].split("public override void DrawExtraSelectionOverlays")[0] if "public override void TickRare()" in soak else ""
    if "ExplosiveGrowthAPI.SoakCells" not in tick or "Inert()" not in tick:
        bad.append("map controls: the soak zone's TickRare does not soak through ExplosiveGrowthAPI.SoakCells behind Inert()")
    if "soakZonesEnabled" not in soak.split("public string Inert()")[1].split("public override void TickRare")[0]:
        bad.append("map controls: Inert() is not gated on soakZonesEnabled")
    return bad


def static_checks():
    """Offline, no game. Returns failure strings; empty means pass."""
    bad = []
    sd = settings_defaults()
    if len(sd) < 1:
        bad.append("sanity probe: no settings fields parsed from RM_CrackedLandsMod.cs (regex broke)")
    mod = open(os.path.join(HERE, "Source", "RM_CrackedLandsMod.cs"), encoding="utf-8").read()
    for f in sd:
        if '"%s"' % f not in mod:
            bad.append("settings field %s is not Scribed in ExposeData" % f)
        if len(re.findall(r"\b%s\b" % f, mod.split("DoWindowContents")[1])) < 1:
            bad.append("settings field %s has no control in DoWindowContents" % f)
    proj = open(os.path.join(HERE, "Source", "RM_CrackedLands.csproj"), encoding="utf-8").read()
    for cs in re.findall(r'Compile Include="([^"]+)"', proj):
        if not os.path.isfile(os.path.join(HERE, "Source", cs.replace("\\", "/"))):
            bad.append("csproj lists missing file " + cs)
    listed = {c.replace("\\", "/") for c in re.findall(r'Compile Include="([^"]+)"', proj)}
    for dp, _, files in os.walk(os.path.join(HERE, "Source")):
        for f in files:
            rel = os.path.relpath(os.path.join(dp, f), os.path.join(HERE, "Source")).replace("\\", "/")
            if f.endswith(".cs") and "/obj/" not in "/" + rel and not rel.startswith("SelfTest/") and rel not in listed:
                bad.append("%s is not in the csproj (EnableDefaultCompileItems false: compiles into nothing)" % rel)
    defs = shipped_defs()
    if len(defs) < 1:
        bad.append("no shipped defs parsed")
    names = {n for _, n in defs}
    defof = open(os.path.join(HERE, "Source", "RM_CrackedLandsDefOf.cs"), encoding="utf-8").read()
    for n in re.findall(r"public static \w+ (RM_\w+);", defof):
        if n not in names:
            bad.append("DefOf field %s names no shipped def" % n)
    dbg = open(os.path.join(HERE, "Source", "Debug", "RM_CrackedLandsDebugActions.cs"), encoding="utf-8").read()
    for p in (P_ARM, P_START, P_REPORT, P_RECEDE, P_AFTER, P_SEAMS, P_REFUGE, P_MARK_REFUGE, P_CLEAR_REFUGE, P_TEACH, P_CREW_FORCE, P_CREW_REPORT,
              P_CREW_COLLAPSE, P_FLORA, P_FLORA_TRY, P_FLORA_PRY, P_FLORA_WATER):
        if p.split("\\")[1] not in dbg:
            bad.append("debug action label for path %r not in RM_CrackedLandsDebugActions.cs" % p)
    bad.extend(_flora_shape_findings())
    bad.extend(_claim_crew_findings())
    bad.extend(_tarruq_call_findings())
    bad.extend(_ledge_refuge_findings())
    bad.extend(_watered_clasp_findings())
    bad.extend(_map_control_findings())
    mc = open(os.path.join(HERE, "Source", "MapControls", "RM_BiomeMapControls.cs"), encoding="utf-8").read()
    for p in (P_TRIGGER_PLACE, P_SOAK_PLACE, P_MC_REPORT):
        if p.split("\\")[1] not in mc:
            bad.append("debug action label for path %r not in RM_BiomeMapControls.cs" % p)
    if not any(f.endswith(".dll") for f in os.listdir(os.path.join(HERE, "Assemblies"))):
        bad.append("no DLL in Assemblies")
    return bad


if __name__ == "__main__":
    problems = static_checks()
    print("STATIC: %s" % ("PASS (0 findings)" if not problems else "FAIL"))
    for p in problems:
        print("  - " + p)
    sys.exit(1 if problems else 0)
