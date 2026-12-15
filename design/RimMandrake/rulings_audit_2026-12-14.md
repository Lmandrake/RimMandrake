# Rulings audit, 2026-12-10 to 2026-12-14: what he said, what was done, what a window restart lost

He asked on 2026-12-14: "I want you to look at my rulings over the past four days. Then look to see if the items were
actually executed on and completed, whether they were filed as tickets or merely directly done, and whether any remain
outstanding tickets. I'm starting to worry that the conductor window rebooting interrupts work storage and executing and
loses key rulings that could have helped us."

The short answer: most of his orders were done, and the restarts did lose some. A restart rarely loses his words
outright. What it loses is the Conductor's promise to act on them. The Conductor parks an unfinished promise as a
"direct line marked mine". No program lists those lines, and of 10 such lines checked, 7 never appeared in a later
window's wake (MEASURED). Most of the orders that are not done sit there.

The full table, one row per order, ruling or question, is in `design/RimMandrake/rulings_audit_2026-12-14.tables.md`.

## Counts

Period: 2026-12-10 00:00 to 2026-12-14 17:13 PST, the Conductor window only.

| what | count | how known |
|---|---|---|
| messages he typed | 222 (34, 61, 55, 43, 29 by day) | MEASURED: seat_restart's own human-input classifier found 225; 3 of them are not his (2 fleet-launch prompts and 1 "[Request interrupted by user]" line) |
| rows (one per order, ruling or question; a long message gives several) | 292: 164 orders, 51 rulings, 62 questions, 15 other | MEASURED row count; the kind of each row is a reader's judgement (ESTIMATE) |
| orders and rulings | 215 | the same |
| messages whose words are on the ledger | 135 of 225; 90 have no ledger home (many are questions or chat) | MEASURED with the wake's own matching rule |
| how the 215 were handled | 105 by a ticket, 36 by a direct worker or line, 58 by the Conductor in its window, 10 as rule text only, 6 by no route | counted from the tables (ESTIMATE labels) |
| done, with evidence (a commit, a run, a closed item, a rule file) | 140 of 215 | the same |
| partly done | 39 | the same |
| filed and waiting | 8 | the same |
| not done | 5, and 2 more that were not recorded anywhere (both recorded today) | the same; each checked by hand |
| running now | 5 | the same |
| not checked by the readers | 16 | the same |
| orders lost or stalled at a window restart | 10: 2 never done, 5 never finished since 12-12, 3 done only because he asked again | checked by hand |
| rulings that were in no record, recorded today | 7 | MEASURED: no ledger, rule file or memory hit (two search shapes) |
| Conductor window restarts | 42: 21 at the hard 400k-token limit, 17 quiet restarts over 250k, 1 backstop, 3 fleet launch, boot or account switch | MEASURED from each window's first prompt; 44 wakes were read, because 2 windows that started on 12-09 also woke |

A window lived about 2.7 hours on average (ESTIMATE: 113 hours over 42 restarts).

## Orders not done or lost, newest first

"Mine" means the Conductor opened a direct line for itself (`rimflow direct open mine`). No lane starts a worker on such a
line, and no program lists it (see the next section). The list holds 19 entries: 5 not done, 2 lost at a restart
(orders 10 and 17), 6 filed and waiting, and 6 partly done. Each entry says what it would take to finish.

1. **12-14 4:45 PM: judging must ask "would a player care?"** It is filed and waiting as
   `RIMMANDRAKE_MAKE_JUDGES_FAIL_A_CHECK_ONLY_FOR_WHAT_ITS` (mine). Until today his words were only in the line's title.
   To finish: change the judge briefs and `bar_rule.py`, and add the standard to the judge section of
   `standing_rulings.md`.
2. **12-14 4:53 PM: cut the time of live testing.** It is filed and waiting as
   `RIMMANDRAKE_MEASURE_WHERE_LIVE_TEST_TIME_GOES_AND_CUT_THE` (mine). To finish: run that line.
3. **12-14 3:48 PM: a second, blind waste scan.** It is filed and waiting as
   `RIMMANDRAKE_SCAN_PIPELINE_WASTE_BLIND_SECOND_READ_BY_CODEX`. The first scan landed. To finish: send it to Codex.
