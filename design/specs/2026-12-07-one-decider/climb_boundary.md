# BOUNDARY: a job whose run ended with a failure signature of the work climbs one step, for a run of any provider, Design Version 0.1.0

Item `RIMMANDRAKE_BUILD_CLIMB_FOR_STUCK_CODEX_AND_GEMINI_RUNS` and `RIMMANDRAKE_ENFORCE_CLIMB_ROUTE_IN_CLAUDE_LANE`. Design: `design.md` section 7 (Effort and escalation) in
this folder. The user's decision of 2026-12-07: "escalation as one consequence of certain failure signatures".

Code: `src/RimMandrake/rimflow/effort.py` (the route table: providers, models, rungs, efforts, `parse_route_key`,
`resolve_model`); `left_open_continue.py` (`ladder_step`, `end_evidence`, `end_facts`, `end_signature`,
`climb_for_end`, `provider_usable`, `climb_conductor`); `whole_jobs.py` (`record_end` and `end_facts_of`: the writer
of a Codex or Gemini run's end states the facts); `codex_lane.py` (`work_end`, `receive_routed_end`,
`reconcile_routed`, `settle_and_climb`, `level_dispatch_clone`, `end_check`, `climb_routed`, `climb_reading`);
`control_settings.py` (the switch `ticket_lane.codex_lane.climb`, step `lane-flags`); `list_dispatch.py` (`load_cfg`,
`climb_enabled`, `climb_state`, `_member_offer`, `_decide`, `ready_bundles`, `launch`, `execute`, `_repeat_refusal`);
`work_router.py` (`offer_rows`, `group_offers`, `merge_bundle_offer`, `stale_order`, `_route_offer`,
`_route_offer_core`, `_claude_wait_reason`); `run_codex_job.py`, `run_gemini_job.py`, and `whole_jobs.run` (a step's
model and effort reach both Codex and Gemini runs). Tests: `selftest_climb_for_stuck_runs.py` (each promise below
under the test of its own name, `t_` and underscores) and `selftest_accept_climb_route.py` (acceptance scenarios). The
Claude ladder of `design/specs/2026-11-25-effort-ladder/boundary.md` stays as it was, and its tests stay green.

## Where a run end enters the ladder

- A Codex or Gemini whole job ends: `codex_lane.work_end` sends both Archmagi and remote SteveDesktop ends to
  `receive_routed_end`, and `reconcile_routed` settles finished units on ticks (returning early without climbing when
  `waiting_starts.restart_frozen` restarts a frozen unit). Both paths call `settle_and_climb`. `settle_and_climb`
  reads the item's outcome check once (`end_check`, after `level_dispatch_clone`) and passes the check to
  `whole_jobs.record_end`. `whole_jobs.record_end` writes the end's hand-off record with the route, the facts, and
  `result_fields` in its evidence, and `climb_routed` reads that record.
- A Claude helper's end still climbs inside `left_open_continue.plan` (its own door; it keeps its own effort and model
  steps, with no other provider). The same `ladder_step` serves both.

## ACCEPTS

- **a-whole-job-end.** A hand-off record from `whole_jobs.record_end` whose evidence is in the one spelling of
  `end_evidence`. The ticket is open and the climb's switch is on.

## DOES NOT SURVIVE (not promised)

- **a-claude-helper-end-climbing-to-another-provider.** The Claude helper's own `plan()` passes no other provider, so a
  stuck Claude helper still climbs only its own effort and model. A job that began on Codex or Gemini and climbed onto
  Claude is handed to the Claude lane, which now reads `routes_tried` and starts the climb's named model and effort.
- **a-run-that-errors-for-a-reason-of-the-work.** A run whose end reads `error` is a fault of the system by this page:
  it never climbs, though the cause may have been the work.
- **a-live-run-on-a-real-lane.** No test starts a real Codex or Gemini run on a climb.

## PROMISES (each one is owed a check)

- **every-route-has-its-rung-in-the-one-table.** `effort.py` holds the one list of providers, models, rungs and efforts.
  Sonnet, the default Codex model (`gpt-6.1-sol`) and the default Gemini model (`gemini-4-neon-high`) are rung 1; Opus,
  `gpt-6.2-sol` and `gemini-4-carbon-high` are rung 2; Fable 5.2 alone is rung 3. A model that the table does not name
  has no rung, and no step is guessed for it.
