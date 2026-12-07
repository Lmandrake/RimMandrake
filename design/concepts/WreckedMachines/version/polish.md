# Wrecked Machines polish list

Wording notes from the Cold Reader exam of 2026-11-27 (run rm-role-designer-1795777120). No Reader gave a wrong verdict
on any of them. Each line names `design/concepts/WreckedMachines/tree.json`, which that run did not change. The next run
that changes the tree takes the lines, and then takes the exam again by `exam_retake.py plan`.

- `design/concepts/WreckedMachines/tree.json` (bar `only_by_repair`, `range.varies`): the words "(17 when Vanilla Cooking Expanded is not loaded; the fish farm's def loads with Odyssey)" do not say which machine Vanilla Cooking Expanded brings. Both Readers and the control Reader stopped at them. Name the cannery there.
- `design/concepts/WreckedMachines/tree.json` (rule `R_kludged_move`): "As built:" can be read as the mod on disk today and not as the design. Three Readers stopped at it. Say that the smelter's onboarding table of 0.1.0 holds these values.
- `design/concepts/WreckedMachines/tree.json` (bar `only_by_repair`, `meant.figurative` "nothing in the world"): the list names map loot, a quest reward and a trader's stock. It does not speak of a scenario's starting items, or of a trader that sells a Wrecked machine. The Examiner and the Challenger each named one of the two. One sentence settles both.
- `design/concepts/WreckedMachines/tree.json` (bar `switch_gives_machine_back`): with a machine's line off, wrecks and repaired levels of that machine "stay as they are". The bar does not say whether such a wreck can still be studied and repaired. The Challenger named it.
- `design/concepts/WreckedMachines/tree.json` (bar `no_setting_named`, `range`, and rule `R_riders`): the bar reads the text of the distillation machine's patch, and the rule says that no bar judges what the distillation machine does. Say in the rule that its text is still read by `no_setting_named`. The Examiner named it.

A note of the stage-5 coverage judge rm-coverage-judge-1795778084 (2026-11-27), which it rated polish and did not repair.
Run rm-role-designer-1795780944 did not change `scenes.json`. The next run that changes `scenes.json` takes the line.

- `design/concepts/WreckedMachines/scenes.json` (scene `sc_levels_under_settings`): the range of bar `switch_gives_machine_back` names "the costs" at their lowest and highest values, and no scene moves a cost setting. Add an arm that sets each cost setting (repair cost, study length) to its lowest and its highest value, reads the applied repair cost or study length, and puts it back. risk: a cost slider that changes nothing passes every scene.

Notes of the art judges of 2026-11-27 on the last five machines (run on
RIMMANDRAKE_AUTOBUILD_WRECKEDMACHINES_SEVEN_BARS_LEFT_RUN_TWO). Each judge kept every picture and wrote these as proposals
that refuse nothing. Each needs a new drawing and a new judgement, so each stays here with its risk.

- `src/RimMandrake/WreckedMachines/Textures/WreckedMachines/Mobile/PsychicEmanator/Wrecked/PsychicEmanator.png`: its colour is close to tan ground. risk: at his walk on sand the wrecked emanator reads slowly when zoomed out; slightly darker plates would fix it.
- `src/RimMandrake/WreckedMachines/Textures/WreckedMachines/Factories/Autofarmer/Wrecked/`: low contrast at 18 px per cell. risk: zoomed far out, the wrecked autofarmer's parts merge into one brown shape.
- `src/RimMandrake/WreckedMachines/Textures/WreckedMachines/Factories/Autofarmer/Kludged/Autofarmer_east.png`: four strapped-on boxes where the other facings have one. risk: a player who turns the machine sees the bodge change between facings.
- `src/RimMandrake/WreckedMachines/Textures/WreckedMachines/Factories/AutomatedFishfarm/Kludged/`: the chute's arrow mark is white on east and yellow on west. risk: the same change between facings.
- `src/RimMandrake/WreckedMachines/Source/judge_packet.py`: the packet makes true-scale strips for the south and east facings only, so a machine with north and east files (the power cell) gets one strip, and the sibling sheet has no donor column. The run did not change this file.

