# Residual RimWorld 1.6 census, 2026-12-04

Item `RIMMANDRAKE_CENSUS_RESIDUAL_ONE_SIX_IN_EVERY_AREA_HE_ASKED`. The owner's order (4:22 PM PST 2026-12-04):
"check for any residual 1.6 in any other areas as bit you today".

This page lists each place where the project still names, assumes or demands RimWorld 1.6. Each place has a class and
its evidence. The fixes of this run follow.

State of the games when the census ran: ArchBig, Steve1 and Steve2 read 1.7.5028 rev893. ArchSmall reads 1.6.4871
rev590 on purpose (Ignition's visit 2). Measured with `game_version.py check` on Archmagi and over SSH on SteveDesktop.

Method: a text search of every tracked file for the version strings (`1.6.4871`, `RimWorld 1.6`, `"1.6"`, `<v1.6>`,
`/1.6/`, `version-1.6`, `rimsage16`, `net472`, `RimWorldWin64`), a read of each hit, and a run of the tests that touch a
game path under three settings: Archmagi, `RM_HOST=stevedesktop`, and ArchSmall moved to 1.7 (`RM_GAME_VERSIONS_FILE`
with no exception). No game was loaded.

## Classes

| class | count | meaning |
|---|---|---|
| BREAKS NOW | 12 causes | wrong on a 1.7 game today, on a pipeline or lane path. All 12 are fixed in this run. |
| BREAKS AT ARCHSMALL'S MOVE | 2 | works today only because ArchSmall expects 1.6. Both are fixed in this run. |
| FALSE TEXT | 10 sentences | fixed in their files, except the one in `CLAUDE.md` (for the Conductor, below). |
| NEEDED FOR NOW | 12 | the mods' 1.6 compile references, ArchSmall, and what Ignition's visit reads. Kept. |
| DEAD or not worth the touch | 14 | one line each, no ticket (test 1 fails). |
| COULD NOT LOOK | 5 | each with its reason. |

## BREAKS NOW, fixed in this run (test red on the parent, green on the fix)

1. **The two red self-tests.** `selftest_second_game_sites.py` (5 FAIL) and `selftest_second_game_mutants.py` (CONTROL
   RED) died at `import modset_builder`: `game_paths.GAME_DATA` refused the fake install of `fake_two_games.py`. The fake
   install read 1.6 in its `Version.txt` and had no `Data` folder, so the refusal said "Put a 1.6 install back".
   Fix: the fake install has a `Data` folder, as a real one does. Red: 5 FAIL. Green: sites PASS, mutants
   "0 of 85 not caught". No standing set ran these two tests, so a pipeline test row now runs the sites test whenever
   its inputs change (`pipeline_tests.d/tests/Utils.selftest_second_game_sites.py.json`, `any_change`).
2. **The refusal that told an agent to restore 1.6.** `game_paths.game_data()` ended with "Put a 1.6 install back
   (Steam > RimWorld > Properties > Betas > version-1.6)". It now names the version that the games run (1.7) and a copy
   under `backups/rimworld-1.7*`. Test: a new row in `selftest_game_version_guard.py`, red on the old text, green.
3. **`selftest_game_instance.py` under `RM_HOST=stevedesktop`.** `kept_copy_outlives_a` wrote a literal 1.6
   `Version.txt`. Steve2 expects 1.7, so the copy was refused with an uncaught `Refused`. The test now writes the version
   that game b expects. Red: Traceback under stevedesktop. Green: PASS under both hosts.
4. **`selftest_game_hold_split_install.py`** was red under stevedesktop and with ArchSmall moved (3 FAIL, "Steve2
   expects 1.7"). Its fake machine now has its own version setting, as `fake_two_games.py` has. Green in all three
   settings.
5. **`modsconfig_from_save.py --out`** stamped the list with the save's version. Every walk save made before the move
   records 1.6, so 1.7 reset the list. The list now carries this game's version when the major.minor differs. Test:
   `selftest_modsconfig_from_save.py`, red (stamp 1.6.4871 for a 1.7 game), green.
6. **`modlist_swap.py`** copied a stored list over the live one byte for byte. `ModsConfig.MINIMAL.xml` reads
   1.6.4871 rev590 and `FULL.LATEST` 1.6.4871 rev591, so a direct `--minimal --apply` on a 1.7 game was reset to Core
   (the fault that left Steve1 with no bridge at 8:50 AM PST). The copy now gets the version of the game that reads it.
   The PRESWAP dedupe ignores the stamp, so a swap back makes no new archive. Test: two rows in
   `selftest_modset_version_stamp.py`, red, green.
7. **The two any-game deploy guards** (`art/enact.py` `game_running`, `modcheck/live_queue/prep_wsl.py`
   `game_running`) asked tasklist for `RimWorldWin64.exe` only. A 1.7 game runs as `RimWorld.exe`, so a deploy could
   write a DLL under a running 1.7 game. Both now use `game_instance.games()` (both exes; Blind stays "running" or
   "unknown"). Test: `selftest_deploy_guard_sees_one_seven.py`, red on the 1.7 case only, green. The sites test's text
   check now asks for the new call.
8. **`rimbridge_client.game_starts()`** counted `RimWorldWin64.exe` only. It read "no game runs" under a 1.7 game, so an
   in-flight call marker read moot while its game ran. Test: `selftest_rimbridge_game_starts_both_exes.py` (Windows
   python, faked process table), red on RimWorld.exe, green.
9. **`steve_reading.py`** counted SteveDesktop's games by `RimWorldWin64` only (the status page's `game=` count). On
   Archmagi, with ArchBig on 1.7 and ArchSmall on 1.6 both up, the old line read `game=1` and the new one `game=2`.
10. **Telemetry** (`telemetryd.py` `rm_game_process_up`, `games.py` look, `games_serve.py` pids, `tps_observer.py`)
    read `rimworldwin64.exe` only. The `rm-telemetry-*` timers run these. A live 1.7 game read "down (pid ..., which
    wrote the newest row, is gone)". New `host.game_pids()` (both exes). Test: a new row in
    `selftest_telemetry_games.py`, red with that exact line, green (141/141; `selftest_telemetry.py` 173/173). The
    `games_serve.py` parse, against the real process list with two games up: old `[31668]`, new `[9740, 31668]`.
