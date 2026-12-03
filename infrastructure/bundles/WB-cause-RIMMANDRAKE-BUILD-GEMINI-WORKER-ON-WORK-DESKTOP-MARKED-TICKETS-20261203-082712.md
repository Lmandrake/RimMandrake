# Work bundle state: WB-cause-RIMMANDRAKE-BUILD-GEMINI-WORKER-ON-WORK-DESKTOP-MARKED-TICKETS-20261203-082712 (cause:RIMMANDRAKE_BUILD_GEMINI_WORKER_ON_WORK_DESKTOP_MARKED_TICKETS, 1 member)

| ticket | class | outcome | commit | live reading |
|---|---|---|---|---|
| RIMMANDRAKE_CARRY_CONTROL_COPY_BY_GIT_TO_WORK_DESKTOP | REAL | fixed; home pipeline:control-store (219ae0821f); split of 4 parts, all red at shaping (9634b98578), all hold now (`list_shape.py holds`) | 8f62df76f6 (copy, reader, worker), d5f27b1214 (lint lists), b12c523af6 (fresh reader's repair), 4f8c1bc68c (reply in the worker's log) | Archmagi's export landed the first copy at 3:08 AM PST 2026-12-03 (cb2236fc3d); `control_copy.py check --commit origin/main` at 5:45 AM: `COPY rev 572 ... held=` 14 mods `; stops=none; advancing=Ignition` |

- Measured before the fix: a replay of `acts.jsonl` at rev 572 gave the worker the 8 owner holds and none of the 6
  control-layer OFF mods; neither of the worker's reads (door, git) saw `./pipe off <Mod>` or `./pipe off all`.
- Fresh reader (sealed, `D:\ClaudeWork\scratch\rimmandrake\fresh_reads\8f62df76f63f9e1dfcc221fba0cd65bb08b11ecb\`): two
  FIX decisions, repaired test first in b12c523af6 (every acts line's revision now checked; a fetch timeout in the
  export exits 4 instead of a traceback); `control_snapshot.py` PASS. `gemini_worker.py` is FLAGGED since 2026-12-02,
  so it is not read again. No third read.
- New machinery review: `new_machinery_review.py file 8f62df76f6 d5f27b1214` says no path needs a read.
- Not tested: the worker on the Work Desktop itself. Archmagi and SteveDesktop cannot reach it. The reply in its log
  (`## CONDUCTOR_COPY_BY_GIT_FOR_WORK_DESKTOP`) asks it to write its first `control_copy.py check` line and STATUS.md
  line there. The mid-pass stop guard in `run_slots_pass.acquire_next_work` has no test of its own; it calls the same
  `store_stop_line` that `t_store_stop_takes_nothing` covers.
