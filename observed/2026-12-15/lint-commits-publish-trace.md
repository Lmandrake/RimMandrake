# How the lint-breaking commits reached main

Ticket: `RIMMANDRAKE_TRACE_HOW_THE_LINT_BREAKING_COMMITS_REACHED_MAIN`.
Read on 2026-12-15 against `origin/main` at `49e0dfe1897078dccf2b5f80ad6278f4369acfcf`.
The ticket refers to the unresolved trace at 06:24 PST on 2026-12-11; it was filed at 15:50:56 UTC.
The report is a historical trace. No production code changed for this ticket.

## Finding

The sampled commits passed the ordinary publish door with their lint checks explicitly deferred. Selection did
not mean execution. The budget fitter could leave a selected lint for the tip check and still publish. A lint
already red on main was also excluded from the door. The tip check then read the red after publication and held
the last-verified pointer, leaving the dispatcher behind main. There is no evidence of a bypass for these commits.

The night-before patch `00f6e21b350d0d9ab45f510f37d9fba172ea7c79` made pipeline rows participate in `door_first`.
That corrected an ordering defect, but `door_first` was a sorting preference, not an exemption from the budget.
`test_budget.fit` still put a first-ordered check in `left` when its estimated duration did not fit. Only an
edited check's own file was exempted by `_budgeted_checks`; editing production code did not edit its lint.

The older early-form route required `wide and clone`. Under the budget route `wide` was false, so that route
could not rescue these lints. Some lint rows also lacked the `form: true` flag that route required.
The `NoTreeInBudget` handler expressly deferred checks and let the publish land. The historical code explains the deferral route; a deferred check does not alone prove a newly broken check.

## Which changes broke which checks

| Commit | Fault and attribution | Subsequent repair |
|---|---|---|
| `13141f5501f5f10aafc59d3793972943d3f576a9` | `maturation.remote_idle` introduced the unmarked `[:200]` display cut. `git blame -L 8354,8359 47f286a216^ -- src/RimMandrake/rimflow/maturation.py` attributes the exact line to this commit. | `47f286a216cdec2659166022b78438453e09e01b` added the cut declaration. |
| `23dd9d8e4548810b4ee2b71f20cec9bbf9de0b11` | `maturation_dispatch.decide_blind` changed the counter expression to exclude stopped launches; `failure_counter_list.json` still keyed the old expression. The introducing diff and repair diff show both spellings. | `47f286a216` re-keyed the counter entry and stated its reason. |
| `b163cfdc1f973acca35644cfea6092d89c9dd6ef` | The mod-live-count boundary page added `load_room_counts_each_machine_separately` and `load_lines_state_load_per_cpu_first`; its registered test module did not expose and run both corresponding tests. | `47f286a216` added the two wrappers in `selftest_mod_live_count.py` and corrected the page's test references. |
| `0eeb7e0fd89c47cd96f22d949fa7e744fa778543` | The assertion build moved `maturation.read_exit` to `_read_exit` without re-keying two allowed fallback sites, and added the unreadable-time fallback in `build_match.with_asserted`. | `6dd47b28f098b13c7be8b9aaf0ab3af6fd4e0202` re-keyed two entries and classified the third. |
| `de7effe8f154e7e2d56e64e9bef651b4f2153d3e` | The runner-overlay repair added two git timeouts whose danger comments were above the call rather than on the timeout lines, plus two unclassified fallback sites in `judge_certificate._head_view`. | `c72c1d67346bc4cc3dd32ca00829669a5e9ea9e2` marked both timeout lines; `15f149eed770f04ae232a63613da3d17dfb0259e` classified both fallback sites. |

The bare-cut fault predates the judge-loop and run-cap fixes. Their landings carried that existing red; they did
not introduce the cut. `36e09b0e89` and `8b089b1f5c` also demonstrate deferral during the incident, rather than
being attributed here as the source of the three original lint faults.

## What the door actually recorded

Source: `/mnt/d/ClaudeWork/logs/rimmandrake/publish_door.jsonl`, read locally. Line numbers below identify the
retained records. Times are each door's recorded UTC start, not an estimate of its completion. The selected
column counts `pipeline_selected`; attempts counts all entries in `checks`, including tree checks.

