# BOUNDARY: Stage 3 offline build provider (`mod_pipeline.build_provider`), Design Version 0.1.0

Code: `src/RimMandrake/rimflow/control_settings.py` (declaration `mod_pipeline.build_provider`, step
`mod-build-provider`), `src/RimMandrake/rimflow/maturation_dispatch.py` (`build_provider`, `read_build_provider`,
`overlay_whole_jobs`, `check_provider_hosts`, `_whole_job_item_ended`, `readiness_stop_row`, `readiness` CLI,
`held_rows`/`paused_rows` standing-stop surfacing, Stage 3 whole-job decision, send, live/queued tracking, end reading,
Conductor stops, `cert_red_decide`/`cert_launch` whole-job routing, and `pilot_launch` Stage 3 routing),
`src/RimMandrake/rimflow/maturation.py` (`launch_mod` Stage 3 refusal when `build_provider` is non-Claude),
`src/RimMandrake/rimflow/maturation_autonomy.py` (`whole_job_queued` wait class, no Claude steward on
whole-job stops, explicit `RM_CONTROL_ROLE` tagging for stewards/fixers),
`src/RimMandrake/rimflow/detached_helper.py` (`control_spec` role and report-card forwarding),
`src/RimMandrake/rimflow/model.py` and `src/RimMandrake/rimflow/cli.py` (`spawn --provider`),
`src/RimMandrake/rimflow/control.py` (`blocking_run` admission and ExecCondition refusal of Claude Stage 3 builders
under non-Claude `build_provider`, `./pipe why <Mod>` provider and stale-runner-code gap check),
`src/RimMandrake/Utils/maturation_now.py` (Maturation page provider display and whole-job run placement).

Tests: each promise below has a test of its name in `src/RimMandrake/rimflow/selftest_mod_build_provider.py`.

Item: `RIMMANDRAKE_BUILD_TICK_SENDS_MOD_BUILDS_TO_GEMINI_BY_ONE_SETTING`. The owner's order of 12:05 AM PST 2026-12-06
moved the majority of work to Gemini because Claude accounts drain too fast. Four hand sends that night (DirectSun,
FlowWorks, Ignition, Explosive Knockback) showed two faults: `./pipe off <Mod>` refused the Gemini send too, and nothing
sent builds while the Conductor window slept.

## ACCEPTS (the only inputs this feature is built for)

- **control-store-setting.** `mod_pipeline.build_provider` in `control.db`, declared as a nullable enum of
  `("claude", "gemini", "codex")` (migration step `mod-build-provider`, initial row `null` = unset). `build_provider(cfg, mod)`
  also accepts a `{mod/default: provider}` map in `cfg`.
- **stage-3-offline-build.** Advancing mods at `offline_build` with build-work refusals, respecting owner holds,
  `pipe off`, pipeline pause, `enabled`, `stale_clone`, `one_mod_gate`, and `one_run_fence` (`mod_pipeline.max_live`
  guards Claude runs on the Claude account and does not count or gate Codex/Gemini whole jobs).
- **permitted-whole-job-hosts.** Archmagi and SteveDesktop (when SteveDesktop is not switched to pipeline-only). Work
  Desktop takes offline pipeline work only and is never a permitted host for mod builds.

Anything else is outside.

## DOES NOT SURVIVE (not promised; where the tick notices, it says so and stops)

