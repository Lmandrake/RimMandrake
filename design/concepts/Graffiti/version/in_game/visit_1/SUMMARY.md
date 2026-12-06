# Graffiti 0.1.0 in-game acceptance, visit 1

Unit: rm-detached-bench-rimmandrake-drive-graffiti-in-game-accep-1796544344 (item RIMMANDRAKE_DRIVE_GRAFFITI_IN_GAME_ACCEPTANCE_VISIT_ONE). Game: ArchBig. Tier: graffiti_solo.

## Progress
- 00:10 PST: bridge on ArchBig taken; skeleton written; deploy and list swap next.
- 00:20 PST: list graffiti_solo written (12 mods), game-repair ok (nothing to deploy), ArchBig up; running dn_spree_corridor (6 chains) through modcheck.
- 00:30 PST: dn_spree_corridor run (Graffiti_20261206T082032Z), dn_gallery_and_devout run (Graffiti_20261206T082819Z). dn_social_wall next.
- 00:45 PST: pass done (5 modcheck runs, one game, ticks 0..101k): sheets Transient/modcheck/Graffiti_20261206T0820 / 0828 / 0833 / 0836 / 0839. Diagnosis so far: (a) six chains order RM_Graffiti_Vandal, which is not designatorEligible: the brush rightly refuses (SITE); (b) HeldExit stages raiders north of the wall, the hidden face, radius 6 reaches no front face (SITE, probe C#); (c) spree_wall vanishes the starting colonists, later chains on that map find no anchor (HARNESS); (d) all five runs share one game: classic mode left on by the settings chain voids the ideo reload site (HARNESS).
- 01:02 PST: the 31 pass rows recorded (maturation.py visit-row; identity on graffiti_solo, mod_sha f87f4dfef3a, mod_hash 0742ae21..). Digests in pass1/. Repairs follow in one batch: plain orderable mark for orders, walk orders by thing id, HeldExit south of the room, CleanSetup spacing, sigil probe reads the painted copy and the drip frame's faith colour, NetBeauty on the stat's grid (MOD), Recruit falls back to the map's middle, a fresh quicktest per chain.
- 02:45 PST: round 1 repairs published 774e9fa7e0 (merged with the share run's 4a7f14c597), round 2 f5ac4d914c (two MOD fixes: player orders refused when overlapping, visitor line records the applied goodwill; scene/check repairs). Deployed on ArchBig; rerunning every unpassed chain on fresh per-chain maps.
- 04:35 PST: final run of all 31 checks on 9f730b4f70 (each chain on a fresh map), rows recorded; 12 early rows classed; lessons filed.

## What ran

- Pass 1 (00:20-00:40 PST, build f87f4dfef3a, one map for all chains): 4 SUCCESS, 1 MOD FAILURE, 22 APPARATUS FAULT, 1 COULD NOT LOOK, 3 UNRESOLVED (rows 1-31 of rows.jsonl, digests in pass1/).
- Repairs in three rounds, each published and deployed on ArchBig: 774e9fa7e0, f5ac4d914c, 9f730b4f70 (merged with the share run's 4a7f14c597).
- Final run (03:28-04:23 PST, build 9f730b4f70, mod_hash bfd88177..): 16 PASS rows, 2 COULD NOT LOOK, 13 not passed (digests in final/).
- A share run on ArchSmall (unit rm-detached-bench-rimmandrake-drive-graffiti-in-game-visit-1796548215) wrote its own rows for visit_orders, breach_pick_read, H1 and nine more.

## What failed and what was done

- MOD, fixed in the sitting: sc_beauty_pair (NetBeauty on the Beauty stat's grid; red on f87f4dfef3a, green on 9f730b4f70), sc_player_orders (the designator refuses an order whose mark would overlap a pending one; red painted 1 of 3 on 774e9fa7e0, green 3 of 3 with adjacentRefused True on 9f730b4f70). Fresh reader owed: the steward run (fix_reviews.jsonl).
- MOD, not fixed: sc_breach_pick_read (BreachBiasHook keeps vanilla's path-relative eligibility; RIMMANDRAKE_WIDEN_GRAFFITI_BREACH_LURE_OFF_PATH_WALL_NEVER_PICKED).
- Scene and check repairs (SITE/HARNESS): orders of an unorderable Vandal; walk orders by nickname refused; HeldExit raiders on the hidden face, then a room with no door; CleanSetup marks over each other; the stale sigil probe; _reload's size key; craft bands re-rolled; ProbeWallFaces with no argument; expected mental states by id; the reread m3 on a hidden face; the weathered twin's finder; log reads after a sentinel; goodwill compared with the applied change. Planted FAIL readings for these are owed, so the exit counts none of them yet.
- Not passed on the final build: sc_own_fun, sc_spree_corridor, sc_mockery, sc_settings, sc_visit_orders, sc_tribute_memorial, sc_answer_wall (controls spoiled by the cast's own free painting, or a hold spot that a fought painter could not reach); sc_raid_retaken, sc_weathered_raid_mark, sc_pressure_points_read, sc_fight_giver, sc_reread_clock, sc_marks_survive_reload (UNRESOLVED, each with its reading on its row).

## Owed cases

- Blind cycle 2 Problems: ugliness read (beauty_pair PASS on 9f730b4f70), weather caller roof (weathered_raid_mark UNRESOLVED), tribute rival band (tribute's rival scoffs PASS on 9f730b4f70; its control not staged).
- Lane 1 unsettled rows: art reading (gallery, variety: judge owed); sigil icon (PASS); spree live marks (spree_wall PASS); player orders (PASS); paint dies with wall (PASS); weather permanent (UNRESOLVED); visit once per mark (visitors PASS); reread opinion once (UNRESOLVED); fights restrictions (UNRESOLVED); temper live (PASS); raid live (exit_tag, hostile_thought, going_over PASS; retaken, pressure, weathered UNRESOLVED); standalone reload (H1 PASS, settings 17/18, breach FAIL); soak and walk (mood PASS, marks_survive_reload UNRESOLVED, visit_orders control spoiled); social live (mockery, tribute, answer, fight, own_fun not all green).
- Road back (unrun.jsonl): sc_raider_pressure and sc_lived_in_soak not run in this visit.
- Early rows: all 12 UNRESOLVED rows classed (10 APPARATUS FAULT, 2 MOD FAILURE).

## Continuation 1 (unit rm-detached-bench-rimmandrake-drive-graffiti-in-game-accep-1796560643, 2026-12-06 04:40-10:20 PST, ArchBig, graffiti_solo)

What ran: the breach MOD fix, seven rounds of scene and check repairs, every check on the real build, and three planted builds. Rows 78-108 of rows.jsonl; digests in cont/.

- MOD, fixed in the sitting: sc_breach_pick_read. Vanilla's breach path is one A* path; FindBuildingToBreach takes only buildings on it and breachers fire only from its walk corridor, so a glyph on an off-path wall was never picked. Dropping vanilla's path gate alone read 0 of 10 (no firing cell). Fix 32c1425ef5: a CreateBreachPath postfix adds a path from the raid's start to the lured wall. Repaired check (two grids with one Perlin seed, rooms rebuilt first: the no-glyph control threw in vanilla SetupOffsetGrid): red on the parent hook 9 of 10 reads not beside the glyph, green 10 of 10 and the control plain. Item RIMMANDRAKE_WIDEN_GRAFFITI_BREACH_LURE_OFF_PATH_WALL_NEVER_PICKED closed. Fresh reader of 32c1425ef5 is the steward's (fix_reviews.jsonl).
- Scene and check faults found and repaired (SITE/HARNESS; commits c259963ee1, 7e84e2f175, fcd9cec491, a53174c669, 2de1a76f4c, 2937addabf):
  - vanilla AutoUndrafter frees a drafted pawn after 10000 ticks of waiting, and a clock jump leaves held pawns jobless: every 'held' pawn of a long scene went free (walked off its spot, read marks across the map, painted, scrubbed the weathered twin). validation.py _keep_holds gives each idle held pawn an ordered Wait before 5000 ticks pile up and after each jump;
  - the quicktest's own colonists joy-painted control walls: _site_start takes every mark off, scenes hold free colonists (_hold_free_painters), painters are held between orders;
  - Home covered only the proof room and its south band: exit tags on side walls stood outside Home and the mod rightly did not count them (claim and pressure read 0 with a mark standing);
  - long waits outlived unroofed marks (the pressure flip, the one-mark control);
  - _prep_site after the held exit took the tagged walls (marks_survive_reload);
  - jawa/pawn_get carries no job, so _scrub_one never saw a scrubber;
  - undrafting runs the think tree at once and the answer giver postpones the grudge: the Give probe now asks with the grudge due and names each gate;
  - a pressure run that failed in sooner mode left the setting for every later chain (restored through the session);
  - forced-piece cells beside a mark (no bare room), a tribute ordered over another mark, a recruit with no paint urge, the sprayer still in its spree, the preflight run again mid-chain;
  - own_fun's painting-off control had no opportunity proof (it PASSED on a planted build): it now reads the giver's offer with painting on at each poll.
- Planted FAIL readings (row field repair.planted): build A (19 plants), B (8), C (5), patches in the agent scratch graffiti_v1c. Every repaired check FAILS on its plant: scrub_protection, temperament, mockery, visitors, weathered, pressure, spree_corridor, art_skill, H1, marks_survive_reload, settings, raid_retaken, tribute, sigil, mood (A); exit_tag, fight_giver, answer_wall, reread (B); wall_closeup, visit_orders, own_fun (C). Two plants did not reach their bar live and were replaced: the kernel SidePaintable (the brush's own OnFace gate refuses first) and the re-read guard alone (the visit cap absorbs it).
- Not passed on the real build:
  - sc_spree_corridor UNRESOLVED: the control corridor held 2 marks where one forced piece was ordered (every free colonist held); who painted the second is not traced.
  - sc_fight_giver UNRESOLVED: every giver read passes; the bounded run saw no confrontation in 30000 ticks after the free subject took its job.
  - sc_own_fun RANDOM MISS: the low-joy hand chose other recreation for 30000 ticks; the joy giver is one weighted pick, so the scene is in fact kind B (owed: its tag and budget in the test table).
  - sc_gallery, sc_spree_variety COULD NOT LOOK: captures taken, the naive judge owed (Graffiti has no version/judge_look_scenes.json yet).
- Not built: the labelled walk savegame with its grid key (Graffiti has no version/walk_stage.json yet), the early-look save, sc_raider_pressure and sc_lived_in_soak (unrun.jsonl).
- Form left for the steward: sc_beauty_pair's PASS rows carry the mod fix of 774e9fa7e0 whose green run exits 1 only for the chain's unjudged visual look (its deciding component PASS); the exit reader reads that as no green run. The fresh readers of 32c1425ef5 and f5ac4d914c are the steward's (fix_reviews.jsonl).
- CLASS OWED (note on the item): sc_spree_corridor and sc_fight_giver, with the evidence for each cause and the next step.
- Lessons filed: drafted holds auto-undraft (and after a clock jump), undraft runs the think tree at once, pawn_get has no job, a failed chain skips a setting restore.

## Exit
```
ingame_rows: {sc_spree_corridor: unmeasured, sc_spree_wall: pass, sc_spree_variety: unmeasured, sc_wall_closeup: pass, sc_gallery: unmeasured, sc_beauty_pair: pass, sc_art_skill: pass, sc_own_fun: unmeasured, sc_mockery: pass, sc_tribute_memorial: pass, sc_answer_wall: pass, sc_scrub_protection: pass, sc_sigil: pass, sc_player_orders: pass, sc_hostile_thought: pass, sc_raid_retaken: pass, sc_going_over: pass, sc_visitors: pass, sc_temperament: pass, sc_settings: pass, sc_wall_loss: pass, sc_weathered_raid_mark: pass, H1_IDEO_RELOAD: pass, sc_fight_giver: unmeasured, sc_reread_clock: pass, sc_mood_returns_to_zero: pass, sc_exit_tag_held_pawn: pass, sc_pressure_points_read: pass, sc_visit_orders: pass, sc_marks_survive_reload: pass, sc_breach_pick_read: pass}
strange_open: 0
savegame: none (the labelled walk savegame is not built; LEFT OPEN)
exit_met: false
```
