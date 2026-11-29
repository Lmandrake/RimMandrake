# Later list: polish for levelling a role clone (beside `boundary.md`)

One line per claim. Nothing here is a ticket or owed work. The next Work Bundle that changes the file a line names
takes the line, does it, and removes it.
- `src/RimMandrake/rimflow/role_clones.py` `make_in_background`/`ensure`: not handled: a make that raises (the scratch_clone timeout, an OSError from rename or makedirs) writes no FAILED line, so each later launch holds `MAKING:` and no alarm is raised (fresh read of 2026-11-29).
- `src/RimMandrake/rimflow/role_clones.py` `park_untracked`: not handled: a git read failure inside `seat_sync.plan` returns state `none`, not the `UNMEASURED` that its docstring promises (fresh read of 2026-11-29).
- `src/RimMandrake/Utils/seat_sync.py` `plan` step 4 lists untracked files without `--exclude-standard`, while `untracked_added` uses it: an ignored file at a path that origin adds is refused as `UntrackedConflict` and parked, though git would overwrite it. Errs safe (fresh read of 2026-11-29).
- `src/RimMandrake/Utils/selftest_seat_dirt_ledger_append.py` waits on the real `/home/mandrake/rm/.publish-push.lock`, so another run's publish can stall it (seen once, 2026-11-29: 240 s, then PASS in 6 s).
