# Steering-number inventory

The inventory covers the active judge, continuation, role, bundle and testing-policy decisions affected by this change. The earlier evidence census is `design/specs/2026-12-07-one-decider/parameters.md`. That page records measurements and proposed tuning; it is not a live brief. Dates, counts and values in evidence records do not create another live home.

For each row ask: will the user or the Conductor change this number more often than a software version? **Yes** means the control store. **No** means versioned code or prose. A technical guess does not become an operational control merely because it is poorly measured. Values below record the pre-move homes. The declaration and live row, not this record, supply a current setting.

Paths under `src/RimMandrake/rimflow/` are shortened to filenames in the tables. `roles/` is the role-page folder there. `testing_policy.json` members are under `params.<name>.value`. `control_settings.py` declares each store home. `./pipe settings` prints current store values; `./pipe set <key> <value> --why '<reason>'` changes one.

## Judge and loop group

| Number | Pre-move homes and values | Move? | Reason and one home |
|---|---|---|---|
| Coverage refused looks | `coverage_judge.py:NOT_COVERED_LIMIT=2`; `roles/designer_lock.md:12` second `not_covered` | Yes | Operational convergence stop; store. |
| Coverage total runs | `coverage_judge.py:JUDGE_RUNS_MAX=4`; `roles/designer_lock.md:12` fourth judge run | Yes | Operational loop stop; store. |
| Coverage spend stop | `coverage_judge.py:JUDGE_SPEND_MAX=4*JUDGE_P90_TOKENS`; `roles/designer_lock.md:12` four times p90 | Yes | Operational spend stop; store. A brief points at the stop command and states no spend figure. |
| Coverage system-fault stop | `coverage_judge.py:JUDGE_FAULT_LIMIT=2*JUDGE_RUNS_MAX` (8) | Yes | Recovery stops independently of valid looks; store. |
| Coverage malformed-row re-asks | `coverage_judge.py:ROW_REASK_MAX=2` | Yes | Retry policy; store. |
| Malformed verdict alarm | `refusal_contract.py:MALFORMED_ALARM_AT=2`; coverage imports it as `MALFORMED_LIMIT` | Yes | Shared failed-brief stop; store, with one value for both readers. |
| Walk look passes | none before 2026-12-14 (`walk_look.py` judged once) | Yes | The number of judging passes of one walk look; spend against the look-fix-look loop (`design/RimMandrake/walk_look_judge_repeat_2026-12-13.md`); store, step `steering-walk-look`. |
| Judge room repairs | `judge_beside.py:MAX_ROOM_REPAIRS=1` | Yes | Launch recovery policy; store. |
| Judge fault retakes | `judge_beside.py:MAX_FAULT_RETAKES=1` | Yes | Launch recovery policy; store. |
| Gemini failed-check attempts | `codex_lane.py:GEMINI_TRIES=2` | Yes | Provider hand-off policy; store. |
| Whole-build failed jobs | `maturation_dispatch.py:WHOLE_JOB_MAX_FAILS=2` | Yes | Stage 3 hand-off policy; store. This is not the ticket-lane attempt count. |
| Calibration attempts | `maturation_dispatch.py:LOOK_CAL_TRIES=2` | Yes | Stop repeated calibration launches; store. |
| Repair launch refusals | `maturation_dispatch.py:REPAIR_LAUNCH_MOST=3` | Yes | Operational repair escalation; store. |
| Failed fault repairs | `maturation_dispatch.py:FAULT_REPAIRS_MOST=2` | Yes | Operational repair escalation; store. |
| In-game continuation on spend stop | `maturation_dispatch.py:INGAME_CONTINUE_ON_CAP=1` | Yes | Automatic continuation policy; store. |
| Coverage p90 | `coverage_judge.py:JUDGE_P90_TOKENS=684906` | No | Versioned measured calibration. A new reading changes the calibration with its evidence. |
| Coverage call bounds | `coverage_judge.py:TIMEOUT_S=1500`, `READER_TIMEOUT_S=600`, `REASK_MIN_S=120` | No | Technical hang/deadline guards, not a count of allowed work. |
| Judge packet representation | `judge_beside.py:FOLD_FILES_LIMIT=80`, `PACKET_MAX_CHARS=120000`; `fresh_read_beside.py:PACKET_MAX_CHARS=1000000` | No | Request representation bounds; no operator tuning history. Keep with packet code. |
| Fixer context escape | `judge_beside.py:FIXER_CONTEXT_ESCAPE_TOKENS=500000` | Yes | Turns over a working session; store. |
| Fresh-reader count | `roles/code_review.md`, `roles/builder.md:163` and guiding documents: one inspection, one check of a repair, never a third read | No | Stable review contract. Changing this is a design change, not operational tuning. |
| Repeat and cycle identity | `judge_beside.py` repeated-room/fix detection; coverage first inspection then repair-only look | No | Correctness and independence rules, not a numeric work allowance. |

