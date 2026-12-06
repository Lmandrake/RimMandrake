# WB-cause-RIMMANDRAKE-TRIAGE-WRECKEDMACHINES-BUILDER-RESOLVED-RUN-TWO-20261206-042705

State: done offline (2026-12-05 PST). Evidence logs: `D:\ClaudeWork\rimmandrake\bundles\wm_rule_rows\`.

Two members, one mod (Wrecked Machines 0.1.0), each class REAL (`mod_built.py check WreckedMachines` FAULT on its rows,
rc 1, at 3fa93125ff).

## Group 1: the four rule rows (landed by the other run)

RIMMANDRAKE_BUILD_WRECKEDMACHINES_RULE_ROWS_LIFT_AND_OLD_SAVE. A relaunch of this bundle (unit
rm-detached-bench-rimmandrake-build-wreckedmachines-rule-r-1796532349, started while this run lived) built and landed the
same four rows first, in 4208df9808. This run built them too, test first, and found the duplicate at its publish. This run
dropped its own build and did not land it; 4208df9808 stands. One finding of this run's build is filed as a polish line on
`RM_Lift.cs`, with a `risk:` part: caravan and pod pickers choose through `p.CanReserve`, and the landed hold does not answer
that check. Lesson filed.

## Group 2: the component picture (landed by this run)

RIMMANDRAKE_INSTALL_WRECKEDMACHINES_COMPONENT_PICTURE_JOB_DONE. The artpipe picture (sha 20631d54, fetched from Archmagi's
art store) was judged KEEP by a fresh rm-judge (`evidence/art/AncientComponent.json`) and installed by `art install`. The def
texPath is WreckedMachines/Items/AncientComponent (Graphic_Single, tint gone). A census reader that did not install it read
rows plan_component_picture and inv_ancient_component. `DESIGN.md` "Not built yet" no longer lists the four rows or the
picture.

## Live

No live pass in this bundle. The mod's live pass waits for the version's blind round (`report_cards.py live-gate
WreckedMachines`). The picture has not been seen in the game.
