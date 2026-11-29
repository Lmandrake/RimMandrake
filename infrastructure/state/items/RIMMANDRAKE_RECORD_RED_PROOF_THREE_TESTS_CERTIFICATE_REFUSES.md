# RIMMANDRAKE_RECORD_RED_PROOF_THREE_TESTS_CERTIFICATE_REFUSES

## spec

The offline certificate of FlowWorks 0.1.0 refuses seven rows by the clause `red_seen` (read 5:15 PM PST 2026-11-28
with `python3 src/RimMandrake/rimflow/maturation.py certificate FlowWorks --json`). The seven rows name three deciding
tests that a run edited after their last recorded red proof:

- `PY_FLOWWORKS_PIT_DRAW_CENSUS` (`src/RimMandrake/FlowWorks/selftest_flowworks_pit_draw_census.py`);
- `PY_HOSE_FITTINGS` (`src/RimMandrake/FlowWorks/selftest_hose_fittings.py`);
- `PY_FLOWWORKS_NORTHSTAR` (`src/RimMandrake/FlowWorks/northstar/selftest_flowworks_northstar.py`).

Record the red proof of each test with `maturation.py red-seen FlowWorks <TEST> --patch <fault.patch>` on a planted
fault. A test that stays green on two faults of different kinds has a gap: repair the test, then record the proof.
Change no FlowWorks mod code in a commit, because a changed mod file sends the certificate back again.

The full brief: `D:\ClaudeWork\rimmandrake\conductor\briefs\flowworks_red_seen_three_tests_20261128.md`.

## verify

`python3 src/RimMandrake/rimflow/maturation.py certificate FlowWorks --json` prints no row refused by `red_seen` for the
three tests. On 2026-11-28 at 5:15 PM PST the command printed seven such rows.

## criteria

- Each of the three tests has a recorded red proof on a planted fault.
- No FlowWorks mod code, def or picture changed in a commit of the run.

## refs

file: src/RimMandrake/FlowWorks/selftest_flowworks_pit_draw_census.py
file: src/RimMandrake/FlowWorks/selftest_hose_fittings.py
file: src/RimMandrake/FlowWorks/northstar/selftest_flowworks_northstar.py
file: design/concepts/FlowWorks/version/test_table.json
