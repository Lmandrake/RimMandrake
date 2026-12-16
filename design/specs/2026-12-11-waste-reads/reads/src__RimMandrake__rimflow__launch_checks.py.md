# Whole waste read: launch_checks.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 160.
Read all 113 lines (6,139 bytes) at origin/main `ec83ec258baf765b8f0a2f3fb7a2fec0b7f102c5` on
2026-12-16, on the Work Desktop (macOS), by detached waste worker w1. Source SHA256:
`536afab16b2c180d53e8591bda821fd0061fb551479cdf731f5b015df569591a`.

## Before the read

No report in `reads/` covered this file. The newest clean records for it are dated 2026-12-05/06
(`infrastructure/agents/outside_reviewer_log.md:2158`, CLEAN 10 of 10), before the 2026-12-11 rule date,
so this read was still owed. The source's newest commit was `89936de0da` (2026-12-03).

## Recurring callers

- **Launch path.** `detached_helper.py::_launch_locked` (line 2823) calls `launch_check_refusal` (line 2536),
  which calls `parse` then `run` once per detached launch, unless `--skip-launch-checks` is given. Every timer
  or dispatcher that launches a detached unit (`lane_sweep.py`, `left_open_continue.py`, `stop_resume.py`,
  the maturation dispatcher) reaches it. This makes it a significant path.
- **Filers.** `block_for` is called by `maturation_autonomy.py:3517,3521` ("designer_open", "advance") and
  `ops_watch.py:1900` ("fix_red"). The "coverage_judge" and "certify" kinds are reached by hand-filed items
  through `roles/conductor_cards/brief.md:38`. `CANNOT_RUN` is cited by `coverage_judge.py:1816`.

## Findings, each with its measurement

- **Wasteful work: none significant.** One launch makes one pass over the item text (`parse`) and one
  subprocess per declared check (`run`); measured with a counting fake runner: 2 runner calls for 2 checks,
  no repeat. Measured cost of this module's own work: `parse` 0.03 ms on a 2,262-byte item (1,000 runs),
  `run` overhead 0.005 ms per run with a fake runner, import 7.4 ms cumulative (`python3 -X importtime`,
  almost all `subprocess`). A real run of `true`/`false` took 65 ms, which is the commands' own cost. The
  per-line `re.match` uses Python's pattern cache; precompiling would save under 0.03 ms per launch: polish.
- **Growth with no bound: none.** The module writes no file and keeps no state.
- **Dead code: none.** Searched `block_for(` and each kind name across `src`, `infrastructure/agents`,
  `design/specs` and role texts: every one of the five kinds has a caller or a documented filer route.
  `TAIL_LINES`, `KINDS`, `HEAD` and `CANNOT_RUN` are each read. The `unknown` kind from `parse` is read by `run`
  as "did not run".
- **Two deciders of one fact: none found.** `detached_helper.launch_check_refusal` formats `run`'s result; it
  does not decide again. `_refusal` is the one place that words a refusal.
- **A requirement that is gone: none found.** The GATE_FIRST guard (`design/specs/2026-11-15-cheap-guards-at-every-door.md`
  §3.2) and the gate previews (`design/specs/2026-11-19-judge-gates-and-designer-close/boundary.md`) are live;
  the ledger holds 11 `must-pass: ... maturation.py gate` and 14 `must-fail: ... run_selftests.py` blocks.

No code changed; no fresh read is owed.

## Tests

`python3 src/RimMandrake/rimflow/selftest_launch_checks.py`: PASS, 0 failures.
`python3 src/RimMandrake/rimflow/selftest_judge_gates_designer_close.py`: PASS, 0 failures.

## NOT READ

The commands that launch checks run (`maturation.py gate`, `run_selftests.py --only`, the three gate previews):
their cost is paid on each launch, but they belong to their own files' reads. Live launch counts per day: NOT
READ (no systemd on this Mac: COULD NOT LOOK), so no daily total is claimed. The 120 s timeout's danger line was
read but not re-measured.