A note of the live sitting of 2026-11-27 (run on RIMMANDRAKE_AUTOBUILD_WRECKEDMACHINES_SEVEN_BARS_LEFT_RUN_TWO). The run did
not change this file.

- `src/RimMandrake/WreckedMachines/Source/WreckedMachinesMod.cs` (the two ratio sliders): Kludged goes up to 0.6 and Refurbished down to 0.3, and the kernel orders the two without keeping them apart. risk: a player who sets Kludged high and Refurbished low gets a Kludged machine as fast as a Refurbished one, and the levels no longer differ in speed.
- `src/RimMandrake/WreckedMachines/Source/RM_Lift.cs` (the lift hold at Pawn_CarryTracker.TryStartCarry): caravan packing and transport-pod loading choose a thing only through p.CanReserve(x), which the hold does not answer, so they can choose a narrowed wreck again after each refused carry. risk: with a def's lift data narrowed by a layer above, an excluded pawn that packs a caravan or loads a pod with that wreck starts and ends the same job again and again (the game's job-loop error), and the wreck is never packed by that pawn. A postfix on ReservationUtility.CanReserve for the carried form makes the picker pass to the next thing. No shipped def narrows the lift, so ordinary play does not reach it.

A note of the census read of 41e410d334 (run on RIMMANDRAKE_AUTOBUILD_WRECKEDMACHINES_ONE_BARS_LEFT). The run did not change
these files.

- `src/RimMandrake/WreckedMachines/Source/RM_ProcessLists.cs` (`Patch_AutofarmerSpeed.ScaleStep` and `SpeedFactor`): since 41e410d334 the autofarmer records no applied step, and `SpeedFactor` answers the level's ratio for a machine it has not seen. risk: the proof's `Speed` row for an autofarmer in sc_every_machine_onboarded reads its expected ratio whatever the head did, so that row cannot fail. The transpiler throws at patch time when the donor's Tick changes shape, so a missed patch still shows as a load error; a record of (step, scaled) in ScaleStep and an autofarmer that answers 1 until its head has moved would make the row a real read.
- `src/RimMandrake/WreckedMachines/Defs/MachineLines/` (bar `inv_more_factory_machines`, look LOOK-WreckedMachines-blind_round-1-89b6db @ 47178a05cdce): The inventory text says 'Only the smelter is treated today', but T_ONBOARDED_SET reads '20 lines for 20 machines', so the bar text should be updated to match the tree.
- `src/RimMandrake/WreckedMachines/Source/RM_MachineRepair.cs` (bar `inv_grade_changed_signal`, look LOOK-WreckedMachines-blind_round-1-89b6db @ 47178a05cdce): The inventory text says 'Not built', but RM_MachineRepair.cs:209 sends the RM_WM_LevelChanged signal and T_REPAIR_STATE_WALK walks it, so the bar text is stale.
- `src/RimMandrake/WreckedMachines/Defs/ThingDefs_Buildings/Buildings_WreckedMachines_AutomatedSmelter.xml` (bar `inv_smelter_line`, look LOOK-WreckedMachines-blind_round-1-89b6db @ 47178a05cdce): The inventory text says the wreck is built from the Architect menu for 30 steel and (in inv_wreck_found_in_world) cannot be picked up, but the smelter wreck now has no designationCategory and has minifiedDef MinifiedThing, so both inventory texts are stale.
- `src/RimMandrake/WreckedMachines/Patches/WreckedMachines_DistillationModule.xml` (bar `inv_distillation_module`, look LOOK-WreckedMachines-blind_round-1-89b6db @ 47178a05cdce): The inventory text says the text names 'the ship's' and a Repaired grade, but the player text now reads 'refurbished distillation module'; the defName RM_WM_Distillation_Repaired and the file's header comment still say Repaired and ship.
- `src/RimMandrake/WreckedMachines/selftest_wm_onboarded_set.py` (look LOOK-WreckedMachines-blind_round-1-89b6db @ 47178a05cdce): T_ONBOARDED_SET and T_ONBOARDING_COMPLETE read the factory mod from the Steam workshop on /mnt/c, outside the room and outside their declared reads, so a room without that install would give COULD NOT LOOK.
