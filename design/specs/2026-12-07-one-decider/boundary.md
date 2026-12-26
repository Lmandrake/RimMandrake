# One decider, step 1: the ticket lanes launch what the router chose

Design: `step1_lanes_launch_the_plan.md` beside this page.

Code: `src/RimMandrake/rimflow/list_dispatch.py`
(`router_binds_on`, `router_routes`, `router_reading`, `ready_bundles`, `router_check`, `lane_hold`,
`gemini_slots_full`, `router_sends`, `launch_bundle_row`, and the check in `_decide`),
`src/RimMandrake/rimflow/codex_lane.py` (`dispatch_owned`, `queue_routed`, the bound skip in `plan` and `offer_gemini`,
`gemini_holds_doc`), `src/RimMandrake/rimflow/gemini_worker.py` (`door_gemini_reading`),
`src/RimMandrake/rimflow/control_settings.py` (the setting `router.binds`, step `router-binds`).
Tests: `src/RimMandrake/rimflow/selftest_router_binds.py`.

## Accepts

- The setting `router.binds` (bool) in the control store, read with `./pipe settings`. The setting ships off. On:
  `./pipe set router.binds true --why "..."`. Off: `./pipe set router.binds false --why "..."`. The store gets its row
  with `python3 src/RimMandrake/rimflow/control_settings.py migrate router-binds`.
- When the setting is on, one plan per full applied or dry lane tick: `work_router.py plan --bundles -` (`--admit` on
  applied ticks only, where `work_router.py` also admits waiting starts and runs `lift_left_orders` to lift stale
  non-user provider preferences) in its own process, before any lane decides; when `ready_bundles` is empty and
  `router.waiting_starts` is off with no frozen unit (`router_child_idle`), no child process runs. On a run-now
  (`--only`) tick, `list_dispatch._tick` skips `ready_bundles` and `work_router.py plan`, and `router_reading` returns
  no routes so the lane uses its own rule. A row names its item, its provider (`Claude`, `Gemini`, `Codex`, or none
  for a wait), its machine, its model and effort (since step 2, `effort.py`), and the router's reason.

## Where the lane asks the plan

`list_dispatch.tick` groups ready routable tickets into work bundles first (`ready_bundles`), leaving out `lane_hold`
and `codex_held` members and keeping kind bundles and climb-tracked tickets (`climb` or `routes_tried`) solo.
`ready_bundles` folds eligible `facts["join"]` joiners into the system bundle (or the unordered subgroup when split)
and splits a system on different effective provider orders or shipped `default_reservations()` via
`work_router._effective_order` (with `reservations=None`; `_member_offer` does not populate `codex_only`).
`list_dispatch.tick` passes those current-tick bundles to `work_router.py plan --bundles -` once per tick. Inside
`work_router.plan`, `work_router._bundle_specs_to_offers` merges `offer_rows` (including `codex_only`) and re-splits
with active `router.reservations` from the control store so each compatible bundle is evaluated once. In `_decide`,
every member of a bundle takes that bundle's one route: Claude routes flow through the Claude room gates and
`work_bundle.group` (except that a `codex_lane.picture_product` ticket is refused as `router_waits`, and a Claude
reserve job via `reserve_work.is_reserve` pins `workshop_host` to the plan row's machine instead of general host-first
placement), Gemini/Codex routes start once via `router_sends` with a bundle brief (ordered by
`codex_lane.placement_rank` so builds and fixes run before review reads, enforcing `gemini_slots_full` per tick and
turning overflow or `owned_paths` errors into `router_waits`, `would_route` on dry ticks, or `router_queued` when
`dispatch_queued` leaves pickup for a later tick), and waits stay
`router_waits`. The Codex and Gemini lane (`codex_lane.plan`, `offer_gemini`) makes no new pick of its own while the
plan binds; the lane's records of sent, built and queued jobs go on as before.

## Failures outside step 1

