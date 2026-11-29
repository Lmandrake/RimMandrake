# Stuck work hunt, 2026-11-29

Item: `RIMMANDRAKE_HUNT_STUCK_WORK_AND_WRONG_WAITS_HE_ASKED_FOR_ALL`. The owner's order of about 12:12 AM PST
2026-11-29. Read between 12:19 AM and 12:50 AM PST on Archmagi. Each of the seven sources was read once.

## 1. The one line

Of the 146 rows of the ticket lane at 12:11 AM PST, 3 run and 142 do not. 9 of the 142 have no good reason, and the
Conductor filed the cause of all 9 earlier tonight. This hunt found one new cause, a spend defect that holds no ticket
today. It lies on the path of every mod run on SteveDesktop, and it is fixed.

## 2. Causes

| cause | event | tickets | what was done |
|---|---|---|---|
| A SteveDesktop run's spend read UNMEASURED on Archmagi, so the stage ceiling would charge each such run at its launch cap (USD 120) | All 84 SteveDesktop runs that finished in the 3 days to 12:30 AM PST read `cost_usd` UNMEASURED (`no result file (backfilled ...)`), and each host record held weighted_v2 `tokens` and a measured cost. SteveDesktop takes mod work from 12:10 AM PST (the DirectSun Designer run started there at 12:02 AM PST). | 0 held now; every mod run on SteveDesktop | Fixed, test first: `remote_live_status` copies the host's tokens and cost, and the 30-minute backfill repairs the 84 records from `host_end`. Page `design/specs/2026-11-29-remote-run-spend/boundary.md`. `943658365e`. |
| The steward waits alone on each of 7 SteveDesktop lane causes (`STEVE_LANE_UNSTICK_IDLE_*`, `_STALLED_*`) | 7 rows `blocked`, each "waiting for lane cause ... (a Work run is offered from 2)" | 7 | Filed tonight by the Conductor: `RIMMANDRAKE_JOIN_STEVE_LANE_IDLE_ITEMS_SEVEN_EACH_WAIT_ALONE` (a run is live on it). |
| Waits that name the Conductor wait for one window | `SEAT_BENCH_RENAME_WORD_OUTLIVED_ITS_WORKSHOP` routed to the Conductor with a recommended answer; `RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED` passed its date (2026-11-29); 5 owed acts of the Conductor read LATE (34 h, 14 h, 11 h, 10 h, 5 h) | 2 lane rows, 5 owed acts | Filed tonight by the Conductor: `RIMMANDRAKE_TAKE_CONDUCTOR_WAITS_BY_RUN_NOT_PARK_ON_ONE_WINDOW`. This run added the evidence there. It closed one owed act that was already done (`RIMMANDRAKE_FOLD_DIRECT_SUN_LOOK_RELEASE_SECOND_FIX_ONE_GAP`: `maturation_hands.py list --all` shows the act folded), and it wrote `OBVIOUS ANSWER:` notes on two more. |

Findings that fail test 1 (one line each, no ticket):

- The run-end note "left work no remote had ... NEXT: restore it from that bundle" is written on nearly every run. The
  bundles of the last 3 days hold only git-ignored queue views, or one FlowWorks mod-ledger `lease.renew` line and its
  regenerated views. No work waited on such a note.
- `mod:DirectSun` reads "OFF: fold the hand act ct_000302". The full text (ct_000303) says that DirectSun is design text
  only until its readiness list reads READY. That reason holds, and its Designer runs. Only the short form misleads.
- Five item switches (ct_000316 to ct_000320) read "until visit 14 starts", but visit 14 has run since 7:25 PM PST. The
  Conductor changed the end to "when visit 14 ends" (note of 5:49 PM PST, owed item
  `RIMMANDRAKE_READ_VISIT_FIRST_REPAIR_AND_LIFT_FIVE_SWITCHES`). The items are walk work, and they wait for the walk
  either way.
