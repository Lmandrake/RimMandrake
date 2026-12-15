# BENCH_REBOOT_HANDOFF_202612150644 — READ FIRST on wake

Follows `BENCH_REBOOT_HANDOFF_202612141820`. Everything below is committed and pushed unless a
line says otherwise. **Game and bridge state is the last section — read it
before touching the game.**

## The one thing to carry forward

<!-- The single most important thing learned. Not a list — the thing that would cost the next seat hours if it had to rediscover it. If nothing qualifies, write 'nothing this wave' and mean it. -->
A live scene's PASS or FAIL is not yet a fact about the mod. Measured in his sitting of 2026-12-14 on ArchBig (Direct Sun): the same build failed `scene_sun_by_height` 1 run in 9, the crown scene failed in the afternoon and passed in the evening (a fresh random map each run), every claim passed while the drawn shadow pointed away from the mod's shade, the keeper saves held nothing of their scenes, and 93% of a 19-minute run was the game paused under our own polling. Run a scene by itself and repeat it (37 s alone against 19 min through `range_live.py rehearse`) before you believe or act on one verdict.

## What the owner should see

<!-- Findings that need HIS eye or HIS decision: a number nobody ruled on, a mod that vanished from his list, a change he can veto. Say what you shipped deliberately with a flag raised. Empty is a legitimate answer. -->
- His two design picks by card (10:17 PM PST 2026-12-14) for Direct Sun's next version: shade dims the cell (the game's own lit % drops in shade), and drawn shadows of ordinary things follow the fixed sun. They are on `RIMMANDRAKE_DIRECT_SUN_FROM_HIS_DEBUG_SITTING_OF_2026_12`; next-version scope is his design pick, bring it to him as design questions.
- He did not rule whether a wasteful live run blocks the mod's stage or is only marked and repaired; the Conductor leaned to mark and repair and briefed the enforcer so.
- He did not answer whether to count the art rows that wait on him or drop the art pick grid.
- By his card the ticket launcher (`family:list_dispatch`) is ON; the eight other launcher families and every mod stay off by his order of 11:51 AM 2026-12-14.
- The tip check was never moved to SteveDesktop; he believed it had been. The line `RIMMANDRAKE_MOVE_THE_TIP_CHECK_TO_STEVEDESKTOP_AND_MAKE` is open with no run.
- `rimflow said switch on|off --why "..."` is the one switch of the binding of his words; it reads ON on Archmagi and nobody has set it OFF in the live store.

## What is half-done, and where it stops

<!-- Anything left mid-flight, one bullet each: `- ITEM_ID -- state; NEXT: <one imperative action>`. A pointer without a ledger item id does not survive a seat change, and a pointer without a NEXT: measured ~0% pickup. An item in `doing` with no line here is a trap for the next seat. The Conductor's pointers each cite an open owed id too: file the act first (`rimflow file <ID> --for BENCH --kind owed --caused-by <item>` with what wakes it: --wait-until, --effect or --wakes <unit>.timer|SHOW|HIS), then cite it on the line; --check runs `owed.py check-pointers`. -->
<!-- These are the items you started this window and did not
     close. Say what state each is in and ONE imperative NEXT:
     action, or close/block it. --check refuses while any is
     unaccounted for or lacks a NEXT:, so deleting a line here
     is not a way past it. -->
- `RIMMANDRAKE_FIX_SWITCH_STUB_MASKS_NULL_AT_LOAD` -- a Sonnet worker runs it (unit rm-detached-bench-rimmandrake-fix-switch-stub-masks-null-a-1797310073, on SteveDesktop, launched with --ordered-fix); owed `RIMMANDRAKE_READ_THE_SWITCH_NULL_FIX_WORKER_END_AND_CLOSE`; NEXT: read the worker's end message when it wakes the window, see its live proof (0 new errors at load of GSS_SITTING_1_workshop_floor_and_looks_switch_light) and close the item with its sha.


Line RIMMANDRAKE_DIRECT_SUN_HERD_WATCH_ONE_CLOCK_RUN_WITH_RECORDED: worker 1797316029 running on SteveDesktop. Then: read its end message and its before and after wall times, then close the line with its sha.