- Several lane kinds bypass `router_check` and stay out of `ready_bundles` on a bound tick: judges, live game checks,
  check repairs, close fixes, take runs, open direct lines (`direct == "open"`), chain take runs, bundle recoveries,
  lane-cause runs, members joining a live work bundle (`bundles_live`), and onboarding; run-now (`--only`) skips the
  router plan completely in `_tick` and `router_reading`. Standalone
  `work_router.py plan` without `--bundles` still offers ready-staged rows from `reading.json` via `offer_rows`. Step 3
  (`step3_every_start_asks_the_router.md`) moved mod stage runs, `judge_beside.py`, `fresh_reader.py`, `fast_add.py`
  and `detached_helper.py launch` onto `work_router.route_start`. The eight special `list_dispatch._decide` kinds
  (`list.judge`, `list.live_check`, `list.repair_check`, `list.close_fix`, `list.take`, `list.chain_take`,
  `list.lane_cause`, `list.bundle_recovery`) route via `router.launch_providers`
  (`launch_providers.read_launch_providers` in `list_dispatch._tick`), else keep the lane's Claude rule. For
  `list.live_check`, `_decide` also falls back to `cfg["in_game_provider"]` when supplied in `cfg`;
  `list_dispatch._tick` does not read `mod_pipeline.in_game_provider` from the control store. Open direct lines
  (`direct == "open"`) stay on the lane's Claude rule. On a bound tick, `onboard_step` attaches eligible old tickets
  only to homes that already have a Claude lead and starts no standalone onboarding bundle.
- Standalone `work_router.py plan` (without `--bundles`) reads the lane's reading of the tick before; on a bound lane
  tick, `list_dispatch.tick` passes current-tick `ready_bundles` via `--bundles -`, so newly ready bundleable tickets
  get their plan row on the same tick, while any ready ticket absent from `routes` still waits as `router_waits`.
- A ticket sent on a Gemini or Codex route is a queued whole job until a machine picks it up; the plan does not
  route it again. `work_router.py withdraw <ITEM>` takes a queued job back.
- Step 2 (`design/specs/2026-12-01-work-router/boundary.md`, `effort.py`) moved model and effort selection to the
  router: `router_check`, `router_sends`, and `list_dispatch._decide` validate the plan row's `model` and `effort` via
  `_validate_plan_model` (`effort.resolve_model`, or usable `agy` `claude-*` models on Gemini via `gemini_lane`,
  refusing unknown names as `router_waits`). `list_dispatch._decide` starts a single-ticket or single-member local
  Claude route with the plan row's validated `model` and `effort`. A pending Claude climb (`climb_state`) takes
  precedence; `shape` (Work intake), `look` (second look), and Claude-routed kind bundles (`launch_kinds`) keep
  `_role_model("builder")`; and `launch_bundle_row` overrides `row["model"]` to `_role_model("builder")` for
  multi-member Claude work bundles and remote-host Claude bundles (where `work_bundle.launch_remote` runs the host's
  own bundle command without forwarding `row["model"]` or `row["effort"]`). When a plan row omits `model` or
  `router.binds` is off, `_decide` uses `_role_model("builder")` for `after_gemini` and
  `new_machinery_review.is_review`, and `pick_model` for ordinary checks (applying `role_models.effort_override` when
  neither climb nor plan supplies `effort`).
- The lane's switch `ticket_lane.claude_for_mod_builds_only` holds no plan-routed ticket (`row["router"]`), no run-now
  (`--only`), no special kind routed off Claude via `router.launch_providers` or `cfg["in_game_provider"]`, and no
  pending Claude climb. The switch also leaves alone live-game runs and tickets kept by `codex_lane.claude_keeps`
  (advancing-mod `BLOCKS`, ops alarms, broken live promises, explicit provider orders, `after_gemini`, non-offline
  `needs`, or graphics). The switch `ticket_lane.claude_for_mod_builds_only` still holds onboarding (`-onboard` reads
  `gemini_waits`) and any other unrouted Claude start.
- The Work Desktop worker learns the setting only through the door (`work_desktop_door.sh gemini-holds`); a door that
  cannot be read keeps the worker's own pick.

## PROMISES