4. **12-14 3:14 PM and 3:30 PM: a saved test scene for every mod tested again and again.** This is partly done. The rule
   and the code landed (`bfc1cf42e6`, `153c50a515`). At 5:17 PM only GSS, ExplosiveKnockback (9 of 44) and DirectSun
   (1) had standing saves. To finish: run the three lines `RIMMANDRAKE_STAGE_EVERY_LIVE_SCENE_OF_*` (proposed).
5. **12-14 7:28 AM: send chronicle pictures 01-05 to his phone.** This is not done. The pictures exist, but none was sent.
   To finish: send the five files.
6. **12-14 7:28 AM: produce the rest of the chronicle pictures.** This is partly done: spans 01-05 are drawn, span 07 is
   not, and spans 08-10 are not read. At 7:32 AM the Conductor asked him which route to use for spans 08-10, and the
   question went unanswered when the window restarted at 7:32. To finish: the Conductor picks the route itself (it is not
   one of his six acts) and runs `RIMMANDRAKE_RENDER_CHRONICLE_PASS_ONE_REST_HE_LIKED_THE_EXAMPLE`.
7. **12-13 12:14 PM: cap the spend of a whole Codex job.** It is filed and waiting as
   `RIMMANDRAKE_CAP_A_CODEX_WHOLE_JOB_S_SPEND_THE_BOOKS` (mine, one event). To finish: build it.
8. **12-13 1:30 PM: SteveDesktop stays at low load.** This is partly done: three fixes landed, and he saw low load again at
   3:36 PM. The choice of counting a waiting run as part of a slot waits in
   `RIMMANDRAKE_BRING_HIM_A_READING_FOR_THE_CHOICE_COUNT_A` (mine).
9. **12-12 10:12-10:47 AM: five faults from his FlowWorks walk, none finished.** They are the
   digging animal that makes spoil and the tree cutter that makes wood
   (`RIMMANDRAKE_FILE_FOR_UTILITY_CREATURES_NEXT_VERSION_HIS_WORDS`), the shovel for station 86
   (`RIMMANDRAKE_FLOWWORKS_WALK_MAP_STATION_86_FILL_A_HOLE`), the ripples at every water depth
   (`RIMMANDRAKE_KEEP_WATER_PATTERNS_AND_RIPPLES_AT_EVERY_DEPTH`: built in `435344262e` and green offline, with no live
   look), pawns on bridges (`RIMMANDRAKE_RUN_SC_BRIDGES_WALKED_AGAIN_ON_AN_ARCHMAGI_GAME`), and the live check of
   stations 83 and 88 (`RIMMANDRAKE_FLOWWORKS_WALK_2026_12_12_STATIONS_83_AND_88`). All five are mine and proposed, and
   none was named in any of the six wakes after the 10:56 AM restart (MEASURED). Some work did happen: the ripple worker
   ran at 10:56, 11:03 and 11:11 AM and ended with success at 12:03 PM, and left the line open with no live look; the
   bridges walk ran on SteveDesktop and was cancelled at 3:33 PM, and the new bridges line was filed at 4:02 PM. To finish: file the first into the Utility Creatures
   next-version scope, put a shovel on the walk map, and run the three live looks on one free game.
10. **12-12 9:41 AM: review and consolidate the pipeline's ~1500 scripts, then discuss them with him.** This order was lost
    at the 10:56 AM restart. Only the clause about the cap of 15 findings reached the ledger, and that work was done
    (`e4535777fd`). Today the order is recorded as `RIMMANDRAKE_REVIEW_AND_CONSOLIDATE_THE_PIPELINE_S_1500_SCRIPTS`.
    It is a mine line too, so the Conductor must start it from this page. To finish: a census of the scripts by use and
    last caller, a consolidation proposal, and a talk with him.
11. **12-12 12:38 AM: the round-two FlowWorks looks (buried pipe, monitor, fountains).** They were drawn (`e52cb150f3`) and
    never shown to him. To finish: show him the sheet.
