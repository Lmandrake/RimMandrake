# BOUNDARY: a stage is a report card, one builder run completes the cards, judges are started beside it, Design Version 0.1.0

> **The owner (about 2:25 PM PST 2026-12-01):** "report cards is a dumb description... It really should be stated more like 'A single session, work bundle, or rejuvenating session can pass as many stages as there is evidence without requiring handoff, ticketing, re-instantiation, and the loss of context that implies.'"

**A page of promises for machinery that is built for Tickets 1 to 6.** Tickets 1 to 6 of `design.md` §14 are built;
ticket 7 (the standalone Tweak process) has its own page, `design/specs/2026-12-01-tweak-process/boundary.md`. The design is `design.md` in this folder. Item
`RIMMANDRAKE_MAKE_STAGES_REPORT_CARDS_ONE_RUN_COMPLETES_NO_REBIRTH`. His rulings: the OWNER notes of 12:16 AM and
about 12:19 AM PST 2026-12-01 on that item, and of about 12:12 AM on
`RIMMANDRAKE_SEAT_FRESH_JUDGE_BESIDE_LIVE_GAME_BUILDER_REACTS_LIVE` (`design.md` §1 holds each one word for word).
Merged once with the blind review (`blind_review.md`) on 2026-12-01.

Code: `src/RimMandrake/rimflow/report_cards.py`, `red_dispatch.py`, `left_open_continue.py`, `role_launch.py`,
`dispatcher.py`, `judge_beside.py`, `overmeasure.py`, `modledger.py`, `fresh_reader.py`, `fast_add.py`,
`maturation_dispatch.py`, `maturation_autonomy.py`, `bar_text_repair.py` and `control.py`, each as the list below says.

Code that this page names (built by tickets 1 to 6):

- `src/RimMandrake/rimflow/report_cards.py` (new): the cards, the delta, a card completed by a program, the stop
  causes, the cut, the kill split, the hour and segment readings (`observe`), in-unit context reload & 50-min warm wait,
  card-level spend booking (marks checked against acts, every launch booked on its card, look slot riding, game release
  at non-game card marks), the builder brief's `CARDS_RULE`.
- `src/RimMandrake/rimflow/red_dispatch.py`, `src/RimMandrake/rimflow/left_open_continue.py`,
  `src/RimMandrake/rimflow/role_launch.py` and `src/RimMandrake/rimflow/dispatcher.py`: the launchers that use
  the report-card switch reader and share its wait note.
- `src/RimMandrake/rimflow/judge_beside.py` (new): the room, prepare, look, live evidence & game lock, blindness check,
  sealed verdicts, the judge loop (mod fixer, fair check repair, file hold, circle stops, standing counts, dead forks),
  our-fault look spend booking & stop at two.
- `src/RimMandrake/rimflow/overmeasure.py`: extends over-measure checks to look scopes (including his walk pass of the
  last version as an earlier pass) and post-reload segments.
- `src/RimMandrake/rimflow/modledger.py`: game state on `session.checkpoint`, stale causes marked `found on an older build`.
- `src/RimMandrake/rimflow/fresh_reader.py`, `fast_add.py`: no second read of a fix that a look has read.
- `src/RimMandrake/rimflow/maturation_dispatch.py`: `decide` reads a met exit beside a live builder run and starts a
  card's judge beside it; the tick splits each kill before `decide` and calls `report_cards.observe` after it;
  `overlay_whole_jobs` puts a whole job that only its item id places on the mod in `id_units`.
