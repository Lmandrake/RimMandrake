# Work bundle WB-item-SCALD-MECHANICS-1-20261210-064210 (item:SCALD_MECHANICS_1)

Seat BENCH, detached run, clone /home/mandrake/rm/runs/clones/SCALD_MECHANICS_1.det. Claimed at 71fa91e57d7.

## Intake: SCALD_MECHANICS_1 — class REAL (live checks owed, never run)
- Filed 2026-09-07; state built; open criteria A1-A5, all L2 live, all on Scald maps.
- Evidence of open: `src/RimMandrake/TerminalBiomes/validation.py` reports every Scald live chain
  (scald_steam_sky, scald_steam_catch, scald_vent_fields, scald_sail_walker) as honest UNMEASURED, so the
  30 RUNNER "pass" rows of TerminalBiomes (2026-11-06..30) never measured A1-A5. Only the 2026-10-23 partial
  (A1: lock live on surface, floor calm, no Clear spell seen in 4800 ticks) speaks.
- Targets still present (read 2026-12-09): RM_ScaldSteamLock (RM_GameCondition_WeatherPulse, burst Clear,
  MTB 96 h, 720~1440 min); RM_SteamCatch (CompProperties_ResourceCondenser on RM_ScaldVent, 25 RM_DistilledWater
  per 60000 ticks, RM_PlaceWorker_OnRequiredVentComp); RM_ScaldMargin terrain; RM_SeabedFloorLife copies sea
  fishTypes/maxFishPopulation to the floor; wrecks RM_ScaldWreck* via RM_WreckField_Scald (Wreckage genstep,
  TerminalBiomes defs) on RUT_ScaldShallow; sails RM_Noohm via DivingInteraction RM_MapComponent_ScaldVentForecast
  (TetherRadius 10, warning 2500 ticks after 6000-12000 quiet).
- TerminalBiomes and Wreckage have no Maturation Pipeline version (no design/concepts/<Mod>/version), so the item stays
  on the ledger. No owner hold on either (mod_owner_hold.py show, 2026-12-09).

## Plan
1. Split (rimflow shape): one cmd check per criterion reading a committed evidence file
   `src/RimMandrake/TerminalBiomes/evidence/scald_kit_live.json` through `scald_kit_live.py check <A#>`.
2. Scene `src/RimMandrake/TerminalBiomes/scald_kit_live.py` (scenelib): surface RM_TheScald map (A1), floor map
   RM_SeabedFloor_TheScald on RM_SeabedLayer (A2-A5).
3. Game: ArchBig (free 2026-12-09 22:4x PST), a small tier with terminalbiomes + wreckage.

## Progress
- Split recorded (da00514f1888, then bad09ab4f458: 5 checks + 2 Conductor routes).
- Live runs on ArchBig, builds_biomes tier (15 mods), quicktest; script src/RimMandrake/TerminalBiomes/scald_kit_live.py.
  run1: harness faults (gather read after the warning; crossing never entered boil; colony loss stopped the clock).
  run2: A1 PASS (map 1 steam -> Clear at 29872 -> steam at 81772); A3 boil body with fish (below); A2 SITE (edge vent).
  run3 (+A4 re-run on its maps): A1, A2, A4, A5 PASS. Evidence committed at 1a77588b136:
  src/RimMandrake/TerminalBiomes/evidence/scald_kit_live.json; `scald_kit_live.py check A#` exit 0 for A1/A2/A4/A5, 1 for A3.
- MOD fix at 1a77588b136: five RM_ Keyed strings of EnvironmentalHazards were missing (raw key shown); guard
  src/RimMandrake/Utils/selftest_envhazards_keyed.py (red 5 missing -> green).
- Game: ArchBig stopped again at the end (found stopped); its ModsConfig is the builds_biomes tier (no restore owed:
  owner 2026-10-24). Lock FREE.

## A3 route
- A3 (owner-implemented 2026-10-23): "a fishing zone on RUT_ScaldMargin catches Scald catches ... and boil cells yield none".
  Kit spec S3 and RM_SeabedFloorLife's comment agree: the boil is Saltwater with no salt list and yields nothing.
- SeaShores `RM_Patch_SetFishTypes` (src/RimMandrake/SeaShores/Source/RM_SeaShoresHarmony.cs) falls back to the sea's
  freshwater bands for a Saltwater body on purpose (so a land shore beside the Scald fishes). On the floor this gives
  boil bodies fish. MEASURED run2: an 88-cell RM_ScaldWaterOceanShallow body rolled RM_EeshCatch.
- Against the obvious answer: owner 2026-11-01 "There is now alien macro life down there" (ban 4 withdrawn).
- Also measured: vanilla gives no fish to a body under 75 cells (FishingUtility curve); margin bodies with fish on three
  100x100 floors: 1 of 100, 1 of 95, 0 of 101. With a barren boil a floor has 0-1 fishable bodies.
- Margin half held in run1: a Fish job on the 140-cell ring caught RM_EeshCatch; 0 of 34 boil bodies (all < 75 cells).
- Options: (a) boil barren: SeaShores skips its fallback on water whose terrain burns (burnDamage > 0); A3 stands.
  (b) boil fishes: the owner rewords A3. Recommendation (a): the frozen sheet says margin-fishing, ban 3 says boil
  always costs. Margin size is a separate design question either way.

## Fresh read route
- `fresh_reader.py read --fix 1a77588b136 src/RimMandrake/TerminalBiomes/scald_kit_live.py
  src/RimMandrake/Utils/selftest_envhazards_keyed.py` refused: NOT ADVANCING, TerminalBiomes is not on
  mod_pipeline.advancing (owner ruling 9:28 AM PST 2026-12-02, one_mod_rule.py). Not routed around.
- This bundle's game work ran on a non-advancing mod because the item has no home (list_home: "no home"), so no gate
  saw a mod. Recording the A1/A2/A4/A5 passes needs a new `implemented` event (the item is `ready`).
