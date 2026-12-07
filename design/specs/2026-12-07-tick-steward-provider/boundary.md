# BOUNDARY: Maturation tick steward, route-back, form-repair and fix provider (`mod_pipeline.steward_provider`), Design Version 0.1.0

Code: `src/RimMandrake/rimflow/control_settings.py` (declaration `mod_pipeline.steward_provider`, step
`mod-steward-provider`), `src/RimMandrake/rimflow/maturation_dispatch.py` (`steward_provider`, `read_steward_provider`,
`overlay_whole_jobs` tracking for steward/fixer/holder/repair whole jobs, `autonomy_book` whole-job exemption,
`pilot_holders`/`road_back_holder` offline non-resuming whole-job routing, `repair_launch`/`form_repair_step`/
`fault_repair_step`/`repair_sync` whole-job routing, `_launch_kind`, `end_ledger_runs`, and `reading`),
`src/RimMandrake/rimflow/maturation_autonomy.py` (`_gate` whole-job planning, queued/live/never-started tracking, and
missing-signin stop, `fixer_needs_game`, and `_execute_one` whole-job send for stewards and offline fixers),
`src/RimMandrake/rimflow/form_fault.py` (`sync_repairs` whole-job end/void/never-started reading),
`src/RimMandrake/rimflow/control.py` (`./pipe why <Mod>` steward provider and stale-runner-code gap check),
`src/RimMandrake/Utils/maturation_now.py` (Maturation page steward provider display).

Tests: each promise below has a test of its name in `src/RimMandrake/rimflow/selftest_tick_steward_provider.py`.

Item: `RIMMANDRAKE_ROUTE_TICK_STEWARD_REPAIR_ROUTE_RUNS_TO_GEMINI`. Measured 2026-12-06 3:13 PM to 6:04 PM PST: 15
detached runs, 14 Opus and 1 Sonnet; of the 14, the Maturation tick started 8 with no Gemini path to choose (two
form-repair runs on Ignition, two route-back runs on Pyrelands and Graffiti, one steward confirm on GimmeSomeSlack, one
open-set fix on Pyrelands, and two blind judges). The owner's orders of 2026-12-06 direct preferring Gemini whenever
possible unless Claude is required for an evidence-based reason (resuming a Claude session or holding a live game).

## ACCEPTS (the only inputs this feature is built for)

- **control-store-setting.** `mod_pipeline.steward_provider` in `control.db`, declared as a nullable enum of
  `("claude", "gemini", "codex")` (migration step `mod-steward-provider`, initial row `null` = unset).
  `steward_provider(cfg, mod)` also accepts a `{mod/default: provider}` map in `cfg`.
- **record-and-text-tick-runs.** Automatic Maturation tick runs that neither resume a Claude session nor hold a live
  game: steward runs (`exit_met`, `exit_not_met` route-back, `batch_fix` open-set fix, `hand_step`, `ready`,
  `preflight_table`, `builder_stalled`, `cycle_unfinished`, `chain`, `exam_retake`, `stage`, `designer_locked`),
  offline fixers (road-back, walk, blocked Designer, version Problem), offline non-resuming pilot road-back holders,
  and form-repair / fault-loop repair runs.
- **permitted-whole-job-hosts.** Archmagi and SteveDesktop (when SteveDesktop is not switched to pipeline-only). Work
  Desktop takes offline pipeline work only and is never a permitted host for mod tick runs (`build_mod=mod`).

Anything else is outside.

## DOES NOT SURVIVE (not promised; where the tick notices, it says so and stops)

