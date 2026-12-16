# Waste and rot: `src/RimMandrake/rimflow/fresh_read_beside.py`

Queue position 21, read whole: all 1,021 lines before repair; origin/main
`010f961b4e0ee391fa6032f7d75fb0d488812397`, source commit `555c21e4c69ea102bcb1cf92c5b266ad43637e6e`, SHA-256
`6e3408f2e6c00a3ab3fa983eec5fe8382e8644388e71257f273295ceb63f6689`.
Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`.

## Preflight

2026-12-16 01:34:50 PST: stop hook silent, account gate YES, origin fetched, source matches origin/main. No newer
whole/clean evidence was found; BENCH flag 203 remains (newer than the queue's Dec 2 clean). Only this ticket service
ran; parent owned earlier publication and fresh readers of distinct changed tests. The dirty source paths belonged
to the earlier refusal-contract unit. No other ticket worker owned this source. No flag, review status, central
queue or ledger was changed.

## Measured local Problem and repair

`fresh_reader.read_published` calls `read_fix`, which builds the packet for each eligible code fix after landing.
`page_inputs` already reads committed page bodies to resolve each file's page/test mapping; `build_packet` reread
contributing pages to include the same bodies in its files. Both calls select the same immutable commit.

Read-only production input: published commit `41d71a36d72d2560e4d0e3910d77d0be2998b631`, requested
`src/RimMandrake/Utils/run_selftests.py` and `src/RimMandrake/Utils/selftest_selftest_deadline.py`.
Counter at `source_text`: 39 reads total, five contributing boundary pages each read twice. Observation elapsed
0.5866 s for the whole packet, not a controlled timing baseline. Packet had 11 files and digest
`f9b301863da0259825a3752a044d79960878d9dd09f4420b19555952567abfc4`.

Red-first temporary-Git test: exact expected packet contents and mapping passed, but page read count was 2 rather
than at most 1. Repair passes already-read contributing page bodies from `page_inputs` to `build_packet`; requested
pages also reuse those bodies. Unrelated candidate pages do not enter the packet. The existing page-input mapping
remains the return value, with an optional call-local output map. No persistent cache, store, index or limit added.

The real published packet now uses 34 source reads with no duplicate path, and its digest is exactly unchanged.
The second elapsed observation was 0.5488 s; concurrency/cache effects were not controlled, so no timing saving is
claimed. The test also requests the page itself and leaves an unpublished page edit in the working tree, proving
that committed contents and requested/supporting associations remain exact.

## Other work and unknowns

Completed reads use existing path/blob entries tied back to sealed decisions; they avoid new model inspection of
accepted unchanged bytes. Prepared sessions reuse only verified transcripts, while repairs resume the sealed reader.
Index scans are confined to the queried commit's records, not a whole-history scan. `_homed_mod` reads home pages
for paths without a direct mod classification, but current count/cost was not measured and no new mapping cache is
proposed. Large-packet fitting, provider capability checks and flag verification retain their present contracts;
no other significant measured waste/rot Problem was established. Live model cost, per-day packet count, peak memory
and retained-store growth are COULD NOT LOOK without further measurement.

## Validation and landing

- Focused red-first fixture failed on two page reads; repaired ordinary/requested-page cases pass.
- Real fixed-commit packet digest before/after identical; source reads 39 → 34.
- `python3 src/RimMandrake/rimflow/selftest_fresh_read_beside.py`: 61 tests OK, no real provider call or live write.
- `boundary_check.py design/specs/2026-12-01-fresh-read-beside-run/boundary.md --tests src/RimMandrake/rimflow/selftest_fresh_read_beside.py`: 29/29 promises covered.
- Whole boundary and relevant callers/tests read. Test repositories, records and controls are disposable fixtures.
- Repair landed as `2220f7855a46cffb18bf6c1ab9dae6c95c1301e0`. The required fresh-reader command returned "No paths need a fresh read": both existing code files are flagged. No flag is cleared and no sealed reread is claimed.

## Finding and refusal record

```json
{"id": "packet-page-reads", "class": "problem", "reason": "wasteful", "page_entry": "fresh_reader.read_published -> read_fix -> build_packet", "why": "A fixed published two-file packet made 39 source reads, including five contributing page bodies read twice; shared committed bodies reduce reads to 34 with identical packet digest.", "fix": "2220f7855a46cffb18bf6c1ab9dae6c95c1301e0; selftest_fresh_read_beside.py::test_packet_reuses_its_page_reads RED then GREEN"}
```

Refusal family `code_review`: evidence `fresh_read_beside.py:312 page_inputs` and `:358 build_packet`;
observed five duplicate committed page reads in a launch/landing read packet; would_pass exact packet bytes and
associations with one read per contributing page; smallest_fix reuse the already-read committed page bodies within
this packet. No input refusal is needed for this accepted fixed-commit packet.
