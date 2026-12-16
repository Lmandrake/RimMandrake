# Waste and rot: `src/RimMandrake/rimflow/work_bundle.py`

Queue position 3 of [queue.json](../queue.json), read whole: 2,622 source lines at origin/main
`bc74688636` (source commit `2d9ae6cee872ceb994567351bd4710334c6366b5`, SHA-256
`f2d3e415c55b036d1c2c201c9e72f35c5d060d1a5c973fcb8af0b98de8c143c4`).
Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`.

## Before the read

At 2026-12-16 00:55:46 PST, the stop hook printed no order, `git fetch origin main` completed, and the
source matched origin/main. Review-shard search found no clean read on or after the rule date; flags remain at
`infrastructure/state/code_review/flags/BENCH.jsonl:36` and
`infrastructure/state/code_review/flags/OUTSIDE_REVIEWER.jsonl:79`. The running units were this ticket,
`RIMMANDRAKE_KEEP_A_STANDING_LIST_OF_USEFUL_WORK_FOR_ALLOWANCE`, and
`RIMMANDRAKE_CALIBRATE_WALK_LOOK_JUDGE_PEBBLES_UNDER_SMOKE`; their scopes did not name this file.
The clone was clean before the read. No flag or clean-review record was written by this audit.

## Finding: repeated whole-ledger view preparation (local fix, published fe5c087abc6770bcf491b2088d3b24adb80a9cee)

Timer path: `maturation_dispatch.py:8410` calls `work_bundle.mod_members` while preparing a road-back holder.
The old `mod_members` called `ready_split([i], items, ...)` once per candidate; each call made `_item_view(items)`.
For normal ledger Item objects, `_item_view`'s `any(isinstance(x, dict) ...)` visits the entire ledger.
For dictionary inputs it also converts the full ledger on each call.

An offline synthetic fixture has 488 ledger entries and 85 candidates: 80 ordinary ready tickets, plus a
leased, refused, blocked, waiting and stale-old-block ticket. The old code made 85 ledger-view preparations;
the repaired code makes one. For object inputs, the type scan falls from 41,480 visits to 488. The exact
membership stays the 80 sorted ready tickets and the stale-old-block exception. Owed, done, excluded,
other-mod, leased, refused, fresh-blocked and waiting tickets stay out.

The fix collects candidates before one `ready_split` call and preserves the old-ticket restriction of the stale
callback. No cache, store, limit or shared-reader contract was added. The fixture covers both objects and dictionaries.
`python3 src/RimMandrake/rimflow/selftest_work_bundle_member_reads.py` was RED first with `85 != 1`,
then GREEN (2 tests). The membership test was GREEN on both versions.
`python3 src/RimMandrake/rimflow/selftest_work_bundle.py` also read `PASS (0 failed)`.

```json
{"id":"mod-members-ledger-view","class":"problem","reason":"wasteful","page_entry":"maturation_dispatch.py:8410 road_back_holder calls work_bundle.mod_members","why":"mod_members prepared the same 488-entry ledger view 85 times for 85 candidates, measured by wrapping _item_view on a mixed membership fixture; one ready_split preserves the sorted answer while reducing preparations to one","fix":"fe5c087abc6770bcf491b2088d3b24adb80a9cee; selftest_work_bundle_member_reads.py RED then GREEN"}
```

Refusal record, family `code_review`: evidence `work_bundle.py:2136` and
`selftest_work_bundle_member_reads.py::MemberReads.test_mod_members_prepare_one_ledger_view`;
observed: 85 preparations for 85 candidates, with the correct membership already returned;
would_pass: identical membership and one preparation;
smallest_fix: collect candidates, then call the existing `ready_split` once.
The repair landed as `fe5c087abc6770bcf491b2088d3b24adb80a9cee`; the independent reader strengthened two test gaps in `c3119e871a0b650b37f170aecdd4cc9cbc46ab7b` and sealed the result. The source flags remain debt.

## Other categories and limits of the read

At 2026-12-16, the local bundle folder held 441 records, 621,808 bytes: 340 ended, 92 failed launches,
5 replaced, 2 live and 2 gated. `list_dispatch.gather` reads that store once at its bundle block
(`list_dispatch.py:4812`); the same mapping supplies overlay and live membership.
Historical counts are required by the bundle page, so retained history alone is no waste finding.
Daily growth and live wall-time cost were not measured; unknown is not zero.

The legacy `reader_step` remains reachable from `left_open_continue.py:1682` and a compatibility test;
its no-op is not reported as dead merely because its old task is gone. No demonstrated differing answers between
two deciders or documented retired requirement was found in this whole read.
The remote-placeholder collision on the polish list carries a concrete risk. The obsolete `reader_step` hardening
note was removed because the step now returns None. The `sort_closed` observation concerns presentation, and the
read-compatible shape is exercised by `selftest_work_bundle.py:439`.
