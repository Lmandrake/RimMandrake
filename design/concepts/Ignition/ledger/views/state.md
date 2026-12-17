<!-- modledger view, generated: never edit (python3 src/RimMandrake/rimflow/modledger.py views --mod Ignition) reducer=1 shards={"BACKFILL":57138,"DISPATCH":47929,"HOLDER.run-1796262080":2188,"HOLDER.run-1796403488":3713,"HOLDER.run-1796416660":2705,"HOLDER.run-1796419050":1932,"HOLDER.run-1796425807":3672,"HOLDER.run-1796438194":1359,"HOLDER.run-1796441183":2044,"HOLDER.run-1796443741":4008,"HOLDER.run-1796467536":1105,"HOLDER.run-1796468305":1395,"HOLDER.run-1796472016":5013,"HOLDER.run-1796485351":1070,"HOLDER.run-1796551533":2007,"HOLDER.run-1796560662":802,"HOLDER.run-1796562181":742,"HOLDER.run-1796583631":959,"HOLDER.run-1797002106":4180,"HOLDER.run-1797016048":882,"HOLDER.run-1797235746":1517,"HOLDER.run-1797244683":1553,"HOLDER.run-1797250928":1575,"HOLDER.run-1797259660":1649,"HOLDER.run-1797265538":1523,"HOLDER.run-1797269943":805,"HOLDER.run-1797273155":1482,"HOLDER.run-1797408124":1211,"HOLDER.run-1797451593":1513,"HOLDER.run-1797453707":1341,"HOLDER.run-1797456279":1264,"HOLDER.run-1797459737":1498,"HOLDER.run-1797463804":1760,"HOLDER.run-1797471265":1252,"HOLDER.run-1797474349":1046,"STEWARD":1256} body_sha256=f29cd48ba82ed99030444b289e1374310fb079659ebf6df18e7a9c74e2303605 -->
# Ignition — mod ledger packet
version 0.2.0 · stage his_walk · 366 events in 36 shards · reducer 1
holder lease run-1797474349, token 38, last active 2026-12-17T02:39:46Z
holder session 5b5c6db0-a4ea-4907-bc12-258cbf973759, context 418621 of ceiling 400000 — ROTATE DUE

## Last checkpoint (HOLDER.run-1797474349, 2026-12-17T02:39:46Z)
- done: Fixed walk_look Run 14 rebuild BAD_CHECKS at f260b6784b25 (fresh read sealed 5afe15197d4d PASS): dense.run passes checks=rows or None for empty walk rows while keeping error/bar rows; red-first tests in selftest_ignition_scenes.py and selftest_walk_v020.py; walk_stage.json bumped to R15 (build 8f6a66d73e0c).
- next: Dispatch tick rebuilds IGNITION_0.2.0_WALK_REBUILT_20261216_R15 on build 8f6a66d73e0c and runs walk_look Run 15 at his_walk
- ruled out: 0 visual defects in walk_look_arrival_1 (rm-walk-look-ignition-1797473943): all 10 wk_* members ran with 0 errors, saved IGNITION_0.1.0_WALK at +600, site QUIET (34 readings), scene_judge.judge(checks=None) reads SUCCESS; only dense.py passing checks=[] after de144cf9cd28 caused BAD_CHECKS.

## Open findings (12)
- finding:RIMMANDRAKE_BUILD_IGNITION_FIRST_VERSION_FIRE_AND_AIR [open, problem] by BACKFILL, 2026-12-02T20:23:40Z: Build Ignition 0.1.0 through the whole-version report-card path
  proposed fix: Use the locked [Ignition plan](../../../design/concepts/Ignition/plan.md), the contracts, the test table and the walk stations. Start when the Conductor admits the version after its readiness list reads READY. One holder builds the complete version through the report cards with its usual stops and independent looks.
  accept: Pass the shipped-kernel and census checks and make each locked bar's selected scene runnable. - Record each later card's evidence on the actual build. A new check catches its planted fault before acceptance.
- finding:RIMMANDRAKE_BRING_IGNITION_EXPLORATION_TO_HIM_THEN_NARROW_TOGETHER [open, problem] by BACKFILL, 2026-12-02T20:23:40Z: When the run on RIMMANDRAKE_EXPLORE_IGNITION_FIRE_SMOKE_GAS_MOD_DIVERGENT_WITH_HIM ends: the Conductor reads design/pre_design_concepts/ignition.md whole, brings it to him in chat text (he is on his phone), and narrows the trade space with him; then the next plans. Acceptance test: none, a reading and a talk
  proposed fix: not written by its filer: read item:RIMMANDRAKE_BRING_IGNITION_EXPLORATION_TO_HIM_THEN_NARROW_TOGETHER
  accept: none, a reading and a talk
