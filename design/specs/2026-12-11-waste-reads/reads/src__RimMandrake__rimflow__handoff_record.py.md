# Waste and rot: `src/RimMandrake/rimflow/handoff_record.py`

Queue position 14, read whole: all 1,480 lines, origin/main `98c1e0959f21f02d7a3d9c245b16be2e54493708`;
source commit `2ad07c24ad84b1cec085480854448c8aba4b5ef3`, SHA-256
`bf256dbc075b9b81057ddecbf6da6888f532e4510653ecb58aec1a25578ab665`.
Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`.

## Preflight

2026-12-16 01:22:28 PST: hook silent, origin fetched, source equals origin/main. No newer whole/clean evidence in
current review or standard-scan records; BENCH flags524and525 remain. Only this ticket service and refresh timer
ran; parent owned earlier source reports/publication and same-job fresh readers owned changed tests. No other
ticket worker held this source. No source, ledger, queue, flag or review-status change was made.

## Append/full-read growth returned for shared-store work

`_append` appends a JSON event and fsyncs. Every `write` or `settle` replays `state(read_events(path))` while holding
the journal lock. `list_dispatch` also reads the journal through multiple `inbox` calls during each tick.
The existing `tick_scope.kept` shares the parsed event list when the journal stamp is unchanged inside one tick;
it prevents repeated parsing within that tick. Its cache is cleared on outermost scope exit. `handoff_record`
does not use the persistent across-tick `kept_dir` for journal state; even an unchanged next tick starts again.
`state` replays records/repeats/settles to decide current inboxes and attempts.

Read-only snapshot in this audit: `/mnt/d/ClaudeWork/rimmandrake/dispatcher/handoffs.jsonl` contained3,583,663bytes,
1,235events. The trailing24hours, selected by each JSON event's `at`, contained135events totaling307,632bytes.
Those are one observed window's additions, not a forecast or a stable rate. No production trim, archive, rotation
or journal index was found by repository searches over `src`, `infrastructure` and the integration/read specs.
The module explicitly documents append-only history; the same full reader consumes that growing history.

The retained history has necessary readers: `try_of`, once-per-run delivery, closed-episode settlement and writer
census. Deleting old events by age would change those promises. The repair therefore needs a shared replay/checkpoint
contract that preserves history and freshness across write/settle/readers. It is not a local-file deletion or a new
cache to add in this read. Return with fix:null under the method's append/full-read/no-index growth reason.
The measured growth establishes that input does not stay fixed; live scan elapsed time, peak memory, current
invocation count, filesystem compression and daily processor cost are COULD NOT LOOK without further observation.
No daily CPU/latency saving is claimed, and history's mere existence is not called waste.

```json
{"id":"handoff-journal-full-replay-growth","class":"problem","reason":"unbounded-growth","page_entry":"handoff_record.write/settle plus recurring list_dispatch.inbox calls","why":"_append retains events and read_events/state replay the growing whole journal, with only tick-local parse reuse and no production trim/index found; live journal3,583,663bytes/1235events had135events/307632bytes in trailing24h; a shared incremental current-state reader must preserve try/census/once-per-run history and next-call freshness; current scan latency unknown","fix":null}
```

## Other paths and validation scope

`replay_evidence` memoizes one historical replay across writers during an assessment; it does not run the full replay
for each writer. `assess` computes the census once, then state writes force later observations to refresh: those are
not assumed to be the same snapshot. `--writer --check` still evaluates all writers before filtering, but the daily
assessment shares its expensive replay and no per-writer cost case was established. Replay is an explicit probe,
not automatically run on every inbox call. Old/new log bridges remain controlled by the current writer-state table;
no complete retirement order was found.

Read the integration boundary whole, relevant design key/retention contracts, tick_scope reuse and list_dispatch
callers, and matching attempt/census tests. Source unchanged; no broad tests or replay command were run. The journal
probe only read the input file; it wrote no outside artifact. This report makes no clean-code claim and clears no flag.
