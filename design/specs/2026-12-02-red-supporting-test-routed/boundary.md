# BOUNDARY: a red offline test that decides no bar gets one owner, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/maturation_dispatch.py` (`support_reds`, `route_support_reds`, `_route_support`, and
the call in `cert_rerun_worker`; `cert_item_id` kind `support`). Item:
`RIMMANDRAKE_OWN_RED_SUPPORTING_TEST_SIXTEEN_HOURS_UNSEEN`, written 2026-12-02.

The case: Gimme Some Slack's `T_H_EXPLODE_PARSE` is `support_only` (a bar lists it under `supports`, none under
`decides`). It stayed red about 16 h after commit 7adc9ad396, because the certificate refuses only deciders, so the
red-decider route (`cert_red_decide`) never saw it, and nothing else files a red test.
Three earlier attempts put an alarm in `ops_watch.py`. Three reviews found new defects each time (2026-11-17), and
nothing landed. This design follows the item's note of 2026-11-17 instead: the certificate rerun unit already runs every
offline test on the current build. There, outside the tick, each red test that decides no bar gets one advisory item.

Each promise has a test of its name in `src/RimMandrake/rimflow/selftest_red_supporting_routed.py`.
This page covers only these functions; the rest of the file has its own pages.

## ACCEPTS (the only inputs this is built for)

- **a-certificate-run-reading.** The `run` field of `maturation.py certificate <Mod> --run --resume --json`
  (`judge_certificate.run_offline`): `failed`, a list of test ids. The mod's `test_table.json` in the rerun's clone,
  with each test's `runs_today` stamp and each bar's `decides` and `offline_decides`.
- **a-route-book.** `<dispatch state>/cert_rerun/<Mod>.support.json`, `{test: {item, build}}`, written only here.

## DOES NOT SURVIVE (not promised)

- **a-red-that-no-rerun-sees.** The rerun runs only when the tick starts it (a certificate with stale decider stamps,
  `cert_rerun_decide`). A test that turns red while no rerun runs is found at the next rerun, not before. A red hidden
  behind a green stamp on an unchanged build is never rerun (`--resume` keeps it).
- **a-lost-route-book.** If the book is deleted while an item is open, the next red files a second item (a new name).
  An item is never reused by its name alone: two tests whose words were cut to fit one name share it.
- **a-publish-that-did-not-land.** `file_and_publish` reports a filing whose publish then failed as filed; the item is
  in the dispatch clone's shard, and the next ledger publish carries it.

## PROMISES (each one is owed a test of the same name)

- **a-red-supporting-test-is-found.** `support_reds` names each test that the run failed, whose stamp reads `FAIL`,
  and that no bar decides. A red decider, a test cut or not started (`UNMEASURED`) and a green test are not named.
- **no-reading-is-could-not-look.** A run with no reading, or a table that cannot be read, returns `(None, why)`,
  never an empty set.
- **a-red-supporting-test-gets-one-item.** A red supporting test with no open item gets one filed item, named
  `RIMMANDRAKE_GREEN_<MOD>_<TEST>_SUPPORT_RED`, whose title names the mod, the test and its build.
- **an-open-item-is-reused-never-a-second.** At the next rerun, while the test stays red and its item is open, nothing
  is filed.
- **an-ended-item-on-the-same-build-is-not-refiled.** When its item ended and the test is red on the same build,
  nothing is filed. On a new build, one new item is filed under a free name.
- **a-filing-that-fails-says-so.** A refused filing is a route with `error`, and the book keeps no item for the test.
- **the-worker-routes-and-the-gate-is-unchanged.** `cert_rerun_worker` writes `support_routes` in its result and files
  the item while the certificate's `ok` stays as the certificate says. A routing failure is `support_error` beside the
  result and never stops the table's publish.

Later lists beside this page: `polish.md` (none yet) and `next_version.md` (none yet).
