# Whole waste read: scene_repeats.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 237.
Read all 283 lines (17,513 bytes) at origin/main `c355d91dcf2487352cb6fe4de7494ff4bf683ac7` on
2026-12-16 by detached waste worker w1 on the Work Desktop. Source SHA256:
`ca6d4c13fcfe201c19bf3422c0b2ff6332a41952115ea61a11cf17a45ba6066c`; newest source commit
`5496bb2cc5a9370025fee6ec7348d1a5ea9b50ef`.

## Before the read

The file exists on origin/main. The newest clean records are `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl`
entries dated 2026-12-05 (queue record line 1430, 2026-12-06T02:44Z), before the 2026-12-11 rule date, so this read
was still owed. No flag names this file (the 2026-12-14 flag in `flags/BENCH.jsonl` is on
`src/RimMandrake/bridgetools/prove_scene_repeats.py`, its caller, not on this module). No other reads/ report covered it.

## Recurring caller

None. The queue records an empty timer chain. A repo search finds two importers: the selftest
`src/RimMandrake/Utils/selftest_scene_repeats.py`, and `src/RimMandrake/bridgetools/prove_scene_repeats.py`, a live
proof that a person or agent starts by hand against one game (`--game ArchSmall`). No `.timer`, `.service`, metronome
phase, landing or launch path reaches the module. By the method, a finding here can be significant only on a
timer, landing, launch or loop path, and none reaches it.

## Findings

- **Wasteful work: none significant.** The module is pure, with no I/O except one bridge call in `read_mod_digests`.
  The only work that is not linear is `Series.crosstalk`, which compares every pair of copies in a cluster
  (O(copies² × cells)). Measured here: 20 copies (the proof's `COPIES`) × 600 sighted cells with `distance=12`
  took 0.0046 s; `counts()` plus `ledger_lines()` took 0.00002 s. That cost is negligible beside one live game tick.
- **Growth with no bound: none.** `launches`, `clusters` and `not_reset` live only in one in-memory `Series` that one
  scene run owns. Nothing is persisted. The series length is bounded by the caller's loop (20 in the proof).
- **Dead code: none.** Each public name has a caller outside the module: `station_lines`, `station_digest`,
  `mod_digests`, `read_mod_digests` and `crosstalk` are used by `prove_scene_repeats.py`, and `ledger_lines`
  and `counts` by both importers. `fresh_due` is used only by the selftest, but its page promises it
  (`design/specs/2026-11-23-bridge-v2/boundary.md` §STAMP AGAIN, "from time to time"), so it is a live API, not dead code.
- **Two deciders of one fact: none significant.** In `ledger_lines`, the breach sets `outcome=UNRESOLVED` twice
  (line 263 and line 272). The second set is needed because `marks` may overwrite keys, so it is not redundant.
  Polish only.
- **A requirement that is gone: none found.** The cited item and page are still the module's page.

## Tests

`python3 src/RimMandrake/Utils/selftest_scene_repeats.py` printed 8 checks passed, rc 0, before the read. No code
changed, so no after run and no fresh read is owed.

## NOT READ

The live behaviour through the bridge (`read_mod_digests` against a running game) was not exercised, because no game
is on this Mac. The caller `prove_scene_repeats.py` was searched for call sites only and was not read whole.
`selftest_scene_repeats.py` is its own queue entry (position 263) and was not audited here.
