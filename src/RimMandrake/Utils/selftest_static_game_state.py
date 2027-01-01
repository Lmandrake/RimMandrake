#!/usr/bin/env python3
"""Ratchet: no NEW static field holding per-game state in the ratchet-experiment mods' C#.

Lesson (skills/rimworld-modding/references/csharp-and-loading.md): a static
(session-wide) table keyed by thing/pawn ids breaks across save/fixture reloads, because a reload re-issues the
same ids at the same tick, so "already handled" entries from the old load refuse the new map. RimWorld does NOT
run MapComponent.MapRemoved on a game reload (MemoryUtility.ClearAllMapsAndWorld just nulls Map fields); it runs
Game.Dispose -> Map.Dispose. So a static table is only safe if it is keyed by an object REFERENCE (Map, Pawn,
Gravship: a new object per load), weak (ConditionalWeakTable), pruned against Find.Maps, or guarded by a
`Current.Game` identity check.

Every static field in GimmeSomeSlack, FlowWorks, Pyrelands, PyrelandsMechanics and the JawaBench companion whose
type can hold per-game state must be listed in REVIEWED below with the reason it is safe. A new one fails until
someone reads it and decides (move it to a MapComponent/GameComponent, or add the guard, then list it). A listed
field that no longer exists fails too, so the list stays a census rather than a graveyard.

Census: Transient/experiment_2026-10-14/static_state_audit.md.   python3 <this file>
"""
from __future__ import annotations

import os
import re
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
ROOTS = [
    "src/RimMandrake/GimmeSomeSlack",
    "src/RimMandrake/FlowWorks",
    "src/RimMandrake/Pyrelands",
    "src/RimUtinni/PyrelandsMechanics",
    "src/RimMandrake/bridgetools/JawaBench.BridgeTools",
]
SKIP_DIRS = {"obj", "bin", "SelfTest"}

# A static FIELD declaration (not a method/property/const): `... static [readonly] <type> <name> (=|;)`
# a generic type may hold a tuple "(" but never a method name's "(" (a static method with a default argument is no field)
FIELD = re.compile(r"^[ \t]*(?:\[[^\]]*\]\s*)*(?:(?:private|internal|public|protected)\s+)*static\s+(?:readonly\s+|volatile\s+)*"
                   r"(?P<type>[A-Za-z_][\w.]*(?:<(?:[^=;({}\r\n]|(?<!\w)\()*>)?(?:\[\])?)\s+(?P<names>\w+(?:\s*,\s*\w+)*)\s*(?:=|;)", re.MULTILINE)
PER_GAME_KEY = r"(?:(?:int|long|Thing|Pawn|Map|Ideo|Faction|Game|Region|Gravship)\b|\()"
COLLECTION = re.compile(r"^(?:[\w.]*\.)?(?:Dictionary|HashSet|List|Queue|SortedDictionary|SortedSet|Stack)<\s*" + PER_GAME_KEY)
OBJECT = re.compile(r"^(?:Map|Pawn|Thing|Game|Gravship|Ideo|Faction|RM_MapComponent_\w+|MapComponent_\w+)$")
WEAK = re.compile(r"ConditionalWeakTable<")
TICKNAME = re.compile(r"(?i)tick$")

