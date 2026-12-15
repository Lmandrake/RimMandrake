# The tip check on SteveDesktop: the side-by-side trial and its decision

Item: `RIMMANDRAKE_MOVE_THE_TIP_CHECK_TO_STEVEDESKTOP_AND_MAKE`. Trial run on SteveDesktop on 2026-12-15, 7:24 AM to 11:06 AM PST.
Instruments: `trial.py` (the trial) and `waste.py` (the count of re-runs that no landed change touched, the item's
work step 5), both in this folder.

## Decision: DO NOT MOVE

The tip check stays on Archmagi. Three causes, none of them a one-file repair:

1. **SteveDesktop reads green where it cannot look.** `selftest_game_version_guard.py` builds a net10.0 companion probe.
   SteveDesktop has no .NET 10 SDK that the WSL side can run: WSL `~/.dotnet/dotnet` dies in `AutomaticEncodingRestorer`
   (no libicu), and Windows `dotnet.exe` has SDK 8.0.428 only. The test prints `COULD NOT LOOK companion probe fixture`
   and exits 0. On `0cea7c3b9cb2` and `5d2167e2c818`, Archmagi read the real break (CS1061, `OnMain` not found,
   repaired by `047d042eac`) and SteveDesktop read green. A tip check on SteveDesktop would have moved the last-verified pointer (`~/rm/tip-check/pointer.json`) past a
   broken companion build.
2. **SteveDesktop reads 6 checks red that Archmagi reads green** (set U: all 600 checks of the 4 days, once each, at `8492ec7e2044`; the checks' inputs did not change
   between Archmagi's last green and that commit, except where noted):
   - `selftest_rimbridge_game_starts_both_exes.py` and `selftest_winbuild_stage_freshness.py`: a Windows `.exe` started
     from a systemd user unit fails with `Invalid argument` (WSL interop). `selftest_winbuild_stage_freshness.py`'s
     inputs changed after Archmagi's last green (`3b7635dbb4d0`).
   - `selftest_tweak.py`, `selftest_accept_tweak_no_reader.py`, `selftest_accept_tweak_readers.py`:
     `tweak.Refused: Install strace beside bwrap before running an offline Tweak`. Archmagi has no strace either and
     reads these green at `bce0481eba21` with the same inputs. The cause on SteveDesktop is not read.
   - `selftest_scratch_reap_work_bounds.py`: `sweep_tmp pass-2 ... (walks=0, work=0)`. Its input
     `scratch_reap.py` changed after Archmagi's last green (`cf99e96611e9`).
   On SteveDesktop each of these would read red on main: no break found, a fix ticket filed, and the check blind to a
   real break until repaired.
3. **SteveDesktop takes 1.7 times the wall time.** Same 3 workers, same `rm-verifier.slice` (CPUQuota 400%,
   MemoryMax 8G), and the verifier lock taken per commit as the tip check takes it. On the 6 green commits of set F (10 commits that Archmagi judged in one run, every
   check run again):
   Archmagi 1366 s, SteveDesktop 2317 s; slower on 6 of 6. Over all 10: slower on 7. The summed check seconds:
   Archmagi 5036, SteveDesktop 9596. Cause: one Python thread runs 2.4 times slower on SteveDesktop
   (sha1 and sum loop: 2.66 / 2.86 / 2.71 s on SteveDesktop, 1.17 / 1.12 / 1.05 s on Archmagi at load 27 on 14 CPUs).
   SteveDesktop is an i9-10900K (WSL: 18 CPUs), Archmagi a Core Ultra 5 245K (14 CPUs). SteveDesktop's Windows side was
   27-30% busy (three RimWorld games, one dllhost). WSL's `/proc/loadavg` does not show that load.

SteveDesktop was reachable for the whole trial.

## Verdicts that differ because Archmagi read its own machine state

These differences are Archmagi's false reds. SteveDesktop's green was the right reading. Each has a landed repair:

- `selftest_scene_conversion.py`, 22 commits from `49b049df5f81` to `25d80b4a9cdb`. The fake world read the live
  ArchBig game's `site_watch` journal on the shared disk (`REFUSED: RUN_ACTIVE`). Repaired by `7e0760e73d`.
- `selftest_game_deploy_unit.py`, `ec97c4156695` and `cf99e96611e9`. The test read the machine's own `host_games`,
  which on Archmagi names SteveDesktop's games. Repaired by `bbfb25d10c`.
- `selftest_weekly_reds.py` and `selftest_test_budgets.py`, `d7c3357e2bc9`. The unit under test reads
  `/home/mandrake/rm/nightly`, which exists only on Archmagi. Archmagi's tip check ejected `741694b0c155` on this red.
  The fix landed as `5e30517d1c32`.

## Trial sets

- F: 10 commits that Archmagi's tip check had judged in one run each (4 red, 6 green), every check that it ran
  there, run again on SteveDesktop. Agreement on 607 of 610 check readings. The 3 differences are
  `selftest_scene_conversion.py` (above).
- R: every other commit that Archmagi's tip check judged with a new red from 2026-12-11 15:20Z to 2026-12-15 15:20Z
  (69 commits), and each check that read red there (155 readings). Agreement on 131. The 24 differences are all listed
  above. Wall times of R are not compared, because only the red checks ran.
- U: all 600 checks that Archmagi's tip check ran in those 4 days, once each, at `8492ec7e2044` (the newest commit
  that Archmagi judged). 594 green, 6 red (cause 2 above). Wall 2948 s, 8052 check seconds.

