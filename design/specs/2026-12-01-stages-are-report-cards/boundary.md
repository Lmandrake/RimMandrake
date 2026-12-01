# BOUNDARY: a stage is a report card, one builder run completes the cards, judges are started beside it, Design Version 0.1.0

**A page of promises for machinery that is not built yet.** The design is `design.md` in this folder. Item
`RIMMANDRAKE_MAKE_STAGES_REPORT_CARDS_ONE_RUN_COMPLETES_NO_REBIRTH`. His rulings: the OWNER notes of 12:16 AM and
about 12:19 AM PST 2026-12-01 on that item, and of about 12:12 AM on
`RIMMANDRAKE_SEAT_FRESH_JUDGE_BESIDE_LIVE_GAME_BUILDER_REACTS_LIVE` (`design.md` §1 holds each one word for word).

Code that this page will name when the tickets of `design.md` §14 land:

- `src/RimMandrake/rimflow/judge_beside.py` (new): the room, prepare, look, the judge loop, the blindness check.
- `src/RimMandrake/rimflow/maturation.py`: a card completes by a program.
- `src/RimMandrake/rimflow/maturation_dispatch.py`: the tick's launch decision (`decide`), the ceiling by card, the
  void of an attempt.
- `src/RimMandrake/rimflow/detached_helper.py`: the reload inside the unit.
- `src/RimMandrake/rimflow/overmeasure.py`: looks and reloads.

PLANNED: RIMMANDRAKE_BUILD_JUDGE_BESIDE_ROOM_PREPARE_FORK_SEALED_VERDICT is the first of six build items of this page.

Each promise is owed a test of the same name in one tests file, `src/RimMandrake/rimflow/selftest_report_cards.py`.
That file is not written yet. Each promise names the item that builds it as `(PLANNED: <ITEM>)`.
`src/RimMandrake/Utils/boundary_check.py` counts such a promise as planned until its test runs. The run that builds
an item writes the tests of its promises, sees each one red on a planted fault, and removes its marks. `./publish`
refuses a page whose promise has no mark and no test. So the red state of each build ticket is its mark on this page.

## ACCEPTS (the only inputs these parts are built for)

- **an-advancing-mod-with-locked-bars.** A mod on the advancing list with a locked Design Version, its test table and
  its exit readings (`maturation.py`), not on his hold.
- **a-look-request.** `judge_beside.py look <Mod> <kind> --scope <line items> --sha <commit> [--evidence <folder>]`,
  where each line item is in the mod's test table, the commit is on origin/main, and the evidence folder is under the
  mod's capture folder and holds no link.
- **a-prepared-judge-session.** A session id with the sha256 of its transcript, the reading list that it was prepared
  from, the model, and the time of its last request, as `judge_beside.py prepare` records them.
- **a-verdict.** The judge's answer in the fixed shape: PASS, or REFUSE with each Problem as (line item, promise or
  bar, the concrete case: input and wrong result).
- **a-fix-with-its-test.** A commit on origin/main by a fixer, with one test that was red on the judged commit and is
  green on the fix.
- **a-run-state-file.** The builder run's state file and its `PROGRESS:` notes, as `roles/builder.md` §Your context
  describes them, with the game state in the mod ledger's `session.checkpoint`.
- **card-marks.** One line from the builder run each time it turns to a card (mod, card, time).

## DOES NOT SURVIVE (not handled)

- **a-judge-that-goes-outside-its-room.** The room closes the ways in by what it holds. Where the machine cannot keep
  the judge's unit from reading the builder's clone, a judge that opens a full path outside the room is not stopped.
  The transcript check after the look names only what a tool call shows.
- **a-work-file-that-carries-the-builder's-reasoning.** A comment or a document in the mod that tells the judge why
  the builder thinks the work is right is read by the judge as part of the work.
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
- **two-bars-that-cannot-both-hold-with-no-test-that-shows-it.** The stop "a fix breaks an earlier fix" reads the
  tests that the fixes left. A circle between two fixes of which neither left a test is seen only by the spend line.
- **the-bridge-cannot-say-which-build-is-loaded.** Then the look at a live game reads the load time against the
  deploy time; if neither can be read, the look reads COULD NOT LOOK and is not taken.

## PROMISES

### The cards and the tick

- **a-complete-card-ends-no-run.** (PLANNED: RIMMANDRAKE_COMPLETE_CARD_BY_PROGRAM_NO_RUN_ENDS) With a builder run live on a mod and the exit reading of its Offline build card
  met, `decide` launches nothing on that mod and stops nothing on it.
