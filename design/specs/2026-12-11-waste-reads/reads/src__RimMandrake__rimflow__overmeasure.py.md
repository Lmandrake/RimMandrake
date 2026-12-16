# Whole waste read: overmeasure.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 28.
Read whole: all 1,038 current lines (49,747 bytes), contiguous untruncated chunks 1–350, 351–695 and 696–1038.
Origin/main `4b48d6d699c552c3df4c742703c1c72f2316d1c8`; source commit
`d12bc3ef7e150d91e935fecaa04c0a2b7b6840c4`, SHA256
`0cbb45b33c974baf1fc5f89533c6157ec2f764d3dc4e4f251e9549ba4e203d49`.

## Before the read

2026-12-16 01:51:40 PST: hook silent, origin fetched, source bytes equal origin/main. Exact-path current-origin
review search found no newer clean read or whole-read report. Flags UNSEATED:1 and OUTSIDE_REVIEWER:6/89 remain.
Only this ticket service and refresh timer ran. Its ordered worker owned the known whole_jobs/fast_add interface
repair; same-job fresh readers owned earlier changed tests. No other ticket worker owned overmeasure.py. No
queue, flag or review-status write was made by this historical audit.

## Recurring caller and measured readers

`maturation_dispatch._tick` calls `observe` on the gathered mod facts. `all_runs` reads the current and previous
versions' live rows before computing changed-run signatures. The boundary explicitly requires an independent
all-version row source: losing earlier rows in the brief builder must still be detected here. Replacing that
source with the brief builder's carried answer would remove the detector's stated purpose.

One read-only corpus probe called only `all_runs` for the 15 concept folders with VERSION.json. It returned 119
run groups / 10,506 rows, opened 108 distinct files exactly once each, read 27,147,190 source bytes, and took
0.385840 seconds with no errors. This is a local warm all-mod corpus observation; the tick's actual subset, cold
filesystem cost, allocations and daily invocation count were not measured. No duplicate whole-file open was
observed in this probe. It does not measure disk_looks, relation work or a full tick.

The three largest row files found by the separate row-file census were FlowWorks visit1 (2,725,437 bytes/362 rows),
Pyrelands visit1 (2,336,027 bytes/289 rows), and Ignition previous0.1.0 early rows (1,248,696 bytes/124 rows).
Their readable timestamps contained zero rows in the trailing24h. This says nothing about gross growth of the
whole shared history; timestamps may also be missing. No daily history-growth or total CPU claim follows.

## Waste and rot assessment

Within `observe`, signatures stop already-judged rows from repeating relation checks and ticket writes. A table
is read only for mods with something new to judge, and it is shared among their run/brief judgments. Prior rows
and cutoffs depend on the judged visit, so per-run prior selection is not one invariant answer to reuse. Relation
work is batched over the passed checks. The ledger veto reads its source once for the selected cutoff and shares
those lines across checks. The second source interpretation is intentionally as-of-before the judged visit; a
current receipt or latest ledger answer would falsely cancel an earlier refusal. That existing flag remains debt.

Look history distinguishes look kinds and scene identities; prior passes and prior refused/could-not-look items
have different applicability. Walk passes remain accepted all-version input, not a retired format. Original phase
observations and planted faults are explicitly excluded from locked-bar acceptance. Reload and look judgments
have separate contracts; no concrete conflicting duplicate authority was established. No unreachable command or
retired requirement was proved. Shared row-history retention or an incremental reader would need the writers'
contract, not a new cache invented in this read; its current growth rate and cost remain unknown.

Read the complete overmeasure boundary and relevant maturation-dispatch, row-writer, scene-input and ledger-veto
callers. No significant measured waste/rot Problem was established beyond those unknowns. Source unchanged; no
broad tests were run. No observe call, ticket raise, model, game, bridge, Conductor line or live mutation ran.
The completed read preserves every flag and makes no clean-code verdict.