## Context and presence group

The three context values are **three different policies**, not three defaults for the same decision. Whole-session resume decides whether to carry context into another run; checkpoint resume preserves work at a known boundary; holder rotation decides when a still-working holder saves and starts a fresh segment. Each policy gets one store setting. The migration does not silently force these policies to the same value.

| Number | Pre-move homes and values | Move? | Reason and one home |
|---|---|---|---|
| Whole-session resume line | `left_open_continue.py:RESUME_WHOLE_MAX_TOKENS=150000` | Yes | Session continuation policy; store. All whole-resume branches read this setting. |
| Checkpoint resume line | `left_open_continue.py:CHECKPOINT_RESUME_MAX_TOKENS=350000` | Yes | Distinct checkpoint continuation policy; store. Bundle and LEFT OPEN checkpoint branches read this setting. |
| Holder rotation line | `modledger.json:holder_context_ceiling_tokens=400000`; `roles/builder.md:299` 400,000 | Yes | Session rotation policy; store. `modledger.py` and work-bundle context use that setting. |
| Holder packet budget | `modledger.json:packet_budget_tokens=25000` | Yes | Amount of working evidence carried into a run; store. |
| Holder lease idle | `modledger.json:lease_idle_minutes=45` | Yes | Operational lease expiry; store. |
| Owner away/hold duration | `model.py:BRIDGE_STALE_SECONDS=1200`; presence and restart store keys below; role literals 20 min | Yes | User explicitly makes own timing rules store values. One policy duration; readers convert units. |
| Quiet Conductor restart line | `dispatcher_schedule.json:seat_restart.seats.BENCH.backstop_quiet_tokens=250000`; restart roles say 250k | Yes | Quiet session turnover policy; store. This key was not declared before this move. |
| Quiet Conductor restart idle | same file `backstop_quiet_idle_s=600`; restart roles say 10 min | Yes | Operational reply-reading allowance; store. This is distinct from the away duration. |
| Holder chars/token | `modledger.json:chars_per_token=1.8` | No | Measured estimator calibration, not a steering act. |
| Ledger field lengths and schema | `modledger.json:standard` field caps, bytes, fixed typed fields | No | Versioned representation contract. |

## Remaining operational policy