| Log line | Start UTC | PUBLISHED commit | Pipeline selected | Check attempts | Relevant deferred checks |
|---|---|---|---:|---:|---|
| 2317 | 2026-12-10 20:19:16 | `13141f5501f` | 358 | 2 | `selftest_no_bare_cuts.py` |
| 2584 | 2026-12-11 03:33:04 | `23dd9d8e45` | 280 | 33 | `failure_counter_lint.py`, `selftest_failure_counter_lint.py`, `selftest_no_bare_cuts.py`, `boundary_check.py` |
| 2591 | 2026-12-11 03:50:26 | `b163cfdc1f` | 303 | 39 | The same four checks |
| 2595 | 2026-12-11 03:57:24 | `8b089b1f5c` | 62 | 1 | The same four checks; `tree_wait_s` was 131.73 |
| 2603 | 2026-12-11 04:12:35 | `36e09b0e89` | 159 | 15 | The same four checks |
| 2713 | 2026-12-11 08:57:33 | `0eeb7e0fd8` | 394 | 37 | `could_not_look_lint.py`; separately, `boundary_check.py` ran with `rc: null`, not a green result |
| 2727 | 2026-12-11 10:44:59 | `de7effe8f154` | 246 | 12 | `time_budget_lint.py`, `could_not_look_lint.py` |

Each listed relevant deferred lint has no completed lint run in that publish's `checks`. The assertion publish's
boundary attempt is recorded separately above so a null return code is not mistaken for a pass.

The local tip record `/home/mandrake/rm/tip-check/record.jsonl` corroborates the downstream reds:

- Line 1185, 2026-12-11 03:45:41 UTC, tip `fb83dd5d3847b29e01b310ba64556d88e43df688`: bare-cut and failure-counter checks returned 1.
- Line 1188, 2026-12-11 04:18:45 UTC, tip `e6829cef99d6a3093e5b017caca8f5928ba00802`: bare-cut, failure-counter and boundary checks returned 1.
- Line 1231, 2026-12-11 10:53:01 UTC, tip `7579c612b884a702ddc5cb2543c4b74f79cd2454`: time-budget and could-not-look lints returned 1.

The repair commit messages and the ledger of `RIMMANDRAKE_FIX_THREE_FORM_REDS_HOLD_MARKER_FIXES_NOT_LIVE`
record the pointer stall and its recovery after `47f286a216`. The current pointer was not used as proof of its
historical value. The week-wide 54-break census is already recorded in
`design/specs/2026-12-11-tests-earn-their-place/boundary.md`; this job did not repeat that census or classify its
six landings without matching door records.

## Current main already contains the repair

`dc9787f4b75c3ce5dfffd004ff3152ae97647e9e` landed at 07:35 PST on 2026-12-11, after the time in the ticket.
The repair added `style_gate` before selection, waits and the budget, judging changed files without a wall deadline.
A lint whose own code or list changes owes its whole-tree row; that row runs despite a spent budget or a red on
main. The could-not-look lint later became reporting-only in `d30dbf7143`, an explicit scope decision rather
than a claim that all six historical lints now block publishes.

Door log line 2751 records `PUBLISHED dc9787f4b75c3ce5dfffd004ff3152ae97647e9e`, with
`style_door.py` returning 0 in 2.46 seconds. The record proves that the new gate ran in an actual publish.
The current checks below exercise refusals in disposable fixtures; no deliberately faulty commit was published.

Reproduction, from the ticket's clone:

```sh
python3 /home/mandrake/rm/runs/conductor_jobs/ff3268b111fc45bd917a6d1dcd3cefd0/verify_trace.py
```

The job artifact reuses the existing `t_style_lints_first_at_the_door` test against the `door_checks` function
extracted from the repair's parent `b331f086cc07a2ac2e84eb83d70a60fb6db2d540`. Dependencies and the fixture
are current: this is a focused function regression replay, not a full historical publish. The historical test prints a FAIL
because selection runs before the style gate. The artifact then runs the current gate-order, changed-file and
never-deferred tests. These reject planted bare cuts, unmarked budgets, unbounded calls, counters and an
untested promise; accept marked valid code and unchanged-file faults; and run an owed lint past a spent budget.

Observed output, stored in the job's `acceptance.log`:

```text
HISTORICAL: b331f086cc07a2ac2e84eb83d70a60fb6db2d540
HISTORICAL RESULT: RED (other door work ran before the style gate)
CURRENT: 49e0dfe1897078dccf2b5f80ad6278f4369acfcf
RESULT: PASS
```

`git merge-base --is-ancestor dc9787f4b75c3ce5dfffd004ff3152ae97647e9e origin/main` exits 0.
No live game, bridge, user decision, new guard or production-code repair is needed. This ticket closes with
this trace and the existing repair's current regression evidence.