11. **`lint_harmony_targets.py`** read a fixed Steam path `RimWorldWin64_Data/Managed`. ArchBig's 1.7 install has no
    such folder, so the lint read UNMEASURED with 838 targets unresolved. It now reads the install that `game_data()`
    picks (the reference version's). On this machine: unresolved 838, then 6; ok 58, then 891. Test: a row in
    `selftest_loader_version_follows_reference.py`, red, green.
12. **The loader-folder readers** (`modcheck/patch_targets.py` VERSION, `def_index_build.py` GAME_VERSION,
    `genome_scan.py` GAME_VERSION, `costlist_resolve_check.py` VER, `northstar_driver/biome_preflight.py`
    `load_folder_roots`) each held a literal "1.6". They now read `RimWorldReferenceVersion` (`game_version.reference()`).
    Nothing changes today, because the reference is 1.6. When the reference moves, they follow it and do not go on
    reading each Workshop mod's 1.6 folders unseen. Test: `selftest_loader_version_follows_reference.py`, 5 FAIL with a
    1.7 setting, then green. (Class: it breaks at the reference move. It is listed here because it is one cause with a
    known fix.)

## BREAKS AT ARCHSMALL'S MOVE, fixed in this run

- `selftest_game_instance.py` `kept_copy_outlives_a` and `selftest_game_hold_split_install.py` (items 3 and 4 above).
  Both passed on Archmagi only because `game_versions.json` keeps ArchSmall on 1.6.
- Measured green with ArchSmall moved (`RM_GAME_VERSIONS_FILE` with no exception): selftest_steve_worker,
  rw_game_up_wait, rw_game_wait, rw_game_down, build_deploy, companion_stage, game_hold_split_install (after the fix),
  log_route, modset_version_stamp, game_health_check, modset_reset_repair, game_version_guard, game_paths_env,
  build_match. All of these are also green under `RM_HOST=stevedesktop`.

## FALSE TEXT

Fixed in their files:
- `src/RimMandrake/Utils/game_paths.py`: the "Put a 1.6 install back" refusal (item 2).
- `src/Directory.Build.props`: the compile guard's "Restore a 1.6 install". It now says that the mods need only the
  assemblies of a 1.6 install, never a game on it, and names the two 2026-12-03 copies.
- `skills/rimworld-modding/SKILL.md` §1c: "the hosted `rimsage` is 1.6". On 2026-12-04 it answered
  `list_directory Defs/Core/MaterialDefs` (only 1.7 has it) and serves Waylith code, so it is 1.7 now.
- `skills/rimworld-modding/SKILL.md`: "For C# that `rimsage` misses, read the decompiled 1.6 tree". It now says to read
  the tree of the build that you work on.
- `skills/rimworld-modding/references/csharp-and-loading.md`: "Output the DLL to `<ModName>/1.6/Assemblies/`". Our mods
  use `Assemblies/`.
- `skills/rimworld-modding/references/traps-tooling.md`: "generated by the running 1.6 game". It now names the frozen
  dump's version.
- `skills/README.md`, `skills/rimworld-crew-and-nemesis-events/SKILL.md`, `skills/rimworld-custom-incidents/SKILL.md`,
  `skills/rimworld-art-evaluation/references/prompts/preamble.md`: "RimWorld 1.6 events / incidents / mod" became
  "RimWorld ...".

For the Conductor (not edited here, by the brief):
- `CLAUDE.md` line 1: "# RimMandrake: a RimWorld 1.6 mod project (a Jawa scavenger clan on a desert world)". The games
  run 1.7, and the mods compile against 1.6.

Kept on purpose: dated source facts read on 1.6 ("RimWorld 1.6 `GenPlace` ...", `flight.md`, `layer-mechanics.md`,
the quest corpus, and the measurements in `skills/rimworld-ideoligion/references/*`). Each one says which build it read.
None of them tells an agent to use, restore or expect 1.6. Whether each fact still holds on 1.7 is not looked at
(COULD NOT LOOK, below).

## NEEDED FOR NOW (kept; each with what it still serves)

| what | serves | its removal |
|---|---|---|
| `RimWorldReferenceVersion` 1.6 in `src/Directory.Build.props`, `_RwInstK`/`_RwInstS` (the two backup paths), the Harmony `1.6\Assemblies\0Harmony.dll` reference | every mod's compile (net472 against 1.6 assemblies) | the Conductor's call, at the reference move |
| JawaBench's 1.6 branch (`JawaBench.BridgeTools.csproj` `JawaRimWorld == 1.6`, `bridgetools/build.py` `TARGETS`) | ArchSmall's companion while Ignition's visit runs | after ArchSmall moves |
| `src/RimMandrake/Utils/game_versions.json` `"ArchSmall": "1.6"` | the version guard for ArchSmall | delete the line when ArchSmall moves |
| ArchSmall's install, `D:\ClaudeWork\rimmandrake\instances\b\game` (1.6.4871 rev590) | Ignition's visit 2 | after ArchSmall moves |
| `D:\ClaudeWork\backups\rimworld-1.6.4871-rev590-archsmall-2026-12-03` (Archmagi) | `_RwInstK` compile references; `rimsage16`'s build input (`build_servers.sh` G16) | after the reference move |
| `D:\ClaudeWork\backups\rimworld-1.6.4871-rev590-steve1-2026-12-03` (SteveDesktop) | `_RwInstS`: the only 1.6 compile references on SteveDesktop, whose games are both 1.7 | after the reference move |
| `rimsage16` in `.mcp.json` | questions about our committed 1.6 DLLs and ArchSmall | after the reference move |
| the frozen `official` def dump `OFFICIAL-2026-08-29`: 1.6.4871 rev591, 584 mods | "the only design target"; a 1.7 def change is not in it | a re-freeze is the Conductor's act |
| `game_paths.game_data()` reads the reference version's Data (1.6) first | def readers check against 1.6 while the games run 1.7 | moves with the reference |
| 135 of 135 `About.xml` files list only `<li>1.6</li>` in `supportedVersions` (and `lint_xmlonly_defs.py`, `lint_gravshiplanding_defs.py` and `gen_races_mod.py` require or write 1.6) | they load on 1.7 (measured by the cutover); 1.7 lists them as built for an older version | the Conductor's decision (below) |
| 3 `LoadFolders.xml` files with `<v1.6>` only (DesertVehicleReskin, JawaIonWeapons, Sarlacc) and `RimDefDump/1.6/` | on 1.7, `ModContentPack.InitLoadFolders` (rimsage17) loads the newest defined version not above the game's, so 1.6 loads | none needed |
| 112 stored lists under `infrastructure/state/modlists/` stamped 1.6.4871 (`MINIMAL`, `FULL.LATEST`, ...) | history and restore points; every writer now stamps at write (`modset_builder.write_config`, `runner.stamp_list_version`, `modlist_swap.swap`) | none needed |

## DEAD or not worth the touch (one line each, no ticket)

- `modset_builder.py --restore-full` copies `FULL.LATEST` (1.6 stamp) unstamped. Full-list testing is retired until integration.
- `modaudit/defscan.py` writes "1.6" when FULL.LATEST has no version. This is the full-list audit, retired until integration.
- `rimflow/build_match.py` `_read_deps` reads `modDependenciesByVersion/v1.6`. No repo About.xml uses `ByVersion`.
- `bridgetools/nulltex_probe.py --offline` reads Steam's 1.6 `UnityEngine.IMGUIModule.dll` and two Workshop `1.6/Assemblies` paths. It is a hunt tool of 2026-11-02.
- `bridgetools/crash_watch.sh` watches `RimWorldWin64.exe` only. It is a hunt tool of 2026-09-05.
- `coldstart_crashes.py` reads WER reports for `RimWorldWin64.exe` only. Its only caller is `prove_tps_startup_no_bg_jit.py`.
- `belt_watchdog.py` falls back to a `RimWorldWin64.exe` tasklist only when PowerShell fails. The main path uses `game_instance` pids.
- `infrastructure/stevedesktop/game_audio_route.ps1` waits for `RimWorldWin64` by name. The route is off (`RW_GAME_AUDIO_TO` empty; its last log is 2026-11-21). risk: when it is turned on for a 1.7 game, it ends `NO_PID`.
- `ilprobe/meta.py`, `ilprobe/meta_core.py`, `save_class_census.py` and `HugeThings/northstar/measure_reefback_*.py` read Steam's `RimWorldWin64_Data/Managed`. These are research and census tools.
- Research tools with fixed Workshop `/1.6/` paths: `extract_mlie_sounds.py`, `gen_vehicle_register.py`, `gen_races_mod.py` (WS paths), `rimbench/gl_schema_census.py`, `rimbench/gl_emit.py`, `save_donor_census.py`, `save_donor_rewrite.py`, `donor_pack_port.py`, `donor_code_census.py`, `sheet_donor_code_creatures.py`, `gl_landforms_evidence.py`, and the `gravship-layout` skill path.
- Fixture strings in self-tests (`gameVersion: "1.6.4871"` and the like) are test data, not a version demand.
- `rimflow/look_judge_calibration.py` holds a fixture `<li>1.6</li>`.
- Old comments that describe the 1.6 layout beside the 1.7 one (`rw_game.sh`, `worker.py`, `game_paths.py:191`, `launch_behind.py`) are true.
- The control store holds no 1.6 setting. Only history acts and the `game:a` switch note (true text) name 1.6. Neither Archmagi's nor SteveDesktop's systemd units name 1.6.

## COULD NOT LOOK

- Whether the 1.6 walk savegames and the canonical world save load cleanly on 1.7. The brief forbids a game load. The
  `game:a` switch note says that GSS's walk save was loaded on ArchBig 1.7.
- Whether `RimDefDump` (1.6/Assemblies, loaded by fallback) captures on 1.7. No game was loaded.
- Whether the 1.7 companion writes the TPS record that telemetry reads (the 1.6 companion's sampler faulted on 1.7).
  The telemetry fix makes the process side right. The writer side is not looked at.
- Whether each dated 1.6 source fact in the skills still holds on 1.7, one by one. GameVersionDiff's page
  (`design/RimMandrake/rimworld_1_6_vs_1_7_source_diff_2026-12-03.md`) covers our DLLs' targets, not the prose.
- The Workshop check on SteveDesktop read "0 mod(s) that Steve1, Steve2 load(s) checked for 1.7". The census did not
  look at why 0.

## For the Conductor's decisions

1. `CLAUDE.md` line 1 says "a RimWorld 1.6 mod project".
2. Whether to add `<li>1.7</li>` to the 135 `About.xml` files (the mods load on 1.7; the game's mod list marks them
   outdated). The three lints and `gen_races_mod.py` would follow.
3. When to move `RimWorldReferenceVersion` (and with it the def readers, `GAME_DATA` and the Harmony lint) to 1.7, and
   whether to re-freeze the `official` dump on 1.7. Until then, the defs are checked against 1.6 while the games run 1.7.
4. After ArchSmall moves, remove: its line in `game_versions.json`, its 1.6 install, JawaBench's 1.6 branch, and (at the
   reference move) both 1.6 backups, `rimsage16`, `_RwInstK`/`_RwInstS` and the Harmony 1.6 path.

## Fresh reads of the fixes (`fresh_reader.py read --fix`, sealed under `D:\ClaudeWork\scratch\rimmandrake\fresh_reads\`)

| fix | reader's repair (landed) | what the reader fixed |
|---|---|---|
| `e000b8dd7e6` (game_paths, fake_two_games) | `69482fb5c176` | `World.a_saw()` did not read the log sub-folder that a fake 1.7 launch writes (`FAKE_A_LOG_SUB=Logs`) |
| `c4b00c32c27` (modlist_swap, modsconfig_from_save) | `861aec99907e` | `modlist_swap --enable/--disable` (`write_live`) now stamps the version too; `modsconfig_from_save --out` refuses the live ModsConfig |
| `808a27bcab9` (game-process readers, telemetry) | `443185e7ab78` | an `art/enact.py` X-ban retry fault (not 1.6), and repairs in `prep_wsl.py` and `steve_reading.py` with their tests; one telemetry finding withdrawn as outside the boundary |
| `f0fe6e01b7b` (loader readers, Harmony lint) | `3780d9506e83` | five offline-reader false results (XPath unions in `costlist_resolve_check`, `LoadFolders` selection in `genome_scan`, and others; `selftest_offline_reader_repairs.py`) |

Each read ended with its repair. No third read is owed (§Code is clean when its promises are tested).