| Number | Pre-move homes and values | Move? | Reason and one home |
|---|---|---|---|
| INSTALL bundle size | `list_dispatch.json:kind_bundles.N_INSTALL.value=5` | Yes | File asks for correction from first measured bundles; store. |
| MECH bundle size | `kind_bundles.N_MECH.value=3` | Yes | Same operational batch tuning; store. |
| Heavy bundle size | `kind_bundles.heavy.value=1` | Yes | Measured carry-cost policy; store. |
| Bundle hold | `kind_bundles.hold_hours.value=0` | Yes | File proposes trying an hour if arrivals cluster; store. |
| T2 bundle size | `kind_bundles.N_T2.value=5` | Yes | File asks to correct from live carry costs; store. |
| T3 bundle size | `kind_bundles.N_T3.value=3` | Yes | Same operational batch tuning; store. |
| Stable mutation wait | `testing_policy.json:mutation.full_min_stable_days=3` | Yes | Operational timing before expensive testing; store. |
| Mutation repeat frequency | `mutation.max_full_runs_per_target_per_week=1` | No | Retired 2026-12-11 (RIMMANDRAKE_WIRE_UNREAD_STORE_KEYS_AND_AWAY_HOOK): no program read it. The nightly mutates only changed targets, gated by `full_min_stable_days`. |
| Mutation workers | `mutation.workers=6` | Yes | File gives a tuning signal from queue slowdown; store. |
| Nightly hour | `selftest.nightly_full_hour_local=3`; `rm-selftests-nightly.timer` | No | Versioned systemd cadence. Catch-up day arithmetic follows the installed timer; no independent fast-tuning history. |
| Nightly catch-up attempts | `selftest.nightly_catchup_attempts=3` | Yes | Repeated-launch policy; store. |
| Slow-test flag | `selftest.slow_test_flag_s=120` | No | Retired 2026-12-11 (RIMMANDRAKE_WIRE_UNREAD_STORE_KEYS_AND_AWAY_HOOK): no program read it. `run_selftests.py --slowest` names the slow tests. |
| Known-red nights | `selftest.known_red_after_nights=3` | Yes | Operational alarm classification; store. |
| Known-red age | `selftest.known_red_max_age_days=14` | Yes | Operational alarm age; store. |
| Red fix deadline | `selftest.red_fix_deadline_h=72` | Yes | Operational alarm deadline; store. |
| New red intake | `selftest.red_new_items_per_pass=8` | Yes | Operational batch rate; store. |
| Red rerun budget | `selftest.red_rerun_budget_s=120` | Yes | Allocation of pass time, not a call hang guard; store. |
| Review quiet window | `code_review.full_review_quiet_hours=12` | No | Retired 2026-12-11 (RIMMANDRAKE_WIRE_UNREAD_STORE_KEYS_AND_AWAY_HOOK): no program read it. The quiet line of full-file reviews is `quiet_scan.quiet_days`. |
| Conditional pass rounds | `gpt_review.max_rounds_before_conditional_pass=3` | No | Retired 2026-12-11 (RIMMANDRAKE_WIRE_UNREAD_STORE_KEYS_AND_AWAY_HOOK): no program read it. No program counts GPT review rounds. |
| Art regeneration rounds | `art_eval.regen_rounds_before_escalate=3` | Yes | Operational retry count; store. |
| Test-queue filler daily cap | `testq.fill_cap=200`; `Utils/testq/testq.py:FILL_CAP_DEFAULT=200` | Yes | Same operational backstop; store, with no second default in the consumer. |
| Test-queue tier bonus | `Utils/testq/testq.py:TIER_STAY_BONUS=35` and env default | Yes | Throughput priority tuning between whole-list loads; store. |
| Test-queue unknown job estimate | `EST_DEFAULT_S=900` | Yes | Scheduling estimate for an unmeasured job; store. |
| Test-queue dry attempts | `FILL_DRY_RUNS=2` | Yes | Operational filler selection; store. |
| Test-queue dry retry age | `FILL_DRY_RETRY_S=3*86400` | Yes | Operational filler selection timing; store. |
| Test-queue drop rounds | `FILL_DROP_ROUNDS=2` | Yes | Operational filler retirement; store. |
| Mutation score | `testing_policy.json:mutation.score_bar=0.85` | No | Versioned acceptance bar, not operational work allocation. |
| Mutation and selftest hang guards | `mutation.shard_timeout_h=10`, `selftest.per_test_timeout_s=6000` | No | Technical failed-call bounds; exempt by the user's rule. |
| Test-queue fault guards | `PROBE_S=300`, `STALE_S=300`, `HUNG_S=9000`, `SITE_RETRY_S=1800`, `ARCH_BACKOFF_S=1800`, `YIELD_GRACE_S=180`, `DRIVER_SLACK_S=120` | No | Technical fault recovery and call guards; no operator tuning history requiring store controls. |
| Warm cache bound | `maturation_dispatch.py:RESUME_WARM_S=3300` | No | Derived from provider cache lifetime; change with that interface. |
| Games needed to share checks | `maturation_dispatch.py:SHARE_MIN_CHECKS=2`; game instances a/b | No | Arithmetic minimum for two different games, not an operational retry count. |

