# Waste and rot: `src/RimMandrake/rimflow/work_bundle_monitor.py`

Queue position 10, whole read: all 1,802 lines, origin/main `be99e6cad0`, source commit
`ec1148e6527c0be04a2e45f7fc28928e63397cd3`, SHA-256
`a743c5a3cdde27422b21ef95f32d0a319672b8bf77d90dd29fb148f54293e235`.
Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`.

## Preflight

2026-12-16 01:16:20 PST: hook silent; origin fetched; source matched origin/main. No newer whole/clean source read
was found in current review records or standard-scan/waste-read evidence. BENCH flag142 remains. Only this ticket's
service and the read-refresh timer ran; parent owned scene.py analysis and fresh readers owned earlier changed tests.
No other ticket worker owned this source. No ledger, flag or clean-review status was changed.

## Reachable work, counts and outcome

The static timer chain through maturation_now reaches `latest`, not `gather` or `daily`.
`maturation_now.monitor_page` and `delegated_digest.monitor_read` each read the one latest.json summary. They do not
rescan transcripts or start a model to render the page. The explicit daily service runs once at06:30; its commands
can also be run manually. The temporary monitor's boundary page still names its evaluation purpose; no retirement
order was found, so its age alone is not evidence of rot.

`gather` reads detached records, bundle records, ledger, stage moves and review history once per measurement.
`measure.day_rows` processes today's runs, the disjoint ripe day, and the preceding day; only selected runs read
their main transcript until the first edit. Full transcript scans for published SHAs are limited to recently
launched bundles; later judge excerpts answer a different question at each set-down time. The review history is
currently8.8MiB on disk (du allocated total); full scans occur in measurement, not page rendering. No elapsed scan
cost or running daily invocation count was measured, so this size is not asserted as significant waste.

The polish probe makes a disposable two-commit repository once per measurement, then shares the result across both
comparison windows; it proves zero detection as the contract requires. Regressions use two different time windows.
The model report is one daily summary and judge calls are per set-down/backward move by contract. No model door
was invoked in this audit. No conflicting duplicate verdict or retired accepted format was demonstrated.

No new measured waste/rot Problem established. Historical close/reopen tracking and missing-data distinctions
remain necessary to the stated report, not redundant deciders. Daily retained bytes, dispatch transcript sizes,
invocation frequency, elapsed time and peak memory remain unknown. Source unchanged; no broad tests were run for
this whole read. This settles historical read evidence, not clean-code status, and clears no flag.
