# Whole waste read: publish_watchdog.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 25.
Read whole: all 975 source lines (51,192 bytes), in contiguous chunks 1–325, 326–650 and 651–975 without truncation.
Origin/main after the pre-read fetch: `33eeffcd1d24c4634078d43c8cd9f137f42be567`; source commit
`3102b7af535a7aa6c3e4080a1715a08c446f421b`, SHA256
`5576584380eb89778a857cbc2e5c3677c56a99750901b6bf7f4c6f144c1071d5`.

## Preflight and ownership

2026-12-16 01:44:42 PST: hook silent, origin fetched, source bytes equal origin/main. Exact-path searches found no
newer whole/clean read; BENCH flag 297 remains. The only ticket service was this job, plus the door-refresh timer.
The ordered worker owned whole_jobs.py analysis and report; prior fresh readers had finished. No other ticket
worker owned publish_watchdog.py. No queue, flags or clean-review record was changed by this audit.

## Measured repeated timing reads and local repair

The shipped rm-publish-watchdog.timer runs each minute after the preceding tick ends. Each tick inspects live wide
slot holders. `_holder_progress_sig` read the same timing journal once per live holder, although that observation
belongs to the entire door. The boundary already promises new timing bytes/lines as progress; it now names one
shared timing observation per tick. Per-holder check output and check-slot observations remain per-holder.

The red-first two-holder fixture kept exact timing signatures but counted two whole timing reads on both ticks,
where one was expected. A second tick with an appended line must see the new byte and line count. The local
repair reads the timing observation once before the holder loop and passes that tuple into each signature.
No live holders means no timing read. There is no persistent cache, new index, log trim or new limit.

Read-only production input snapshot: `/mnt/d/ClaudeWork/logs/rimmandrake/publish_door.jsonl` held 35,763,281 bytes,
5,492 rows. Copying that exact snapshot into a disposable fixture and comparing the old and repaired production
signature functions for two holders gave identical signatures, SHA256
`3033445a63f5bcebc3f4bf9a8844218f2856da1e5875c29b5b2570817866c651`, with whole timing reads 2 → 1.
Three separate read-only `_file_progress` calls took 0.217378, 0.215499 and 0.202568 seconds in this observation.
These are warm single-file observations, not controlled tick timing or daily CPU savings. At the initial live
slot-record observation the three records were empty; no claim of current simultaneous live holders is made.

## Shared journal-growth debt retained

`door_timing.finish` appends one record per publish. The timing store grew by 432 records / 3,806,235 bytes whose
start timestamps fall in the trailing 24 hours. `_file_progress` still reads the whole retained journal whenever
at least one holder is present. Searches of the timing writer, this reader and publish_door.jsonl references found
no trimming or byte/line checkpoint for this file. Shared historical consumers need a coordinated retention or
incremental-count contract; no ad hoc truncation or separate competing counter is installed here.

```json
{"id":"watchdog-timing-log-growth","class":"problem","reason":"unbounded-growth","page_entry":"rm-publish-watchdog.timer -> Ticker.tick -> _file_progress for live holders","why":"the timing writer appends each publish and the watchdog reads the whole 35763281-byte/5492-row journal; trailing24h added432rows/3806235bytes and no retention or line-count index was found","fix":null}
```

Refusal family `code_review`: evidence `publish_watchdog.py:448 _file_progress`, `:807 holder loop` and
`door_timing.py:143 finish`; observed growing whole-journal reads on a timer; would_pass identical progress facts
without full historical reads; smallest_fix define the timing writer/readers' common incremental byte/line
checkpoint or retained-history contract. Accepted history does not need an input refusal; no history is deleted.

## Other paths and validation

Read the entire publish-watchdog boundary, current service and timer, the complete existing selftest, timing
writer and referenced progress callers. The one fetch per nonempty tick is shared across processes. Each process's
clone and work differ, so its content-on-main check is not a proven duplicate. The second process start-time read
fences PID reuse across content/command inspection; it is not merged with the earlier read. Epoch checks before
and after a fenced write guard a state change across the write. Remote outcome reading uses an existing bounded
tail and one SSH request for outcomes plus reading. Local outcomes append, but only the manual show command reads
that history whole; no recurring full outcome scan was found. State seen/progress entries follow current holders;
non-unknown said keys expire after a day. Compatibility of unmarked old slot drops remains an explicit promise.

Focused fixture was RED before the code change and GREEN after it; next-tick append freshness and no-holder
companions pass. The full `selftest_publish_watchdog.py` printed `GREEN: 0 red`; boundary_check covered 15/15
promises. Tests use disposable gates, fake process facts, a recording killer and fake SSH. No real tick, signal,
reclamation, verifier kick, relay, game or bridge action was run. Current cold-drive time, active-holder cadence,
remote store size and peak allocation remain unknown. Historical flags remain debt; no clean verdict is claimed.

## Structured local repair

```json
{"id": "watchdog-shared-timing-reading", "class": "problem", "reason": "wasteful", "page_entry": "rm-publish-watchdog.timer -> Ticker.tick holder progress", "why": "Two holders read the same fixed 35763281-byte timing snapshot twice; one shared observation reduces reads to one with identical signatures and fresh next-tick readings.", "fix": "a4f204f7c81ca9173a0728fb67826d1f333ce3d5; selftest_publish_watchdog.py::t_holders_share_one_timing_observation_per_tick RED then GREEN"}
```

Refusal family `code_review`: evidence `_holder_progress_sig` and `Ticker.tick` holder loop; observed one whole timing
read per holder; would_pass identical fixed-input signatures with one timing read; smallest_fix share one timing
observation inside a tick. No accepted input refusal is required. Repair published as `a4f204f7c81ca9173a0728fb67826d1f333ce3d5`.

Required fresh read is sealed; its test-gap repair `bbfad530c5fbe942220d8b9101cbe0f1bcad4816` checks no action at
49 seconds and action at the existing 50-second confirmation boundary. The source flag remains.
