# Polish beside design/specs/2026-11-19-run-return-reap/boundary.md

- `src/RimMandrake/rimflow/detached_helper.py`: on SteveDesktop every `return` step ends `conductor log FAILED: [Errno 2] No such file or directory: '/mnt/d/ClaudeWork/rimmandrake/conductor/log.md'` (journal of rm-clone-return.service, 2026-11-28 21:15 PST), because that machine has no Conductor log; the clone is still returned. Skip the step, or say `no conductor log on this host`, where the log's folder is absent.
