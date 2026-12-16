# Whole waste read: maturation_convergence.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 81.
Read all 482 lines (21,191 bytes) at origin/main `aa4fb2074608412a621c87fed2c676a63dc5c65e` on
2026-12-16 by detached waste worker w10 on the Work Desktop (macOS). Source SHA256 read:
`918ab17e50d697b4b74aadeff37454b892e29436d65daaa4efa65f03e2d1aa9b`; after the repair:
`d61fec737aa25e119030c59db07d678fb549dc7668c12a91fb18e38c49b1cb2d`.

## Before the read

The file exists on origin/main. The newest clean record is
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl` (2026-12-06, the queue's old read); the flag at
`infrastructure/state/code_review/flags/BENCH.jsonl:499` (2026-12-06, owner-hold mirror) remains debt. No
reads/ report and no clean record after 2026-12-11 covered the file, so the read was owed.

## Recurring caller

`rm-maturation-dispatch.timer` (`OnUnitActiveSec=60s`) runs `maturation_dispatch.py tick --apply`, which calls
`annotate_reading` -> `read_all` once per tick (`maturation_dispatch.py:11282`). The queue's static chain via
`rm-clone-return.timer` also reaches `maturation_dispatch.py`. `maturation_now.py:1991` calls `read_all` once per
MATURATION_NOW page. Enabled timers on SteveDesktop were not measured from this Mac: COULD NOT LOOK (no systemd).

## Measured findings

Measured on this clone's real `design/concepts/` (46 mods, 19 with `version/stage_record.json`, 10 with in-game
visits), with `builtins.open` counted around `read_all()` in one process, as a tick process would run it.

- **sys.path grows on every reading, rot, fixed.** `stage6` inserted `<repo>/src/RimMandrake/rimflow` at the
  front of `sys.path` on each call, once per mod with an in-game visit: +19 entries on the first `read_all`,
  +10 on every later one, with no bound in a long-lived process (each entry is one more directory every
  later import searches). The same folder is `_SETTINGS_MODULE`, already put on the path once at import.
  The insert is removed. `12 a second reading adds nothing to sys.path` failed with +2 on the old code and passes.
- **Each stage record read twice, wasteful, fixed.** `stage3` (through `_version_cutoff`) and `quiet_mods` each
  opened `version/stage_record.json`: 19 duplicate opens out of 115 per reading, about 130 KB parsed twice
  (3.75 ms for one pass over the 19 files). `read_all` now reads each record once and hands it to both;
  `read_mod`, `stage3`, `_version_cutoff` and `quiet_mods` still read it themselves when called alone.
  `13 each stage_record.json is opened once per reading` failed with 4 opens for 2 records and passes with 2.
  Later reading: 92 opens, 0 duplicates.

Neither saving is large per tick (a warm `read_all` measured 12-17 ms); the sys.path growth is the one with
no bound and is the reason the fix is worth the touch.

## Preserved results

`maturation_convergence.py --json` on the real repo printed byte-identical output (37,394 bytes) with the old
and the new module. Commands: `python3 src/RimMandrake/Utils/selftest_maturation_convergence.py` (42 PASS
before; 44 PASS after, the two new checks included) and
`python3 src/RimMandrake/Utils/selftest_maturation_convergence_asks.py` (18 PASS before and after).

## Other categories and unknowns

No dead code, duplicate decider or retired requirement met the evidence bar: every function has a caller
(`table_rows`, `markdown`, `HEAD`, `SOURCE` from `maturation_now.py`; `annotate_reading` from the tick).
`_epoch`'s `t = None` before the try is redundant (polish, not changed). Growth of `coverage_rounds` and
of cycle/visit folders over time: NOT READ (no live-store cadence measured). Tick timing on SteveDesktop:
COULD NOT LOOK from macOS. No daily saving is claimed.