- **a-program-completes-a-card.** (PLANNED: RIMMANDRAKE_COMPLETE_CARD_BY_PROGRAM_NO_RUN_ENDS) When a card's exit reading is met, the stage record gets the completion with
  `by: program` and the commit that the reading was made on, and no steward run is launched for it.
- **an-unmet-reading-completes-nothing.** (PLANNED: RIMMANDRAKE_COMPLETE_CARD_BY_PROGRAM_NO_RUN_ENDS) A card whose exit reading is not met, or could not be read, is not
  completed, whatever a run or a steward says. A reading that could not be made reads COULD NOT LOOK, never complete.
- **a-completion-on-an-older-commit-counts-by-the-delta-only.** (PLANNED: RIMMANDRAKE_COMPLETE_CARD_BY_PROGRAM_NO_RUN_ENDS) A completion on commit A, read when the mod is at
  commit B, reads complete only when nothing between A and B touches what the card's exit reads. (The case: the tick
  reads green rows for A, the builder publishes B, the tick writes the completion; on B the card reads open.)
- **one-builder-run-for-a-version.** (PLANNED: RIMMANDRAKE_COMPLETE_CARD_BY_PROGRAM_NO_RUN_ENDS) `decide` starts a builder run only for an advancing mod that has open cards
  before his walk, no live run, and no real stop; it never starts a second one.
- **a-judge-owed-and-not-asked-is-started.** (PLANNED: RIMMANDRAKE_COMPLETE_CARD_BY_PROGRAM_NO_RUN_ENDS) A card that owes a look, with no live run that asked for it, gets the
  look from the tick on its next pass.
- **a-failed-line-item-opens-its-cards.** (PLANNED: RIMMANDRAKE_COMPLETE_CARD_BY_PROGRAM_NO_RUN_ENDS) A line item that goes red after its card completed makes each card whose
  exit reads it read open again; no stage record moves back and no run ends for it.
- **a-held-mod-stops-at-the-next-turn.** (PLANNED: RIMMANDRAKE_READ_CEILING_TRIAL_VOID_BY_CARD_AND_ATTEMPT) With his hold or a `pipe off` on the mod, a live builder run is told to stop
  at its next turn, and the tick starts nothing on the mod.
- **the-walk-brief-waits-for-the-other-cards.** (PLANNED: RIMMANDRAKE_COMPLETE_CARD_BY_PROGRAM_NO_RUN_ENDS) The walk-brief reader is started only when every other card before
  his walk is complete.
- **a-look-rides-on-its-run's-slot.** (PLANNED: RIMMANDRAKE_READ_CEILING_TRIAL_VOID_BY_CARD_AND_ATTEMPT) With every run slot held by a builder run that waits for a look, each look
  still starts.

### The judge beside the run

- **the-room-holds-nothing-written-after-the-lock.** (PLANNED: RIMMANDRAKE_BUILD_JUDGE_BESIDE_ROOM_PREPARE_FORK_SEALED_VERDICT) A room built for a look holds the judged tree of the mod's own
  folders as one commit with no message on top of the lock commit; it holds no ledger line, journal line, cause
  record, progress note or verdict that was written after the lock, and no commit message of the work.
- **the-packet-holds-no-word-of-the-builder.** (PLANNED: RIMMANDRAKE_BUILD_JUDGE_BESIDE_ROOM_PREPARE_FORK_SEALED_VERDICT) The packet of a look is built from the allowed fields only; a request
  that carries free text, or a pointer outside the mod's folders and the capture folder, is refused with the field
  named.
- **a-link-in-the-evidence-is-refused.** (PLANNED: RIMMANDRAKE_BUILD_JUDGE_BESIDE_ROOM_PREPARE_FORK_SEALED_VERDICT) An evidence folder that holds a link, or a pointer whose real path is
  outside the allowed folders, is refused; accepted evidence is copied into the room.
- **the-prepared-session-reads-only-its-list.** (PLANNED: RIMMANDRAKE_BUILD_JUDGE_BESIDE_ROOM_PREPARE_FORK_SEALED_VERDICT) A prepared session is launched with a Read tool only, limited to its
  reading list; the blindness check is red when its transcript shows any tool call that is not a Read of a listed
  file. (Seen red on a real session that ran one `grep` against its brief: `fork_measure.py check`.)
- **a-prepared-session-that-holds-the-work-is-red.** (PLANNED: RIMMANDRAKE_BUILD_JUDGE_BESIDE_ROOM_PREPARE_FORK_SEALED_VERDICT) The blindness check is red when the prepared session's
  transcript holds a marker of the work that it will judge (a path of the mod's files, a commit of the work, an item
  id), and green when it holds none. (Seen red on a planted read and green on a real session.)
