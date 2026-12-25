# Work router slice 1

Code: `src/RimMandrake/rimflow/work_router.py`.

## Accepts

`snapshot` emits schema 1 JSON. `plan` emits its shadow decisions as JSON. `page`
renders the same snapshot to Markdown on stdout. These commands accept the existing
account plan, the timed Claude and Codex meters, published lane readings, the checkout
ledger, and run records. Run the commands on Archmagi. The Workshop status supplies
readiness, and the offer filter checks which of those tickets still belong in the
queue. Shadow evaluates each offer independently against the same room. An explicit provider order comes from the ticket ledger. An unordered ticket can
also carry a legacy Codex-only instruction in its title or prose. Gemini uses local Antigravity sign-in evidence and reads both Antigravity quota pools (`agy` for Gemini models and `agy claude+gpt` for Claude/GPT models) when Augur's snapshot or meter rows exist. The fleet page uses Pacific time.

## Failures outside the slice

Reads can describe different moments. A last published tick can miss newer tickets,
host changes and remote unit exits. Older records can lack route, account or end-time
evidence. Some observations, such as the cached Codex reset and dated Gemini log entries,
have limited time precision. The slice cannot recover unread records, prove a cached
Gemini sign-in still works, or discover provider work that produced no shared record.
The screen shows recent routes and a sample of plans and waits. The page folds the
remaining rows into a details section. JSON holds the full available detail.

`send ITEM --dry-run` reads the ticket gates through the real hand-send admission
check and prints the first refusal or an admissible receipt. Pickup still checks
machine and account room. Art is recorded in the ledger home group as described
in `design/specs/2026-11-23-list-dispatch/boundary.md`. The art mark passes the
game work pause and the mod owner hold on both send paths. The plan uses the
Workshop's ready rows, which apply the same rule. Tested by
`selftest_art_passes_game_pause.py`.

## PROMISES

- **load_only_collection_keeps_published_core_counts.** The load-only collection uses published host core counts before a local CPU-count fallback, preserving the full snapshot’s machine lines.

- **waiting_disk_guard_applies_to_all_providers.** A closed disk gate refuses Codex, Gemini and Claude, independently of judge host preference.

- **check_loads_probes_only_missing_remote_readings.** Check-loads starts an SSH reachability probe only when SteveDesktop lacks a finite load or line; complete readings need no extra probe. A reachable unread host still fails and an unreachable one stays excluded.

- **codex_idle_names_reserved_and_ordered_work.** The idle explanation acknowledges Codex work placed by provider orders and reservations. Empty and Claude-only queues keep their existing explanations.

- **antigravity_fallback_reads_once_and_keeps_failure_cause.** Both quota pools share one fallback Augur read; a failed read keeps its cause and is not retried within the snapshot.

- **collection_shares_one_codex_lane_reading.** Account and machine projection use the same Codex lane snapshot, including a failed read. Standalone machine projection reads the lane once when no snapshot was supplied.

- **page_evaluates_its_plan_once.** A page cycle renders and records the same single plan evaluation.

- **plan_history_keeps_needed_rows_and_joins_once.** The plan log keeps today’s samples and the longer window needed by runs in the snapshot, plus the latest earlier row for each open or observed ticket. Agreement consumes sorted samples once and keeps every launch category.

- **judge_moves_only_for_a_measured_load_line.** Under the waiting policy a preferred judge host stays preferred on unread load or a disk refusal. A measured load-line breach permits the alternate host.

- **all_blind_readers_stay_separate_and_use_judge_routes.** Blind and fresh-reader offers use the shared judge classification for grouping, provider eligibility, model choice and session exclusion.

- **bundles_preserve_mod_room_and_reservations.** A bundle keeps its mod disk gate and explicit provider reservation, including reservation role and job fields.

- **collection_reads_only_the_callers_sources.** Plan and launch collection omit page forecasts and run history while preserving route decisions and live builder evidence. A launch uses its supplied offer; check-loads reads machine loads without account or ticket projection.

