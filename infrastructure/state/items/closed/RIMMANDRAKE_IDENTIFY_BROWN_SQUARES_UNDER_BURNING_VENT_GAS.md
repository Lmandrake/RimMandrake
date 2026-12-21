# RIMMANDRAKE_IDENTIFY_BROWN_SQUARES_UNDER_BURNING_VENT_GAS

Name what draws hard-edged brown cell squares where Cauldron vent gas burns in Explosive Knockback's
sc_gas_chain_pawn_on_cover captures (Steve2 in visit 4, Steve3 in visit 5).

Filed by RIMMANDRAKE_DRIVE_EXPLOSIVEKNOCKBACK_IN_GAME_VISIT_FIVE_RUN_TWO (EK in-game visit 5, strange.jsonl).

## refs
- design/concepts/ExplosiveKnockback/version/in_game/visit_5/strange.jsonl (the row that names this item)
- design/concepts/ExplosiveKnockback/version/in_game/visit_5/evidence/strange_brown_squares_ignition_off_probe.txt
- design/concepts/ExplosiveKnockback/version/in_game/visit_5/screenshots/ek5_ventgas_only.png
- src/RimMandrake/ExplosiveKnockback/proof/scene_gas_chain_pawn_on_cover.py (the scene that shows them)

## spec
In the scene's `cover_after` and `control_after` captures (jawa/artboard_capture through s.shot), brown squares about one
cell wide, off the cell grid, cover the ground where the vent gas burned; they grow as the gas burns.

What is known (visit 5, Steve3, tier explosiveknockback_visit):
- not a thing: at the capture tick the capture rect holds only the pit cover and the colonists;
- not Ignition's drawing: with its smoke, smoke cover, ash, soot, fire-start mark and blast aftermath switches off through
  the scene's needs overlay (read back False at the capture tick), the squares remain;
- not burned terrain: the cells stay Granite_Rough, which has no burnedDef;
- not the vent gas alone: RM_MapComponent_VentGas.SeedCloud with no fire draws a soft green haze, no squares;
- not Explosive Knockback: EK draws nothing on a gas burn.

Open suspects: a capture artefact (cells whose map mesh the fire or gas dirtied, redrawn in a different light or layer in
the artboard capture), or vanilla fire/gas drawing.

## verify
Stage the scene, and at the `cover_after` tick take both the artboard capture and the game's own frame of the same
rect; read the section layers that draw on one square cell and on one plain cell.

## criteria
- The def, section layer or capture step that draws a square is named, with the reading that shows it.
- If it is a capture artefact, the capture tool's owner gets a repair item with its red test; if it is a drawing, the
  drawing mod's owner judges whether square cells are a flaw.