- `src/RimMandrake/rimflow/maturation_autonomy.py`: the act `autocard` (the program's completion of a card).
- `src/RimMandrake/rimflow/bar_text_repair.py` (new): which look ends hold only flawed bar texts, the bar-text
  repair run's brief, and its record (`bar_text_repair.py record`), which the tick reads.
- `src/RimMandrake/rimflow/control.py`: `order_runs(kind="stop")`.

The live wiring is tracked on the [Cards wiring page](../2026-12-01-cards-wiring/one_page.md).

Each promise is owed a test of the same name in one tests file, `src/RimMandrake/rimflow/selftest_report_cards.py`.
Each promise that is not built yet names the item that builds it as `(PLANNED: <ITEM>)`.
`src/RimMandrake/Utils/boundary_check.py` counts such a promise as planned until its test runs. The run that builds
an item writes the tests of its promises, sees each one red on a planted fault, and removes its marks. `./publish`
refuses a page whose promise has no mark and no test. So the red state of each build ticket is its mark on this page.

Every test of this page runs offline: the real code against planted facts, a fake clock, a fake judge that returns
planted verdicts, a fake game lock and a folder that stands in for a room. No test needs a model call or a game.

## ACCEPTS (the only inputs these parts are built for)

- **an-advancing-mod-with-locked-bars.** A mod on the advancing list with a locked Design Version, its test table
  (with `round_scope` and the paths that each check reads) and its exit readings (`maturation.py`), not on his hold.
- **a-look-request.** `judge_beside.py look <Mod> <kind> --sha <commit>`, where the commit is on origin/main. The
  request names no scope and gives no evidence.
- **a-scene-contract.** For a look at a live game: the scene's contract or the walk station, which names each
  capture and state read of the scene.
- **a-prepared-judge-session.** A session id with the sha256 of its transcript, the reading list that it was prepared
  from, the model, and the time of its last request, as `judge_beside.py prepare` records them.
- **a-calibration-status.** The status of the brief of each kind of look (UNTESTED, CALIBRATED or FAILED), as
  `refusal_contract.py` reads it.
- **a-verdict.** The judge's answer in the fixed shape: PASS, or REFUSE with each Problem as a record of the refusal
  contract with the key of its fault.
- **a-fix-with-its-test.** A commit on origin/main by a fixer, with one test that was red on the judged commit and is
  green on the fix.
- **a-run's-recorded-acts.** The rows, looks, published fixes and progress notes of a live run, each with its time.
- **a-run-state-file.** The builder run's state file and its `PROGRESS:` notes, as `roles/builder.md` §Your context
  describes them, with the game state in the mod ledger's `session.checkpoint`.
- **card-marks.** One line from the builder run each time it turns to a card (mod, card, time).

## DOES NOT SURVIVE (not handled)

- **a-judge-that-goes-outside-its-room.** The room closes the ways in by what it holds. Where the machine cannot keep
  the judge's unit from reading the builder's clone, a judge that opens a full path outside the room is not stopped.
  The transcript check after the look names only what a tool call shows. A file that the judge's own Write made
  counts as the judge's own, wherever it lies, and a Bash command's paths are not read.
- **a-work-file-that-carries-reasoning.** A comment or a document in the mod that tells the judge why the builder
  thinks the work is right, and a fixer's test that is named for the judge's finding, are read by the next judge as
  part of the work.
- **two-builder-runs-on-one-mod-by-hand.** A hand launch of a second builder run on a mod is not stopped by this page
  (the launcher's one-run fence stops the tick's own launches).
- **a-prompt-cache-that-died.** A fork after the cache life costs about as much as a cold start. Nothing fails; the
  saving is lost.
- **a-reload-with-no-records.** A segment that wrote no state file and no progress note leaves the next segment only
  the packet and the rows. The work is not lost; the reasoning is.
- **forks-that-share-a-blind-spot.** Forks of one prepared session are not independent minds. This page promises that
  they are blind to the builder, not that they differ from each other.
- **a-game-that-dies-under-the-run.** The run reads the dead game, takes a game again and stages again. This is a
  cold load; no promise here removes it.
- **a-judge-that-fills-the-key-of-a-fault-differently.** The stop on the same key reads what the judge wrote. Two
  judges that class one fault in two classes pass that stop. The stop on two line items that take turns reads no key.
- **a-circle-that-leaves-no-test-and-no-common-file.** Two fixes that undo each other through different files, of
  which neither left a test that a program can run, are seen only by the card's spend line.
- **a-shared-drawing-file-and-a-bar-that-owes-no-look.** A change to a file that a picture is drawn with, and that
  the bar's check does not read, does not make a look owed for a bar that his walk passed. Play may reveal the change.
- **the-bridge-cannot-say-which-build-is-loaded.** Then the look at a live game reads the load time against the
  deploy time; if neither can be read, the look reads COULD NOT LOOK and is not taken.
- **a-member-file-that-the-compose-rewrote.** The Baroque Biomes compose rewrites a MayRequire or FindMod guard that
  names a folded mod in the deployed copy only. A homed mod's file with such a guard reads as differing from the
  commit, and the look is refused. DirectSun's files hold no such guard (measured 2026-12-05).

## PROMISES

- **launchers wait for the report card switch.** The nightly red fixer (`red_dispatch.py`), detached continuation
  (`left_open_continue.py`) and Operations alarm launch (`role_launch.py`, `dispatcher.py`) read the same mod
  switch as the live report-card observer. A switched-off FlowWorks red starts no run and gets one item note
  naming the switch and its lift command. The next tick adds no note and rings nobody. Lifting the switch makes
  the work eligible again. The offline test runs all three launch paths against one temporary control store.
- **a report card stop spends no red trial.** Red dispatch classes a clean process exit as STOPPED when the control
  store confirms that a report-card stop reached the fixer. An ordinary clean exit still counts as an attempt.

### Production entry points

- **whole-version-build-launch-gets-all-owed-bars.** The first report-card pilot, Ignition 0.1.0, receives
  every currently owed offline bar in the first holder brief. Other versions keep their configured batch size.
  The usual entry holds, caps and one-live-run fence still apply.
- **live-builder-reloads-under-one-unit.** The production builder unit takes the reload path with standing rows,
  retains the clone and game lock and spends no trial. The fixture completes offline build, blind challenge and
  in-game acceptance and reaches the walk brief using the recorded in-game row.
- **live-judge-launch-seals-its-look.** The production launch prepares, takes and seals the independent look.
  The Dispatch blind cycle and the foreground live-game command start the remediation loop on a calibrated
  refusal. The program records the repair's test command, red and green exits, published commit and the looks
  that read it. The builder retains the live game. A repeated fault key, card spend stop or real stop leaves
  a named cause in the same record file.
- **repaired-check-look-reads-the-two-published-runs.** A judge of a repaired check sees the committed red and green
  readings. The seal names the repaired check and the commit it read.
- **program-live-look-takes-the-picture-in-the-held-game.** The program reads the named scene contract, keeps the
  builder's lock, and puts the fresh capture with its build and tick in the judge's room.
- **a-live-look-cites-its-evidence-not-the-mod-tree.** The coverage of a live-game look's verdict owes every evidence
  file of its room (the captures and state reads); the mod tree and shared pages in the room are optional context. Every
  other look kind owes every input. (Two of four looks of Ignition on 2026-12-05 stopped after the judge's whole work on
  uncited source files.)
- **live-stops-and-entry-holds.** The production path delivers easy spot, write now and kill, and starts no work
  on an OFF or owner-held mod.
- **a-withdrawn-scope-does-not-cut-a-live-run.** A control switch lifted on the scope of its stop order withdraws
  that order. Later acts do not trigger a cut from the withdrawn order. An owner hold keeps its own order.
- **the-stop-follows-the-switch-that-issued-it.** Both the global and mod switches retire their own orders when
  lifted, on the owner's and control's layers. A mod switch mirrored in the hold reader retains its control scope.
- **ticketless-judge-backstop-books-its-failed-launch.** The builder's booked version still selects the program
  judge after the builder ends. A failed judge start is booked and stops or retries by the existing rule.
- **ticketless-judge-waits-for-certificate-rerun.** When the finished builder's blind round owes a certificate
  refresh, Dispatch starts the zero-token refresh before the ticketless judge.
- **prepared-role-resolves-its-room-and-concrete-model.** A relative Read of the role in the prepared room counts
  as allowed. Preparation uses the configured concrete model.
- **a-fork-watchdog-measures-the-fork's-session.** The watchdog applies the spend bound to the new fork, starting
  at the fork's first turn.
- **live-look-refuses-stale-xml-and-accepts-the-loaded-commit.** The live look reads the committed deployed bytes,
  the game process and the running mods receipt before taking evidence. XML shipped before game start can count.
- **the-deployed-payload-of-a-homed-mod-is-read-home-by-home.** For a mod built inside other mods' folders
  (`design/concepts/<Mod>/code_home.json`), the live look reads each home's payload in that home's deployed folder: a
  whole home whole, and a home with an `only` list on the files that `only` names, never on the other files of that
  folder. A home that ships no file of the mod is not read; a home that ships one and has no deployed folder reads
  COULD NOT LOOK (item `RIMMANDRAKE_READ_HOMED_MOD_IN_JUDGE_ROOM_DEPLOY`).
- **live-look-reads-every-thing-of-a-crowded-station.** The live look reads every thing in the station rect, however
  many the station holds. A list that the tool cut stops the look as COULD NOT LOOK.
- **live-look-fingerprint-ignores-the-call-envelope.** A state read of the live look carries the game's answer
  without the bridge's `operation` stamp of that call. Two reads of a paused game give one fingerprint, and a thing
  that changed gives another.
- **legacy-stage-path-still-advances.** Running old stage clients retain their launch and advance decisions.
- **a-readable-exit-does-not-wait-for-settle.** A card whose recorded evidence is complete goes straight to the
  existing program decision. A check that still needs a just-ended run's files waits for settle.
- **publish-reads-the-judges-room-and-file-hold.** The publish door refuses the judge room and paths held by the
  fixer's `FileHold`. An unheld path goes through the usual publish door.

### The cards and the tick

- **report-cards-use-the-delta-across-versions.**
  A first version starts with its applicable checks. Later versions carry applicable earlier evidence and run the
  checks that the change touches.

- **a-complete-card-ends-no-run.**
  With a builder run live on a mod and the exit reading of its Offline build card met, `decide` launches nothing on
  that mod and stops nothing on it.
- **a-program-completes-a-card.**
  When a card's exit reading is met, the stage record gets the completion with `by: program` and the commit that the
  reading was made on, and no steward run is launched for it.
- **a-card-is-stamped-on-a-published-commit.**
  The commit of a program's completion is one that origin/main holds: the newest commit that the clone's HEAD shares
  with origin/main (`report_cards.published_head`). The tick's local ledger commit, which `./publish` replays under a
  new sha, is never the stamp: a card stamped on it reads COULD NOT LOOK in every other clone, and the tick does not
  complete it again.
- **an-unmet-reading-completes-nothing.**
  A card whose exit reading is not met, or could not be read, is not completed, whatever a run or a steward says. A
  reading that could not be made reads COULD NOT LOOK, never complete.
- **a-completion-on-an-older-commit-counts-by-the-delta-only.**
  A completion on commit A, read when the mod is at commit B, reads complete only when nothing between A and B
  touches what the card's exit reads. (The case: the tick reads green rows for A, the builder publishes B, the tick
  writes the completion; on B the card reads open.)
- **one-builder-run-for-a-version.**
  `decide` starts a builder run only for an advancing mod that has open cards before his walk, no live run, and no
  real stop; it never starts a second one.
- **a-judge-owed-and-not-asked-is-started.**
  A card that owes a look, with no live run that asked for it, gets the look from the tick on its next pass.