12. **12-11 10:24 AM: Blixus, "total regeneration".** This is not done.
    `RIMMANDRAKE_REREVIEW_KEPT_MIXED_FACINGS_FLAT_ICON_SIDES` still reads "doing, needs owner" with an owner wait of
    12-05, after he answered on 12-11, so no list offers it. To finish: release the wait and the stale claim, and queue
    the redraw of the front, side and back from canon.
13. **12-11 10:28 AM: move the tip check to SteveDesktop.** This is not done (`RIMMANDRAKE_MOVE_THE_TIP_CHECK_TO_STEVEDESKTOP_AND_MAKE`,
    mine, untouched since it was filed). His 6:02 AM words on the tip check's fixed time budget were recorded today on this line.
14. **12-11 7:43 AM: repair the blind judge by hand (one planted-fault pass, no re-hunt).** This is partly done: the judge
    room landed, and the by-hand repair has no commit (`RIMMANDRAKE_BLIND_JUDGE_REPAIR_BY_HAND_AFTER_THE_ROOM_WORKER`,
    mine).
15. **12-11 7:23 AM: waste reads in code review.** The rule is in `standing_rulings.md`, but the queue of owed reads is not
    built (`RIMMANDRAKE_BUILD_THE_QUEUE_OF_OWED_WASTE_READS_FOR_PIPELINE`, mine).
16. **12-11 5:54 PM: does the router react to Gemini's reset?** It is filed and waiting
    (`RIMMANDRAKE_SEE_WHETHER_THE_WORK_ROUTER_REACTS_TO_GEMINI_S`, one event). The reset has passed, so the router's
    logs can still answer it.
17. **12-10 7:28 PM: the 239 art picks as one big picture grid, with the art judge settling first the rows that do not
    need him.** This is not done, and it was lost at the 7:46 PM restart. `RIMMANDRAKE_BUILD_ART_PICK_GRID_JUDGE_SETTLES_REST_FIRST`
    and `RIMMANDRAKE_LAUNCH_THE_ART_PICK_GRID_WORKER_BRIEF_HOME` were filed, and the worker never launched. Its brief is
    in that window's scratch folder. To finish: launch the worker.
18. **12-10 7:28 PM: a Python check of the form of every pipeline component's input and output.** It waits as
    `RIMMANDRAKE_CENSUS_WHICH_PIPELINE_COMPONENTS_HAVE_A_PYTHON` (mine, one event).
19. **12-10 11:13 AM: port every mod's live tests to the shared scene library.** This is partly done: the umbrella item is
    BLOCKED, Ignition is in progress, and the other mods' port items are proposed.

Three more orders were done only because he asked a second time. On 12-11 at 11:01 AM, "the Linux disk is now priority"
was not carried to the new window, and he asked again at 12:12 PM. On 12-13 at 1:59 AM, he asked for a picture of the
two of us; the image was made at 11:43 AM after he asked again at 11:29 AM. On 12-13 at 9:17 PM, his reading of the
bridge review was lost, and he asked again at 9:29 PM.

## How a window restart loses work

These mechanisms are in the order of the harm they did in these four days (the order is a judgement, ESTIMATE). Each one names what the old window failed
to write or what the new one failed to read.

1. **The Conductor parks its promises as direct lines marked mine, and nothing reads those lines again.** By design
   (`list_shape.py`, the direct-line block), no lane starts a worker on a mine line. `owed.py` does not list a mine line,
   and the wake does not name one. When the window restarts, the line becomes invisible. MEASURED today: 104 mine lines
   are open, and 88 of the direct lines filed since 12-10 are still proposed (175 are done). Of 10 lines checked that
   hold his orders, 7 are named in no wake, and most have one event, their filing. Orders 1, 2, 7-10 and 13-18 above sit in
   such lines. The fix: the wake lists every open mine line older than a set time, or a restart turns the old window's mine
   lines into open lines that a worker may take.
2. **One recorded sentence makes a whole message look recorded.** The wake's "no home" test (`wake_words.home_of`) calls
   a message recorded when any quote of five or more of its words is on the ledger. A message with several orders, of
   which one is recorded, is therefore never shown again. MEASURED: 4 long messages count as recorded with less than
   half of their words on the ledger. They are 12-10 7:28 PM (49%; the art grid was lost), 12-11 10:28 AM (7%), 12-12
   9:41 AM (12%; the 1500-script order was lost) and 12-13 2:23 PM (1%). The fix: test each sentence, or each order,
   and print the sentences with no home.
