# Whole waste read: game_names.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 146.
Read all 202 lines (8,388 bytes) at origin/main `c547044c5565b78f4cc8e95c0df89234e0c3f22c` on 2026-12-16 by a
detached waste worker on the Work Desktop (macOS). Source SHA256 before the fix:
`44aa0c85d9d603aabbf7a703ee9039f0a08259ae9bf1b9e73623f124a37e8ae8`; after:
`8a56d4359ad87d9cea3921fd5ce680e9d5cf82d1dbc62701b3375e41f1a7deb4`.

## Before the read

No reads/ report covered this file, and no clean record was dated after 2026-12-11: the newest clean record is
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:4094` (2026-12-10). The flag at
`infrastructure/state/code_review/flags/BENCH.jsonl:624` (2026-12-10) is still debt; this read does not clear it.
The newest source commit was `3c48de8138` (2026-12-14).

## Recurring callers

Queue timer chain: `rm-clone-return.timer` -> `rm-clone-return.service` -> `detached_helper.py return --all` ->
`game_names` (a lazy import at `detached_helper.py` line 5083, on the launch path, not the return path). 75 non-selftest
modules import the module (counted with grep). Every one of its 14 functions has at least one caller outside
the file and its selftest. Counts by function: `show` 117, `elsewhere` 29, `machine` 24, `name_text` 14, `letter` 13,
`key` and `show_key` 10 each, `known` 8, `name_key`, `game_id` and `show_scope` 3 each, `letters_on` 2,
`keys_on` and `_norm_key` 1 each. No function is dead.

## Findings

- **A list that copied the game map, a requirement gone, fixed.** `letter()`'s refusal of another machine's game
  listed this machine's games from a hard-coded `("a", "b")` and not from `GAMES`. After Steve3 was added
  (2026-12-13), the refusal on SteveDesktop read `whose games are Steve1, Steve2` and left out Steve3. That is
  1 of the 3 games named in the refusal, measured with `RM_HOST=stevedesktop`. The fix reads `letters_on(here)`.
  The new test `t_a_refusal_names_every_game_of_this_machine` failed on the old code (real map: 1 FAIL) and passes
  on the new code (0 FAIL). Only the text of a refusal changes; no lock, key or letter changes.
- **Cost per call, measured, not significant.** `show('b')` 1.34 us, `show('Steve2')` 0.73 us,
  `letter('ArchSmall')` 1.44 us, `key('stevedesktop.c')` 0.65 us, `name_text` on a short message 3.67 us
  (timeit, 20,000 calls each, Work Desktop). `machine()` calls `socket.gethostname()` (0.35 us) whenever `RM_HOST`
  is unset. Each call loops over the five-row tuple. At these costs no caching would make a difference on any
  timer path. Listed, no change.
- **The `key()` refusal text, polish, listed.** It lists the old keys as `archmagi, archmagi.b, stevedesktop,
  stevedesktop.b`. `stevedesktop.c` also works, but it was never an old key, so the list is not false. No change.

No growth (the module holds no state), no second decider (`GAMES` is the one table) and no retired code was found.

## Tests

`python3 src/RimMandrake/rimflow/selftest_game_names.py`: PASS before the read. With the new test added it gave
FAIL on the old code (real map 1 FAIL) and PASS on the new code (real map 0 FAIL; the planted-map count stayed above 0).
The neighbouring selftests `selftest_game_lock.py`, `selftest_dispatch_two_games.py` and
`selftest_game_driver_readers.py` fail on this Mac on both the old and the new module. The failures are pre-existing:
holder-process liveness and the dispatch launch cases do not hold on macOS. `selftest_game_lock` showed one extra
FAIL ("the lock names the one winner") in one run of the new code. It also appeared in 3 of 3 reruns on the old
code: it depends on a race and is not caused by this change.

## NOT READ

These selftests were not run on Linux (Archmagi/SteveDesktop), where the neighbouring tests can pass.
How often callers in a live game run on SteveDesktop was not measured.
