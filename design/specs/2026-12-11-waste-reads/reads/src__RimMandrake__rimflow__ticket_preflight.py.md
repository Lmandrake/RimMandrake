# Waste and rot: `src/RimMandrake/rimflow/ticket_preflight.py`

Queue position 20, read whole: all 1,072 lines; origin/main `10f3c6d19837e4dc7e4479251bc0486e99b4ab95`,
source commit `f91a04b90f435ddf18ac9ac516cf8052a1020141`, SHA-256
`e081f4645bd996992aabde2d920565a5dc756b0446f8c1dada1840ba4f36914c`.
Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`.

## Preflight

2026-12-16 01:31:39 PST: hook silent, origin fetched, source matched origin/main. No newer whole/clean evidence was
found; BENCH flag 139 remains. Only this ticket service and refresh timer ran; parent owned run_alive.py and prior
publication/fresh readers. No other ticket worker held this source. No source, ledger, flags, central queue or review
status changed.

## Reachable work and source counts

Filing and helper launch use Shadow; the compatibility boundary explicitly makes legacy claim/start Shadow calls
quiet (no read, refusal or timing row). Those no-op entries are supported compatibility, not a second active pickup
gate. Helper launch runs `run_item_apart` in its own process/unit to keep the documented ledger-fold memory out of
the tick. That process reads the ledger once for kind/needs and passes its item map to the supervised child.
`run_item` reads ticket prose and proof once; indexes in `_child` are conditional on declared facts: one tracked-path
list when needed, one cached def load, one source-def load and one tier accessor. `_id_checks` shares its loaded item
map with `_full_check` via context. The source's prepared index rule avoids rebuilding mounted mod/def indexes at a
door; missing caches remain UNMEASURED with a build command. No whole installed-mod scan was run in this audit.

The explicit `sweep` loads indexes and the item map once, passes the same objects per ticket and uses memoized path
sets and def indexes. Its per-ticket inline path does not fork another child. Normal supervised children freeze the
inherited heap before fork to reduce copy-on-write pages as the source documents; the parent unfreezes after fork.
No timing or allocation saving is inferred from these source paths.

One B11 SHA reference uses two git calls, resolution and ancestry. No real ticket corpus showing a costly repeated
SHA group was measured; no batching mechanism is added from the shape alone. Different refs can legitimately have
different ancestry answers. Current actual launch frequency, index sizes, per-door wall time and heap pressure are
COULD NOT LOOK without a safe caller measurement; no daily cost is claimed.

## Manual timing concern and outcome

`timing(last=200)` parses the whole timing file before slicing the last valid dictionaries. Read-only snapshot:
`/home/mandrake/.local/state/rimmandrake/preflight/runs.jsonl` contained 1,395,165 bytes / 3,652 rows. Search found only
`cli.py`'s manual `rimflow preflight --timing` production caller, not a timer/landing/launch loop. Under the review
method that cost is polish; no significant recurring-path Problem is established. The adjacent compatibility-page
`polish.md` retains it, including malformed-line skipping, `last=0` and historical pickup statistics that a future
bounded-tail reader would need to preserve. Appends plus this manual reader do not establish a recurring growth
Problem under the stated scope.

Read the current pickup-compatibility boundary, relevant original ticket-preflight spec sections 5.2/5.4/7, filing
and helper-launch callers, and existing source/timing tests. No conflicting active decider or retired accepted
format was proved. Source unchanged; no broad tests, preflight sweep, model, game query or live write was run.
This whole read declares no clean-code verdict and clears no flag.