- **a-stopped-look-is-read-by-its-cause.**
  A card look that the tick launched and that ended STOPPED is read by the judge_loop record that it wrote, matched
  by its unit. A real stop or an uncalibrated refusal (a REFUSE from a brief that is not CALIBRATED, read by its sealed
  look row) gets a fresh look on HEAD while launch tries are left, with the tick calibrating the brief itself before
  that look. Once launch tries are spent, an uncalibrated refusal stops naming the Conductor's one more look
  (`./pipe add <Mod> launch_tries -1`). A circle, a loop reading and the card's spend line stop for the Conductor, and
  the stop names the cause and the record. Only a look that left no record reads "wrote no record". A card look's
  relaunch is never a session resume.
- **a-clear-answers-the-stopped-look-it-read.**
  `maturation_dispatch.py clear <Mod>` stamps the time of the clear on each card look in the mod's book. A stop that
  the tick derives from a card look's judge_loop record at or before that time is answered: the next tick starts a
  fresh look on HEAD, and the relaunch carries the stopped look. A record after the clear stops again, as before.
- **no-card-look-starts-under-an-uncalibrated-brief.**
  Before the tick launches a card look, it reads the calibration of the look judges' brief (`blind_round` and
  `code_fix`, `LOOK_CAL_FAMILIES`). When one is not CALIBRATED, the tick starts one calibration unit
  (`look_cal_unit`, family `look_cal`) instead of the look, booked against the briefs' hash, and launches the look on a
  later tick, when the brief reads CALIBRATED. A live unit holds the look; a publish that this tree has not synced
  holds it; a FAILED row stops it and names the brief's repair (a fault of substance); `LOOK_CAL_TRIES` units on one
  brief with no CALIBRATED row stop it and say why; a changed brief is calibrated again; a registry that cannot be
  read launches nothing. ExplosiveKnockback 0.3.0, 2026-12-06: the look ran about 1.5 M tokens under an UNTESTED
  brief, its REFUSE could start nothing, and the tick paused for a hand calibration (the four look rows were
  calibrated by hand four times from 2026-12-02 to 2026-12-05).
- **the-calibration-unit-publishes-its-rows.**
  The calibration unit's body (`look_cal_worker`) runs `refusal_contract.py calibrate --model blind_round,code_fix`
  in its own pool clone, publishes the registry rows it changed by path, and writes the result that the tick reads
  (the status of each family, the published commit, the error). A calibrate that fails publishes nothing and says
  why. A FAILED row is published as read: the registry holds the truth.
- **the-calibration-unit-calibrates-the-brief-the-tick-reads.**
  The tick hands the unit the commit whose code it runs (`running_code`: the verified pointer in `~/rm/dispatch`).
  The unit lays that commit's code files over its pool clone, and checks that the brief there hashes to the tick's key
  before anything spends. It calibrates, puts the clone back, and publishes only the rows of the families that it was
  asked for. A unit that would calibrate another hash names itself (`key_mismatch`), spends nothing, and the tick
  counts no try for it: the tick stops and names `look_cal_worker` as the fault. Why: Ignition stopped on
  2026-12-07 after two CALIBRATED publishes at origin/main's hash `c05ba83a731dbf82`, while the tick read the pointer's
  hash `b347538ad3b5669e`.
- **a-failed-line-item-opens-its-cards.**
  A line item that goes red after its card completed makes each card whose exit reads it read open again; no stage
  record moves back and no run ends for it.
- **the-walk-brief-waits-for-the-other-cards.**
  The walk-brief reader is started only when every other card before his walk is complete.
- **a-hand-launched-builder-gets-its-judge-beside.**
  A live run on the mod whose item's verb is BUILD is the version's builder, whether the tick or the Conductor
  launched it: the blind card's judge is started beside it. Any other live run on the mod still holds the judge.
- **a-refused-card-look-whose-loop-passed-is-looked-again.**
  A card look that refused under a CALIBRATED brief starts the judge loop. When the loop's newest validation look after
  that refusal passed, the tick starts a fresh card look on HEAD, which writes the cycle record. A loop whose newest
  look refused, or a pass older than the refusal, still stops.
- **an-earlier-card-met-again-completes-in-a-later-stage.**
  In Stages 4 and 5 and in the in-game stage, an earlier card that a later change opened, and whose exit reads met on
  the mod now, is completed again by the program with no move. The stage's own card completes only by its own exit.
  A card whose exit reads not met stays open.
- **a-hold-reaches-a-live-run.**
  With his hold or a `pipe off` on a mod that has a live builder run, the tick writes one stop order for that run
  and starts nothing on the mod. (The case: a hold placed two hours into a run for a whole version.)
- **a-passed-spend-line-reaches-a-live-run.**
  When the spend at a stage passes the stage ceiling while a run is live there, the tick writes one stop order for
  that run and one NEEDS CONDUCTOR line.
- **a-mod-stop-reaches-only-a-run-that-works-the-mod.**
  His hold, a `pipe off`, a passed spend line and a segment that ended unchanged stop only a live run whose launch
  recorded the mod (RM_CONTROL_MOD: a builder, fixer, judge or in-game run of the pipeline). A run that only its item id
  places on the mod (no RM_CONTROL_MOD, such as a hand-launched pipeline repair) gets no stop order from them. (The
  case: on 2026-12-02 three stop orders on Ignition reached repair runs.)
- **his-hold-ignores-a-mod-word-in-item-id.**
  The report card stop of an owner hold writes no stop order for a live run that only its item id places on the held
  mod (no RM_CONTROL_MOD at launch), whether the hold is read from the holds map or the control store, with or without
  a design pass; a run launched on the held mod itself (RM_CONTROL_MOD) is still stopped. (The case: on 2026-12-06 the
  Cauldron hold stopped two ArchSmall crown shadow staging runs whose item id held CAULDRON, acts ct_000724 and
  ct_000726.)