- **stale_readings_are_labeled.** Age and stale status are explicit. The recorded percentage stays distinct from usable room. A fresh Codex frame does not extend the life of its meter sample.
- **unread_sources_keep_their_reasons.** Failed reads have COULD NOT LOOK with a cause and no invented count.
- **unread_inputs_do_not_look_empty_on_the_page.** Unread meter, plan facts and host notices keep their source causes. Routes and spend show when the view is incomplete and keep the readable rows. An unread Workshop lane leaves the wait reading unavailable in JSON and on the page.
- **missing_gemini_marker_is_an_empty_read.** A missing local sign-in marker means no route has sign-in evidence. A refused read names its cause.
- **allowance_names_unread_inputs.** The page names missing inputs when they prevent the plan from choosing a step. It also shows when no active plan step applies.
- **daily_allowance_keeps_the_weekly_pool.** Today and tomorrow use the plan's leave lines across Pacific midnight, schedule changes and resets. A reset needs a new sample.
- **codex_orders_never_fall_back_to_claude.** An explicit Codex order is a Codex route or a wait.
- **structured_provider_orders_bind_shadow.** The assigned provider binds offer projection and shadow placement. A closed gate keeps the ticket on its assigned provider.
- **shadow_routes_use_ready_work_and_reported_room.** Proven test work gives Codex first call, unordered offline Sonnet-class or read-only work can use signed-in Gemini, and other work uses the permitted live Claude account on a host with room. A measured exhausted 5-hour window also closes that route until its reset.
- **dec1_morning_shows_why_codex_is_idle.** With last-known room, a stale Codex meter and no ready ticket, the page says both why the lane is idle and what measurement is owed.
- **routes_use_recorded_evidence_and_weighted_spend.** Live runs and today's ends use recorded destinations and reasons. Unattributed spend remains unattributed and spend uses weighted tokens.
- **commands_only_read_and_render.** Snapshot, plan and page have no claim, refresh, launch, switch or control write. Only the caller's redirection writes the Markdown file.
- **an_unpublished_filing_cannot_queue_a_whole_job.** An explicit send checks that the ticket exists on origin/main before asking the Workshop to start or queue it. A missing filing says no job started and tells the caller how to publish and retry. A stale local origin ref is refreshed before reporting a missing filing.
- **shadow_names_the_gemini_whole_job_destination.** A Gemini-ordered offline ticket can use a whole-job destination. When none is ready, the plan gives each destination's reason.
- **shadow_sends_gemini_overflow_to_the_work_desktop.** The plan reads each machine's Gemini slots as the lane counts them (a sent Gemini job holds a slot of the machine it runs on). Archmagi takes Gemini work while its own slots have room; then the Work Desktop, up to its own slots. A ticket ordered to Gemini with a check is routed like any other (Archmagi first, then the Work Desktop); the Work Desktop worker makes no pick of its own while `router.binds` is on. A Stage 3 build or a game home never goes to the Work Desktop. With both full, the row names each machine's reason.
- **gemini_room_does_not_reopen_steve_claude_route.** A measured Gemini opening can admit a Gemini plan on SteveDesktop while the separate Claude load gate remains closed.
- **whole_job_screen_shows_queue_start_and_end_evidence.** The page lists queued, running and ended whole jobs with the machine, recorded time and wait reason. A queue with no assigned machine says so through its placement reason.
- **plan_log_rows_keep_the_reason_of_the_plan.** Each row of the plan log keeps the plan's own reason (`why`, at most 200 characters), so a later read can say whether a plan that placed a ticket nowhere was right. Real record: 9 launches of 2026-12-07 read "planned to wait" and 5 could not be judged because the log held no reason.

