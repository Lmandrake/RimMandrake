# Pyrelands 0.2.0, Stage 6 visit 1 (ArchSmall)

Driver: detached BENCH helper, item RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_ACCEPTANCE_VISIT_ONE. Game: ArchSmall, tier pyrelands (small list).

## Progress
- 03:27 PST: precondition `in_game 0.2.0` holds; item claimed; ArchSmall bridge taken. SteveDesktop lane rows (P_firefoam_aim PASS, P_gate UNMEASURED, four chain rows COULD NOT LOOK as off-tier) already in rows.jsonl.
- 03:46 PST: ArchSmall on tier pyrelands (19 mods), companion deployed (--gm), UtinniPatches drift deployed (RUT_FleetFlier.xml) and restarted; gate A CLEAN; fresh site NS_Pyrelands_site_1_417df172fdb5_v020v1small (tile 190), gate B CLEAN. Batch 1 (short chains) running via scripts/runner.sh.
- 04:34 PST: batch 1 (28 short chains + 2 scripts) done: all PASS but firehawk far-hawk rows (2 FAIL), furnace_room (FAIL), fire_sense_roster_toggle_off (FAIL), scorchfruit_fire_born (UNMEASURED: a site colonist burned, governor stop), P_gate (UNMEASURED: getters gone in 0.2.0).
- 05:05 PST: three wrong checks repaired, each red on its plant and green on the real build: furnace_room (SITE: marble outcrop's rock-roof collapse queue holed the new room; _open_ground + 5-tick settle), firehawk far plot (SITE: unfertile fixed plot; _open_ground), fire_sense roster row (HARNESS: 0.2.0's gate leaves the biome toggle out, check inverted).
- 05:50 PST: scorchfruit: first run's burn traced (APPARATUS: after plant_census's day a site colonist took GoSwimming to the lit pad's edge; probe evidence/scorch_burn_probe_after_census.json); site colonists now drafted through the burn; off-burn control moved off a SteamGeyser (SITE). Real run all PASS; offburn and unburned plants each FAIL. P_gate: getters gone in 0.2.0 (HARNESS, no bar needs it).