Line RIMMANDRAKE_DEEP_CHECK_OF_LIVE_TEST_CODE_FOR_WASTED_TIME: worker 1797316676 running on SteveDesktop, bound to his words of 10:35 PM. Then: read its ranked table and see one planted fault refused at ./publish, then report it to him.

Line RIMMANDRAKE_A_STANDING_SAVED_MAP_PER_LIVE_SCENE_AND_A: worker 1797316779 running on SteveDesktop. Then: read its table of keeper saves by answer per mod and its Direct Sun answer, then bring him any design question it names.

Line RIMMANDRAKE_WALK_EVERY_LIVE_SCENE_OF_LEANING_SCRUB_AS_THE: Test Pilot run 1797316933 running, bound to his words of 10:40 PM. Then: read design/RimMandrake/scene_walk_LeaningScrub_2026-12-15.md when it lands and bring him each capture and question that needs his eye.

Line RIMMANDRAKE_DIRECT_SUN_FROM_HIS_DEBUG_SITTING_OF_2026_12: his three findings and two picks recorded, nothing started. Then: start one worker with --ordered-fix on the crown test's 0.99 canopy demand for a leafless snagroot, and file the two picks as Direct Sun next-version scope questions for him.

Line RIMMANDRAKE_DECIDE_EACH_OPEN_DIRECT_LINE_OF_THE_CONDUCTOR: not started. Then: run `rimflow direct triage` and close or start each never-run line, most valuable first, from the tie-or-release worker's list in the Conductor log of 7:06 PM PST 2026-12-14.

Line RIMMANDRAKE_DECIDE_FROM_JUDGE_PEDANTRY_SCAN_2026_12_14_MD: not started. Then: read design/RimMandrake/judge_pedantry_scan_2026-12-14.md and decide each of the 20 NEITHER verdicts.

Line RIMMANDRAKE_A_TWICE_MALFORMED_JUDGE_ALERTS_THE_CONDUCTOR_AT: landed 06b60df20149, open for one fresh read. Then: run `fresh_reader.py read --ordered "<why>" --fix 06b60df20149` on LeaningScrub/vine_crown_owner.py and GimmeSomeSlack/live_probes/master_switch_live.py, then direct close with 06b60df20149.

Line RIMMANDRAKE_COMPARE_LIVE_SCENES_AT_SPEED_1_AND_AT_THE: worker 1797299122 holds ArchSmall since 7:59 PM PST (Utility Creatures at speed 1 and fastest). Then: peek at it with `run_peek.py show` and read whether its 5-hour run still does work.


## Traps learned

<!-- Instruments that lied, silent failures, commands that ate their own input. ONE line each, ending with where it now lives -- file it with `lessons.py add` the moment it is learned, then cite `(filed: lessons)` or `(see: <item/doc>)`. Never re-explain a trap that is already recorded somewhere durable. -->
- The bridge call journal `D:\ClaudeWork\rimmandrake\scratch\bridge_calls.jsonl` rotates at 20 MB to `.jsonl.1`; a run's start can be in neither file, so a "gap before the first call" may be the rotation (filed: lessons 20261215T053002Z-BENCH-bridge-call-journal).
- `fresh_reader.py read` can seal, land its repair and then exit 2 with "a test gap must stay unflagged"; the sealed record and the repair commit are the truth (filed: lessons, already held).
- A worker that touches a switched-off mod cannot run its own fresh read unless the launch carries `--ordered-fix` (filed: lessons, already held; machinery fix on line `RIMMANDRAKE_MAKE_DETACHED_HELPER_PY_LAUNCH_FROM_THE_CONDUCTOR`).
- A keeper save named for a scene can hold nothing of the scene (filed: lessons 20261215T063254Z-BENCH-keeper-save-named-for-scene-can).
- `range_live.py rehearse` and `visit` refuse a game held for his walk and take no `--with-owner`; the Conductor lifted `pipe off game:` for the one run (filed: lessons).

## Closed since the last handoff (18)