- **dec1_replay_shows_four_wrong_provider_starts.** The four starts on SteveDesktop retain their intended and actual providers. The shared start check now parks every one.
- **replay_counts_reset_room_only_with_evidence.** A measured reset and eligible wait yields the points the plan allowed before reset. Missing evidence leaves the count UNMEASURED.
- **dec1_evening_replay_keeps_source_evidence.** Preserve the observed evening send records and their gaps. Replay the measured pickup loads against the same machine brake used by the worker.
- **agy_pools_stay_separate_in_router_room_and_runs.** The router projects and renders the `agy` (gemini) and `agy claude+gpt` pools separately from Augur's Antigravity snapshot, checks room on each model's own pool without conflating them, and books `claude-` runs on the `agy` lane to `agy claude+gpt`.
- **unordered_sonnet_offline_tickets_route_to_gemini.** An unordered, offline ticket whose offer model is unset or Sonnet class (including checkless tickets as check-first whole jobs) routes to Gemini when Gemini has room, and falls back to Claude when Gemini has no room. Offers naming Opus or Fable, a blind judge role, an art job, a reserved job, or non-offline work stay off Gemini.
- **bundle_is_asked_once.** With `router.binds` on, ready tickets of one system group into one work bundle first, and `work_router.plan` evaluates and returns one route row for the whole bundle rather than routing member by member.
- **bundle_takes_strictest_need.** A work bundle inherits the strictest `needs` among its members (a bridge member makes the bundle need the bridge), the single provider order when any member carries one, the strictest model class, and the union of host refusals.
- **different_orders_never_share_a_bundle.** Two ready members of the same system with different provider orders (including legacy `codex_only`) are split into separate bundles; this is the one case that splits a system's bundle.
- **held_member_is_left_out_with_its_reason.** A member held by `list_dispatch.lane_hold` (Stage 3 build, filer-owned act, or open Work Desktop take) is left out of the bundle and waits alone with its lane hold reason.
- **unbound_lane_is_unchanged.** With `router.binds` off, the lane reads no router plan and keeps its exact existing bundle grouping and provider rules.
- **plan_row_names_model_and_effort.** Every routed row emitted by `work_router.plan` names both `model` and `effort` read only from `effort.py` (or a usable `agy` `claude-*` model when explicitly ordered to Gemini), and with `router.binds` on the Claude, Gemini, and Codex lanes start the named model and effort.
- **first_choice_equals_pick_model.** For an unclimbed ticket routed to Claude, the router's first-choice model equals `list_dispatch.pick_model` and its effort equals `effort.level(model)`. With `router.binds` off, `pick_model` decides as before.
- **reservation_is_read_with_its_evidence.** Provider reservations (`router.reservations` in the control store, step `router-reservations`, shipping graphics -> Codex and audio -> Gemini with owner evidence and date) bind routing to the reserved provider and print the reservation and its evidence on any wait or refusal.
- **unknown_model_is_never_guessed.** A model name or effort that `effort.py` does not know is skipped by both `work_router.plan` and the bound lanes, prints the valid model names from `effort.py`, and starts nothing on a guess.
- **climb_route_beats_first_choice.** A pending climb route (`routes_tried` / `climb`) is honoured before the first-choice model and effort.
- **read_only_reads_follow_gemini_first_setting.** `work_router._route_offer` places an unordered offline read-only read by `ticket_lane.codex_lane.gemini_first` (the same setting the ticket lane reads through `codex_lane.gemini_first_on`): with the setting on and Gemini open in the account plan, the read goes to Gemini; with the setting off (or unreadable) or Gemini closed in the account plan, the plan keeps today's placement.
- **read_only_read_waits_when_gemini_slots_are_full.** With `ticket_lane.codex_lane.gemini_first` on and Gemini open in the account plan, an unordered offline read-only read that no Gemini machine can take now (every Gemini slot is full, or the machine is over its load line, or its route is marked down) gets no provider and a `why` that names the cause (`its 4 Gemini slots are full`). The plan never places such a read on Claude or Codex; the ticket lane starts it on Gemini as a slot frees. Danger it guards: with `router.binds` on, the read would start twice, or on Claude Opus, while Gemini has only a short wait.
- **claude_start_pause_is_a_plan_wait.** While the lane's Claude start pause (`list_dispatch.json` `claude_pause`) is on, or its `on` value is not a boolean, no plan row names Claude: each ticket that only Claude could take waits, and its `why` names the pause (`Claude start pause: on (...)`), not the plan account. The pause decides before the account plan does. With the pause off the account plan (`./acct can-use`) alone decides each Claude placement.
- **long_work_prefers_gemini_or_codex_near_claude_switch.** Within `PLANNED_SWITCH_WINDOW_S` (1 hour) before a planned Claude account switch (`planned_claude_switch` from `account_plan.decide` / `account_plan.week_ahead`, affecting the candidate Claude hosts' live account), unordered offline long work (non-read-only, non-short, non-Fable, non-blind-judge, non-art, non-reserved, not `after_gemini`, no `pin_session`) starts on Gemini first (`agy` native `gemini-*` pool only, never `agy claude+gpt`) and then on Codex when Gemini cannot take it, falling back to Claude when neither has room. Tested by `t_long_work_prefers_gemini_or_codex_near_claude_switch` in `src/RimMandrake/rimflow/selftest_work_router.py`. Limits weighed and dangers guarded: (1) lead window `PLANNED_SWITCH_WINDOW_S` (3,600 s; ends no work) guards against losing long Claude runs when a planned switch stops live Claude processes (measured 2026-12-02: switches at 12:05 PM and 12:11 PM stopped 5 and 6 Claude processes while 5 Codex and Gemini jobs ran through both), without needlessly diverting work hours early; (2) native `agy` pool only plus `_agy_pool_closed` (5-hour window, weekly > 0%, account-plan leave line) and machine Gemini slot caps guard against emptying the `agy claude+gpt` 5-hour pool (measured 2026-12-02: two Opus jobs on `agy` emptied it in about 25 minutes) or overspending Gemini's window; (3) Gemini-before-Codex plus `codex_block` (fresh measured meter strictly above its leave line, host load, free Codex slot) guard against spending the user's Codex reserve or piling work onto a stale/nearly-spent Codex pool (measured: 8 points above its line on 2026-12-02; 0% ESTIMATE / unmeasured on 2026-12-09).
- **reachable_machine_carries_load_and_line.** `work_router.machines_of` reads SteveDesktop's OS load and core count live via `list_dispatch.host_load` when not under test (or from `dispatch["machines"]["SteveDesktop"]`, falling back to `row["codex"]`, when under test) and computes `load_line` from `machine_line.line_of(cores, cfg)` (falling back to `row["machine_line"]`). Under `waiting_policy`, a hand launch pinned to an open SteveDesktop is admitted rather than refused `'COULD NOT LOOK: machine load or machine line'`. Item `RIMMANDRAKE_FIND_WHY_ROUTER_READS_NO_LOAD_ON_STEVEDESKTOP`. Tested by `t_reachable_machine_carries_load_and_line`.
- **reachable_machine_without_load_fails_check.** `work_router.machine_load_check` (and `work_router.py check-loads`, which probes remote SSH reachability when live and a load reading is missing) goes red (non-empty failure list / exit 1) whenever a reachable machine (`Archmagi`, or `SteveDesktop` when reachable) lacks a finite numeric `load` or `load_line`, and stays green (empty list / exit 0) when every reachable machine carries both numbers (even when over its line) or when an unreachable remote machine has no load reading. Item `RIMMANDRAKE_FIND_WHY_ROUTER_READS_NO_LOAD_ON_STEVEDESKTOP`. Tested by `t_reachable_machine_without_load_fails_check`.

- **a_preference_leaves_a_provider_that_is_out_over_a_day.** A ticket's provider mark that carries no words of the user (`provider_user` false on the ledger Item: its event has no `ownerSaid` or `byCard`) is a preference. When the marked provider (`codex`, `gemini`) has a MEASURED, fresh meter at or under its line and its reset is more than `ORDER_OUT_HOURS` (24) ahead, `work_router.stale_order` makes the plan place the ticket as if unmarked (the row carries `order_left`), and `work_router.py plan --admit` lifts the mark with one ledger line (`rimflow provider <ID> --to none --from <provider> --why "delegated: technical: provider out: …"`, shown by the daily digest). Kept as they are: an order with his words, a reservation (graphics, audio), a ticket a lane holds (`lane_hold`, `climb`), a stated model, an unmeasured or stale meter, a reset within 24 hours, and a launch refused for machine load. Danger the 24 hours guards: code waiting days behind an exhausted provider while others have room (measured 2026-12-13: 12 code tickets, 5 days, two Claude accounts over 95% left); a shorter limit moves work on short window dips. Tested by `src/RimMandrake/rimflow/selftest_provider_order_leaves_out_provider.py`.

- **hand_launch_is_offered_only_claude.** A hand launch (`detached_helper.py launch`, direct lines included) asks the router with `provider_order: claude`, because its launcher starts only Claude runs and the router cannot read what a hand brief needs (ssh to the other machine, a game, a direct-line close). The router then places the launch on a Claude host or makes it wait. The router never names a Gemini or Codex model that the launcher would refuse. A stated non-Claude `--model` is refused by the router with its reason. Danger it guards: the router named `gemini-4-neon-high` for a direct worker and the launch ended `refused: model 'gemini-4-neon-high' is not one of fable, opus, sonnet` (Archmagi, 1:33 PM PST 2026-12-13). Program starts that can send a whole job (`fast_add.py`, the maturation tick) keep the full choice of provider. Tested by `src/RimMandrake/rimflow/selftest_hand_launch_routes_claude_only.py`.
- **a_model_with_its_own_meter_goes_where_that_meter_has_room.** A Claude start of a model that has a weekly meter of its own (today Fable) reads that meter (`account_route.for_model`, asked by `work_router._model_account`). The live account keeps the start while its meter is over the machine-safety floor (`account_plan.SAFETY_LEAVE_FLOOR_PCT`). Else the start goes to the other account with the most of that meter left, when the whole week of that account is over its line and its login can carry a process on the machine. A meter that is not read refuses nothing. When no account has room, the start is refused with each account's percent. A model with no meter of its own (Opus) is placed as before. No line, step or account order of the plan changes. The launcher binds the run to that account alone (`detached_helper.bind_run_account`), and it reads the same rule for a start that no router placed. Danger it guards: `launch --model fable` chose steven at 0% of its Fable week and 17% of its whole week, and the run ended at its first request (Archmagi, 5:58 PM PST 2026-12-24). Tested by `src/RimMandrake/rimflow/selftest_model_account.py`.
- **a_codex_burst_goes_to_the_machine_with_more_room.** `work_router.workshop_host("codex", …)` places each Codex whole job of a lane tick through `codex_host.place`. The job goes to the machine with more room under its load line: the line (`machine_load_per_core` × cores) less the machine's load, less `codex_host.JOB_LOAD` (1.0) for each Codex job that the tick has already placed there. Archmagi keeps a tie. When Archmagi is over its line, only a remote machine with room left takes the job; otherwise the job waits, as before. A machine whose load or cores cannot be read takes no comparison: Archmagi keeps the job (the remote) or the old rule holds (Archmagi). Not changed: the load lines, the slot counts, the account plan. Every kind that the lane sends to SteveDesktop (whole `build` and check-first `build`; reviews stay on Archmagi) ran there on a real Codex job (2:09 PM PST 2026-12-13, `codex_lane.run_codex`, both wrote their file and answered OK). Danger it guards: after the Codex reset at about 11:27 AM PST 2026-12-13, 21 plan rows went to Archmagi at 11:30 AM; Archmagi then read 1.29 per CPU against its 1.25 line while SteveDesktop read 0.18. JOB_LOAD's evidence: 23 placements on SteveDesktop on 2026-12-12 read about 0.83 load per running Codex job. Tested by `t_a_burst_of_codex_sends_spreads_over_both_machines` in `src/RimMandrake/rimflow/selftest_codex_lane.py` and `t_codex_placement_takes_the_machine_with_more_room` in `src/RimMandrake/rimflow/selftest_codex_host.py`.

- **room-freshness-uses-machine-time.** `machines_of` dates slot freshness by the lane's `machines_at`, falling
  back to `at` for older readings. Fresh room published during a tick remains usable beside older ticket rows;
  stale room still takes the existing remote refresh path. The machine page labels room by the same date.
  This machine's own stale row is counted again from its run records (`list_dispatch.own_live_now`, with the
  `slot_items` that the tick published); a count that cannot be made leaves the row stale. Danger it guards: on
  2026-12-24 a list tick spent 15.5 min on two queued launches before it published room, and two hand launches were
  refused while Archmagi had room. A count that missed a live run would start one past the slots.
  Enforced by: `selftest_work_router.py::t_a_long_tick_does_not_close_a_host_to_a_hand_launch`,
  `selftest_work_router.py::t_a_long_tick_does_not_close_this_machine_to_a_hand_launch`,
  `selftest_list_dispatch.py::t_own_live_now_counts_what_holds_a_slot_now` and
  `selftest_list_dispatch.py::t_room_is_published_before_launches`.

## Replay

`work_router.py replay [FIXTURE]` reads the dated fixture in this folder by default.
It uses the shared starter verdict for each recorded start and counts available
points in proved reset windows with eligible waiting work. Historical gaps remain
visible. Offline simulation uses no host, meter, provider or control writes.
