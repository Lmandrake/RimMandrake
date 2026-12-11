# WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261210-223752

System: cause:RIMMANDRAKE_KEEP_ROLE_NOTES_ON_ONE_LIVE_ITEM. Members: 2. Worker seat BENCH, clone LIVE_RESTORE_RM_TIP_CHECK.det (SteveDesktop).

## RIMMANDRAKE_FIX_TIP_CHECK_RED_7F7587BC

- Class: ALREADY FIXED. The red was a stale planted fault (the mutant text of `t_clone_age_counts_from_heads_last_move` no
  longer matched `maturation_dispatch.py`). c1684e66fb (Codex run rm-codex-job-6e660488) repaired the mutant text.
- Reading: `python3 src/RimMandrake/rimflow/acceptance/lint_reads_dispatch_trio_breaks_accept.py` at e4ebdadf84: rc=0,
  6 of 6 planted faults caught. ops_watch also read it green on the tip check at 7bc162928427.
- State: CLOSED at c1684e66fb (ledger ffe9d9c1d5).

## LIVE_RESTORE_RM_TIP_CHECK

- Class: REAL, files held. On Archmagi `rm-tip-check.timer` is inactive since 2026-12-10 13:43:39 PST. The Codex run
  `rm-codex-job-e5ca8ce2fbe94a9c9235384d17ed5ffc` (ticket RIMMANDRAKE_FIND_WHY_TIP_CHECK_POINTER_STAYS_THREE_HOURS, pid
  1471292) ran `systemctl --user stop rm-tip-check.timer` itself (its Codex session rollouts under
  `~/.codex/sessions/2026/12/10/` on Archmagi), installed the runtime drop-in
  `/run/user/1000/systemd/user/rm-tip-check.service.d/90-pointer-repair-e5ca8ce2.conf` (ExecStart = its scratch tree
  `/home/mandrake/rm/scratch/BENCH/cx-rimmandrake-find-why-tip-check-208d8fa2-1796938741`), and starts the service by hand.
  No line of that run starts the timer again.
- Plan: wait on pid 1471292 (`/mnt/d/ClaudeWork/rimmandrake/scratch/tipwait/wait_codex.sh`); when the run ends, remove the
  drop-in, daemon-reload, start the timer, read is-active, close with --live.
- Waited on the Codex unit 13:46 to 18:21 PST (`waitalive.py` job codexwait-e5ca8ce2). Installed the transient unit
  `rm-tip-timer-restore-e5ca8ce2` on Archmagi (script `/mnt/d/ClaudeWork/rimmandrake/tip_timer_restore/restore_after_e5ca8ce2.sh`)
  to start the timer when that unit ended. The timer was started again at 17:39:02 PST by an actor not identified (no Codex
  session line names a start); the drop-in was gone by 18:22 (ExecStart = `/home/mandrake/rm/dispatch` tip_check.py run).
  The restorer ran at 18:21:32 and found the timer active.
- Reading: the sweep's `kept` at 2026-12-11T01:48:33Z; deadman sweep 18:23 PST: 404 promises, 404 kept, 0 broken.
- State: CLOSED --ring-class true-reading --live "unit=rm-tip-check.timer max_age=2h" (ledger 3df770a4e6). Bundle done.
