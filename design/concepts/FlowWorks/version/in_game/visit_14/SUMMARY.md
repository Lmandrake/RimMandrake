# FlowWorks 0.1.0, in-game acceptance visit 14 (ArchBig, Archmagi)

Driver: detached BENCH run, item RIMMANDRAKE_DRIVE_FLOWWORKS_IN_GAME_ACCEPTANCE_VISIT_FOURTEEN. Started 2026-11-28 5:47 PM PST.

## Progress

- 17:51 PST: item claimed, bridge on ArchBig taken. 20 checks already read PASS on Steve1 (testq, mod_sha 5d68be6e66);
  9 Steve1 chain readings are COULD NOT LOOK. FlowWorks source on main is dabe3e0b12 (64 commits after 5d68be6e66).
  Next: deploy dabe3e0b12 on the small list, then `build_match.py check` names the rows to run again.
- 17:55 PST: build_match: 0 of the Steve1 rows count, 40 to run. All 40 run here on ArchBig, flowworks_list (21 mods).
- 18:05 PST: sc_sluice FAIL twice on dabe3e0b12 (water past a shut sluice in an east-west canal). Cause, measured: the sluice
  kept Rot North (seals its north edge) until the camera drew it, then turned East. MOD fix 0d9afb2923: SealPanel reads
  DoorUtility.DoorRotationAt. Redeployed, ArchBig restarted; sc_sluice PASS 6/6 on 0d9afb2923.
- 18:25 PST: sc_pit_reads UNMEASURED: its own declared Pirate arrived beside Pyrelands' one-time ThreatSmall letter "No water
  here" (dry calm site), and clockgate refused to resume. HARNESS repair in extension_proof.py (SITE_NOISE expected
  disturbance; offline selftest_extension_proof_site_letter.py red then green). Live: real build PASS 7/7; planted
  superdeepCaptureEnabled off: pit_captures_hostile FAIL 0/3.
- 18:34 PST: sc_canal_fire FAIL: the burned-out tar run leaves no ash. Cause, measured by one change: Pyrelands'
  Patch_FilthMaker_NoAshOnAsh refuses Filth_Ash on non-floor ground of any sandstorm-free map; pyrelandsEnabled off: ash 6,
  PASS. Filed RIMMANDRAKE_KEEP_VANILLA_ASH_OFF_ONLY_PYRELANDS_GROUND (other-mod).
- 18:44 PST: 12 concept scenes PASS on 0d9afb2923 (fill_front, one_surface, trench_cover_pawns, toss_flame, geyser_tub,
  islands_walker, coating_wash, source_draws, source_refills, walk_reload, walk_switch, walk_second_order).