How the trial ran: `trial.py` checks each commit out on the tip lane's kept tree (`publish.full_head_tree`), runs the
checks through `tip_check._run`, and confirms each red alone. `trial.py` writes no pointer, files no ticket, raises no alarm and
offers no revert. `trial.py` ran as a transient unit in `rm-verifier.slice`, with the unit's environment and
`RM_DOOR_CACHE_MODE=off`, so every reading is a real run. `trial.py` ran `publish.py` and `tip_check.py` of origin/main at `21abd2f0e1`; Archmagi's runs used the code of
the last-verified pointer of their time.

### Set F, every commit

| commit | checks | Archmagi reds | SteveDesktop reds | Archmagi wall s | SteveDesktop wall s |
|---|---|---|---|---|---|
| `c0da3f6f54ac` | 21 | selftest_conductor_cards, selftest_restart_tidy_live_run, selftest_scene_conversion | selftest_conductor_cards, selftest_restart_tidy_live_run | 254 | 194 |
| `d4aad4fdce12` | 24 | selftest_conductor_cards, selftest_scene_conversion, selftest_work_starters_census | selftest_conductor_cards, selftest_work_starters_census | 223 | 251 |
| `04a3ccda35e1` | 70 | selftest_range_source_preparation | selftest_range_source_preparation | 218 | 381 |
| `2f5fe978e906` | 106 | selftest_conductor_cards, selftest_restart_tidy_live_run, selftest_scene_conversion, selftest_work_starters_census | selftest_conductor_cards, selftest_restart_tidy_live_run, selftest_work_starters_census | 1165 | 664 |
| `d24c63ec6cf0` | 64 | none | none | 216 | 442 |
| `f382d8d5f227` | 122 | none | none | 379 | 690 |
| `f1364f796841` | 43 | none | none | 198 | 242 |
| `a585b663128d` | 94 | none | none | 200 | 350 |
| `a317919f81dd` | 29 | none | none | 214 | 288 |
| `32dab182343d` | 37 | none | none | 159 | 305 |

### Set R, every commit

