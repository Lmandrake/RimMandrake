# Polish beside design/specs/2026-11-27-restart-alarm-reads-progress/boundary.md

## (fresh read, WB-pipeline-read-utils-20261128-092119, 2026-11-28)
- `src/RimMandrake/Utils/restart_reconcile.py` the `seen` cache is keyed by session id only.

## (the Conductor, 2026-12-03, after the ring of 2:50 AM PST on OPS_RESTART_UNSTICK_BENCH_YCVY_ZEXY)
- `src/RimMandrake/Utils/restart_reconcile.py` reads a window that holds its restart for an open question card to the owner as a stuck seat, and reopens the fix item. risk: each card that stays open over an hour past the hard context line reopens `OPS_RESTART_UNSTICK_<seat>` and rings `NEEDS CONDUCTOR`, though no tool failed (seen 2026-11-05 and 2026-12-03); the reading should be one log line "waits for his answer", with no reopen.
- `src/RimMandrake/Utils/restart_reconcile.py` writes `live broken` on its alarm item and never `live kept` when the request is matched later. risk: `rimflow close --ring-class true-reading` then refuses ("no clear reading since its newest ring") until someone writes the clear reading by hand; on 2026-12-03 the Conductor wrote it with `rimflow live --result kept` after `restart_reconcile.py --no-file run` printed `[]`.
