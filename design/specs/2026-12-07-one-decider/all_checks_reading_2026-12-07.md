# Every pipeline check on main: the reading of 2026-12-07 and what repaired each red

Line: RIMMANDRAKE_MAKE_EVERY_PIPELINE_CHECK_GREEN_ON_MAIN. Reason for the full pass: the user's order of 2026-12-07 10:40 PM PST,
"I'd really like to wake up to a fully functional pipeline passing all its internal checks".

## Part 1: the reading before any repair

- Scope of the pass: the 1362 selftest files that are the union of the `pipeline_tests.d` selftest rows, every
  `selftest*.py` under `src/RimMandrake/rimflow/` and every `selftest*.py` directly under `src/RimMandrake/Utils/`, run with
  `python3 src/RimMandrake/Utils/run_selftests.py --no-cache --only <files>`. The pass of all 2455 selftests of the repo was
  stopped after 425 tests: the mods' own tests are not this line's subject, and this clone holds no media files.
- Tree checks of `publish_tree_checks.json` read separately (see Part 2).
- First fault found before any test ran: `run_selftests.py` refused the whole sweep because
  `src/RimMandrake/WreckedMachines/selftest_wm_smelter_cold_art.py` carried `# selftest-tier: offline`, a tier that does not exist.
  Repaired to `default`.

### The reading (1362 selftest files; wall 6080 s; started 2026-12-07 11:20 PM PST; contained in rm-harness.slice, 6 workers)

PASS 1335, FAIL 22, CRASH 3, UNMEASURED 2, SKIPPED 0. The 1362 files include `src/RimMandrake/Utils/run_selftests.py`
itself, which `--only` ran as a test (the name matches `*selftest*`): it started a second full sweep and ended at its
6000 s backstop, UNMEASURED. It is the runner, not a test; it is not counted below. The file `selftest_no_bare_cuts.py`
read red at the end only from bare cuts that other runs landed minutes before.

Reads of each non-PASS test, in a launched helper's environment and in a clean one (a test red only in the launched
environment is a fault of the test: its claim line, `(lease token X).`, differs for a launched run):

| test | first failing line | class | repair |
|---|---|---|---|
| rimflow/acceptance/selftest_control_promise_breaks.py | COULD NOT LOOK: the page's promises and this file's breaks differ (six promises with no break) | the check is out of step with its page | breaks added for the six promises (commit 4c7a8e6678c) |
| Utils/selftest_model_week_limits.py | FAIL ops_watch emits the Fable limit as a point (read the poll, not the fixture) | the test is wrong: `account_usage.write` keeps a later poll | fixture starts latest.json again |
| Utils/selftest_systemd_path_bins.py | tweak.py:603 runs 'claude' by bare name | the code is wrong | `shutil.which` or `~/.local/bin/claude` |
| Utils/selftest_ledger_state.py | FAIL owner-pending (2 items, not 3); token read from a launched claim line | the test is out of step with owner_queue.word_wait (2026-12-04) and with a launched claim line | fixture reason names his walk; token regex |
| rimflow/selftest_filing_gate.py | cmd_file_set calls the gate before the event is written (1347 < -1) | the test searched for `_emit(ev`; the code writes the set with `_write_one(ev` | the test reads either |
| rimflow/selftest_reconcile.py | `release ... --token X).` exited 2 | the test: launched claim line | token regex |
| Utils/selftest_winbuild_stage_lock.py | FAIL the atmos kernel's stage call ran 1 (MSB1001) | the test stubbed `kernel.DOTNET`; the kernel finds dotnet by `_find_dotnet` | stub `_find_dotnet` |
| Utils/selftest_subject_aliases_memo.py | CRASH TypeError: pacing() got `write` | the test: stub lambda out of step with `streams.collect` | stub takes `write` |
| Utils/selftest_ops_watch_compose.py | CRASH TypeError: red_groups() got `proven_green` | the test: stub out of step with `ops_watch.nightly_news` | stub takes `proven_green` |
| Utils/selftest_steve_idle_takeable.py | decide() got an unexpected keyword argument `fx` | the test: stub out of step with `maturation_dispatch.decide` | stub takes `fx` |
| rimflow/selftest_dispatcher_incident_bells.py | no role 'Operations' in the schedule | the test reads the live escalation file | `ops_escalate.read_rows` reads none (as selftest_dispatcher.py does) |
| Utils/selftest_commission_ledger_accounting.py | def RUT_FleetFlier not found under src/ | the data is wrong: a ledger row says built on a def that was deleted | row superseded by the delete item |
| rimflow/selftest_settings_legacy_readers.py | work_router.py falls back to a default: except (SettingMissing, SettingUnreadable) | the code is wrong | active_reservations raises (commit 04997f51d02) |
| rimflow/selftest_no_bare_cuts.py | tip_check.py:128, then router_day.py and work_router.py cuts that other runs landed | the code: five bare cuts | `cut-ok` where the cut is a display or a documented log line |
| rimflow/selftest_ignition_start_blockers.py | four checks pinned to Ignition 0.1.0 | wrong check: the mod moved to 0.2.0 | the four removed; 3b and 5 stay |
| Utils/selftest_dotnet_run_interop_guard.py | twelve selftests run dotnet or a built exe through subprocess | the code of the selftests | they call `winbuild.run_interop_captured` |
| Utils/selftest_maturation_now.py, rimflow/selftest_wrapup_stoppost_wall.py, Utils/selftest_ledger_lint.py | FAIL in the full pass only (246 s, a load flake; a flake under load; a clone behind origin) | the setup: six workers on a machine at load 20 | green alone and in the second reading; no change |

