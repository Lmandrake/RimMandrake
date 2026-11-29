# Polish beside design/specs/2026-11-29-reviewer-not-maker/boundary.md

- `src/RimMandrake/Utils/selftest_reviewer_not_author.py` `t_could_not_look_refuses` (fresh read, WB-pipeline-read-other-20261129-134409): the test reads `review_identity.maker_refusal` only. It does not run the `mark-clean` CLI that the promise names (exit 2, nothing recorded). The CLI sends every refusal down the same `if why:` branch, and the session-refusal tests read that branch.
