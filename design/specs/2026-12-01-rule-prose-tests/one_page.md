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

| `rimflow/selftest_self_fix_rule.py`, `selftest_touching_code_cost_rule.py`, `selftest_raid_pause.py` | Pin the root's self-fix pointer, fixer heading and clauses, and cheapest-test phrase. | A. Remove root pins and retain the brief and behaviour checks. |
| `rimflow/selftest_conversion_owed.py` | Pins the root mechanics heading and bans superseded scope phrases. | A. Remove root pins. Keep conversion, floor, role and other design checks. |
| `rimflow/selftest_lessons_corpus_rule.py` | Requires two exact sentences in the lessons README. | A. Remove L2. Keep the retired queue check and lessons tool check. |
| `rimflow/selftest_bench_word_prose.py`, `selftest_game_names_prose.py` | Old seat and game names misdirect readers. The seat check also finds references to a removed seat file. | B. Warn on scoped prose. Keep other inputs strict. |
| `rimflow/selftest_retired_era_gone.py`, `selftest_retired_word_gone.py` | Old roles, pipeline names, things, units or paths can point readers and tools to retired machinery. | B. Warn on scoped text findings. Keep live paths, code, roles and units strict. |
| `rimflow/selftest_entrypoint_inventory.py` via `entrypoint_inventory.py` | References to deleted modules teach agents commands that will fail. | B. Report doc-only references as warnings for these paths. Keep executable paths and other instruction files strict. |
| `rimflow/selftest_liveproofs_wrappers_ruling.py` | A stale lesson or skill remedy tells agents valid live proof wrappers are invalid. | B. Report scoped prose matches. Keep wrapper, parser, and other doc checks. |
| `Utils/selftest_rmpaths.py`, `selftest_standing_tabs.py`, `selftest_fuelsnows_name_cull.py` | Old data roots, status pages, and a retired biome identifier send readers to the wrong place. | B. Warn on scoped text. Keep all other checks, including the paint-list labels. |
| `Utils/selftest_account_plan.py` | Requires two literal commands in the operations skill and guards against obsolete commands and stale account plan claims. | A/B. Remove required wording. Print findings for stale commands or plan claims. Keep the account and CLI behaviour checks. |
| `.claude/hooks/selftest_documented_commands.py` | Missing scripts, executable bits or unsupported command flags lead to failed commands. | B. Warn for root rule prose. Keep the Charter and Conductor command checks strict. |
| `skills/validate_skills.py` and `Utils/selftest_validate_skills.py` | Skill loader metadata, broken references and names of nonexistent bridge tools. | B. Skill-body findings warn. Metadata and tooling checks stay strict. |
| `Utils/selftest_rule_files_lose_nothing.py` | Default runner tests a specimen of a compression audit. Its explicit audit checked map rows, unchanged wording, spans and length, and found lost quotes and pointers. | A/B. Drop wording, map and length requirements for the live root rules. Print lost quotes, spans and broken pointers from them. |
| `Utils/check_refs.py` | Repository-wide audit of broken references, including headings and paths. | B. Keep reporting broken references. Scoped prose alone does not set the failure status. |
| `design/specs/2026-12-01-old-rulings-contradictions/resolved_accept.py` | Finds live lore statements that repeat a settled contradiction. | B. Skill-body matches warn. Keep the design and canon assertions. |
| `Utils/guiding_prose.py`, `selftest_guiding_prose.py`, `rimflow/selftest_footer_prose.py` | Measures writing and checks broken pointers. Tests exercise the checker and the rendered footer on fixtures. | Already advisory at publish. Published prose is read after landing. |
| `design/specs/2026-11-19-plain-english-rule-docs/rule_doc_lint.py`, `batch_done.py` | Metrics and explicit base-vs-draft comparison for the closed rewrite batches. | The prose lint already prints. The explicit comparison is an opt-in audit of the supplied draft and base. Neither command runs on a routine publish or selftest. |
| `Utils/selftest_skills_by_work.py`, `selftest_skills_registered_or_listed.py`, `selftest_image_skills.py`, `Cauldron/selftest_cauldron_trunk_deposits.py`, `.claude/hooks/warn_skill_unwired.py` | A skill file must exist at the registered or documented path. | Path and wiring checks. They do not assert skill content. |
| `rimflow/selftest_shared_start.py`, `selftest_ruling_search.py`, `selftest_designer_cleanse.py`, `selftest_evidence_gate.py`, `Utils/selftest_lessons.py`, `selftest_crystallize_instruments.py`, `selftest_handoff.py`, `selftest_handoff_cull.py`, `.claude/hooks/selftest_{bash_gate,queue_lint,warn_skill_unwired,role_result_before_stop,block_blind_scan,block_unbounded_robocopy}.py` | Exercise generated input, fixtures, commit ancestry or tool arguments. | Behaviour or path checks. They do not depend on the live prose. |

In these paths a text diagnostic starts with `WARNING: rule prose ` and includes the path and finding. Actual live paths, code, and non-protected documents retain each check's original result.

## Door wiring owed

The current door captures passing check output. `door_form` should forward lines with the prefix above from the candidate's checks, including checks that exit zero. Keep the existing exit status and mixed-change rules. Keep the tree-check input globs for these documents and select the retired-module and path checks for lesson-only changes as well, since the current lesson-only fast path skips the tree lane. For check commands outside the door, their standalone diagnostics already print.

## Rule text owed

- Tests, lints, hooks and the publish door let edits to this file, skill prose and lesson prose land. A check may print a finding about a real harm. Runtime messages carry their own wording.
- Full text in `design/RimMandrake/standing_rulings.md` §Rule prose can change without stopping a landing.

## Acceptance

The red run on `f6307d472c5` ran ten door-selected checks and five other explicitly declared root readers. It failed on the Direct Sun heading and phrases, the exact machinery-review sentence and the exact fixer statement. The 31 hook tests passed in the initial mutation. A separate planted run reproduced closed ruling IDs and wording pins, stale names and paths, retired and missing commands, stale account guidance, and broken skill references. Logs are `acceptance-red.log` and `acceptance-warning-red.log` in the job folder.


Use a scratch checkout. Remove the Direct Sun section, reword the machinery review, fresh reader and fixer sentences in the root, delete the `mono-gettotalmemory-blind` lesson, and reword the telemetry skill heading. Run the publish selectors for the changed paths, the hook selftests and the directly affected prose tests. Record exit statuses and retain the logs in the job folder.
