# Boundary: a writing run files the blind review of new machinery

Code: `src/RimMandrake/rimflow/new_machinery_review.py`.
Tests: `src/RimMandrake/rimflow/selftest_new_machinery_review.py`.

## ACCEPTS

- **published-additions.** The writing run supplies its own published commit SHAs, oldest first, before it ends.
  A path is new when one of those commits adds it to origin/main and it is still present there. The current
  `pipeline_files` patterns define which paths are pipeline machinery. Detached runs identify themselves by unit.

## DOES NOT SURVIVE

- **a-run-that-does-not-file.** As with the fresh reader, the standing lines in the brief bind the writing run to
  file before it ends.
- **a-filing-that-cannot-land.** The tool returns the filing refusal. Retry with the same published commits.

## PROMISES

- **a-run-that-adds-a-pipeline-script-files-one-review-ticket.** One filing covers the run's new matching paths.
  It leaves out READ-CLEAN and FLAGGED paths and repeats of the same filing. Every brief carries the rule.
- **a-run-that-only-edits-files-none.** Modifications alone file nothing. Unmatched paths and paths no longer on
  origin/main file nothing.
- **the-lane-offers-the-review-ticket.** With room and the normal gates open, the lane starts an Opus run that did
  not write the files. The brief names the files, their boundary pages and their tests, and assigns
  `roles/code_review.md`. The dispatcher reads the page and test locations. The reviewer runs the tests and starts
  without the writer's history or diff. When the lane cannot read its bundle facts, the review is a run of its own.
- **the-reviews-of-a-day-fold-into-one-bundle.** A review ticket has the home `pipeline:read-machinery`
  (`work_bundle.system_of`), so the ready reviews start as one work bundle, held like the reader bundles (until 5 are
  ready or the hold time ends, while every slot is busy; a free slot starts them at once, work bundles boundary
  the-hold-yields-to-idle-room). The bundle brief carries each review's whole blind brief (`review_fold_text`: role,
  independence check, files, pages, tests, no diff, no member history). The bundle's worker wrote none of the files, so
  each review stays blind. Why: on 2026-11-28, 9 of the lane's 49 runs on Archmagi in 24 h were lone reviews (item
  RIMMANDRAKE_FILL_WORK_BUNDLES_MEDIAN_ONE_THREE_DAYS_RUNNING).
- **the-ticket-check-holds-on-a-review-record.** Every named path must have a READ-CLEAN record on its present
  bytes or a FLAGGED record. The check distinguishes review debt from a reading it could not make.
- **the-writing-run-is-never-the-reviewer.** The ticket carries the writer's identity. The review starts in a new
  run, and its independence check refuses the writer.

## LIFE CYCLES

- The writer publishes its changes and files one ticket. The lane starts the blind review. A clean read records
  READ-CLEAN. A significant fix goes through the existing fresh-reader ticket. When every file has a record,
  the lane can close the initial review ticket.
