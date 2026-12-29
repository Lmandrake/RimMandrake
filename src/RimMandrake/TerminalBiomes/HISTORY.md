# TerminalBiomes: what the old tickets leave to its history

One line for each ticket that was open on 2026-12-28, written by Gemini from the ticket and its ledger history. A line is history, not a claim that the thing works now. All mods: `design/RimMandrake/ticket_history_2026-12-28.md`.

- 2026-09-24: Owner rulings Sep 2026 required every beach fish catch across all four seas to exist as a living floor creature; built by Nov 2026 and all 31 catches now pass Bar 3. Commit d181c2ca9354. `SEA_FLOOR_AND_CATCH_PASS_1`
- 2026-09-25: Built Sep-Oct 2026: Scald wreck shadows were calibrated and RM_MapComponent_WaterAgitation added boiling ripples, then increased after a 2026-09-26 owner walk asked for way more ripples. Commit d23e31584628. `SCALD_WATER_AGITATION_FLECKS_1`
- 2026-09-26: Scald C# kit (steam sky, condenser, margin fishing/baths, geyser vents, sails/walkers, wrecks) was built Oct 2026; barren-boil fishing fix (A3) was deferred Dec 16. Commit 6e50d6240a7a. `SCALD_MECHANICS_1`
- 2026-09-27: Owner card on 2026-09-27 asked for a full Chill beach pass with Burner Ascendant as a rim set-piece guardian and flavor-only Vaunoom-Zhiil-V-Wake ecology, renamed to shore in Nov 2026. `CHILL_SURFACE_SITTING_1`
- 2026-09-27: Sep-Oct 2026 fix wave resolved all 18 findings from the 29-file TerminalBiomes review (commits through 08760ee35956); CargoFloat, SunSphere, and Suulk were later cut Dec 22. Commit 08760ee35956. `TERMINALBIOMES_REVIEW_FIXES_1`
- 2026-10-03: Filed 2026-10-03 for gravship flight down to RM_SeabedLayer floors and back up with depth fuel; core flight works on all four seas but hand-picked landing is still open. Commit a25b7f53b0dd. `SEABED_DESCENT_ASCENT_1`
- 2026-10-03: Filed 2026-10-03 to remove retired RM_SeaDiveHatch, RM_SeaDiveExit, and GenStep_PlaceSeaDiveExit once gravship seabed descent replaced them; removed in the 0.1.0 sweep. `SEA_DIVE_HATCH_REMOVE_1`
- 2026-10-09: Built Oct-Nov 2026: Odyssey OxygenPump was patched to oxygenate sealed Chill seabed rooms for fire (300 W, 60 cells/pump), now live-passing Bar 6. Commit 01cb32671e24. `CHILL_AIR_PUMP_1`
- 2026-10-09: Built 2026-10-09: RM_Alerts_DangerClock added heated-suit low/empty and brine-encasement smother alerts plus time-left inspect lines, both passing live. Commit c71eb0dca16b. `DANGER_CLOCK_ALERTS_1`
- 2026-10-09: Built 2026-10-09: RM_HazardClockInspect added inspect readouts for Grey lamp burn time, Twilight well phase, and grav engine salt crust count. Commit 022f1d9e3c46. `HAZARD_CLOCK_INSPECT_LINES_1`
- 2026-10-09: Built 2026-10-09 (c4cf38958c35): door salt tracking in RM_GreyHullCrust was updated so salted doors survive gravship flight across midnight and minification. Commit c4cf38958c35. `SALT_TRAVELS_WITH_DOOR_1`
- 2026-10-09: Built 2026-10-09 (eb27402f1cfc): RM_SpecimenCabinet displays novel finds using the Elder novelty key for beauty and RM_SpecimenMuseum mood behind research and a toggle. Commit eb27402f1cfc. `SPECIMEN_CABINET_DISPLAY_1`
- 2026-10-09: On 2026-10-09, Twilight light-wells were updated (c4cf38958c35) to check the current lane map so they never open inside a bottom river. Commit c4cf38958c35. `TWILIGHT_WELL_AVOIDS_CURRENT_1`
- 2026-11-05: Filed 2026-11-05 to give the Chill floor a passage-sized sea giant (body size >= 8) by enlarging RM_Hesuun or adding a new cold hydrocarbon giant. `CHILL_TITAN_POPULATE_WAX_GIANT_TOO_SMALL`
- 2026-12-10: Filed 2026-12-10 for RimWorld 1.7 frostbiteVulnerability BodyDef config errors on RM_Bivalve and RM_SessileLattice; resolved during the 1.7 port. `RIMMANDRAKE_FIX_SESSILE_BODIES_FROSTBITE_CONFIG_ERROR`
