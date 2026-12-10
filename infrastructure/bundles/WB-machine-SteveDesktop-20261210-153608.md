# WB-machine-SteveDesktop-20261210-153608

Members: OPS_STEVE_FEED_IDLE_LANE_HURP (1).

- Class: REAL, an alarm with a true reading. The ring of 2026-12-10 14:22Z was a true idle: an idle testq tick took 18 to 20 min.
  f1d4cc7ca0 (an earlier run) fixed the main cause. The alarm cleared at 15:08:41Z. On 2026-12-10 the dispatch pointer
  1cd677b99e2e carried the fix, and idle ticks then measured 9 to 12 min of wall clock (journalctl testq-tick on Archmagi).
- No split recorded. The ticket's own check is the alarm (ops_watch STEVE_IDLE_TAKEABLE reopens this id when it rings),
  and no open STEVE_IDLE alarm was in ops_watch/alarms.json at 2026-12-10 16:23Z.
- Fixed in this run: each fill ran gapprobe twice on the same inputs. The cause: the drop round for undeclared chain
  names (FlowWorks `proofs`, Pyrelands `checks`). The fix: gaps.probe answers once per process. Commits: 1cfc91e5cd
  (HEAD key); ea4f4cf5e0 (key on the src tree at origin/main, because data commits moved HEAD in the middle of a fill).
  The fresh reader's repairs are ed302541c1 and 3402d886bc. Test: selftest_testq_gaps t_probe_once_per_process, seen
  red, then green.
- Live reading (on Archmagi, on the live queue, with the landed probe): FlowWorks fill_plan took 224 s with 2 probes
  before the fix and 124 s with 1 probe after it. A second plan in the same process took 39 s.
- Not measured: the wall clock of an idle tick on a pointer that carries ea4f4cf5e0. Read it on an idle tick with
  `ssh mandrake@archmagi-wsl 'journalctl --user -u testq-tick.service --since -1h | grep Consumed'`.
