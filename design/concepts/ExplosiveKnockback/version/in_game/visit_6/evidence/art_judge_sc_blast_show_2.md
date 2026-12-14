KEEP: yes

Blind art judge, second look, Explosive Knockback 0.3.0, in-game visit 6, scene sc_blast_show.
Live run: D:\RimTest\data\scratch\scene_runs\20261214T042628_scene_blast_show_Steve3_29228 (commit 385036dbd40c, Steve3, mode accept, no plant; verdict.json SUCCESS, 40/40 rows PASS).
Offline: visit_6\evidence\T_BLAST_SHOW_OFFLINE.txt, 37/37 PASS. Scene log: visit_6\evidence\sc_blast_show.txt ("Ignition loaded: True", "PASS sc_blast_show: 0 failing row(s)").
I viewed every picture in the run folder at full size or in crops and contact sheets. These are under D:\ClaudeWork\scratch\judge_v6b\blast_show.
The scene names its own capture limit: the off-screen capture draws the ripple distortion as a disc of another part of the map. So where an off-screen still and a screen still differ, I judged the screen still, which is the player's view.

## blast_show_fire_and_flash: PASS
Bar: "A harmful blast shows a bright fiery burst: a white flash, a fireball that swells and dies, sparks and thrown dirt or stone from the ground it hit. A flame blast shows fire without the thrown dirt. Nothing of it is the vanilla puff or another mod's art."
- White flash with rays at the blast tick:
  - he_soil_fire.png, he_mid_fire.png, he_none_fire.png, ied_soil_fire.png, he_rough_fire.png, he_tile_fire.png
  - anti_soil_fire.png (the 1600 px shot)
- A fireball that swells and dies:
  - It is swollen at 15 ticks: *_fireball.png and *_fireball_screen.png.
  - It is larger, redder and more transparent at 36 ticks: *_fade.png and *_fade_screen.png.
  - It is gone by 90 ticks in every *_smoke_screen.png.
- Thrown material matches the ground:
  - Sparks with dirt clods on soil: he_soil, ied_soil, he_none, he_mid.
  - Stone bits on rough stone and on tile: he_rough, he_tile.
  - Sparks with no bits on water: he_water.
- A flame blast shows fire without thrown dirt: fire_soil_fireball.png and fire_soil_fireball_screen.png.
  - Offline: K_S_KIND_GROUND ("flame has no dirt and no crater").
- Nothing is the vanilla puff:
  - Row V_NO_VANILLA on every pad: 0 Filth_BlastMark.
  - Offline: B_NO_DONOR, K_S_ONLY_KEPT_PARTS.
  - The EMP pad keeps the vanilla look by design. Its off-screen stills show nothing of ours.
- Off view (he_far, 45 cells): no fire is drawn, as K_S_KIND_GROUND requires.
- Offline: B_PART_FIRE_AND_FLASH (switch, defs, own art and code).

## blast_show_screen_shake: PASS
Bar: "The screen shakes when a blast goes off in view, harder for a bigger blast and for a nearer one, and a far small blast does not shake it at all. One slider in Mod Settings sets how hard, down to none."
A still cannot show motion, so this rests on the rows and the offline lines, as the brief asks.
- It shakes in view. V_SHAKE kicks:
  - ied_soil 0.205
  - he_soil, he_rough, he_tile, he_water and fire_soil 0.1526 each
  - he_mid 0.0831
  - anti_soil 0.784
- Harder for a bigger blast: V_SHAKE_SIZE, he_soil 0.153 < anti_soil 0.784.
- Harder for a nearer blast: V_SHAKE_NEAR_FAR, he_mid 0.083 < he_soil 0.153.
- A far small blast does not shake: V_SHAKE_FAR, shook False. Offline: K_S_SHAKE_FAR_SMALL (power ≤1 at 30+ cells gives no shake).
- The slider goes down to none:
  - V_SHAKE_NONE: the slider was set from 1 to 0 for the blast, and shook False.
  - Offline: B_SHAKE_SLIDER (range 0..2, default 1); K_S_SHAKE ("none at slider none").
- An EMP does not shake: V_NO_SHAKE emp_soil, shook False.
- Offline: B_PART_SCREEN_SHAKE, K_S_SHAKE_ORDER, K_S_SHAKE_TRAUMA, and K_S_PAIR shake 0.044 / 2.535.

## blast_show_air_ripple: PASS
Bar: "A ring of bent air runs out from a blast to about its edge and is gone in a moment; the ground seen through it wobbles. A small blast shows a small faint ring and a big blast a wide strong one."
- A ring runs out and is gone in a moment:
  - At 8 ticks, *_ripple8_screen.png shows a round disc of bent, untinted ground with a sharp circular edge inside the flash wash. Pads: he_soil, he_rough, he_water, fire_soil, he_none, and a larger ring at ied_soil. The zoom crop is ripple8_x4.png.
  - At 4 ticks the disc is smaller (*_ripple4_screen.png).
  - By the 15-tick *_fireball_screen.png shots no ring is left on the shell pads.
- Small and faint against wide and strong:
  - anti_soil_fade_screen.png still shows a wide bent-image ring at 36 ticks, around a much bigger area.
  - Offline: K_S_PAIR ring 3.8 / 98.8; K_S_SCALE has its worst case at 1.414 for the ripple width.
- The wobble is motion and a still cannot show it.
  - Offline: B_PART_AIR_RIPPLE, and B_RIPPLE_RATE (def 30 equals kernel 30).
  - The bent ground inside the disc in the ripple8 stills agrees with these.
- The off-screen *_fireball.png and *_fade.png stills of ied_soil and anti_soil show the known capture disc. The scene docstring names it, and I did not judge from those stills.