- **a-whole-job-placed-by-its-item-id-is-not-stopped.**
  A Codex or Gemini whole job (a lane record or a fleet row) that only a word of its item id places on the mod (no
  `mod` in its record, and not in the mod's own books) goes in `id_units`, and the mod's report card writes it no stop
  order; a whole job whose record names the mod is still stopped. (The case: on 2026-12-10 the MachineLooks pipe off,
  act ct_000907, stopped the Gemini job of the pipeline item
  `RIMMANDRAKE_ROUTE_WHOLE_JOBS_TO_ROOMY_MACHINE_STEVEDESKTOP_IDLE`, which the word MACHINE placed on the mod.)
- **a-design-pass-on-his-hold-leaves-a-text-run-alone.**
  When his hold on a mod allows a design pass (`mod_owner_hold.py allow-design`), the hold's stop reaches only a
  live run that builds, tests, deploys or uses a game. A run whose launch declared text only (`--env
  RM_CONTROL_WORK=design`, or `--read-only`, which records RM_READ_ONLY=1), and whose item is not a BUILD item, gets
  no stop order from the hold. A run that declared nothing still gets the stop, and its stop names the declaration.
  With no design pass recorded, the hold stops every live run on the mod. (The case: on 2026-12-04 the hold on
  Graffiti stopped a text-only run twice, acts ct_000625 and ct_000628; the second came three minutes after the
  design pass was recorded.)
- **a-live-builders-launch-cap-is-not-its-spend.**
  A live run counts at its read transcript spend, never at its launch cap: a run's cap is a reservation, and a pilot
  builder's cap is the whole line that is left. A live run whose spend cannot be read is left out of the sum. The
  reading is could-not-look (no stop order) when only that run's cap would pass the line, and a stop when the spend
  that is read passes it. (The case: a builder at a 75M line read 75.1M spent four minutes after its start, 2026-12-02.)
- **a-run-that-does-not-take-the-order-is-cut.**
  A run that recorded two more acts after its stop order, and is still live, is cut from outside; the cut voids only
  the act in flight.
- **a-kill-gives-back-only-the-attempt-in-flight.**
  After a system kill, only the interrupted act's tokens are credited to its stage. The tokens of completed
  acts stay counted on their stages.
- **the-rows-of-a-killed-run-stand.**
  The rows that a killed run recorded with their build identity still count for their cards; the look, the scene run
  or the fix that was in flight is void and counts as no trial.
- **a-live-run-is-read-each-hour-and-not-ended.**
  A live run whose open set of line items is the same as one hour before, with no act recorded in that hour, gets
  one NEEDS CONDUCTOR line and no stop order; a run that recorded an act in the hour gets no line.
- **a-segment-is-judged-as-a-run-is-today.**
  A segment of a live run that ends (a reload, or the end and restart of the run) with the same open set of line
  items as it started gets the stop order and one NEEDS CONDUCTOR line, by the test that judges an ended run today
  (`progressed`); a segment that closed a line item gets neither.
- **a-segment-that-crosses-stages-or-acts-is-not-a-rename.**
  `progressed` compares `offline_build` refused-bar lists only; `open_set`'s synthetic `<stage>:<decision>:<exit>`
  fallback outside `offline_build` is never judged as a renamed bar. A segment that moves to another stage (including
  crossing from `offline_build` into `blind_challenge`, even from an older watch record without `seg_stage`) gets no
  stop order. A segment that stays in a stage with no bar list gets no stop order when it recorded an act since the
  segment started or its exit word changed, and gets the stop order when it recorded no act and its exit word stayed
  the same. An unreadable stage or unreadable `offline_build` refused-bar list never stops. (Replay: WreckedMachines
  builder `rm-detached-bench-rimmandrake-autobuild-wreckedmachines-on-1796536771`, act `ct_000710`, 2026-12-06.)
- **a-look-rides-on-its-run's-slot.**
  With every run slot held by a builder run that waits for a look, each look still starts while the machine's load
  is under its line; over the line the look waits and says so.
- **a-look-with-no-live-run-takes-the-mod's-slot.**
  A look that the tick starts for a mod with no live run counts on that mod's own run slot.
- **a-card-mark-with-no-game-work-releases-the-game.**
  A run that marks a card with no game work while it holds a game's lock gets the line "save the scene and release
  the game"; a mark for a card with game work gets none.

### The judge beside the run

- **an-id-only-repair-does-not-hold-the-blind-look.**
  A run associated with a mod only by its item id (`id_units`) does not hold the blind look. An explicit mod worker
  still holds it. This guards DirectSun's pipeline repair waiting for a retry that waits for the repair job to end.
- **bar-source-aliases-build-the-room.**
  The look reader resolves bar sources `record` and `tree` to `record.json` and `tree.json` at the judged commit,
  prints the form repair, reads the bar's words and builds the room. A change to either resolved file owes a new
  look. This guards the three DirectSun looks stopped before room construction by a missing `.json` suffix.
- **bar-source-labels-are-not-files.**
  The look reader reads JSON file sources, including `tree.json + record.json`, and keeps `OWNER:<id>` and prose
  sources as provenance labels. Labels use the bar's supplied text or id and cause no `git show` of a label.
- **the-room-holds-only-its-allowed-list.**
  A room built for a look holds the files of its kind's allowed list (the judged list, the manifest's `files`) at the
  judged commit and, outside the support tree, no other file.
  (Planted: a `polish.md` line with an earlier verdict, a folder of an earlier blind cycle and a `fault_*.patch` in
  the mod's version folder; none is in the room.)
- **the-room-holds-the-shared-files-of-the-judged-commit.**
  A file outside the mod's folder that a check of the scope reads, and that changed after the lock, is in the room
  as it is at the judged commit.
- **the-room-holds-the-code-and-defs-of-the-source-tree.**
  With a test table, a room also holds the support tree: the code, build files, defs, data and committed assemblies
  under `src/` at the judged commit (no art, no sound, no notes, no planted-fault or earlier-cycle file), so that a
  check can run there. The manifest lists it under `support` and never under `files`; the room of lane 1 gets it only
  after its tests are committed. (The case: DirectSun, 2026-12-11, 22 bars `COULD NOT LOOK` on modules and defs under
  `src/` that no test-table row declared. No size limit: no danger is named for one.)
- **the-room-support-files-are-never-owed-and-a-cited-folder-means-its-judged-files.**
  A verdict may cite a support file and never owes one; a cited folder is its judged files (its support files only
  when it holds no judged one). The packet lists no support file; it and the judge's instructions say that support
  files exist so that the checks run, and that the judge judges the listed files against the bars.
- **rooms-are-not-built-on-a-windows-drive-and-the-dry-room-has-no-support-tree.**
  Records stay in the look store; when the store is on a Windows drive, rooms are made on the Linux disk. The dry room
  that is built before a look starts copies no support tree. (Measured 2026-12-11: DirectSun's room, 14,555 files,
  built in 619 s on `/mnt/d` and in 12.2 s on the Linux disk.)
- **the-room-has-no-history.**
  A room holds no git history and no commit message of the work.
- **the-room-holds-the-code-of-a-homed-mod.**
  For a mod built inside other mods' folders, whose `design/concepts/<Mod>/code_home.json` names them (form:
  `design/specs/2026-12-03-mod-built-check/boundary.md`, a-mod-folder), the room holds the mod's own code from there
  (each home's `only`, or its whole folder) and its judged list no other file of those folders; the room of lane 1 gains the same code
  after its tests are committed (item `RIMMANDRAKE_READ_MOD_CODE_HOME_DIRECTSUN_HAS_NO_FOLDER`).
- **the-room-of-lane-one-holds-no-file-outside-its-list.**
  In the blind round, before the judge's own tests are committed, the room holds the locked bars, the logic kernels
  and the settings as shipped, and no other file of the judged tree; the rest of the allowed list and the support tree are copied in only
  after that commit.
- **the-program-computes-the-scope.**
  The scope of a look is every owed line item of its kind on the judged commit; a request that names a smaller or a
  larger scope is refused with the owed scope printed.
- **a-look-is-owed-only-for-the-delta.**
  A line item is owed a look only when it is new or changed in the version (`round_scope`) or touched since its last
  pass; a bar that his walk of the last version passed and that nothing touched is in no scope. This is the rule of
  every look kind but `blind_round` (next promise).
- **a-blind-round-owes-only-the-round-scope.**
  A `blind_round` look owes only the bars of the version's round (`round_scope`): the version's one blind round
  challenges the checks of the bars that are new or changed, and a change in code alone leaves a bar out
  (`design/specs/2026-11-30-one-blind-round-new-tests/boundary.md`, a-change-in-code-only). A first version owes every
  bar. ExplosiveKnockback 0.3.0, 2026-12-06: 63 bars outside its round read touched since his 0.2.0 walk, because
  the version edited shared source files, and the look judged all 72.
- **a-card-reads-a-look-for-each-owed-line-item.**
  A card whose owed line item has no passed look reads open, whatever other looks passed.
- **the-packet-holds-no-word-of-the-builder.**
  The packet of a look is built from the allowed fields only; a request that carries free text is refused with the
  field named.
- **a-look-packet-folds-large-rooms-under-a-size-guard.**
  A non-live look packet does not duplicate `files` inside `evidence`. When a room holds more than `FOLD_FILES_LIMIT`
  files (80), `build_packet` folds directory prefixes into trailing-slash folder entries (keeping `evidence/`,
  `scope_bars.json`, `test_table.json` and `bars.md` individual, and folding foreign folders before the mod's own
  folder) with counts in `files_folded`. If a look packet or prompt still passes `PACKET_MAX_CHARS` (120,000), the
  look stops as COULD NOT LOOK before launching a model. (WreckedMachines blind look, 2026-12-07T00:53Z: 4,943 files
  listed twice made an 834 KB packet.)
- **the-program-takes-the-evidence-of-a-live-look.**
  At the start of a look at a live game the program takes each capture and state read that the scene's contract or
  the walk station names, each stamped with the loaded build and the game tick; a capture of the builder with
  another build or tick is refused; a named capture that cannot be taken stops the look as COULD NOT LOOK. (The
  cases: the pictures of build A handed in for build B; four of five captures.)
- **a-scene-contract-reads-a-map-component-whole.**
  A scene's contract may name `comp_reads` (each one read-only `jawa/map_comp_read` of named fields or properties of one
  map component of the current map, every entry of each collection, nested to a declared depth of 1 to 4), and every
  state read the contract names must be one it can take. A reply that names a cut member, that does not say whether it cut
  (a companion older than the `cut` reply), or that misses a named member stops the look as COULD NOT LOOK; a malformed
  comp read, or a state read nobody can take, is refused when the contract is read. (The case: GimmeSomeSlack
  fallen_wire_curves_onto_ground, 2026-12-12, look LOOK-GimmeSomeSlack-live_game-1-57d6d5: the packet held no shock cells
  and no drawn wire points, so the judge could not look at the bar's last clause.)
- **a-screen-scene-is-pictured-by-the-games-screen-capture.**
  A scene whose contract says `capture_with: screen` is pictured by the game's own screen capture of each rect
  (`rimworld/screenshot_cell_rect`), copied into the judge's room; any other scene keeps the off-screen artboard
  (`jawa/artboard_capture`); a screen capture that writes no file stops the look as COULD NOT LOOK. (The case: the
  artboard drew one of five Graffiti wall rows, and a judge refused marks it could not see.)
- **a-screen-scene-with-ppc-is-shot-at-that-measured-zoom.**
  A screen scene whose contract also names `ppc` is shot at that many pixels per cell, measured on each picture
  (`modcheck/play_zoom.py`: a probe at the current zoom, then the zoom that gives `ppc`; a rect larger than the screen
  is shot in parts and stitched); a zoom it cannot reach stops the look as COULD NOT LOOK. (The case: a 28-cell gallery
  rect came out at about 38 px per cell, and a judge refused three bars that are read at 64.)
- **a-scene-contract-reads-things-and-earlier-states.**
  A scene's contract may name `thing_reads` (each one read-only `jawa/thing_read` of named fields or properties of the
  things in one of its capture rects, a reply that the tool cut stopping the look as COULD NOT LOOK) and `states`
  (earlier states of the scene, each naming some of its captures and state reads). `judge_beside.py capture <Mod> --sha
  <commit> --scene <scene> --state <name>` takes the program's evidence of the state that the builder has staged, stamped
  with the loaded build, the game process and the game tick, and keeps it with each picture's sha256; the look attaches
  every earlier state that its contract names, under `<state>.<name>` with its own tick. An earlier state with no
  capture, or one taken in another run of the game, for another contract part, or with a picture changed since, stops
  the look as COULD NOT LOOK; one taken on another build is refused with its path to pass; a malformed thing read or
  state is refused when the contract is read. (The case: GimmeSomeSlack wall_lamp_takes_looks, 2026-12-10, look
  LOOK-GimmeSomeSlack-live_game-1-61b91b: the packet read only def, x, z and rot of each lamp, and one frozen look
  cannot show the master switch off, so the judge could decide none of the bar.)
