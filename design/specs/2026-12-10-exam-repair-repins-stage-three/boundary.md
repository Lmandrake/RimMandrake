# BOUNDARY: a stage 4 exam repair re-pins the accepted stage 3 result, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/designer_stage.py` (`repin_exam_repair`, called by `close_run` after a done stage 4 result;
`stale_stage` and `reopen_if_stale` are the check it keeps unchanged). Each promise has a test of its name in
`src/RimMandrake/rimflow/selftest_designer_exam_repair_repin.py`. Written 2026-12-10 by the direct line
`RIMMANDRAKE_REPIN_STAGE_THREE_WHEN_STAGE_FOUR_REPAIRS_THE_TREE`.

## What this guards, and what it must not stop guarding

- **The danger the stale check guards** (`stale_stage`): a design file that stage 3 accepted was changed after that, and
  no exam read the change. A stage 4 or 5 result built on it would certify a tree nobody examined.
- **The harm of the old behaviour.** `designer_exam.md` step 7 has the stage 4 run repair the tree when the exam fails.
  The accepted stage 3 result still pinned the tree from before the repair, so the next open sent the concept back to
  stage 3 and erased the done stage 4 result. Measured on Contagion 2026-12-10: run 1796900107 repaired the core leaf
  `shelter_in_lead` (dcdc7c3cb3) and passed the exam 20 of 20; 51 s after its close the concept was back at stage 3.
  Cost: one stage 3 run (238,076 tokens) and one more stage 4 run.
- **The danger that the exam repair is not that kind of change.** That repair is read by the exam: exam.json is frozen
  against the repaired tree and sheet (`exam_errors`). So only a change that the closing stage 4 run itself made, that
  its accepted exam read, and that touches only the tree and the sheet, is re-pinned.

## ACCEPTS (the only inputs this is built for)

- **a-done-stage-4-close.** `close_run` of an accepted `done` result at stage 4, with the run's open-time `inputs`
  in `stage.json` `running`, an accepted stage 3 result with its `inputs`, and an exam.json with `inputs` {tree, sheet}.

## DOES NOT SURVIVE (not handled)

- **a-hand-edit-during-the-run.** A tree or sheet edit made by hand while the stage 4 run works, and read by the passed
  exam, cannot be told from the run's own repair: both are re-pinned. The exam read it, so the danger stays guarded.
- **a-repair-of-scenes-floor-or-root.** A change to scenes.json, floor.json, record.json's root or his words is no
  step 7 repair: nothing is re-pinned, stage 3 stays stale and the next open returns to stage 3 as before.

## PROMISES (each one is owed a test of the same name)

- **exam-repair-repins-stage-three.** A stage 4 run that changed the tree or the sheet, and whose accepted exam is frozen
  against the changed files, leaves stage 3's pin on the changed hashes (a `repinned` row and an `exam_repair_repin`
  history row name the run), `stale_stage` None, the done stage 4 result kept and the concept at stage 5.
- **a-tree-change-outside-an-exam-repair-still-reopens-stage-three.** A change made by hand between runs, one that was
  already in the files when the stage 4 run opened, one that also moves scenes.json, one that exam.json is not frozen
  against, and a change in a close that was rejected still reopen stage 3. The helper acts at stage 4 only.

## LIMITS

- None added. Removed: none. The stale check's only change is that it no longer fires on the exam's own repair.

Later lists beside this page: `polish.md` and `next_version.md` (none yet).
