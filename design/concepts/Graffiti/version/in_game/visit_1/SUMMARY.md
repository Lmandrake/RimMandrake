# Graffiti 0.1.0 in-game acceptance, visit 1

Unit: rm-detached-bench-rimmandrake-drive-graffiti-in-game-accep-1796544344 (item RIMMANDRAKE_DRIVE_GRAFFITI_IN_GAME_ACCEPTANCE_VISIT_ONE). Game: ArchBig. Tier: graffiti_solo.

## Progress
- 00:10 PST: bridge on ArchBig taken; skeleton written; deploy and list swap next.
- 00:20 PST: list graffiti_solo written (12 mods), game-repair ok (nothing to deploy), ArchBig up; running dn_spree_corridor (6 chains) through modcheck.
- 00:30 PST: dn_spree_corridor run (Graffiti_20261206T082032Z), dn_gallery_and_devout run (Graffiti_20261206T082819Z). dn_social_wall next.
- 00:45 PST: pass done (5 modcheck runs, one game, ticks 0..101k): sheets Transient/modcheck/Graffiti_20261206T0820 / 0828 / 0833 / 0836 / 0839. Diagnosis so far: (a) six chains order RM_Graffiti_Vandal, which is not designatorEligible: the brush rightly refuses (SITE); (b) HeldExit stages raiders north of the wall, the hidden face, radius 6 reaches no front face (SITE, probe C#); (c) spree_wall vanishes the starting colonists, later chains on that map find no anchor (HARNESS); (d) all five runs share one game: classic mode left on by the settings chain voids the ideo reload site (HARNESS).
- 01:02 PST: the 31 pass rows recorded (maturation.py visit-row; identity on graffiti_solo, mod_sha f87f4dfef3a, mod_hash 0742ae21..). Digests in pass1/. Repairs follow in one batch: plain orderable mark for orders, walk orders by thing id, HeldExit south of the room, CleanSetup spacing, sigil probe reads the painted copy and the drip frame's faith colour, NetBeauty on the stat's grid (MOD), Recruit falls back to the map's middle, a fresh quicktest per chain.