- **the-look-holds-the-game's-lock.**
  From the start of a look at a live game to its seal, the game's driver lock names the look; after the seal it
  names the builder run again.
- **a-look-whose-tick-or-scene-moved-is-taken-again.**
  A look at a live game whose game tick or scene fingerprint at the end differs from the start is void and is taken
  again once.
- **a-look-on-a-build-that-the-game-has-not-loaded-is-refused.**
  With build B deployed after the game loaded build A, a look for B is refused with its path to pass (load the game
  on B). It is never recorded as a verdict on B.
- **a-link-among-the-files-to-copy-is-refused.**
  A link among the files that a room would get, or a path whose real path is outside the allowed list, is refused;
  the room gets copies only.
- **the-prepared-session-reads-only-its-list.**
  A prepared session is launched with a Read tool only, limited to its reading list; the blindness check is red when
  its transcript shows any tool call that is not a Read of a listed file. (Seen red on a real session that ran one
  `grep` against its brief: `fork_measure.py check`.)
- **a-prepared-session-that-holds-the-work-is-red.**
  The blindness check is red when the prepared session's transcript holds a marker of the work that it will judge (a
  path of the mod's files, a commit of the work, an item id), and green when it holds none. (Seen red on a planted
  read and green on a real session.)
- **only-the-recorded-prepared-session-is-forked.**
  A fork starts from the recorded prepared session id only, and is refused when the sha256 of that session's
  transcript differs from the recorded one.
- **a-session-that-was-given-a-packet-is-never-forked.**
  A session that was given the work, or that returned a verdict, is never forked and never asked for a second
  verdict.
- **a-fork-holds-nothing-of-an-earlier-fork.**
  Two forks of one prepared session: the transcript of the second holds no line of the first.
- **a-fork's-spend-is-its-own.**
  The spend recorded for a fork is read from its result's `usage`, not from `modelUsage`, which adds the prepared
  session's usage.
- **no-prepared-session-means-a-cold-start.**
  A look with no prepared session, or with one that the blindness check refuses, starts cold in a room and still
  returns its verdict.
- **the-judge's-unit-gets-a-clean-environment.**
  The launch that the program builds for a judge holds no environment variable of the builder run and no
  session-search tool.
- **the-verdict-is-sealed-before-any-exchange.**
  The verdict of a look is written under the judge's own name in the mod ledger and sealed before the program passes
  any word between the judge and the builder.
- **a-refusal-is-a-record-of-the-refusal-contract.**
  Each Problem of a REFUSE holds the fields that `refusal_contract.py check` requires (`would_pass`, `smallest_fix`,
  `criterion_verdict` among them) and the key of the fault (line item, input or scene id, class of the observed
  result); a refusal that lacks one is refused and the judge is asked once more.
- **a-refusal-still-malformed-after-the-reask-is-set-aside.**
  After that one re-ask, a refusal that is still malformed is set aside with its form errors (`refusals_set_aside` on
  the look record; it binds nothing, and its clause is undecided this round), and the look goes on with the
  well-formed refusals. The input-coverage error (given inputs in no evidence) names no refusal and becomes a form
  note (`form_notes`). The look still stops, as before, when another error names no refusal or no well-formed refusal
  is left.
- **a-clause-repeated-with-one-verdict-is-kept-once.**
  Two refusal records of one clause that give the same `criterion_verdict` are one refusal said twice. Before the contract
  check the tool merges them into one record (`refusal_contract.merge_repeated_clauses`): the evidence of both, the
  `observed`, `would_pass`, `criterion_why` and fix of each joined, the heavier fix cost, the key of the first (the others
  in `also_keyed`). It counts one refusal of the bar, asks the judge nothing, and notes the merge in `evidence_repaired`.
  (Ignition blind look rm-card-look-ignition-1-217d2cbdd869, 2026-12-10: two sound records of `each_effect_once` stopped
  the look after 880,929 weighted tokens.)
- **a-clause-repeated-with-differing-verdicts-goes-back-to-the-judge.**
  Records of one clause with different `criterion_verdict` are never merged, because the tool does not choose a verdict
  for the judge. The one re-ask names each such record by its index, gives the clause and the verdict each record says,
  and carries a `REPAIR:` line (return one record for the clause). A clause still repeated after the re-ask is set aside
  with its form errors like any malformed refusal (`refusals_set_aside`).
