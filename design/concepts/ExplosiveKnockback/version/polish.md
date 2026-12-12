# Explosive Knockback: Polish list

Polish improves play but is not part of passing 0.1.0. Each entry is moved here only with his confirmation, marked in the decision (owner, by card 2026-11-13).

*Empty at entry on 2026-11-13: no open judge gap sorted as Polish.*

## Not worth the touch (ticket sweep 2026-11-22)

This section is a record, not the Polish list above: nothing here was moved by his confirmation. Each line is a dropped ticket that fails test 1 of `standing_rulings.md` §Touching code has a cost. Nobody fixes these lines.

- RIMMANDRAKE_CLEAR_KNOCKBACK_HAUL_MEMORY_STATIC_OUTLIVES_GAME: `RM_PawnFlyerPatches.Hauling` is a static Dictionary<Pawn,Job>. An entry outlives a pawn that dies mid-flight, and a save taken mid-flight loses the haul resume. A landing removes the entry (ResumeHaul), so ordinary play leaves none. No failure is on record.
- RIMMANDRAKE_SHOVE_PAWNS_STANDING_ON_COVERS_IN_BURNING_GAS: a person standing on a covered superdeep cell is skipped `in_pit` by a burning-gas shove (KbPlanner.PawnSkipReason). It needs gas over a pit cover with a person on it. A blast still breaks the cover. No failure is on record.
- RIMMANDRAKE_RETAKE_KNOCKBACK_EXAM_NO_SCENARIO_READS_LEAF: the Designer's stage 4 Cold Reader exam is frozen against the tree from before the barrage p99 rewording. No exam scenario reads that leaf, and nothing refuses on it (`maturation.py next`, 2026-11-22). Retake it when the next version's Designer pass opens.
- RIMMANDRAKE_FIND_DARK_HAZE_EAST_OF_GAS_CHAIN: the dark blotches are explosion smoke that clears (visit 3: gone 1500 ticks later, measured), plus Extra Explosion Effects' Fleck_EEE_Soot and crater flecks (about 20 s, measured on his Gimme Some Slack walk of 2026-11-20). This mod does not draw them. His art bar on them sits on RIMMANDRAKE_ABSORB_EXTRA_EXPLOSION_EFFECTS_OWN_FLECKS (next version).
- RIMMANDRAKE_NOTE_KNOCKBACK_FIRE_SWITCH_MISSES_UNPATCHED_FIRE: "Fire throws at half strength" off zeroes only a fire type our patch tunes (Flame and its children). Another mod's fire type with no extension and no Flame parent throws at the other-mods percent and ignores the switch. No such type is known, so nothing failed (blind cycle 6, lane 1 row L1_FIRE_SWITCH_ON_UNPATCHED_FIRE_TYPE).
- RIMMANDRAKE_NOTE_KNOCKBACK_GAS_SKIPS_PAWN_ON_INTACT_COVER: a burning gas clump does not shove a pawn that stands on an intact pit cover, because the plan skips any pawn on a superdeep cell as `in_pit`, covered or not. A blast breaks that cover, so only gas differs. Nothing failed (blind cycle 6, lane 1 row L1_GAS_SHOVE_PAWN_ON_INTACT_COVER).
- walk_storeroom_raid, small list only (2026-11-23): C_OFF_IMPACTS_NO_THROWS counts a stack dropped by its own destroyed vanilla shelf as moved (0 of 11 on every full-list run, so no bar needs the touch; `ev.off_moved` now names it).
- walk_storeroom_raid (2026-11-23): GAS_CLUMP_BY_CLUMP's mean-distance order FAILs on one late straggler cell (1 of 8 orders on the small list, 0 of 18 on the full list); not touched.
- 2026-11-24, steward reading after in-game visit 6: the rebound keeps 70% of the cells left, while its bar speaks of speed. Polish, by the Conductor's call; no bar moves and no ticket is filed.

## Judged for 0.2.0 by the Conductor (2026-11-24)

His words, 2026-11-24 (OWNER:1795565769863524396): *"Include all polish items too, but judge each of them first as relevant or not (or card me if you don't want the responsibility)"*. The Conductor judged each line above. This section is the record of that call; the lines above stay as they were written.