- **only-the-recorded-prepared-session-is-forked.** (PLANNED: RIMMANDRAKE_BUILD_JUDGE_BESIDE_ROOM_PREPARE_FORK_SEALED_VERDICT) A fork starts from the recorded prepared session id only, and is
  refused when the sha256 of that session's transcript differs from the recorded one.
- **a-session-that-was-given-a-packet-is-never-forked.** (PLANNED: RIMMANDRAKE_BUILD_JUDGE_BESIDE_ROOM_PREPARE_FORK_SEALED_VERDICT) A session that was given the work, or that returned a
  verdict, is never forked and never asked for a second verdict.
- **a-fork-holds-nothing-of-an-earlier-fork.** (PLANNED: RIMMANDRAKE_BUILD_JUDGE_BESIDE_ROOM_PREPARE_FORK_SEALED_VERDICT) Two forks of one prepared session: the transcript of the second holds
  no line of the first.
- **a-fork's-spend-is-its-own.** (PLANNED: RIMMANDRAKE_BUILD_JUDGE_BESIDE_ROOM_PREPARE_FORK_SEALED_VERDICT) The spend recorded for a fork is read from its result's `usage`, not from
  `modelUsage`, which adds the prepared session's usage.
- **no-prepared-session-means-a-cold-start.** (PLANNED: RIMMANDRAKE_BUILD_JUDGE_BESIDE_ROOM_PREPARE_FORK_SEALED_VERDICT) A look with no prepared session, or with one that the blindness check
  refuses, starts cold in a room and still returns its verdict.
- **the-verdict-is-sealed-before-any-exchange.** (PLANNED: RIMMANDRAKE_BUILD_JUDGE_BESIDE_ROOM_PREPARE_FORK_SEALED_VERDICT) The verdict of a look is written under the judge's own name in the
  mod ledger and sealed before the program passes any word between the judge and the builder.
- **a-verdict-names-what-it-judged.** (PLANNED: RIMMANDRAKE_BUILD_JUDGE_BESIDE_ROOM_PREPARE_FORK_SEALED_VERDICT) A verdict records the commit; at a live game also the game, the build that the
  game has loaded and the game tick at the start and the end of the look.
- **a-look-on-a-build-that-the-game-has-not-loaded-is-refused.** (PLANNED: RIMMANDRAKE_BUILD_JUDGE_BESIDE_ROOM_PREPARE_FORK_SEALED_VERDICT) With build B deployed after the game loaded build A,
  a look for B is refused with its path to pass (load the game on B). It is never recorded as a verdict on B.
- **a-look-whose-game-tick-moved-is-taken-again.** (PLANNED: RIMMANDRAKE_BUILD_JUDGE_BESIDE_ROOM_PREPARE_FORK_SEALED_VERDICT) A look at a live game whose tick at the end differs from its tick
  at the start is void and is taken again once.
- **the-blind-round-gives-the-code-second.** (PLANNED: RIMMANDRAKE_BUILD_JUDGE_BESIDE_ROOM_PREPARE_FORK_SEALED_VERDICT) In the blind round, the packet with the code is given only after the
  judge's own tests, written from the bars alone, are committed.
- **a-look-that-read-a-fenced-path-is-void.** (PLANNED: RIMMANDRAKE_BUILD_JUDGE_BESIDE_ROOM_PREPARE_FORK_SEALED_VERDICT) A look whose transcript shows a read of a path outside its room is
  void: it is taken again, and it is neither a pass nor a refusal. (A second detector; the room is the first.)

### The judge loop

- **a-pass-ends-the-loop.** (PLANNED: RIMMANDRAKE_BUILD_JUDGE_LOOP_FIXER_FORK_STOP_ON_CIRCLE) The loop on a line item ends at the first PASS.
- **a-refusal-needs-its-concrete-case.** (PLANNED: RIMMANDRAKE_BUILD_JUDGE_LOOP_FIXER_FORK_STOP_ON_CIRCLE) A REFUSE with a Problem that names no input and no wrong result starts no
  fix and no new look; it is returned to the judge once, and then recorded as polish.
- **the-refusing-judge-fixes-test-first.** (PLANNED: RIMMANDRAKE_BUILD_JUDGE_LOOP_FIXER_FORK_STOP_ON_CIRCLE) After a sealed REFUSE, the same judge session is continued as the fixer;
  its fix counts only with a test that was red on the judged commit and is green on the fix.
- **the-builder-does-not-publish-a-held-file.** (PLANNED: RIMMANDRAKE_BUILD_JUDGE_LOOP_FIXER_FORK_STOP_ON_CIRCLE) While a fixer holds a line item, a publish by the builder run of a
  file that the line item reads is handed back with its path to pass; a publish of another file lands.