- **a_ticket_the_plan_gives_to_gemini_starts_by_the_whole_job_send_and_no_claude_launch.** With the setting on, a
  ticket that the plan gives to Gemini is queued and picked up as a whole job (`codex_lane.queue_routed`, then
  `dispatch_queued` in the same tick, as `work_router.py send` does) on the plan's machine (`router_sent`, or
  `router_queued` when pickup waits for a later tick), and no Claude run starts.
  Within one applied tick, `router_sends` orders sends by `codex_lane.placement_rank` (builds and fixes before review
  reads) and enforces `gemini_slots_full` (`ticket_lane.gemini_max_live` on Archmagi, `ticket_lane.gemini_guardian_max_live` on Guardian,
  `ticket_lane.gemini_desktop_max_live` on Work Desktop); overflow rows or `owned_paths` read failures (with their
  `bundled` members via `bundle_wait_rows`) become `router_waits`.
- **a_ticket_the_plan_gives_to_codex_starts_by_the_whole_job_send.** The same for a Codex route; a ticket whose plan
  row gives Codex, or that carries a user Codex order (`provider_user` via `--owner-said` or `--by-card`) or a Codex
  reservation (the cases `order-*` of `router_sim_cases.json` when Codex has room or the order stays pinned), never
  starts on Claude. Under `design/RimMandrake/standing_rulings.md` §Codex leave line (2026-12-20 Temporary Stop
  `pipe off all --provider codex --except-kind art`), when `work_router.codex_stop_for` holds Codex for art generation
  only, `work_router._route_offer_core` clears `provider_order == "codex"`, `codex_only`, and Codex `keep_model` on
  non-art offers (`offer_kind` outside `except_kind`) and routes them to Gemini or Claude, while
  `codex_lane.dispatch_queued` refuses non-art Codex pickup via `codex_lane.read_item_advice` (`STOP`). Under
  `design/RimMandrake/standing_rulings.md` §Any provider can do any pipeline job (2026-12-13), `work_router.stale_order`
  leaves a non-user Codex preference (`provider_user` false, with no reservation, lane hold, climb, or stated model).
  Leaving applies when Codex has a measured meter at or under its line and resets over 24 hours away. On an applied
  tick, `work_router.py plan --admit` calls `lift_left_orders` to lift the ledger mark. On a Claude route,
  `list_dispatch._decide` defensively parks any unlifted non-Claude `provider` as `ordered` until the next tick reads
  the lifted mark, and refuses any `codex_lane.picture_product` ticket as `router_waits`.
- **a_stage_three_build_is_never_started_by_the_lane.** Every Stage 3 build (`RIMMANDRAKE_AUTOBUILD_*`), ordered to a
  provider or unordered, keeps its `ordered` park with `codex_lane.STAGE3_WHY`, bound or not: the mod pipeline sends it
  past the mod's gates, and the lane starts no run on it. (`codex_lane.dispatch_owned` applies the same `ordered` park
  with `codex_lane.DISPATCH_FILED_WHY` to every other item filed by the Maturation Pipeline's Dispatch step,
  `caused_by == codex_lane.DISPATCH_ITEM`.)
- **a_ticket_with_no_route_waits_with_the_routers_reason.** A plan row with no route starts nothing; the ticket's row
  reads `router_waits` with the router's reason, and stays a ready row, so the next plan offers it again.
- **a_ticket_the_plan_has_not_seen_waits_for_the_next_plan.** A ready ticket with no plan row waits for the next plan;
  no lane takes it by its own rule.
- **a_ticket_the_plan_gives_to_claude_is_not_taken_by_the_gemini_or_codex_lane.** A Claude route starts by the lane's
  present launch with the plan row's validated model and effort for a single-ticket or single-member local launch (or
  the lane's own model rule — `pick_model`, or `_role_model("builder")` for `shape`, `look`, kind bundles in
  `launch_kinds`, multi-member or remote-host bundles in `launch_bundle_row`, `after_gemini`, or
  `new_machinery_review.is_review` — when the plan row omits `model` or is overridden by climb or bundle launch); the
  Codex and Gemini lane does not take the ticket.
- **the_work_desktop_worker_takes_no_ticket_the_plan_did_not_give_it.** The door tells the worker that the plan binds;
  then the worker's pass takes no ticket by its own pick, marked (ordered to Gemini) or unmarked. Its whole jobs (the
  plan's sends) go on. With the setting off or the door unreadable, it takes both kinds as today.