- **unreadable-control-store.** When `control.db` (or SteveDesktop's copy) cannot be read, `read_steward_provider()`
  returns `COULD NOT LOOK` and the tick holds every advancing mod rather than falling back to Claude.
- **unreadable-whole-job-state.** When `list_dispatch/state.json` exists and cannot be read while `steward_provider` is
  non-Claude (or tracks an active whole job), the tick reads `blind` and launches nothing.
- **provider-disappears-mid-run.** If all permitted hosts lose sign-in while a queued request waits, the next tick sees
  no permitted host with sign-in and posts a stop for the Conductor without falling back to Claude.
- **unknown-provider-value-in-cfg.** A direct caller supplying an unknown provider string in `cfg` gets `ValueError`.

## PROMISES (each one is owed a test of the same name)

- **steward-setting-gemini-plans-and-sends-whole-job-no-claude.** With `mod_pipeline.steward_provider` set to
  `"gemini"` (or `"codex"`), a fixture tick that owes a steward run plans a whole job (`apply=False`: `would_launch`,
  `whole_job=True`, zero Claude launches), with both `provider` and `launch["model"]` equal to the configured
  provider. On `apply=True` it files the steward item with that provider, sends one whole job to the same provider
  with `build_mod=mod` carrying the steward brief, and starts
  no Claude run (including when Claude's account gate is held or draining). With it unset (`null` or unmigrated) or
  `"claude"`, today's Claude Opus steward plan and launch run with zero whole-job sends.
- **route-back-and-open-set-fix-go-to-gemini.** Under `mod_pipeline.steward_provider = "gemini"`, both Stage 6
  `exit_not_met` route-back runs and `batch_fix` open-set fix runs plan and send Gemini whole jobs with zero Claude
  launches, and `exit_not_met` still opens `road_back` on the mod's state.
- **offline-fixer-goes-to-gemini-live-and-pilot-stay-claude.** Under `mod_pipeline.steward_provider = "gemini"`, an
  offline fixer (road-back, walk, blocked Designer, or version Problem) sends a Gemini whole job with zero Claude
  launches; a fixer whose items need a live game (`game-up` or `bridge`) or a Test Pilot sitting stays on Claude.
- **offline-holder-goes-to-gemini-resuming-or-live-holder-stays-claude.** Under `mod_pipeline.steward_provider =
  "gemini"`, an offline pilot road-back holder with no Claude session to resume sends a Gemini whole job with zero
  Claude launches (even under Claude account hold/drain); a pilot holder resuming a Claude session or holding a live
  game stays on Claude.
- **form-and-fault-repair-runs-go-to-gemini-and-sync.** Under `mod_pipeline.steward_provider = "gemini"`, owed form and
  fault-loop repairs plan (`apply=False`) and send (`apply=True`) Gemini whole jobs carrying `form_fault.repair_brief`
  with zero Claude launches; a queued whole-job repair stays `running` (never marked in-place `done`), picks up its
  unit once sent, resets a `never_started` form repair to `owed` without spending a try, marks a `void` repair `void`,
  and marks a finished repair `done` (with `landing=True` for form repair and `auto_cleared` for fault repair). Unset
  or `"claude"` keeps today's Claude Opus repair launch.
- **whole-job-steward-live-queued-and-end-lifecycle.** While a steward or fixer whole job is queued for room, the tick
  waits (`whole_job_queued`, named `waits_on`) without marking it spent or falling back to Claude; when picked up it
  reads `live` and updates its unit; on Stage 3 it is exempt from builder-progress failure (`autonomy_book`); a
  `never_started` hand-back retries the same item without spending the state key; a clean end with no state change reads
  `steward_spent`/`fixer_spent` without falling back to Claude.
- **no-signin-and-unreadable-store-never-fall-back-to-claude.** When no permitted host has sign-in for the configured
  steward provider, the tick files and starts nothing, posts a Conductor stop line, and starts zero Claude runs; an
  unreadable `control.db` holds advancing mods; an unreadable whole-job state reads `blind` and launches nothing.
- **blind-judge-and-ingame-driver-unchanged-by-steward-provider.** Setting `mod_pipeline.steward_provider = "gemini"`
  does not change blind challenge judges (Stages 4 and 5) or in-game acceptance drivers (Stage 6), which keep Claude.
- **per-mod-map-and-visibility-name-steward-provider.** `steward_provider(cfg, mod)` resolves a `{mod/default:
  provider}` map per mod with fallback to `"default"` then `"claude"` and rejects unknown values with `ValueError`;
  `./pipe why <Mod>` (including stale-runner-code gap warning) and the Maturation page (`maturation_now.py`) display
  the configured steward provider.

## LIMITS

- **reuse-existing-steward-and-repair-bounds.** Uses the existing `mod_pipeline.steward_max_per_version`,
  `mod_pipeline.launch_tries`, `REPAIR_LAUNCH_MOST = 3`, and `FAULT_REPAIRS_MOST = 2` limits; adds no new limit.

## OFFLINE SIMULATION: yes

- **What it covers.** Multi-tick transitions across steward (`exit_met`, `exit_not_met`, `batch_fix`), offline/live/
  pilot fixers, offline/resuming/live pilot holders, form and fault-loop repairs (queued -> live -> ended/void/
  never-started), missing sign-in, unreadable store/state, unchanged blind/in-game stages, `./pipe why` and Maturation
  page rendering.
- **Its form.** The real `maturation_dispatch.tick`, `maturation_autonomy`, `form_fault.sync_repairs`, `control.why`,
  `control_settings`, and `maturation_now` against a fake clock, temp `control.db`, temp concept tree, and injected
  `whole_send`, `whole_state`, `whole_room`, and `launch_brief` fixtures in
  `src/RimMandrake/rimflow/selftest_tick_steward_provider.py`.
