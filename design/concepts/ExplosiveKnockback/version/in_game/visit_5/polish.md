# ExplosiveKnockback 0.3.0 visit 5: polish (blocks nothing)

From the fresh judges' records (evidence/art_judge_*.md, evidence/look_scar_section_corner.md):
- scene_blast_show.py's docstring says it loads Explosive Knockback alone; the scene loads the small list (Ignition included).
- blast_smoke_and_soot_are_ignitions: the half "with Ignition absent" is decided offline only; every live run loads Ignition.
- scene_settings_sweep_show_switches.py: no picture shows the air ripple (it lasts about 0.19 s); the throw "landed" shots come 600 ticks late, after the colonist has walked off; its docstring quotes the 0.2.0 wording of the bar.
- scar_section_corner.py: dark ground under a quadrant can push a whole scar into UNDECIDED; comparing only ground that was light before the blast, or a corner on even ground, would decide more runs without a look.
