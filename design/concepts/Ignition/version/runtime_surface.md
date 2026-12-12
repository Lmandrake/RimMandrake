# Ignition 0.1.0: the runtime surface the live scenes read

Written by `src/RimMandrake/Ignition/scenes/make_surface_page.py` from `src/RimMandrake/Ignition/scenes/surface.py`. Do not edit by hand.

The 19 Stage-6 scenes (`src/RimMandrake/Ignition/scenes/sc_*.py`) read the mod only through these names. The
builder implements each stored field under exactly this name, and the scenes then run unchanged. A scene reads a
stored value through the scene library's path grammar; nothing calls a method. While a promised name is absent
from the loaded mod, the row that needs it reads FAIL (the behaviour is missing), never UNMEASURED.

Conventions:

- A bearing is in degrees, counter-clockwise from map east (+x), and names the way the air MOVES (RM_WindKernel's
  WindSample: Vx = s cos b, Vz = s sin b). 90 is toward map north (+z).
- Wind strength is the kernel's strength unit (WindSample.Strength); 0 is true calm.
- A tick field reads -1 when the event never happened.
- Density, depth and heat fields are >= 0; 0 is a measured zero.

## The map component `RimMandrake.Ignition.RM_IgnitionMapComponent` (read as `map` / `comp<RM_IgnitionMapComponent>`)

