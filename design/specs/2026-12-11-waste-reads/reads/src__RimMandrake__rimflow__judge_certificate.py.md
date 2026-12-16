# Waste and rot: `src/RimMandrake/rimflow/judge_certificate.py`

Queue position 6 of [queue.json](../queue.json), read whole: 2,009 lines at origin/main `18ee0a9b7b`;
source commit `5e2fb952bce2e563d2dcb35acedcf71f539b1252`, SHA-256
`da82c1468d4b9bbd5b958facaaa1951054469ea6f71520ddc3b366a00eb70518`.
Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`.

## Before the read

2026-12-16 01:08:15 PST: stop hook silent, origin fetched, local source matches origin/main.
No newer clean/whole-read evidence was found; the historical flag remains at
`infrastructure/state/code_review/flags/BENCH.jsonl:103`. Other live-job prompts did not name this file,
and their clones were clean. Same-job fresh readers were reviewing earlier changed test files, not this source. No flag or clean-review record was written by this audit.

## Recurring paths and source counts

The Maturation wrapper `maturation.py:1202` calls `certify`; the queue's static timer chain also reaches it
through clone return, detached helper and report cards. `certify` sets a memo for one call and clears it in
`finally`. A single call reads its table once and the two red-proof/grandfather records once each.
Builds, blobs and red-proof matches are keyed by decider id, so repeated bar references do not repeat those
reads. `_scoped` shares test-program lists, mod-folder lists, build hashes and HEAD overlay reads during the call.
The on-disk content-hash cache shares unchanged file hashes between processes, uses full stat identity,
rejects racy stamps and drops missing paths on flush. The cache file is absent in this audit clone; no claim
about the dispatch clone's current cache size or hit rate is made.

`_head_view` batches over laid paths: one `git ls-tree` and, when blobs exist, one `git cat-file --batch`,
rather than one git process per path. The recorded build-id page describes an older 452 MB per-tick hashing
fault and its repair; that historical measurement is not a measurement from this read.

`run_offline` runs a shared command once and shares the result across rows. A green `--only` union batch
stamps its members; a red union intentionally runs each member alone to identify individual failures.
Writes of the table after completed work retain earned results when a later test is interrupted; reads
across those writes do not necessarily observe the same state.

## Outcome and unknowns

No new measured waste/rot Problem was established in this whole read. File-count loops have scoped or
persistent reuse where their inputs are shared; matching-looking parsers decide different questions unless
a concrete conflicting case shows otherwise. No documented retirement of the accepted grandfather/move
record formats was found, so compatibility alone is not called rot.
The production-stamp and build-id boundary pages were read for the relevant cost contracts.
No new tests or production certificate run was started: the source is unchanged, and a real certificate may
recover a leftover planted fault through `plant_record.check`, so it is not a pure cost probe.
Live elapsed time, cache hit rates, peak memory and daily retained-byte growth remain unmeasured.
This report settles a historical whole-read debt; it declares no clean-code verdict and clears no flag.
