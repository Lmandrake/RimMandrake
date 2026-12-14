# Polish: the clone pool's admission and reuse

- `modcheck/suite.py` writes its fallback screenshot as a 24 MB BMP into the clone's `Transient/modcheck/` (31 in one
  clone, 0.7 GB, 2026-11-22). `shed` removes them at reuse. A PNG would be about 1/10 of the size.
- A standing `<ITEM>.det` clone that `take_clone` reuses for the same item is only synced, not shed (its own
  `Transient/` may be the rerun's input).
- `src/RimMandrake/Utils/scratch_clone.py` `clone_unpushed` not strict (the stranded-clone reading `pool_reading`, and
  any non-strict caller) still walks `--tags`, so a clone that fetched origin's `archive/*` tags runs one `git cherry`
  for each tag. risk: on the SteveDesktop clone `RIMMANDRAKE_RUN_IGNITION_ON_ONE_SEVEN_ACROSS_THREE_GAMES.steve` (131
  tags) that walk took 1128 s, and its archive commits read as stranded, a false `disk.pool_breach`. That has not
  happened: no pool reading with risk ran on that clone (2026-12-05). A fix that was tried and passed its test: ask
  `git ls-remote --tags origin` only when a tag reaches past the remote refs, and add each tag that origin holds at the
  same object to the walk's `--not` side (1.3 s on that clone; LIVE_RESTORE_RM_LIST_DISPATCH, not landed because
  2bc3f9e33c fixed the reuse path first).
- `src/RimMandrake/Utils/selftest_pool_floor.py` leaves `tempfile.mkdtemp` folders (`pool_floor_*`, `pool_floor_rules_*`,
  `pool_sizes_*`, `pool_shed_*`) on exit (`pool_of`, `t_an_unreadable_floor_refuses_by_name`,
  `t_the_sense_reading_walks_few_clones_a_pass`, `shed_fixture`).
