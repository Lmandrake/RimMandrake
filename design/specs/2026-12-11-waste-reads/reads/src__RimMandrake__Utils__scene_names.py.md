# Whole waste read: scene_names.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 15.
Read whole: all 1,282 lines (74,221 bytes), at origin/main `0174a3014c86478ac1f9fada8f25f21634d33105`;
source commit `cc8e3ce013c8dad39636ccc53d895454bde7b000`, SHA256
`408a03ebc0555eb28bee6406cef519c50170da1cb6dab448e4c9a007bf473f84` before repair.
Four contiguous chunks covered 1-330, 331-660, 661-990 and 991-1282 without truncation.

## Before the read

2026-12-16 01:24:03 PST: hook silent, origin/main fetched, source bytes equal origin/main.
No newer whole or clean read existed; the old clean record was BENCH.jsonl:5415 (November 27).
Historical flag `infrastructure/state/code_review/flags/BENCH.jsonl:263` remains debt. Only this ticket service
and the read-refresh timer were running; the ordered worker owned handoff_record.py and earlier tests had their
same-job fresh readers. No other worker claimed scene_names.py. No clean or unflag record was written.

## Measured local waste and repair

Every live visit uses staging, acts or shots. Each operation called `_begin`, which read current bridge status,
then immediately `_paused`, which read status again without any intervening game write. Source search found
exactly those three `_paused` call sites. The existing `_begun` field already holds this request's observation.
The local repair uses that observation in `_paused`; no new cache or session state is introduced.

The fake game replays the existing recorded bridge replies. The new test was RED first: staging read status
2 times rather than 1 while its staged terrain already matched the expected value. After repair all three
operations pass: stage takes 1 status call, act and shot take 2 each. Act and shot retain their separate status
read after their game write. Returned terrain, accepted fire act and fresh screenshot path remain correct.
A second staging request after the fake game becomes unpaused still refuses GAME_RUNNING before sending any
terrain write. This proves the observation is shared within a request, never across requests.

```json
{"id":"paused-status-twice","class":"problem","reason":"wasteful","page_entry":"live scene visits through scene_names.stage, _send and shot","why":"each operation immediately repeated the status its own _begin had just read; sharing that observation reduces stage2to1 and act/shot3to2 status calls while preserving results, post-write reads and refusal of an unpaused next request","fix":null}
```

Refusal family `code_review`: evidence `scene_names._paused` and its three callers; observed repeated status
before any write; would_pass identical operation results with one pause observation and unchanged post-write reads;
smallest_fix use the existing `_begun` value. The boundary and two focused tests are in
`design/specs/2026-12-16-scene-paused-reading/boundary.md` and `selftest_scene_paused_reads.py`.
Publication SHA is recorded by the job on the ticket.

## Other paths and unknowns

`_ask` already reuses the game-def source for a scene operation; repeating the def lookup does not reread source
per pawn. Thing staging batches each read-back block at its documented 50-row representation bound. Pawn staging
uses one spawn and read-back per pawn, with fixed-cast work only for humanlike casts; no equal batch alternative
with the same cast contract was established. Taking existing pawns batches their def and position reads.
`read_many` batches value reads on one tick; act batches retain ids when retrying a lost reply. Cleanup reads
before and after writes decide different observations. Screenshot waits poll actual file completion and image
loading, and the raw screen file is removed after cropping. No measured unbounded store or proven conflicting
decider, dead interface or retired requirement was found. Unbuilt verbs remain explicitly accepted as NOT_BUILT,
so their presence alone is not dead code. Live latency, daily call counts, peak memory and storage growth remain
unmeasured. No real bridge, game, screenshot or display was driven by this audit.

## Validation

Focused state-independent operation test RED first on 2 status calls, then GREEN (2 tests, all three operations
and the next-request refusal). Boundary check: 2/2 promises covered. Existing scene conversion suite passed on
the repair; the job result names its retained output log. The existing scene library suite is also checked for
this change. FakeWorld keeps receipts and pictures in memory, with a separate temporary quiet journal per test.
This historical whole read clears no flag and makes no clean-code claim.