- finding:RIMMANDRAKE_CALIBRATE_JUDGE_BRIEFS_THEN_BUILD_IGNITION_AT_RESET [open, problem] by BACKFILL, 2026-12-02T20:23:40Z: Owed by the Conductor: after the system account resets at 12:00 PM PST 2026-12-02, launch the calibration of the blind_round and live_game judge briefs (both read UNTESTED; it is the one BLOCKS row left on design/concepts/Ignition/version/readiness.md after the fixer runner landed at 65a38e5237).
  proposed fix: not written by its filer: read item:RIMMANDRAKE_CALIBRATE_JUDGE_BRIEFS_THEN_BUILD_IGNITION_AT_RESET
  accept: none, not written at filing
- finding:RIMMANDRAKE_CENSUS_EVERY_SMOKE_WIND_GAS_MENTION_IGNITION_ABSORBS_THEM [claimed_fixed, problem] by BACKFILL, 2026-12-02T20:23:40Z · bars ash: Design evidence for Ignition, no mod work: the full census of every place in the repo (code, defs, design text, held biome designs included) that makes, moves, reads or promises smoke, wind, gas, fire or ash, each with its class by his rulings of 2026-11-30 (ABSORB, DECLARE, READS, STAYS, HIS)
  accept: none, a census that the Conductor reads; outcome check: the page and census.tsv exist. A Gemini job on Archmagi (unit rm-gemini-job-ignition_absorb) works it, started by the Conductor directly, not the Work Desktop worker
  holder: ignition: land full absorb census report and ignition.md pointer (b089dea55728)
- finding:RIMMANDRAKE_ENACT_ALL_HOLDS_OFF_AT_RESET_ONLY_IGNITION_ADVANCES [open, problem] by BACKFILL, 2026-12-02T20:23:40Z: Carry out his ruling of about 9:35 AM PST 2026-12-02 when the system account has reset (12:00 PM PST; MEASURE it with accounts.py first).
  proposed fix: not written by its filer: read item:RIMMANDRAKE_ENACT_ALL_HOLDS_OFF_AT_RESET_ONLY_IGNITION_ADVANCES
  accept: none, not written at filing
- finding:RIMMANDRAKE_PREDICT_IGNITION_STALLS_CARD_BY_CARD_BEFORE_START [open, problem] by BACKFILL, 2026-12-02T20:23:40Z: For the Gemini session on the Work Desktop, by the Conductor's order (2026-12-02): Ignition 0.1.0 will be the first mod version that the slender Maturation Pipeline carries from Preflight to the owner's walk. Predict where that run stops.
  proposed fix: not written by its filer: read item:RIMMANDRAKE_PREDICT_IGNITION_STALLS_CARD_BY_CARD_BEFORE_START
  accept: none, not written at filing
- finding:RIMMANDRAKE_READ_IGNITION_SCOPE_MENU_THEN_BRING_HIM_THE_PICK [open, problem] by BACKFILL, 2026-12-02T20:23:40Z: Owed by the Conductor (told him 10:25 PM PST 2026-12-01): when Codex unit rm-codex-job-a7a79be027ad4f30955664326038d8f7 on SteveDesktop ends (check the unit by hand), read design/specs/2026-12-01-ignition-first-version/scope_menu.md whole, open it for him, and take his pick of ideas for the first version and later
  proposed fix: not written by its filer: read item:RIMMANDRAKE_READ_IGNITION_SCOPE_MENU_THEN_BRING_HIM_THE_PICK
  accept: none, not written at filing
- finding:RIMMANDRAKE_REHEARSE_NOON_HOLDS_OFF_ONLY_IGNITION_STARTS [open, problem] by BACKFILL, 2026-12-02T20:23:40Z: Rehearse the noon enactment of his ruling of 2026-12-02 on a COPY of the control store: apply the plan (advancing = Ignition, pauses and holds off), run every starter dry, and list what would start. A build, fix, test, scene or in-game run of any mod but Ignition is a LEAK
  proposed fix: not written by its filer: read item:RIMMANDRAKE_REHEARSE_NOON_HOLDS_OFF_ONLY_IGNITION_STARTS
  accept: none, not written at filing
