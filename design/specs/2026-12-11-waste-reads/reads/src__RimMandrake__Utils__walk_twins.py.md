# Whole waste read: walk_twins.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 128.
Read all 233 lines (10,504 bytes) of `src/RimMandrake/Utils/walk_twins.py` at origin/main
`2e6fd23d254570ae819bedca395c64c1efd9ba2a` on 2026-12-16. Source SHA256:
`8b4f60bd6d565aa691a792d2ca80c2b59eb07413b8ca7e981febc89138617489` (newest source commit
`9c1f6feefcffc6d6ebe70026ee67d4090276a428`). Before landing, the source was rechecked as unchanged at origin/main `a8323b8fbf385f99a8a0164cd48c465afbf86cd5`.

## Before the read

The newest clean records are `infrastructure/state/code_review/BENCH.jsonl:5576` (2026-11-28) and
`OUTSIDE_REVIEWER.jsonl:1202` (2026-11-24), both for an older source hash. No `reads/` report and no clean record dated after
2026-12-11 covers this file, so the read was owed. The flag at `infrastructure/state/code_review/flags/BENCH.jsonl:685`
(2026-12-11, for the tuned-mark and truncated-save rereads) is still debt. This historical waste read does not clear the flag.

## Recurring callers

- `src/RimMandrake/rimflow/maturation.py:7208`, in `read_ingame_exit`, calls `save_why` once for each reading of a
  Stage 6 exit. `read_ingame_exit` runs from the maturation dispatcher (`maturation.py:1158`, `:1529`, `:8601`, `:8702`,
  `:8787`) and from `report_cards.py:1124`, which are timer and landing paths. The dispatcher tick opens
  `tick_scope.scope(kept_dir=...)` (`maturation_dispatch.py:10616`, `list_dispatch.py:6150`).
- `src/RimMandrake/Utils/modcheck/reviewmap.py:77` calls `why(of_ops(...))` on in-memory sign ops. This call reads no file.
- The `check` CLI is a hand-run tool (polish class).

## Measured findings

Measurements were taken on the Work Desktop (macOS) with a real 14,207,047-byte save,
`/Users/mandrake/dev/RimMandrake/world/WORLDMAP_source.rws`, and the module at the source hash above.

- **One parse per call, not wasteful.** A `save_why` call reads the save twice: once through `of_save` and once through
  `tuned_why`. Both go through `_read_save`, and the counted `_validate_and_read_marks` ran **1** time per call
  (`_of_save` lru_cache: 1 miss, 1 hit). A cold call took 0.176 s; a repeat call in the same process took 0.00015 s.
  No fix is owed.
- **Warm tick, not wasteful.** Inside a `tick_scope.scope(kept_dir)` with the lru_cache cleared, which matches a new
  tick process, a call made **2** `pickle.load`s of `walk_saves.pickle` (one per `_read_save`) and took 0.112 ms in total.
  The store was 99 bytes for one save. The second load is significant on no path. Listed as polish.
- **`walk_saves.pickle` growth, listed.** `tick_scope.across` keys the store by save path and never removes an old path, so
  the store grows by one entry for each distinct walk save that a tick reads. The growth is bounded by the number of walk saves
  that visits name (one per in-game visit). The live store's size on the dispatcher host: COULD NOT LOOK (the store is
  under that host's dispatcher state dir, not on this Mac). The store belongs to `tick_scope.py`, not to this file.
- **`_of_save` lru_cache with `maxsize=None`, listed.** The cache adds one entry for each (path, size, mtime) seen in one
  process. A tick process ends after its tick, so the cache dies with it. No long-lived caller was found.

## Other categories

- Dead code: every public function has a caller (`of_ops`: reviewmap.py, selftest_pyrelands_walk_build.py; `save_why`:
  maturation.py; `of_save`, `tuned_why`, `tuned_marks`, `lacking`, `why`, `find`, `of_mod`: this file's `main`, `save_why` or
  selftest). Search: `grep -rn` across `src` for each name. None found dead.
- Two deciders: none found. The station tag grammar lives here, and `reviewmap.py` calls it instead of parsing again.
- Stale requirement: the `/mnt/<drive>/` path conversion in `find` and the `of_mod` fallback serve the WSL hosts, which
  are still in service. Not retired.

## Tests

`python3 src/RimMandrake/rimflow/selftest_walk_twins.py`: 42 of 42 ok (rc 0).
`python3 src/RimMandrake/rimflow/selftest_tick_reads.py`: OK (rc 0). No code changed, so these ran once.

## NOT READ

The live dispatcher's `walk_saves.pickle` size and the daily count of Stage 6 exit readings on the WSL host: COULD NOT LOOK
from macOS. Saves larger than 14 MB were not timed.
