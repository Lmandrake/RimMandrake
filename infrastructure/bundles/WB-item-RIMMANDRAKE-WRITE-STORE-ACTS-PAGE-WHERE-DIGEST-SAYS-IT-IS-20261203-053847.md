# WB-item-RIMMANDRAKE-WRITE-STORE-ACTS-PAGE-WHERE-DIGEST-SAYS-IT-IS-20261203-053847

| member | class | outcome | commit | live reading |
|---|---|---|---|---|
| RIMMANDRAKE_WRITE_STORE_ACTS_PAGE_WHERE_DIGEST_SAYS_IT_IS | REAL | closed | 00f26f7d30 (reader repair a2559f6e52) | Archmagi digest 2026-12-03 wrote /mnt/d/ClaudeWork/rimmandrake/ops_watch/owner/store_acts_2026-12-03.md |

Cause: the Conductor's pre-step passes `--out-dir /home/mandrake/rm/bench/Transient` from its own pool clone, and
242166b3b0 treated any `--out-dir` other than the clone's OUT_DIR as a test run. Fix: only `--dry-run` or a `--state`
other than STATE keeps the owner file local. The 2026-12-01 and 2026-12-02 files were copied into the owner folder.
All members have an outcome; the bundle is done.