- finding:RIMMANDRAKE_START_IGNITION_OFFLINE_HEAD_START_ON_WORK_DESKTOP [open, problem] by BACKFILL, 2026-12-02T20:23:40Z: For the Gemini session on the Work Desktop, by the owner's order of about 11:22 AM PST 2026-12-02 ('Get a head start on the Ignite mod'): do the builder's first OFFLINE cards of Ignition 0.1.0 as far as a macOS machine with no game can carry them, tests first.
  proposed fix: not written by its filer: read item:RIMMANDRAKE_START_IGNITION_OFFLINE_HEAD_START_ON_WORK_DESKTOP
  accept: none, not written at filing
- finding:RIMMANDRAKE_WIRE_FIXER_AFTER_JUDGE_REFUSAL_ON_LIVE_PATH_IGNITION_WAITS [open, problem] by BACKFILL, 2026-12-02T20:23:40Z: The live judge service has no fixer runner: after a sound judge refusal a mod version has no next automatic act (the one BLOCKS row of Ignition 0.1.0's readiness list, read 12:50 AM PST 2026-12-02)
  proposed fix: not written by its filer: read item:RIMMANDRAKE_WIRE_FIXER_AFTER_JUDGE_REFUSAL_ON_LIVE_PATH_IGNITION_WAITS
  accept: none, not written at filing
- finding:RIMMANDRAKE_WRITE_ELEMENT_SUBTITLES_FLOWWORKS_IGNITION_HE_RULED [claimed_fixed, problem] by BACKFILL, 2026-12-02T20:23:40Z: Owed by the Conductor: write his ruling of about 9:08 PM PST 2026-11-30 into the designs. The two mods keep their names and each carries a subtitle of its elements: 'FlowWorks: Earth & Water' and 'Ignition: Fire & Air'.
  accept: none, an owed design text
  holder: 'FlowWorks: Earth & Water' and 'Ignition: Fire & Air' (adc34f981189)
- finding:RIMMANDRAKE_BOUND_IGNITION_WILDFIRE_MAPCOMP_STALLS_ONE_SECOND [open, problem] by STEWARD, 2026-12-10T14:47:01Z: On a 2255-fire Pyrelands wildfire (J20261210T131902Z-e8967f.a1, tick 431001), jawa/map_comp_timing measured RM_IgnitionMapComponent at 1709.6 ms/125 ticks (99% of mapComp, maxMs 631.54; TPS log 631-1305 ms every 60 ticks, 22.6 TPS). WriteAirFields WallBetween and ShowAsh full-set scans dominate.
  proposed fix: Stagger or bound Air.WriteAirFields plume evaluation and track dirty cells in HeatAshSky.ShowAsh so a 2000-fire Pyrelands wildfire avoids 600-1300 ms 60-tick stalls.
  accept: jawa/map_comp_timing over 120 ticks on a 2000-fire Pyrelands wildfire map reports RM_IgnitionMapComponent maxMs below 100 ms plus an offline benchmark on RM_PlumeKernel and RM_AshKernel.

## Traps (2) — what a reader would otherwise get wrong
- trap:ash-burial-keeps-sand-eligibility (Source/Game/HeatAshSky.cs BuryAt; scenes/sc_ash.py): Ash keeps Moving Dunes' sand eligibility (plan.md §Scope): nothing in the home area, storage, forbidden or reserved is buried. An ash scene stages its stacks out of the home area (OutsideHome fixture); 'nothing buried' on a staged home area is SITE, never MOD (0187fe65 vs b7f57b81).
- trap:plume-rows-that-only-order-two-readings (scenes/sc_whole_fire.py smoke_follows_P2, plume_carries_P2; scenes/sc_plumes.py station layout (x 21)): smoke_follows_P1/P2 passed while the fire's inflow held all its smoke: a row that orders two readings does not show a plume; read a share of the source's smoke (plume_carries_P2). The Plumes station stacks tar, grass and banks in one lane after the turn: judge grass against tar before it.

## Causes refuted (0) — do not chase these again

## His answers (11)
- decision:finding:RIMMANDRAKE_EXPLORE_IGNITION_FIRE_SMOKE_GAS_MOD_DIVERGENT_WITH_HIM: Use GPT to critique, improve and review our plans as you go.
- decision:finding:RIMMANDRAKE_BRING_IGNITION_EXPLORATION_TO_HIM_THEN_NARROW_TOGETHER: I think we already did work on Ignition did we not?
- decision:finding:RIMMANDRAKE_PROVE_IGNITION_ENGINE_OFFLINE_IN_PICTURES_BEFORE_ANY_CSHARP: Is there some design work we could do in the meantime perhaps? Like for Ignition, or is its 0.1.0 locked in already?
- decision:finding:RIMMANDRAKE_CENSUS_EVERY_SMOKE_WIND_GAS_MENTION_IGNITION_ABSORBS_THEM: We also need to absorb ALL the many smoke, wind, and gas mentions throughout the other biomes and mods. That's a big part of this mod too... explosive knockback for example.
- decision:finding:RIMMANDRAKE_LOOK_AT_IGNITION_ENGINE_PICK_IMAGES_THEN_BRING_HIM_THE_PICKS: Engine → Moving edge + plumes (Recommended); Long embers → Only in a visible extreme
- decision:finding:RIMMANDRAKE_DESIGN_EMBER_EXTREME_SIGN_AND_SWEEP_ITS_WINDOW: That was some beautiful simulating you did. Well done. Keep that simulation.
- decision:finding:RIMMANDRAKE_READ_IGNITION_ABSORB_CENSUS_THEN_BRING_HIM_ITS_FORKS: 4) Explosive Knockback keeps what it has, but anything about smoke or lingering effects in the air go to Ignition (as well as lighting things on fire after a hot explosion washes past, unlike now) 5) If fierce fire is against a wall, the wall should begin to significantly heat up.
- decision:finding:RIMMANDRAKE_REDESIGN_EMBERS_AS_ALWAYS_ON_PHYSICS_NO_THRESHOLD: I support any graphics that "tell the story." We don't need letters for players to realize a dangerous-looking fire... is dangerous.
- decision:q:rimmandrake-select-ignition-first-version-ideas-dependencies-first: What about the other optional, exciting brainstorm ideas to put into Ignition? We had a bunch of them. Perhaps it's time to select more of them to put in, either first version, or later? Certainly we need in the first version to put in everything OTHER mods need to function, for dependency. Explosive Knockback and Pyrelands are actually waiting for this right now.
- decision:finding:RIMMANDRAKE_DESIGN_IGNITION_FIRST_VERSION_FULL_DESIGNER_PASS_IN_CODEX: Don't care who lit it (though we need the functionality later for animals at the terminator who stomp on people who light fires... · It was always strange the wind in Rimworld was so laminar. · HEAT SHIMMER is amazing, must have! · I don't get that one. · On our world, it should mostly be in one direction but with a temper, and big fires make their own wind and weather as well.
- decision:finding:RIMMANDRAKE_ENACT_ALL_HOLDS_OFF_AT_RESET_ONLY_IGNITION_ADVANCES: Once the system account restores (it does this first), we can switch to it and then all holds are off. One mod at a time at first, but otherwise keep no holds. We have a very cluttered field of what's allowed and not allowed. ONLY one mod first (Ignition), no other game content (art exempted). But all pipeline work, all platforms, including game access. Pushback if needed.

