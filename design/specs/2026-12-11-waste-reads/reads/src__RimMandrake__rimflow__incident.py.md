# Waste and rot: `src/RimMandrake/rimflow/incident.py`

Queue position 16, read whole: all 1,306 lines; origin/main `2ccb1bbe07c7ac52a576b054da7320b4f3377ef0`, source commit
`06d4bd2887d70593c13134f88d31fbfb302946a6`, SHA-256
`5fe8e3c6ac11034ecdd0d44060ddd98d9af1b5d185c559279384b2763a2465d9`.
Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`.

## Preflight

2026-12-16 01:25:07 PST: hook silent, origin fetched, local source matches origin/main. No newer whole/clean
completion was found; BENCH flag162 remains (newer than the queue's Nov14clean). Only this ticket service and
refresh timer ran. Parent owned scene_names.py and earlier publication/fresh reads; no other ticket worker held
incident.py. No source, central queue, review status, flag or ledger was changed.

## Measured append/full-read growth

`dispatcher.incident_step` calls its incident reader once per enabled tick; `incident_obs` supplies
`incident.read_rows`, then `incident.step` folds the whole told journal. `_append` retains event deltas and signal
rows. Acknowledgment, outcome, line and signal paths append; read_rows/fold consume all retained history.
`incidents.json` is a current display snapshot, not a resume checkpoint for step: the next tick still loads told.jsonl.

Read-only input snapshot: `/mnt/d/ClaudeWork/rimmandrake/ops_watch/told.jsonl` contained1,031,628bytes/1,173rows.
The trailing24hours had168rows totaling165,362bytes, using `t` where present and otherwise `at`/`told_at`.
This is one measured window, not a projected fixed growth rate. Repository production source/service searches found
no told-journal truncation, archive, rotation or incremental index. `ops_episodes.evict` prunes closed episode
summaries, not the told journal it also reads. Per-run full scan input therefore grows with appended history.

History has required readers: relapse windows, acknowledgment quotes, consumed signal line numbers, applied handoff
keys and once-daily deep-read detection. Ad hoc trimming would change these contracts. Return an incremental
replay/checkpoint design with fix:null rather than adding a cache/index in this whole read. Current per-tick elapsed
scan/fold time, tick count, peak memory and daily processor total are COULD NOT LOOK; no daily saving is claimed.

```json
{"id":"incident-told-full-replay-growth","class":"problem","reason":"unbounded-growth","page_entry":"dispatcher.incident_step→incident.read_rows/step each enabled tick","why":"append retains told.jsonl deltas/signals while read_rows/fold replays the whole input; live journal1031628bytes/1173rows gained168rows/165362bytes in trailing24h and no source rotation/index was found; a shared checkpoint must preserve signal cursors, relapse quotes, deep-read markers and handoff keys; current scan latency unknown","fix":null}
```

## Other recurring work and contracts

The dispatcher event callback memoizes the ledger reading in one per-observation cache. Multiple events() calls
inside step therefore do not by themselves prove multiple whole ledger scans. Readings supplied to the pure step
share that tick's status; handoff reads use the existing reader. Revisit clocks explicitly discount aging and
program-band routes skip model calls as contracted. Trigger and legacy-news policies serve plans with and without
a trigger, not conflicting deciders for one input. Retired-family checks still resolve retained incidents whose
collectors were intentionally removed; their retirement is the reason for the branch, not proof it is dead.

Relevant callers, both incident clerk/news boundary pages whole, episode-retention reader and matching trigger/news
tests were inspected. No other significant Problem established. Source unchanged; no broad tests, real incident
step execution, model door or live write ran. This settles historical whole-read evidence, declares no clean-code
verdict, and clears no flag.