| field | type and meaning |
|---|---|
| `windStrength` | float: the map's current weather wind strength, before local sources |
| `windBearingDeg` | float: the map's current weather bearing |
| `windCalm` | bool: true calm (strength 0, no forced drift) |
| `cellWindX` | float[] map-sized: the local vector's x at each cell (weather plus fans, fire inflow and other local sources) |
| `cellWindZ` | float[] map-sized: the local vector's z at each cell |
| `prevailingBearingDeg` | float: the registered prevailing bearing in force, or -1 when none is registered |
| `burnedTick` | int[] map-sized: the tick on which the cell's fuel was spent by fire, -1 never |
| `frontCellCount` | int: cells on the moving fuel front now |
| `emberLaunched` | int: ember flights launched on this map since load (cumulative) |
| `emberAloft` | int: ember flights in the air now |
| `emberLitTick` | int[] map-sized: the tick an ember's landing lit this cell, -1 never |
| `emberLitSource` | int[] map-sized: the source cell index (z * width + x) of the ember that lit this cell, -1 never |
| `columnStrength` | float: the local fire-weather column's strength now, 0 when there is none |
| `columnX` | float: the column's centre x (cells) |
| `columnZ` | float: the column's centre z (cells) |
| `wallFarHeat` | float[] map-sized: the far-face heat of the wall that stands in the cell (HotWallState.FarFaceHeat, 0..100) |
| `shimmer` | float[] map-sized: the drawn shimmer strength over the cell, 0 none |
| `smokeHead` | float[] map-sized: smoke density at pawn head height, the ONE sample that draw, breath, eyes and sight read |
| `smokeOverhead` | float[] map-sized: smoke density above roof height (loose puffs passing overhead) |
| `smokeMaterial` | int[] map-sized: the dominant smoke material at head height (SmokeMaterialKind ordinal), -1 none |
| `gasHead` | float[] map-sized: transported vanilla gas (all kinds) at head height, read through the native adapter |
| `gasMassOnMap` | float: the total transported gas mass on the map (a sealed outlet cannot make it vanish) |
| `skyRedness` | float: 0 clear sky .. 1 full red, the tint the sky and lit water are drawn with now |
| `palDensity` | float: the pall's cover of the map's sky on the light path now, 0 clear .. 1 a sky-wide opaque pall |
| `paintRebuilds` | int: painted-smoke section rebuilds since load (cumulative) |
| `paintBlobVerts` | int: cloud-quad vertices built in those rebuilds (cumulative) |
| `paintFlowVerts` | int: flow-sheet vertices built in those rebuilds (cumulative) |
| `paintBlobMs` | float: wall time of those rebuilds' cloud part, ms (cumulative) |
| `paintFlowMs` | float: wall time of those rebuilds' flow-sheet part, ms (cumulative) |
| `blastNotices` | int: deduplicated hot-blast notices handled since load (cumulative) |
| `blastLitTick` | int[] map-sized: the tick a blast's hot air lit this cell, -1 never |
| `sootDepth` | float[] map-sized: soot laid on the cell |
| `ashDepth` | float[] map-sized: ash depth on the cell |
| `smokeUnderDeck` | float[] map-sized: smoke density in the under-deck layer below a deck standing over the cell (0 where no deck stands) |
| `smokeRoofLayer` | float[] map-sized: smoke density in the roof layer (the air just under the roof) of the room store the cell belongs to; 0 for an unroofed cell |
| `hazardHead` | float[] map-sized: the harmful breathing-height exposure the cell charges a breathing pawn now (smoke and harmful gas, after the one-sample union; native BlindSmoke adds nothing), 0 clean |
| `portShare` | float[] map-sized: the exchange share the room kernel gives the port standing in the cell now (door, wall breach, chimney, smoke hole, roof vent); 0 a shut port; -1 the cell holds no port |
| `ignitionTick` | int: Find.TickManager.TicksGame at the map component's last tick (the tick a read sees) |
| `gasBlindSmoke` | float[] map-sized: the native GasGrid density of BlindSmoke at the cell, read through the native adapter (vanilla's own store, never an Ignition copy), 0 none |
| `gasToxGas` | float[] map-sized: the native GasGrid density of ToxGas at the cell, read through the native adapter, 0 none |
| `gasRotStink` | float[] map-sized: the native GasGrid density of RotStink at the cell, read through the native adapter, 0 none |
| `gasDeadlifeDust` | float[] map-sized: the native GasGrid density of DeadlifeDust at the cell, read through the native adapter, 0 none |
| `breathDeathsSmoke` | int: pawns that died on this map since load with an open breathing episode whose fatal exposure was smoke (cumulative) |
| `breathDeathsGas` | int: pawns that died on this map since load with an open breathing episode whose fatal exposure was harmful gas (cumulative) |
| `litTick` | int[] map-sized: the tick a fire first stood on the cell, whatever lit it (spread, ember, order, rag, declared source, a placed vanilla Fire), -1 never |
| `spreadLitTick` | int[] map-sized: the tick the moving front's DIRECT spread from a neighbouring burning cell lit this cell, -1 never (an ember landing is emberLitTick, never this) |
| `spreadSourceX` | int[] map-sized: the map x coordinate of the burning cell that supplied spreadLitTick, -1 unknown |
| `fireNow` | bool[] map-sized: a fire stands on the cell now (a vanilla Fire, or a declared fire Ignition runs at any height of the cell) |
| `wetness` | float[] map-sized: the fuel wetness the IgnitionLaw eligibility reads at the cell now, 0 dry .. 1 soaked |
| `loft` | float[] map-sized: the upward loft of fire-weather columns over the cell now, 0 none |
| `emberOver` | int[] map-sized: ember flights aloft over the cell now |
| `emberDriftX` | float[] map-sized: the mean ground-plane velocity x (cells per tick) of the flights aloft over the cell now, 0 when none |
| `emberDriftZ` | float[] map-sized: the mean ground-plane velocity z (cells per tick) of the flights aloft over the cell now, 0 when none |
| `emberLaunchedFrom` | int[] map-sized: ember flights launched from a fire on this cell since load (cumulative) |
| `emberReach` | float[] map-sized: the ground distance in cells from this cell to the touch-down of the LATEST resolved flight launched from it, 0 none yet |
| `emberLandTick` | int[] map-sized: the tick of the latest ember touch-down on this cell, -1 never |
| `emberLandCount` | int[] map-sized: ember touch-downs on this cell since load (cumulative, each flight counted once) |
| `emberLaunchedAttached` | int: ember flights launched from fires attached to things (a burning pawn) since load |
| `refusedTick` | int[] map-sized: the tick Ignition last showed a visible refusal of a fire order (light, rag) aimed at this cell, -1 never |
| `refusedReason` | int[] map-sized: that refusal's plain reason: 0 unreachable, 1 wet, 2 not fuel; -1 none |
| `litFromDX` | int[] map-sized: when a light-fire order lit this cell, x of the lighting pawn's cell minus this cell's x; 0 when no order lit it |
| `litFromDZ` | int[] map-sized: when a light-fire order lit this cell, z of the lighting pawn's cell minus this cell's z; 0 when no order lit it |
| `deckLitTick` | int[] map-sized: the tick a fire first stood on a declared deck's surface over the cell (deck height), -1 never |
| `spillLitTick` | int[] map-sized: the tick a declared liquid fuel spill on this cell (at its real height or depth) was lit through the IgnitionLaw, -1 never |
| `blackSafe` | bool[] map-sized: the shared read now: the cell is spent ground (burned) that is cool, breathable and connected to open ground, so a fleeing pawn may choose it |
| `foamCastsStarted` | int: automatic firefoam sprayer casts started on this map since load (cumulative) |
| `fireSenseSteps` | int: step-away-from-fire jobs issued by Fire sense on this map since load (cumulative) |
| `incomingLitX` | int: map x of the latest incoming fire lit through the safe-ignition query, -1 none |
| `incomingLitZ` | int: map z of the latest incoming fire lit through the safe-ignition query, -1 none |
| `incomingWarnX` | int: map x the latest incoming fire warning points at, -1 none |
| `incomingWarnZ` | int: map z the latest incoming fire warning points at, -1 none |
| `incomingWaited` | int: incoming fire queries that waited for lack of a safe upwind edge since load (cumulative) |
| `fireStartMarksPlaced` | int: fire-start marks placed on this map after large fires since load (cumulative) |
| `wallHotCue` | float[] map-sized: the drawn local hot-face cue (glow) on the wall standing in the cell, 0 none |
| `wallLitTick` | int[] map-sized: the tick heat conducted through a wall lit the fuel in this cell, -1 never |
| `directSun` | float[] map-sized: the Direct Sun Ignition reads on the cell now (0 shaded or night .. 1 full sun) |
| `sourceHeat` | float[] map-sized: the heat Ignition reads at the cell from a hot surface or a hot source standing in it (fire, powered stove or smelter, a declared HeatSource), 0 cold |
| `waterTint` | float[] map-sized: the warm tint (0 clear .. 1 full red) the water surface in the cell is drawn with now |
| `flashEvents` | int: flammable liquid and combustible gas flash events handled since load (cumulative, one per event identity) |
| `sootLevel` | int[] map-sized: the blast soot the building or built floor in the cell wears now (0 none, 1 smudged, 2 charred; RM_SootKernel.Level) |
| `pawnSoot` | int[] map-sized: ticks of blast soot left on the living pawn standing in the cell, 0 none (refreshed at each soot weathering pass, every 250 ticks, and at each blast) |
| `ashStormNow` | bool: a map-wide ash fall blows in a hard wind now (RM_AshStormKernel.IsStorm) |
| `ashPathCost` | int[] map-sized: the path cost the cell's ash adds now, as added to the native path grid (0 none) |
| `ashHidesPlant` | bool[] map-sized: the plant in the cell is drawn hidden under ash now (the ash is deeper than that plant shows through) |

SmokeMaterialKind ordinals: Grass 0, Tar 1, OrdinaryFire 2, Blast 3, Weather 4.

## `RimMandrake.Ignition.RM_CompWindReader` (a comp on things)

| field | type and meaning |
|---|---|
| `facingDeg` | float: the bearing the reader's moving part points along (sock tail, vane tail, turbine downwind face) |
| `lean` | float: 0 slack .. 1 full lean (sock lift, plume and spray lean) |

## `RimMandrake.Ignition.RM_CompBreathingWatch` (a comp on things)

| field | type and meaning |
|---|---|
| `dose` | float: the lung dose now (0 clean) |
| `eyeIrritant` | float: the eye irritant read now (0 clean) |
| `sightFactor` | float: the factor Ignition applies to native Sight now (1 none) |
| `warnedTick` | int: the tick the current episode's warning letter was sent, -1 none |
| `episodeOpen` | bool: a breathing episode is latched (saved; clears only after recovery) |
| `lastStage` | int: 0 clean, 1 cough, 2 eye sting, 3 choking or retreat, 4 collapse |
| `lungless` | bool: the pawn has no lungs that take a dose (a mechanoid and the like); its dose stays 0 |
| `breathProtection` | float: the fraction of the lung dose the pawn's worn gear stops now, 0 none |
| `eyeProtection` | float: the fraction of the eye irritant the pawn's worn gear stops now, 0 none |
| `collapseTick` | int: the tick the pawn first reached stage 4 (collapse) in its current or last episode, -1 never |
| `lastAvoidTick` | int: the tick the pawn's own AI last changed its job to avoid or leave smoke or gas, -1 never |

## `RimMandrake.Ignition.RM_CompGasFan` (a comp on things)

| field | type and meaning |
|---|---|
| `pushing` | bool: powered and pushing air along its facing now |

## `RimMandrake.Ignition.RM_CompShotWatch` (a comp on things)

| field | type and meaning |
|---|---|
| `lastSmokeFactor` | float: the one smoke factor Verse.ShotReport.HitReportFor applied on this shooter's last report (native BlindSmoke and Ignition smoke unioned, never multiplied); 1 a clear line |
| `lastSmokeSource` | int: what obscured the last report's line: 0 clear, 1 native BlindSmoke only, 2 Ignition smoke only, 3 both |
| `lastHitChance` | float: the last report's total hit chance after every factor (the number the preview shows) |
| `lastReportTick` | int: the tick of the last shot report for this shooter, -1 never |
| `acquiredTargetIdNumber` | int: the thingIDNumber of the target AttackTargetFinder.BestAttackTarget last returned for this searcher, -1 none found |
| `lastSearchTick` | int: the tick of this searcher's last BestAttackTarget call, -1 never |
| `lastSearchGasBlockable` | bool: the last search carried TargetScanFlags.LOSBlockableByGas |
| `lastFoundTargetIdNumber` | int: the thingIDNumber of the last target any BestAttackTarget call returned for this searcher (kept when later searches find none or the target dies), -1 never found |
| `lastFoundTick` | int: the tick of the last BestAttackTarget call that returned a target for this searcher, -1 never |

## `RimMandrake.Ignition.RM_CompAirFixture` (a comp on things)

| field | type and meaning |
|---|---|
| `applied` | bool: the fixture's placement effect took (its roof is laid, its source or bank registered, its gas released) |
| `releasedTick` | int: the tick its finite release ended (the source adds nothing after it), -1 still emitting or never finite |

## `RimMandrake.Ignition.RM_CompHeatExposure` (a comp on things)

| field | type and meaning |
|---|---|
| `radiant` | float: the radiant wall heat on the pawn now (0 none) |
| `stress` | float: the wall-caused heat stress on the pawn now (0 none) |

## `RimMandrake.Ignition.RM_CompPushConsumer` (a comp on things)

| field | type and meaning |
|---|---|
| `received` | int: hot-blast push notices this declared push consumer received (cumulative, after deduplication) |

## Defs the build ships

| defName | what |
|---|---|
| `RM_Windsock` | ThingDef: a buildable windsock with RM_CompWindReader |
| `RM_WindVane` | ThingDef: a buildable wind vane with RM_CompWindReader |
| `RM_GasFan` | ThingDef: a powered large fan that pushes air and gas along its facing (RM_CompGasFan) |
| `RM_IgnitionLightFire` | JobDef: a pawn lights the target cell's fuel (the direct light-fire order) |
| `RM_ThrowBurningRag` | JobDef: a pawn throws a burning rag at the target cell |
| `RM_SmokeInhalation` | HediffDef: the lung dose's visible health entry |
| `RM_EyeSting` | HediffDef: the eye irritation's visible health entry |
| `RM_LetterBreathingDanger` | LetterDef: the actionable warning before collapse |
| `RM_Chimney` | ThingDef: a chimney a player builds in a roofed room; while it stands the room vents through it (a room port: portShare > 0 at its cell) |
| `RM_SmokeHole` | ThingDef: a smoke hole a player opens in a roofed room's roof; while it stands the room vents through it (a room port: portShare > 0 at its cell) |
| `RM_SmokeGoggles` | ThingDef: eye-only smoke goggles (apparel on the eyes, no breath seal): eyeProtection > 0, breathProtection 0 |
| `RM_WetGround` | JobDef: a pawn wets the target cell's ground fuel with water (the supported water action: firebreak preparation, or suppression of an exposed native grass or wood fire) |
| `RM_IgnitionFirefoamSprayer` | ThingDef: handheld firefoam sprayer that foams fire along a carrier's path (bar foam_path_through_fire) |
| `RM_IgnitionStepAwayFromFire` | JobDef: a person steps clear of fire that reached or is about to reach them (bar fire_sense) |
| `RM_FireStartMark` | ThingDef: selectable scorched mark at the start cell of a large fire naming what lit it; an ember ring of its own drawn at Zone, above the ash (bar fire_start_mark) |
| `RM_AshMound` | ThingDef: selectable pale ash heap Ignition stands on each cell where ash buried supplies in a Moving Dunes cache (the cache draws nothing); drawn at Zone above the ash, its inspect text names what lies under it, gone when the cache opens (bar ash) |
| `RM_SweepAsh` | JobDef: a pawn sweeps the ash off the target cell (ash only; sand and snow keep their depth) |

## Test fixtures (dev-only buildables, `Defs/Fixtures/`)

Each fixture registers through the public entry point of its contract (`design/concepts/Ignition/contracts.md`),
so a scene drives the mod with a placed thing and never with a live write (a tuned run counts for no bar).

| defName | what it registers |
|---|---|
| `RM_IgnitionFixture_SprayReader` | a declared fountain spray that reads the public Wind contract (RM_CompWindReader) |
| `RM_IgnitionFixture_WindScript_Turn` | registers weather forcing through the Wind contract, from placement: ordinary wind toward bearing 30; a gust +1200..+2000; a lull to true calm +2400..+3200; the settled turn, ordinary wind toward bearing 130, from +3600; then bearing 130 HELD while the strength alone changes (the strength-only foil): a gust +5400..+6600, calm +6600..+7800, ordinary after |
| `RM_IgnitionFixture_WindScript_Steady` | a steady ordinary wind at bearing 0 (toward +x) from placement |
| `RM_IgnitionFixture_WindScript_Gale` | a steady hard dry wind at bearing 0 from placement |
| `RM_IgnitionFixture_WindScript_Calm` | true calm from placement |
| `RM_IgnitionFixture_WindScript_TurnNorth` | ordinary wind at bearing 0, turning to bearing 90 at tick +1500 |
| `RM_IgnitionFixture_PrevailingBearing` | registers a prevailing bearing of 60 through the Wind contract |
| `RM_IgnitionFixture_TarSmoke` | a declared SmokeSource of material Tar (the FlowWorks tar bank stand-in) |
| `RM_IgnitionFixture_HotBlast` | on placement broadcasts ONE hot blast notice (AirWave) at its cell, twice with one event identity, to prove deduplication |
| `RM_IgnitionFixture_AshFall` | registers a declared ash storm (AshAndBurn) over the map from placement |
| `RM_IgnitionFixture_HeatSource` | a foreign declared HeatSource (IgnitionLaw) that is hot while it stands |
| `RM_IgnitionFixture_RoofFiveSquare` | on placement lays a constructed thin roof over the 5x5 cells whose south-west corner is its own cell (the scene library has no roof verb); RM_CompAirFixture.applied |
| `RM_IgnitionFixture_SmokeBank` | a declared SmokeSource (material OrdinaryFire) holding a 3x3 head-height bank centred on its cell at one constant emission from placement while it stands |
| `RM_IgnitionFixture_SmokeBank_Shift` | as RM_IgnitionFixture_SmokeBank, and at +1500 its 3x3 footprint moves 4 cells toward its rotation's facing, held there while it stands |
| `RM_IgnitionFixture_SmokeBank_Overhead` | a declared SmokeSource (material OrdinaryFire) that lays its 3x3 bank centred on its cell in the overhead layer only (none at head height), from placement while it stands |
| `RM_IgnitionFixture_SmokeField` | a declared SmokeSource (material OrdinaryFire) holding a 7x5 head-height bank centred on its cell (long axis east-west) at one constant emission from placement while it stands |
| `RM_IgnitionFixture_UnderDeckSmoke` | a declared SmokeSource (material OrdinaryFire) emitting into the under-deck layer at its cell from placement while it stands |
| `RM_IgnitionFixture_WeatherBank` | registers a declared weather smoke bank (material Weather), 5 cells across centred on its cell, from placement; it has no motion of its own and goes where the weather wind carries it |
| `RM_IgnitionFixture_Deck_Grated` | a declared grated deck (AirWave) over the 3x3 cells centred on its cell: air and smoke pass vertically (the stand-in for the FlowWorks grate, which the Ignition test list does not load) |
| `RM_IgnitionFixture_Deck_Solid` | a declared solid deck (AirWave) over the 3x3 cells centred on its cell: the vertical path is blocked (the stand-in for the FlowWorks solid deck) |
| `RM_IgnitionFixture_GasPuff_BlindSmoke` | on placement releases one finite native BlindSmoke amount at its cell through the native gas adapter (vanilla GasUtility) over 60 ticks, then adds nothing (RM_CompAirFixture.releasedTick) |
| `RM_IgnitionFixture_GasPuff_ToxGas` | on placement releases one finite native ToxGas amount at its cell through the native gas adapter (vanilla GasUtility) over 60 ticks, then adds nothing (RM_CompAirFixture.releasedTick) |
| `RM_IgnitionFixture_GasPuff_RotStink` | on placement releases one finite native RotStink amount at its cell through the native gas adapter (vanilla GasUtility) over 60 ticks, then adds nothing (RM_CompAirFixture.releasedTick) |
| `RM_IgnitionFixture_GasPuff_DeadlifeDust` | on placement releases one finite native DeadlifeDust amount at its cell through the native gas adapter (vanilla GasUtility) over 60 ticks, then adds nothing (RM_CompAirFixture.releasedTick) |
| `RM_IgnitionFixture_GasHold_BlindSmoke` | keeps native BlindSmoke at its cell topped up through the native gas adapter from placement while it stands |
| `RM_IgnitionFixture_GasHold_ToxGas` | keeps native ToxGas at its cell topped up through the native gas adapter from placement while it stands |
| `RM_IgnitionFixture_OutsideHome` | keeps its 41 x 41 cells (centred) out of the player's home area, on spawn and every 250 ticks: colonists fight no fire there (vanilla fights fires only in the home area) |
| `RM_IgnitionFixture_ForbidDoorWestTwo` | sets the player's forbid (vanilla CompForbiddable) on the door 2 cells west of it, every tick until a door stands there and every 250 ticks after: no player pawn paths through or opens it; RM_CompAirFixture.applied once a door was forbidden |
| `RM_IgnitionFixture_PackItemsHere` | puts each loose item on its own cell into the pack (vanilla inventory) of the player's humanlike pawn on that cell, every tick until one went in: a pawn staged holding its tool; RM_CompAirFixture.applied once an item went into a pack |
| `RM_IgnitionFixture_ShotPreview` | every 30 ticks makes vanilla's shot report (ShotReport.HitReportFor, the hit chance a player reads when aiming) for the turret within 3 cells of it, aimed at the hostile pawn nearest the cell 14 east and 2 south of it (else that cell); fires nothing and chooses nothing for the turret; RM_CompAirFixture.applied |
| `RM_IgnitionFixture_RoofEightByTwelve` | on placement lays a constructed thin roof over the 8 x 12 cells (x by z) whose south-west corner is 2 cells north of the fixture (dx 0..7, dz 2..13); a staging aid, the stage verb takes roofs off |
| `RM_IgnitionFixture_CoolSmoke` | a declared SmokeSource of material OrdinaryFire at heat 0 that emits over the 8 x 12 cells (x by z) centred on itself from placement while it stands: a broad smoke source that is not hot |
| `RM_IgnitionFixture_SoakCell` | on placement applies the public wetting action (IgnitionLaw wetness 1, what RM_WetGround gives) once to the one cell 2 south of the fixture (dz -2) |
| `RM_IgnitionFixture_SoakTwoSquare` | on placement applies the public wetting action (wetness 1) once to the 2 x 2 cells whose south-west corner is 1 north of the fixture (dx 0..1, dz 1..2) |
| `RM_IgnitionFixture_AttachFire` | on placement attaches one vanilla Fire, once, to the pawn standing 2 cells south of the fixture (dz -2): a native attached source |
| `RM_IgnitionFixture_BurnQuery` | from placement asks the public safe-ignition query (MovingFire, the Pyrelands Burn entry) for the 9 x 9 cells centred on itself every 250 ticks until a fire takes, then stops; the fire it announces is the one that took |
| `RM_IgnitionFixture_WindScript_EdgeDay` | registers weather forcing through the Wind contract, from placement: true calm until +1800; ordinary wind toward bearing 0 +1800..+6000; a hard dry gale toward bearing 0 +6000..+7800; ordinary toward bearing 0 +7800..+9600; ordinary toward bearing 90 from +9600 |
| `RM_IgnitionFixture_WindScript_Ramp` | registers weather forcing through the Wind contract, from placement: true calm until +1800; toward bearing 0 the strength rises linearly from 0 at +1800 to the hard-gale strength at +5400; hard gale toward bearing 0 held after |
| `RM_IgnitionFixture_SpillFuel` | a declared liquid fuel spill (IgnitionLaw declared liquid, eligible when dry) on its own cell at ground height |
| `RM_IgnitionFixture_SpillFuelWet` | the declared spill of RM_IgnitionFixture_SpillFuel, wetted at placement by the public wetting action (wet, not submerged) |
| `RM_IgnitionFixture_SpillSubmerged` | the declared spill of RM_IgnitionFixture_SpillFuel under standing water that submerges it (the same-cell combustion veto) |
| `RM_IgnitionFixture_SpillFloating` | a declared liquid fuel spill whose declaration states that water does not suppress its fire (a floating fuel), on its own cell at ground height |
| `RM_IgnitionFixture_SpillInert` | a declared liquid spill that is not fuel (IgnitionLaw: inert, never eligible) on its own cell at ground height |
| `RM_IgnitionFixture_DeckSpill_Grated` | a declared grated deck (IgnitionLaw deck height) over the 3 x 3 cells centred on itself, with no fuel on the deck, and a declared dry liquid fuel spill (RM_IgnitionFixture_SpillFuel's declaration) on the ground directly below the deck's centre cell: fire and burning debris pass down through the grating |
| `RM_IgnitionFixture_DeckSpill_Solid` | RM_IgnitionFixture_DeckSpill_Grated with a solid deck at the same height: the vertical path is blocked |
| `RM_IgnitionFixture_DeclaredIgniter` | a declared device source (IgnitionLaw, hot) that submits one fire attempt at the cell 1 east of it at +300 after placement |
| `RM_IgnitionFixture_DeclaredIgniterInert` | the device of RM_IgnitionFixture_DeclaredIgniter declared inactive (heat 0); submits the same attempt at +300 |
| `RM_IgnitionFixture_UndeclaredIgniter` | submits the same attempt as RM_IgnitionFixture_DeclaredIgniter at +300 with no source declaration (an absent declaration) |
| `RM_IgnitionFixture_LightningFire` | on placement lights a fire on its cell with cause lightning (bar fire_start_mark) |
| `RM_IgnitionFixture_HungryColonist` | on placement marks its 7x7 rect in the home area and lowers the colonist on its cell to urgently hungry so meal-before-fire-duty can be tested (bar fire_sense) |
| `RM_IgnitionFixture_HotBlastRadiusSix` | on placement broadcasts ONE hot blast notice (AirWave, hot) of radius 6 at its cell with a fresh event identity, sent twice with that identity (deduplication) |
| `RM_IgnitionFixture_HarmlessBlast` | on placement broadcasts ONE harmless (not hot) blast notice (AirWave) of radius 6 at its cell with a fresh event identity |
| `RM_IgnitionFixture_VanillaBomb` | on placement sets off one vanilla Bomb explosion (GenExplosion.DoExplosion) of radius 3.9 and damage 12 at its cell: every mod that hears Explosion.StartExplosion hears it |
| `RM_IgnitionFixture_CameraHere` | on placement jumps the camera to its cell (a look aid for a mod that draws only in view) |
| `RM_IgnitionFixture_BlastReplay` | on placement re-broadcasts the last hot blast notice the map handled, with that notice's own event identity (the load-replay stand-in) |
| `RM_IgnitionFixture_LiquidFlash` | on placement declares a flammable liquid pool on its cell and flashes it once (one flash notice with a fresh event identity) |
| `RM_IgnitionFixture_GasFlash` | on placement declares a combustible gas cloud of radius 2 at its cell and flashes it once (one flash notice with a fresh event identity) |
| `RM_IgnitionFixture_InertGasSpark` | on placement releases an UNDECLARED gas cloud of radius 2 at its cell and sends a spark (an ignition notice) into it at +60 |
| `RM_IgnitionFixture_PushConsumer` | a declared push consumer (the Explosive Knockback stand-in, RM_CompPushConsumer) that counts the hot-blast push notices reaching its cell |
| `RM_IgnitionFixture_ShadeCanopy` | a 5x5 canopy centred on its cell that registers its footprint as shaded through the light contract (Direct Sun 0 under it) while it stands; it lays no heat |
| `RM_IgnitionFixture_HotGround` | a declared HeatSource (IgnitionLaw) of kind surface that makes the 3x3 ground centred on its cell a hot surface while it stands; no flame, no light, no smoke |
| `RM_IgnitionFixture_HeatPulse` | a foreign declared HeatSource (IgnitionLaw) hot from placement to +2400, cold after |
| `RM_IgnitionFixture_PallScript` | a declared Overhead SmokeSource of material Tar over 61 x 61 cells (centred), a broad pall aloft: no output +0..+900, low output +900..+2400, high output +2400..+4800, no output from +4800 (the pall disperses) |
| `RM_IgnitionFixture_SmokyWeatherHeld` | registers the nominal smoky-weather trigger through the Fire Weather contract from placement and holds it while it stands; it lays no smoke |
| `RM_IgnitionFixture_AshPlumeWhole` | registers a declared ash fall (AshAndBurn) from a point column at its own cell, from placement to +6000: the lofted ash drifts with the local wind and settles downwind; nothing after +6000 |
| `RM_IgnitionFixture_RainWhole` | forces the map weather to vanilla Rain from placement to +4000 through the native weather decider (Ignition reads it as ordinary rain), then releases it |
| `RM_IgnitionFixture_RoofLaneWhole` | on placement roofs (RoofConstructed) the 5 x 3 rect centred on its own cell; it registers nothing in Ignition and does not block movement |
| `RM_IgnitionFixture_RoofRoomWhole` | on placement roofs (RoofConstructed) the 7 x 7 rect centred on its own cell; it registers nothing in Ignition and does not block movement |
| `RM_IgnitionFixture_SandCacheWhole` | on placement lays vanilla sand of depth 1.0 on the 3 x 3 rect centred on its own cell and buries the loose stack on the cell directly north of it through Moving Dunes' public burial (one RM_Dunes_BuriedCache then holds that same stack); nothing after placement |
