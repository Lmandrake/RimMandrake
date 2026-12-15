A cell-rect capture at a fixed camera root fits on one game and is refused on another: rimworld/screenshot_cell_rect asked for root 1.8 on a 3x5 rect failed on ArchSmall with requiredRootSize 2.5 (the window shape differs from ArchBig). Take the root from the refusal's requiredRootSize and capture once more, never a fixed root per rect.

walk_stage.shoot_rect now retakes a refused shot at requiredRootSize*1.02 and puts the zoom back. A station's rect in walk_stage.json is the recipe's source rect; the rect on the map is the planned rect from walk_order.plan.
item: RIMMANDRAKE_GIMME_SOME_SLACK_WALK_FAULTS_OF_2026_12_14
home: skills/rimworld-live-review/SKILL.md
