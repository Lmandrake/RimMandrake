# Whole waste read: selftest_publish_one_setting_selects_few.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 350, light pass
(owner card 2026-12-16 ~11:25 AM PST: "Finish at lower cost").

Read `src/RimMandrake/Utils/selftest_publish_one_setting_selects_few.py` whole (84 lines) at
origin/main `807a0aeac6358ace0187312fcf75ea05466c4ba8` on 2026-12-16, by detached waste worker w8
on the Work Desktop (macOS). Source SHA256: `2737e61ba845782b23419353c94f7af1fd0889b2e336572579b38bded6469c36`
(unchanged — no fix made).

## No recurring caller

No `.timer`/`.service` under `src/RimMandrake/Utils/systemd` or `infrastructure/*/` names this
file; no `.claude/settings.json` hook names it; no store-loop imports it (`grep -rn "import
selftest_publish_one_setting_selects_few\|from selftest_publish_one_setting_selects_few"` across
the repo: no hits). Its recurring caller is a landing path: `src/RimMandrake/Utils/pipeline_tests.d/tests/Utils.selftest_publish_one_setting_selects_few.py.json`
puts it in `./publish`'s pipeline checks (`inputs: pipeline_tests.d/tests/*.json`), so it reruns
whenever the test/pipeline-file declarations change. Also referenced as a non-caller by several
other selftests/acceptance tests and design docs (`selftest_tests_read_no_live_settings.py`,
fixture inventories in `design/specs/2026-12-11-tests-earn-their-place/`, `code_review_status`
clean record in `infrastructure/agents/outside_reviewer_log.md:417-419`, 2026-11-30, before this
file's ownership of the "no read records" fixture scenario, which post-dates it) — none of these
are recurring callers per the ticket's own definition, just other tests/docs naming it.

## Findings

Polish only; no clear dead code.

- `polish`: `fixture_case` builds a disposable git repo per run (tempdir, `git init`, three writes,
  four scenario yields) purely to exercise `P._run_pipeline_checks`'s selection logic through a
  mocked `P._run_tree_checks`. This is a fast, self-contained harness (sub-second); not worth
  reworking for a light pass.
- No unused import, function, parameter, or constant found: `json`, `Path`, `subprocess`,
  `TemporaryDirectory`, `patch` are all used; `TOP`, `LANE`, `LIVE`, `FIXTURE`, `CODE`, `READER`,
  `EXPLICIT`, `SCENE` are all referenced in `fixture_case`/`main`.

## Tests

Ran `python3 src/RimMandrake/Utils/selftest_publish_one_setting_selects_few.py` before touching
anything: `GREEN: 0 red` (6/6 checks pass, both the scratch-git fixture scenarios and the real
`pipeline_cfg(TOP)` checks). No edit made, so no after-run needed.

NOT READ: nothing else in scope for this single-file light pass.