- **the-next-look-judges-the-published-commit.** (PLANNED: RIMMANDRAKE_BUILD_JUDGE_LOOP_FIXER_FORK_STOP_ON_CIRCLE) The look after a fix is a fork (or a cold start) on the commit that
  `./publish` printed; its scope is every line item touched since the last judged commit, the builder's changes
  included; its packet names no Problem of the look before.
- **a-fix-that-breaks-an-earlier-fix-stops-both-line-items.** (PLANNED: RIMMANDRAKE_BUILD_JUDGE_LOOP_FIXER_FORK_STOP_ON_CIRCLE) When a fix turns red the test that an earlier fix of
  this version left, the loop stops on the line items of both fixes with one NEEDS CONDUCTOR line; the other line
  items go on. (The case: bar A wants alphabetical order, bar B wants the order of entry.)
- **the-same-fault-again-stops-its-line-item.** (PLANNED: RIMMANDRAKE_BUILD_JUDGE_LOOP_FIXER_FORK_STOP_ON_CIRCLE) When a look refuses with the concrete case that an earlier fix of the
  same line item claimed to repair, the loop stops on that line item with one NEEDS CONDUCTOR line.
- **three-faults-on-one-bar-do-not-stop-the-loop.** (PLANNED: RIMMANDRAKE_BUILD_JUDGE_LOOP_FIXER_FORK_STOP_ON_CIRCLE) Three refusals on one bar, each with a different concrete case
  and each repaired with no earlier test turned red, stop nothing.
- **the-third-refusal-raises-a-sign-and-no-stop.** (PLANNED: RIMMANDRAKE_BUILD_JUDGE_LOOP_FIXER_FORK_STOP_ON_CIRCLE) At the third refusal on one line item in one version, counted
  across a PASS, one NEEDS CONDUCTOR line is written with the history of the rounds, and the loop goes on.
- **a-dead-fork-spends-no-trial.** (PLANNED: RIMMANDRAKE_BUILD_JUDGE_LOOP_FIXER_FORK_STOP_ON_CIRCLE) A look whose process died is void; it is forked again and counts as no round.
- **the-loop-never-writes-a-pass-of-its-own.** (PLANNED: RIMMANDRAKE_BUILD_JUDGE_LOOP_FIXER_FORK_STOP_ON_CIRCLE) Only a judge's PASS completes a look. The program, the fixer and the
  builder cannot write one.

### The builder run and its reload

- **a-reload-keeps-the-unit.** (PLANNED: RIMMANDRAKE_RELOAD_BUILDER_CONTEXT_INSIDE_UNIT_GAME_STAYS) A session that ends with "state saved, restart me" is followed by a fresh session in
  the same unit, the same clone and under the same game lock.
- **a-reload-spends-no-trial.** (PLANNED: RIMMANDRAKE_RELOAD_BUILDER_CONTEXT_INSIDE_UNIT_GAME_STAYS) A reload counts as no trial, no turn, no look and no cycle.
- **a-reload-measures-nothing-again.** (PLANNED: RIMMANDRAKE_RELOAD_BUILDER_CONTEXT_INSIDE_UNIT_GAME_STAYS) The rows that the last segment recorded stand for the next segment; a check
  that the next segment runs with no change that touches it is read by the over-measure program as over.
- **the-checkpoint-names-the-game-state.** (PLANNED: RIMMANDRAKE_RELOAD_BUILDER_CONTEXT_INSIDE_UNIT_GAME_STAYS) Before a reload at a game, the checkpoint holds the game's name, the
  deployed build and the staged scene's save.
- **a-new-segment-reconciles-first.** (PLANNED: RIMMANDRAKE_RELOAD_BUILDER_CONTEXT_INSIDE_UNIT_GAME_STAYS) The brief of a new segment opens with the reconcile step; with a checkpoint
  that differs from the live game (a staged item that is gone), the segment's packet says "stage again from the
  save" before any other act.
- **a-cause-record-of-an-older-build-is-marked.** (PLANNED: RIMMANDRAKE_RELOAD_BUILDER_CONTEXT_INSIDE_UNIT_GAME_STAYS) In the packet of a new segment, a cause record whose files changed
  since the build that it names carries the words "found on an older build".
- **a-full-context-is-not-a-stop.** (PLANNED: RIMMANDRAKE_RELOAD_BUILDER_CONTEXT_INSIDE_UNIT_GAME_STAYS) A run whose context passed the holder ceiling is never ended by the tick for
  that; the run reloads at its next natural boundary.

