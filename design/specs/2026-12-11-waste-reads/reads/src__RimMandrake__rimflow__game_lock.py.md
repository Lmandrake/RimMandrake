# Waste and rot: `src/RimMandrake/rimflow/game_lock.py`

Queue position 19, read whole: all 1,097 lines; origin/main `10f3c6d19837e4dc7e4479251bc0486e99b4ab95`,
source commit `5fdfdb8ea2a5057fc85477694a1a224ff5f4481e`, SHA-256
`91c29c7651fdf085636b3b2b8d660d95c7c5b82fad5b8d07477b1b09e00c693c`.
Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`.

## Preflight

2026-12-16 01:30:45 PST: hook silent, origin fetched, local source matched origin/main. No newer whole/clean evidence
was found; BENCH flag 39 remains (newer than the queue's Nov 21 clean). Only this ticket service and refresh timer
ran; parent owned run_alive.py analysis and earlier publication/fresh readers. No other ticket worker owned this
file. No central queue, ledger, code review status or flags changed.

## Recurring work and outcome

The timer paths through `maturation_nonmod`, `list_dispatch` and `maturation_dispatch`, plus launch/bridge gates,
call query/query_all. A normal local query reads one small current lock and one current pipe-hold observation per
game. The games have different holders and holds; those are not repeated reads of one fact. It reads queue tickets
only when that game's queue directory exists. Reservation metadata adds a separate current fact; no whole hold
history or ledger replay is used to answer availability. `query_all` handles only this machine's games, leaving
remote polling to the queue/lane path.

The module avoids the known expensive Windows-holder probe on WSL query: heartbeat is the documented query answer,
while a claim performs full admission. It imports data-root resolution lazily for child execution and parses the
query command without argparse, as the existing speed contract describes. Historical 41/48/51 ms measurements are
not new measurements from this audit; current wall time is COULD NOT LOOK because no live lock query was executed.

`_read_lock` retries only the explicit WRITING state, ending with unknown after the writing grace. It is a conditional
read, not a fixed wait on every query. Heartbeat renewal while a real child lives serves readers that cannot inspect
that holder. Owner interaction, pipe holds, flight restrictions, process identity, inherited generation and the queue
have distinct authority; no concrete conflicting duplicate decider was established. Give-back reserves before release,
then rechecks ownership at release: another operation can intervene, so those observations are not merged casually.

Hold history rotation is explicit in the driver-lock boundary (past 4 MB, retained copy); this module does not replay
that history for availability. Compatibility with old lock writers remains a current promise; no retirement of their
accepted shape was found. No significant measured waste/rot Problem established.

Read one-game-lock and held-game-use boundaries, current recurring callers and relevant isolated test cases.
Source unchanged; no broad tests, real query/claim/release/renewal, game process, bridge or display action ran.
Current per-query read latency, ancestor-walk cost, launch frequency and daily totals are COULD NOT LOOK without
an isolated measurement of the real caller path. This whole-read evidence declares no clean-code verdict and clears
no flag.