3. **A message with no home is shown once.** The list covers the time since the previous wake. Once the next window has
   read it, the list never prints that message again, even if the window did nothing with it. On 12-13 the 1:59 AM
   picture order was printed once at the 2:44 AM wake. Nothing recorded it, and he asked again at 11:29 AM. The fix: keep
   printing it until it is recorded or dismissed, as the wake already does for the close-out's gaps.
4. **His words wait in a run's brief before they reach the ledger.** On 12-14 his 2:51 PM and 3:30 PM words were on the
   ledger only after 1.6 to 2.3 hours, and his 3:14 PM and 4:45 PM words only at about 5:37 PM, by this audit. A restart in that
   gap shows them only once (mechanism 3). The fix: record his words before a worker is launched for them.
5. **An owner wait outlives his answer.** The Blixus item has held its owner wait and its "doing" claim for 3 days after
   he answered, so no list offers it. The fix: recording his answer releases the wait.
6. **A brief in a window's scratch folder dies with the window.** The art grid worker's brief is under the dead
   window's `.seat-tmp` scratchpad. MEASURED: 1 open item names such a brief, and its file still exists.
7. **Minor: the wake is capped at 8 KiB.** 26 of 44 wakes overflowed, and 18 of those windows never ran `wake --full`.
   His words are printed first, so the cut falls on run ends, records and live jobs. No loss was traced to it.
8. **Minor: a fleet-launch prompt is read as his message.** The first prompt of a fleet launch, boot or account switch
   ("wake. Fresh CONDUCTOR window from a fleet launch...") passes `seat_restart._is_human_input` as typed by him (12-13
   10:04 AM and 12-14 10:16 AM). The installed launch profile holds an older text than the template in
   `install_wt_seat_profiles.py` (the template gained "Next, act on any Conductor log lines it prints"), and the matcher
   knows only the template. The fix: re-install the profiles, and let the matcher also know the texts that are still
   installed.
9. **Minor: one wake line carries no information.** All 44 wakes say "the old window's close-out was PARTIAL. Its gaps
   have since been recorded." A line that never changes tells the reader nothing.

A restart rarely lost his words themselves: the next wake printed his recent words. The readers traced losses to 6 of
the 42 restarts (12-10 7:46 PM, 12-11 11:01 AM, 12-12 10:56 AM, 12-13 2:42 AM, 12-13 9:17 PM, 12-14 7:32 AM); not every
restart was checked one by one. The losses come from promises that live only in a window, a mine line or a scratch
file.

## Rulings that live in no rule file, memory or program

Recorded today with his words (`rimflow note ... --owner-said`) by this audit:

- 12-12 9:41 AM "Remove such arbitrary caps right now please": on `RIMMANDRAKE_REVIEW_AND_CONSOLIDATE_THE_PIPELINE_S_1500_SCRIPTS`.
  The rule "No limit without the danger it guards" in `CLAUDE.md` already covers it in substance.
- 12-10 11:35 AM, permission to switch some mods off to reduce machine load: on
  `RIMMANDRAKE_FIX_MOD_RUN_CAP_COUNTS_ONLY_ARCHMAGI_LOAD_FLEET_HAS_ROOM`.
- 12-10 7:28 PM, the 239 art picks as a grid: on `RIMMANDRAKE_BUILD_ART_PICK_GRID_JUDGE_SETTLES_REST_FIRST`.
- 12-11 6:02 AM "We must fix this system and make it work first so that it's worth running more": on
  `RIMMANDRAKE_MOVE_THE_TIP_CHECK_TO_STEVEDESKTOP_AND_MAKE`.
- 12-11 6:47 AM "Long completes are themselves a danger sign needing attention", and the Pyrelands surrogate test: on
  `RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_ONE_RUN_TWO`.
- 12-14 3:14 PM, testing scenes ready for every mod tested again and again: on
  `RIMMANDRAKE_KEEP_EACH_MOD_S_SAVED_TEST_MAP_STANDING_UNTIL`.
