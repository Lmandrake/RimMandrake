# Whole waste read: selftest_item_packet.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 205.
Read all 525 lines (34,532 bytes) at origin/main `60f644257388a6b378df2f1207c4984f796ac90e` on
2026-12-16, by detached waste worker w1 on the Work Desktop (macOS). Source SHA256 before:
`3a0c8e2bb79af4103a3c6598f1081a6a6367eb1a4d5e95cacb6cb5a108d77430`; after the repair (571 lines):
`8e64456f4bccd8483e2325ccf3d1558b73f2dd211d1b7b97361c8cd847d59a41`.

## Before the read

`git pull --rebase` left the clone level with origin/main. The newest review record of the file is the clean
record at `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1488` (2026-12-05); the queue marks the file
flagged. No `reads/` report and no clean record dated after 2026-12-11 covers it, so the read was owed. This read
neither clears the flag nor declares the component CLEAN.

## Recurring caller

The queue records no timer chain. The file is a selftest, and its caller is the landing: its row
`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_item_packet.py.json` makes `./publish` (and the
touched-checks rerun) run it whenever one of nine inputs changes, among them `detached_helper.py`, `model.py`,
`maturation.py` and `list_dispatch.py`. Those four files took 114 commits on origin/main since 2026-12-09
[measured: `git log --since=2026-12-09 --format=%H -- <the three most-changed inputs> | wc -l`], so this test
runs on a landing path many times a day. That makes the finding below significant.

## Findings

- **Whole live-ledger reads in an offline test, wasteful, fixed.** The docstring says the test is "Offline; a
  ledger in a throwaway git repo", and its item `RIMMANDRAKE_SOME_ITEM_FOR_THIS_TEST_ONLY` is in no live shard
  [measured: `grep -l` over the 20 shards finds none]. Each `detached_helper.brief_message` still called
  `card_footer` -> `card_capture.item_cards` with no `events_dir`, so the live 63 MB shard folder was scanned in full,
  and each `DH.main(["launch", ...])` called `order_hold` -> `start_check.read_items`, a whole `model.read` plus a whole
  `model.replay` of the live ledger (about 119,000 events). Measured on one whole run by counting `open()` calls under
  `infrastructure/state/ledger/events/`: 460 shard opens (23 `item_cards` scans x 20 shards, at 66,089,583 bytes per
  scan) and one replay. cProfile on the same run: `item_cards` 1.7-2.0 s cumulative, `read_items` 2.8-3.1 s. The
  answers do not depend on the live ledger (no cards, no provider order for the test item), and the result also
  changed with whatever the live ledger held, which an offline test should not do.
  Repair: `main()` runs the tests inside `offline()`, which sends the card scan to an empty folder and gives the
  launch's holds `DH.PARK_READER = lambda: {}`. A guard check counts live-ledger opens around the run.
  The new check `offline: the run opened no file of the live ledger` failed with 460 opens on the old run (the
  probe ran the new file with `offline()` removed) and passes with 0 opens after.
  Wall time, three alternating runs each on a loaded machine (load average 20-39): old 8.73 / 7.23 / 6.74 s, new
  3.85 / 4.41 / 3.68 s. The `seconds: 4` estimate in the row now matches the run.

No other finding met the method's bar. Dead code: none found; every helper (`make_clone`, `ev`, `facts`, `pk`, `n`,
`BIG`, `BLIND`, `EVENTS`) has a reader in this file [measured: grep of each name]. The seven `make_clone` calls each
start 4-8 `git` processes (about 0.2 s each); each case needs its own repo state, so this is polish. Duplicate
deciders and stale requirements: none.

## Tests

Before: `python3 src/RimMandrake/rimflow/selftest_item_packet.py` -> `PASS: 0 failed` (182 ok lines), rc 0.
After: the same command -> `PASS: 0 failed` (183 ok lines, the new offline check included), rc 0.

## NOT READ

The library code this test drives (`item_packet.py`, `detached_helper.py`, `card_capture.py`, `start_check.py`) was
read only where the profile led; their own waste reads are separate queue entries. How many landings run this test each day
was not measured (no publish run log was read): the 114-commit count is the input-change count, not a run count.
Linux timing (Archmagi, SteveDesktop) was not measured.
