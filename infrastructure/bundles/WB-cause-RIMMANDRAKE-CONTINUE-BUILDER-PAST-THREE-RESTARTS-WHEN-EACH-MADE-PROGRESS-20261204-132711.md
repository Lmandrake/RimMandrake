# WB-cause-RIMMANDRAKE-CONTINUE-BUILDER-PAST-THREE-RESTARTS-WHEN-EACH-MADE-PROGRESS-20261204-132711

State: done. 1 member, 1 closed.

- `RIMMANDRAKE_PRINT_PUBLISHED_SHA_OF_RUN_NOT_LATER_TIP`: class REAL. Cause: when origin already held a run's
  commit (on 2026-12-03 a batch landed 0635b6ae77 while its publish waited for a wide slot), `land()` returned
  origin's tip ("nothing local left to push"). `_end_on_main` printed the newest commit to the run's paths. Both can
  be a later writer's commit. The door log shows 964ccef57c printed by 4 publishes and a1aea42a60 by 3. Fix
  b00b9506b0: `land()` returns a `Landed` sha that says whether this try pushed. When it did not, and on the
  work-already-on-main path, the line names the commit that carries the run's message and author, or its upstream
  twin. `t_the_published_line_names_the_runs_own_commit` (selftest_publish_tree_checks.py) was RED before on both
  paths and is GREEN after. The conflict_first twin case asserted the later edit; it now asserts the twin. The pages
  `2026-11-22-publish-door-judges-landing-tree` (new promise) and `2026-11-24-treecheck-slots` are updated.
- Polish (2 lines of `design/specs/2026-11-22-ledger-write-lands-its-shard/polish.md`, each test first):
  - 688e070452: `land_ledger` reads an unreadable origin shard as unreadable, not as empty.
  - bb91a19245: `warn_owner_shard` is silent when origin holds every OWNER line.
- Fresh read of bb91a19245: no finding on the fix. It found three TEST GAPs in older parts. Two were repaired by the
  reader at 8bd51329de. The reader withdrew one.
- Seen once and not filed: `selftest_treecheck_slots.py` waiters-go-first-come-first-served was red once while four
  publish suites ran at once, and green when run alone. This run did not change the gate code.

Next: nothing in this bundle.
