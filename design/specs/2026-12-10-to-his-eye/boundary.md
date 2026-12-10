# TO HIS EYE

Design: `design/specs/2026-12-10-lean-live-visits/design.md`, Part D.
Code: `src/RimMandrake/rimflow/to_his_eye.py`, with integrations in `src/RimMandrake/rimflow/live_kinds.py`,
`src/RimMandrake/rimflow/judge_beside.py`, `src/RimMandrake/rimflow/maturation.py`,
`src/RimMandrake/rimflow/now.py` and `src/RimMandrake/Utils/walk_stage.py`.
Tests: `src/RimMandrake/rimflow/selftest_to_his_eye.py`.

## ACCEPTS

A live row with `program_readings` (a nonempty list of id, verdict, evidence), `built_by`
(the check and scene makers' run identities), `open_errors` (an explicit empty list), and
`cause_known: true`. The source fields are evidence records, never a substitute for running the check.
A grant adds `to_his_eye`: check, mod_sha, built_by, granted_by, role (judge or conductor),
program_readings, open_errors, cause_known, category (taste, tuning, art or behaviour),
question, measured, leaning, reason, runs, hours, look_seconds and pictures.
The question is one yes-or-no question; the remaining look takes less than a minute.

`to_his_eye.py grant MOD CHECK --details FILE [--judge LOOK_ID]` appends a row to the
latest visit. Without `--judge`, only the Conductor window may grant. A judge grant
uses the named valid sealed verdict and its session identity. The seal binds the source measurements and mod_sha, even when the look ran at a later pipeline commit. Source readings and maker
identities come from the check's row, never from the details file. The command writes
no pass at his walk. `check FILE` validates a complete recorded row without writing.

`to_his_eye.py answer MOD CHECK --answer yes|no --owner-event TSN --pictures PATH...`
keeps his recorded words and both pictures in `design/concepts/<Mod>/eye_reference_pairs.jsonl`.
A no also requires `--fix-item ID` naming a live fixer in the recorded walk result;
the existing walk-fault driver owns starting that fixer. This command never passes a version.

## DOES NOT SURVIVE

False evidence or forged local records: the reader checks recorded measurements and
identities, not the truth of an agent's claims. Missing records are refused by name.
Hardware failure during an append or publication is outside this component's promise.
The program cannot decide whether a question is truly about taste or answerable with yes/no;
the independent judge or Conductor decides and records the reason.

## PROMISES

- **independent-grant.** only the Conductor window or a sealed judge grants; any maker of
  the check or scene is refused. Unknown maker identity is refused.
- **faults-never-defer.** an empty set of measurements, any FAIL or UNRESOLVED measurement,
  an open error, an unknown cause, or incomplete walk information is refused with a named
  reason and nonzero command exit. The driver repairs or classes known instrumentation faults
  before a grant; TO HIS EYE never erases earlier unresolved or mod-failure rows.
- **stage-six-keeps-build-checks.** an eligible TO HIS EYE check does not hold Stage 6 or
  rerun only for the human look. Build, list, site, unresolved history and fix-review checks
  still bind. A grant adds no random opportunity or budgeted run to a kind B scene. The outcome is distinct from PASS and does not pass the version.
- **walk-keeps-question.** station labels and the walk brief show TO HIS EYE, question,
  measurements and leaning. The brief shows each version's count and accumulated runs/hours.
- **now-counts-version.** `./now` shows the number of standing TO HIS EYE checks per mod
  version, including zero. The count has no limit.
- **judge-seals-eye.** judge verdicts accept and seal per-check TO HIS EYE entries only
  against the program's supplied check readings and maker identity; an independently
  launched judge supplies its own question and leaning. The grant command can use that seal.

- **answers-kept.** his recorded yes/no answer and both sets of pictures remain outside
  the version directory. An answer writes the check's human verdict and removes the open question from counts and labels. A no without the walk's live fixer is refused. The next visual
  judge's room includes the reference record and pictures available at the judged commit.

## LIFE CYCLES

A measured check -> independent grant -> Stage 6 complete with the bar still owed at his
walk. A later measured row replaces the grant. A changed input invalidates the standing
row by the ordinary change relation. His walk result remains the version's only pass;
the existing walk-result record keeps findings and evidence. Earlier grant pictures stay
with the append-only live row when a later result replaces it.

## LIMITS

`look_seconds < 60` implements Part D's brief look, not an operational retry or presence
limit. Danger: using a long investigation as a human handoff. Evidence: Part D names a
look of under a minute as the eligible human act. Counts of grants impose no limit.

Offline simulation: yes. Eligibility, exit reading, station text and counts are functions
of records. A live game is required to produce the original measurements and pictures.