| commit | checks re-run | Archmagi reds | SteveDesktop reds | agree |
|---|---|---|---|---|
| `22dccf060659` | 6 | selftest_codex_review_fixes, selftest_list_dispatch, selftest_live_read_guard, selftest_rerun_relation, selftest_stage_ceiling_arrival, selftest_stage_ceiling_never_started | selftest_codex_review_fixes, selftest_list_dispatch, selftest_live_read_guard, selftest_rerun_relation, selftest_stage_ceiling_arrival, selftest_stage_ceiling_never_started | yes |
| `d1c657978368` | 1 | selftest_live_read_guard | selftest_live_read_guard | yes |
| `7c82f6ad2cd2` | 1 | selftest_work_starters_census | selftest_work_starters_census | yes |
| `54bf0eb02b14` | 1 | selftest_work_starters_census | selftest_work_starters_census | yes |
| `dc42683a520c` | 1 | selftest_live_judge_remediation | selftest_live_judge_remediation | yes |
| `19b4ee81de31` | 3 | selftest_conductor_cards, selftest_enomem_read_retried, selftest_never_refuse_conductor | selftest_conductor_cards, selftest_enomem_read_retried, selftest_never_refuse_conductor | yes |
| `a19d33c09796` | 3 | selftest_enomem_read_retried, selftest_gemini_lane, selftest_store_keys_have_readers | selftest_enomem_read_retried, selftest_gemini_lane, selftest_store_keys_have_readers | yes |
| `689aa7e3dab4` | 2 | selftest_gemini_lane, selftest_store_keys_have_readers | selftest_gemini_lane, selftest_store_keys_have_readers | yes |
| `0f908387d086` | 1 | tests_name_their_part | tests_name_their_part | yes |
| `2d7b24ebff4a` | 1 | selftest_owner_one_view | selftest_owner_one_view | yes |
| `9fd68365a42e` | 1 | selftest_close_repaired_in_run | selftest_close_repaired_in_run | yes |
| `abf22b929959` | 3 | selftest_live_judge_remediation, selftest_proof_restore_check, selftest_range_check_acceptance | selftest_live_judge_remediation, selftest_proof_restore_check, selftest_range_check_acceptance | yes |
| `1e53151af124` | 1 | selftest_range_check_acceptance | selftest_range_check_acceptance | yes |
| `1dafb35530d0` | 2 | selftest_range_check_acceptance, selftest_tests_read_no_live_settings | selftest_range_check_acceptance, selftest_tests_read_no_live_settings | yes |
| `b91b7879bcac` | 2 | selftest_range_check_acceptance, selftest_tests_read_no_live_settings | selftest_range_check_acceptance, selftest_tests_read_no_live_settings | yes |
| `ec97c4156695` | 1 | selftest_game_deploy_unit | none | NO |
| `cf99e96611e9` | 1 | selftest_game_deploy_unit | none | NO |
| `8700ce4ca65f` | 1 | lint_def_existence | lint_def_existence | yes |
| `919c728565da` | 1 | lint_def_existence | lint_def_existence | yes |
| `8bd8cd667ede` | 4 | selftest_accept_demand_line, selftest_brief_commands, selftest_demand_line, selftest_footer_prose | selftest_accept_demand_line, selftest_brief_commands, selftest_demand_line, selftest_footer_prose | yes |
| `75d02e3c2eee` | 6 | selftest_accept_demand_line, selftest_brief_commands, selftest_certificate_media_entry, selftest_control_settings, selftest_demand_line, selftest_footer_prose | selftest_accept_demand_line, selftest_brief_commands, selftest_certificate_media_entry, selftest_control_settings, selftest_demand_line, selftest_footer_prose | yes |
| `879c31d6cdd2` | 3 | selftest_bench_word_prose, selftest_effort_ladder, selftest_job_title | selftest_bench_word_prose, selftest_effort_ladder, selftest_job_title | yes |
| `f076bd174760` | 3 | selftest_bench_word_prose, selftest_effort_ladder, selftest_job_title | selftest_bench_word_prose, selftest_effort_ladder, selftest_job_title | yes |
| `a46b69d29401` | 2 | selftest_bench_word_prose, selftest_job_title | selftest_bench_word_prose, selftest_job_title | yes |
| `e3b1f87718a8` | 2 | selftest_bench_word_prose, selftest_job_title | selftest_bench_word_prose, selftest_job_title | yes |
| `6ee76c51ecb5` | 2 | selftest_bench_word_prose, selftest_job_title | selftest_bench_word_prose, selftest_job_title | yes |
| `77f1fad6a60e` | 1 | selftest_pipeline_control | selftest_pipeline_control | yes |
| `1ed927187eb0` | 1 | selftest_pipeline_control | selftest_pipeline_control | yes |
| `f7de6e526f24` | 1 | selftest_pipeline_control | selftest_pipeline_control | yes |
| `8ae13dea0b32` | 3 | selftest_any_provider_launch_kinds, selftest_one_live_run_per_mod, selftest_tick_names | selftest_any_provider_launch_kinds, selftest_one_live_run_per_mod, selftest_tick_names | yes |
| `ad348322b75b` | 4 | lint_def_existence, selftest_any_provider_launch_kinds, selftest_one_live_run_per_mod, selftest_tick_names | lint_def_existence, selftest_any_provider_launch_kinds, selftest_one_live_run_per_mod, selftest_tick_names | yes |
| `e8df7804e77d` | 2 | selftest_range_maps, selftest_work_bundle | selftest_range_maps, selftest_work_bundle | yes |
| `062406496584` | 1 | selftest_work_bundle | selftest_work_bundle | yes |
| `d066d82551d2` | 2 | lint_def_existence, selftest_work_bundle | lint_def_existence, selftest_work_bundle | yes |
| `99eb1158d79f` | 3 | selftest_bridge_hooks, selftest_one_path_seam, selftest_proof_restore_check | selftest_bridge_hooks, selftest_one_path_seam, selftest_proof_restore_check | yes |
| `0cea7c3b9cb2` | 1 | selftest_game_version_guard | none | NO |
| `5d2167e2c818` | 1 | selftest_game_version_guard | none | NO |
| `d7c3357e2bc9` | 3 | selftest_one_path_seam, selftest_test_budgets, selftest_weekly_reds | selftest_one_path_seam | NO |
| `9b7129d0413f` | 1 | selftest_proof_restore_check | selftest_proof_restore_check | yes |
| `81b43834b330` | 1 | selftest_proof_restore_check | selftest_proof_restore_check | yes |
| `a4e5d816d3f3` | 1 | selftest_proof_restore_check | selftest_proof_restore_check | yes |
| `1ce422b06901` | 1 | selftest_proof_restore_check | selftest_proof_restore_check | yes |
| `d27b456d97e9` | 1 | selftest_proof_restore_check | selftest_proof_restore_check | yes |
| `046651bc1dee` | 1 | lint_reads_failed_before_breaks_accept | lint_reads_failed_before_breaks_accept | yes |
| `bfc1cf42e679` | 2 | selftest_range_fixture_visits, selftest_range_source_preparation | selftest_range_fixture_visits, selftest_range_source_preparation | yes |
| `5f9be94fe745` | 2 | selftest_range_fixture_visits, selftest_range_source_preparation | selftest_range_fixture_visits, selftest_range_source_preparation | yes |
| `06b60df20149` | 4 | selftest_conductor_cards, selftest_range_fixture_visits, selftest_router_binds, selftest_work_starters_census | selftest_conductor_cards, selftest_range_fixture_visits, selftest_router_binds, selftest_work_starters_census | yes |
| `8e31e1357e64` | 5 | selftest_conductor_cards, selftest_range_fixture_visits, selftest_restart_tidy_live_run, selftest_router_binds, selftest_work_starters_census | selftest_conductor_cards, selftest_range_fixture_visits, selftest_restart_tidy_live_run, selftest_router_binds, selftest_work_starters_census | yes |
| `199c7aa062b6` | 1 | selftest_restart_tidy_live_run | selftest_restart_tidy_live_run | yes |
| `49b049df5f81` | 3 | selftest_conductor_cards, selftest_restart_tidy_live_run, selftest_scene_conversion | selftest_conductor_cards, selftest_restart_tidy_live_run | NO |
| `a312673dd170` | 3 | selftest_conductor_cards, selftest_restart_tidy_live_run, selftest_scene_conversion | selftest_conductor_cards, selftest_restart_tidy_live_run | NO |
| `16b8457add93` | 3 | selftest_conductor_cards, selftest_restart_tidy_live_run, selftest_scene_conversion | selftest_conductor_cards, selftest_restart_tidy_live_run | NO |
| `f8a618fc328d` | 3 | selftest_conductor_cards, selftest_restart_tidy_live_run, selftest_scene_conversion | selftest_conductor_cards, selftest_restart_tidy_live_run | NO |
| `da76cfe3c6ff` | 3 | selftest_conductor_cards, selftest_restart_tidy_live_run, selftest_scene_conversion | selftest_conductor_cards, selftest_restart_tidy_live_run | NO |
| `6dd18c985fe1` | 3 | selftest_conductor_cards, selftest_restart_tidy_live_run, selftest_scene_conversion | selftest_conductor_cards, selftest_restart_tidy_live_run | NO |
| `9b7db559b573` | 3 | selftest_conductor_cards, selftest_restart_tidy_live_run, selftest_scene_conversion | selftest_conductor_cards, selftest_restart_tidy_live_run | NO |
| `e44494c0a294` | 3 | selftest_conductor_cards, selftest_restart_tidy_live_run, selftest_scene_conversion | selftest_conductor_cards, selftest_restart_tidy_live_run | NO |
| `fee9b396a42f` | 4 | selftest_conductor_cards, selftest_restart_tidy_live_run, selftest_scene_conversion, selftest_work_starters_census | selftest_conductor_cards, selftest_restart_tidy_live_run, selftest_work_starters_census | NO |
| `bad3b8cce7f6` | 3 | selftest_conductor_cards, selftest_scene_conversion, selftest_work_starters_census | selftest_conductor_cards, selftest_work_starters_census | NO |
| `57ed99867eff` | 3 | selftest_conductor_cards, selftest_scene_conversion, selftest_work_starters_census | selftest_conductor_cards, selftest_work_starters_census | NO |
| `beab1f5b796b` | 3 | selftest_conductor_cards, selftest_scene_conversion, selftest_work_starters_census | selftest_conductor_cards, selftest_work_starters_census | NO |
| `d07ec8d69917` | 3 | selftest_conductor_cards, selftest_scene_conversion, selftest_work_starters_census | selftest_conductor_cards, selftest_work_starters_census | NO |
| `e5abc4a17600` | 3 | selftest_conductor_cards, selftest_scene_conversion, selftest_work_starters_census | selftest_conductor_cards, selftest_work_starters_census | NO |
| `e8685cd91d03` | 3 | selftest_conductor_cards, selftest_scene_conversion, selftest_work_starters_census | selftest_conductor_cards, selftest_work_starters_census | NO |
| `3e98148b988b` | 3 | selftest_conductor_cards, selftest_scene_conversion, selftest_work_starters_census | selftest_conductor_cards, selftest_work_starters_census | NO |
| `5c182edd9681` | 3 | selftest_conductor_cards, selftest_scene_conversion, selftest_work_starters_census | selftest_conductor_cards, selftest_work_starters_census | NO |
| `25d80b4a9cdb` | 2 | selftest_scene_conversion, selftest_work_starters_census | selftest_work_starters_census | NO |
| `19054331993d` | 2 | selftest_range_maps, selftest_static_game_state | selftest_range_maps, selftest_static_game_state | yes |
| `c6359ba03612` | 1 | selftest_range_source_preparation | selftest_range_source_preparation | yes |

