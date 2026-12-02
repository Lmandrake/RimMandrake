# Work bundle WB-pipeline-operations-20261202-222633 (pipeline:operations)

State: done, 1 of 1.

| ticket | class | outcome | commit | live reading |
|---|---|---|---|---|
| OPS_DISPATCH_CLONE_BEHIND_UNSTICK_YUYW | REAL (a new instance) | closed, ring class tool-fault | fix 055ed6b23f, guard test ac7d7bb841 (fresh reader's repair), guard red eebde582f0, close cbf3e52e56 | Archmagi reading.json 3:48 PM PST 2026-12-02: clone behind_min 0.0 |

- Cause: `src/RimMandrake/rimflow/selftest_gemini_worker_slots.py` went missing from `/home/mandrake/rm/dispatch` between
  1:59:33 and 2:00:07 PM PST while origin changed it. seat_sync refuses a dirty delete ("no merge is defined"), and the
  clone was 4 local commits ahead, so no ff-only pull moved it. The clone sat 77 behind.
- Unstick by hand at 2:32:41 PM PST: `git checkout -- <that path>` in the dispatch clone (a deletion holds no bytes).
- Permanent fix: `maturation_dispatch.restore_deleted`, called by `sync_clone` after a refusal.
- Not found: the process that deleted the file. The journal lists no git op on the path in that window, and the slots
  selftest does not delete itself when it runs in a clone. The fix makes the deleter harmless to the clone's level.
- Not tested live: the restore path itself has not run on Archmagi (no new deletion since the fix).