- 12-14 4:45 PM "would a player care?": on `RIMMANDRAKE_MAKE_JUDGES_FAIL_A_CHECK_ONLY_FOR_WHAT_ITS`.

These are on the ledger, but in no rule file or program. They are lost when their item closes:

- 12-10 7:21 PM, "better language than 'no card'": recorded on the judge-loop fix, and the wording rule is in no rule file.
- 12-12 10:45 PM "Keep getting SteveDesktop fully functional. Then get it productive AFTERWARDS": the item notes only.
- 12-12 3:14 PM, the jetty "No redone tests": on the tweak item only.
- 12-11 6:47 AM "long completes are a danger sign" and 12-14 4:45 PM "would a player care?": both on the ledger since today
  only. Each is a standing rule for judges and for the Conductor.

These live only in memory: 12-10 3:22 PM, a refused launch never changes the chosen model; 12-10 7:28 PM, quote load
per CPU (also in `machine_line.py`); and the two rulings of 12-14 at 8:19 AM and 8:25 AM. A memory file reaches only
the Conductor window, not a worker.

## Rulings recorded as prose that a later run broke

- **Keep each test map saved.** He ruled on 12-10: "SAVE IT IN A SAVEGAME SO YOU DON'T HAVE TO REBUILD IT NEXT TIME".
  It stood on the ledger, and no rule file or gate held it until 12-14 3:55 PM (`bfc1cf42e6`). On 12-13 the
  ExplosiveKnockback walk save was rebuilt 8 times between 6:15 PM and 7:39 PM (the Conductor's count from file names).
  He gave the order again on 12-14 at 3:30 PM.
- **A known fix is never a ticket.** He ruled on 12-10 (`RIMMANDRAKE_UNIFY_KNOWN_FIX_RULE_TEXT_NO_TICKET_ALL_ROLES`,
  now in `CLAUDE.md`). Conductor windows then parked known fixes as mine lines that no one worked, for example
  `RIMMANDRAKE_FIX_DIRECTSUN_BAR_SOURCE_NAMES_NO_FILE` (12-10), `RIMMANDRAKE_CUT_MATURATION_DISPATCH_SYNC_CLONE_S_COST_6_TO`
  (12-11) and `RIMMANDRAKE_BOUND_THE_SCRATCH_REAPER_S_SEARCH_SCRATCH_REAP_PY` (12-12). Section 3 of the waste scan of
  12-14 (`bb4ed9ba5c`) also found tickets filed for known fixes. He said it again on 12-14 at 4:53 PM.
- **Possible: "No redone tests" for the jetty (12-12 3:14 PM).** The Conductor filed
  `RIMMANDRAKE_RUN_SC_BRIDGES_WALKED_AGAIN_ON_AN_ARCHMAGI_GAME` that night. It has not run, so nothing was redone yet.

## Method and sources

- His words: every Conductor transcript in `/home/mandrake/.claude/projects/-home-mandrake-rm-bench/` written since
  2026-12-10, read with `seat_restart._is_human_input` and `_queued_as_user`. That keeps what he typed, including
  messages queued during a turn, and drops hook text, tool results, restart prompts and peer seats. A copy of the same
  message within one minute counts once.
- What was recorded: `owner_rulings.py --since 2026-12-10` (172 records at the start), all ledger shards, the rule files,
  the memory folder and commit messages. A message's ledger home was found with `wake_words.home_of` and the 5-word-run
  coverage over all `ownerSaid` and `byCard` fields.
- What was done: `rimflow show`, `git log origin/main`, the detached run records and the wake text each window printed.
- Each day was read by its own Sonnet reader, read-only. The auditor re-checked every row in the "not done or lost"
  list and corrected two reader rows: the art grid was recorded as direct lines, and the Codex reserve does not conflict
  with the reset-day drain. A "proposed" line is not proof that nothing was done. Some work landed under another id or a
  commit that does not name the line, and those lines were never closed (one more fault of the mine lines).
- Not checked: no row was seen in a live game. Every DONE means landed in the repo or on the ledger.
