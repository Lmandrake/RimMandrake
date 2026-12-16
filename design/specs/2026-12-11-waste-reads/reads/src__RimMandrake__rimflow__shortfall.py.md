# Whole waste read: shortfall.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 119.
Read all 248 lines (12,118 bytes) at origin/main `4f846acc93797b03e70a5f36b9804da85ceae70c` on 2026-12-16
by detached waste worker w11 (Work Desktop, macOS). Source SHA256:
`b790f25057f179329b3f32b1db1c38376a1fdd68a9835f763cdfb4e0a9eb1163`; the source was unchanged at origin/main
`9e25a4f17e671c5b137ddb2c69d6d6a89114623f` when this report was written. The source's newest commit was `d06602505d`.

## Before the read

No `reads/` report covered this file. The newest clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1315`,
2026-12-03, which is before the rule date, so the read was still owed. The queue entry is flagged; this read does not clear the flag.

## Recurring caller

The queue's timer chain: `rm-clone-return.timer` → `rm-clone-return.service` → `detached_helper.py` → `cli.py` →
`maturation_dispatch.py`. On every Maturation tick, `maturation_dispatch.py:11330` imports this module and calls `observe`
inside a try block that cannot cost the tick. `observe` reads only `facts[mod]["exit"]["shortfalls"]`, which
`maturation.py:7012` fills only for an unmarked, inconclusive shortfall. The `call` subcommand runs only when the
Conductor runs it by hand; its cost is polish under the method.

## Measured findings

- **Tick cost with nothing owed: no finding.** Measured with `timeit` (10,000 calls): 6.0 µs per `observe` call for
  12 mods with no shortfall, and 14.4 µs with one settled shortfall (log and note already written; 0 note calls).
  When nothing is owed, `observe` does no store read, file write or subprocess. The import costs 0.015 s, and it
  happens once per tick process.
- **Settled shortfall text rebuilt on each tick (`wasteful`, polish).** `text_of` and `item_of` run for every
  unmarked shortfall on every tick, even after the log and the note are written. That costs about 8 µs per shortfall
  per tick (the measurement above), and the text also feeds `rd["needs_conductor"]`, which the tick reports on purpose
  until the call is recorded. Not worth the touch. No fix.
- **Per-shortfall state with no trim (`unbounded-growth`, listed).** `seen` adds one entry to `st["shortfalls"]` for
  each distinct `mod|test|X of Y|mod_sha`, and nothing removes it, so a new build sha leaves the old entry behind.
  The tick state file (`<RM_DISPATCHER_STATE>/maturation/state.json`) is read whole on each tick. The live entry count and
  bytes are COULD NOT LOOK: the state lives under `/mnt` on the Linux host, and on this Mac `maturation_dispatch.sdir()`
  raises `[Errno 30] Read-only file system: '/mnt'`. The growth is bounded by the number of shortfall events (one per
  build of a short scene), which is likely tiny. Any trim is a change to a shared tick store, so this read only lists it:
  smallest change, drop entries whose key is not in this tick's shortfalls once the call is recorded. No age limit was invented.

## Other categories

- `dead`: none. Every function has a caller (`key_of`, `item_of`, `text_of`, `seen`, `_note` from `observe`;
  `may`, `stays_short`, `_answer`, `_run`, `dump_like` from `main`), and `QUESTION`, `NOTE_RETRY_S` and every CLI argument are read.
  Searched with `grep -rn` over `src/RimMandrake` for the module's names.
- `duplicate-decider`: none. `item_of` calls `maturation_dispatch._is_ingame_item`, and `_answer` reads the shortfall
  through `live_kinds.reading`; neither repeats that logic. `may` has a 6-word floor (`live_kinds.WHY_WORDS`) on top of
  `conductor_acts.MIN_WORDS` = 4. That is a stricter added floor for this act, not a second decider of one fact.
- `stale-requirement`: none found. The page `design/specs/2026-11-23-live-kinds-exit-reader/boundary.md` still governs.
- `dump_like` tries up to 12 `json.dumps` shapes. It runs only on the hand-run `call` path: polish.

## Tests

No code changed. `python3 src/RimMandrake/rimflow/selftest_live_kinds.py`: PASS, 30 tests, every planted fault
caught (27), 5 min 15 s wall time. `python3 src/RimMandrake/rimflow/selftest_accept_x_of_y_mark.py`: PASS (rc 0).

## NOT READ

The live tick state size (COULD NOT LOOK, above). The real `_note` path (`dispatcher.git_lock`, ingest publish) and a
real `call` landing through `./publish` were not run. `live_kinds.py`, `maturation.py` and `conductor_acts.py` were read
only where this file calls them.
