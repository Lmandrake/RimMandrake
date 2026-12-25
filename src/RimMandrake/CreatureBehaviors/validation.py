"""validation.py -- modcheck suite for RimMandrake: Creature Behaviors (mandrake.rm.creaturebehaviors).

FIRST CHAIN: the footprint grid (FOOTPRINT_TRACK_GRID_1). CreatureBehaviors is a shared engine of ~50
mechanics; this file starts with the track grid and is meant to grow one chain per mechanic. No walk doc
exists for this mod yet (design/validation_walks/RimMandrake/CreatureBehaviors.md is owed).

WHAT IS READ. The grid is read as STATE, never pixels: `RM_TrackGridDiag` (Source/RM_TrackGridDiag.cs)
is a static class of session counters (printsWritten, invisiblePrintsWritten, lastPrintCell,
lastPrintInvisible, lastPoolCount ...) that `jawa/mod_settings_field action=list` reads by type name,
so no new bridge tool is needed. Every assertion is on a BEFORE/AFTER delta taken inside the chain, so a
previous session's counters never satisfy a check. The section-layer draw is not judged here (appearance).

THE SURFACE. Only a terrain or filth carrying RM_TrackSurfaceExtension takes prints. Today the only
wired consumer is the Stillsand (Stillsand/Patches/RM_TrackSurface_Stillsand.xml: Sand and RM_DeepSand,
biome-filtered to RM_Stillsand). The Warscar's settled film (RM_Filth_SettledFilm) is not built yet
(WARSCAR_SETTLING_WEATHER_1). So the walking arms need the CURRENT MAP to be an RM_Stillsand map
(`jawa/map_info` mapBiome); on any other map they record UNMEASURED with that reason, never PASS or
FAIL. The Stillsand suite's `site` chain builds such a map; run this suite on it, or after it.

EVERY CHECK CAN FAIL. The print arm has a gravel control (same walk, no surface: zero prints) and the
toggle arm turns tracksEnabled off and expects zero; so a harness that moves nothing reads UNMEASURED
(the walk did not happen: stepsSeen did not move), never PASS.

NOT DRIVEN HERE: eviction order and the cap, save/load byte identity, the downwind sweep order (all
proven offline by Utils/selftest_track_grid.py on the real RM_TrackPool.cs); the print sprites and
opacity (appearance); the erasers (each biome brings its own, none wired yet).
"""
import contextlib
import os
import re
import sys
import time

from modcheck import Suite, ExpectationFailed, RowDone

suite = Suite("CreatureBehaviors")
suite.toggles = ["tracksEnabled", "verminBreedingEnabled", "gnawBehaviorEnabled", "eatCleanableBehaviorEnabled",
                 "seekShadeBehaviorEnabled", "seekMarkedTerrainBehaviorEnabled", "sunScaldEnabled", "senseWebEnabled",
                 "chewAnchorsBehaviorEnabled", "frontCreepEnabled", "aquaticAmbushEnabled", "parentalEnrageEnabled",
                 "drumLureEnabled", "perceivedBeautyEnabled"]

SETTINGS = "RimMandrake.CreatureBehaviors.RM_CreatureBehaviorsSettings"
DIAG = "RimMandrake.CreatureBehaviors.RM_TrackGridDiag"
HARMONY_ID = "mandrake.rm.creaturebehaviors.trackgrid"
SURFACE_BIOME = "RM_Stillsand"
# Our own RM_SandSubmerged: HediffComp_Invisibility with NO HediffComp_Disappears, so it persists until removed;
# nothing acts on it unless the pawn carries RM_CompSandSwim (a colonist does not).
# RULED OUT: "PsychicInvisibility works when added bare" — its HediffCompProperties_Disappears sets no
#   disappearsAfterTicks, so IntRange(0,0) -> ticksToDisappear 0 -> CompShouldRemove true -> Pawn_HealthTracker.HealthTick
#   removes it on the walker's next health tick (RimSage: HediffComp_Disappears.CompPostMake / CompShouldRemove). Only the
#   psycast sets a duration (SetDuration). Live 095254Z: walker Human276027 laid an UNFLAGGED print at 120,128 during the
#   300-tick wait after pawn_health add returned success; flagged delta 0 across all four 2026-10-07 runs.
INVISIBILITY_HEDIFF = "RM_SandSubmerged"
WALK = 12                                       # cells walked per arm
MISSING_TOOL = re.compile(r"(unknown|no such) tool|not (found|registered)|Method not found", re.I)


class _Unmeasured(Exception):
    pass


def _live(t):
    return t.session is not None and not t.upstream_failed


def _unmeasured(t, why):
    t._why = why
    t._record("UNMEASURED", why)
    t.upstream_failed = True
    raise _Unmeasured(why)


@contextlib.contextmanager
def _comp(t, name, **kw):
    """t.component() that keeps an UNMEASURED reason, reads a missing bridge tool as UNMEASURED, and
    does not let one red arm poison the next (the arms are independent)."""
    before = t.upstream_failed
    t._why = None
    with t.component(name, **kw) as tt:
        yield tt
    c = t.components[-1]
    why = getattr(t, "_why", None)
    if why and not before:
        c.detail = "UNMEASURED: %s" % why
        t.upstream_failed = False
    elif c.verdict == "FAIL" and not before:
        if MISSING_TOOL.search(str(c.detail)):
            c.verdict = "UNMEASURED"
            c.detail = "UNMEASURED: a bridge tool this check needs is unavailable (%s)" % str(c.detail)[:200]
        t.upstream_failed = False
    t._why = None
    if t.session is not None:
        print("[creaturebehaviors] %s %s %s" % (time.strftime("%H:%M:%S"), c.name, c.verdict),
              str(c.detail or "")[:300], file=sys.stderr, flush=True)


