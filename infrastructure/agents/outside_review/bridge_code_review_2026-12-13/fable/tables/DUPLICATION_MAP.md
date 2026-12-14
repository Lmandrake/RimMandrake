# Bridge duplication map (scanned tip `2f6fbda88c`)

Each group is a set of tools or helpers that do the same job. The numbers after a tool are
`static mentions / calling files` from `tool_usage.csv` (Python outside proofs and selftests, plus proofs).

**How each group was found.** Groups marked `[measured]` rest on the code's own text (a description that names the
overlap, or the merged report's finding of the same fault in both members) or on a count. Groups marked `[guess]` rest
on tool names and the first line of each description only: I did not read the tool bodies, so a member may do more than
its name says. Treat a `[guess]` group as a lead to read, not as a ruling.

## Tools: more than one way to do one job

| group | members (mentions / files) | evidence |
|---|---|---|
| Reflective read of a live object | `read_paths` 37/12 · `comp_read` 40/24 · `map_comp_read` 30/15 · `thing_read` 25/12 · `thing_ambient_temp` 3/2 · `type_probe` 23/13 · `mod_settings_field` (read half) 618/198 · `mod_settings_fields` 27/16 · `deepfire/comp_coats` 9/2 | `[guess ~75%]` `read_paths`' own description covers private fields, statics of a mod, comps by class and def values, which is the job of each other member |
| Reflective write of one field | `comp_set` 12/10 · `map_comp_set` 1/1 · `mod_settings_field` (write half) · `debug_settings` 57/19 · `prefs` 8/4 · `difficulty_tune` 21/6 | `[guess ~65%]` each writes one named field on a different root object |
| Single form beside its batch form | `set_terrain` 55/15 with `set_terrain_batch` 334/153 · `pawn_get` 143/54 with `get_pawns_batch` 9/7 · `power_net` 42/16 with `get_power_nets_batch` 7/3 · `list_things` 569/202 with `list_things_batch` 2/0 · `mod_settings_field` with `mod_settings_fields` | `[measured]` the batch descriptions call themselves "the batch twin of" the single form |
| Let game time pass | `run_until` 31/6 · `safe_advance` 104/43 · `scene_slice` 11/3 · `order_pawn` (walks, then waits) 131/41 · platform `rimworld/step_game_ticks` 298 mentions | `[measured]` four companion tools and one platform tool advance ticks; the v2 design names `run_until` as the one that stops on the exact tick |
| Run a scripted scene inside the game | `playtest_start/status/collect` (FlowWorks, 3 tools) · `gss_playtest_start/status/collect` + `gss_stage` (4 tools) · `run_scenes` 8/2 · `scene_slice` + `run_until` | `[measured]` two near-copies: the merged report files the same run-id collision in both (`gss-run-id-collides-within-a-second`, `playtest-run-id-second-collision`) |
| Send a raid or incident | `fire_raid` 8/4 · `raid_shape_fire` 2/1 · `fire_incident` 60/17 · `storyteller_fire` 23/8 · `lord_assault_spawn` 17/9 · `incident_schedule` 6/4 | `[measured]` the `rimbridge` skill's own routing table lists four of these as ways to "stage a raid" |
| Remove things from a map | `destroy_batch` 442/146 · `destroy_bulk` 45/24 · `clear_area` 35/22 · `kill_hostiles` 107/60 · `wipe_cell` 0/0 | `[guess ~60%]` filters differ (rect, category, faction); all end in Destroy |
| Spawn things | `spawn_batch` 296/93 · `spawn_fill_area` 2/2 · `spawn_variant` 1/1 · platform `rimworld/spawn_thing` 62 mentions | `[guess ~70%]` |
| Explosion | `explosion_at` 21/11 · `map_explosion` 2/1 | `[guess ~80%]` both call the engine's explosion at a cell |
| Ground glow at a cell | `glow_at` 26/10 · `deepfire/glow_at` 6/3 | `[measured]` both descriptions name `GlowGrid.GroundGlowAt` |
| Paint a building | `paint_building` 8/4 · `deepfire/paint_building` 2/1 | `[guess ~80%]` |
| Bill add | `bill_add` 14/11 · `bill_add_legacy` 0/0 | `[measured]` the legacy tool's description says it was renamed on 2026-08-29 after a name collision |
| Grant an ability | `grant_ability` 4/0 · `pawn_psychic action=grant` 0/0 | `[measured]` `grant_ability`'s description opens "OVERLAPS jawa/pawn_psychic action='grant'" |
| Force a pawn's health or mind | `pawn_health` 71/38 · `pawn_severity_adjust` 3/2 · `pawn_restore_part` 0/0 · `pawn_force_incapacitate` 183/84 · `pawn_mental` 35/14 · `pawn_force_mental_break` 14/8 | `[guess ~55%]` the merged report files the same false-success shape in three of them |
| Genes and xenotype | `pawn_genes` 3/3 · `set_pawn_xenotype` 10/1 · `clear_xenogenes` 0/0 · `gene_random_set` 0/0 · `gene_reimplant` 0/0 | `[guess ~60%]` |
| Pawn looks | `set_pawn_style` 9/1 · `set_pawn_appearance` 0/0 | `[guess ~75%]` both set hair, colour and body |
| Faction relation | `set_faction_relation` 1/1 · `faction_relations_set` 0/0 · `faction_relations_get` 3/1 · `list_factions` 28/11 | `[guess ~70%]` |
| Snow and sand depth | `set_weather_buildup` 10/3 · `depth_grid_set` 0/0 | `[guess ~75%]` |
| Drop a map | `map_drop` 22/13 · `settlement_remove` 11/5 | `[measured]` `settlement_remove` describes itself as "remove a settlement OR drop a map" |
| Per-tick timing of one kind of object | `thing_tick_timing` 4/0 · `map_comp_timing` 13/8 · `game_comp_timing` 7/1 | `[measured]` the merged report files the same cleanup fault in two of them |
| Frame rate and health record | `tps_report` 10/3 · `health` 12/2 · `health_profile` 38/5 · `time_perf` 24/12 · `telemetry_mark` 4/3 · `telemetry_tier` 1/1 | `[guess ~50%]` may be one record read at several depths |
| Read the game log | `drain_log` 107/42 · `first_exception` 12/2 · platform `rimbridge/list_logs` 72 mentions | `[guess ~60%]` |
| Take a picture | `take_screenshot` 46/31 · `artboard_capture` 19/11 · platform `rimworld/take_screenshot` 47 and `rimworld/screenshot_cell_rect` 107 mentions | `[guess ~60%]` the artboard path is off-screen, so it is a real second capability; `jawa/take_screenshot` beside the platform's is the candidate |
| Companion tool beside a platform tool | `set_game_speed` 41/13 with `rimworld/set_time_speed` 74 · `colonists_every_map` 14/3 with `rimworld/list_colonists` 43 · `letter_list` 34/16 with `rimworld/list_letters` | `[guess ~50%]` the companion form may exist because the platform form misbehaved; that reason is in the trap files, which I did not read |

