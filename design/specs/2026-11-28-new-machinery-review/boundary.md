# Boundary: new machinery is read beside its writing run

Code: `src/RimMandrake/rimflow/new_machinery_review.py`.
Tests: `src/RimMandrake/rimflow/selftest_new_machinery_review.py`.

## ACCEPTS

- **published-additions.** The writing run supplies its own published commit SHAs, oldest first, before it ends.
  A path is new when one of those commits adds it to origin/main and it is still present there. The current
  `pipeline_files` patterns define which paths are pipeline machinery. Detached runs identify themselves by unit.

## DOES NOT SURVIVE

- An unavailable reader leaves the read unfinished. Retry the same published commit through the inline reader.

## PROMISES

- **a-run-that-adds-a-pipeline-script-reads-it-beside-the-run.** The same independent read covers each new matching
  file at its published commit. The older `file` command goes through the same reader and opens no ticket.
- **the-legacy-command-reads-additions-only.** Edits, unmatched paths and paths removed from origin/main add no work.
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

- The writer publishes and waits for the sealed read. For review tickets already in the ledger, the lane keeps
  both their briefs and their record checks.
