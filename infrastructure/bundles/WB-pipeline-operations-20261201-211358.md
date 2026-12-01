# WB-pipeline-operations-20261201-211358

Home pipeline:operations. Members: 1. State: DONE (the one member is parked behind a live run).

- `OPS_DISPATCH_CLONE_BEHIND_UNSTICK_YUYW`: blocked on `RIMMANDRAKE_FIND_WHAT_DROPPED_REVIEW_RECORD_LINE_DISPATCH_CLONE_STUCK` until done.
  - Step A: keep, parked. The alarm of 2026-12-01T20:40:34Z (clone_behind_min 24.2 > 15) was a real stick, not a
    one-tick lag. The owner filed the cause at 21:12Z as `RIMMANDRAKE_FIND_WHAT_DROPPED_REVIEW_RECORD_LINE_DISPATCH_CLONE_STUCK`:
    the dispatch clone's outside-review records file had one line missing against its own HEAD, and the pull refused for
    52 commits. A live detached run (rm-detached-bench-rimmandrake-find-what-dropped-review-rec-1796159606) holds that
    cause and its files.
  - Reading at 2026-12-01 1:16 PM PST, Archmagi `/mnt/d/ClaudeWork/rimmandrake/dispatcher/maturation/reading.json`:
    clone.behind_min 0.0, level since 1:13 PM PST, clone_sync SYNCED b736a46c4 -> 58e660c49. The alarm has cleared.
  - Steps B and C: no free member. The guard of this ring is that run's red test. When that item closes, this item
    records that test as its class guard and closes with that item's commit (the 11-26 pattern).
- Open polish, not taken (this run changed no code file): the alarm line in the comments of
  `src/RimMandrake/rimflow/maturation_dispatch.py`, on `design/specs/2026-11-19-maturation-dispatch-reads/polish.md`.