DIAG_FIELDS = ("stepsSeen", "printsWritten", "invisiblePrintsWritten", "cleared", "lastPrintPawn", "lastPrintCell",
               "lastPrintInvisible", "lastPrintTexPath", "lastPoolCount", "lastPoolCapacity", "lastPoolInvisible")


def _diag(t):
    """The grid's counters as {name: str}, one `get` per field. UNMEASURED if the type cannot be read.
    LIVE 2026-10-07: `action=list` on this static (non-ModSettings) class throws 'Invalid generic arguments'
    (the tool resolves GetSettings<T>), which read as UNMEASURED for every track_grid component; `get` works."""
    out = {}
    for f in DIAG_FIELDS:
        r = t.bridge_call("jawa/mod_settings_field", typeName=DIAG, action="get", field=f)
        if not _live(t):
            return {}
        if not isinstance(r, dict) or not r.get("success"):
            _unmeasured(t, "could not read %s.%s: %s" % (DIAG, f, str(r)[:200]))
            return {}
        out[f] = r.get("value")
    return out


def _int(d, k):
    try:
        return int(d.get(k))
    except (TypeError, ValueError):
        raise ExpectationFailed("diag field %s unreadable: %r" % (k, d.get(k)))


def _regen(t):
    """Regenerate the CURRENT tile's map and poll until the bridge says a map is ready (the call can drop its
    connection while the map rebuilds). Same recipe as Stillsand's site chain, proven live 2026-10-01."""
    try:
        t.bridge_call("rimworld/execute_debug_action", path="Actions\\Regenerate Current Map")
    except Exception as ex:                                                  # noqa: BLE001
        t._record("regen call ended", str(ex)[:200])
    # the ONE ready-wait (READYWAITS_MIGRATE_REMAINING_52_COPIES): a map up and the bridge settled (automationReady,
    # no longEventPending); get_bridge_status has NO currentMapReady key (MEASURED 2026-10-07)
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Utils"))
    from await_lifecycle import await_lifecycle  # noqa: E402
    time.sleep(5)
    lc = await_lifecycle(t.bridge_call, "map_ready", deadline_s=300, poll_s=5, settle=True)
    if lc.ok:
        return
    _unmeasured(t, "the map was not ready 300 s after Regenerate Current Map: %s" % lc.reason)