## Existing store homes implicated by the instructions

These keys already have declarations. Keep the store home; do not make a new code fallback. A seed fixture is migration evidence, not a live second source.

| Existing store key | Seed or recorded value | Decision and reason |
|---|---|---|
| `ticket_lane.max_runs_per_item` | 2 | Yes, store; ticket attempt policy. |
| `ticket_lane.max_chain_depth` | 2 | Yes, store; continuation policy. |
| `ticket_lane.max_never_started` | 2 | Yes, store; repeated launch policy. |
| `ticket_lane.blind_repair_passes` | 3 | Yes, store; repair patience. |
| `ticket_lane.codex_lane.max_voids_per_item` | 2 | Yes, store; repeated failed start policy. |
| `ticket_lane.bundle_full_n` | 5 | Yes, store; batch size. |
| `ticket_lane.bundle_hold_h` | 4 | Yes, store; batch waiting policy. |
| `ticket_lane.no_home_shape_per_day` | 5 | Yes, store; intake pace. |
| `ticket_lane.block_idle_days` | 3 | Yes, store; blocked-item timing. |
| `ticket_lane.block_window_min` | 2 | Yes, store; repeated opening threshold. |
| `mod_pipeline.blind_auto_cycles_per_visit` | 1 automatic launch per visit | Yes, store; a visit's launch allowance is separate from total version rounds. |
| `mod_pipeline.blind_cycles_per_version` | 1; former code `maturation.py:CYCLE_LIMIT=1`; spec said one round | Yes, store; total rounds of a version, including hand launches. Preserve separate semantics from automatic launches per visit. |
| `mod_pipeline.ingame_auto_runs_per_visit` | 1 | Yes, store; automatic attempts. |
| `mod_pipeline.build_batch_bars` | 6 | Yes, store; build batch size. |
| `mod_pipeline.max_live` | 4 | Yes, store; concurrency. Pipeline spec must point at store, not JSON. |
| `quiet_scan.files_per_run` | 4 | Yes, store; scan batch size. |
| `slot_allocator.presence.bench_min` | 20 min | Yes, store; owner presence duration. |
| `slot_allocator.presence.afk_min` | 20 min | Yes, store; same away policy, not an independent default. |
| `slot_allocator.conductor_window.open_min` | 20 min | Yes, store; same owner-presence window. |
| `role_schedule.seat_restart.bench.backstop_human_idle_s` | 1200 s | Yes, store; same away policy in seconds. |
| `role_schedule.seat_restart.bench.backstop_ctx_tokens` | 110000 | Yes, store; soft context policy. |
| `role_schedule.seat_restart.bench.backstop_hard_tokens` | 400000 | Yes, store; hard Conductor context policy, distinct from holder rotation. |
| `role_schedule.seat_restart.bench.backstop_idle_s` | 1800 | Yes, store; soft restart timing. |
| `role_schedule.seat_restart.bench.quiet_s` | 20 | Yes, store; transcript quiet policy. |
| `role_schedule.seat_restart.bench.grace_s` | 20 | Yes, store; restart grace. |
| `role_schedule.seat_restart.bench.goodbye_quiet_s` | 0 | Yes, store; immediate goodbye restart policy. |
| `role_schedule.seat_restart.bench.backstop_hard_alarm_s` | 3600 | Yes, store; held restart alarm. |
| `role_schedule.seat_restart.bench.helper_stale_s` | 1800 | Yes, store; helper liveness policy. |
| `role_schedule.seat_restart.bench.hold_ceiling_tokens` | 600000 | Yes, store; held restart ceiling. |
| `role_schedule.seat_restart.bench.hold_max_s` | 14400 | Yes, store; held restart duration. |

