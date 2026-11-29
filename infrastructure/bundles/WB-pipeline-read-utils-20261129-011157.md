# WB-pipeline-read-utils-20261129-011157: state

Done, one run, no restart. Every member closed.

| ticket | outcome | commit |
|---|---|---|
| RIMMANDRAKE_READ_FIX_C06651542E_WITH_FRESH_EYES | Problem fixed: ops_watch.py ingame_visit_owed read a fast-add visit writer named in waits_on as "no driver" (promise live-pipeline-visit-is-busy). Every rm- unit in waits_on now counts. File FLAGGED. | 5ffa7dc502 (fix), ef2f62df70 (records) |
| RIMMANDRAKE_READ_FIX_F3468ECB08_WITH_FRESH_EYES | land.sh READ-CLEAN; land_door.py was already clean | ef2f62df70 |
| RIMMANDRAKE_READ_FIX_F3468ECB08_D34499_WITH_FRESH_EYES | READ-CLEAN; gap fixed: selftest_land.py was run by no door, row added to pipeline_tests.json | 55e773ae21, 1acdf6146c |
| RIMMANDRAKE_READ_FIX_DA3538472E_6DAC29_WITH_FRESH_EYES | ops_clocks.json READ-CLEAN | ef2f62df70 |
| RIMMANDRAKE_READ_FIX_390F0C0BBA_WITH_FRESH_EYES | test gap filled (a mod bundle on another machine), red on planted fault, green 29/29; READ-CLEAN | 1ef841c79f |

Polish of ops_watch.py's pages: cb4e7164ea, 814eea6844, c9eb7128e8.
Context use after the whole bundle: one group, well under the restart line.
