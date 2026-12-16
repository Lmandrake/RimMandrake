# Whole waste read: run_alive.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 18.
Read whole: all 1,209 lines (60,129 bytes), origin/main `6e9e41b104c893f633a604698e6999f4f15522e5`;
source commit `d12853dabd1b868f281ed898d85834c81778671c`, SHA256
`e5d48ca6827492882651e52a3cb6b4adb77465dc4917be0121f0cb4baddc42a3`.
Four contiguous chunks covered 1-310, 311-620, 621-930 and 931-1209 without truncation.

## Before the read

2026-12-16 01:29:13 PST: hook silent, origin fetched, source bytes equal origin/main. No later clean or explicit
whole-read completion was found. Later flags alone do not settle this historical read: BENCH.jsonl:1049 and
OUTSIDE_REVIEWER.jsonl:95 under code_review/flags remain debt. Only this ticket's service and the read-refresh
timer ran. The ordered worker owned refusal_contract.py and same-job fresh readers owned earlier changed tests;
no other worker claimed run_alive.py. No clean or unflag record is written by this audit.

## Measured growing full reader

`lane_look` keeps one JSON file per job in the local run_alive/lanes directory. Updates replace that job's file;
new job ids add files. `lane_looks`, called by each host relay through `run_alive.py lanes`, loads every local
look before keeping only those inside LIVE_S. Unlike relayed_lanes, the local directory has no expiry branch.
Repository searches for lane_path/read_lane/lane_looks found only this module and its tests, with no source
cleanup or incremental freshness index for these local files.

Read-only snapshot at 01:33 PST: `/mnt/d/ClaudeWork/rimmandrake/dispatcher/run_alive/lanes` held 94 files,
153,908 bytes; 6 had a fresh looked_at. Of these files, 81 had first_looked_at inside the trailing day and
currently occupied 137,325 bytes. This is a count of new job entries and their current footprint, not gross
appended bytes or a forecast; four older rows had no readable first-look time. A production-function probe of
`lane_looks` opened all 94 JSON records to return 6 fresh looks, taking 0.559061 seconds in that observation.
No daily invocation count or time saving is inferred.

```json
{"id":"local-lane-look-store-growth","class":"problem","reason":"unbounded-growth","page_entry":"rm-run-alive.timer host relay calls run_alive.py lanes -> lane_looks","why":"new jobs add local look files while lane_looks loads every retained JSON file before freshness filtering; the store held94files/153908bytes with81new job entries in the trailing day, while94reads returned6fresh looks in0.559061s; a bounded reader or lifecycle-aware retention contract must preserve per-job once-only tells and work history, and none was built in this read","fix":null}
```

Refusal family `code_review`: evidence `lane_path`, `lane_look` and `lane_looks`; observed growing full reads;
would_pass identical fresh looks without reading the entire historical job set; smallest_fix define retention
against the job lifecycle or a shared incremental fresh-look reader. No job history is deleted. The correct
retention/freshness contract must preserve once-per-job tell state if a job resumes; an ad hoc age trim is not
installed in this audit. The existing one-day relay cleanup bounds relayed copies only.

## Other paths and unknowns

The beat's per-run lease checks read origin and the clone before appending; another lease can fence a run between
checks, so no shared stale origin view was introduced. `mod_of` fallback is still an accepted path named on the
boundary page. `lane_units` batches the systemctl listing, and each job batches its Windows image query. The
newest-file census scans a clone and its job directory because the promise allows a write at any path; no equally
fresh cheaper replacement was established. The last-message reader starts at the final megabyte and falls back
to the full transcript only when the tail has no message. Renewal and resumed/lapsed lines make separate state
observations. No demonstrated conflicting decider, unreachable public interface or retired requirement was found.

Three read-only `read_proc_cpu` self queries took 0.000421, 0.000111 and 0.000077 seconds. The repeated boot-time
read was not treated as a material Problem from those observations. `/proc/stat` reports st_size zero because
it is virtual; this is not a zero-byte cost measurement. Process-tree, Windows and lease safety rules were not
changed. No beat, renewal, remote command, process ending, Conductor message or game action was run. Full beat
latency, remote relay cadence, peak memory and total retained-history cost remain unmeasured. Source unchanged;
this historical read retains the flags and the measured shared-retention debt.