## Numeric instructions to remove from role pages

| Page and original line | Numeric instruction | Replacement home |
|---|---|---|
| `roles/designer_lock.md:12` | second refusal, fourth run, four-times-p90 spend | Coverage stop command reading store. |
| `roles/builder.md:299` | 400,000 context | Holder context command reading store. |
| `roles/designer.md:74` | 20-minute AFK rule/message | Owner-presence store command. |
| `roles/conductor_cards/card_for_owner.md:15` | 20-minute AFK rule/message | Owner-presence store command. |
| `roles/conductor_cards/walk.md:35` | 20-minute open subagent window | Owner-presence store command. |
| `roles/conductor_restart.md:13` | 250k context, 10-minute idle | Quiet restart store keys. |
| `roles/conductor_restart.md:14` | 110k context, 30-minute idle, 20-minute AFK | Soft restart and owner-presence store keys. |
| `roles/conductor_restart.md:15` | 400k context, 20-second quiet | Hard restart and quiet store keys. |
| `roles/conductor_cards/restart.md:26-29` | Same quiet, soft and hard restart numbers | Same store keys; no copy in prose. |

| `roles/builder.md:168` | one blind round of a version | `./pipe settings mod_pipeline.blind_cycles_per_version`. |
| `design/specs/2026-11-13-maturation-pipeline.md:88,133,158,173,302-304,315-319,454,519,632,679,777` | per-version round count copied into instructions, diagrams and exit descriptions | Version allowance in store; separate from the per-visit automatic launch allowance. |
| `design/specs/2026-11-13-maturation-pipeline.md:424` | idle owed alarm at 60 minutes | Current alarm settings command. |
| `design/specs/2026-11-13-maturation-pipeline.md:713` | `max_live` points at JSON | `./pipe settings` and `mod_pipeline.max_live`. |

## Protected guiding-document hand-over

Do not edit the eight guiding documents in this work item. The reconcile work removes the numeric instruction and retains its pointer. These original line numbers identify the exact duplicates; lines can move after another landing. The optional publish-check switch remains off until that work turns it on.

| Protected path and original line | Duplicate instruction | Home to point at |
|---|---|---|
| `CLAUDE.md:641-649` | heading and instruction: one blind round per version; another only on the Conductor's decision | `./pipe settings mod_pipeline.blind_cycles_per_version`. |
| `design/RimMandrake/standing_rulings.md:938-945` | heading, per-version blind-round count, and fixed second-round decision | Same version allowance in store; preserve new-or-changed test scope. |
| `design/RimMandrake/standing_rulings.md:980` | one blind round per version in the unchanged-rules list | Same version allowance in store. |
| `CLAUDE.md:151` | Conductor act cutting OWNER hold inside 20 minutes | Owner-presence/hold duration in store. |
| `CLAUDE.md:153` | Away after 20 minutes; literal AFK message | Owner-presence duration in store. |
| `CLAUDE.md:567` | OWNER hold take after 20 minutes | Owner-presence/hold duration in store. |
| `CLAUDE.md:568` | Conductor cut before 20 minutes | Same store duration. |
| `CLAUDE.md:570` | Authority event does not restart 20-minute clock | Same store duration. |
| `CLAUDE.md:571` | Deliberate interaction starts 20-minute hold | Same store duration. |
| `design/RimMandrake/standing_rulings.md:1130` | OWNER hold takeable after 20 minutes | Same store duration. |
| `design/RimMandrake/standing_rulings.md:1140` | Every take refuses until 20 minutes end | Same store duration. |
| `design/RimMandrake/standing_rulings.md:1240` | OWNER hold's 20 minutes | Same store duration. |
| `design/RimMandrake/standing_rulings.md:2185` | OWNER hold's 20 minutes | Same store duration. |
| `design/RimMandrake/delegation_policy.md:64` | Cutting OWNER hold inside 20 minutes | Same store duration. |

