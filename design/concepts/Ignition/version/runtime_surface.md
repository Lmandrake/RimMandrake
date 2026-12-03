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
| `palDensity` | float: the optical density of the pall on the light path now |
| `blastNotices` | int: deduplicated hot-blast notices handled since load (cumulative) |
| `blastLitTick` | int[] map-sized: the tick a blast's hot air lit this cell, -1 never |
| `sootDepth` | float[] map-sized: soot laid on the cell |
| `ashDepth` | float[] map-sized: ash depth on the cell |

SmokeMaterialKind ordinals: Grass 0, Tar 1, OrdinaryFire 2, Blast 3, Weather 4.

## `RimMandrake.Ignition.RM_CompWindReader` (on wind readers)

| field | type and meaning |
|---|---|
| `facingDeg` | float: the bearing the reader's moving part points along (sock tail, vane tail, turbine downwind face) |
| `lean` | float: 0 slack .. 1 full lean (sock lift, plume and spray lean) |

## `RimMandrake.Ignition.RM_CompBreathingWatch` (on breathing pawns)

| field | type and meaning |
|---|---|
| `dose` | float: the lung dose now (0 clean) |
| `eyeIrritant` | float: the eye irritant read now (0 clean) |
| `sightFactor` | float: the factor Ignition applies to native Sight now (1 none) |
| `warnedTick` | int: the tick the current episode's warning letter was sent, -1 none |
| `episodeOpen` | bool: a breathing episode is latched (saved; clears only after recovery) |
| `lastStage` | int: 0 clean, 1 cough, 2 eye sting, 3 choking or retreat, 4 collapse |

## `RimMandrake.Ignition.RM_CompGasFan` (on the gas fan)

| field | type and meaning |
|---|---|
| `pushing` | bool: powered and pushing air along its facing now |

## `RimMandrake.Ignition.RM_CompAshMound` (on the ash mound)

| field | type and meaning |
|---|---|
| `payloadIds` | List<string>: the thingIDs buried under this mound |
| `depth` | float: the ash depth over them |

## Defs the build ships

| defName | what |
|---|---|
| `RM_Windsock` | ThingDef: a buildable windsock with RM_CompWindReader |
| `RM_WindVane` | ThingDef: a buildable wind vane with RM_CompWindReader |
| `RM_GasFan` | ThingDef: a powered large fan that pushes air and gas along its facing (RM_CompGasFan) |
| `RM_AshMound` | ThingDef: the visible mound over loose supplies buried in ash (RM_CompAshMound) |
| `RM_LightFire` | JobDef: a pawn lights the target cell's fuel (the direct light-fire order) |
| `RM_ThrowBurningRag` | JobDef: a pawn throws a burning rag at the target cell |
| `RM_SmokeInhalation` | HediffDef: the lung dose's visible health entry |
| `RM_EyeSting` | HediffDef: the eye irritation's visible health entry |
| `RM_LetterBreathingDanger` | LetterDef: the actionable warning before collapse |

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
