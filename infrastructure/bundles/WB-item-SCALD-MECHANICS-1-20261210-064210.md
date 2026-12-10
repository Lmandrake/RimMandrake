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
- (none yet)
