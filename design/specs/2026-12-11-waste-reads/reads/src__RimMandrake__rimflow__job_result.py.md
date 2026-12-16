# Waste and rot: `src/RimMandrake/rimflow/job_result.py`

Queue position 22, read whole: all 1,194 lines; origin/main `e5aa04c67cbdb74a8b0fdd46ec1e7776aa766cd3`,
source commit `9ebfeab3884f7668a701252e1b983d029c7431b1`, SHA-256
`4177633eabf17f62d68c8efabf54acb40157287d31939da06b03e40b731a9c50`.
Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`.

## Preflight

2026-12-16 01:38:16 PST: stop hook silent, account gate YES, origin fetched, source equals origin/main. No newer
whole/clean evidence found; BENCH flag 557 retained. Only this ticket service and refresh timer ran. Parent owned
earlier publishing and fresh readers; the dirty fresh_read_beside source/test/page belonged to this job's position
21 unit. No other ticket worker held job_result.py. No source, review status, central queue, flags or ledger changed.

## Recurring work and measured check

`detached_helper.finish`, `whole_jobs.record_end` and component-record writers call these validators/readers.
The end step intentionally performs no LANDED network fetch; only the explicit strict writer command fetches once,
then checks each landed SHA's existence, ancestry and live revert chain. Revert-of-revert traversal answers the
stated landed-byte contract; it is not replaced by a simple ancestor check. The per-SHA calls concern different
commits, and no repeated identical SHA workload or expensive current revert chain was measured.

`_end_source` deduplicates candidate file paths before reading them, then returns the first file containing template
fields. `read_for_end` parses that returned body without another file open. `end_reading` and the separate form-repair
fault list can each check the same result at different caller sites; those are short job result files, and no material
repeated-check cost was established. The strict CLI opens its result twice (format check and landed check); that
manual short-file shape alone is not a significant finding.

Read-only production-function probe on the recorded Cold Storage result
`/home/mandrake/rm/runs/conductor_jobs/74fcf35fb0f84e78939ada9a9ab88136/RESULT.md`: `check_text` returned zero faults,
called the glossary reader 17 times, opened zero ledger shards and elapsed 0.0182 s in this observation. The helper
creates a new guiding-prose Tree per free-text field, but its item ledger is lazy; the observed input did not read
that ledger. A claim that every field always replays the ledger would be false. This small measured case establishes
no material cost Problem; elapsed under other result sizes, item-bearing text, filesystem/cache states and per-day
invocation counts remain COULD NOT LOOK. No daily cost is inferred.

## Contracts, outcome and validation scope

Read the result-form and component-record boundaries whole, relevant end/form-repair callers, guiding-prose helper
entry points and associated tests. Legacy COULD NOT LOOK is accepted by non-refusing readers while new writer text
uses NOT READ; that distinction is a current compatibility contract, not a conflicting decider. Fixed-list record
validators intentionally apply different required fields for different record kinds. No documented retirement of
those accepted records was found. No significant measured waste/rot Problem established.

Source unchanged; no broad tests, git fetch through job_result, real form repair, model, game or live write ran.
The probe read existing inputs only and wrote no outside artifact. Current peak memory, large-result latency,
retained-history growth and live end frequency are unknown. This historical whole-read evidence makes no clean-code
claim and clears no flag.
