# Redraw the steel and heavy bridge tower pictures so an end reads as a pair of towers

His walk 2026-12-12 (ArchBig, station 61 "Steel, Industrial"), his words: "I don't even know what those pipes are that the
suspension bridge allegedly connects to. They lean "outwards" both north and south, and that's wrong. And the cables don't
even connect to them on the north side." His picture:
/mnt/d/ClaudeWork/rimmandrake/showings/walk_stage_FlowWorks_20261212_091424/his_look/st61_steel_industrial_two_railings_towers_lean_out.png

The geometry is not the fault (RM_DeckEndMath.Shape; SelfTest DeckEnds_anchor_table_sweep: 14 arts, 560 ends, 0 faults at
92b1912391; posts draw upright, head over foot, cables meet the head at height H). At the oblique view the two posts of an
east-west end stack into one tall column, the north post rises over open ground, and the backstays fan to the anchor
corners, so the end reads as two leaning pipes. A redraw gives each post picture a tower that reads at this view: a portal
or A-frame with a visible saddle where the main cable sits (the saddle stays 4-6% below the picture top, where the code
puts the cable).

Pictures (src/RimMandrake/FlowWorks/Textures/RimMandrake/FlowWorks/SuspensionBridge/...):
- Scrapper/RM_SuspensionDeck_Steel_Post.png
- Industrial/RM_SuspensionDeck_Steel_Post.png
- Modern/RM_SuspensionDeck_Steel_Post.png
- Futuristic/RM_SuspensionDeck_Steel_Post.png
- Industrial/RM_SuspensionDeck_Heavy_Post.png
- Industrial/RM_SuspensionJetty_Steel_Post.png
- Industrial/RM_SuspensionJetty_Heavy_Post.png

Acceptance test: a fresh art judge (art_judge_brief.md) beside his station-61 picture reads each end as two towers holding
the cable, at the walk map's zoom; SelfTest DeckEnds_anchor_table_sweep stays green.
