# Work bundle WB-pipeline-operations-20261210-210029 (pipeline:operations)

Worker: detached run rm-detached-bench-ops-dispatch-clone-behind-unstick-yuyw-1796936445 (SteveDesktop, seat BENCH).

| member | class | outcome | commit | live reading |
|---|---|---|---|---|
| OPS_DISPATCH_CLONE_BEHIND_UNSTICK_YUYW | REAL (tool fault) | fixed and guarded; dated wait 2026-12-11 for the live pass | e7bc46519a, 4eb042d2c0 | NOT READ: Archmagi's verified pointer b8c434fe05 still holds testq/ingest.py at the old bytes (2026-12-10 1:22 PM PST) |

## Group 1: OPS_DISPATCH_CLONE_BEHIND_UNSTICK_YUYW

- Ring: Archmagi ops_watch series maturation.jsonl read clone_behind_min 4.8, 16.3, 17.8 min at 20:19Z, 20:31Z, 20:42Z on 2026-12-10, and 0.0 at 20:54Z. Each tick's seat_sync refused on a local "ledger: DISPATCHER notes" commit that was not on origin/main.
- Cause: testq/ingest._publish (the Dispatcher's note publisher in the shared dispatch clone) replayed the commit onto origin/main, then ran ledger_lint with --base origin/main. Another writer of the clone fetched between the replay and the lint, so a peer's newer BENCH.jsonl line read as removed (NOT_APPEND). Dispatcher journal: refusals at 20:20:30Z, 20:29:22Z, 20:35:58Z, 21:15:04Z. Example: head 4b5f0ae00a was replayed on 6979a3b98c, and the peer commit dce0cba5ee landed at 12:22:08 PM PST.
- Fix e7bc46519a: _publish lints against merge-base(head, origin/main), the commit that the head was replayed onto. A moved origin now only makes the push fail non-fast-forward, and the publish loop replays again.
- Guard: src/RimMandrake/Utils/selftest_dispatch_clone_unstick.py::t_peer_fetch_between_replay_and_lint_does_not_refuse. The case FAILED on the old code with the live NOT_APPEND text. It passes 5/5 on e7bc46519a and on 4eb042d2c0.
- Fresh read: sealed /mnt/d/ClaudeWork/scratch/rimmandrake/fresh_reads/e7bc46519a45231cecfc78e3878528244f045b30 (Codex). It found no finding in ingest.py and one test gap in the dirty-view case, which the reader repaired at 4eb042d2c0.
- Left: the live pass. Next: when Archmagi's verified pointer reaches e7bc46519a or a later sha, read the dispatcher journal and the clone_behind_min series, then close with --live.
