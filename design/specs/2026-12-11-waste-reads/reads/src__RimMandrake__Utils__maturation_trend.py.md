# Whole waste read: maturation_trend.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 60.
Read all 578 lines (29,127 bytes) at origin/main `c757a4661537e3aecdb663a1b4c1aa19c1d877c6` on 2026-12-16
(detached waste worker w5, Work Desktop). Source SHA256 read:
`971b5e4b4f304b5fcfd4624c8f2af7e69de07423f09941fefd6fb53acf304272`. The SHA256 after the repair is
`acea3b0a5d09a71c80d6e7ea5e7aeb7ddf6db7d169e3ca92517a3a40fe44c693`.

## Before the read

The newest clean record is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:495`, dated 2026-12-02, which is
the queue's old read. No report in `reads/` and no clean record after 2026-12-11 covered the file, and no flag is held.

## Recurring caller

`rm-maturation-page.timer` (`OnUnitInactiveSec=15min`, and it also builds on change) → `rm-maturation-page.service` →
`maturation_now.py` → `trend()` → `maturation_trend.safe()` → `hours()`. Each page build calls `hours()` once with
`classify_item` and `lane_rows` given. The queue's static chain also reaches the file through `rm-clone-return.timer`.

## Measured findings

All measurements were taken on the real ledger of this clone: 20 shards, 63 MB, 118,923 events, with 975 tickets open.
The control store was restored from `acts.jsonl` into a temporary database, and the game work pause read `on`. The
measurement called `hours()` with a constant `nonmod` classifier and `lane_rows={}`. With an empty `lane_rows`, every
ticket falls back to the rule, so the run counts the most rule reads that can happen. On the live page, tickets that
have a lane row skip the rule. COULD NOT LOOK: the live lane tick's row count, because `reading.json` is not on this Mac.

- **The lane's shared settings are read once for each ticket (wasteful, fixed).** `lane_group` called
  `list_dispatch._game_paused(iid, ...)` with no `pauses` dict, so each call read the game work pause setting from the
  control store again. For each ticket it also called `mod_work.mods()`, which reads the mod folder list again. In one
  `hours()` call the code made 741 reads of the pause setting (1.01 s) and 741 reads of `mod_work.mods()` (1.71 s).
  Neither value changes within one call. The repair passes one `shared` dict from each `hours()` call. The pause goes
  through `_game_paused`'s own `pauses` argument (`_pause_value`, the one existing sharing rule, which also shares a
  failed read). The mod folder list is kept in the same dict, and a failed read is kept too, so each ticket still meets
  the same exception as before. No state lives beyond one call. The A/B test loaded the old module from git beside the
  new one and ran both on the same events. Old: 5.85 s and 7.88 s, with 741/741 reads. New: 2.82 s and 4.51 s, with
  1/1 reads. The two results were the same 75,586-character JSON. `t_lane_reads_each_shared_setting_once` (five
  unlisted paused tickets plus the base fixture) failed on the old code with `{'pause': 8, 'mods': 8}` and passed on
  the new code with `{'pause': 1, 'mods': 1}`. New page promise:
  `design/specs/2026-11-23-ticket-trend-graph/boundary.md` §lane-reads-each-shared-setting-once.
- **Two whole folds of the ledger in each call (wasteful, listed).** `hours()` folds the whole ledger once for
  `now_items` (0.85 s) and once more with the hourly observer (1.84 s). `maturation_now.live_facts` has already folded
  the same events once (`fleet_mods.ledger`), so each page build makes three folds. The fold that `live_facts` already
  made (`lf["_items"]`) would answer `now_items`, and `to_come` filtered 0 events here. The repair was not made because it
  changes the signature that `maturation_now.trend` calls. It also changes what the check reads, because the filtered
  list can differ from the full one when an event carries a future timestamp. By the brief, that is not a small change.
  The saving is up to 0.85 s per build. `model.replay_observer` cannot replace the observed fold, because `observe` reads
  `world.items` part of the way through the fold.

## Other categories

- **Unbounded growth:** none in this file. It reads the ledger and writes nothing.
- **Dead code:** none found. Searching `src` and `infrastructure` for `maturation_trend`/`MT.` found these callers:
  `HOURS`, `safe`, `block`, `TITLE`, `headline`, `split_lines`, `ops`, `whole_job_lines` and `rule_lines` from
  `maturation_now.py`, and `svg`, `flow_words` and `out_total` inside the file. `hours`'s `replay=` and `n=` parameters
  are used by `selftest_maturation_trend.py`.
- **Two deciders of one fact:** none found. The game pause decision goes through `list_dispatch._game_paused`, and the
  class goes through `maturation_nonmod.page_classifier`. `is_open`'s "never filed means open" is local to the replay.
- **Stale requirement:** none found.
- **Polish:** `names_old_mod` builds 1- to 3-word joins for each ticket on each first classing. It costs nothing
  measurable here, because only the nonmod class reaches it and it runs once per ticket.

## Tests

Before the repair: `python3 src/RimMandrake/Utils/selftest_maturation_trend.py` ALL PASS (13).
After the repair: ALL PASS (14). `selftest_maturation_nonmod.py` ALL PASS (30), and `rimflow/selftest_whole_jobs.py`
passes. `boundary_check.py` reports 14 of 14 promises covered.

## NOT READ

A live page build on the dispatch host (systemd, `/home/mandrake/rm/dispatch`) was not run, and its elapsed time is
COULD NOT LOOK. The real lane rows were not read. The drawing functions (`ops`, `svg`, `block`) were read but not
timed, because they work on the 121-bin result and not on a store.