- **Work of 0.2.0** (bars in `../record.json`): the burning-gas shove of a person on an intact pit cover (`gas_shoves_pawn_on_pit_cover`; both lines above that name it); the hit across a sandbag (`no_impact_without_contact`); the rebound bar's sentence (`rebound_goes_shorter`); the haul-memory static, only if the carried-thing work changes that code (`carried_thing_own_arc`); the Cold Reader exam retake (RIMMANDRAKE_REWORD_KNOCKBACK_REBOUND_LEAF_THEN_RETAKE_WHOLE_EXAM); the dark haze line is answered by our own blast show (the `blast_show_*` bars).
- **Not relevant, left as they are:** the jolt-decay doc line; the fire switch on another mod's fire type; the two storeroom-raid check nits (raid tests are paused; his word: *"Drop one gas check."*).
- **Dropped on his word:** a check that throws with an Outer Rim weapon (*"Drop No check throws thing... we will own all our own weapons."*).
- 2026-11-24 (art judge, blast show renders, `version/art/blast_show_art_verdict_2026-11-24.json`): glowing specks baked into the crater scars; scorch_1 has a pale dusty rim; scorch_2 and scorch_3 lean to ink splatter; the dirt bits are brownish, not neutral grey; smoke_f has a weaker pale edge and smoke_e_r2 a weaker dark-base shading; the soot tiles stop short of their edges, so the repeat may show when tiled; soot_c is grey rather than black.
- 2026-11-25 (RIMMANDRAKE_DECIDE_KNOCKBACK_FRAME_ROW_HIS_CARD_SET_IT): `testq_blocks.py check` skips a mod that is not past blind, so three hand-copied testq blocks (sc_storeroom_bomb_pit, sc_save_in_air, sc_walk_frames) went unseen until selftest_stage6_checks; no route reads scene_save_in_air.py or a `--frames-only` walk, so SteveDesktop cannot take those two.

## Blind challenge 0.2.0, cycle 1 (2026-11-25)

- RIMMANDRAKE_CROSSCHECK_KNOCKBACK_REBOUND_LEFT_FLYER_GRADES_ITSELF: `V_SHORTER` of `sc_storeroom_mortar_rebound_legs` compares each rebound with the flyer's own journal `left`; a flyer that counted the whole throw as left would pass it (planted, blind cycle 1). The shipped flyer logs the true cells left.

## Scene runner live proof (2026-11-26)

- `src/RimMandrake/ExplosiveKnockback/Source/RM_KnockbackScenes.cs` header says "NOT YET RUN LIVE"; the suite ran live on ArchSmall 2026-11-26 with the same rows as knockback_runner.py. Drop that sentence at the next EK source change (a comment edit alone moves the DLL srchash).

## Scene rows read by the judge (2026-11-26)

- `src/RimMandrake/ExplosiveKnockback/proof/scene_storeroom_mortar_rebound_legs.py` row "V_SHORTER all ... UNLAID (the scene made no rebound to compare)" is `row(False, ...)`, so the judge now reads it MOD FAILURE; its own words say the opportunity was not laid (INVALID, APPARATUS FAULT). risk: a run whose staging made no rebound counts against the mod. The call moves how the rebound bar is decided, so it waits for the rebound bar ruling (RIMMANDRAKE_RULE_REBOUND_NEAR_WALL_OUTFLIES_FIRST_LEG).

## Walk save signs (2026-11-26, walk brief reader)

- `design/concepts/ExplosiveKnockback/version/in_game/visit_3/scripts/walk_save.py` STATIONS: sign 13 says "three colonists are killed"; at the 0.1.0 walk two died and one lived (0.1.0 arrival_2.md). Make the sign say what the scene does (people killed and thrown), not a count, when the next walk save script is copied.