- **a-neutral-reader-with-no-verdict-is-asked-again.**
  The neutral reader of a bar's words is told that no tool or file exists and that only the words are judged. A reply
  holds its verdict in any of these forms: JSON as the whole reply, in a fenced block or inside prose, under
  `criterion_verdict` or `verdict`; no prose word is read as a verdict. A reply with none is asked once more with a
  `REPAIR:` line; none again gives `{"criterion_verdict": None, "unread": <why>}`, never a made-up verdict and never a
  stop. (Ignition rm-card-look-ignition-1-6f7ab0f585eb, 2026-12-10: the reader answered with tool calls and the look
  stopped after 1,354,741 weighted tokens.)
- **an-unread-neutral-read-does-not-stop-the-loop-and-is-asked-again.**
  In the judge loop an UNREAD neutral read is neither sound nor flawed: the bar is not stopped, the alarm of the bar's
  refusal stays as it rang, and the neutral reader is asked again at the next refusal of that bar until it gives a verdict.
- **a-look-that-ended-on-a-wait-spends-no-trial.**
  A router wait inside a look (`RouteWait`: no room, a hold or a stop) ends the look with cause `wait`, not `real_stop`.
  The tick starts a fresh look after it even when the visit's tries are spent, and the relaunch's book entry does not
  count the waiting look in `stopped_before`. (Ignition rm-card-look-ignition-1-87f2479a46f8, 2026-12-10, 0 tokens, was
  counted as one of three tries; with the two stops above the tries were spent.)
- **an-input-coverage-error-alone-becomes-a-form-note.**
  After the one re-ask, when every refusal is well-formed and the only remaining contract error is
  `coverage: given inputs in no passed or refused evidence`, the look seals with those refusals and records the
  coverage line in `form_notes` instead of stopping on a malformed verdict. (ExplosiveKnockback blind look,
  2026-12-06 21:13Z.)
- **a-look-classes-missing-inputs-later-stage-flawed-bars-and-polish.**
  A look verdict distinguishes `COULD NOT LOOK` (missing room input or unbuildable check: the program copies missing
  non-forbidden commit files that the room does not hold, as a judged or a support file, into the room once and asks again; if unrepairable, seals `COULD NOT LOOK` with
  `starts_fix=False` and counts no refusal), `LATER STAGE` (bar needs a later stage such as live game or walk: handed
  off as owed work, never holds an offline card open, starts no fix), `BAR FLAWED` (bar criterion itself is flawed:
  routes to criteria repair via the neutral fixer, never starts a mod or check fixer), and `POLISH` (appends one line
  per item to `design/concepts/<Mod>/version/polish.md`, never holds up a bar), beside `REFUSE` for real mod or check
  faults. The judge loop starts a fix step only for `REFUSE`. (Conductor reading of 28 sealed looks across four mods,
  2026-12-06 6:45 PM PST: 24 REFUSE, 0 polish lines.)
- **a-cited-folder-is-read-as-the-given-files-in-it.**
  Before the contract check, a refusal or pass that cites a folder holding given inputs cites those inputs instead
  (`evidence_repaired` on the look record names each folder and its count); a cited path that holds no given input is
  left as cited.
- **an-untested-brief's-refusal-starts-no-fix.**
  The refusal of a look whose brief is not CALIBRATED is stored and shown; it starts no fixer and no neutral fixer,
  and it holds no card.
- **a-verdict-names-what-it-judged.**
  A verdict records the commit; at a live game also the game, the build that the game has loaded and the game tick
  at the start and the end of the look.
- **a-picture-look-counts-on-the-build-that-it-saw.**
  For a line item in scope, a look on build A does not count on build B when a deployed file of the mod
  or a mod of its list changed, also when no file that the line item's check reads changed. (The case: a shared GUI
  style def.)
- **a-fix-that-a-look-has-read-gets-no-fresh-reader-ticket.**
  `fresh_reader.py file` files nothing for a fix that has the sealed verdict of a look, and `fast_add.py status`
  counts that verdict as it counts the ticket.
- **a-look-that-read-outside-its-room-is-void.**
  A look whose transcript shows a read of a path outside its room is void: it is taken again, and it is neither a
  pass nor a refusal. (A second detector; the room is the first.)
- **lane-one-may-reread-its-own-probe-files.**
  A Write of the look's own session shows the judge nothing, and a file that such a Write made (its tool result is
  not an error) is the judge's own: a later Read or Edit of it is no read outside the room, wherever it lies. (Replay
  of Ignition's blind cycle 1 of 2026-12-02: lane 1 found no compiler, installed one and wrote its probes under
  `/tmp/lane1_probe`, and the wall stopped the look on those 15 paths.)