- **each-signature-climbs-one-step-for-every-provider.** A run of Claude, Codex or Gemini that ended by itself climbs one
  step, effort first, when the outcome check failed, or a filing refusal about the work has no answer, or a reader's
  significant finding is still there after the repair.
- **a-non-signature-never-climbs.** A red test during the work, a kill, a hang guard, a missing program, or a sign-in
  fault climbs nothing. A wrong check, a check that could not look, a holding check, or a stop by a person climbs
  nothing. A blind judge does not climb. A model with no rung does not climb.
- **the-steps-come-in-order-and-no-route-is-tried-twice.** The steps are: a higher effort on the same model; another
  provider on the same rung, as a fresh run; a model on the next rung, as a fresh run; then the Conductor. The job keeps
  the list of the routes tried and no route is offered twice. The rung never goes down.
- **a-provider-under-its-line-is-skipped-and-not-counted-as-tried.** When `left_open_continue.ladder_step` considers
  another non-Claude provider (`p != provider` and `p != "claude"`), a provider that `./acct can-use` says NO for
  (Codex: `codex`; Gemini: `agy`) is skipped and is not added to `tried`, so `ladder_step` offers that provider again
  when its line lifts. `ladder_step` does not call `usable` on the ending run's own provider (`p == provider`) for the
  same-model effort step or the next-rung model step, and `provider_usable` never skips Claude (the Claude account gate
  runs at launch). A line that cannot be read does not skip a provider.
- **a-job-that-tried-every-step-is-one-record-to-the-conductor.** When no step is left, one line reaches the Conductor
  (head `EFFORT LADDER`) with the list of the routes tried, once for the job.
- **the-writer-states-each-fact-the-climb-reads.** `end_evidence` writes the run, how it ended, its route, the check, each
  refusal left unanswered and each file with a finding left; `end_facts` reads them back. A fact that was not written
  reads "not read", never as a failure. `whole_jobs.record_end` writes the route and the check into its record.
- **the-lane-requeues-the-job-on-the-next-route-and-keeps-the-list.** A Codex or Gemini step queues the same ticket
  again as a fresh whole job with the next route and the old brief. The ticket's provider order follows the step, and
  `routes_tried` and `climb` ride on the lane record. A Claude step hands the ticket back to the Claude lane with the
  route in the reason.
- **the-lane-climbs-nothing-for-a-non-signature-or-a-switch-that-is-off.** A killed run, a check that holds and a switch
  that is off leave the job as it ended. A climb that cannot be done (the provider order is refused) leaves the job
  waiting with its reason on its record (`climb_waits`) and writes one line to the Conductor.
- **the-climb-switch-turns-off-and-an-unreadable-one-is-not-on.** The climb switch lives in `control.db` as
  `ticket_lane.codex_lane.climb` (step `lane-flags` in `control_settings.py`, read with `./pipe settings` and toggled
  with `./pipe set`). `list_dispatch.load_cfg()` overlays `lane-flags` onto `cfg["codex_lane"]["climb"]` and raises
  `control_settings.SettingMissing` when `ticket_lane.codex_lane.climb` is absent from `control.db`;
  `list_dispatch.json` holds no `codex_lane` block or live `"climb"` key. Only `list_dispatch.climb_enabled(cfg)` and
  `codex_lane.climb_reading` default to true when an already-loaded `cfg` dict omits `codex_lane.climb` (for example,
  a custom JSON path passed to `load_cfg(path)` without the `control.db` overlay). When `codex_lane.climb_reading`
  cannot read the switch (including `SettingMissing`), `climb_reading` returns `could_not_look` with its cause.
  `codex_lane.climb_routed` then returns `act: none` with that cause and leaves the lane record at `whole_returned`
  without writing the cause onto the lane record (`settle_and_climb` writes `climb_waits` only on an unexpected
  exception inside `climb_routed`).
- **the-present-claude-ladder-is-unchanged.** `ladder_step(rec, why)` with no job list gives the Claude steps of the effort
  ladder page as before (Sonnet to xhigh, Opus, Fable 5.2, the Conductor), and still does not climb a model of no tier or
  a blind role.
