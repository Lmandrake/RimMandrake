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

- **the-legacy-command-reads-additions-only.** Edits, unmatched paths and paths removed from origin/main add no work.
- **the-ticket-check-holds-on-a-review-record.** Every named path must have a READ-CLEAN record on its present
  bytes or a FLAGGED record. The check distinguishes review debt from a reading it could not make.
- **the-writing-run-is-never-the-reviewer.** The ticket carries the writer's identity. The review starts in a new
  run, and its independence check refuses the writer.

## LIFE CYCLES

- The writer publishes and waits for the sealed read. For review tickets already in the ledger, the lane keeps
  both their briefs and their record checks.