Counting one survivor per group, these groups hold about 95 tools, of which about 60 are the second or later way to do
a job `[guess ~60%, by name]`.

## Tools that belong to one mod, inside the generic companion

59 tools, about 7,200 lines, 21 of them with no Python caller `[measured by name pattern; list in tool_tiers.csv,
column mod_specific]`: `deepfire/*` (8), `flowworks_*` and `canal_*` (14), `liquid_look_*` (3), `oracle_*` (3),
`gss_*` (4), `playtest_*` (3), `lore_stage_*` (2), `visibility_*` (2), `vehicle_*` (3), `swcp_*` (2), `kcsg_place`,
`vge_spawn_structure_skyfaller`, `cathedral_attitude_set_stage`, `inhabited_settlement_create`, `heat_events`,
`faction_territory_settings`, `research_reinvented_reset`, `seabed_layer_probe`, `shade_probe`, `shadegrid_read`,
`droid_format_tier`, `rimdefdump_run`, `pipe_net_info`, `processor_fill`, `fishing`, `study_record`, `mod_hooks`.
`mod_hooks` is itself the v2 answer to this group: a mod compiles in its own test hooks and the companion reaches them.

## Python: copied helpers

| group | size | evidence |
|---|---|---|
| A `call` wrapper defined per script | 76 files in `bridgetools\*.py` define `call`; 19 copies have the same 6-line body | `[measured]` `py_identical_functions.csv` |
| A `connect` helper per proof | 14 files in `bridgetools\*.py` define `connect` | `[measured]`; the merged report's exit-code family (30 causes) is the cost |
| Functions with an identical body in 3 or more files | 97 groups, 2,843 lines beyond the first copy of each | `[measured]` over `bridgetools`, `Utils`, `rimflow` and the mods' Python; `since_mark` (9 copies), `_to_windows_path` (11), `_raw` (14), `kvparse` (11), `_unmeasured` (8) lead |
| A hard-wired `Player.log` path | 4 independent constants | `[measured]` merged report, `family-hardwired-one-six-player-log` |
| Client stacks a script can import | `rimbridge_client` (named in 304 files) · `northstar_driver` (181) · `validation_core` (158) · `scene` (67) · `rimdrive` (65) · `scenes\scenelib` (25) | `[measured]` counts of files that name each. `rimdrive\session.py` and `scenelib.py` import `rimbridge_client`. `northstar_driver\transport.py` holds its own `tools/call` and no import of `rimbridge_client`; whether it is a second live transport or a recorder I did not read |

## C#: repeated per-tool plumbing

| pattern | size | evidence |
|---|---|---|
| A main-thread call written out at each site | 505 `InvokeAsync` sites; 374 omit the cancellation token, in 95 files | `[measured]` `contract\origin_main.json`, check `invoke_without_token` |
| `success` computed by hand in each tool | 28 verified and 9 unverified false-success Problems, each its own code path | `[measured]` merged report v3 |
| A description written by hand beside the code it describes | 49 verified description mismatches; 517,542 characters of description text over 473 tools | `[measured]` merged report v3; character count from the contract file |
| Same-name static helpers in 3 or more companion files | 46 names (`Install` in 17 files, `OnMain` in 8, `Clip` in 4, `Refusal` in 5, `Ok` and `Fail` in 4 each) | `[measured]` `cs_same_name_statics.json`. Same name is not proof of same body; I did not compare bodies |
