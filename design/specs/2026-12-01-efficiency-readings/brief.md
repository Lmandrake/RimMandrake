# Efficiency Readings: Brief and Acceptance Check

Work item: `RIMMANDRAKE_BUILD_EFFICIENCY_READINGS_ONE_COMMAND_BASELINE_TONIGHT`
Workstream: `Readings` in `design/specs/2026-12-01-slender-pipeline/plan.md`
Findings and fused table: `design/specs/2026-12-01-slender-pipeline/report.md`
Boundary page: `design/specs/2026-12-01-efficiency-readings/boundary.md`

## Goal

Provide one read-only command, `src/RimMandrake/Utils/efficiency_readings.py`, that computes all seven readings of
`plan.md` section "How we know it worked" directly from the repository and runtime records, prints one table with each
row tagged `MEASURED` (with its sample count) or `could not look` (with the cause, never `0`), supports `--days`,
`--since`, and `--json`, and produces tonight's committed baseline at
`design/specs/2026-12-01-slender-pipeline/baseline_2026-12-01.md`.

## Owned Files

- `src/RimMandrake/Utils/efficiency_readings.py`
- `src/RimMandrake/Utils/selftest_efficiency_readings.py`
- `design/specs/2026-12-01-efficiency-readings/brief.md`
- `design/specs/2026-12-01-efficiency-readings/boundary.md`
- `design/specs/2026-12-01-slender-pipeline/baseline_2026-12-01.md`
- Per-row registry files under `src/RimMandrake/Utils/boundary_pages.d/` and `src/RimMandrake/Utils/pipeline_tests.d/`
  created via `shared_lists.py`

No file owned by another workstream in `plan.md` or listed in `infrastructure/agents/gemini_worker/hands_off.txt`
(outside `efficiency_readings.py`) is edited. `CLAUDE.md` is not edited; owed rule text is written on `boundary.md`.

## Acceptance Check

1. `python3 src/RimMandrake/Utils/selftest_efficiency_readings.py` fails red before `efficiency_readings.py` exists and
   passes green after it is implemented, covering every promise in `boundary.md`.
2. `python3 src/RimMandrake/Utils/boundary_check.py design/specs/2026-12-01-efficiency-readings/boundary.md --tests src/RimMandrake/Utils/selftest_efficiency_readings.py`
   exits 0 (`promises covered N of N`).
3. `python3 src/RimMandrake/Utils/efficiency_readings.py --days 7` prints one Markdown table containing all seven
   readings from `plan.md`, each marked `MEASURED` with `n=` or `could not look` with its reason, and never prints `0`
   when a source is missing or unreadable.
4. `python3 src/RimMandrake/Utils/efficiency_readings.py --since <date> --json <path>` filters to the requested window
   and writes matching structured values to `<path>`.
5. Tonight's 7-day baseline is committed at `design/specs/2026-12-01-slender-pipeline/baseline_2026-12-01.md`, including
   the one table, the failure-ticket rule, and 20 sample tickets from each side so a reader can judge the rule.
6. The tool is strictly read-only: running it modifies no ledger, git ref, stage record, or runtime file (except the
   explicit `--json` output file when requested) and starts no agent or game.