No moved live number was found in `GUIDING_PRINCIPLES.md`, `PURPOSE.md`, `infrastructure/agents/CHARTER.md`, `infrastructure/agents/Agent_Policy.md` or `design/RimMandrake/biome_rulings.md` by the scoped presence, context and loop survey. Review-protocol counts in CHARTER and Agent Policy are No rows. Other old measurements in these files remain evidence, not settings.

## Remaining parameter families

| Family | Decision | Reason and home |
|---|---|---|
| Gemini host capacities (`GEMINI_MAX_LIVE=4`, `GEMINI_DESKTOP_MAX_LIVE=4`) | Yes | Operational placement controls. Store keys `ticket_lane.gemini_max_live` and `ticket_lane.gemini_desktop_max_live`; no config fallback. |
| Load alarm scale (`alarm_load_per_core=2`) | Yes | Operational alarm steering, changed independently of the launch scale. Store key `ticket_lane.alarm_load_per_core`. |
| Dead judge fork attempts (`max_dead_forks=8`) | Yes | Recovery patience. Store key `judge.dead_forks`. |
| Bar refusals before neutral repair (`bar_refusals=3`) | Yes | Convergence patience. Store key `judge.bar_refusals`. |
| Account lines, slot caps, run and stage ceilings | Existing store | `control_settings.py` already declares these controls, their typed bounds, danger and evidence. Keep the declaration's existing home. |
| Effort/model tables and routing rung estimates (`effort.py`, `tweak.py`) | No | Versioned routing algorithm and provider capability table. A model-table change ships with the route implementation and its calibration. |
| Measured alarm rules (`ops_watch_rules.json`, `alarm_routes.json`) | No | Versioned diagnostic calibration from recorded crossing distributions, except the operational load scale above. No independent fast-tuning instruction was found. |
| Systemd timer cadences | No | Installed schedule and its freshness checks ship together. A cadence change requires that software change. |
| Probe spacing and fault-backoff constants | No | Technical recovery/hang guards. They change with their measured failure behaviour. |
| Restart held alarm and helper checkpoint deadline | No | Versioned diagnostic and hang-guard timings in `seat_restart.py`; not a fast-changing presence policy. |
| Future One Decider floor-table/review-sample proposals | No live consumer | Planned design parameters stay with that design's version until implementation defines their reader. |

The active owner-presence duration is `slot_allocator.presence.afk_min`. The older `bench_min`,
`conductor_window.open_min` and `backstop_human_idle_s` names are derived unit aliases of that setting.
An alias write changes the canonical value. Canonical writes also refresh compatibility mirror rows for deployed older readers. Those rows are derived unit projections in the same store, never independent values.
Historical acts and frozen migration inputs remain evidence and never decide a current reading.

## Declared homes and their behaviour tests

Each key below has one stored value. Use `./pipe settings <key>` to read that value.
The seed records migration inputs; no runtime reader uses the seed as a fallback.

