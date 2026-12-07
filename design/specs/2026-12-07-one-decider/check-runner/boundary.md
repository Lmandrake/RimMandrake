# BOUNDARY: acceptance-check runner and evidence classification (`decider_check_runner.py`), Design Version 0.1.0

Code: `src/RimMandrake/rimflow/decider_check_runner.py`.
Spec: `design/specs/2026-12-07-one-decider/design.md` sections 4.1, 4.2 and 15 (slice 5).
Item: `RIMMANDRAKE_BUILD_DECIDER_CHECK_RUNNER_EVIDENCE_CLASSES`.
Tests: `src/RimMandrake/rimflow/selftest_decider_check_runner.py`.

Offline simulation: yes — `run_check` and `classify_contract` accept an injectable command runner and run fully offline
against temp-dir scripts and synthetic contracts, with no live game, no network and no mutation of any live lane.

## ACCEPTS (the only inputs this is built for)

- **a-check-spec.** A dict or attribute object naming `command` (argv list or shell string), optional `cwd`,
  `env`, `timeout_s`, `pass_codes` (default `(0,)`), `fail_codes` (default `(1,)`), `could_not_look_codes` (default `()`),
  `could_not_look_patterns`, `expected_failure_pattern`, `expected_pass_pattern`, `required_fixtures`, `required_paths`,
  `required_env`, `required_binaries`, `repair_path`, `check_revision` and `source_revision`.
- **an-acceptance-contract.** A versioned dict or attribute object carrying `contract_version`, `contract_revision`,
  `source_revision`, `outcomes` (non-empty list of outcome specs), `authorized_effects` (explicitly declared), optional
  `reference_revision`, `uncovered_consequences`, `required_reader`, `required_human_acceptance`, `is_first_read` and
  `acceptance_owner`.
- **a-post-work-check-set.** The pinned `AcceptanceContract`, post-work `CheckRunResult` readings (or specs to run),
  optional `check_changes` records (`removed`, `weakened`, `new_command`, `check_revision`, `check_change_validated`,
  `validator_evidence`), and optional `acceptance_records` (independent reader / human acceptance status).

## DOES NOT SURVIVE (not handled)

- **a-test-that-lies-about-intent.** Classification reads the structured acceptance contract and machine output
  deterministically. It cannot prove that a green test captures unstated user intent (design.md section 4.1).
- **an-arbitrary-custom-exit-code-without-contract.** A check tool that uses non-standard exit codes for assertion
  failure or `COULD_NOT_LOOK` must declare them in `fail_codes` or `could_not_look_codes`; otherwise exit codes outside
  `(0, 1)` are classed as invocation failures.
- **live-lane-dispatch-or-claims.** Slice 5 executes and classifies checks only; it opens no claims, starts no agents
  and changes no live lane.

## PROMISES (each one is owed a test of the same name)

- **distinguish-four-run-outcomes.** Running checks distinguishes `expected_assertion_failure`, `green`,
  `invocation_failure` (missing script, bad flags, syntax error, import error, missing binary, non-executable, vacuous
  command, signal exit) and `env_unavailable` (missing declared fixture/path/env/binary/cwd, runtime `COULD NOT LOOK`,
  runtime missing fixture, subprocess timeout).
- **missing-fixture-cannot-establish-level-1.** Neither a declared missing fixture nor an undeclared runtime missing
  fixture (`FileNotFoundError` / `No such file or directory` / `missing fixture`) can establish verification level 1;
  both classify as `env_unavailable` (`COULD_NOT_LOOK`), set `establishes_level_1` to false, and route to
  `repair_or_refresh`.
- **invocation-and-unexpected-failure-cannot-establish-level-1.** An invocation failure (missing script, syntax error,
  import error, usage error, exit 127) and a semantic failure whose output does not match the pinned
  `expected_failure_pattern` cannot establish verification level 1.
- **could-not-look-uses-repair-path-never-auto-level-5.** An unavailable check produces `COULD_NOT_LOOK` with
  `verification_level=None`, surfaces the named `repair_path` for recovery, and never becomes a semantic failure or
  automatic level 5.
- **missing-contract-triggers-first-read-not-recursion.** A missing or incomplete acceptance contract returns
  `NEEDS_FIRST_READ` (`action="offer_first_read"`, listing missing fields) rather than level 5; a first-read contract
  (`is_first_read=True`) with unresolved fields never requests another first read and routes unresolved intent to its
  acceptance owner.
- **level-1-pre-work-green-checks-full-outcome.** When a level-1 pre-work check runs green, full coverage with no
  uncovered consequences and no pending acceptance returns `ALREADY_HOLDS` (`action="hand_to_closure"`); partial
  coverage, another failing outcome, an uncovered consequence, or pending acceptance returns `RECLASSIFY_OR_REPAIR`
  (`action="reclassify_or_repair"`).
- **all-five-verification-levels-require-machine-reading.** Each verification level 1 through 5 requires its section 4.2
  machine reading (expected pre-work assertion failure for 1; clean run for 2; exact current calibration and
  independence for 3; independent reader with explicit rubric and inspectable artifact for 4; explicit acceptance owner
  or missing-evidence reason for 5) and refuses missing or mismatched evidence.
- **multi-outcome-and-uncovered-consequence-floor.** Across multiple required outcomes and uncovered significant
  consequences, the established level is the weakest (maximum) level; a level-1 check on one outcome never cancels a
  weaker level, an uncovered consequence, or a `COULD_NOT_LOOK` on another outcome.
- **revision-mismatch-prevents-classification.** A check reading whose `source_revision` or `check_revision` does not
  match the contract's pinned revision is rejected (`REVISION_MISMATCH`) and establishes neither a verification level
  nor post-work success.
- **post-work-check-removal-or-weakening-cannot-establish-success.** Removing a required check, replacing it with a
  weakened or vacuous check, or changing its `check_revision` without validated check-change approval refuses post-work
  success (`CHECK_REMOVED`, `CHECK_WEAKENED`, `CHECK_REPAIR_UNVALIDATED`); an independently validated check repair that
  runs green establishes success.
- **post-work-distinguishes-work-failure-could-not-look-and-pending-acceptance.** Post-work verification separates
  `WORK_FAILURE` (`is_work_failure=True`), `COULD_NOT_LOOK` (`is_work_failure=False`), `ACCEPTANCE_PENDING`
  (`established_success=False`) and `SUCCESS` (`established_success=True`).
- **unknown-optional-readings-stay-explicit.** Omitted optional readings stay explicitly `UNKNOWN` (or `None` where
  absent) and are never fabricated; dict contracts and attribute-based contract objects produce identical classifications.

## LIMITS

- **check-hang-guard.** Default subprocess timeout is `time_budget.CALL_S` (1800 s; class `call`, danger: a hung check
  command holds the runner with no end).

Later lists beside this page: `polish.md` (none yet); `next_version.md` (none yet).
