# SharedBiomeEngine: what the old tickets leave to its history

One line for each ticket that was open on 2026-12-28, written by Gemini from the ticket and its ledger history. A line is history, not a claim that the thing works now. All mods: `design/RimMandrake/ticket_history_2026-12-28.md`.

- 2026-09-24: On 2026-09-24 the owner requested a final cross-biome pass giving each biome a nuisance, its reward, a weak local solvent, and a strong foreign solvent economy. `BIOME_NUISANCE_NORMALIZATION_1`
- 2026-10-01: Built in Oct-Nov 2026 in CreatureBehaviors as one shared capped footprint TrackGrid with invisible-pawn tracking, section-layer drawing, and erase API for Stillsand and Warscar. Commit 6dd6f0e001d6. `FOOTPRINT_TRACK_GRID_1`
- 2026-10-07: 2026-10-07/11-03: Roofed cells read exposure 1.00 at 60.5 deg sun; offline fix 093456782402 passed 2026-11-03, but live check A2 never ran. Commit 093456782402. `STILLSAND_ROOF_COVER_EXPOSURE_1`
- 2026-10-09: Placeholder gravship arrival letters were added to ten BiomeDefs in Oct 2026 (4b1b7c63c), but heat lines went stale after Direct Sun and owner text edits remain unfinished. Commit 4b1b7c63c94a. `BIOME_ARRIVAL_LETTERS_ALL_1`
- 2026-10-09: On 2026-10-09 RM_CompReactionSource in CreatureBehaviors was updated (6ce1d9009102) so a disturbed creature reserves its own alarm budget before propagating to neighbors. Commit 6ce1d9009102. `CREATURE_ALARM_ORIGIN_SHARE_1`
- 2026-10-09: On 2026-10-10 CreatureBehaviors adopted SettingsKit (7521b5fe638a) with grouped controls, search, per-group resets, creature lists, and audited scope tags (5ee749674). Commit 7521b5fe638a. `CREATURE_BEHAVIORS_SETTINGS_SCREEN_1`
- 2026-10-09: On 2026-10-09 RM_CompDungSeeder in CreatureBehaviors was gated on AnimalEcosystemFull with a Mod Settings toggle (6ce1d9009102) so dung-hatched young respect the wildlife cap. Commit 6ce1d9009102. `DUNG_HATCH_WILDLIFE_CAP_1`
- 2026-10-09: On 2026-10-09 hazard-clock inspect readouts and a toggle-gated alert were added to EnvironmentalHazards (621da5d9ac9c) so players can read map-wide hazard timers. Commit 621da5d9ac9c. `ENVHAZARDS_HAZARD_CLOCK_READOUTS_1`
- 2026-10-09: On 2026-10-10 EnvironmentalHazards adopted SettingsKit (c262d06bc8b5) with collapsible sections, search, per-section resets, and audited scope tags (5ee749674). Commit c262d06bc8b5. `ENVHAZARDS_SETTINGS_SCREEN_1`
- 2026-10-09: 2026-10-09 queued X-11 so Warscar's aerosol screen blocks Gas_Damaging spore clouds via RM_GasScreenBridge and screenStopsSporesEnabled; verified passing on 2026-11-30. Commit 128e7d9ae7bb. `SCREEN_STOPS_SPORES_1`
- 2026-10-19: Filed 2026-10-19 for Direct Sun geometry verification and tuning; L1 state checks passed by Dec 2026 while the owner's L2 tuning sitting stayed open. Commit a57737ec715a. `DIRECT_SUN_LIVE_VERIFY_ANGLE_NOT_BIOME`
- 2026-10-23: On 2026-10-31 dead plant rows in UtinniPatches' RUT_ExplosiveGrowthRoster_Campaign XML were pruned (eb1390a06580) so no missing ThingDefs are silently skipped at load. Commit eb1390a06580. `EGROSTER_DEAD_ROWS_PRUNE_SILENT_SKIPS`
- 2026-11-27: One-off 2026-11-27 canopy census task (live_canopy_census.py) for FeverWood and Contagion to fill two rows of canopy_census_2026-11-26.md. `RIMMANDRAKE_COUNT_CANOPY_ON_HELD_FEVER_WOOD_AND_CONTAGION`