| Store key | Behaviour test file under `src/RimMandrake/rimflow/` |
|---|---|
| `context.checkpoint_resume_max_tokens` | `selftest_steering_context.py` |
| `context.holder_max_tokens` | `selftest_steering_context.py` |
| `context.resume_max_tokens` | `selftest_steering_context.py` |
| `coverage.faults` | `selftest_steering_judges.py` |
| `coverage.not_covered` | `selftest_steering_judges.py` |
| `coverage.row_reasks` | `selftest_steering_judges.py` |
| `coverage.runs` | `selftest_steering_judges.py` |
| `coverage.spend_tokens` | `selftest_steering_judges.py` |
| `judge.bar_refusals` | `selftest_steering_judges.py` |
| `judge.dead_forks` | `selftest_steering_judges.py` |
| `judge.fault_retakes` | `selftest_steering_judges.py` |
| `judge.fixer_context_tokens` | `selftest_steering_judges.py` |
| `judge.malformed_limit` | `selftest_steering_judges.py` |
| `judge.room_repairs` | `selftest_steering_judges.py` |
| `mod_pipeline.fault_repairs_most` | `selftest_steering_retries.py` |
| `mod_pipeline.ingame_continue_on_cap` | `selftest_steering_retries.py` |
| `mod_pipeline.look_cal_tries` | `selftest_steering_retries.py` |
| `mod_pipeline.repair_launch_most` | `selftest_steering_retries.py` |
| `mod_pipeline.whole_job_max_fails` | `selftest_steering_retries.py` |
| `modledger.lease_idle_minutes` | `selftest_steering_context.py` |
| `modledger.packet_budget_tokens` | `selftest_steering_context.py` |
| `role_schedule.seat_restart.bench.backstop_quiet_idle_s` | `selftest_steering_rest.py` |
| `role_schedule.seat_restart.bench.backstop_quiet_tokens` | `selftest_steering_rest.py` |
| `testing.art_eval.regen_rounds_before_escalate` | `selftest_steering_rest.py` |
| `testing.mutation.full_min_stable_days` | `selftest_steering_rest.py` |
| `testing.mutation.workers` | `selftest_steering_rest.py` |
| `testing.selftest.known_red_after_nights` | `selftest_steering_rest.py` |
| `testing.selftest.known_red_max_age_days` | `selftest_steering_rest.py` |
| `testing.selftest.nightly_catchup_attempts` | `selftest_steering_rest.py` |
| `testing.selftest.red_fix_deadline_h` | `selftest_steering_rest.py` |
| `testing.selftest.red_new_items_per_pass` | `selftest_steering_rest.py` |
| `testing.selftest.red_rerun_budget_s` | `selftest_steering_rest.py` |
| `testing.testq.fill_cap` | `selftest_steering_rest.py` |
| `testq.estimate_default_s` | `selftest_steering_testq.py` |
| `testq.fill_drop_rounds` | `selftest_steering_testq.py` |
| `testq.fill_dry_retry_s` | `selftest_steering_testq.py` |
| `testq.fill_dry_runs` | `selftest_steering_testq.py` |
| `testq.tier_stay_bonus` | `selftest_steering_testq.py` |
| `ticket_lane.alarm_load_per_core` | `selftest_steering_rest.py` |
| `ticket_lane.gemini_desktop_max_live` | `selftest_steering_retries.py` |
| `ticket_lane.gemini_guardian_max_live` | `selftest_steering_retries.py` |
| `ticket_lane.gemini_max_live` | `selftest_steering_retries.py` |
| `ticket_lane.gemini_tries` | `selftest_steering_retries.py` |
| `ticket_lane.kind_bundles.N_INSTALL` | `selftest_steering_rest.py` |
| `ticket_lane.kind_bundles.N_MECH` | `selftest_steering_rest.py` |
| `ticket_lane.kind_bundles.N_T2` | `selftest_steering_rest.py` |
| `ticket_lane.kind_bundles.N_T3` | `selftest_steering_rest.py` |
| `ticket_lane.kind_bundles.heavy` | `selftest_steering_rest.py` |
| `ticket_lane.kind_bundles.hold_hours` | `selftest_steering_rest.py` |
| `mod_pipeline.blind_cycles_per_version` | `selftest_steering_rest.py` |
