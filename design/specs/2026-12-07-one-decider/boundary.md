# One decider, step 1: the ticket lanes launch what the router chose

Design: `step1_lanes_launch_the_plan.md` beside this page.

Code: `src/RimMandrake/rimflow/list_dispatch.py`
(`router_binds_on`, `router_routes`, `router_reading`, `router_check`, `router_sends`, and the check in `_decide`),
`src/RimMandrake/rimflow/codex_lane.py` (`queue_routed`, the bound skip in `plan` and `offer_gemini`,
`gemini_holds_doc`), `src/RimMandrake/rimflow/gemini_worker.py` (`door_gemini_reading`),
`src/RimMandrake/rimflow/control_settings.py` (the setting `router.binds`, step `router-binds`).
Tests: `src/RimMandrake/rimflow/selftest_router_binds.py`.

## Accepts

- The setting `router.binds` (bool) in the control store, read with `./pipe settings`. It ships off. On:
  `./pipe set router.binds true --why "..."`. Off: `./pipe set router.binds false --why "..."`. The store gets its row
  with `python3 src/RimMandrake/rimflow/control_settings.py migrate router-binds`.
- When the setting is on, one plan per applied or dry lane tick: `work_router.py plan` in its own process, before any
  lane decides. A row names its item, its provider (`Claude`, `Gemini`, `Codex`, or none for a wait), its machine and
  the router's reason.

## Where the lane asks the plan

`list_dispatch.tick` groups ready routable tickets into work bundles first (`ready_bundles`), leaving out `lane_hold` members and splitting a system only when members carry different provider orders, then asks `work_router.py plan --bundles -` once per bundle. In `_decide`, every member of a bundle takes that bundle's one route: Claude routes flow through the Claude room gates and `work_bundle.group`, Gemini/Codex routes start once via `router_sends` with a bundle brief, and waits stay `router_waits`. Kind bundles stay member by member. The Codex and Gemini lane (`codex_lane.plan`, `offer_gemini`) makes no new pick of its own while the plan binds; its records of sent, built and queued jobs go on as before.

## Failures outside step 1

- Judges, live checks of a game, check repairs, close fixes, take and chain take runs, bundle recoveries, lane-cause
  runs, a run-now (`--only`), and old tickets by home (onboarding) keep the lane's own rule. The plan does not offer
  most of them. Step 3 brings them to the router.
- The plan reads the lane's reading of the tick before, so a ticket that becomes ready waits one tick for its row.
- A ticket sent on a Gemini or Codex route is a queued whole job until a machine picks it up; the plan does not
  route it again. `work_router.py withdraw <ITEM>` takes a queued job back.
- The model of a Gemini route is the lane's present Gemini default (`gemini_lane.DEFAULT_MODEL`); a Claude route
  keeps `pick_model`. Step 2 moves the model to the router.
- The lane's switch `ticket_lane.claude_for_mod_builds_only` holds no ticket that the plan routes: the plan chooses
  its provider. It still holds what the plan does not route in step 1 (the list above, onboarding included).
- The Work Desktop worker learns the setting only through the door (`work_desktop_door.sh gemini-holds`); a door that
  cannot be read keeps the worker's own pick.

## PROMISES

- **a_ticket_the_plan_gives_to_gemini_starts_by_the_whole_job_send_and_no_claude_launch.** With the setting on, a
  ticket that the plan gives to Gemini is queued and picked up as a whole job (`codex_lane.queue_routed`, then
  `dispatch_queued` in the same tick, as `work_router.py send` does) on the plan's machine, and no Claude run starts.
- **a_ticket_the_plan_gives_to_codex_starts_by_the_whole_job_send.** The same for a Codex route; a ticket ordered to
  Codex (the cases `order-*` of `router_sim_cases.json`) never starts on Claude.
- **a_stage_three_build_is_never_started_by_the_lane.** A Stage 3 build (`RIMMANDRAKE_AUTOBUILD_*`) ordered to a
  provider keeps its order park, bound or not: the mod pipeline sends it past the mod's gates, and the lane starts no
  run on it. Bound, its row reads the plan's wait text (`codex_lane.STAGE3_WHY`). (An unordered Stage 3 ticket is not seen live; bound, it takes the lane's Claude rule.)
- **a_ticket_with_no_route_waits_with_the_routers_reason.** A plan row with no route starts nothing; the ticket's row
  reads `router_waits` with the router's reason, and stays a ready row, so the next plan offers it again.
- **a_ticket_the_plan_has_not_seen_waits_for_the_next_plan.** A ready ticket with no plan row waits for the next plan;
  no lane takes it by its own rule.
- **a_ticket_the_plan_gives_to_claude_is_not_taken_by_the_gemini_or_codex_lane.** A Claude route starts by the lane's
  present launch with `pick_model`'s model; the Codex and Gemini lane does not take it.
- **the_work_desktop_worker_takes_no_ticket_the_plan_did_not_give_it.** The door tells the worker that the plan binds;
  then the worker's pass takes no ticket by its own pick, marked (ordered to Gemini) or unmarked. Its whole jobs (the
  plan's sends) go on. With the setting off or the door unreadable, it takes both kinds as today.
- **a_gemini_order_with_a_check_gets_a_route.** A ticket ordered to Gemini with a check gets a route like any other:
  the machines in their order, Gemini on Archmagi while it has room, then the Work Desktop under its load line and
  slots. No row waits on "the Work Desktop worker's own pick", a pick that the setting turns off (three tickets so on
  2026-12-07). The bound lane sends it as a whole job.
- **a_ticket_the_lane_holds_is_a_plan_wait_with_the_lanes_reason.** The plan reads the lanes' own holds that come
  before the plan from one function, `list_dispatch.lane_hold`: a Stage 3 build, its filer's own act
  (`list_shape.filer_owns`: kind owed, a direct line held, a window claim) and an open Work Desktop take
  (`codex_lane.desktop_takes`). Each is a plan row with no route whose reason is the lane's own text, and the bound
  lane's row for it carries that same text. A Work Desktop take that cannot be read is no take, in the plan as in the
  lane.
- **the_setting_off_keeps_todays_routes_and_reads_no_plan.** With the setting off or unreadable, the plan is not read
  and every lane does what it does today. The present lane selftests stay green.
- **the_setting_ships_off.** The declaration and its first row ship `false`.
- **an_unreadable_plan_falls_back_to_the_lanes_own_rule_with_one_note.** A plan that cannot be read (an error, a
  timeout of `ROUTER_PLAN_HANG_S`, a malformed plan or row) stops no ticket start: the lane uses its own rule for that
  pass. The lane's reading carries the fault on each tick, and the journal gets one note for each new fault.
- **a_work_bundle_is_asked_once_not_member_by_member.** Ready tickets of one system without conflicting provider orders
  form one work bundle first and ask the router once as a whole bundle (so all members share one route and keep the
  bundle's size); kind bundles remain member by member.

## How we know it works, or is in the way

`work_router.py agreement` reads the plan against the day's launches. `idle_assets_check.py` reads a ready ticket that
waits while an account could take it. The lane's reading carries `router` (`binds`, `why`, `rows`, `fault`) on every
tick.