def _need_surface_map(t):
    """The footprint surface is RM_Stillsand sand, so the suite stands up a Stillsand map when the current one is
    another biome (LIVE 2026-10-07: the old 'current map is X' UNMEASURED made four components unreachable)."""
    mi = t.bridge_call("jawa/map_info") or {}     # a None reply must read UNMEASURED below, not AttributeError (FAIL)
    if not _live(t):
        return
    biome = mi.get("mapBiome") or (mi.get("tileInfo") or {}).get("biome")
    if biome != SURFACE_BIOME and mi.get("tile") is not None:
        t.bridge_call("jawa/world_tile_set", tiles=str(mi["tile"]), biome=SURFACE_BIOME, temperature=15.0)
        t.bridge_call("jawa/world_commit")
        _regen(t)
        mi = t.bridge_call("jawa/map_info") or {}
        biome = mi.get("mapBiome")
        if biome == SURFACE_BIOME:
            t.session.call("jawa/spawn_pawn", kindDef="Colonist", x=int(mi["sizeX"]) // 2, z=int(mi["sizeZ"]) // 2,
                           faction="player", count=3)
            t.session.call("rimworld/execute_debug_action", path="Actions\\Destroy hostile pawns")
    if biome != SURFACE_BIOME:
        _unmeasured(t, "current map is %r and a %s map could not be generated; the only wired track surface is that "
                       "sand (no Warscar film yet)" % (biome, SURFACE_BIOME))
    if mi.get("sizeX") and mi.get("sizeZ"):
        t.anchor = (int(mi["sizeX"]) // 2, int(mi["sizeZ"]) // 2)


def _lay(t, terrain, dz):
    x, z = t.anchor
    t.bridge_call("jawa/set_roof_batch", ops="%d,%d,%d,%d" % (x - 2, z + dz - 2, WALK + 6, 5), roofDef="None")
    t.bridge_call("jawa/set_terrain_batch", ops="%s:%d,%d,%d,%d" % (terrain, x - 2, z + dz - 2, WALK + 6, 5),
                  layer="top")


def _walk(t, dz, hediff=None):
    """Spawn a colonist at the strip's west end, optionally make it invisible, walk it east. Returns
    the diag before and after, and the cells the walker covered on the x axis (from its position)."""
    x, z = t.anchor
    t.anchor = (x, z + dz)
    pid = t.spawn_pawn("Colonist")
    t.anchor = (x, z)
    if _live(t) and not pid:
        _unmeasured(t, "could not spawn a walker")
    if hediff:
        r = t.bridge_call("jawa/pawn_health", pawn=pid, action="add", hediff=hediff, severity=1.0)
        if _live(t) and not (r or {}).get("success"):
            _unmeasured(t, "pawn_health add %s failed: %s" % (hediff, str(r)[:160]))
    if _live(t):
        # LIVE 2026-10-07: prints are counted GLOBALLY, so every other colonist (the 3 home pawns, earlier walkers)
        # wandering over the sand strip inflated the control arm ("gravel took 24 prints"). Hold them all drafted.
        try:
            rows = (t.session.call("jawa/list_pawns", limit=200) or {}).get("pawns") or []
            for row in rows:
                if row.get("id") != pid and row.get("isPlayer") and row.get("intelligence") == "Humanlike" and not row.get("dead"):
                    t.session.call("jawa/set_draft", pawnId=row["id"], drafted=True)
        except Exception as ex:                                              # noqa: BLE001
            t._record("hold others failed", str(ex)[:200])
    # RULED OUT: "the invisibility fades in, so wait before walking" — HediffComp_Invisibility.CompPostPostAdd calls
    #   BecomeInvisible(instant: true) (lastBecameInvisibleTick = now - fadeDurationTicks -> FadePct 0 at once). The 4-of-12
    #   flagged in 094550Z was either the bare PsychicInvisibility's last ticks or another invisible pawn (the counter is
    #   GLOBAL, unattributed); never the walk itself. And the 300-tick wait added for it only guaranteed the hediff was gone before the walk (0 of 12 since).
    before = _diag(t)
    t.walk_over(pid, [(x + WALK, z + dz)], wait_ticks=900)
    after = _diag(t)
    if _live(t) and after and before:
        # Attribute the print counters to THIS walker. LIVE 2026-10-08: the global counters were inflated by other pawns
        # (control arm "gravel took 25 prints"; lastPrintInvisible False because someone else printed last), so replace
        # them with the walker's own tally from RM_TrackGridDiag.PrintsBy. A failed read keeps the global numbers.
        r = t.bridge_call("jawa/static_call", type=DIAG, method="PrintsBy", args=pid)
        parts = str((r or {}).get("result")).split("|")
        if (r or {}).get("success") and len(parts) == 3:
            try:
                after["printsWritten"] = _int(before, "printsWritten") + int(parts[0])
                after["invisiblePrintsWritten"] = _int(before, "invisiblePrintsWritten") + int(parts[1])
                after["lastPrintInvisible"] = parts[2]
            except ValueError:
                pass
    if _live(t):
        t.session.call("jawa/set_draft", pawnId=pid, drafted=True)         # hold it where it stopped
    moved = 0
    if _live(t):
        px, _ = t._pawn_pos(pid)
        moved = (int(px) - x) if px is not None else 0
    return before, after, moved


def _delta(before, after, k):
    return _int(after, k) - _int(before, k)


@suite.chain("track_grid")
def track_grid(t):
    with _comp(t, "writer_patched", beyond_toggle=True):
        r = t.bridge_call("jawa/harmony_patches", typeName="Pawn_FilthTracker", methodName="Notify_EnteredNewCell")
        if _live(t):
            if not r or r.get("success") is False:
                _unmeasured(t, "harmony_patches could not read Pawn_FilthTracker.Notify_EnteredNewCell: %s"
                            % str(r)[:200])
            if HARMONY_ID not in repr(r):
                raise ExpectationFailed("no postfix owned by %s on Pawn_FilthTracker.Notify_EnteredNewCell: %s"
                                        % (HARMONY_ID, str(r)[:300]))
        _diag(t)   # the diag type must be loaded and readable

    # independent: stages its own cleared area, lays and walks its own walker
    with _comp(t, "walker_lays_prints", beyond_toggle=True, independent=True):
        _need_surface_map(t)
        t.clear_area(size=WALK + 12)
        _lay(t, "Sand", 0)
        _lay(t, "Gravel", 6)
        b, a, moved = _walk(t, 0)
        if _live(t):
            if _delta(b, a, "stepsSeen") < WALK // 2:
                _unmeasured(t, "the walker did not walk (stepsSeen +%d)" % _delta(b, a, "stepsSeen"))
            n = _delta(b, a, "printsWritten")
            if n < WALK // 2:
                raise ExpectationFailed("a %d-cell walk on %s sand laid %d prints" % (WALK, SURFACE_BIOME, n))
            if _int(a, "lastPoolCount") < 1:
                raise ExpectationFailed("prints written but the grid holds none")
        b, a, moved = _walk(t, 6)    # control: gravel takes no prints
        if _live(t):
            if _delta(b, a, "stepsSeen") < WALK // 2:
                _unmeasured(t, "the control walker did not walk")
            if _delta(b, a, "printsWritten") != 0:
                raise ExpectationFailed("gravel took %d prints (control)" % _delta(b, a, "printsWritten"))

    # independent: clears and lays its own walker; counts attributed by PrintsBy
    with _comp(t, "invisible_walker_recorded_flagged", beyond_toggle=True, independent=True):
        _need_surface_map(t)
        t.clear_area(size=WALK + 12)
        _lay(t, "Sand", 0)
        b, a, moved = _walk(t, 0, hediff=INVISIBILITY_HEDIFF)
        if _live(t):
            if _delta(b, a, "stepsSeen") < WALK // 2:
                _unmeasured(t, "the invisible walker did not walk")
            n = _delta(b, a, "invisiblePrintsWritten")
            if n < WALK // 2:
                raise ExpectationFailed("an invisible walker laid %d flagged prints over %d cells" % (n, WALK))
            if str(a.get("lastPrintInvisible")).lower() != "true":
                raise ExpectationFailed("last print not flagged invisible: %r" % a.get("lastPrintInvisible"))
            if _int(a, "lastPoolInvisible") < 1:
                raise ExpectationFailed("the grid holds no flagged record after an invisible walk")

    # independent: sets tracksEnabled itself and restores it in a finally
    with _comp(t, "toggle_off_no_prints", toggle="tracksEnabled", independent=True):
        _need_surface_map(t)
        t.clear_area(size=WALK + 12)
        _lay(t, "Sand", 0)
        t.set_setting(SETTINGS, {"tracksEnabled": False})
        try:
            b, a, moved = _walk(t, 0)
        finally:
            # Straight through the session: t.set_setting is suppressed once an upstream UNMEASURED has fired,
            # which left tracksEnabled False for every later component (LIVE 2026-10-07: all_fields FAIL).
            if t.session is not None:
                t.session.call("jawa/mod_settings_field", typeName=SETTINGS, action="set", field="tracksEnabled", value="True")
        if _live(t):
            # stepsSeen counts only while tracks are on, so it cannot prove the walk here: read the position.
            if moved < WALK // 2:
                _unmeasured(t, "the walker did not walk (moved %d cells)" % moved)
            if _delta(b, a, "printsWritten") != 0:
                raise ExpectationFailed("tracksEnabled=false still laid %d prints" % _delta(b, a, "printsWritten"))

    # The Stillsand's eraser (Stillsand RM_DuneTrackEraser.cs, a postfix on SandGrid.SetDepth): a print on a
    # sand cell is gone once that cell's sand moves by 0.3. Needs an RM_Stillsand map (the biome filter).
    # independent: self-contained static ProofErase; tracksEnabled restored by the row above's finally
    with _comp(t, "stillsand_moving_sand_erases_print", beyond_toggle=True, independent=True):
        _need_surface_map(t)
        r = t.bridge_call("jawa/static_call", type="RimMandrake.Stillsand.RM_DuneTrackEraser",
                          method="ProofErase", args="current|0.3")
        res = str((r or {}).get("result", ""))
        if _live(t):
            if res.startswith("REFUSED") or not res:
                _unmeasured(t, "eraser proof could not run: %r" % (r,))
            if res != "printed=True erased=True":
                raise ExpectationFailed("moving sand did not bury the print: %r" % res)
        # DUNETRACK_ERASE_WIDEN_WEATHER_SAND: weather writes sand through SandGrid.AddDepth, also hooked; 0.03 a step
        # sums past the 0.08 threshold on step 3.
        r = t.bridge_call("jawa/static_call", type="RimMandrake.Stillsand.RM_DuneTrackEraser",
                          method="ProofEraseByWeather", args="current|0.03")
        res = str((r or {}).get("result", ""))
        if _live(t):
            if res.startswith("REFUSED") or not res:
                _unmeasured(t, "weather eraser proof could not run: %r" % (r,))
            if res != "printed=True erased=True steps=3":
                raise ExpectationFailed("weather sand did not bury the print on step 3: %r" % res)

# ---- CREATUREBEHAVIORS_COVERAGE_GAPS_1: one component per mechanic toggle -------------------------------------
# Each component asserts, per mechanic: (1) the C# classes that DO the job are loaded in the running game
# (`jawa/type_probe` resolved, and an absent-type control reads resolved=False), (2) the defs that carry it
# resolve (`jawa/get_defs` success + foundCount, never a substring), (3) the toggle's off arm: the Mod Settings
# field flips to False, reads back False, and is restored to True in a finally. What this does NOT prove is the
# behaviour in motion (a vermin breeding, a pawn gnawing): that needs a spawned carrier race on a real map, and
# the carriers live in other mods (Greentide/Miasma/Webwork/LanternDeeps) that this suite's list does not load, so
# the walk marks the in-motion lines UNCOVERED with that reason. Gate field names are the real statics of
# RM_CreatureBehaviorsSettings (Source/RM_CreatureBehaviorsMod.cs).
NS = "RimMandrake.CreatureBehaviors."
ABSENT_TYPE = NS + "NoSuchType_Probe"

# field -> (types that do the job, "DefType/DefName" carriers this mod itself ships)
MECHANICS = [
    ("verminBreedingEnabled", ["RM_CompVerminBreeder", "RM_MapComponent_VerminPopulation", "RM_Alert_VerminPopulationBase"], []),
    ("gnawBehaviorEnabled", ["RM_JobDriver_Gnaw", "RM_JobGiver_GnawTargets", "RM_GnawTargetExtension"],
     ["JobDef/RM_Gnaw", "ThinkTreeDef/RM_ThinkTree_VerminBehaviors"]),
    ("eatCleanableBehaviorEnabled", ["RM_JobDriver_EatCleanable", "RM_ThinkNode_EatCleanable", "RM_EatCleanableExtension"],
     ["JobDef/RM_EatCleanable"]),
    ("seekShadeBehaviorEnabled", ["RM_JobGiver_SeekShade"], ["ThinkTreeDef/RM_ThinkTree_VerminBehaviors"]),
    ("seekMarkedTerrainBehaviorEnabled", ["RM_JobGiver_SeekMarkedTerrain"], ["ThinkTreeDef/RM_ThinkTree_VerminBehaviors"]),
    ("sunScaldEnabled", ["RM_Hediff_SunScald"], []),
    ("senseWebEnabled", ["RM_MapComponent_SenseWeb", "RM_CompSenseWebNode"], []),
    ("chewAnchorsBehaviorEnabled", ["RM_JobGiver_ChewAnchors", "RM_ChewAnchorsConsumerExtension", "RM_ChewableExtension"],
     ["ThinkTreeDef/RM_ChewAnchors_Consume"]),
    ("aquaticAmbushEnabled", ["RM_CompAquaticAmbusher", "RM_JobDriver_LungeAttack"],
     ["JobDef/RM_LungeAttack", "HediffDef/RM_AquaticAmbushInvisibility", "HediffDef/RM_LungeSpeedBurst"]),
    ("parentalEnrageEnabled", ["RM_CompParentalEnrage"], ["MentalStateDef/RM_ParentalEnrage"]),
    ("verminBreedingEatsFood", ["RM_CompVerminBreeder", "RM_VerminFoodMath"], []),
    ("salvageWinchEnabled", ["RM_CompSalvageWinch", "RM_CompProperties_SalvageWinch", "RM_SalvageWinchRules"],
     ["ThingDef/RM_SalvageWinch", "ResearchProjectDef/RM_SalvageWinch"]),
    ("decoyShadeEnabled", ["RM_CompDecoyShade", "RM_FalseShadeExtension", "RM_MapComponent_FalseShade"],
     []),  # the tarp and its research are deferred (EnvironmentalHazards/Deferred, Stillsand SR-7)
    ("drumLureEnabled", ["RM_CompDrumLure"], ["HediffDef/RM_DrumLureSubmersion", "HediffDef/RM_DrumLureLured"]),
    ("perceivedBeautyEnabled", ["RM_PerceivedBeautyExtension", "RM_PerceivedBeautyPatches", "RM_PerceivedBeautyMath"],
     ["ThingDef/RSW_Ollopom"]),
    ("metalEatingEnabled", ["RM_CompMetalEater", "RM_JobGiver_EatMetal", "RM_JobDriver_EatMetal", "RM_MetalEaterPatches",
                            "RM_MetalEaterKernel"],
     ["JobDef/RM_EatMetal", "ThinkTreeDef/RM_MetalEaterInsert", "ThingDef/RM_Khorrak"]),
]


def _setting(t, action, field, value=None):
    if value is None:
        r = t.bridge_call("jawa/mod_settings_field", typeName=SETTINGS, action=action, field=field)
    else:
        r = t.bridge_call("jawa/mod_settings_field", typeName=SETTINGS, action=action, field=field, value=str(value))
    return r if isinstance(r, dict) else {}


# ---------------------------------------------------------------- perceived beauty (OLLOPOM_OUTDOOR_BEAUTY, 2026-10-10)
# Owner: "I was considering it for outdoor beauty instead." MEASURED (RimSage): Need_Beauty reads
# BeautyUtility.AverageBeautyPerceptible, which sums CellBeauty over ~250 nearby cells; CellBeauty skips every
# Pawn (BeautyRelevant = Building/Item/Plant/Filth), so a stat on the animal can never reach it.
# RULED OUT: "PawnBeauty 1 on the ollopom gives a beauty bonus" — PawnBeauty feeds only ThoughtWorker_Pretty/Ugly,
#   which return false unless other.RaceProps.Humanlike, and PriceUtility.PawnQualityPriceFactor (+20% value per
#   point). It was removed from the def for that reason.
# Read as STATE through RM_PerceivedBeautyPatches.Probe(pawnId) = "contribution|outdoors|avgBesideIt"; the average
# includes the postfix, so on-minus-off isolates our term. Visuals are not judged.
PB_PROBE = NS + "RM_PerceivedBeautyPatches"


def _pb_probe(t, pid):
    r = t.bridge_call("jawa/static_call", type=PB_PROBE, method="Probe", args=pid)
    if not _live(t):
        return None
    parts = str((r or {}).get("result")).split("|")
    if not (r or {}).get("success") or len(parts) != 3:
        _unmeasured(t, "Probe(%s) unreadable: %s" % (pid, str(r)[:200]))
    return float(parts[0]), parts[1].strip().lower() == "true", float(parts[2])


@suite.chain("perceived_beauty")
def perceived_beauty(t):
    with _comp(t, "ollopom_outdoors_adds_beauty_and_toggle_removes_it", toggle="perceivedBeautyEnabled"):
        mi = t.bridge_call("jawa/map_info")
        if _live(t) and mi and mi.get("sizeX"):
            t.anchor = (int(mi["sizeX"]) // 2, int(mi["sizeZ"]) // 2)
            x, z = t.anchor
            t.bridge_call("jawa/set_roof_batch", ops="%d,%d,%d,%d" % (x - 3, z - 3, 7, 7), roofDef="None")
        pid = t.spawn_pawn("RSW_Ollopom")
        ctrl = t.spawn_pawn("Muffalo", beyond=[t.anchor]) if _live(t) else None
        if _live(t) and not (pid and ctrl):
            _unmeasured(t, "could not spawn an ollopom and a muffalo control")
        if not _live(t):
            return
        for p in (pid, ctrl):
            t.session.call("jawa/set_draft", pawnId=p, drafted=True)      # animals ignore it; harmless if so
        old = _setting(t, "get", "perceivedBeautyEnabled").get("value")
        if old is None:     # an unreadable get must still restore: to the shipped default parsed from the C#
            old = SETTING_FIELDS.get("perceivedBeautyEnabled", ("bool", True))[1]
        try:
            _setting(t, "set", "perceivedBeautyEnabled", "True")
            on = _pb_probe(t, pid)
            cm = _pb_probe(t, ctrl)
            _setting(t, "set", "perceivedBeautyEnabled", "False")
            off = _pb_probe(t, pid)
        finally:
            # Straight through the session (as toggle_off_no_prints does): an unreadable probe above sets
            # upstream_failed, after which _setting -> t.bridge_call is a no-op and the mechanic stayed OFF.
            if old is not None and t.session is not None:
                t.session.call("jawa/mod_settings_field", typeName=SETTINGS, action="set",
                               field="perceivedBeautyEnabled", value=str(old))
        if not (on and cm and off):
            return
        if not on[1]:
            _unmeasured(t, "the ollopom's cell is not psychologically outdoors, so the arm cannot test outdoor beauty")
        # Sanity probe first: the instrument must see a positive term before its zeros mean anything.
        if on[0] <= 0:
            raise ExpectationFailed("ollopom outdoors with the mechanic on contributed %r (expected > 0)" % (on[0],))
        if cm[0] != 0:
            raise ExpectationFailed("control muffalo (no extension) contributed %r (expected 0)" % (cm[0],))
        if off[0] != 0:
            raise ExpectationFailed("mechanic off, ollopom still contributed %r" % (off[0],))
        if not on[2] > off[2]:
            raise ExpectationFailed("perceived beauty beside it did not rise with the mechanic on (on %r, off %r)" % (on[2], off[2]))


# KHORRAK_STEEL_DIET_TIER_1: the metal eater, moved here from SWBestiary (was its metal_eater_seeks_its_metal chain).
# RM_MetalEaterProof.ProofMetalEat spawns the real carrier (the first race with RM_CompProperties_MetalEater, today
# RM_Khorrak) on the current map beside a stack of its real food and asks the SHIPPED job giver what it would do:
# hungry, fed, and with metalEatingEnabled off. Everything it spawns is destroyed before it returns; the toggle is
# restored in a finally. NOT proven: the job driver's chew to completion (ticks), nor the dig fallback.
METAL_PROOF = NS + "RM_MetalEaterProof"


@suite.chain("metal_eater_seeks_its_metal")
def metal_eater_seeks_its_metal(t):
    with _comp(t, "a_hungry_eater_is_sent_to_the_metal_beside_it", toggle="metalEatingEnabled"):
        r = t.bridge_call("jawa/static_call", type=METAL_PROOF, method="ProofMetalEat", args="current")
        if not _live(t):
            return
        text = str((r or {}).get("result") or "(static_call returned no result: %r)" % (r,))
        kv = dict(re.findall(r"(\w+)=(\S+)", text))
        if text.startswith("ERROR") or "eater" not in kv:
            raise ExpectationFailed("ProofMetalEat: %s" % text)
        want = "RM_EatMetal|target=%s|" % kv.get("food")
        if not kv.get("hungry", "").startswith(want):
            raise ExpectationFailed("hungry %s beside %s got %s" % (kv.get("eater"), kv.get("food"), kv.get("hungry")))
        if kv.get("fed") != "none":
            raise ExpectationFailed("a fed eater still seeks metal: %s" % kv.get("fed"))
        if kv.get("off") != "none":
            raise ExpectationFailed("metalEatingEnabled off still seeks metal: %s" % kv.get("off"))


@suite.chain("mechanic_toggles")
def mechanic_toggles(t):
    with _comp(t, "control_absent_type_reads_absent", beyond_toggle=True):
        r = t.bridge_call("jawa/type_probe", typeName=ABSENT_TYPE)
        if _live(t) and (not isinstance(r, dict) or r.get("resolved") is not False):
            raise ExpectationFailed("sanity probe: an absent type did not read resolved=False: %r" % (r,))

    for field, types, defs in MECHANICS:
        # not independent: the control row above proves the type_probe instrument these rows read through
        with _comp(t, field.replace("Enabled", "").replace("Behavior", "") + "_wired_and_gated", toggle=field):
            bad = []
            for ty in types:
                r = t.bridge_call("jawa/type_probe", typeName=NS + ty)
                if not _live(t):
                    continue
                if not isinstance(r, dict) or r.get("success") is False:
                    raise ExpectationFailed("type_probe(%s) failed outright: %r" % (ty, r))
                if r.get("resolved") is not True:
                    bad.append("%s did not resolve" % ty)
            if defs:
                r = t.bridge_call("jawa/get_defs", defs=";".join(defs), fields="defName", limit=len(defs) + 2)
                if _live(t):
                    if not isinstance(r, dict) or r.get("success") is False:
                        raise ExpectationFailed("get_defs failed: %r" % (r,))
                    if r.get("notFound") or int(r.get("foundCount", 0)) != len(defs):
                        if r.get("notFound") and any(d.endswith("RSW_Ollopom") for d in defs):
                            import validation_core as _VC
                            st, _c, why = _VC.missing_def_verdict(
                                "mandrake.rsw.swbestiary", "mandrake.rm.creaturebehaviors", _VC.active_package_ids())
                            if st == "UNMEASURED":
                                _unmeasured(t, why)
                        bad.append("%s of %d carrier defs resolved; notFound=%r"
                                   % (r.get("foundCount"), len(defs), r.get("notFound")))
            if bad:
                raise ExpectationFailed("; ".join(bad))
            if not _live(t):
                continue
            old = _setting(t, "get", field).get("value")
            if old is None:
                raise ExpectationFailed("%s: get returned no value (field name wrong?)" % field)
            try:
                if not _setting(t, "set", field, "False").get("success"):
                    raise ExpectationFailed("%s: set False failed" % field)
                off = _setting(t, "get", field).get("value")
                if str(off).lower() != "false":
                    raise ExpectationFailed("%s: wrote False, read %r (the off arm does not take)" % (field, off))
            finally:
                _setting(t, "set", field, old)
            back = _setting(t, "get", field).get("value")
            if str(back).lower() != str(old).lower():
                raise ExpectationFailed("%s did not restore to %r (read %r)" % (field, old, back))

# ---------------------------------------------------------------- every Mod Settings field (2026-10-06)
# The settings class is the list: every `public static bool|int|float x = v;` in RM_CreatureBehaviorsMod.cs.
# A default written as a constant (`RM_TrackPool.DefaultCapacity`) is resolved from that class's `const` line.
import glob as _glob  # noqa: E402
import os as _os  # noqa: E402

_SRC_DIR = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "Source")
SETTING_FIELDS = {}                      # name -> (type, python default)
SETTINGS_PARSE_ERRORS = []


def _const(ref):
    cls, _, name = ref.rpartition(".")
    for path in _glob.glob(_os.path.join(_SRC_DIR, "**", cls + ".cs"), recursive=True):
        m = re.search(r"const\s+\w+\s+%s\s*=\s*([^;]+);" % re.escape(name), open(path, encoding="utf-8").read())
        if m:
            return m.group(1).strip()
    raise ValueError("cannot resolve %s" % ref)


try:
    _txt = open(_os.path.join(_SRC_DIR, "RM_CreatureBehaviorsMod.cs"), encoding="utf-8").read()
    for _m in re.finditer(r"public\s+static\s+(bool|int|float)\s+(\w+)\s*=\s*([^;]+);", _txt):
        _typ, _nm, _raw = _m.group(1), _m.group(2), _m.group(3).strip()
        if not re.match(r"^-?[\d.]+[fF]?$|^(true|false)$", _raw):
            _raw = _const(_raw)
        SETTING_FIELDS[_nm] = (_typ, (_raw == "true") if _typ == "bool" else
                               (int(_raw) if _typ == "int" else float(_raw.rstrip("fF"))))
except Exception as _ex:
    SETTINGS_PARSE_ERRORS.append(str(_ex))
BOOL_TOGGLES = sorted(n for n, (ty, _) in SETTING_FIELDS.items() if ty == "bool")
suite.toggles = sorted(set(suite.toggles) | set(BOOL_TOGGLES))


def _same_setting(name, live):
    typ, default = SETTING_FIELDS[name]
    if typ == "bool":
        return str(live).lower() == str(default).lower()
    try:
        return abs(float(live) - float(default)) < 1e-4
    except (TypeError, ValueError):
        return False


@suite.chain("settings")
def settings(t):
    """Every RM_CreatureBehaviorsSettings field answers by name at its shipped default (parsed from the C#), and
    every bool round-trips off/on and restores. The mechanic each switch gates is mechanic_toggles' and the
    per-mechanic chains' business; this chain only proves the screen and the fields are honest."""
    with _comp(t, "all_fields_at_shipped_defaults", beyond_toggle=True):
        if SETTINGS_PARSE_ERRORS or len(SETTING_FIELDS) < 80 or len(BOOL_TOGGLES) < 30:
            raise ExpectationFailed("settings source parse: %d fields / %d bools; errors %r"
                                    % (len(SETTING_FIELDS), len(BOOL_TOGGLES), SETTINGS_PARSE_ERRORS))
        wrong = {}
        for name in sorted(SETTING_FIELDS):
            r = _setting(t, "get", name)
            if _live(t) and not _same_setting(name, r.get("value")):
                wrong[name] = r.get("value")
        if _live(t) and wrong:
            raise ExpectationFailed("not at the shipped default (or unreachable by name): %r" % wrong)

    for name in BOOL_TOGGLES:
        # independent: each field sets its own value and restores it in a finally
        with _comp(t, "toggle_roundtrip_%s" % name, toggle=name, independent=True):
            flipped = not SETTING_FIELDS[name][1]
            try:
                _setting(t, "set", name, flipped)
                got = _setting(t, "get", name).get("value")
                if _live(t) and str(got).lower() != str(flipped).lower():
                    raise ExpectationFailed("%s did not take %r (reads %r)" % (name, flipped, got))
            finally:
                if t.session is not None:
                    t.session.call("jawa/mod_settings_field", typeName=SETTINGS, action="set", field=name,
                                   value=str(SETTING_FIELDS[name][1]))


WINCH_DEF = "RM_SalvageWinch"
WINCH_CHUNK = "ChunkSlagSteel"          # a wreck chunk: an item, not an auto-attackable map object
WINCH_DIST = 8                          # cells east of the winch; the shipped range is 15
WINCH_XML = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "TheSump", "Defs", "ThingDefs_Buildings",
                         "RM_SalvageWinch.xml")


