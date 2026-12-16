# Whole waste read: list_shape.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 78.
Read all 450 lines (21,612 bytes) at origin/main `a914dc04a85dfcc9ac49782f6972a1e5f3d898ad` on
2026-12-16 (detached waste worker w5, Work Desktop, macOS). Source SHA256 before the repair:
`0111d312bb0e523a2bfdb427c9cba3fb683e4c60af905778d9ee3cda88d9ffcc`; after:
`68e92267e78a1c5d141f372fa3b005f9197967158b6ad542525e42cde33dc8db` (449 lines).

## Before the read

The file exists; its newest commit was `748e0fb188ee09cae56ac06f9d79c41c0b7e20da`. The newest clean record was
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:440`, 2026-12-01, before the rule date; no `reads/`
report covered the file. The queue's flag remains debt; this read neither clears it nor declares the file CLEAN.

## Recurring callers

The queue's timer chain reaches the file through `detached_helper.py` and `cli.py`. The heavier recurring caller is
the Workshop lane tick: `list_dispatch.gather` calls `LS.facts` and `LS.due` for every open item
(`list_dispatch.py:4677-4679`), and `no_home_cands` calls `facts`, `filer_owns` and `needs_shape_run` per old item
(`list_dispatch.py:4317-4318`). `check_once.py:382` runs `holds_text` inside each beat on the beat's own world.
Other importers: `cli.py` (`rimflow shape`, write path), `list_home.py`, `codex_lane.py`, `work_router.py`,
`owner_queue.py`, `visit_first.py`, `kind_bundles.py`, `work_bundle.py`.

## Measured findings

- **Per-tick cost of the lane's Shape facts, not wasteful.** On the live ledger in this clone (975 open items,
  39 with parts, 96 parts), `facts` + `due` over every open item took 9.9 ms and made 132 `list_effect.parse` calls
  (one per check-part `_check_ok`, plus the item's own); the ledger read that the tick does anyway took 1.24 s.
  The Shape facts are under 1% of the tick's read. `shaped()` re-runs `_check_ok` on parts that `first_route` already
  parsed, a doubling of 132 small string parses, measured at 3.7 ms for `facts` alone: polish, not fixed.
  Taken with a probe that wrapped `list_effect.parse` with a counter and timed with `time.perf_counter`.
- **`status` builds `facts` twice for a picked item, polish.** `status_main([])` called `facts` 975 times for the
  pick plus once more per picked item (40), 51 ms in all. A hand command, so polish under the method's rule.
- **Dead constant `ITEM`, `dead`, fixed.** `ITEM = "RIMMANDRAKE_BUILD_SHAPE_STAGE_CHECK_TESTS_THE_NEED_NOT_PAPER"`
  (old line 33) had no reader. Search: `grep -rn "[A-Za-z_]\.ITEM\b" src --include=*.py` finds no `list_shape.ITEM`
  or `LS.ITEM`; the selftest and the acceptance mutants name the item only in their docstrings; inside the file
  `ITEM` is used nowhere. Deleted; the item name stays in the module docstring. Behaviour unchanged.

No unbounded growth: the module writes no file (`write_fields` returns an event; the ledger write is `cli.py`'s).
No duplicate decider met the bar: `_direct_mark` reads `model.Item.direct`, whose mark `model.direct_mark_of`
decides once at replay; `_direct_mark` only maps the row-dict and Item shapes onto that one answer.
No stale requirement: the retired 24-hour `shape_grace_h` wait is already gone, and the selftest guards its absence.

## Tests

`python3 src/RimMandrake/rimflow/selftest_list_shape.py`: ALL PASS, 152 ok lines, before and after.
`selftest_workshop_intake.py` and `selftest_check_once.py`: exit 0 after. No new test: the repair only deletes an
unread name, as in the position 67 read of `messenger.py`.

## NOT READ

- The real lane tick (`list_dispatch.gather`) was not run whole: its config load needs the control store
  (`control.db` absent on this Mac). The probe used the checked-in `list_dispatch.json` in its place. COULD NOT LOOK
  at the tick's full wall time on its machine.
- `holds` running each part's `cmd:` check (subprocess cost per part) was not measured: it depends on each
  item's own checks. `check_once` already shares results across a beat.
- `home_first`'s game-pause read under a live helper unit was not exercised.
