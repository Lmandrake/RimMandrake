# Whole waste read: follow_through.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 38.
Read all 877 lines (40,474 bytes) at origin/main `8db6ce42e256d0950716f68268c51fbf8e72a617` on
2026-12-16 by detached waste worker w10 on the Work Desktop (macOS). Source SHA256 read:
`3993f1a22cb5372e32ee80d7dc2a4f3060d4f2f818f695103118788dd83c016c`; after the fix:
`eff4a2e673eb1cb058b7471675c67a55fd1a43012ea71fca217d006661c7fa18`.

## Before the read

The newest clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1395`, dated 2026-12-05,
before the rule date, so this read was still owed. No `reads/` report covered the file. The source's newest
commit was `64547f23602e5ae64927f7d7b575e9e14c6b050b` (2026-12-13).

## Recurring callers

- `rm-follow-through.timer` (daily at 18:00) runs `rm-follow-through.service`, which runs
  `follow_through.py tick --apply`. This is the timer path. The queue's own chain goes through
  `rm-clone-return.timer`, `detached_helper.py` and `control.py`. That chain is a static import edge
  (`control.py:128` names the family). It is not a call of the tick.
- The launched weekly reader (`follow_through_reader.md`) runs `sample --write`, `rates --write` and `judged` by hand,
  once a week.
- `work_starters.py:196` lists the family. `step5_follow_through_accept.py` and `selftest_follow_through.py` are tests.

## Findings

- **The tick parses the whole ledger twice, wasteful, fixed.** `tick` called `_world_and_events()[0]`.
  That function builds a `wake_words.Ledger`, which opens and parses every event shard, and then runs
  `model.replay()`. The tick used only the World and threw away the Ledger's event list. Measured here on
  the real ledger (20 shards, 63 MB, 109,144 events): building the Ledger alone opened all 20 shards
  and took 0.38 s, and `replay()` alone opened 0 (it is served from the ledger index).
  Measured with `tracemalloc`, three runs each: `_world_and_events()` peaked at 363 MB in 7.5–8.2 s, and
  `replay()` alone peaked at 171 MB in 5.1–5.8 s. The same 13,484 items were in each World. After the fix,
  the dry tick peaked at 170 MB in 4.6–5.4 s and gave the same action (`reader_done` for
  `RIMMANDRAKE_READ_FOLLOW_THROUGH_SAMPLE_20261213_FRESH_EYES`) as the old code on the same ledger.
  The service's `MemoryMax=2G` leaves room either way. The fix saves about 190 MB of peak memory and the
  parse of all shards on each daily beat. The fix is a new `_world()` that returns only `model.replay()`.
  `draw` still uses `_world_and_events`, because `draw` reads the events.
  `t_the_tick_replays_the_ledger_without_parsing_it_a_second_time` failed on the old code
  (`1 replays, 1 Ledger`) and passes on the new code (`1 replays, 0 Ledger`). The promise of the same name is
  added to `design/specs/2026-11-23-follow-through-audit/boundary.md`. `code_review_status.py check` reads CLEAN with
  18 of 18 promises covered.
- **`homeless` normalises the same events again for each typed message, wasteful, listed (polish).** For each
  message, `homeless` (line 395–397) runs `WW.norm` over every event in the 3-day window again. One pass over
  the window's 3,903 events measured 0.022 s. The recorded audits had 117 (2026-11-29) and 188 (2026-12-06)
  messages to place, so a draw spends about 188 × 0.022 ≈ 4 s, which is about 734,000 `norm` calls. This is
  a derived figure, not a timed draw. The talk stream cannot be read on this Mac: the restart schedule's
  control store is absent here, so `homeless` here reads UNMEASURED and could not be timed end to end.
  The caller is the weekly reader's `sample`, which runs once a week, so the finding is polish under §Where it
  counts. The fix that stays in the file is to normalise each window event once before the message loop and
  keep the per-message `_after` filter. The output is unchanged.

No dead-code finding: every top-level function has a call site (a search of `src` for each name), and
`debt_classes` and `findings` are written by the reader brief (`follow_through_reader.md:26,38`). No
duplicate-decider or stale-requirement finding met the evidence bar. `window_act` reads `ranBy`/`seat` with
its own rule, but no second decider of "the Conductor window's hands" was found.

## Growth

The tick writes one `reading.json` and overwrites it each beat, so it does not grow. Each weekly audit writes
one record (14,678, 8,167 and 5,715 lines for the three weeks so far). Nothing reads the records together,
so they do not count as growth with no bound.

## Tests

Before: `python3 src/RimMandrake/Utils/selftest_follow_through.py` ALL PASS (89 ok lines). After: ALL PASS
(91 ok lines, the new promise's two checks included). `python3 src/RimMandrake/rimflow/acceptance/step5_follow_through_accept.py`
PASS 15/15 after the fix. The bare `follow_through.py tick` command fails on this Mac with
`OSError: [Errno 30] Read-only file system: '/mnt'` when it writes its reading, on the old code and the new
code alike. This is a fault of the machine, not of the change: `doorbell.state_dir()` names a WSL path.

## NOT READ

The talk stream, `homeless` and `talk_here` end to end (COULD NOT LOOK on macOS: no control store for the
restart schedule, and no Conductor transcripts folder). A real `tick --apply` on the dispatch clone, and the
enabled state of the timer on Archmagi (no systemd here). The cost of the launched reader. The internals of
`wake_words`, `model.replay` and `detached_helper`, which belong to other queue positions.
