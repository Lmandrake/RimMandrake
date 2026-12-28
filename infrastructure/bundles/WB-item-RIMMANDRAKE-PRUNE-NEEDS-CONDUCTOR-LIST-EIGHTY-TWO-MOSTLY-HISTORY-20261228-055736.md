# WB-item-RIMMANDRAKE-PRUNE-NEEDS-CONDUCTOR-LIST-EIGHTY-TWO-MOSTLY-HISTORY-20261228-055736

Unit: rm-detached-bench-rimmandrake-prune-needs-conductor-list-e-1798437488, seat BENCH, Guardian. Restarts: 0.

| member | class | outcome | commits | live reading |
|---|---|---|---|---|
| RIMMANDRAKE_PRUNE_NEEDS_CONDUCTOR_LIST_EIGHTY_TWO_MOSTLY_HISTORY | REAL | fixed; the ledger holds the close | 04a18f9377 (fix and test), 9371d88319 (fresh reader's test repair) | rm-deadman.service on Archmagi 2026-12-27 10:19 PM PST: 380 promises, 430 at 10:04 PM PST; this item is not among the 2 broken |

Cause: the user retired the Maturation Pipeline on 2026-12-27. rm-maturation-page.timer was stopped at 8:48 PM PST and
rm-maturation-dispatch.timer at 9:54 PM PST. `src/RimMandrake/rimflow/live_retired.txt` did not name the two timers, so
deadman_check.py still swept 50 promises of closed items on them. The sweep that ended at 9:53 PM PST reopened two items.
The timer holds recorded at 9:54 PM PST paused the promises; the two lines in live_retired.txt end them.
