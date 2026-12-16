# Whole waste read: scene.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 9.
Read whole: all 1,842 lines (102,840 bytes) at origin/main `9ec54b5795741b68deb582b539b31f718239b722`;
source commit `b4ffcfe6f669745d1073e9a946adef9ff97f908a`, SHA256
`875fc21541f41b9848acf9fbd16d10932c516bc5ffa6e3a0bb43e7551b740c6c`.
The four contiguous chunks covered 1-460, 461-920, 921-1380, 1381-1842 without truncation.

## Before the read

2026-12-16 01:14:45 PST: the stop hook printed no order, origin/main was fetched, and source bytes matched origin.
No post-rule whole or clean read existed; the latest clean record was OUTSIDE_REVIEWER.jsonl:381 (December 2).
Historical flag `infrastructure/state/code_review/flags/BENCH.jsonl:225` remains debt. The only running ticket
service was this job; the ordered worker owned walk_stage.py, and the same-job fresh readers owned earlier tests.
No other worker claimed scene.py. This audit writes no clean or unflag record.

## Measured local waste

Each `Session.state` called `_begin`, which read status, then immediately read status again with no intervening
write. The live smoke visit `src/RimMandrake/bridgetools/scene_smoke_run.py:28,35,41` requests state three times;
the extra call was paid on each request. The fixture replaying the existing recorded bridge replies counted two
`rimbridge/get_bridge_status` calls per state request while all returned fields already matched the expected values.
The new count test failed 2 != 1 before repair. `state` now uses the status just read by its own `_begin`.
It returns the same pause, tick, run, stamps and receipt tick fields with one status call. Both paused and running
fixture cases pass. A second request after a changed pause and tick observes the changed values; no cached
observation crosses requests.

```json
{"id":"state-status-twice","class":"problem","reason":"wasteful","page_entry":"every live visit using Session.state; bridgetools/scene_smoke_run.py:28,35,41","why":"the recorded-reply fake counted two status calls per state request; sharing the request's existing _begin observation reduces the count to one while preserving state fields and receipt ticks and keeping later requests fresh","fix":null}
```

Refusal family `code_review`: evidence `scene.py::Session._begin` and `Session.state`; observed two status calls;
would_pass identical state fields and one status call; smallest_fix use this request's existing `_begun` value.
The boundary and its two tests are in `design/specs/2026-12-16-scene-state-reading/boundary.md` and
`src/RimMandrake/Utils/selftest_scene_state_reads.py`. Publication SHA will be attached on the ticket.

## Other paths and unknowns

`_wait` already uses adaptive polling (0.02 s initially, rising to 0.3 s), ends on the hand's closed state and resets
its stall clock on tick/row progress. The three settle observations and the post-run status check decide named
readiness and ran-past-end faults; they are different observations, not repeated unchanged work. `_trace` polls a
writer that may still append; the world implementation owns incremental trace reading. No new archive index or
cross-reader cache is proposed. Git pathspecs are chunked against the measured Windows argument-line fault;
`scene_imports` reads each reachable source once using its seen set. `tools` and `raw_census` are manual queries,
so their source enumeration is not called recurring waste. Receipt history is append-only per run, and no measured
unnecessary daily growth was established. No proven dead public interface, divergent decider or retired format
was found. The old mark/identity flag remains for its separate examination.

No live game or bridge was driven. Bridge latency, daily request frequency, peak memory and daily storage growth
remain unmeasured; the improvement above is a counted call reduction, not a claimed time saving.

## Validation

The focused state test was RED first on 2 status calls, then GREEN (2 tests) after the one-line repair; its separate
next-request freshness case stays green. Existing `selftest_scene_library.py` passed 22/22 initial checks and 72/72
other promises. `boundary_check.py` reports 2/2 new promises covered. FakeWorld keeps the receipts in memory;
the focused test gives the fake an isolated temporary quiet-reading directory. The broad test's log is retained
in this job's run folder and its absolute path is listed in the job result.
