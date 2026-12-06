# UtilityCreatures: next version owed work

## Game-side mutation census seams (recorded at `ac6ee9a94dcc`, 2026-12-06)

`design/concepts/UtilityCreatures/version/mutation_census.json` identified 7 RimWorld/Unity game-side adapter files whose planted faults are not turned red by the pure net8.0 kernel offline tests (`Source/Kernel/*.cs` holds the offline-tested decision logic):

- `src/RimMandrake/UtilityCreatures/Source/RM_CompUtilityCreature.cs`
- `src/RimMandrake/UtilityCreatures/Source/RM_Designator_UtilityCommand.cs`
- `src/RimMandrake/UtilityCreatures/Source/RM_JobDrivers.cs`
- `src/RimMandrake/UtilityCreatures/Source/RM_JobGivers.cs`
- `src/RimMandrake/UtilityCreatures/Source/RM_MapComponent_UtilitySigns.cs`
- `src/RimMandrake/UtilityCreatures/Source/RM_UtilityCreaturesProof.cs`
- `src/RimMandrake/UtilityCreatures/Source/UtilityCreaturesMod.cs`

Owed for next version: add fake-Verse adapter compilation tests exercising the per-tick job driver, rare-tick nature bridge, Harmony patch gates, and sign map component seams offline.

## Species sittings (awaiting owner)

- Final look (art via `art install`), species names, and home-biome roster patches for `RM_UtilityDigger` and `RM_UtilityFeller` (plan.md §The one thing still with him).