- record: the `sc_pawn_arc` verdict check that the colonist took its stack again (`rehaul`, and from 11fffbf13b the mod's own `resume` line) was wrong: no bar needs it (pawn_flight_arc says "goes back to work"). Removed by `RIMMANDRAKE_REVERT_KNOCKBACK_HAUL_WALKBACK_HE_LIKES_THE_SCATTER` on the owner's card of 2026-11-27 ("Leave it for hauling"); the verdict now reads a job after the stun.
- `src/RimMandrake/ExplosiveKnockback/Source/RM_KnockbackMod.cs` (bar `per_weapon_tuning`, look LOOK-ExplosiveKnockback-blind_round-1-c52747 @ f0b6979332ad): RM_KnockbackExtension.ToConfig() can drop impactFactor with every offline check still green (planted P10); only sc_lookup lane (h) would catch it, so a one-line static check that ToConfig carries every extension field would close this offline.
- `design/concepts/ExplosiveKnockback/scenes.json` (bar `settings_scale_and_switch`, look LOOK-ExplosiveKnockback-blind_round-1-c52747 @ f0b6979332ad): T_SETTINGS_SWEEP_OFFLINE hands fireAtHalf and closedContainerGuard to sc_settings_sweep, but its own NOTE says that scene's action never names them, so the live card should add those two off-state lanes.
- `src/RimMandrake/Utils/lint_explosiveknockback_defs.py` (look LOOK-ExplosiveKnockback-blind_round-1-c52747 @ f0b6979332ad): The ek-ext docstring says 'only the four fields' but lists and checks five (force, maxThrowCells, impactFactor, creatureMassLimitOverride, refDamage).
- `src/RimMandrake/ExplosiveKnockback/selftest_explosiveknockback_settings_sweep.py` (bar `settings_scale_and_switch`, look LOOK-ExplosiveKnockback-blind_round-1-093ca5 @ 6840f31e631e): GAME_SIDE says fireAtHalf and closedContainerGuard are proven live in sc_settings_sweep, but the run's own NOTE says that scene's action never names them, so their live proof has no named home.
- `src/RimMandrake/ExplosiveKnockback/Source/SelfTest/KnockbackSweep.cs` (bar `settings_scale_and_switch`, look LOOK-ExplosiveKnockback-blind_round-1-093ca5 @ 6840f31e631e): A failing sweep row prints 'expected ...: ' with nothing after the colon; print the default and changed outcomes it compared so a red run shows what it saw.
- `src/RimMandrake/ExplosiveKnockback/selftest_explosiveknockback_settings_sweep.py` (bar `settings_scale_and_switch`, look LOOK-ExplosiveKnockback-blind_round-1-093ca5 @ 6840f31e631e): The DamageWorker wiring of unpatchedHarmfulPercent (/100) and blastPowerFromDamage is left to the live sc_settings_sweep; a one-line static read check like the fireAtHalf one would catch it offline at no cost.
- `design/concepts/ExplosiveKnockback/version/test_table.json` (bar `settings_scale_and_switch`, look LOOK-ExplosiveKnockback-blind_round-1-8a18cb @ 0539fc9ad071): Add T_KERNEL to settings_scale_and_switch's round checks: when FireSwitchedOff is planted to always return false, T_SETTINGS_SWEEP_OFFLINE stays green and only T_KERNEL's K-23 goes red.
- `design/concepts/ExplosiveKnockback/scenes.json` (bar `settings_scale_and_switch`, look LOOK-ExplosiveKnockback-blind_round-1-8a18cb @ 0539fc9ad071): The sc_settings_sweep action in scenes.json does not name fireAtHalf or closedContainerGuard (the sweep prints a NOTE about it), although the test table command runs settings_sweep_fireHalf and settings_sweep_closedGuard.
- `src/RimMandrake/ExplosiveKnockback/lint_explosiveknockback_defs.py` (bar `inv_weapon_ext_fields`, look LOOK-ExplosiveKnockback-blind_round-1-5067f1 @ e84b95192a98): ek-ext checks extension fields against a hard-coded FIELDS set, not the public fields of RM_KnockbackExtension, and lint_mod_defs skips fields-match for patches. Renaming the C# field creatureMassLimitOverride left T_LINT at rc 0, so FIELDS should be read from RM_KnockbackMod.cs (the proof build of the later sc_lookup card would still catch the rename).
- `design/concepts/ExplosiveKnockback/version/test_table.json` (bar `inv_which_blasts`, look LOOK-ExplosiveKnockback-blind_round-1-5067f1 @ e84b95192a98): Lane row L1-NK1 says the DamageDef patches are not in the room, but Patches/RM_Knockback_DamageDefs.xml is listed and T_LINT's ek-pins pins Bomb 1.0, Flame 0.5 and EMP/Smoke/Extinguish/ToxGas 0 (shown by plants F1-F4), so that row understates what is checked offline.
