# Waste and rot: `src/RimMandrake/rimflow/refusal_contract.py`

Queue position 17, read whole: all 1,339 lines before repair; origin/main
`cbcd5ac99eefbd0246d3014942dc88bbdb03837b`, source commit `95a151329de257fc8180d6012764f98b06f3b3a9`, SHA-256
`42d106257e54053b9b871dc8cb7e00d7ca1759b906b54bfc508009cf0c3e79b7`.
Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`.

## Preflight

2026-12-16 01:26:17 PST: hook silent, origin fetched, source matched origin/main. No newer whole/clean evidence was
found; BENCH flag 201 remains (newer than the queue's Dec 2 clean). Only this ticket service and refresh timer ran;
parent owned scene_names.py analysis and previous publication/fresh reads. No other ticket worker owned this source.
No flags, ledger, central queue or clean-review status were changed.

## Local measured waste and repair

Every judge/gate submission uses `submit`. For each fresh refused clause it calls `_store`, which counted every
line of refusals.jsonl before appending the whole record and returning its line pointer. A multi-clause verdict
therefore recounted the unchanged historical prefix for every clause while already holding the exclusive store lock.

Read-only production input snapshot: `/mnt/d/ClaudeWork/rimmandrake/refusal_contract/refusals.jsonl` contained
15,113,250 bytes and 1,763 rows: 1,752 pass, 9 refusal, 2 malformed. A recorded Cold Storage verdict at
2026-12-10T17:36:52Z contributed four fresh refusal rows; this branch is an observed ordinary input, not a file-size
guess. Its four rows are retained verbatim in `fixtures/refusal_store_rows.json` with provenance.

Red-first test: a synthetic four-clause submission with those four recorded seed rows opened the whole record file
four times to count its lines. Repair: `_store` accepts the previous append's line count; `submit` keeps that count
in a local closure under its existing lock. It counts once on its first append, then increments from the pointer it
just wrote. The next submission starts afresh. No persistent cache, index or shared store format was added.
Default standalone `_store` calls, including criteria repairs, still count the current file.

Repaired counter test: at most one whole read per four-clause submission, with exact stored refusal bodies, SHA,
sequential line pointers and matching `_row_at` lookup; a second transaction sees the increased file length.
A recorded-input companion appends the four real Cold Storage rows and proves the serialized bytes and pointers
remain exact. Existing synthetic seeds are retained unchanged. This is a measured read-count reduction; the live
15 MB size indicates possible bytes per recount, not a measured production timing or daily-saving claim.

## Other paths and remaining growth

`_row_at` scans up to a pointer on cached-refusal lookup, and `_store` still makes its first full line count on each
independent transaction. The store retains whole historical evidence by contract. A shared byte-offset/checkpoint
format would affect readers and is outside this local repair; no such redesign is built. A subsequent read-only
trailing-day measurement found 118 appended rows / 957,668 bytes by their `at` fields. The existing cache maps keys
to line pointers; it does not avoid scanning the whole file for the next line count or the prefix for lookup.
That remaining growth cost is returned separately with fix:null; retention of required evidence is preserved.

```json
{"id":"refusal-record-full-count-growth","class":"problem","reason":"unbounded-growth","page_entry":"refusal_contract.submit and repair append through _store; first append of every independent transaction counts the whole file","why":"records retain whole historical verdicts and _store scans all15,113,250bytes/1763rows for the next line pointer while _row_at scans to a line; trailing24h added118rows/957668bytes, and key-to-line counters do not bound this scan; a shared count/offset checkpoint needs reader and append freshness design, while daily CPU and scan latency remain unknown","fix":null}
```

`check` and `repeat_key` can read the same evidence text more than once, but actual input-byte/frequency impact was
not measured here. Calibration's generated free-check result already has a content key and stored status; paid runs
remain explicit. No model or calibration command ran. The original refusal-contract spec and relevant tests/callers
were read; no other significant measured Problem was established. No retirement of historical refusal evidence was
found. Unknown elapsed time, peak allocation and live submission frequency are COULD NOT LOOK, not zero.

## Validation and landing

- New `selftest_refusal_store_reads.py`: red-first four recounts; repaired counter, transaction freshness, recorded
  bytes and pointer checks PASS.
- `python3 src/RimMandrake/rimflow/selftest_refusal_contract.py`: PASS, including malformed/refusal/pass/cache/alarm
  and test-store isolation cases.
- `boundary_check.py design/specs/2026-12-16-refusal-store-reading/boundary.md --tests src/RimMandrake/rimflow/selftest_refusal_store_reads.py`: 2/2 promises covered.
- All test writes use temporary stores; no outside output artifact, production write, model or game action.
- Repair landed as `4a6b4d8530054ca074485ba0742a807e51585fc1`; required fresh read is sealed. Historical source flags remain debt.

## Structured local finding

```json
{"id": "one-refusal-count-per-submit", "class": "problem", "reason": "wasteful", "page_entry": "refusal_contract.submit called by judge and component verdict writers", "why": "A four-row submit counted the same history four times; one starting count and ordered local pointers reduce that to one while preserving recorded rows and recounting for the next transaction.", "fix": "4a6b4d8530054ca074485ba0742a807e51585fc1; selftest_refusal_store_reads.py RED then GREEN"}
```
