# Waste and rot: `src/RimMandrake/rimflow/modledger.py`

Queue position 5 of [queue.json](../queue.json), read whole: 2,390 source lines at origin/main `18ee0a9b7b`,
source commit `88faedc87012c5ca357a61dec1b9d0b3d480abb5`, SHA-256
`bf7fd600561cc3cd0207247db64b7cbdb840a64187f475cedd36d4cc066950b4`.
Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`.

## Before the read

2026-12-16 01:01:44 PST: the stop hook printed no order; origin/main was fetched; the source matched origin/main.
No later clean-read record was found. The existing flag at
`infrastructure/state/code_review/flags/OUTSIDE_REVIEWER.jsonl:35` remains debt.
Other job prompts did not name this file, and their clones were clean; at the live-unit check only this ticket
and `RIMMANDRAKE_CALIBRATE_WALK_LOOK_JUDGE_PEBBLES_UNDER_SMOKE` remained running.
No flag or clean-review record was written by this audit.

## Finding: static metadata repeatedly requested unrelated operational controls

Landing path: `publish_tree_checks.json` invokes `selftest_modledger_tree.py`, which calls `modledger.lint`;
`_lint_views` renders the ledger views. Launches and ledger appends also render views. `config` refreshes three
operational settings on every call, so calls made only for schema, writer permissions, token calibration or
line formatting read the same controls again in event and rendering loops.

Measured input: the first fifteen recorded GimmeSomeSlack BACKFILL events at `18ee0a9b7b`, frozen in
`src/RimMandrake/rimflow/fixtures/modledger_static_metadata.json`; only the offset metadata is synthetic.
Before the repair, `render_views` made nineteen `CS.read_snapshot` calls. After the repair it makes three.
The SHA-256 of the serialized rendered view mapping stays
`9e9da77fedc8105f105e089de21c76c184d47c1ddd27aa7c330fc7edf11956b0`.
This is an exact output comparison on recorded event bodies, not an estimate of live elapsed time.

The local repair exposes the existing JSON-file cache through `_file_config` and routes static-only accesses
through it. Public `config` continues to refresh every operational setting at every call. No new cache, index,
store, limit or second source of an operational setting was added.

`python3 src/RimMandrake/rimflow/selftest_modledger_static_metadata.py` was RED FIRST:
nineteen snapshots instead of three; static metadata reached controls; next-call freshness stayed green.
After repair all four tests read PASS, with the same view digest and three snapshots.
`selftest_steering_context.py` reads GREEN (6 tests), including store changes reaching the next client call.
The narrow boundary page is `design/specs/2026-12-16-modledger-static-metadata/boundary.md`;
`boundary_check.py` reports all four promises covered.
`selftest_modledger.py`, `selftest_modledger_version_bars.py` and `selftest_modledger_backfill.py` all read
`0 failures` after the static-metadata repair. The offset test then also read green.

```json
{"id":"static-metadata-controls","class":"problem","reason":"wasteful","page_entry":"publish_tree_checks.json modledger-tree check -> modledger.lint -> _lint_views -> render_views; appends and launches also render views","why":"the recorded fifteen-event view input caused nineteen operational snapshots because static metadata access called config repeatedly; reusing the existing file cache reduced snapshots to three with the exact rendered mapping preserved","fix":"ef76f7a2632cecd4a38ab3511cff1c21700e4442; selftest_modledger_static_metadata.py RED then GREEN"}
```

Refusal record, family `code_review`: evidence `modledger.py:93`, `std`, `tokens`, `kind_allowed`, `_one`, and
`selftest_modledger_static_metadata.py::t_recorded_views_avoid_static_control_reads`;
observed: nineteen operational snapshots for one recorded view rendering;
would_pass: exact original views with three required snapshots and fresh controls on each public config call;
smallest_fix: route static-only metadata reads through the existing file cache.
The repair landed as `ef76f7a2632cecd4a38ab3511cff1c21700e4442`; the source flag remains debt.

## Other categories and unknowns

Append reads happen under the append lock; view generation reads after append writes. Those reads cross relevant
writes and were not combined. Search already has an offsets/reducer-keyed disposable SQLite index. `_offsets` had also read every shard whole to compute its byte size, despite requiring only file metadata.
The offset fixture went red on two whole reads, then green on zero with exact byte lengths, empty files,
multibyte text and an unexpected shard name preserved. The local repair uses file size metadata and retains
the old zero-on-OSError behavior; no new name validation was added. Historical ledger growth alone is not waste: packet, audit, deletion and search commands read that
required history. No demonstrated conflicting deciders, unreachable public interface, or documented retired
requirement was found. Live wall time, peak memory and daily growth remain unmeasured.

A second local finding (`wasteful`, same landing/launch callers): `_offsets` loaded every shard for length only;
the source count was one whole read per shard per metadata request. The test observed two whole reads on the
original two-file fixture and zero after the repair; the final fixture also covers an unexpected shard name.
Refusal, family `code_review`: evidence `modledger._offsets`; observed whole content reads for size metadata;
would_pass identical byte lengths with no whole content read; smallest_fix use file size metadata.
Live elapsed savings remain unmeasured; the offset repair landed in `ef76f7a2632cecd4a38ab3511cff1c21700e4442`.

## Structured local finding

```json
{"id": "offsets-read-only-sizes", "class": "problem", "reason": "wasteful", "page_entry": "modledger render/append offset metadata on the timer and landing paths", "why": "Two fixture shard contents were read only to get byte lengths; getsize yields identical offsets for multibyte, empty and unexpected-name shards with zero whole content reads.", "fix": "ef76f7a2632cecd4a38ab3511cff1c21700e4442; selftest_modledger_static_metadata.py RED then GREEN"}
```