## Open questions (0)

## Bars (28)
- bar:ash [locked] verdict none: experience bar from tree.json, proves at stage 6
- bar:ash_storm [locked] verdict none: locked for 0.2.0 in version/locked_bars.json (record 2 of 2026-12-06T08:44:04Z): inventory bar, from record.json, proves at stage 6
- bar:black [locked] verdict none: experience bar from tree.json, proves at stage 6
- bar:blast [locked] verdict none: experience bar from tree.json, proves at stage 6
- bar:blast_show_smoke [locked] verdict none: locked for 0.2.0 in version/locked_bars.json (record 2 of 2026-12-06T08:44:04Z): inventory bar, from record.json, proves at stage 6
- bar:blast_show_soot_on_pawns [locked] verdict none: locked for 0.2.0 in version/locked_bars.json (record 2 of 2026-12-06T08:44:04Z): inventory bar, from record.json, proves at stage 6
- bar:blast_show_soot_on_things [locked] verdict none: locked for 0.2.0 in version/locked_bars.json (record 2 of 2026-12-06T08:44:04Z): inventory bar, from record.json, proves at stage 6
- bar:breathing [locked] verdict none: experience bar from tree.json, proves at stage 6
- bar:cover [locked] verdict none: experience bar from tree.json, proves at stage 6
- bar:each_effect_once [locked] verdict none: locked for 0.2.0 in version/locked_bars.json (record 2 of 2026-12-06T08:44:04Z): inventory bar, from record.json, proves at stage 6
- bar:ember_look [locked] verdict none: locked for 0.2.0 in version/locked_bars.json (record 3 of 2026-12-15T22:38:11Z)
- bar:embers [locked] verdict none: experience bar from tree.json, proves at stage 6
- bar:fan [locked] verdict none: experience bar from tree.json, proves at stage 6
- bar:fire_edge [locked] verdict none: experience bar from tree.json, proves at stage 6
- bar:fire_orders [locked] verdict none: experience bar from tree.json, proves at stage 6
- bar:fire_sense [locked] verdict none: locked for 0.2.0 in version/locked_bars.json (record 2 of 2026-12-06T08:44:04Z): inventory bar, from record.json, proves at stage 6
- bar:fire_start_mark [locked] verdict none: locked for 0.2.0 in version/locked_bars.json (record 2 of 2026-12-06T08:44:04Z): inventory bar, from record.json, proves at stage 6
- bar:fire_weather [locked] verdict none: experience bar from tree.json, proves at stage 6
- bar:foam_path_through_fire [locked] verdict none: locked for 0.2.0 in version/locked_bars.json (record 2 of 2026-12-06T08:44:04Z): inventory bar, from record.json, proves at stage 6
- bar:hot_wall [locked] verdict none: experience bar from tree.json, proves at stage 6
- bar:incoming_fire_from_upwind [locked] verdict none: locked for 0.2.0 in version/locked_bars.json (record 2 of 2026-12-06T08:44:04Z): inventory bar, from record.json, proves at stage 6
- bar:plumes [locked] verdict none: experience bar from tree.json, proves at stage 6
- bar:red_sun [locked] verdict none: experience bar from tree.json, proves at stage 6
- bar:settings [locked] verdict none: experience bar from tree.json, proves at stage 6
- bar:shelter [locked] verdict none: experience bar from tree.json, proves at stage 6
- bar:shimmer [locked] verdict none: experience bar from tree.json, proves at stage 6
- bar:turning_wind [locked] verdict none: experience bar from tree.json, proves at stage 6
- bar:whole_fire [locked] verdict none: walk bar from tree.json, proves at stage 8

