# Whole waste read: stop_hold.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 58.
Read all 719 lines (29,859 bytes) at origin/main `ab51e2d292fdb4cf22b234f9572964bc71c84e84` on 2026-12-16 between
07:20 and 07:40 PST, by detached waste worker w8 on the Work Desktop (macOS). Source SHA256 before the repair:
`e023606c7d0f0088ebb2793900cc2b2d2d3ce4349feef1de08f43f4153019f9b`; after: `3ba2d9ef2293dee309a75cbd2662fd8f63b5c5d36cb7a3ec944297b82cfe67a4`.

## Before the read

The file exists. No reads/ report covered it. The newest clean record is
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:3596`, 2026-12-07. The later flag at
`infrastructure/state/code_review/flags/BENCH.jsonl:1050` (2026-12-14, on the pre-repair sha) remains debt; this
historical waste read neither clears the flag nor declares the component CLEAN.

## Recurring callers

- **Every Stop of every job with a unit.** `.claude/hooks/filing_refusal_before_stop.py` (Claude), `.codex/hooks.json`
  and `.agents/hooks.json` run `evaluate_stop` each time a job's model tries to end, up to 4 times per unit. This is a
  launch-path loop over the ledger store: the significant path.
- **Each job launch.** `start_canary` from `detached_helper.py` (queue timer chain `rm-clone-return.timer` ->
  `detached_helper.py`), `run_codex_job.py`, `run_gemini_job.py`, `gemini_lane.py`; `control.py` route probe.

## Measured findings

- **Whole-ledger parse on every Stop, wasteful, fixed.** `evaluate_stop` called `model.read()` (all of
  `events.jsonl` and every shard: 69,852,981 bytes in 6 files on this clone) to answer `order_signals.unordered_sets`,
  a question about the run's own filings. Of 5,326 distinct `role_unit` values in the ledger, 811 ever filed under a
  `--caused-by` parent; a unit absent from every file can have no set. Measured with a probe on an absent unit,
  `/usr/bin/time -l`: before, 0.45 s user CPU, 243.5 MB peak RSS, `model.read` called once; after, 0.04 s user CPU,
  84.0 MB peak RSS, `model.read` called 0 times. A raw byte scan of all 6 files for the unit's JSON string took
  0.024 s. The repair `_unit_in_ledger` scans the files and parses only when the unit is present, a unit JSON
  escapes, or a file cannot be read; the answer is unchanged. Test
  `t_a_unit_absent_from_the_ledger_skips_the_ledger_parse` failed 3 of 6 checks on the old code (`got: [1]` parse for
  each harness), and passes on the repair; a unit present in the ledger still parses once and gives the same answer.
  Page promise added: `a-unit-absent-from-the-ledger-skips-the-ledger-parse` in
  `design/specs/2026-12-07-stop-hold-three-harnesses/boundary.md`. No cache, index or new store was added.
  Not repaired: a unit that did file still pays the whole parse; a per-unit index is a shared-store change, listed.

## Other categories

- **Dead code, listed (polish).** `codex_trust_args` has no production caller (search of `src` and `.claude`: only
  `selftest_stop_hold.py`); the page names it for "callers and slice 14's Codex launch adapter", so it is a page
  promise, not unreached; deleting it changes the page and is not this read's to make. `stop_hold_commands` is called
  only by the selftest: a test helper, polish.
- **Duplicate decider, none found.** `adapt_answer` and `expected_hold_decision` both state the agy/other hold word;
  the second could call the first, but they cannot disagree today: polish.
- **Unbounded growth, none.** The route-down book is keyed by `host:harness` (bounded); the per-unit block counter is
  one small file per unit in a temp dir.
- **Stale requirement, none.** The `filing_refusal_before_stop.py` marker matches the live Claude adapter.

## Tests

Before: `python3 src/RimMandrake/rimflow/selftest_stop_hold.py` ALL PASS (135 PASS lines). After: ALL PASS (147).
`python3 .claude/hooks/selftest_filing_refusal_before_stop.py` ALL PASS (15 cases) after;
`selftest_order_signals.py` 6 of 6 after; `run_selftests.py --only selftest_stop_hold.py selftest_route_down.py`
GREEN 2/2.

## NOT READ

`filing_gate.read_refusals` and `order_signals.unordered_sets` (other files' reads). Real Stop counts per day:
COULD NOT LOOK (no systemd or job logs on this Mac). Archmagi and SteveDesktop timings: not measured; the ledger
size there is the same order, the CPU is not. The canary path (`start_canary`) was read but not timed: it runs once
per launch and its subprocess is the hook measured above.