# relpath::field -> why it is safe across a game reload. Read the code before adding a line here.
REVIEWED = {
    # JawaBench, reviewed 2027-01-01 (RIMMANDRAKE_WALK_STATIONS_CARRY_BUTTONS_TO_START_AND_TO_RESET)
    "src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchStationReset.cs::Loose": "the things a reset holds while it runs: cleared at its start and its end, and by Forget on a load or another game",
    # JawaBench, reviewed 2026-12-31 (RIMMANDRAKE_THE_FIRST_TOUR_SEVERAL_MODS_WALKS_IN_ONE_GAME)
    "src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchMapRest.cs::_view": "set at the start of every tick while the rest is on for the loaded game (a WeakReference to that game is compared with Current.Game first); null at once when another game is loaded, when the rest goes off and on a fault",
    # JawaBench, reviewed 2026-12-31 (RIMMANDRAKE_ADD_A_NEXT_STATION_CLICK_TO_EVERY_WALK)
    "src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchStationPosts.cs::Spots": "cleared by Refresh when the game object, the map or the signs change; keys are station numbers, values screen places, no Map or Thing reference",
    "src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchStationPosts.cs::SignBoxes": "cleared at the start of every frame that draws the posts; keys are station numbers, values screen rectangles of that frame",
    # FlowWorks, reviewed 2026-11-22 (RIMMANDRAKE_GUARD_STATIC_GAME_STATE_THREE_NEW_CACHES_UNREVIEWED)
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_RaiderFetchFallen.cs::fetchLips": "cleared on every Game.FinalizeInit (new game or load) by RM_Patch_GameInit_FetchFallenMemos; keys are this game's thingIDNumbers, values a tick and a cell, no Map or Thing reference",
    "src/RimMandrake/FlowWorks/Source/Pits/Drawbridge/RM_DrawbridgeRaid.cs::winchAttacks": "cleared on every Game.FinalizeInit (new game or load) by RM_Patch_GameInit_DrawbridgeRaidMemos; keys are this game's thingIDNumbers, values a bridge record id and a tick, no Map or Thing reference",
    # FlowWorks and JawaBench, reviewed 2026-11-26 (RIMMANDRAKE_CLEAN_NIGHTLY_SWEEP_ONCE_THEN_RED_RINGS)
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_RaiderFetchFallen.cs::refusedLifts": "cleared with fetchLips by ClearMemos on every Game.FinalizeInit (new game or load); keys are this game's thingIDNumbers, values a tick, no Map or Thing reference",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_PitAccess.cs::actor": "[ThreadStatic], set by RM_Patch_HaulDupeReach's wrapped initAction for one CheckForGetOpportunityDuplicate toil call and put back to its prior value in that wrapper's finally, so it never outlives the call (RIMMANDRAKE_VETO_DUPLICATE_PICKUP_ACROSS_SEALED_PIT_DROPS_HAUL, 2026-11-28)",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_PitPrisonCare.cs::prisoner": "[ThreadStatic], set by the Prefix for one WorkGiver JobOnThing call and restored by its Harmony FINALIZER, so it never outlives the call",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_PitRecovery.cs::pawn": "set by the Prefix for one TryFindBestPawnStandCell call and nulled by its Postfix; the Prefix nulls it first, so a search that threw leaves at most one stale Pawn that Filtering compares by reference, never equal to a new game's pawn",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_PitRecovery.cs::eng": "with pawn: set and nulled by the same Prefix/Postfix pair, read only while pawn == the call's forPawn",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_SubmergeDraw.cs::wetPawns": "thingIDNumbers rewritten on every draw of a pawn (RenderPawnAt and PawnRenderTree.Draw add or remove her id); a reused id after a reload can skip the far-zoom atlas for one frame until her first draw rewrites it (cosmetic, self-correcting)",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_SubmergeDraw.cs::meshSpans": "keyed by Unity Mesh instance id (MeshPool's shared planes, which outlive a game); holds mesh geometry, no game reference",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_SubmergeDraw.cs::textureRows": "keyed by Unity Texture instance id; holds the texture's drawn rows, no game reference",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_SubmergeDraw.cs::cutTris": "mesh-building scratch list, cleared at the start of every cut build; holds triangle indices, no game ids",
    "src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCalmProfile.cs::WeatherLockIds": "saved uniqueIDs of the WeatherController conditions the armed calm made, kept across a load on purpose so the re-arm adopts its own saved condition (Steve3 2026-12-15); read only through OwnsWeather while S.Armed and the lease runs, never forgotten in the process (a save made while armed brings them back on any later load; the next arm adopts one and ends the rest); grows by one id per weather arm",
    "src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCalmProfile.cs::_known": "rebuilt by Watch over explicit scope maps on every arm and re-arm; Spawned reads only while S.Armed, ReferenceEquals(S.Game,Current.Game) and map belongs to scope; reused IDs never identify another game's objects",
    "src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCalmProfile.cs::_scopeMaps": "actual map references selected at Arm; Frame calls S.Tick(Current.Game) before WeatherScope/WatchWeather and re-resolves scope after load, while Spawned checks the same Game identity; retained old references are not used to control a new Game",
    "src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCalmProfile.cs::_scopeMapIds": "explicit profile target IDs only; re-resolved strictly over Find.Maps at each re-arm before any application, used by Spawned only with S.Game identity guard, and otherwise returned as diagnostic scope",
    "src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchPatchSwitch.cs::PatchCounted": "keys are method handles (process-wide, Harmony patches outlive a game); no game reference",
    "src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSceneTick.cs::RunMap": "read only by Gone(), after SameGame() checks RunGame == Current.Game, and then compared by Find.Maps.Contains; overwritten by every Take",
    # JawaBench, reviewed 2026-12-10 (RIMMANDRAKE_FIX_TIP_CHECK_RED_C9AEBEF8)
    "src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchRangeTools.cs::rangeGame": "the Game guard itself: RangeActive pins only while ReferenceEquals(rangeGame, Current.Game), so a reload's new Game reads unpinned; set by arm, nulled by release (until then it holds the old Game in memory, test range only)",
    # FlowWorks, reviewed 2026-10-31 (SELFTEST_SWEEP_FIX_FOUR_REDS_REMAIN)
    "src/RimMandrake/FlowWorks/Source/Hose/HosePorts.cs::sideIds": "scratch list of ints, cleared at its only use (line 190) on the main thread; no game reference",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_WallReach.cs::kindMap": "set by KindFn immediately before each read and nulled by KindFnDone; never read without a fresh KindFn",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_WallReach.cs::kindEx": "set by KindFn immediately before each read and nulled by KindFnDone; never read without a fresh KindFn",
    # FlowWorks, reviewed 2026-11-05 (helper: six reds triage)
    "src/RimMandrake/FlowWorks/Source/Hose/HoseReplanQueue.cs::MaxStartsPerTick": "tuning constant (never written in play), no game reference",
    "src/RimMandrake/FlowWorks/Source/Hose/HoseReplanQueue.cs::quotaTick": "per-tick quota dedupe; resets whenever tick != quotaTick, ResetQuota() on replay start; a reload landing on the same tick number costs one partial quota, harmless",
    "src/RimMandrake/FlowWorks/Source/Quarry/RM_PlacerWorks.cs::jobPawn": "bridge-probe handle; every use is guarded by Spawned and Map == the probed map, cleared by the probe's teardown",
    "src/RimMandrake/FlowWorks/Source/Quarry/RM_PlacerWorks.cs::jobSpot": "bridge-probe handle; every use is guarded by Spawned and Map == the probed map, cleared by the probe's teardown",
    "src/RimMandrake/FlowWorks/Source/Rivers/RM_RiverWorksProof.cs::sweptWalker": "bridge-probe handle (live_swept_pawn_repaths.py); every use is guarded by Spawned and Map == the current map, cleared by the probe's clean",
    "src/RimMandrake/FlowWorks/Source/Quarry/RM_PlacerWorks.cs::jobAlready": "bridge-probe snapshot, rebuilt on each jobstart and nulled at teardown; only read when jobSpot is spawned on the probed map",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_PitLipOcclusion.cs::artPieces": "render mesh cache keyed by piece int, no game reference; cleared when alpha changes or past 4096 entries",
    # GimmeSomeSlack
    "src/RimMandrake/GimmeSomeSlack/Source/SectionLayer_RM_MessyCords.cs::PrintedVariants": "keyed by strand VARIANT index, a probe counter, not game ids",
    "src/RimMandrake/GimmeSomeSlack/Source/Aerial/CompAerialAnchor.cs::aboardCacheFor": "Gravship reference: a reload makes a new Gravship, so the id set is rebuilt",
    "src/RimMandrake/GimmeSomeSlack/Source/Aerial/CompAerialAnchor.cs::aboardCache": "rebuilt whenever aboardCacheFor != Current.Game.Gravship",
    "src/RimMandrake/GimmeSomeSlack/Source/Aerial/CompAerialAnchor.cs::groundedMessageTick": "one-message-per-launch dedupe; a launch at the exact reload tick loses one message (cosmetic, accepted)",
    "src/RimMandrake/GimmeSomeSlack/Source/GimmeSomeSlackProbe.cs::sameFrameWall": "bridge-probe handle to the one test wall; every use is guarded by Spawned and Map == the map being probed, so a Thing left by a prior game is never touched, and it is overwritten on the next spawn",
    # FlowWorks
    "src/RimMandrake/FlowWorks/Source/Hose/HoseCarry.cs::Default": "the carry state machine's constant transition table (tuple key of enums)",
    "src/RimMandrake/FlowWorks/Source/Hose/HoseRelay.cs::NoFeeders": "a shared empty readonly sentinel",
    "src/RimMandrake/FlowWorks/Source/Hose/RM_MapComponent_Hoses.cs::NoJoints": "a shared empty readonly sentinel",
    "src/RimMandrake/FlowWorks/Source/Hose/RM_MapComponent_Hoses.cs::RibbonTr": "mesh-building scratch list (triangle indices), cleared at the start of every build; holds no game ids across builds",
    "src/RimMandrake/FlowWorks/Source/Hose/HoseTickWatch.cs::worstTick": "diagnostic only: the tick number of the worst frame since the last Read; reset by Read, never gates behaviour",
    "src/RimMandrake/FlowWorks/Source/Hose/RM_MapComponent_Hoses.cs::shadowPool": "Material pool keyed by a colour/alpha hash, not game ids",
    "src/RimMandrake/FlowWorks/Source/LiquidTypes/RM_LiquidBottleUtility.cs::searchCacheTick": "with searchCache: the cache is cleared whenever the tick differs from searchCacheTick, so a reload (a different tick) rebuilds it before any read",
    "src/RimMandrake/FlowWorks/Source/RM_LiquidFire.cs::shoveScratch": "per-call scratch list, cleared at the start and again at the end of the one method that fills it, so it never holds a Pawn past the call",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_SuperdeepTrap.cs::regionCache": "cleared every tick and each entry checks ReferenceEquals(e.map, p.Map)",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_SuperdeepTrap.cs::regionCacheTick": "with regionCache",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_SuperdeepTrap.cs::lastReroute": "cleared when Current.Game changes (rerouteGame); now < last reads as expired",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_SuperdeepTrap.cs::rerouteGame": "the Game guard for lastReroute",
    # RIMMANDRAKE_PROVE_LIT_CHEMFUEL_BLAST_THROWS_WITH_KNOCKBACK (2026-11-27)
    "src/RimMandrake/FlowWorks/Source/RM_LiquidFire.cs::blastsGame": "the Game guard for RM_IgnitionBlasts.blasts (cleared when Current.Game changes; entries hold a map uniqueID, a cell and a tick, no Map reference; an entry outside its 60-tick window is dropped unfired)",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_SuperdeepTrap.cs::walker": "[ThreadStatic], set only for the length of one Pawn_PathFollower.StartPath call and restored by its Finalizer; WalkerAt also requires w.Spawned && w.Map == map",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_PitPathing.cs::grids": "Map reference; PruneDeadMaps drops keys not in Find.Maps",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_PitPathing.cs::ladderGrids": "Map reference; dead maps pruned on each new-map miss",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_PitPathing.cs::entryCache": "key carries the Map reference; cleared every tick",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_PitPathing.cs::entryCacheTick": "with entryCache",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_CliffMask.cs::masks": "Map reference; released by PathFinderMapData.Dispose, which Game.Dispose -> Map.Dispose runs on reload",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_CliffMask.cs::notedPawn": "prefix->postfix hand-off inside one call",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_PitRooms.cs::floodMap": "set at the start of each flood; compared by reference",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_PitRooms.cs::sweepMap": "compared by reference; a new map re-sweeps",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_PitStepCost.cs::current": "prefix/postfix __state hand-off inside one call",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_PitDepthDraw.cs::cachedMap": "reference cache; a new map re-reads its component",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_PitDepthDraw.cs::cachedComp": "with cachedMap",
    "src/RimMandrake/FlowWorks/Source/RM_Patch_SuperdeepShooting.cs::cachedMap": "reference cache; Forget on MapRemoved",
    "src/RimMandrake/FlowWorks/Source/RM_Patch_SuperdeepShooting.cs::cachedEngine": "with cachedMap",
    "src/RimMandrake/FlowWorks/Source/RM_DigDiscovery.cs::poolMap": "ReferenceEquals(map, poolMap) gate",
    "src/RimMandrake/FlowWorks/Source/RM_DigDiscovery.cs::poolTick": "with poolMap",
    "src/RimMandrake/FlowWorks/Source/RM_PitExposure.cs::charityCache": "Ideo reference + same-tick gate; bounded at 64 so dead games' Ideos do not pile up",
    "src/RimMandrake/FlowWorks/Source/Machinery/RM_LiquidNet.cs::states": "Map reference; dead maps pruned on each new-map miss",
    "src/RimMandrake/FlowWorks/Source/Machinery/RM_LiquidNet.cs::rotations": "Map reference; dead maps pruned on each new-map miss",
    "src/RimMandrake/FlowWorks/Source/Machinery/RM_LiquidNet.cs::byMap": "Map reference; dead maps pruned on each new-map miss",
    # FlowWorks, reviewed 2026-10-20 (SELFTEST_SWEEP_FIX_FOUR_REDS_REMAIN) against the code at 96651215f
    "src/RimMandrake/FlowWorks/Source/MapControls/RM_MapControls.cs::scratch": "per-call scratch list, cleared before it is filled and again before each method returns",
    "src/RimMandrake/FlowWorks/Source/MapControls/RM_MapControls.cs::edgeCacheMap": "Map reference: a reload makes new Map objects, so `map == edgeCacheMap` misses and the cache rebuilds",
    "src/RimMandrake/FlowWorks/Source/MapControls/RM_MapControls.cs::edgeCacheTick": "only read together with edgeCacheMap's reference identity",
    "src/RimMandrake/FlowWorks/Source/Pits/Suspension/RM_MapComponent_SuspensionBridges.cs::bandGame": "the Current.Game guard itself: BandTotal is zeroed when Current.Game changes (SetBand and PostLoadInit both call BandForThisGame)",
    "src/RimMandrake/FlowWorks/Source/RM_SlimeSlip.cs::slips": "proof-surface census only (ProofReport); never gates play, and every proof passes 'reset' first",
    "src/RimMandrake/FlowWorks/Source/RM_SlimeSlip.cs::climbSlips": "with slips: proof census only, cleared by ProofReport('reset')",
    "src/RimMandrake/FlowWorks/Source/RM_TrenchCover.cs::castCandidateOccupant": "ThreadStatic, set in a Harmony prefix and restored in the finalizer of the same CastPositionPreference call",
    "src/RimMandrake/FlowWorks/Source/RM_TrenchCover.cs::searching": "ThreadStatic, set in TryFindCastPosition's prefix and restored in its finalizer: null outside the call",
    "src/RimMandrake/FlowWorks/Source/RM_WaterBodyMendGame.cs::ctxMap": "ThreadStatic, set by the prefix of the one method whose transpiled call reads it, so a stale value is always overwritten before any read",
    "src/RimMandrake/FlowWorks/Source/Sprinklers/RM_MapComponent_Sprinklers.cs::cachedMap": "one-slot cache hit only on Map reference identity",
    "src/RimMandrake/FlowWorks/Source/Sprinklers/RM_MapComponent_Sprinklers.cs::cachedComp": "hit only when cachedComp.map == the asked Map reference",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_PitPathing.cs::ladderScratch": "per-call scratch: AllLadders clears it before filling",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_TrenchStride.cs::runsByMap": "Map reference; maps gone from Find.Maps pruned on a miss, and Release drops it at PathFinderMapData.Dispose",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_TrenchStride.cs::masks": "Map reference; freed and removed at PathFinderMapData.Dispose (Game.Dispose -> Map.Dispose on every load)",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_TrenchStride.cs::notedPawn": "one-shot hand-off: ParameterizePathJob's prefix sets it for each path job and Swap nulls it on use",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_WallClimb.cs::lastTry": "cleared by RM_WallClimbMemo.ClearAll at every Game.FinalizeInit and whenever the tick goes back; MemoExpired spends a later stamp",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_WallClimb.cs::pending": "Pawn reference; cleared by RM_WallClimbMemo.ClearAll at every Game.FinalizeInit, unspawned pawns pruned",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_WallClimb.cs::lastPlan": "cleared by RM_WallClimbMemo.ClearAll at every Game.FinalizeInit and whenever the tick goes back",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_WallClimb.cs::pruneScratch": "per-call scratch, cleared before and after PrunePending fills it",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_WallClimb.cs::byMap": "disposed and cleared by RM_WallClimbMemo.ClearAll at every Game.FinalizeInit; a grid also expires after 250 ticks",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_WallClimb.cs::lastSeenTick": "the time-went-back detector itself; reset by ClearAll at every Game.FinalizeInit",
    "src/RimMandrake/FlowWorks/Source/Swimming/RM_Swim.cs::profiles": "a 60-tick cache with a now >= stamp guard: at worst one second of a recomputable swim profile, never saved state",
    "src/RimMandrake/FlowWorks/Source/Swimming/RM_Swim.cs::lastDrownMsg": "a 2500-tick message dedupe with a tick >= last guard: a stamp from a later save never mutes the warning",
    "src/RimMandrake/FlowWorks/Source/Swimming/RM_Swim.cs::lastWarn": "written and never read (dead store), so it gates nothing",
    "src/RimMandrake/FlowWorks/Source/Swimming/RM_Swim.cs::shoreJob": "a hit needs the pawn's CURRENT job to carry the stored job loadID, which after a load is only the same saved shore job",
    "src/RimMandrake/FlowWorks/Source/Swimming/RM_Swim.cs::grids": "Map reference; maps gone from Find.Maps disposed and removed by PruneDeadMaps",
    "src/RimMandrake/FlowWorks/Source/Thirst/RM_ThirstContainers.cs::cache": "a 250-tick map-level bottle count with a now >= stamp guard: at worst ~4 s of a stale count gating an optional fill job, then recounted",
    "src/RimMandrake/FlowWorks/Source/Thirst/RM_ThirstUtility.cs::noTerrainUntil": "cleared when Current.Game changes (marksGame weak reference)",
    "src/RimMandrake/FlowWorks/Source/Thirst/RM_ThirstWaterSources.cs::cache": "cleared when Current.Game changes (cacheGame weak reference)",
    # FlowWorks, reviewed 2026-10-22 against the code at 36d07dde2 (flowworks offline verify)
    "src/RimMandrake/FlowWorks/Source/Hose/HosePorts.cs::rawThings": "main-thread scratch list, cleared at the start of every RawFind before use and never read between calls; it only keeps its last few Things referenced until the next call (bounded, no state read across maps or saves)",
    "src/RimMandrake/FlowWorks/Source/RM_LevelPour.cs::seenScratch": "[ThreadStatic] set of int cell indexes, Clear()ed before every walk; carries no game ids between calls",
    "src/RimMandrake/FlowWorks/Source/RM_LevelPour.cs::queueScratch": "[ThreadStatic] queue of int cell indexes, Clear()ed before every walk; carries no game ids between calls",
    "src/RimMandrake/FlowWorks/Source/Machinery/RM_MachinerySettings.cs::toggleRowsCache": "rows derived from loaded defs, which never change within a process; identical for every game",
    "src/RimMandrake/FlowWorks/Source/Sheet/RM_MapComponent_Sheet.cs::anyWetGame": "the guard itself: anyWet is zeroed whenever Current.Game differs from anyWetGame",
    "src/RimMandrake/FlowWorks/Source/Sheet/SectionLayer_RMSheetWater.cs::byFluid": "material cache keyed by FluidDef and tier (def data, not game ids); identical for every game",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_RaiderTrench.cs::workEnds": "diagnostic counters keyed by pawn id, capped at 256 and cleared by ClearMemos on every game load",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_WallReach.cs::goalScratch": "scratch list cleared and refilled inside each call before use; holds nothing between calls",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_WallReach.cs::edgeScratch": "scratch list cleared at the start of each call before use; holds nothing between calls",
    # Pyrelands
    "src/RimMandrake/Pyrelands/Source/CompFurnaceWarmthAura.cs::byMap": "cleared when Current.Game changes (ownerGame); dead maps pruned on Register",
    "src/RimMandrake/Pyrelands/Source/CompFurnaceWarmthAura.cs::ownerGame": "the Game guard for byMap",
    "src/RimMandrake/Pyrelands/Source/PyrelandsAshField.cs::lastMap": "reference cache, re-read when the map or its component changes",
    "src/RimMandrake/Pyrelands/Source/PyrelandsAshField.cs::lastComp": "with lastMap",
    "src/RimMandrake/Pyrelands/Source/CompWithersUnderRoof.cs::cache": "graphic cache keyed by (Graphic, look stage): Graphic objects are GraphicDatabase assets that outlive games; a pure function of its key, no game ids",
    # FlowWorks, triaged by STATIC_STATE_FIX_RELOAD_TICK_MEMOS (2026-10-26)
    "src/RimMandrake/FlowWorks/Source/Machinery/RM_PipeStraightVariantsDraw.cs::mats": "material cache keyed by (Texture2D, Material) asset objects, never game ids; assets outlive games",
    "src/RimMandrake/FlowWorks/Source/Machinery/RM_PipeAtPitDraw.cs::shaded": "material cache keyed by (Material asset, shade step), never game ids; assets outlive games (pipe_follows_pit_floor_and_wall picture)",
    "src/RimMandrake/FlowWorks/Source/Rivers/RM_Weir.cs::foam": "material cache keyed by frame/variant/alpha; pure function of its key",
    "src/RimMandrake/FlowWorks/Source/RM_Shovels.cs::cacheTick": "per-pawn-per-tick FindShovelFor memo, invalidated when cacheGame != Current.Game",
    "src/RimMandrake/FlowWorks/Source/RM_Shovels.cs::cacheFound": "with cacheTick; also re-checked Spawned and on the pawn's map before reuse",
    "src/RimMandrake/FlowWorks/Source/RM_Shovels.cs::cacheGame": "the Game guard for the FindShovelFor memo",
    "src/RimMandrake/FlowWorks/Source/WorkGiver_FillInCanal.cs::cacheTick": "per-pawn-per-tick HasMaterial memo, invalidated when cacheGame != Current.Game",
    "src/RimMandrake/FlowWorks/Source/WorkGiver_FillInCanal.cs::cacheGame": "the Game guard for the HasMaterial memo",
    # JawaBench companion
    "src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCalm.cs::_armTick": "ArmTick reports the stamp only while the weak reference to its armed game matches Current.Game",
    "src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCalm.cs::_known": "SpawnPost only uses it while QuietBlock.Active matches Current.Game; Apply rebuilds it before arming a new lease",
    "src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCalm.cs::_letterMap": "Restore only uses the same map object while it belongs to Find.Maps, then clears the map and letter references",
    "src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchHealth.cs::_lastFrameGame": "previous ready game's identity for the frame histogram; an interval is added only when both frames saw the same non-null game",
    "src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchStallProbe.cs::CurTick": "game tick the main thread entered the current TickList on; rewritten by every Enter (TlPre) before CurTickList is set, and read only while CurTickList is non-null, which the TlFin Harmony FINALIZER clears on every exit, so a stale value from another game is never reported (BRIDGE_STALL_DIAGNOSTIC_1)",
    "src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCondProbes.cs::FwCache": "reflection delegates per map uniqueID; its only reader FwFor returns an entry only when ReferenceEquals(entry.Comp, the map's live RM_MapComponent_Excavation), else rebinds and overwrites, so another game's comp is never read; an old game's comp stays referenced until that id is probed again, a bounded leak (STALLPROBE_CURTICK_FIX_ONE_RED_LINE)",
    "src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchGameCompTiming.cs::ArmedAtTick": "diagnostic stamp of the game tick at arm, reset by every Install and only reported; spans a reload on purpose (loadsSeen says so)",
    "src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchMapCompTiming.cs::Target": "Map compared by reference only while a timing run is armed; set at arm, nulled at end, and a reload makes a new Map",
    "src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchThingTickTiming.cs::Target": "Map compared by reference only while a timing run is armed; set at arm, nulled at end, and a reload makes a new Map",
    "src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchThingTickTiming.cs::Spikes": "def names, thing ids and ticks of one timing run (strings and ints, no game objects); cleared at arm, read at the end of the same run",
    "src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchRandTrace.cs::AnchorTick": "set by Begin at each scene run's random write-back, after that run's save load; cleared by every arm",
    "src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchRandTrace.cs::_curTick": "set from the live TickManager at every Enter and at Begin; never read before one of them in a window",
    "src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchRandTrace.cs::_hookedInTick": "zeroed at every Enter; read only at the Exit of the same tick",
    "src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchRandTrace.cs::_reseedsInTick": "zeroed at every Enter; read only at the Exit of the same tick",
    "src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchVitals.cs::Critical": "caller-armed ids; a fixture reload re-issues the same ids, which is what the caller means",
    "src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchVitals.cs::Specimens": "re-resolved by id in EnsureEpoch when the Game changes",
    "src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchVitals.cs::_specimenLost": "cleared with the specimen re-resolve in EnsureEpoch",
    "src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchVitals.cs::SpecimensUnresolved": "re-resolved in EnsureEpoch",
    "src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchVitals.cs::Prev": "nulled in EnsureEpoch",
    "src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchVitals.cs::_threats": "cleared in EnsureEpoch",
    "src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSceneTick.cs::RunGame": "the Game a scene run was armed in, set at each arm and only ever compared by reference with Current.Game: a replaced game ends the run as `epoch`",
    "src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchVitals.cs::LastSampleTick": "diagnostic stamp, re-written each sample",
    "src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchAwareness.cs::Open": "keyed by our own monotonic context ids, never game ids",
    # FlowWorks, GimmeSomeSlack, Pyrelands, reviewed 2026-11-15 (RIMMANDRAKE_DRAIN_NIGHTLY_REDS_WHILE_PIPELINE_SLEEPS)
    "src/RimMandrake/FlowWorks/Source/Machinery/RM_LiquidTheft.cs::actor": "[ThreadStatic] scope value: set by the using-scope's constructor and restored to the previous actor in Dispose on every exit",
    "src/RimMandrake/FlowWorks/Source/Machinery/RM_WreckedLinksProof.cs::shown": "dev capture staging (jawa/static_call only); dropped, never destroyed, when Current.Game differs from shownGame",
    "src/RimMandrake/FlowWorks/Source/Machinery/RM_WreckedLinksProof.cs::shownGame": "the shown list's own Game guard",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_PitEdgePlacement.cs::depths": "scratch list of ints, cleared at its only use and read in the same call; no game reference",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_PitFloorGround.cs::cache": "keyed by TerrainDef pairs: defs live for the session, the merged affordance lists hold defs only",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_SubmergeDraw.cs::covers": "Material cache keyed by a numeric look key; holds no game object",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_SubmergeDraw.cs::ctxThing": "print-split context: nulled by Begin and End around each TakePrintFrom, read only between them and only while Spawned",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_SubmergeDraw.cs::rtThing": "realtime-draw context: written by the prefix that sets rtOn immediately before the draw that reads it; never read without a fresh write",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_SubmergeDraw.cs::sliceMeshes": "Mesh cache keyed by a numeric size key; holds no game object",
    "src/RimMandrake/FlowWorks/Source/RM_LiquidCoating.cs::wading": "cleared when Current.Game changes (wadingGame weak reference), checked by Tick and ProofReport before any read",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_SubmergeDraw.cs::tintedOverlays": "Material cache keyed by a numeric look key; holds no game object",
    "src/RimMandrake/FlowWorks/Source/Superdeep/RM_SubmergeDraw.cs::underSheet": "Material cache keyed by a liquid id; holds no game object",
    "src/RimMandrake/FlowWorks/Source/Thirst/RM_ThirstUtility.cs::drinkableCells": "keyed by map.uniqueID but each entry holds a WeakReference<Map> and is used only when it is the same Map (ids repeat across games)",
    "src/RimMandrake/GimmeSomeSlack/Source/Aerial/RM_LiveWirePathCost.cs::byMap": "map ids repeat across games: cleared by GssSessionReset (Aerial.RM_LiveWirePathCost.Clear())",
    "src/RimMandrake/GimmeSomeSlack/Source/CordUnderLiquid.cs::faded": "Material cache keyed by a numeric alpha-step key; holds no game object",
    "src/RimMandrake/GimmeSomeSlack/Source/Core/CordBuilder.cs::noIncidentEnds": "a shared empty sentinel list, never added to; no game reference",
    "src/RimMandrake/GimmeSomeSlack/Source/Core/CordBuilder.cs::pileBootTags": "string cache keyed by (PileArt, boot): art values, no game object",
    "src/RimMandrake/GimmeSomeSlack/Source/GimmeSomeSlackProbe.cs::sameFrameMap": "nulled with sameFrameWall by ResetSameFrame (GssSessionReset), and compared by reference only with a Spawned wall",
}