spend recorded: USD 0.00, 0 tokens

## Closed findings (9)
- finding:RIMMANDRAKE_CARRY_FIVE_IGNITION_FORK_RULINGS_INTO_EVERY_HOME verified 0398ae24dce363e7c28c76cc3ad8bc2ab986acf5
- finding:RIMMANDRAKE_DESIGN_EMBER_EXTREME_SIGN_AND_SWEEP_ITS_WINDOW verified 6bc5c8a1277798f08382712762ac25f85d6e4923
- finding:RIMMANDRAKE_DESIGN_IGNITION_FIRST_VERSION_FULL_DESIGNER_PASS_IN_CODEX verified 1099476c83944cf03b5f2269402b600e344de101
- finding:RIMMANDRAKE_EXPLORE_IGNITION_FIRE_SMOKE_GAS_MOD_DIVERGENT_WITH_HIM verified f545567caf91092148b89517205b79ada8b0828c
- finding:RIMMANDRAKE_LOOK_AT_IGNITION_ENGINE_PICK_IMAGES_THEN_BRING_HIM_THE_PICKS withdrawn (reading) 6ac0fd7e42
- finding:RIMMANDRAKE_PROVE_IGNITION_ENGINE_OFFLINE_IN_PICTURES_BEFORE_ANY_CSHARP verified a2a3ff63c3c116e9767949a253d4c29761600e32
- finding:RIMMANDRAKE_READ_IGNITION_ABSORB_CENSUS_THEN_BRING_HIM_ITS_FORKS withdrawn (reading) df2ce66fa6
- finding:RIMMANDRAKE_REDESIGN_EMBERS_AS_ALWAYS_ON_PHYSICS_NO_THRESHOLD verified 8044086a32a37323ac215ebb161444db59e0c4d4
- finding:RIMMANDRAKE_WRITE_IGNITION_SCOPE_MENU_FLOOR_THEN_EVERY_IDEA verified 4592166d8055bedde64369b965f03876b5a47489

## Left out
- notes: 1, never printed here (`modledger.py find --mod Ignition <words>`)
- the full history: 366 events (views/history.md; never read whole)

cursor: t=2026-12-17T02:44:22Z.1797475462892573384 (modledger.py since --mod Ignition t=2026-12-17T02:44:22Z.1797475462892573384 prints what changed after this packet)