### Pipeline checks that are not selftest files (all 65 read green at the start and at the end)

The 34 checks of `publish_tree_checks.json` and the 31 non-selftest rows of `pipeline_tests.d` (`acceptance/*_accept.py`, `boundary_check.py`
and the like), run with their own `args`: not PASS at the start, 0 (`guard_judge_certificate_accept.py` reads 14/18 only without its `--red-seen` argument;
with it, 28/28). Before the repairs of the lines above, the tree lints `time_budget_lint.py` (4 reds on `demand_line.py`),
`could_not_look_lint.py` (11 places) and `selftest_no_bare_cuts.py` were red on main: repaired in the first commit.

### Part 3: a red that the tip check records starts its own repair

- The route existed: `tip_check.alarm()` signals the incident `tip:red:<test>` and files or notes the one fix ticket
  `RIMMANDRAKE_FIX_TIP_CHECK_RED_<hash of the test path>` (`file_fix`; a closed ticket is reopened). 28 such tickets exist and all 28 are done: the ticket
  lane works them.
- It failed for a red that was already red on main: `t in known or not pointer` recorded the red and went on. `selftest_start_check.py` read
  red on the tip check from 2026-12-08 03:37Z (the tip check's record shows it red, twice alone, in 7 runs from 2026-12-08 03:37Z to 06:28Z) and `RIMMANDRAKE_FIX_TIP_CHECK_RED_2D9055ED` was never filed.
- Repair (commit 78ddeae25c1, 63659082c4b; test first): `tip_check.ticket()` (shared with `alarm()`) is called for such a red too, once, with the
  failing lines; the check joins `state.alarmed`, runs every pass until green, and the clear note closes the loop. A failed filing raises
  `TicketNotFiled`; the check stays out of `alarmed`, so the next run files it again. Page: `design/specs/2026-12-04-test-time-budgets/boundary.md`
  `tip_check_red_on_main_files_its_fix_ticket`; test `selftest_test_budgets.py::t_tip_check_red_on_main_files_its_fix_ticket`
  (red on the old branch: "a known red files its fix ticket: []"; green now; stays green: a green check files no ticket).

### Reds that stay at the end (second reading on origin/main d03da483244: PASS 19 of 26, not PASS 7)

The faults are in mod content or in the game install, not in the pipeline's machinery. Game content work is paused (act ct_000783); each is repaired by its mod's
next Maturation Pipeline run, and the first five lines are also on the mod's `polish.md`.

| test | fault | who repairs |
|---|---|---|
| Utils/selftest_hose_replay.py | FlowWorks HoseRelay.cs lines 440 and 451 use `ReelCoverGrid`, defined in no tracked file | FlowWorks's next run |
| Utils/selftest_gravship_rotation_audit.py | RM_Fountain_* buildings in Building_RM_Fountain.cs name a fixed direction, UNREVIEWED | FlowWorks's next run |
| Utils/selftest_mayrequire_folded.py | its scanner finds 0 of the FlowWorks guards it expects | FlowWorks's next run |
| Utils/selftest_sound_paths.py | RM_Ignition_Sounds.xml clipPath `Misc/Fire/BurningLoop` resolves to no sound file in git | Ignition's next run |
| Utils/selftest_paint_list.py | `mandrake.rm.biomes` hard-depends on `mandrake.rm.ignition`, which is not a paint-list member | Ignition's next run |
| Utils/selftest_biome_group_sizes.py | RSW_PekoPeko_Indigo (installed 2026-12-06, commit 0a3d99d3ee2) is on the RM_Greentide roster with no walk row and wildGroupSize 1~1 for a canon herd | the biome mods' group-size walk (the biome mods are on hold) |
| Utils/selftest_lorestages_fuzz.py | UNMEASURED: it reads `RimWorldWin64_Data/Managed/Assembly-CSharp.dll`; the installed RimWorld lays `Assembly-CSharp.dll` at the install root, with no `RimWorldWin64_Data` folder | LoreStages's next run, with its csproj hint paths |

### The tip check's own reading at 2026-12-08 02:02 AM PST (`tip_check.py show`)

Tip `bc10608f25cf` pinned, pointer `558187c3b7bf`, 417 checks selected, 169 left, no new red, no red on main, nothing unrecorded. The pass
goes on at one check per run for the 35 checks of `deadline_cut` (each run waits for the verifier lock that `door_reads_refresh` holds, 11 to 244 s, then runs one check alone
with no deadline), then at the budget's own fit for the rest. One new red appeared and started its own repair during this run: `selftest_detached_end_record.py` read
red at 08:28Z, `RIMMANDRAKE_FIX_TIP_CHECK_RED_1E9E3FD7` was filed by the tip check at 08:50Z and closed at `ad337e6b3a1`; the test reads green now.
Observation, not changed: the one-check-per-run retry is slow when many checks were cut together; a batch of retries that fit the estimate would drain it faster.
