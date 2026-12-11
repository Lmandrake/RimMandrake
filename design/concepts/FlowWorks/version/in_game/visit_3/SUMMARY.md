# FlowWorks 0.2.0, in-game visit 3 (Stage 6)

Driver: RIMMANDRAKE_DRIVE_FLOWWORKS_IN_GAME_VISIT_THREE_RUN_THREE (detached, BENCH seat), game Steve2 (SteveDesktop), started 2026-12-10 7:38 PM PST.

## Progress
- 7:45 PM: 35 rows already in rows.jsonl from the test lane on Steve2 (34 PASS, sc_canal_film_crops FAIL UNRESOLVED, unclassed). Owed with no row: WATER_ONE_SURFACE_LIVE, sc_ladder_weight, sc_tank_port_first_hose, sc_tar_sheet_fire. Bridge of Steve2 taken.
- 7:48 PM: sc_canal_film_crops rerun on Steve2: 11/11 PASS, 0 errors, BUT on a 28-mod list an earlier lane job left loaded (not the flowworks tier): that row is APPARATUS FAULT / UNMEASURED and decides nothing. The 19:05 lane row (only FILM_no_new_error_line failed, on one vanilla Anomaly "Research book had no valid projects" error; FlowWorks makes no books) is classed ENVIRONMENT FAULT.
- 7:56 PM: the four flowworks_list checks need three workshop mods absent on SteveDesktop: copied into Steve2's own Mods (VE Chemfuel 2792917473, More Ritual Seats 3411913071, Dubs Bad Hygiene Lite 2570319432) with the fixtures and walk saves from ArchSmall's Saves. All four games then held by other runs (ArchBig Pyrelands, ArchSmall UtilityCreatures, Steve1 quiet maps, Steve2 a Pyrelands lane job).
- 8:14 PM: lane jobs queued for this visit: sc_canal_film_crops (J20261211T040345Z-f4679a, tier flowworks) and sc_tar_sheet_fire (J20261211T041350Z-a39de5, tier flowworks_list; the three workshop mods copied into Steve1's Mods too, so the tier resolves on either Steve game). WATER_ONE_SURFACE_LIVE, sc_ladder_weight and sc_tank_port_first_hose have no lane route (stage6_checks.py place: no program reads their verdict): driven by this run on the first free game; the walk save needs ArchSmall or ArchBig.