# The fixes this test was written for (Transient/experiment_2026-10-14/static_state_audit.md): each must stay fixed.
REGRESSIONS = [
    ("src/RimMandrake/Pyrelands/Source/RM_JobGiver_BurrowOnFire.cs", r"static\s+readonly\s+Dictionary<int,\s*int>\s+lastTimeout", False,
     "burrow timeout table is static again (it must live on MapComponent_BurnLine)"),
    ("src/RimMandrake/Pyrelands/Source/MapComponent_BurnLine.cs", r"private readonly Dictionary<int, int> lastBurrowTimeout", True,
     "MapComponent_BurnLine lost its per-map burrow timeout table"),
    ("src/RimMandrake/FlowWorks/Source/Superdeep/RM_SuperdeepTrap.cs", r"now < last \|\| now - last >= RerouteCooldown", True,
     "reroute cooldown no longer treats now < last (an earlier save) as expired"),
    ("src/RimMandrake/FlowWorks/Source/RM_Shovels.cs", r"cacheGame == Current\.Game && cachePawn == pawn\.thingIDNumber", True,
     "FindShovelFor's tick memo lost its Current.Game guard (a reload replays pawn ids at the same tick)"),
    ("src/RimMandrake/FlowWorks/Source/WorkGiver_FillInCanal.cs", r"cacheGame != Current\.Game \|\| cachePawn != pawn\.thingIDNumber", True,
     "HasMaterial's tick memo lost its Current.Game guard (a reload replays pawn ids at the same tick)"),
    ("src/RimMandrake/FlowWorks/Source/Superdeep/RM_SuperdeepTrap.cs", r"!ReferenceEquals\(rerouteGame, Current\.Game\)", True,
     "reroute table lost its Game guard"),
    ("src/RimMandrake/FlowWorks/Source/RM_LiquidFire.cs", r"!ReferenceEquals\(blastsGame, Current\.Game\)", True,
     "chemfuel ignition-blast memory lost its Game guard (a reload replays map ids and ticks, refusing the first light after it)"),
    ("src/RimMandrake/FlowWorks/Source/Superdeep/RM_SuperdeepTrap.cs", r"ReferenceEquals\(e\.map, p\.Map\)", True,
     "trap-region cache no longer checks the entry's map"),
    ("src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchArtboardTools.cs", r"ArtboardPawnIds", False,
     "artboard pawn table is keyed by thingIDNumber again (a reload lets it destroy a real player pawn)"),
    ("src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchVitals.cs", r"_gameKey = Current\.Game; Epoch\+\+;[\s\S]{0,700}ResolveSpecimens\(ids\)", True,
     "vitals EnsureEpoch no longer re-resolves specimens in the new game"),
    ("src/RimMandrake/FlowWorks/Source/Machinery/RM_LiquidNet.cs", r"ConditionalWeakTable<Map, object> toldAboutHoses", True,
     "toldAboutHoses holds dead maps again"),
]


