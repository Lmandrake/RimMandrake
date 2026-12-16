# Whole waste read: live_kinds.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 85.
Read all 353 lines (19,940 bytes) at origin/main `e5ece4c4a026a4535e30e6dac919bfb2433c4d52` on
2026-12-16, 07:55–08:15 PST, by detached waste worker w6 on the Work Desktop (macOS). Source SHA256:
`6a74a786e680e84aac82b2d9a664bd51a994ff133481a73e365ba44043fc51e2`. The source's newest commit was
`d3834a6cf6e3d247d5b108a93e93ee108fcda36a` (2026-12-14).

## Before the read

No report in `reads/` covered this file. The only review record of the source was the flag at
`infrastructure/state/code_review/flags/BENCH.jsonl:7` (2026-11-23), which the queue keeps; the 2026-12-08 clean
record at `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:3794` is for `selftest_live_kinds.py`, not this
source. This read neither clears the flag nor declares the component CLEAN.

## Recurring callers

The module is pure: it touches no file and starts no subprocess. Fifteen programs import it. The queue's static
timer chain is `rm-clone-return.timer` → `rm-clone-return.service` → `detached_helper.py` → `scene.py` →
`scene_judge.py` → `live_kinds.py`. The heavy recurring caller is `maturation.py::read_ingame_exit`, which calls
`LK.reading` once for each stage-6 in-game check and `LK.spoiled`/`LK.later`/`LK.as_old`/`LK.earlier_fail` for each
row; it runs from the maturation tick, `report_cards.py` and the Stage 6 exit.

## Measurements

Inputs: the checked-in rows of every mod with a test table and in-game visits (10 mods, 594 checks, 10,254 rows
through `build_match.check_runs`), on this clone, Python 3.12.

- **`reading()` alone over all 594 checks:** 43.1 ms and 42.9 ms on two warm runs (a third, 351 ms, ran while the
  selftest occupied the processor). `outcome()` ran 46,200 times, about 4.5 per row: `reading`, `spoiled`, `later`,
  `_as_outcome` and the UNRESOLVED/REFUSED sweep each re-derive one row's word. Measured with a call counter wrapped
  around `LK.outcome`.
- **Share of the real caller:** `cProfile` of `read_ingame_exit` over the same 10 mods took 127.8 s in total; every
  `live_kinds` function together took under 0.3 s of it (`norm` 0.118 s cumulative over 101,594 calls, `outcome`
  0.097 s over 25,236, `reading` 0.066 s over 273). The module is about 0.2% of the exit read's time.
- **Import:** 1.2 ms (`python3 -X importtime`).

## Findings

- **Wasteful work: repeated `outcome()` per row, polish.** The 4.5 derivations per row are real repeated work, but
  the whole cost is 43 ms per pass over every mod's history and 0.2% of its caller. Memoising would add per-row state
  to a pure module for no measurable gain; not fixed (§Waste and rot: remove before you add).
- **Two copies of one constant, polish.** `live_kinds.WRONG = ("HARNESS", "SITE")` and
  `maturation.py:6420 WRONG_CLASSES = ("HARNESS", "SITE")` hold the same fact. The two values are equal today, so no
  input gives different answers and the duplicate-decider bar (an input where they differ) is not met. Listed only:
  the file to change would be `maturation.py`, outside this read.
- **Dead code: none found.** Every public name was searched across `src/` (excluding selftests). `call_of`,
  `build_runs`, `NOTHING`, `GUESS`, `NO_BUDGET` and `SPOILING` have no outside reference but each is used inside
  the module (`_short`, `reading`, `_forbidden`, `CALLS`, `_kind_b`, `_word`/`spoiled`).
- **Growth with no bound: not applicable.** The module writes nothing.
- **A requirement that is gone: none found.** The old-row path (`reading` -> None, `_as_outcome` from verdict and
  class) still serves live rows: the checked-in visit rows include rows with no `outcome`.

Outside this file, noted for its own read: `read_ingame_exit` spends about 12.8 s per mod on these inputs, and
nearly all of that is outside `live_kinds`. The profile was not broken down further here.

## Tests

No code changed. `python3 src/RimMandrake/rimflow/selftest_live_kinds.py` on unchanged origin/main:
`PASS selftest_live_kinds: 30 tests; every planted fault caught (27)` (about 5 minutes on this machine).

## NOT READ

- Enabled timers and their real cadence: COULD NOT LOOK (macOS, no systemd here); the timer chain is static.
- The fifteen importers were searched for their use of this module only, not read whole.
- The cause of `read_ingame_exit`'s 12.8 s per mod was not attributed.