## What the tip check reads or writes that exists only on Archmagi

A move needs each of these to reach Archmagi or to exist on SteveDesktop:

- `~/rm/tip-check/` state of the run: `state.json`, `record.jsonl`, `reading.json`, `pointer.json`, `ejections.jsonl`.
  `pointer_pull.py` copies the first four to SteveDesktop today; it does not copy `ejections.jsonl`.
- `~/rm/test-budgets/setting.json` and `~/rm/tip-check/eject.json`: the budget and ejection settings.
- The tip check's alarm: `incident.signal` writes `/mnt/d/ClaudeWork/rimmandrake/ops_watch/told.jsonl`. Operations runs
  on Archmagi only; SteveDesktop has no `rm-ops-watch` and no `rm-deadman` unit.
- The tip check's rescue line (`tip_check.start_rescue`) and its ejection line (`tip_eject.log_line`) go to the Conductor log `/mnt/d/ClaudeWork/rimmandrake/conductor/log.md`
  (`conductor_log_guard.LIVE`), which the Conductor reads on Archmagi.
- The tip check's rescue run is started through `control.launch_unit` (family `list_dispatch`) on the machine that runs the tip
  check. SteveDesktop has no `rm-list-dispatch` unit.
- The publish door's read records (`~/rm/door-reads`, kept by `door_reads_refresh.py`) and the reds that
  `door_reads_refresh.py` records decide which pipeline checks a tip check selects. Each machine keeps its own records.