def risky(ftype: str, name: str) -> bool:
    if WEAK.search(ftype):
        return False
    if COLLECTION.search(ftype):
        return True
    if OBJECT.match(ftype):
        return True
    return ftype in ("int", "long") and bool(TICKNAME.search(name))


def risky_fields(source):
    for match in FIELD.finditer(source):
        ftype = match.group("type")
        for name in (n.strip() for n in match.group("names").split(",")):
            if risky(ftype, name):
                yield name, source.count("\n", 0, match.start()) + 1, ftype


def scan():
    found = {}
    for root in ROOTS:
        for dp, dns, fns in os.walk(os.path.join(REPO, root)):
            dns[:] = [d for d in dns if d not in SKIP_DIRS]
            for fn in fns:
                if not fn.endswith(".cs"):
                    continue
                path = os.path.join(dp, fn)
                rel = os.path.relpath(path, REPO).replace(os.sep, "/")
                with open(path, encoding="utf-8-sig", errors="replace") as fh:
                    for name, ln, ftype in risky_fields(fh.read()):
                        found[rel + "::" + name] = (ln, ftype)
    return found


def main() -> int:
    fails = []
    # The unreviewed cache must be found even when its name starts on the next line.
    declaration = (
        "    private static Dictionary<int, int>\n"
        "        lastHandled = new Dictionary<int, int>();\n"
        "    private static Dictionary<int, int>\n"
        "        BuildCache(int size = 0) => new Dictionary<int, int>(size);\n"
    )
    if list(risky_fields(declaration)) != [
        ("lastHandled", 1, "Dictionary<int, int>"),
    ]:
        fails.append("scanner missed a static cache declared across two lines")
    found = scan()
    if len(found) < 20:   # the instrument must be able to see: the census (REVIEWED) is far above 20 rows
        fails.append("scan found only %d per-game statics; the regex has gone blind" % len(found))
    for key, (ln, ftype) in sorted(found.items()):
        if key not in REVIEWED:
            path, name = key.split("::")
            fails.append("UNREVIEWED static per-game state %s:%d %s %s -- move it to a Map/GameComponent or guard it on "
                         "Current.Game, then list it in REVIEWED with the reason" % (path, ln, ftype, name))
    for key in sorted(REVIEWED):
        if key not in found:
            fails.append("REVIEWED entry no longer found (renamed, moved or fixed?): " + key)
    for rel, pat, must, msg in REGRESSIONS:
        with open(os.path.join(REPO, rel), encoding="utf-8-sig") as fh:
            src = fh.read()
        if bool(re.search(pat, src)) != must:
            fails.append("REGRESSION %s: %s" % (rel, msg))
    checks = 3 + len(found) + len(REGRESSIONS)
    if fails:
        for f in fails:
            print("FAIL", f)
        print("selftest_static_game_state: %d/%d FAIL" % (len(fails), checks))
        return 1
    print("selftest_static_game_state: %d/%d PASS (%d per-game statics reviewed, %d regressions held)"
          % (checks, checks, len(found), len(REGRESSIONS)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