### Spend, trials and voids

- **the-ceiling-is-read-on-the-card.** (PLANNED: RIMMANDRAKE_READ_CEILING_TRIAL_VOID_BY_CARD_AND_ATTEMPT) The tokens of a run that crossed cards are split at its card marks; the stage
  ceiling stops the card whose sum passed it, with a NEEDS CONDUCTOR line, and no other card.
- **every-launch-has-a-card.** (PLANNED: RIMMANDRAKE_READ_CEILING_TRIAL_VOID_BY_CARD_AND_ATTEMPT) A look, a judge's fix, a preparation and a reload are each booked on the card that
  the program named at the launch. (The case: a builder that spends 20k and judges that spend 2M pass the card's
  line.)
- **a-segment's-first-tokens-count-on-the-last-card.** (PLANNED: RIMMANDRAKE_READ_CEILING_TRIAL_VOID_BY_CARD_AND_ATTEMPT) The tokens of a segment before its first mark count on the
  card of the last mark of the segment before; a run with no mark counts on the first open card. No token is on no
  card.
- **a-void-voids-the-attempt-in-flight.** (PLANNED: RIMMANDRAKE_READ_CEILING_TRIAL_VOID_BY_CARD_AND_ATTEMPT) A killed run voids the look, the scene run or the fix that was in flight;
  the rows that it recorded with their build identity stand.
- **a-void-run's-spend-follows-his-card.** (PLANNED: RIMMANDRAKE_READ_CEILING_TRIAL_VOID_BY_CARD_AND_ATTEMPT) The spend of an attempt that a system failure voided is taken off the
  ceiling as his card of 2026-11-18 says, as today.
- **a-look-taken-again-for-our-fault-counts-and-stops-at-two.** (PLANNED: RIMMANDRAKE_READ_CEILING_TRIAL_VOID_BY_CARD_AND_ATTEMPT) A look that is void for a moved game tick, a fenced
  read or a refused blindness check counts its tokens on its card; the second such look in a row on one scope stops
  with a NEEDS CONDUCTOR line and is not sent a third time.

### Over-measure

- **a-look-with-an-untouched-passed-line-item-is-over.** (PLANNED: RIMMANDRAKE_EXTEND_OVERMEASURE_TO_JUDGE_LOOKS_AND_RELOADS) A look whose scope holds a line item that an earlier look
  passed and that no change touched since files the fixed over-measure ticket.
- **a-check-run-again-only-for-a-new-session-is-over.** (PLANNED: RIMMANDRAKE_EXTEND_OVERMEASURE_TO_JUDGE_LOOKS_AND_RELOADS) A check that a segment ran after a reload, with a clean pass
  of the segment before and no change that touches it, files the fixed over-measure ticket.

## LIMITS (each one with its danger and its evidence)

- **The holder ceiling, 400,000 tokens of context** (`holder_context_ceiling_tokens`). Danger: each request reads the
  whole context, so a context that only grows makes every request dearer. Evidence: the cache-read share of the work
  and driver runs of the three measured versions was 51% to 73% of their tokens; the largest context was 805,000.
  The limit ends no work: the run reloads. It is his number (card of 2026-11-15).
- **The stage ceiling, read on the card** (`stage_ceiling_tokens`). Danger and evidence: as its own page says
  (`design/specs/2026-11-19-stage-ceiling/boundary.md`); the number is his.
- **The wake of a waiting run, at least once in 50 minutes.** Danger: a context that leaves the prompt cache is
  written again in full on the next request (a cold resume: a median of 869k weighted, measured, against 320k warm).
  Evidence: `design/specs/2026-11-25-sleep-and-resume/findings.md` (warm up to 57.2 min, cold from 88 min). This is a
  keep-warm, not a deadline: it ends no work.
- **Two looks in a row that our own fault spoiled.** Danger: the same input sent again unchanged, with no end.
  Evidence: the launch that was sent again every tick into one refusal on the night of 2026-11-20
  (`REPAIR_LAUNCH_MOST` in `maturation_dispatch.py`). It ends no judgement of the mod: the Conductor reads the line.
- **No count of rounds ends the judge loop.** The stops read a circle (a fix breaks an earlier fix; the same fault
  again), the card's spend line and a real stop (`design.md` §5).

## Offline simulation: yes

The tick's launch decision and the judge loop are simulated offline as the real code against a fake clock, planted
facts and a fake judge that returns planted verdicts (`design.md` §13). The fork and the prompt cache are measured
live (`fork_measure.py`). The reload inside the unit is shown once live on a planted case.

Later lists beside this page: `polish.md` (none yet); `next_version.md` (none yet).