- **unreadable-control-store.** When `control.db` (or SteveDesktop's copy) cannot be read, `read_build_provider()`
  returns `COULD NOT LOOK` and the tick holds every advancing mod rather than falling back to Claude.
- **unreadable-whole-job-state.** When `list_dispatch/state.json` exists and cannot be read while a mod uses a whole-job
  provider (or tracks an active whole job), the tick reads `blind` and launches nothing.
- **provider-disappears-mid-run.** If a host loses sign-in while a queued request waits, the next tick sees no permitted
  host with sign-in and posts a stop for the Conductor without falling back to Claude.
- **unknown-provider-value-in-cfg.** A direct caller supplying an unknown provider string in `cfg` gets `ValueError`.

## PROMISES (each one is owed a test of the same name)

- **setting-gemini-sends-whole-job-no-claude-launch.** With `mod_pipeline.build_provider` set to `"gemini"` (or
  `"codex"`), the Stage 3 tick files the AUTOBUILD ticket with that provider, sends one whole job with the brief of
  `maturation.py brief <Mod>`, and starts no Claude builder (including when Claude's account gate is held or draining).
- **setting-unset-or-claude-keeps-claude-launch.** With `mod_pipeline.build_provider` unset (`null` or unmigrated) or
  `"claude"`, the Stage 3 tick launches today's Claude builder and makes no whole-job send.
- **whole-job-live-and-queued-wait-without-fallback.** While a whole-job request for the mod is queued for room or live,
  the tick waits on it, launches no second builder, and never falls back to Claude.
- **whole-job-end-is-read-like-claude-builder.** When the whole-job run ends, the tick respects `settle_s`, reads
  resolved bars or ready-to-advance as progress, and stops on a clean end with no progress without falling back to Claude.
- **two-whole-job-failures-stop-and-post-conductor.** A whole-job failure (`error`, `hang guard`, `stalled`, `killed`,
  `void`) retries the same AUTOBUILD ticket once; a second failure on the same ticket stops the mod, posts for the
  Conductor, says so by name on `./pipe why <Mod>`, and starts no Claude builder or steward.
- **work-desktop-hand-back-spends-no-try-and-sends-the-build-again.** Every whole-job send of a mod build names its mod
  (`build_mod`), so the route never places it on the Work Desktop. A whole job that a machine handed back before pickup
  (`never_started` on the lane record) is read as ended and the same AUTOBUILD ticket is sent again with no try spent.
- **no-room-and-no-signin-stops-and-posts-conductor.** When the configured provider has no room and no sign-in on any
  permitted host, the tick files and starts nothing, posts for the Conductor, says so by name on `./pipe why <Mod>`, and
  starts no Claude builder.
- **judging-stages-unchanged-by-build-provider.** Setting `mod_pipeline.build_provider` to `"gemini"` does not change
  blind challenge (Stages 4 and 5) or in-game acceptance (Stage 6) launches.
- **pipe-why-and-maturation-page-name-build-provider.** `./pipe why <Mod>` and the Maturation page (`maturation_now.py`
  summary and mod card) name the provider that builds Stage 3 and show a live whole-job run on the mod.
- **map-by-mod-with-default-resolves-per-mod.** `build_provider(cfg, mod)` resolves a `{mod/default: provider}` map per
  mod with fallback to `"default"` then `"claude"`, and an unreadable control store holds every advancing mod.
- **ignition-one-bars-launch-paths-obey-build-provider.** Every path that can start a Stage 3 offline builder reads
  `mod_pipeline.build_provider`: `decide`/`execute`, `cert_red_decide`/`cert_launch`, `pilot_launch`, `maturation.launch_mod`,
  `control.admit`, `control.condition`, and `left_open_continue` (via `control.blocked`). With `"gemini"` (or `"codex"`),
  replaying the Ignition 1-bar failure path (`RIMMANDRAKE_AUTOBUILD_IGNITION_ONE_BARS_LEFT`, `rm-detached-bench-rimmandrake-autobuild-ignition-one-bars-1796560795`)
  starts zero Claude builders, sends one whole job on tick/cert/pilot paths, refuses Claude admission/start/continuation
  while still admitting stewards and judging stages, and `./pipe why <Mod>` explicitly warns when the live dispatch
  clone's overlaid code predates `mod_pipeline.build_provider`.
- **superseded-item-lifts-whole-job-stop.** A `whole_job_failed` stop in `state.json` drops automatically at the next
  tick when its item is done, dropped, or superseded on the ledger, and stays while its item is open or the ledger
  cannot be read.
- **readiness-row-reads-whole-job-stop.** `maturation_dispatch.readiness_stop_row` (and `maturation_dispatch.py readiness <Mod>`)
  reads a standing `whole_job_failed` stop as a readiness-list row (`blocks` while its item is open, `lifts_next_tick`
  once its item is done, dropped, or superseded, `could_not_look` when `state.json` or the ledger cannot be read,
  `clear` when no stop stands), and `held_rows`/`paused_rows` surface a standing stop on parked mods.

## LIMITS

- **whole-job-max-fails.** `WHOLE_JOB_MAX_FAILS = 2` (in `maturation_dispatch.py`). Danger: a broken whole-job build
  fails on every tick in an unattended loop, spending Gemini/Codex quota with no progress. Evidence: the ticket
  requirement ("or the whole job failed twice on the same ticket, the tick says so by name on ./pipe why <Mod> and posts
  it for the Conductor; it does not start Claude by itself") and `codex_lane.GEMINI_TRIES = 2`. Ends no work permanently:
  `maturation_dispatch.py clear <Mod> --why "..."` lifts the stop, and the tick drops it automatically when its item is
  done, dropped, or superseded on the ledger.
- **settle-wait.** Uses the existing `mod_pipeline.settle_s` (180 s) so a just-ended whole job's published commits reach
  the dispatch clone before the tick judges its refused bars.

## OFFLINE SIMULATION: yes

- **What it covers.** Multi-tick Stage 3 dispatch transitions (unset vs `"gemini"` vs `"codex"`, queued -> live ->
  settling -> ended with progress, ended with no progress, 1st failure -> retry same ticket -> 2nd failure -> stop +
  Conductor post, no room + no sign-in -> stop + Conductor post, judging stages unchanged, `./pipe why` and Maturation
  page rendering).
- **Its form.** The real `maturation_dispatch.tick`, `control.why`, `control_settings`, and `maturation_now` against a
  fake clock, temp `control.db`, temp concept tree, and injected `whole_send`, `whole_state`, and `whole_room` fixtures
  in `src/RimMandrake/rimflow/selftest_mod_build_provider.py`.
