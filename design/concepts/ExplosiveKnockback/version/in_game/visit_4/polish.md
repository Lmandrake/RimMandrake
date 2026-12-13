# ExplosiveKnockback 0.3.0 visit 4: polish lines

- sc_settings_sweep_show_switches: the four throw_* captures use a stale lane_rect (z 40-52; the colonist stands at z 59/65), so they show bare soil. T_SAME_THROW decides the bar; capture repair not worth the touch (test 1). Seen by the visit-4 art judge.
- Scar beside a wall (b63ce3f3e8): the size class shrinks the whole decal, so the open side loses a cell too (he_tile: 7 wide -> 5 beside a lone wall cell). The fresh art judge called it acceptable, not a flaw (evidence/art_judge_scar_fix.md).
- sc_scar_section_corner: its quadrant ratio depends on the ground under each quadrant (a pale patch under SW read 0.48 although the crater was whole); comparing like ground or staging on uniform ground would spare the look (evidence/look_scar_section_corner.md).
- Seen beside the scars, same on the old build, not this mod: Ignition's grey soot wash with hard square cell edges on the tile pad, and rust-brown wall debris behind walls (evidence/art_judge_scar_fix.md).
