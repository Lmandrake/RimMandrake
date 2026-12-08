# Polish: one decider

- `src/RimMandrake/rimflow/work_router.py` `offer_rows`/`plan`: the plan routes tickets that the lane never starts by
  its own gates: a Stage 3 build (`RIMMANDRAKE_AUTOBUILD_*`, maturation_dispatch's), an owed act (kind owed), and a
  ticket with an open Work Desktop take (dry reading of 2026-12-07 5:30 PM PST). risk: `work_router.py agreement`
  counts these as planned launches that never happen; the lane's gates and the Stage 3 exclusion in `_decide` keep
  them from starting.
