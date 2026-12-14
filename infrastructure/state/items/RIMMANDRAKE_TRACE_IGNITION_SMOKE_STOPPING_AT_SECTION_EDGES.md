# RIMMANDRAKE_TRACE_IGNITION_SMOKE_STOPPING_AT_SECTION_EDGES

Trace why Ignition's blast smoke stops on hard map-section edges in Explosive Knockback's visit 6 captures.

Filed by RIMMANDRAKE_DRIVE_EXPLOSIVEKNOCKBACK_IN_GAME_VISIT_SIX_RUN_THREE (EK in-game visit 6, strange.jsonl).

## refs
- design/concepts/ExplosiveKnockback/version/in_game/visit_6/strange.jsonl (the row that names this item)
- src/RimMandrake/Ignition/Source/Kernel/RM_SmokePaint.cs
- infrastructure/state/items/RIMMANDRAKE_IDENTIFY_BROWN_SQUARES_UNDER_BURNING_VENT_GAS.md

## spec
Ignition's blast smoke ends on hard straight edges that fall on map-section lines in Explosive Knockback 0.3.0's
in-game visit 6 captures (Steve3, tier explosiveknockback_visit, Ignition current at 82b8c89b75).

Seen:
- sc_settings_sweep_show_switches run D:\RimTest\data\scratch\scene_runs\20261214T032304_scene_settings_sweep_show_switches_Steve3_36148,
  throw_off_blast.png and throw_off_landed.png: a square-edged grey smoke patch round the off shell at (14,50); its edges
  fall on x = 17 and z = 51 (section boundaries). Judge note: design/concepts/ExplosiveKnockback/version/in_game/visit_6/evidence/art_judge_sc_settings_sweep_show_switches.md §Strange.
- sc_blast_show run D:\RimTest\data\scratch\scene_runs\20261214T042628_scene_blast_show_Steve3_29228, he_tile_scar.png: a lighter
  grey tint with hard edges on 64 px cell lines round the tile scorch (art_judge_sc_blast_show_2.md §Strange). Not EK's
  (T_BLAST_SHOW_OFFLINE G_CODE_GONE / G_DEFS_GONE: EK draws no smoke or soot).

Theory (untested): RM_SmokePaint (src/RimMandrake/Ignition/Source/Kernel/RM_SmokePaint.cs) has each section draw the clipped
clouds of its neighbours' cells; a section whose neighbour's cloud changed must be marked dirty too. If only the cloud's own
section is dirtied, the neighbour keeps its old (empty) share and the smoke stops on the section line.
Related, not the same: RIMMANDRAKE_IDENTIFY_BROWN_SQUARES_UNDER_BURNING_VENT_GAS (brown cell squares under burning vent gas,
which stay with Ignition's switches off).

## verify
Stage one blast whose smoke cloud straddles a section line (cell x = 16/17), shoot on screen at 15 and 36 ticks, and read
which sections the game marks dirty for the smoke layer on the cloud's spawn and growth.

## criteria
- The edge is named: an Ignition dirty-marking fault (fixed with a red-then-green selftest) or a capture artefact (the
  capture tool's owner gets the item), with the reading that shows it.