- `RIMMANDRAKE_CENSUS_EVERY_PROSE_RULE_AGAINST_THE_PROGRAM_THAT` — d406035d0b6dc4e944b726caf339dc07a035ebf2
- `RIMMANDRAKE_TIE_OR_RELEASE_EACH_UNBOUND_ENTRY_OF_HIS_WORDS` — 49d56d163d76
- `RIMMANDRAKE_BUILD_ONE_PYTHON_SWITCH_RIMFLOW_SAID_SWITCH_ON` — 49b049df5f81
- `RIMMANDRAKE_DIG_DEEP_INTO_WRECKEDMACHINES_TWO_BLIND_LOOKS` — 3c48de8138
- `RIMMANDRAKE_REPAIR_THE_FLEET_BOARD_READING_OF_STEVEDESKTOP` — 3c48de81387b
- `RIMMANDRAKE_SKILL_CURATION_AFTER_THE_MOD_TESTING_LESSONS` — 5975a7783d72283fc5882762310d11cb2ef54a54
- `RIMMANDRAKE_FIND_HOW_A_DORMANT_MECHANOID_CLUSTER_PASSED` — a4bbbcf9d2164fb88fc1e04cac339998bfb85925
- `RIMMANDRAKE_STAGE_EVERY_LIVE_SCENE_OF_FLOWWORKS_AND_PYRELANDS` — 8d34c1eef2d254ce671e079808b6a0ead5210317
- `RIMMANDRAKE_FIX_TIP_CHECK_RED_FF8A9525` — a837e48dd2
- `RIMMANDRAKE_CLOSE_THE_GAPS_OF_THE_GIMME_SOME_SLACK_SITTING` — a76b98f97e
- `RIMMANDRAKE_STAGE_EVERY_LIVE_SCENE_OF_DIRECTSUN_AND` — 756490250a62
- `RIMMANDRAKE_FIX_TIP_CHECK_RED_FF8A9525` — 84cdeb1e85
- `RIMMANDRAKE_FIX_THE_IDENTITY_CHECK_OF_SAVED_FAMILY_LOOK_PY` — 07df7ab6c7
- `RIMMANDRAKE_FIX_TIP_CHECK_RED_FF8A9525` — 7f24979179
- `OPS_RESTART_UNSTICK_BENCH_YCVY_ZEXY` — d07ec8d699
- `RIMMANDRAKE_FIX_TIP_CHECK_RED_FF8A9525` — 748204e070
- `RIMMANDRAKE_DIRECT_SUN_RANGE_REHEARSE_SITS_PAUSED_96_OF_ITS` — 70ce5fde96
- `RIMMANDRAKE_FIX_TIP_CHECK_RED_FF8A9525` — 4b460855c7

## Filed and still open (10) — the next seat's queue

