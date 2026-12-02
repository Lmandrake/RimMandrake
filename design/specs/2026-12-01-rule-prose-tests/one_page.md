# Rule prose and the publish door

RIMMANDRAKE_DELETE_TESTS_THAT_FAIL_WHEN_CLAUDE_PROSE_CHANGES. Cut enforced wording first, then keep diagnostics for broken references and retired names. The refusal record is [the seven-day census](../2026-11-29-one-control-store/refusals_7d.md).

## Census

| Check | What it checks | Class and action |
|---|---|---|
| `rimflow/selftest_rule_homes_in_briefs.py` | Names root headings and requires retained phrases and specific pointers. | A. Remove root assertions. Keep footer and Designer brief coverage. |
| `rimflow/selftest_new_machinery_review.py` | Requires the review prompt's exact sentence in the root rules. | A. Remove the rule-prose comparisons. Keep rendered-brief and ticket behaviour checks. |
| `rimflow/selftest_conductor_authority.py` | Requires the authority ruling ID in the root rules. | A. Remove the root assertion. Keep authority checks on tools, roles and other documents. |
| `rimflow/selftest_fresh_reader.py` | Matches the root and standing rules against the reader sentence and checks the runtime footer. | A. Assigned to `fresh_read_beside_run`. |
| `rimflow/selftest_fixer_rule.py` | Matches the fixer statement and evidence phrases in the root rules. | A. Assigned to `fresh_read_beside_run`. |
| `rimflow/selftest_fresh_judge_beside_game.py` | Requires a root heading and pointer for the beside-game judge. | A. Assigned to `fresh_read_beside_run`. |

## Rule text owed

- Tests, lints, hooks and the publish door let edits to this file, skill prose and lesson prose land. A check may print a finding about a real harm. Runtime messages carry their own wording.
- Full text in `design/RimMandrake/standing_rulings.md` §Rule prose can change without stopping a landing.

## Acceptance

Use a scratch checkout. Remove the Direct Sun section, reword the machinery review, fresh reader and fixer sentences in the root, delete the `mono-gettotalmemory-blind` lesson, and reword the telemetry skill heading. Run the publish selectors for the changed paths, the hook selftests and the directly affected prose tests. Record exit statuses and retain the logs in the job folder.
