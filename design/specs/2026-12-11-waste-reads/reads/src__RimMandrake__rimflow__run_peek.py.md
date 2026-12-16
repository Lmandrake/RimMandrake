# Whole waste read: run_peek.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 83 (detached waste worker w4,
owner card 2026-12-16). Read all 444 lines (20,529 bytes) at origin/main `9ed72c9f23e1663a8d50cd35cdd4551136de160f`
on 2026-12-16, on the Work Desktop (macOS). Source SHA256 read:
`fb5ee2ac0e14598d197791afd8dc375228f6e6de666c929671481abbf9fdaa6a`; after the repair:
`f8aad2e9e1f56fc7b1daf12e69fabf5ff039c2333f05a648805bc55b55150b1d`.

## Before the read

The newest clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:3435`, 2026-12-07. The later
flag at `infrastructure/state/code_review/flags/BENCH.jsonl:527` (2026-12-07) remains debt; this historical waste
read neither clears the flag nor declares the component CLEAN. No reads/ report of this file existed.

## Recurring caller

`maturation_dispatch._tick` calls `RP.observe(now, rd, fx.get("peek"), d, facts)` (maturation_dispatch.py:11336)
on every applied tick; `rm-maturation-dispatch.timer` fires each 60 s (the file's own `FRESH_S` comment). Each
tick reads, for each live mod run it placed: the test table, the whole session transcript (`calls`), the clone's row
files (`row_ends`) and the transcript tail (`run_alive.last_message`). The queue's static chain also reaches the
file through `rm-clone-return.timer` → `detached_helper.py` → `cli.py` → `maturation_dispatch.py`.

## Measured findings

- **Whole transcript held in memory each tick, wasteful, fixed.** `calls` read the transcript with
  `monitor_read.read_text` (one whole string) and then `splitlines()`, keeping both, to find tool-call lines.
  Taken with tracemalloc on the largest session transcripts on this machine: a 49 MB transcript peaked at
  443 MB (0.23 s, 385 calls), a 44 MB one at 310 MB. A mod run's transcript grows over its run, and the tick
  repeats the read every 60 s for each live run. `calls` now reads the file line by line and keeps only the
  lines that hold `"tool_use"`, still under `monitor_read.read_with_retry` with one retry and the same
  COULD NOT LOOK cause. The same 49 MB transcript: peak 5 MB, 0.10 s, the same 385 calls.
  New promise `a-transcript-is-read-line-by-line` (page `design/specs/2026-11-25-run-peek/boundary.md`) and its
  test: a planted 6,067,989-byte transcript peaked at 12,211,612 bytes on the old code (FAIL) and under a
  quarter of the file size on the new (PASS).

## Polish and non-findings

- `row_ends` also reads each row file whole. The largest mod (FlowWorks, 4.1 MB over its row files) measured
  0.06 s and a 13 MB peak for 339 rows: polish at this size; no fix made.
- `ITEM` (line 30) has no reader: `grep -rn "RP.ITEM|run_peek.ITEM"` and a search of both files find only its
  definition. It is one constant that names the item; polish, left.
- `run_peek_seen.json` gains one key per (run, check) that passes `LONG_S` and is read whole each tick. The page
  measured 4 such runs in 3 days to 2026-11-25; its size now: COULD NOT LOOK (the tick's folder is on the
  Linux host, `/mnt` is not on this Mac). Growth at that rate is far below a significance bar; listed, not fixed.
- No duplicate-decider or retired-requirement finding met the evidence bar: run liveness, transcript choice and
  mod lookup are taken from `run_alive`, not recomputed here.

## Tests

`python3 src/RimMandrake/rimflow/selftest_run_peek.py`: before, 34 PASS, ALL PASS; with the new test on the old
code, one FAIL (the new test); after the repair, ALL PASS (36 lines). `selftest_monitor_read.py`: PASS (0 failed)
after. `selftest_handoff_record_writers.py` fails `small_table1_writers_shadow_and_match_census` and
`a_live_writer_writes_no_old_line_off_the_conductor_live` identically with the origin/main `run_peek.py` swapped
back in: pre-existing, not caused by this change.

## NOT READ

The live tick's reading, `run_peek_seen.json` and real mod-run transcripts on the Linux host: COULD NOT LOOK from
this Mac. No live tick was run. The per-tick wall-time saving on the host is not measured; only this Mac's numbers
above are claimed.