- **lane-one-may-read-its-own-saved-output.**
  The harness's saves of the look's own large tool outputs (its session's tool-results folder) and a regular file
  written at or after the session's first own message (by its Bash, say) are the judge's own. An older file, another
  session's folder and any directory outside the room stay refused; with no timestamp in the transcript the time
  rule is off. (Replay of Ignition's look of 2026-12-03 15:12Z: its own /tmp/lane1_tools report and two saved
  outputs stopped it.)
- **a-wall-stop-names-the-refused-paths.**
  A lane-1 read outside the room still stops the look: a read of the mod's concept folder, of the builder's clone or
  of the ledger, an Edit of a file that the session did not write, and a Read after a Write that failed. The stop
  names each refused path and the transcript, so the cause can be classed without a second run.

### The judge loop

For a mod's line items, the judge loop repeats via forks until a judge passes. The loop stops only on a circle (a broken earlier fix, a repeated fault key, or alternating line items on a shared file), the stage's spend line in the control store (`mod_pipeline.stage_ceiling_tokens`), or a real stop. Pipeline code and the coverage judge keep one full inspection and one check of the repairs (never a third look).

- **a-pass-ends-the-loop.**
  The loop on a line item ends at the first PASS.
- **a-refusal-needs-its-concrete-case.**
  A REFUSE with a Problem that names no input and no wrong result starts no fix and no new look; it is returned to
  the judge once, and then recorded as polish.
- **the-judge-fixes-a-fault-of-the-mod-test-first.**
  After a sealed REFUSE whose `criterion_verdict` is sound, the same judge session is continued as the fixer; its
  fix counts only with a test that was red on the judged commit and is green on the fix.
- **a-refusing-judge-gets-one-fix-step-per-round.**
  When a look refuses several bars in one round, the loop batches the round's actionable refusals into one fix step
  for the refusing judge (holding every refused bar's files together) and then hands the published commit to a new
  blind judge; a refusing judge session is never resumed a second time. (WreckedMachines blind look, 2026-12-07:
  4 refusals in one look resumed the same judge session one refusal at a time.)
- **a-session-at-500k-context-gets-a-fresh-fixer.**
  Before resuming a refusing judge as fixer, the program reads the session's last main-thread turn context
  (`detached_helper.context_tokens`). At or above `FIXER_CONTEXT_ESCAPE_TOKENS` (500,000), it does not pass
  `--resume`; it launches a fresh fixer session in the same room and clone with the sealed refusals and its own
  `RM_JUDGE_FIXER` identity.
- **the-judge-repairs-the-check-it-finds-wrong.**
  The judge that finds a wrong check or scene repairs it. The presented evidence's result does not determine the
  repair. The judge shows a PASS and a FAIL at relevant thresholds.
- **the-fixer-publishes-from-a-clone-not-from-the-room.**
  The fixer step names a clone from the pool as the fixer's second working folder; a publish from the room is
  refused.
- **the-builder-does-not-publish-a-held-file.**
  While a fixer holds a line item, a publish by the builder run of a file that the line item reads is handed back
  with its path to pass; a publish of another file lands.
- **the-next-look-judges-the-published-commit.**
  The look after a mod fix is a fork (or a cold start) on the commit that `./publish` printed; its scope is every line
  item touched since the last judged commit, the builder's changes included; its packet names no Problem of the look
  before.
- **a-fix-that-breaks-an-earlier-fix-stops-both-line-items.**
  When a fix turns red the test that an earlier fix of this version left, and the fixer classes it a real return,
  the loop stops on the line items of both fixes with one NEEDS CONDUCTOR line; the other line items go on. (The
  case: bar A wants alphabetical order, bar B wants the order of entry.)
- **a-test-classed-wrong-stops-no-line-item.**
  When the fixer classes the red test of an earlier fix as wrong for the new behaviour, no line item stops.
  Repair the check and show both outcomes at relevant thresholds. (The case: a test that pins the text "No target".)
- **the-same-key-again-stops-its-line-item.**
  When a look refuses with the key (line item, input or scene id, class of the observed result) that an earlier fix
  of the same line item claimed to repair, the loop stops on that line item with one NEEDS CONDUCTOR line; two
  refusals with the same words and different keys stop nothing.
- **a-check-id-key-is-not-the-same-fault-again.**
  In a blind_round look, a refusal whose key names a check of the test table (not an input or a scene) names only
  the check under challenge. The check gets one planted-fault pass, then a fresh judge validates the original
  repair case without hunting new holes. A refusal during validation starts no second repair of that check.
  A real return still goes red on the earlier regression test. In a live look, the same key still stops.
- **two-line-items-that-take-turns-stop-both.**
  When the refusals of a version go A, B, A between two line items and the fixes between them changed a file in
  common, the loop stops on both with one NEEDS CONDUCTOR line; the same record with no file in common stops
  nothing. (The case: "readable at night" against "does not hide the terrain".)
- **other-runs-files-do-not-count-as-shared-fix-files.**
  Stop 3 counts the paths changed by each published repair commit against its parent. Files that other runs landed
  after the judged commit and before that repair do not belong to the repair. The next look still covers all touched
  line items since the judged commit. Danger: unrelated parallel landings can falsely stop both bars as a circle
  (DirectSun, 2026-12-11). The offline simulation interleaves other runs' commits with disjoint fixes and confirms
  that both bars pass; genuine shared repair files still stop both.
  Census validation still reads the full judged-to-repair interval and refuses a census older than the code.
  Enforced by: `judge_beside.py:run_card_remediation`, `selftest_report_cards.py`,
  `selftest_mod_built.py:t_remediation_refuses_stale_census_before_validation`.
- **three-faults-on-one-bar-do-not-stop-the-loop.**
  Three refusals on one bar, each with a different key and each repaired with no earlier test turned red, stop
  nothing.
- **the-third-refusal-of-a-bar-brings-the-neutral-fixer-and-the-alarm.**
  At the third refusal of one bar in one version, counted across a PASS, the bar's criterion goes to the neutral
  fixer for a read and the alarm `REFUSAL_NOTHING_COULD_EVER_PASS` is raised; the loop on that bar goes on when the
  criterion is read sound.
- **a-repaired-check-owes-a-look.**
  The row of a check or a scene that the builder repaired does not count for its card's exit until a look on the
  repaired check, with its two readings, passed.
- **a-dead-fork-spends-no-trial.**
  A look whose process died is void; it is forked again and counts as no round.
- **the-loop-never-writes-a-pass-of-its-own.**
  Only a judge's PASS completes a look. The program, the fixer and the builder cannot write one.

### A look that ends with a flawed bar text

The judge classes a bar BAR FLAWED when the bar's own text is wrong (the criteria repair route). A loop end that held
one stopped the mod until the Conductor restated the text by hand and cleared the stop (WreckedMachines, look
`rm-card-look-wreckedmachines-1-9afc6745f194`, loop end of 2026-12-12T00:06:59Z; hand repair `cad15ef1bcde`). The tick
now takes that end itself (`maturation_dispatch.decide_blind`, `bar_text_repair.py`).

- **a-look-that-ends-bar-flawed-starts-one-bar-text-repair.**
  When the end of the tick's card look holds one or more flawed bar texts and no other stop, the tick files one
  item and starts ONE bar-text repair run for the mod: not a look and not a mod fixer. A bar's text is flawed when
  the judge classed the bar BAR FLAWED, or when the neutral fixer read its criterion `flawed` at its third refusal.
  The run reads, for each flawed bar, the judge's reason in the sealed rows, the bar's text and its source, the
  user's later words on the mod (`owner_rulings.py --grep`, the ledger's `--owner-said` events) and the newer bars.
  A text that is older than those it restates; it changes no check and no mod file, and it lands the text with its
  record (`bar_text_repair.py record`). When the record is on the tree, the tick starts a fresh look on HEAD with no
  hand clear. The repair run and the fresh look after it spend no try of the look. A repair run that ended with no
  record, or that did not start, stops the mod for the Conductor with its unit or its failure named; one that a
  system failure killed is started again (it spent nothing). (Replay of the
  WreckedMachines loop end above: `inv_smelter_line` classed BAR FLAWED, `no_setting_named` read flawed.)
- **two-texts-of-the-user-that-differ-wait-for-his-choice.**
  When a flawed bar's old text and its new text are both the user's words and give the player different things,
  the run changes neither, and the mod stops in the class `owner` with a line that names both texts with their
  sources and says that the user chooses. Only this end waits for a person.
- **a-bar-flawed-again-after-its-repair-stops-for-the-conductor.**
  One repair run for each look end. When the look after a repair ends with a flawed text on a bar that the repair
  read, the mod stops for the Conductor, naming the bar; no second repair starts (no loop).
- **a-look-end-with-another-stop-takes-no-bar-text-repair.**
  A look end that holds any other stop beside its flawed texts (a refusal's circle, a COULD NOT LOOK, a finding
  recorded as polish, a real stop, the spend line) is not taken by this route: it stops as before.
- **a-bar-text-repair-record-refuses-a-changed-check-or-mod-file.**
  `bar_text_repair.py record` writes no record while the run's tree changes a file outside the mod's text files
  (`record.json`, `journal.md`, `version/bars.md`, `version/build_state.md`, `version/test_table.json`), or a check
  in its test table (a field of `tests` other than `runs_today`); the refusal names each path or check. A restated
  bar needs its old text, its new text and their sources; a choice for the user needs both texts and both sources.

### The builder run and its reload

- **live-wait-uses-only-actionable-orders.** The wait command returns for a write-now or easy-spot order. An account
  warning leaves it waiting and is still delivered by the account hook.

- **a-reload-keeps-the-unit.**
  A session that ends with "state saved, restart me" is followed by a fresh session in the same unit, the same clone
  and under the same game lock.
- **a-reload-spends-no-trial.**
  A reload counts as no trial, no turn, no look and no cycle.
- **a-reload-measures-nothing-again.**
  The rows that the last segment recorded stand for the next segment.
- **the-checkpoint-names-the-game-state.**
  Before a reload at a game, the checkpoint holds the game's name, the deployed build and the staged scene's save.
- **a-new-segment-reconciles-first.**
  The brief of a new segment opens with the reconcile step; with a checkpoint that differs from the live game (a
  staged item that is gone), the segment's packet says "stage again from the save" before any other act.
- **a-cause-record-of-an-older-build-is-marked.**
  In the packet of a new segment, a cause record whose files changed since the build that it names carries the words
  "found on an older build".
- **a-full-context-is-not-a-stop.**
  A run whose context passed the holder ceiling is never ended by the tick for that; the run reloads at its next
  natural boundary.
- **a-waiting-run-wakes-within-fifty-minutes.**
  The wait command that a run is given for a look returns at the latest 50 minutes after its start, with
  the words "still waiting" when the wait is not over.
- **a-wait-returns-when-the-tick-waits-on-the-waiting-run.**
  The wait returns at once, with exit 5 and the tick's line, when a Dispatch tick reading taken after the wait began
  names the waiting run, and no other run, in a row's `waits_on` (the mod's row with `--mod`). A reading from before
  the wait, a row that also names another run, another mod's row, or no readable reading leaves the wait as it was.