- **a_gemini_order_with_a_check_gets_a_route.** A ticket ordered to Gemini with a check gets a route like any other:
  the machines in `work_router.machines_of` order — Archmagi while Archmagi has Gemini room, then Guardian (stored key
  `SteveDesktop`) under its Gemini room and `ticket_lane.gemini_guardian_max_live` slot limit
  (`codex_lane.gemini_guardian_held`), then the Work Desktop under its load line and slots. No row waits on "the Work
  Desktop worker's own pick", a pick that the setting turns off (three tickets so on 2026-12-07). A non-user Gemini
  preference (`provider_user` false, with no reservation, lane hold, climb, or stated model) follows the 2026-12-13
  ruling (`work_router.stale_order` and `lift_left_orders` on `--admit`) when Gemini's measured meter is at or under its
  line with reset more than 24 hours away. The bound lane sends a Gemini route as a whole job.
- **a_ticket_the_lane_holds_is_a_plan_wait_with_the_lanes_reason.** The plan and the lane read the lanes' own holds
  that come before the plan from one function, `list_dispatch.lane_hold`: a Stage 3 build or other Dispatch-filed item
  (`codex_lane.dispatch_owned`), its filer's own act (`list_shape.filer_owns`: kind owed, a direct line held, the user's
  own job via `list_shape.his_own_job` for `OWNER` with `needs` `owner`, a window claim) and an open Work Desktop take
  (`codex_lane.desktop_takes`). In standalone `work_router.py plan` (without
  `--bundles`), an offered Stage 3 build, Dispatch-filed item, or open Work Desktop take gets a plan row with no route
  carrying `lane_hold`'s text, while `list_home.offer` parks filer-owned acts (and mod-home items) before the plan. On
  a bound lane tick (`work_router.py plan --bundles -`), `ready_bundles` leaves `lane_hold` tickets out of the bundles
  list in `held_map`, and `_decide` emits the bound lane's row carrying `lane_hold`'s text directly. A Work Desktop
  take that cannot be read is no take, in the plan as in the lane.
- **the_setting_off_keeps_todays_routes_and_reads_no_plan.** With the setting off or unreadable, the plan is not read
  and every lane does what it does today. The present lane selftests stay green.
- **the_setting_ships_off.** The declaration and its first row ship `false`.
- **an_unreadable_plan_falls_back_to_the_lanes_own_rule_with_one_note.** A plan that cannot be read (an error, a
  timeout of `ROUTER_PLAN_HANG_S`, a malformed plan or row) stops no ticket start: the lane uses its own rule for that
  pass. The lane's reading carries the fault on each tick, and the journal gets one note for each new fault.
- **a_work_bundle_is_asked_once_not_member_by_member.** Ready tickets of one system without conflicting effective
  provider orders or reservations (`ready_bundles` splits via `work_router._effective_order` with shipped
  `default_reservations()` and folds eligible `facts["join"]` joiners into the bundle or unordered subgroup;
  `work_router._bundle_specs_to_offers` merges `codex_only` from `offer_rows` and re-splits with active
  `router.reservations`) or climb-solo state (`climb` / `routes_tried`) form one work bundle and ask the router once.
  All bundle members share one route and keep the bundle's size; kind bundles and climb-tracked tickets remain member
  by member.
- **a_reserve_job_starts_only_on_the_machine_of_its_expiring_account.** When the plan gives a Claude route to a reserve
  job (`reserve_work.is_reserve`), `list_dispatch._decide` pins `workshop_host` to the plan row's machine (`pool_host`,
  where the expiring account is live: `Archmagi` sets `needs` to Archmagi, and a remote host narrows `cfg["hosts"]` to
  that single host) instead of general host-first placement, and emits `router_waits` when that machine cannot take the
  job; ordinary non-reserve tickets keep host-first placement.

## How we know it works, or is in the way

`work_router.py agreement` reads the plan log against the day's launches. `idle_assets_check.py` forwards
`list_dispatch.idle_room` for the four Claude room gates (`IDLE_GATES`: `slots_full`, `bundle_hold`, `machine_load`,
`pool_full`) beside a free Claude lane slot when Claude's `account_gate` is open; neither `list_dispatch.idle_room` nor
`idle_assets_check.py` inspects `router_waits` or non-Claude accounts. The lane's reading carries `router` (`at`,
`binds`, `why`, plus `rows` when a bound plan succeeded or `fault` when reading the plan failed) on every tick.
