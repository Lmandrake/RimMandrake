# Waiting starts ranked by what each holds up

Design: `design.md` in this folder. Item: `RIMMANDRAKE_RANK_WAITING_STARTS_BY_WHAT_EACH_HOLDS_UP`.
Code: `src/RimMandrake/rimflow/work_router.py`, `src/RimMandrake/rimflow/waiting_starts.py`,
`src/RimMandrake/rimflow/control_settings.py`, `src/RimMandrake/Utils/maturation_now.py`,
`src/RimMandrake/rimflow/list_dispatch.py`, `src/RimMandrake/rimflow/outside_reviewer_keeper.py`,
`src/RimMandrake/rimflow/role_launch.py`, `src/RimMandrake/rimflow/coverage_judge.py`,
`src/RimMandrake/rimflow/route_journal.py`, `src/RimMandrake/rimflow/codex_lane.py`,
`src/RimMandrake/rimflow/run_void.py`, `src/RimMandrake/rimflow/waiting_replay.py`.
Tests: `src/RimMandrake/rimflow/selftest_waiting_starts.py`.

## PROMISES

- **unread_freeze_state_names_system_failure.** An unread freeze record names the read failure as a system failure;
  the missing attribution never charges a review trial as though the store proved no freeze occurred.
- **current_synchronous_offer_survives_ledger_prune.** A current start request receives a route or an explicit wait
  even when its generated ID is absent from the open ledger. Stale waits for closed tickets are still removed.
  Evidence: `fresh_reader.py read` crashed in `work_router.route_start` when admission removed the fresh read's
  generated ticket ID before returning its row.
- **facts_decide_class.** Dependency facts decide the class. A live holder or game is A. An open readiness-path fault is B.
  A mod stage is C. A design alone is D. A proved independent review or polish is E. The test `facts_decide_class` covers each class.
- **unread_is_c.** An unread dependency is C with the missing fact named, never E. Test `unread_is_c`.
- **fresh_read_inherits_fix.** A close-gating fresh read inherits its fix's dependency facts and kind, including
  A/B; an ordinary unread-code review stays E. Test `fresh_read_inherits_fix`.
- **one_order_all_lanes.** The router orders emergency repairs, then live judging, repair and retest, then other work.
  For starts with the same priority, class, judge/repair/build/design/review, stages left to the user's walk, then
  first wait decide. Retry does not reset age; age does not raise class. Both the
  planner and the synchronous start door use this order. Test `one_order_all_lanes`.
- **lower_lines_are_stored.** A/B retain the machine line; C/D/E use control-store shares below that line.
  Unset shares refuse enablement, not guess values. Test `lower_lines_are_stored`.
- **all_existing_stops_bind.** The machine line, account/leave lines, disk floor, holds, pipe stops, pins and lane
  caps continue to refuse every class. Test `all_existing_stops_bind`.
- **freeze_only_e.** After an A/B load refusal exceeds the stored wait, freeze only proved E units on that machine
  through `systemctl --user freeze`; never freeze a builder, driver, judge, Designer or repair. Test `freeze_only_e`.
- **thaw_when_room_returns.** Thaw owned freezes only when no A/B waits there and load is below E's line. Record
  the unit operation and its outcome; failed operations are retried. Test `thaw_when_room_returns`.
- **freeze_end_is_system_failure.** A job lost during a freeze is recorded with that cause, gets a new attempt,
  and spends no trial or retry. Test `freeze_end_is_system_failure`.
- **oldest_design_and_review_shown.** MATURATION_NOW shows oldest D and E with age and exact wait reason,
  including an unread queue. No age promotion or reserved capacity. Test `oldest_design_and_review_shown`.
- **switch_off_is_unchanged.** One store switch ships false; off does not rank, lower a start line or freeze.
  Read-only snapshot/plan/page never perform systemd operations. Test `switch_off_is_unchanged`.
- **mod_stage_with_live_run_holds_no_slot.** A mod-stage waiter that no caller asks for in this reading, and whose mod
  already has a live builder run, is dropped before the order is planned; it reserves no machine. Evidence: the
  waiter `mod:Pyrelands:0.1.0` (class A, its own reason "the host has a free Claude slot") waited 6.5 hours for a
  launch that was no longer owed and refused every lower class on Archmagi. Test `mod_stage_with_live_run_holds_no_slot`.
- **blind_look_waiter_nobody_asks_holds_no_slot.** A blind-round look waiter (judge, stage `blind_challenge`, with a
  mod) is re-asked every tick like a mod-stage waiter, so it follows the same rule: routable and not asked in this
  reading, it reserves the one reading that sees room and is then dropped; a waiter of another judge kind stays.
  Evidence: `judge:Ignition:blind_round` read "has a free Claude slot" for 40 minutes while every class C launch
  queued behind it (2026-12-10). Test `blind_look_waiter_nobody_asks_holds_no_slot`.
- **mod_stage_waiter_carries_current_version.** A request for the same mod and stage under another version replaces the
  old version's waiter. Test `mod_stage_waiter_carries_current_version`.
- **true_waiter_still_reserves_room.** The start-order rule above (a higher class starts before a lower class when both
  truly wait) is unchanged. A waiter of another kind, or a mod-stage waiter behind another start, stays and reserves.
  A mod-stage waiter that nobody asks for reserves the one reading that sees room, then is dropped: its next ask
  starts it. Test `true_waiter_still_reserves_room`.
- **dec10_judge_precedes_later_reviews.** Replay the recorded requests and loads from 2026-12-09 16:20 PST
  through 2026-12-10 10:00 PST; the GimmeSomeSlack judge refused from 06:38 starts before every review requested
  after that refusal. Report each start, judge wait and postponed reviews. Test `dec10_judge_precedes_later_reviews`.

## Offline simulation: yes

The replay calls the router ordering and admission functions against recorded facts with a fake clock and effects.
The replay uses no live workers, game, ledger writes, control changes or load bypass. Missing readings stay explicit;
recorded loads are exogenous readings, not an estimate of the load that counterfactual work would produce.
The replay report names its sources, gaps, candidate shares and freeze waits, and their observed effects.

## Live evidence and scope

Before enablement, record freeze/thaw of one existing Gemini review and one existing Codex review. If no suitable
job is live, record UNRUN and the commands. Do not launch jobs for this experiment or stop runs.
Shares and freeze wait remain unset until the Conductor sets them with `./pipe` after reading replay evidence.
The run instruction overrides design.md's switch-on paragraph: ship the rule OFF. The earlier router boundary's
independent shadow recommendations remain the off behaviour; enabled starts share one ordering across lanes.