- **a-wait-for-a-game-is-the-games-own-queue.**
  `report_cards.py wait` no longer offers `--for game`: a free game is claimed through `game_lock.py wait`, first come
  first served (`design/specs/2026-12-14-queued-game-wait/boundary.md`). A `--for game` is refused with exit 2.

### Spend on the card

- **the-ceiling-is-read-on-the-card.**
  The tokens of a run that crossed cards are split at its card marks; when the sum of one card passes the stage
  ceiling, the run gets the stop order and one NEEDS CONDUCTOR line names that card; a card under its line stops
  nothing.
- **a-mark-is-checked-against-the-acts.**
  Where the acts that a run recorded between two marks (rows, looks, fixes) belong to another card than the mark,
  those tokens count on the card of the acts. (The case: a run that marks a complete card while it works on in-game
  repairs.)
- **every-launch-has-a-card.**
  A look, a judge's fix, a neutral fixer's repair, a preparation and a reload are each booked on the card that the
  program named at the launch. (The case: a builder that spends 20k and judges that spend 2M pass the card's line.)
- **a-segment's-first-tokens-count-on-the-last-card.**
  The tokens of a segment before its first mark count on the card of the last mark of the segment before; a run with
  no mark counts on the first open card. No token is on no card.
- **a-look-taken-again-for-our-fault-counts-and-stops-at-two.**
  A look that is void for a moved game tick or scene, a read outside its room or a refused blindness check counts
  its tokens on its card; the second such look in a row on one scope stops with a NEEDS CONDUCTOR line and is not
  sent a third time.

### Over-measure

- **a-look-with-an-untouched-passed-line-item-is-over.**
  A look whose scope holds a line item that an earlier look passed and that no change touched since files the fixed
  over-measure ticket.
- **his-walk-pass-counts-as-the-earlier-pass.**
  A look whose scope holds a bar that his walk of the last version passed and that no change touched since files the
  fixed over-measure ticket.
- **a-check-run-again-only-for-a-new-session-is-over.**
  A check that a segment ran after a reload, with a clean pass of the segment before and no change that touches it,
  files the fixed over-measure ticket.

## LIMITS (each one with its danger and its evidence)

- **The holder ceiling, 400,000 tokens of context** (`holder_context_ceiling_tokens`). Danger: each request reads the
  whole context, so a context that only grows makes every request dearer. Evidence: the cache-read share of the work
  and driver runs of the three measured versions was 51% to 73% of their tokens; the largest context was 805,000.
  The limit ends no work: the run reloads. It is his number (card of 2026-11-15).
- **The stage ceiling, read on the card** (`stage_ceiling_tokens`). Danger and evidence: as its own page says
  (`design/specs/2026-11-19-stage-ceiling/boundary.md`); the number is his.
- **One hour with the same open line items and no recorded act: a line, never a stop.** Danger: a live run that
  spends and does nothing, unread because it does not end. Evidence: the alarm that exists for this danger and its
  line of 60 minutes (`OPS_MATURATION_IDLE_ADVANCING_MOD`; four advancing mods sat 6 to 9 hours with nothing on them
  on 2026-11-14). The hour ends no work: of 1,373 gaps between two recorded acts of working runs, 10 were longer than
  60 minutes (`measure/act_gaps.py`), so an hour that ended a run would end working runs.
- **Two acts after a stop order, then the cut.** Danger: a run that does not take the order goes on under his hold.
  Evidence: an instruction is not a fence (the prepared session of `fork_measure.py` ran a command against its
  brief). The cut voids only the act in flight.
- **The wake of a waiting run, at least once in 50 minutes.** Danger: a context that leaves the prompt cache is
  written again in full on the next request (a cold resume: a median of 869k weighted, measured, against 320k warm).
  Evidence: `design/specs/2026-11-25-sleep-and-resume/findings.md` (warm up to 57.2 min, cold from 88 min). This is a
  keep-warm, not a deadline: it ends no work.
- **Two looks in a row that our own fault spoiled.** Danger: the same input sent again unchanged, with no end.
  Evidence: the launch that was sent again every tick into one refusal on the night of 2026-11-20
  (`REPAIR_LAUNCH_MOST` in `maturation_dispatch.py`). It ends no judgement of the mod: the Conductor reads the line.
- **The calibration unit's bound, `LOOK_CAL_MAX_S`** (100800 s). Danger: a calibration unit that never ends holds
  every card look behind it. It is the sum of the two rows' `timeout_s` (each the sum of its per-call deadlines:
  blind_round 68400 s, code_fix 10800 s) and one publish (21600 s); the longest measured blind_round paid run took
  305 s (2026-12-02).
- **`LOOK_CAL_TRIES`, two calibration units on one brief.** Danger: a calibration that cannot run (a pool clone that
  will not sync, a publish refused) started again every tick, each a paid run. The stop says why and names the
  result; a changed brief starts the count again.
- **No count of rounds ends the judge loop.** The stops read a circle (a fix breaks an earlier fix; the same key
  again; two line items take turns), the card's spend line and a real stop (`design.md` §5). The counts of his ruling
  of 2026-11-12 bring a read by the neutral fixer and an alarm, and end no loop.
- **Folded look packet (`FOLD_FILES_LIMIT`, 80 entries) and packet/prompt size guard (`PACKET_MAX_CHARS`, 120,000
  characters).** Danger: a room with thousands of shared files puts hundreds of kilobytes of file paths into turn 1
  of every judge fork, bloating context from the first message. Evidence: WreckedMachines blind look on
  2026-12-07T00:53Z listed 4,943 files twice (834 KB, ~210k tokens on turn 1, 6.4M weighted tokens). Folding reduces
  that room to 55 entries (~3.8 KB); `PACKET_MAX_CHARS` stops any remaining runaway packet or prompt as COULD NOT LOOK.
- **Emergency fresh-fixer escape (`FIXER_CONTEXT_ESCAPE_TOKENS`, 500,000 tokens of context).** Danger: resuming a
  judge session whose context is already huge swells it further and burns cache reads on every turn. Evidence: the
  user's ruling on `RIMMANDRAKE_BOUND_JUDGE_LOOK_PACKET_AND_ESCAPE_AT_500K` (2026-12-07). At 500,000 tokens, a fresh
  fixer takes over instead of `--resume`.

- **One bar-text repair run for each look end.** Danger: a repair and a look that take turns on one bar without
  end, each one a paid run (the user's condition of 2026-11-14 about 9 PM PST: "As long as we don't have automated loops
  rejecting/cycling things, we can't get into too much trouble."). Evidence: a text that the judge still reads
  flawed after its repair is a text that the repair could not settle; the Conductor reads it. It ends no other bar's
  route: a flawed text on a bar that no repair read gets its own one run.

## Offline simulation: yes

Yes. The real launch and loop code can read a fixture repository and control store and use substitutes for the
session process, unit manager and game bridge. Section 13 of `design.md` names the launch and stop simulations.
`selftest_live_judge_remediation.py` exercises the Dispatch and foreground entry points, including a published
test-first repair, fresh fork, returned fault key, malformed verdict, advisory refusal, card spend stop and
control stop. Actual deployment, model receipts and the provider's fork require a live reading.

Later lists beside this page: `polish.md` (none yet); `next_version.md` (none yet).