## blast_show_crater_scar: PASS
Bar: "A blast on open ground leaves an ugly scar: torn, burnt ground with a dark ragged rim, bigger for a bigger blast. The scar is still there days later. Rain and time wear it away, and a colonist can clean it."
- An ugly scar with a dark ragged rim:
  - On soil, the *_scar.png stills at +300 ticks show torn, cracked, burnt ground with a dark ragged rim: he_soil, ied_soil, he_mid, he_none, anti_soil.
  - On rough stone and tile, the scar is a black scorch splat: he_rough, he_tile (he_tile_scar_enh.png).
  - On flame ground the scar is a scorch with no crater: fire_soil.
  - On water and for the EMP there is no scar. This is correct.
  - Row V_SCAR_KIND passes on every pad. Laid: ied Crater_10Wide, he_soil Crater_7Wide, anti Crater_20Wide, rough Scorch_7Wide, tile Scorch_5Wide.
- Bigger for a bigger blast:
  - Row V_SCAR_SIZE: [7, 10, 20], strictly rising.
  - In the pictures, the anti crater dwarfs the shell crater.
  - K_S_PAIR scar 4.6 / 119.3.
- Off view still leaves a scar: he_far has a crater (he_far_scar.png).
- Days later, rain, time and cleaning:
  - A live run of minutes cannot show days. These rest on the offline lines: B_SCAR_DEFS (12 defs; rain washes them, time wears them, a colonist cleans them), B_SCAR_LIFETIME and K_S_SCAR_DRAWN.
  - The live part I can see (the scar is laid, of the right kind and size) holds.
- Offline: B_PART_CRATER_SCAR.

## blast_show_scales_with_damage: PASS
Bar: "A small blast and a big blast side by side: the big one is plainly the bigger show in every part that Explosive Knockback draws: flash, fireball, shake, ripple and scar."
- In the pictures, the shell (he_soil) and the antigrain (anti_soil) are both shown, and the anti is plainly bigger in every part:
  - Flash: anti_soil_fire.png against he_soil_fire.png.
  - Fireball: anti_soil_fireball_screen.png and anti_soil_fade_screen.png against he_soil's.
  - Ripple: the anti ring is still wide at 36 ticks, while the shell ring is gone by 15 ticks.
  - Scar: Crater_20Wide against Crater_7Wide.
  - ied_soil (Crater_10Wide, kick 0.205) sits between them.
- Rows: V_SCAR_SIZE [7,10,20]; V_SHAKE_SIZE 0.153 < 0.784.
- Offline:
  - K_S_PAIR, grenade against antigrain: flash 11.4/296.5, lobes 3/6, shake 0.044/2.535, ring 3.8/98.8, scar 4.6/119.3, class 1/5.
  - K_S_SCALE: every part ≥1.2x for twice the power, over 68184 cases.
  - K_S_SCALE_COUNTS.

## blast_smoke_and_soot_are_ignitions: PASS
Bar: "With Ignition loaded, a blast shows one smoke and one soot. With Ignition absent, the blast still flashes, shakes, scars and throws, and leaves no smoke and no soot."
I judged only the Ignition-loaded half. The Ignition-absent half is a separate run, not in this run, and this verdict says nothing about it.
- Ignition was loaded: sc_blast_show.txt, "Ignition loaded: True".
- One smoke:
  - Each in-view harmful pad shows 1-3 small dark-grey puffs at 90 ticks in *_smoke_screen.png (crop smoke_x3.png).
  - There is a single smoke look, with no second, different smoke beside it.
  - EK lays none of its own: offline G_FILES_GONE, G_SWITCHES_GONE, G_CODE_GONE, G_DEFS_GONE, G_ART_GONE, K_S_NO_SMOKE_OR_SOOT. G_PLANTED_VANILLA_SMOKE caught a planted fault.
- One soot:
  - V_NO_SOOT_THING and V_SOOT_IS_IGNITIONS_THING: the wall wears RM_IgnitionSoot_Charred and no RM_FE_Charred.
  - V_NO_SOOT_PAWN and V_SOOT_IS_IGNITIONS_PAWN: the muffalo has the RM_IgnitionSoot hediff and RM_KnockbackSoot is False.

## Polish
- he_water: there is fire and sparks, but no splash of water. A splash would read better (polish, not in the bar).
- he_rough and fire_soil: the fireball sits a little off the pad centre in the 15-tick frames.

## Strange
- The off-screen *_fireball.png and *_fade.png of ied_soil and anti_soil show a disc of another part of the map, smeared dark for the anti. This is the capture artifact that the scene names. The screen shots are clean.
- he_tile_scar.png: a lighter grey tint with hard edges on 64 px cell lines lies around the tile scorch, and brown squiggle marks lie to its right.
  - The data does not say where the tint comes from: receipts.jsonl holds no read of filth defNames.
  - It may be Ignition's floor soot or the off-screen capture's grey squares. I did not see it as EK's.
- emp_soil screen shots: from 15 ticks on, a large white cotton-like cloud fills the right of the frame. The off-screen stills do not show it.
  - It is not EK's: G_CODE_GONE and G_DEFS_GONE hold, and an EMP keeps the vanilla look.
  - It is worth one look by whoever owns Ignition's or the vanilla EMP's look.
- anti_soil_smoke_screen.png at 90 ticks shows no visible smoke puff, where the shell pads show puffs. The smoke may have spread thin over the much bigger area. This is Ignition's smoke and does not change this verdict.
- The muffalo beside ied_soil draws as a grey ghost-like blob with a black outline and a closed-eye face. The he_tile granite wall draws as a small outlined dark square.
- he_far's crater is a different texture variant (a lighter dust rim) from he_soil's, and it is already there at the blast tick.