- Checks that read machine state: the live games' journals, `host_games`, `/home/mandrake/rm/nightly`, a .NET 10 SDK,
  Windows interop from a systemd unit, the decompiled RimWorld source (`/mnt/d/ClaudeWork/build/rimworld-source`).
- The pointer's consumers on Archmagi: the door's budget (`POINTER_FRESH_S`), the runner clone sync (`ExecStartPre` of
  `rm-tip-check.service`), `ops_watch`'s runner-code alarm and `deadman_check.py`.

## Before a second trial

A second trial is worth running only after all three of these hold:

- SteveDesktop has a .NET 10 SDK that a check run from a systemd unit can start.
- The 6 reds of set U (all 600 checks at `8492ec7e2044`) read green on SteveDesktop.
- The wall time is measured again with more workers. One thread is 2.4 times slower, so matching Archmagi needs at
  least 6 workers and CPUQuota 800%. That configuration was not measured.

## Re-runs that no landed change touched (the item's work step 5)

Archmagi, 2026-12-14 00:00 to 24:00 PST (`waste.py`, with the selection of Archmagi's runner clone now):
181 runs; 19 re-ran at least one check that no change since that check's last green touched. Those 56 check runs took
801 of 99596 check seconds (0.8%). The most frequent: `selftest_codex_host.py` 9, `selftest_art_passes_game_pause.py` 9,
`selftest_list_dispatch_alarm_stop_clear.py` 8. This waste is too small to be worth changing code.
The cost is the breadth of the selection: 14410 check runs that day, 80 for each run. To measure next: for each check
that a run selected, whether its read record or import closure contains the changed path that selected it, and the check
seconds of the selections that rest on a widely imported module.