- `RIMMANDRAKE_DECIDE_FROM_JUDGE_PEDANTRY_SCAN_2026_12_14_MD` — Decide from judge_pedantry_scan_2026-12-14.md whether any of the 20 pedantic judge NOs is withdrawn
- `RIMMANDRAKE_DEPLOY_THE_COMPANION_WITH_JAWA_SITE_CENSUS_TO` — Deploy the companion with jawa/site_census to ArchBig, ArchSmall, Steve2 and Steve3, each when its game is next stopped (bridgetools/build.py --gm --a
- `RIMMANDRAKE_RESTAGE_ROUND_2_OF_THE_EXPLOSIVEKNOCKBACK_SITTING` — Restage round 2 of the ExplosiveKnockback sitting saves on the standing stage map RM_Stage_ExplosiveKnockback: all 35 round-2 keepers carry a sleeping
- `RIMMANDRAKE_FIX_SWITCH_STUB_MASKS_NULL_AT_LOAD` — Loading a save with a power switch logs a NullReferenceException from PublishSwitchMasks (MapMeshDirty before the map drawer's sections exist)
- `RIMMANDRAKE_FIND_THE_CAUSE_OF_THREE_FAULTS_OF_THE_LEANING` — Find the cause of three faults of the Leaning Scrub staging run of 2026-12-14 (page design/RimMandrake/scene_sitting_LeaningScrub_2026-12-14.md): rang
- `RIMMANDRAKE_MAKE_DETACHED_HELPER_PY_LAUNCH_FROM_THE_CONDUCTOR` — Make detached_helper.py launch from the Conductor window say at launch when the brief names files of a switched-off mod and no --ordered-fix is given 
- `RIMMANDRAKE_DIRECT_SUN_HERD_WATCH_ONE_CLOCK_RUN_WITH_RECORDED` — Direct Sun herd watch: one clock run with recorded tracks instead of 690 stop-and-read runs of 30 ticks
- `RIMMANDRAKE_DEEP_CHECK_OF_LIVE_TEST_CODE_FOR_WASTED_TIME` — Deep check of live-test code for wasted time, pauses and long clock advances, and the program that refuses them
- `RIMMANDRAKE_A_STANDING_SAVED_MAP_PER_LIVE_SCENE_AND_A` — A standing saved map per live scene and a program that proves each save holds its scene
- `RIMMANDRAKE_WALK_EVERY_LIVE_SCENE_OF_LEANING_SCRUB_AS_THE` — Walk every live scene of Leaning Scrub as the Direct Sun sitting was walked: alone, repeated, timed, map and picture against the numbers

## Commits

```
d4aad4fdce ledger: his words of the 2026-12-14 debug sitting on their items; Direct Sun sitting line prose
1a05c7a93e outside-reviewer: log PREFLIGHT on Archmagi (all kinds 1-5 clear)
56cee91712 ledger: DISPATCHER notes (1)
316f5b0aca seat_dirt: land 1 safe path(s) left in the role clone Operations (conversation records, appended ledger lines, filed item prose, settled concept folders)
1f7f160a12 ledger: BENCH role run (role clone Operations)
1b8c3472ac said: 1 event(s) of his words from Archmagi (said.py lander)
fe8b758e47 ledger: RIMMANDRAKE_FIX_TIP_CHECK_RED_FF8A9525 raise
b5992cb499 ledger: RIMMANDRAKE_FIX_TIP_CHECK_RED_FF8A9525 note
ea2393bbd3 ledger: RIMMANDRAKE_WALK_EVERY_LIVE_SCENE_OF_LEANING_SCRUB_AS_THE direct
e0b9889ced ledger: RIMMANDRAKE_FIX_TIP_CHECK_RED_691F2E98 note
9681b01293 control: acts export, 1068 act(s) to rev 1068, with the whole copy
b4c09fb7f3 ledger: DISPATCHER notes (1)
8824473fbc said: 1 event(s) of his words from Archmagi (said.py lander)
5be79cac6c ledger: ops_watch alarm(s) OPS_WORKER_CLONE_POOL_RESTORE_HMOQ_PBAL, OPS_RIMWORLD_VERSION_OFF_RESTORE_WZOJ
4b72b7bea9 said: 1 event(s) of his words from Archmagi (said.py lander)
f3a4404ff9 ledger: RIMMANDRAKE_A_STANDING_SAVED_MAP_PER_LIVE_SCENE_AND_A direct
1411717f59 said: 1 event(s) of his words from Archmagi (said.py lander)
37d0da8dd7 said: 1 event(s) of his words from Archmagi (said.py lander)
2635ad0664 ledger: RIMMANDRAKE_DEEP_CHECK_OF_LIVE_TEST_CODE_FOR_WASTED_TIME direct
0e9eb63a99 said: 1 event(s) of his words from Archmagi (said.py lander)
... 202 more: git log --oneline c734e0c4e9..HEAD
```

## Game / bridge / tree state at wrap

- running   : RUNNING   (RimWorld running, bridge did not answer)
- recorded  : DOWN  → corrected to LOADING, measured now
- Bridge: ArchBig: FREE
- Bridge: ArchSmall: HELD by BENCH since 19:59 PST (165 min), for: RIMMANDRAKE_COMPARE_LIVE_SCENES_AT_SPEED_1_AND_AT_THE: UtilityCreatures scenes at speed 1 and the fastest speed [holder process pid 3957923 alive]

Working tree clean apart from untracked `Transient/`.