def _winch_state(t):
    r = t.session.call("jawa/comp_read", thing=WINCH_DEF, comp="SalvageWinch", members="target,hooked,lastOutcome")
    return (r or {}).get("values") or {}


def _chunk_cell(t, chunk_id):
    things = (t.session.call("jawa/list_things", defName=WINCH_CHUNK, limit=50) or {}).get("things") or []
    hit = [x for x in things if x.get("id") == chunk_id]
    return (hit[0].get("x"), hit[0].get("z")) if hit else None


@suite.chain("salvage_winch_reel")
def salvage_winch_reel(t):
    """SHIP_TOW_LINE_1 (X-13/CB-9): the player hooks a wreck chunk with the winch's own "Hook salvage" button and the
    winch drags it home one cell per reel interval until it rests beside the winch. The hook goes through the gizmo and
    its targeter (jawa/targeter_pick: the targeter's own CanTarget and validator, as the player's click), never a field
    write. Red on 2026-11-26 before the fix: the targeter refused every item (TargetingParameters'
    mapObjectTargetsMustBeAutoAttackable default). Not proven here: corpses and downed beasts (the hook rules are fuzzed
    offline, selftest_creaturebehaviors_fuzz.py winch), the KeelHoist pairing (not wired)."""
    state = {}
    with _comp(t, "the_player_hooks_a_wreck_chunk", toggle="salvageWinchEnabled"):
        if t.session is None:
            raise RowDone
        t.clear_area(size=2 * WINCH_DIST + 10)
        x, z = t.anchor
        b = t.session.call("jawa/build_batch", ops="%s:%d,%d" % (WINCH_DEF, x, z), faction="PlayerColony")
        sp = t.session.call("jawa/spawn_batch", ops="%s:%d,%d" % (WINCH_CHUNK, x + WINCH_DIST, z))
        if not (b or {}).get("placed") or not (sp or {}).get("thingsPlaced"):
            _unmeasured(t, "the scene did not stage: winch %s, chunk %s" % (str(b)[:150], str(sp)[:150]))
        winch = ((t.session.call("jawa/list_things", defName=WINCH_DEF, limit=5) or {}).get("things") or [{}])[0].get("id")
        chunk = [c for c in ((t.session.call("jawa/list_things", defName=WINCH_CHUNK, limit=50) or {}).get("things") or [])
                 if (c.get("x"), c.get("z")) == (x + WINCH_DIST, z)]
        if not winch or not chunk:
            _unmeasured(t, "staged things not found: winch %r, chunk at %d,%d %r" % (winch, x + WINCH_DIST, z, chunk))
        state["chunk"] = chunk[0]["id"]
        t.session.call("rimworld/clear_selection")
        t.session.call("jawa/select_things", ids=winch)
        gz = (t.session.call("rimworld/list_selected_gizmos") or {}).get("gizmos") or []
        g = next((q for q in gz if str(q.get("label") or "") == "Hook salvage"), None)
        if g is None:
            raise ExpectationFailed("no Hook salvage button on the winch (saw %s)" % [q.get("label") for q in gz][:10])
        t.session.call("rimworld/execute_gizmo", gizmoId=g.get("gizmoId") or g.get("id"))
        pick = t.session.call("jawa/targeter_pick", x=x + WINCH_DIST, z=z, thing=state["chunk"])
        t.session.call("rimworld/clear_selection")
        got = _winch_state(t).get("target") or ""
        if state["chunk"] not in got:
            raise ExpectationFailed("the winch did not take the chunk %s: target %r; targeter %s"
                                    % (state["chunk"], got, str(pick)[:300]))
        state["hooked"] = True
    with _comp(t, "the_winch_drags_it_home_a_cell_per_interval", toggle="salvageWinchEnabled"):
        if t.session is None:
            raise RowDone
        if not state.get("hooked"):
            _unmeasured(t, "nothing was hooked, so there is no reel to watch")
        r = t.session.call("jawa/static_call", type=NS + "RM_CompSalvageWinch", method="get_ReelIntervalTicks", args="")
        try:
            interval = int(str((r or {}).get("result")))
        except ValueError:
            _unmeasured(t, "reel interval unreadable: %r" % (r,))
        x, z = t.anchor
        path = [_chunk_cell(t, state["chunk"])]
        for _ in range(WINCH_DIST + 2):
            t.wait_ticks(interval + 1)
            path.append(_chunk_cell(t, state["chunk"]))
            if _winch_state(t).get("lastOutcome") not in ("hooked", ""):
                break
        steps = [a[0] - b[0] for a, b in zip(path, path[1:]) if a and b]
        end = _winch_state(t)
        if None in path:
            raise ExpectationFailed("the chunk was lost on the way: %r" % path)
        with open(WINCH_XML, encoding="utf-8") as f:
            m = re.search(r"<size>\(\s*(\d+)\s*,", f.read())
        if not m:
            _unmeasured(t, "the winch's size is unreadable in %s" % WINCH_XML)
        beside = x + int(m.group(1)) // 2 + 1        # first cell east of the winch's footprint (rot north)
        if end.get("lastOutcome") != "arrived" or path[-1] != (beside, z):
            raise ExpectationFailed("the chunk did not come to rest beside the winch (%d,%d): path %r, winch %r"
                                    % (beside, z, path, end))
        if any(st not in (0, 1) for st in steps) or max(steps or [0]) != 1:
            raise ExpectationFailed("not one cell per interval toward the winch: steps %r (path %r)" % (steps, path))


# Every def this mod ships is loaded and its label is what its XML says (NORTHSTAR_PARTIAL_GAPS_FILL_1;
# the shared engine's own defs). The Defs/ parse is the list, so a def added later is covered with no edit here.
from modcheck import shipped_defs  # noqa: E402
shipped_defs.add_chain(suite, __file__, sanity=('RM_PincerCrush', 'RM_Mirage'), min_count=35)