- At 7:50 AM PST 2026-11-27 an account switch killed 6 runs (exit 143). Four were relaunched and succeeded, the
  Wrecked Machines build was at its exit, and the Scrapper ticket is switched off until visit 14 ends. It has not
  happened again.
- 9 alarms fired 3 or more times in 7 days and also fired in the last 48 h. Each was closed with a class guard between
  11-28 00:52Z and 11-29 07:23Z, and none fired after its close. `rm-deadman` rechecks each one.

Rows that do not run, with a reason that holds:

| class | rows | reason |
|---|---|---|
| `off`: the owner's game work pause (2026-11-27 and 2026-11-28, two advancing mods) | 39 | his order |
| `off`: his holds of held mods (Graffiti, the biome mods, PyrelandsMechanics) | 12 | his holds |
| `off`: Wrecked Machines parked at its Stage 3 exit so that only two mods advance | 3 | his two-mod order (ct_000300) |
| `walk_wait`: FlowWorks next-version work, which waits for his walk of 0.1.0 after visit 14 | 39 | his act 3 comes next; visit 14 is live |
| `waiting`: dated waits, each with a trigger that still holds (a date, a run's end, a measurement) | 28 | dated; 6 of them name the Conductor and are in the cause row above |
| `mod_work`: tickets of mods with no pipeline run now (Wastes, LongShade, StarWarsRaces, MandrakePatches, ExplosiveKnockback next version, DirectSun) | 6 | his two-mod order; DirectSun has a live run |
| `routed` to the owner | 4 | his acts (below) |
| `routed` to the Conductor, with a ruling owed after a measurement (`RIMMANDRAKE_MOVE_STAGES_BY_PROGRAM_REVERSES_A_WRITTEN_NEVER`, 2026-12-04) | 1 | dated |
| `adopt_too_heavy`: `RIMMANDRAKE_CUTOVER_PILOT_MODS_TO_LEDGER_SAME_DAY` | 1 | the Conductor's study of 2026-11-29 decides the cutover (due today) |

The 180 homes that were not onboarded (source 2), by kind of home:

- 105 mod homes: by design, the old tickets of a mod join that mod's own bundle when the mod advances. They wait for
  his two-mod order and his holds.
- 48 homes with no home of their own (25 `cause:`, 23 `item:`): they are named for Shape 5 a day from 2026-12-02
  (`no_home_shape_from`, the Conductor's decision of 2026-11-26: the account room is short until the reset). The
  danger still holds. The system account reads 98% left, but at 2.2 points an hour it comes to its 5% line in about
  43 h (ESTIMATE, `./acct status` 12:39 AM PST), 40 h before its reset on Wed 2026-12-02 12:00 PM PST.
- 18 game homes: class `game` is off by his card of 2026-11-26 (game work waits for the repairs or the reset).
- 8 pipeline and machine homes: every old ticket of each is held by its own row (`left_out`).
- 1 home (`pipeline:maturation`) has a live bundle.

## 3. What waits for the owner

- His walk of FlowWorks 0.1.0 (act 3): after in-game visit 14 ends (live on ArchBig).
- His walk of ExplosiveKnockback (act 3): EK at `his_walk` since 2026-11-26 14:44Z.
- His look at Wrecked Machines as built, the keeper save on ArchSmall (act 3): `RIMMANDRAKE_STAGE_WRECKED_MACHINES_FIRST_LOOK_ONLY_ONE_BUILD_EVER_PLAYED`, to 2026-12-03.
- His look at DirectSun's design (act 3, theme and look): `RIMMANDRAKE_ADMIT_DIRECT_SUN_WITH_TREE_AND_MOUNTAIN_SHADE`.
- The joint flyer flight session (act 1): `FLYERFRAMES_PROVE_JOINT_SESSION`.
- The reseat of the D: NVMe on Archmagi (physical, his hands): `DDRIVE_NVME_REPAIR_RESEAT_NEXT_SITTING`.
- The droid quiz and audition (his ears): `RIMMANDRAKE_HEAR_DROID_NIGHT_QUIZ_THEN_AUDITION_CLAUDE_IS_DEAF`.
- Whether the fleet may draw the steven account down (his account, 2026-12-01): `RIMMANDRAKE_ASK_STEVEN_DRAWDOWN_TUESDAY_HE_DECIDES_THEN`.

His orders that hold work, one line each: the game work pause of 2026-11-27 and 2026-11-28 (two advancing mods); his
holds on Graffiti, Cauldron, Contagion, FeverWood, GelatinousSlime, LeaningScrub, Stillsand and PyrelandsMechanics;
the art hold of 9:47 AM PST 2026-11-27; the `game` onboarding class off (his card of 2026-11-26); the account lines.

## 4. What this hunt could not look at

- Steve1 and Steve2 directly: this run read only the test lane's records on Archmagi (`testq/done`, `testq/running`).
  Four jobs went to the lane from 12:10 AM PST (Pyrelands, TerminalBiomes, EnvironmentalHazards on Steve2, and
  RustCathedral, which is running). Only two job records of the 24 h to 12:40 AM PST name Steve2
  (`stevedesktop.b`). The others name no game, so the split between Steve1 and Steve2 is UNMEASURED.
- Why `RIMMANDRAKE_TELL_HIM_AT_FIFTEEN_LEFT_HE_HOLDS_RESET` is still open while the system account reads 98%: not
  looked at.
- The 1,030 queue items outside the lane, other than through the onboarding row.

## 5. Reading: a third advancing mod

- The spend defect (§2) lay on the path of any mod run on SteveDesktop. It is fixed, so a SteveDesktop run no longer
  charges a stage ceiling at its cap.
- The mod to add is **Wrecked Machines**. Its 0.1.0 met every Stage 3 exit test at 4:42 PM PST 2026-11-27, and it is
  parked only by the two-mod order. Its next stages (4 and 5, the blind challenge) are offline, so they need no game.
- One owed act lies on its later path: `RIMMANDRAKE_CLASS_REFURBISHED_SMELTER_STALL_SEEN_ONCE_NOT_AGAIN`. That
  UNRESOLVED run holds the pass of the scene `levels_do_their_work` at Stage 6. It does not stop Stages 4 and 5.
- Two costs go with the raise. The system account comes to its 5% line about 40 h before its reset at the current
  pace, and a third mod brings that line nearer. At 12:39 AM PST, `./acct status` refused a raise of load: Archmagi
  load was 27, over the 21 that 14 cores carry. SteveDesktop had 6 of its 6 run slots live.
- This is a recommendation. The raise is the Conductor's act on his order.

## 6. Shas

- Spend fix: `943658365e` (`detached_helper.py`, `selftest_remote_run_spend.py`, its page). The test was red on main
  for the reported reason (the backfill wrote UNMEASURED) and is green on the fix. `detached_helper.py` is FLAGGED, so
  no fresh reader is owed (`fresh_reader.py`). The blind machinery review is filed:
  `RIMMANDRAKE_FILE_NEW_MACHINERY_REVIEW_943658365E_BLIND`.
- Owed act closed as done: `RIMMANDRAKE_FOLD_DIRECT_SUN_LOOK_RELEASE_SECOND_FIX_ONE_GAP` (`0e9cbb90cf`).
- `OBVIOUS ANSWER:` notes: `SEAT_BENCH_RENAME_WORD_OUTLIVED_ITS_WORKSHOP` (drop step 3) and
  `RIMMANDRAKE_CLASS_REFURBISHED_SMELTER_STALL_SEEN_ONCE_NOT_AGAIN` (no hunt now; class at Stage 6).
- Evidence notes: `RIMMANDRAKE_RAISE_SPENT_STAGE_CEILING_FREE_GAME_SAT_IDLE`,
  `RIMMANDRAKE_TAKE_CONDUCTOR_WAITS_BY_RUN_NOT_PARK_ON_ONE_WINDOW`.
