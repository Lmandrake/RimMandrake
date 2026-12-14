KEEP: yes

# Art judge, sc_blast_show, Explosive Knockback 0.3.0, in-game visit 5

- Judge: a fresh, blind art judge. I did not make this work.
- Run: `D:\RimTest\data\scratch\scene_runs\20261213T210531_scene_blast_show_Steve3_2716\` (Steve3). verdict.json reads SUCCESS. checks.json has 28 of 28 rows PASS.
- I viewed every picture at full size: 8 pads × (_fire, _fireball, _fade, _scar, _fireball_screen, _fade_screen).
- My crops and contact sheets are in `D:\ClaudeWork\scratch\judge_v5\blast_show\`.
- Where an off-screen capture and a `_screen` game frame disagree, the game frame decides.
- A still cannot show motion. For shake strength and ripple motion, I judged from the program rows and name them as program rows.

## blast_show_fire_and_flash: PASS
- he_soil:
  - `he_soil_fire.png`: a white-yellow flash fills the frame, with spark streaks.
  - `he_soil_fireball.png` and `he_soil_fireball_screen.png`: a bright fireball, thrown brown clods and sparks.
  - `he_soil_fade.png` and `he_soil_fade_screen.png`: the fireball dims to orange.
- ied_soil:
  - `ied_soil_fire.png`: an all-white flash.
  - `ied_soil_fireball_screen.png`: a normal fireball with clods. The game frame decides over the off-screen disc artifact; see Polish.
- he_rough and he_tile:
  - `he_rough_fireball*.png` and `he_tile_fireball*.png`: the fireball throws grey stone chips and shards instead of clods, which is right for the ground.
- he_water:
  - `he_water_fire.png` and `he_water_fireball*.png`: the flash and fireball show, and nothing is thrown.
- fire_soil:
  - `fire_soil_*`: fire and sparks, with no clods. This is right for flame.
- anti_soil:
  - `anti_soil_fire.png`: all white over the frame.
  - `anti_soil_fireball_screen.png` and `anti_soil_fade_screen.png`: a fireball about 20 cells wide, with clods.
- The look is the mod's own. checks.json V_NO_VANILLA: 0 Filth_BlastMark on every pad.

## blast_show_screen_shake: PASS (judged from program rows; a still cannot show shake)
- checks.json V_SHAKE kicks:
  - he pads: 0.1526
  - ied: 0.2053
  - anti: 0.7842
- V_NO_SHAKE emp: shook False.
- V_SHAKE_SIZE: PASS.
- This scene does not show the near/far falloff or the 0..2 slider. Offline rows cover them: T_BLAST_SHOW_OFFLINE (S_SHAKE_FAR_SMALL, S_SHAKE_ORDER, B_SHAKE_SLIDER).

## blast_show_air_ripple: PASS (extent seen; motion and strength from program rows)
- The game frame `anti_soil_fade_screen.png` shows a bent ripple band on the fireball's right side.
- Off-screen captures show the ripple's sampled area as a hard disc, which is an artifact; see Polish. Its size tracks power:
  - ied at +15 ticks: about 3.75 cells in radius, and gone by +36 (`ied_soil_fireball.png`, `ied_soil_fade.png`).
  - anti: about 3.75 cells at +15 and about 9 cells at +36 (`anti_soil_fireball.png`, `anti_soil_fade.png`).
  - he pads: no disc at +15.
- So a bigger blast's ripple reaches wider and lasts longer.
- The ripple uses the game's own distortion shader, which design §3.6 allows. Rate and strength come from the offline rows T_BLAST_SHOW_OFFLINE and B_RIPPLE_RATE.

## blast_show_crater_scar: PASS
- Soil craters, each with a dark ragged rim and grey rays:
  - `he_soil_scar.png`: RM_KnockbackBlastCrater_7Wide.
  - `ied_soil_scar.png`: a large torn crater, Crater_10.
  - `anti_soil_scar.png`: a big crater about 16 cells across, Crater_20.
- Scorch splats on stone and for flame:
  - `he_rough_scar.png`: Scorch_7.
  - `he_tile_scar.png`: Scorch_5.
  - `fire_soil_scar.png`: Scorch_7.
- No scar where none is promised:
  - `he_water_scar.png`: none, which is correct on water.
  - `emp_soil_scar.png`: none, which is correct for EMP.
- No pad has the vanilla blast mark (V_NO_VANILLA 0).
- This scene does not show persistence, rain or cleaning. Its other deciders cover them: T_SCAR_DRAW_OFFLINE, sc_scar_section_corner (visit 5 look PASS), T_SCORCH_RIM_OFFLINE and sc_scar_inside_walls.

## blast_show_scales_with_damage: PASS
- From he (grenade power) to ied to anti, every part rises:
  - the flash covers more of the frame;
  - the fireball grows, to about 20 cells for anti;
  - the shake kick goes 0.1526 < 0.2053 < 0.7842;
  - the ripple extent and life grow;
  - the scar widths go 7 < 10 < 20 (V_SCAR_SIZE PASS).
- Pictures: `he_soil_*`, `ied_soil_*`, `anti_soil_*`.

## blast_smoke_and_soot_are_ignitions: PASS
- This run loaded Ignition (RimMandrakeIgnition is in the verdict.json DLL list).
- In `ied_soil_fade.png` and `ied_soil_fade_screen.png`, the smoke wisps are one family, not doubled. EK has no smoke code: T_NO_SMOKE_OR_SOOT_IN_SHOW_OFFLINE, its G_* lines.
- V_NO_SOOT_THING: the wall wears RM_IgnitionSoot_Charred, not EK's old RM_FE_Charred.
- V_NO_SOOT_PAWN: the muffalo has no RM_KnockbackSoot.
- The Ignition-absent half was not run live. Every sc_blast_show run folder (21 of 21) has Ignition loaded. I judged that half from:
  - offline T_NO_SMOKE_OR_SOOT_IN_SHOW_OFFLINE;
  - EK's Source, csproj and About.xml carrying no Ignition reference.
- That half cannot break unnoticed, because an offline test guards it. So it is not a flaw. The paperwork gap is recorded under Polish.

## every_harmful_blast_throws (show part): PASS
- Every harmful kind shows its burst:
  - IED;
  - HE on soil, rough stone, tile and water;
  - incendiary;
  - antigrain.
- EMP shows none:
  - `emp_soil_fire.png` is only uniformly brightened;
  - `emp_soil_fireball.png` and `emp_soil_fade.png` show no fireball, clods or scar;
  - V_NO_SHAKE emp is False.
- The pale gas cloud in `emp_soil_*_screen.png` is not EK's, because EK has no gas or smoke code; see Polish.

## Polish (non-blocking)
- polish: the docstring of `src/RimMandrake/ExplosiveKnockback/proof/scene_blast_show.py` says "this scene loads EK alone". That is false: `needs` lists only ExplosiveKnockback, but every run had Ignition loaded. Also, test_table.json changed_in_0_3_0 promises a live EK-alone run, and none exists. I did not edit the file, because the edit could move the scene's contract hash.
- polish: he_water shows no splash or spray. Nothing is thrown, which is correct, but water looks like dry ground.
- polish: in `anti_soil_fireball_screen.png` the antigrain fireball sits about 2.5 cells left of the pad centre.
- polish: around the he_tile scorch, hard-edged rectangular grey washes sit on the cell grid. They are likely Ignition floor soot and read as square (`he_tile_scar.png`).
- polish: the EMP pad's game frames show a large pale curly gas cloud that the off-screen captures lack. It is likely drifting smoke from fire_soil, or vanilla's EMP look, and not EK's.
- polish: no `_screen` game frame exists for the blast tick or the scar. So the flash and the scar are judged from off-screen captures only.
- polish: off-screen captures draw the ripple as a hard disc of stale map content (`ied_soil_fireball.png`, `anti_soil_fade.png`). The game frames do not show it. It is a capture artifact, not a mod defect.
- polish: the brief's bar list held a literal `$(cat)` line, an empty shell substitution. It is a factual error in the brief and changed nothing.
