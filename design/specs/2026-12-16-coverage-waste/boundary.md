# BOUNDARY: shared coverage input readings

Code: `src/RimMandrake/rimflow/coverage_judge.py` (`delta_plan`, `entry_hashes`, `entry_texts`, `_judge`).
The ordered whole-file waste read found repeated parsing before a judge starts and repeated reads when a covered
answer cannot sign because its inputs moved. This page covers the removed repetition only.

## ACCEPTS

- The concept inputs and verdicts already accepted by the coverage judge, including a changed sheet at answer time.
- A stable set of concept files while one entry rendering is built; the final freshness check remains a separate read.

## DOES NOT SURVIVE

- An edit during one entry rendering; the existing final freshness check decides whether the answer can sign.

## PROMISES

- **delta-plan-reads-each-input-once.** One delta plan derives its changed keys and entries from one read of each
  concept input, preserving the plan returned for a stable input.
- **judge-shares-entry-renderings.** A full judge derives its entry hashes and stored entry texts from one entry
  rendering, preserving the covered verdict and signature on unchanged inputs.
- **changed-covered-inputs-are-read-once.** The final signing check reads freshness once and uses that same reading
  to list moved inputs; a covered answer after a sheet change remains unsigned and names the changed sheet.

Enforced by: `src/RimMandrake/rimflow/selftest_coverage_judge.py`.

Offline simulation: yes; temporary concept files and scripted judge answers decide the read counts and signatures.

## LIMITS

No new limit, cache or retained state.
