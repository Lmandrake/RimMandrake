# BOUNDARY: every staged walk and test scene is provisioned by its tool, Design Version 0.1.0

Line: `RIMMANDRAKE_STAGE_EVERY_WALK_SAVE_AND_TEST_SCENE_WITH_AMPLE`, written 2026-12-20.

The owner, 2026-12-20 7:37 PM PST (S20261221T033737Z-981c): "For review walks, it is obvious that you would provide
them with all the food and water they could possibly need unless you are testing hunger and thirst, right? That's just
obvious... same for mode testing scenarios."

The danger: a walk or a test scene whose crew has nothing to eat or drink. WreckedMachines review 005 (finding WM5-1):
FlowWorks gives every pawn `RM_Thirst` ("empty in about a day and a quarter"), the walk's kit held no drink, by the next
morning every Jawa read thirst 0 with `RM_Dehydration` rising, and one was in `Wander_Psychotic` on the owner's showcase.
When provisioning is a step each run must remember, a run forgets it. So it is a property of the staging tools.

Code: `src/RimMandrake/Utils/provision.py` (all of it); in `src/RimMandrake/Utils/scene.py` the `provision` phase of
`scene.open` (`_provision_off`, `Session._provision`, `needs["provision"]`); in `src/RimMandrake/Utils/walk_stage.py`
the `provision` step of `_stage` and the job's `provision` field. HanSolo's walk hold (`~/hansolo/harness/walk.py`
`provision`, repo `Lmandrake/HanSolo`) runs `provision.py apply` from the run's tools snapshot.
Tests: `src/RimMandrake/Utils/selftest_provision.py` (each promise below by name); `~/hansolo/harness/selftest_walk.py`
(`test_holder_provisions_the_crew_after_the_load`, `test_a_plan_that_shows_thirst_keeps_the_crew_bare`,
`test_a_snapshot_without_provision_says_so`, `test_a_provision_value_other_than_off_with_a_why_is_a_plan_fault`).

Offline simulation: yes, an in-memory game that answers the bridge tools provision.py calls. The live reading below
shows the real game.

## Promises

- **Provisioned by default.** `scene.open` (phase `provision`, between `calm` and `arm`), `walk_stage.py` (step
  `provision`, after `hostiles`) and HanSolo's walk hold (after its load and calm) top the current map up to 7 days of
  packaged survival meals (2 a colonist a day) and, when a colonist has `RM_Thirst`, fresh-water bottles (5 a colonist a
  day, the heat-worst rate), and set each colonist's Food, `RM_Thirst`, Rest and Joy full. Tests:
  `red_a_bare_staged_map_reads_short`, `green_after_provide_the_map_reads_provisioned`,
  `green_holds_seven_days_of_meals_and_water`, `green_every_need_full`, `scene_open_provisions_when_needs_say_nothing`,
  `walk_stage_provisions_its_crew`.
- **Idempotent.** A map that already holds the stock gets nothing more. Test: `a_second_provide_spawns_nothing`.
- **Placed where a pawn can take it.** One stack per free cell, nearest the colonists' middle: no water, marsh, lava or
  chasm terrain, no building on the cell or beside it, no item or plant on the cell, each stack within its stack limit.
  Tests: `one_stack_per_cell`, `no_stack_on_water`, `no_stack_in_or_beside_a_building`, `no_stack_on_a_plant`,
  `stacks_within_the_stack_limit`, `stacks_lie_near_the_crew`.
- **The opt-out is stated.** A scene or walk that tests hunger, thirst or scarcity says `off: <why>`
  (`needs["provision"]`, walk_stage.json `"provision"`, walk_plan.json `"provision"`); nothing is touched and the why is
  kept. An off with no reason is refused. Tests: `opt_out_reads_off_with_its_why`, `opt_out_touches_nothing`,
  `opt_out_map_still_reads_short`, `an_opt_out_with_no_reason_is_refused`, `scene_refuses_provision_*`,
  `walk_stage_honours_the_opt_out`.
- **Four answers.** PROVISIONED, SHORT, OFF, NO_COLONISTS, and COULD_NOT_LOOK when a read failed (never read as
  provisioned); a colonist with thirst and no loaded water def is COULD_NOT_LOOK by name. Tests:
  `an_unread_pawn_list_is_could_not_look`, `thirst_without_the_water_def_is_could_not_look`, `no_colonists_is_its_own_answer`.
- **A short walk is not ready.** walk_stage.py ends NOT READY at `provision` on SHORT or COULD_NOT_LOOK. Test:
  `walk_stage_refuses_a_short_crew`. In `scene.open` a short or unread provisioning is a `could_not_look` line and the
  scene goes on (its own checks still run).

## Not promised

- The scene's own needs (mood, comfort, beauty) are not touched; health (an existing `RM_Dehydration`, malnutrition) is
  not healed.
- A building's list_things row gives its centre only: a building larger than 3x3 can still cover a chosen cell. No
  stockpile zone is made; pawns take unzoned food and drink.
- The stock is not taken away at a scene's close.

## Live reading (2026-12-20, Steve2, FlowWorks small list, fresh quicktest map)

- `scene.open` phase provision: "PROVISIONED for 3 colonist(s) (thirst): MealSurvivalPack 57/42, RM_Bottle_FreshWater
  105/105 | spawned RM_Bottle_FreshWater x105; needs Food/RM_Thirst/Rest/Joy read back full". A second provide spawned
  nothing.
- One colonist set to thirst 0.15 read 0.584 after 5,000 ticks at Superfast, and 7 bottles had left the map; one set to
  Food 0.15 read 0.345.
- HanSolo `walk.provision` on the same map: "spawned RM_Bottle_FreshWater x7" (the top-up), and the opt-out returned
  "provision OFF: proof of the opt-out".
