# Whole waste read: wake_words.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 49.
Read all 717 lines at origin/main `23db6418b76593bf993547d7cc1f57de6c97c249` on 2026-12-16 (07:00–07:35 PST),
by detached waste worker w9 on the Work Desktop (macOS). Source SHA256 before the repair:
`afe9568f72fa5e6e94a316e66fcb406b567d47b65d8ca99cb3ddf09c85de1f90` (newest source commit
`4594c6b9e1f838ba1190aad7d4dfdb10cf41a6fe`); after the repair (733 lines):
`99d4d3b0bfd7cd300b9c9d809196634b4e14c28f42db9d9f891a95513eeb9a51`.

## Before the read

The file exists. The newest clean record is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:682`,
2026-12-02, before the rule date. The later flag `infrastructure/state/code_review/flags/BENCH.jsonl:1084`
(2026-12-15) is a flag alone, so it does not settle this read. No `reads/` report covered this file.
This historical waste read neither clears that flag nor declares the component CLEAN.

## Callers

- `seat_restart.py` builds one `Wake` per Conductor wake (`_wake_words`, lines 3761, 4085, 4227, 4379). It calls
  `first()`, `sections()` or `word_blocks()`, and `stamp()`. The queue's static timer chain runs
  `rm-clone-return.timer` → `rm-clone-return.service` → `detached_helper.py` → `cli.py` → `seat_restart.py` → this file.
  `rm-restart-now.service` and `rm-dispatcher.service` also reach `seat_restart.py`. So the cost is paid on each
  Conductor wake (a launch path), not on every timer firing. Whether a timer is enabled was not measured.
- `src/RimMandrake/Utils/follow_through.py` imports `window_transcripts`, `typed_since` and `MATCH_BEFORE_S`
  (it has its own `rm-follow-through.service`). The repair did not touch those functions.

## Measured findings

The measurements ran against this clone's live ledger: 20 shards, 63 MB, 109,164 events. `OWNER.jsonl` has 13,090
lines and 10,848,439 bytes, and 7,621 of its events carry his words. There are 19 mods with stage records.
The method was a counting wrapper on `wake_words.norm` plus wall time from `time.time()`, with the hold list
stubbed to empty. Probe scripts were scratch files and were not committed.

- **EACH MOD NOW normalised every OWNER event once per mod: wasteful, fixed.** `_mods_now` called
  `event_names_mod` for each (mod, event) pair, and each call rebuilt and normalised the event's text blob.
  Measured: 144,799 `norm` calls and 1.79–2.3 s for one section (19 mods × 7,621 events). Each event's words are
  now normalised once per section by the new `event_words`, and `names_mod` is tested against them.
  After the repair: 7,621 calls and 0.38 s. The section's 38 output lines were equal before and after on the live
  ledger. `t_mods_now_normalises_each_event_once` failed on the old code (4 normalisations per event over 4 mods)
  and passes on the new code (1).
- **HIS TYPED MESSAGES WITH NO HOME normalised each ledger event again for every typed message: wasteful, fixed.**
  `Wake._unrecorded` normalised `ownerSaid` and the six echo fields of every event in the window, once for each
  message tested. That covers both the new and the carried messages. For one message at a 14-day window this was
  19,044 `norm` calls and 0.8 s; at a 1-day window it was 1,049. Each event's two normalised forms are now kept on
  the `Wake` (keyed by event identity, released with the `Wake`), so each is computed once per wake. For 10
  messages from 3 days back, the time fell from 1.8 s to 1.33 s; the rest of that time is n-gram matching, which is
  unchanged. `unrecorded` results on three real messages were equal before and after.
  `t_homeless_normalises_each_event_once` failed on the old code (8 per event over 4 messages) and passes on the
  new code (2: the said form and the echo form).

Both repairs keep every answer the same: what is matched, the window rule (`MATCH_BEFORE_S`) and every printed line.
No check reads anything different, and no clock changed.

## Listed, not fixed

- **The whole ledger is parsed once per wake.** `Ledger.__init__` reads all 20 shards (0.38 s, 109,164 events).
  `_homeless` and `_unrecorded` need all shards, not only OWNER (`ECHO_FIELDS` matching), so this is one whole read
  per launch, which the method allows. The 63 MB grows with the ledger, and this file does not trim it. Its retention
  belongs to the ledger's owners, not to this read. Daily growth was NOT READ.
- **`self.ledger.his_words()` is called up to three times per wake** (`_first`, `_his_words`, `_mods_now`/`word_blocks`).
  Each call is a linear filter over the 109,164 parsed events in memory, with no file read, and each takes
  milliseconds (the `_his_words` section took 0.01 s in total). This is polish.
- **The carry file `wake_unhomed.<SEAT>.json` grows with `released` keys and nothing trims them.** The file is
  rewritten at each stamped wake. Its size and growth are COULD NOT LOOK: `SR.restart_dir()` resolves to
  `/mnt/d/ClaudeWork/rimmandrake/dispatcher/restart`, which this Mac cannot reach. No age limit was invented.

## Other categories

- Dead code: none found. `since_text` looks like a wrapper with no use, but `seat_restart.py:4058` calls it.
  No other dead-code, duplicate-decider or stale-requirement finding met the evidence bar. `home_of` follows the
  probe's rule in `probe_his_words.py` by design, and the page names that rule; whether the two still give equal
  answers was NOT READ.

## Tests

Before and after the repair, all with exit 0: `selftest_wake_words.py` (8 promises, then 10 with the two new
count tests), `selftest_wake_reads_once.py` (27), `selftest_wake_sentences_stay_open.py`, `selftest_wake_screen.py`,
`selftest_open_direct_lines.py`, `acceptance/wake_his_words_accept.py` and `Utils/selftest_follow_through.py`.
Two other selftests were already failing: `selftest_seat_restart.py` ("the lock's record carries the taker's
identity, role unit and clone") and `selftest_conductor_authority.py` ("slot_allocator set takes the Conductor's
instruction and says so on the override"). Each fails the same way with the unchanged origin/main `wake_words.py`
put back, so neither failure comes from this file.

## NOT READ

A real Conductor wake was not run on this Mac. The enabled state of each timer, daily ledger growth, the
carry file's size, and memory use (`tracemalloc` was not run) were not read. The identity-keyed cache adds one
tuple of two word lists per event in the window. For a 14-day window that is about 9,500 entries, held only for
the life of the `Wake`; its memory was not measured.
