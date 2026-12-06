# WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261206-002631

Worker: detached run rm-detached-bench-live-restore-dispatcher-4d3a102c-1796516807 (SteveDesktop). All groups done.

| ticket | class | outcome | commit | reading |
|---|---|---|---|---|
| LIVE_RESTORE_DISPATCHER_4D3A102C | REAL (tool fault) | fixed, closed | 5ce41e3273, 506f175a4b (form), a9a4b399b5 (fresh reader's test repair) | Archmagi last_ok_tick 00:51:19Z read 00:53:41Z; Designer clone origin/main 45eb9a8ab5 (16:46 PST) |

Cause (measured on Archmagi, 00:29Z): the Designer role clone was 4 days behind (origin/main 291b57d69b). Each beat
fetched it twice (`role_launch.judge_sync`, 45 s; `level_idle_clone`'s `./sync`, 300 s per git call). The timeout killed
`git fetch` only. Its index-pack orphans (360 + 510 MB) filled rm-metronome.service's 1 GB cgroup, and the dispatcher
tick starved from 00:00:55Z.

Restore: the orphans were killed, one catch-up fetch ran in its own unit (its index-pack peaked at 1.8 GB), and 36
partial packs (3.3 GB) were removed.

Fix: git runs in its own session and is killed as a group (`judge_sync`, `seat_sync._run_group`). A fetch that timed out
starts `catch_up_fetch`, a systemd-run unit for each clone. Page: design/specs/2026-12-06-cut-fetch-kills-its-group/boundary.md.
Test: selftest_cut_fetch.py, red on the parent (a live orphan) and green on main c6794cd8a.

Polish: 1f50bd1ad5 dropped the seat_sync line "plan step 4" from the polish list (judged wrong: the refusal errs safe).