- **a-check-is-read-only-in-a-clone-that-holds-the-landed-commit.** A job lands on origin/main before it ends, so
  `end_check` first brings the dispatch clone level with origin/main (`level_dispatch_clone`, by `seat_sync.py`) and only
  then reads the check. A clone that was behind the landing reads the check that now holds, not a failure on old code. A
  clone that cannot be brought level makes `end_check` return `unmeasured`, and `whole_jobs.record_end` writes
  `check: NOT READ: <plain cause>` via `job_result.not_read` (2026-12-07 standing ruling). `end_signature` treats
  `NOT READ:` as a system fault rather than a work failure, so the job does not climb and the evidence names the cause.
  (`fx["sync"]` is the test's door for the refusal.)
- **a-reader-flag-counts-for-a-run-only-when-it-names-a-file-of-that-run.** `whole_jobs.end_facts_of` reads
  `code_review_status.flags()`. A flag counts for the run only when the flagged path is in `request["paths"]` and the
  flag timestamp is at or after the run start. A flag that another run set in that window never climbs this run; a run
  that owns no named file has no flag of its own. (A flag names a file, never a commit: the flag record has no commit
  field.)
- **lane-starts-the-route-of-the-climb.** When `ticket_lane.codex_lane.climb` (overlaid into `cfg["codex_lane"]["climb"]`)
  is on and a ticket has a pending climb route, `work_router.plan` (`_route_offer_core`) and `list_dispatch._decide`
  select that route's exact model and effort (`effort.parse_route_key`). `list_dispatch.launch` passes `--effort` to
  `detached_helper.py launch`, and `whole_jobs.run` writes `model.txt` and `effort.txt` for both Codex and Gemini
  (resolving non-`claude-` Gemini models via `effort.resolve_model`). In `_decide`, special runs (`judge`, `ctake`,
  `dline`, `solo`, `close_fix`) skip the climb model override, and a pending non-Claude climb waits as `climb_waits`
  when `router.binds` is off. Climb-tracked tickets (`climb` or `routes_tried`) stay solo in `ready_bundles`,
  `_decide` (`climb_solo_ids`), and `work_router.group_offers`. When `"climb"` is off, `_decide` uses the router plan's
  validated model and effort (`_validate_plan_model`) when `router.binds` is on, `_role_model("builder")` for special
  lane kinds, and `pick_model` (plus `role_models.effort_override`) for ordinary tickets.
- **tried-route-is-never-repeated.** Both `list_dispatch._decide` and `work_router.plan` read `routes_tried` (plus the
  lane's started climb attempts) and never start any route already in `routes_tried`. After a climbed route starts once,
  subsequent ticks refuse to start that route again. A launch that returns the same `REFUSED` refusal twice for the same
  input is stopped and never sent a third time (`repeat-refusal`).
- **closed-named-route-is-a-wait-not-a-downgrade.** When a ticket's named climb route is closed (an account at its leave
  line, a machine over its load line, a route mark or full slots), `work_router.plan` and `list_dispatch._decide` wait
  with the specific reason naming the account or load line, and never downgrade to a lower model or another provider.
  Under the 2026-12-13 ruling (`standing_rulings.md` §Any provider can do any pipeline job), `work_router.stale_order`
  preserves offers with `climb` rather than lifting their provider mark when a provider is out over 24 hours. A pending
  Claude climb route also bypasses `claude_for_mod_builds_only` in `list_dispatch._decide`.
- **ticket-without-climb-is-unchanged.** A ticket with neither a climb record nor `routes_tried` follows the existing
  model pick, bundling, effort default and `LEFT OPEN` continuation rules unchanged.

## LIMITS

- No limit is added. The ladder ends by itself: at most one try of each route (12 routes in the table today), then the
  Conductor. Danger guarded by "no route twice": a job that climbs without end on a fault that needs a person.
- Not a limit: the Carbon row of rung 2 is a guess [~60%], written beside the table with its evidence; the daily review
  corrects the table.

## Offline simulation: yes

The selftest runs the real ladder, the real writer and the real lane step on fake ends, a temp lane record and fake doors
(provider order, Claude hand-back, Conductor line, account line). The selftest copies no logic. The live part (a real Codex or
Gemini run on a climbed route) is not simulated.
