# Whole waste read: fixer_rule.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 181.
Read all 41 lines at origin/main `1f45ce94381b526a418aee4cfdf7aad9c761b11c` on 2026-12-16 by detached
waste worker w8 on the Work Desktop. Source SHA256:
`e742ad75fb68c3c1b331bc948bcb1606af0023de69d027edc97b00c8652dd06b`. Newest source commit: `8398d57adf`.

## Before the read

The newest clean record is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:3627`, dated
2026-12-07, with the same SHA256 as the source read here. That date is before the 2026-12-11 rule date,
so the record does not settle this read. No earlier reads/ report covers the file.

## What the file is

The module holds constants only: the fixer statement, the judge statement, the five test-2 reasons,
the fresh-reader line and rule, the new-machinery rule, the not-evidence line and a stale-phrase list.
It also has two pure string functions, `evidence_line()` and `text(judge=False)`. It does no I/O and
keeps no state.

## Callers

The module is imported at load time by `detached_helper.py` (FOOTER and DIRECT_FOOTER, built once
per import), `maturation.py` (SELF_FIX_RULE and a hand-off brief), `brief_new.py` (LINES),
`codex_lane.py::list_brief` and `work_bundle.py`. These modules run on the pipeline's timer, launch and
landing paths, so the module is on a significant path. No caller reaches it in a loop that grows with
data.

## Findings

Each name was looked up across `src/` by grep [measured]:

- STATEMENT, JUDGE_STATEMENT, EVIDENCE, READER_LINE, READER_RULE, NEW_MACHINERY_RULE and
  `evidence_line` each have at least one production reader. `text()` has 4 production call sites.
- NOT_EVIDENCE is read by `evidence_line()` in this file, and the selftest reads it. Not dead.
- STALE has 0 production readers and 1 selftest reader (`selftest_fixer_rule.py:35`). The selftest uses
  it to check that generated briefs carry none of the retired phrasings. That is a test oracle, not dead
  code. No finding.
- Wasteful work: importing the module took 0.0012 s, and `text()` took 0.24 µs per call (557 chars)
  [measured, macOS, `timeit` with 100,000 calls]. Callers build their footers once per import. No finding.
- Growth with no bound: none. The module keeps no state and does no I/O.
- Two deciders of one fact: none. The module is the single source, and its selftest checks that the
  copies in maturation.py, detached_helper.py and the fixer briefs match it.
- Requirement that is gone: none found. The rule it states is still in the root CLAUDE.md under
  §Touching code has a cost.

Result: no waste or rot finding. No fix was made.

## Tests

`python3 src/RimMandrake/rimflow/selftest_fixer_rule.py`: ALL PASS, rc=0, run once. No code changed,
so there is no after-run.

## NOT READ

- The callers' own brief assembly was not read beyond the lines that cite this module.
- Timer cadence on the Linux seats was not checked (macOS has no systemd: COULD NOT LOOK). With the
  measured per-call cost, the result stays the same at any cadence.
