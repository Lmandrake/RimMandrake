# Work bundle WB-pipeline-operations-20261128-223105 (pipeline:operations), state: complete

## Members
- `OPS_WORKER_CLONE_POOL_RESTORE_HMOQ_PBAL`: keep (a new cause), fixed and closed.

## What was done
- The 2026-11-28T22:30Z ring was the clone of rm-detached-bench-rimmandrake-mend-flowworks-liquid-rules-1795886957. Its
  finish step filed 10 fresh-reader tickets, each with its own publish (about 45 s each). The step passed
  TimeoutStopSec=600, systemd skipped the return step, and the clone stood stranded.
- The instance: `detached_helper.py return --unit` ran by hand at 14:43 PST; the leftovers are bundled at
  /home/mandrake/rm/runs/store/orphans/bundles/20261128T224320Z-RIMMANDRAKE_MEND_FLOWWORKS_LIQUID_RULES_FIVE_OLD_DEFECTS.det.
- The cause, c9430fd235: work_bundle.reader_step files with no publish each, and land_readers lands them with one
  `./publish --ledger`. Test in selftest_work_bundle.py, red on the parent (no lander), green on the fix.
- The net, da3538472e: the hourly clock rm-clone-return runs `detached_helper.py return --all`. Test
  t_a_return_that_never_ran_is_swept, red without the unit and green with it. Installed and enabled; its first run at
  15:12 PST returned the 27 h stray clone of rm-detached-bench-rimmandrake-give-one-mod-a-digest-hook-s-1795802535.
- The dispatch deploy had lost two tracked files since about 03:57 PST; they were restored at 15:16, and ops_clocks check
  reads OK. The cause is not found (lesson filed).
- Filed: fresh readers RIMMANDRAKE_READ_FIX_C9430FD235_WITH_FRESH_EYES and RIMMANDRAKE_READ_FIX_DA3538472E_WITH_FRESH_EYES,
  machinery review RIMMANDRAKE_FILE_NEW_MACHINERY_REVIEW_DA3538472E_BLIND.

## Next
Nothing. The bundle is complete.
