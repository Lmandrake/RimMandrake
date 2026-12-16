# Whole waste read: route_journal.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 48.
Read all 863 lines (35,024 bytes) at origin/main `d4bbf5d0b3788927f0fe252e9afce0746d37bbdf` on 2026-12-16,
on the Work Desktop (macOS), by detached waste worker w11. Source SHA256 read:
`b0efbdbeaaf4c6399a1fe3c653142a2c084b6339889b82852974df23c92dca5b`; after the fix:
`d26b33c6ea31904e4be28b29c410067c9a952d47e963364f320087fd86358dc5`.

## Before the read

The newest clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:3693` (2026-12-08). The only
later record is a BENCH flag of 2026-12-10 ("Preserve successful outcome aliases when a review was frozen"); a flag
alone does not settle the read, so the read was owed. No reads/ report existed for this file.

## Recurring callers

The queue's timer chain is `rm-clone-return.timer` → `rm-clone-return.service` → `detached_helper.py` →
this module. Every launch and finish of a detached run (`detached_helper._journal_detached_start`/`_end`), every
Codex/Gemini lane start and end (`codex_lane.py` lines 1337, 1371, 1595, 3046), every whole-job start and end
(`whole_jobs.py` lines 992, 692) and every frozen-review end (`waiting_starts.py:494`) writes one journal line.
The `card` command has no caller in any timer, service or script (grep for `route_journal.py card` and
`RJ.build_card`: zero hits outside the module); it is run by hand.

## Measured findings

- **sys.path grows by one entry on every start, wasteful, fixed.** `_infer_effort` ran `sys.path.insert(0, HERE)`
  with no membership check, unlike the other three import sites in the file. It runs on every `record_start` and on
  every end with no start line. Measured: 100 calls added 100 `sys.path` entries; each later import of a module that
  is not yet loaded walks the longer path. A long-lived launcher (the codex lane tick, `list_dispatch`) pays this per
  start for the life of the process. The fix guards the insert, as the other sites do.
  `t_repeated_starts_do_not_grow_sys_path` failed on the old code (`10 starts grew sys.path by 10 entries`) and
  passed on the fix.
- **Every start and every end reads and rewrites the whole journal, unbounded-growth, listed.** `record_start` reads
  every line to check that the unit is not already present, then rewrites the file with an fsync; `record_end` does the
  same to complete one line in place. Nothing trims the journal. Measured here on synthetic journals of 423-byte lines
  (the size of one real start line): 1,000 lines (0.42 MB) cost 4.0 ms per start and 5.3 ms per end; 10,000 lines
  (4.2 MB) cost 46.9 ms per start and 34.2 ms per end, linear in size. The live journal is
  `/mnt/d/ClaudeWork/rimmandrake/dispatcher/route_journal.jsonl` on Archmagi; its size now and its daily additions:
  COULD NOT LOOK (no `/mnt/d` on this Mac, and the Lodestar host record for Archmagi does not exist yet). Not fixed:
  an append-only end record would change what the card and `router_day.py` read, and the read rules forbid inventing
  an age limit. A fix needs the live size first; at today's per-write cost of a few milliseconds per thousand lines
  it is not yet a measured harm.

## Other categories

- Dead code: `OUTCOMES` (line 41) and the card cell key `in_progress` (a duplicate of `waiting` minus left-open and
  unknown) have no reader outside the module or its tests (grep across `src`, zero hits). `parse_iso_reading` is used only
  through `parse_iso`. These are small, carry no runtime cost and the boundary page does not name them; polish, not
  removed.
- Two deciders: none found. `TestWroteLiveJournal` is also defined in `handoff_record.py`, but each guards its own
  store; no shared decision.
- Retired requirement: none found.

## Tests

Before and after the fix: `python3 src/RimMandrake/rimflow/selftest_route_journal.py` (7 of 7 before; 7 promises and
1 regression check after), `python3 src/RimMandrake/rimflow/selftest_accept_route_journal.py` (7 of 7 both times),
`python3 src/RimMandrake/rimflow/selftest_waiting_starts.py` (`PASS: 28` after), `boundary_check.py` on
`design/specs/2026-12-07-one-decider/route_journal_boundary.md` (7 of 7 promises covered).

## NOT READ

The live journal's size, line count and growth per day (COULD NOT LOOK, see above). Callers were read only at their
call sites, not whole. No live launch was made.
