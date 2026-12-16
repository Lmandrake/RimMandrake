# Whole waste read: selftest_dead_ticket_drop.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 207.
Read all 727 lines (33,939 bytes) at origin/main `07de1ad9d55719ab025938693c5482215e1bd9fd` on
2026-12-16 between 09:55 and 10:01 PST. The source was unchanged at origin/main `4f52ee052da5a8edde6f7bcf0c14fe3c9271bd1d`.
Source SHA256: `8c62b8c48fce73490f1af14da48f0cfee2f87afb2d2d563ad6c166319d712ab0`.

## Before the read

The newest clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1476`, dated
2026-12-05, with the same SHA256. That date is before 2026-12-11, so the read was still owed. The flag at
`infrastructure/state/code_review/flags/OUTSIDE_REVIEWER.jsonl:39` was lifted at
`infrastructure/state/code_review/flags/BENCH.jsonl:414` as selftest hygiene. No `reads/` report covered this file.
The file's newest commit was `89936de0da` (2026-12-03).

## Callers

The queue entry has an empty `timer_chain`. No file under `src/RimMandrake/Utils/systemd` or `infrastructure/*/`
names this file or `dead_ticket_drop.py` [measured: grep]. The file's only recurring caller is the landing:
`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_dead_ticket_drop.py.json` runs it at `./publish`
when `dead_ticket_drop.py`, this selftest or `design/specs/2026-12-01-dead-ticket-drop/boundary.md` changes.
Nothing imports the selftest.

## Measured cost

- Whole run: 7/7 PASS. Wall times were 2.11, 2.59, 3.54 and 6.74 s (`/usr/bin/time`), taken at a load average of
  about 19. Peak memory footprint was 24.6 MB.
- Time per test, in process: the four `D.analyze` tests and the mutation test take ≤ 0.002 s each.
  `t_plan_and_apply_modes_print_and_change_nothing` took 2.1 s and `t_unreadable_inputs_report_unmeasured_never_empty`
  took 5.0 s on one run under load. That is nearly all of the run time.
- Subprocesses, counted by wrapping `subprocess.run`: five fixture repos with six `git` calls each (30), and six
  CLI `python3` starts (two in the plan/apply test, four in the unreadable test). Each start is needed: each case
  runs the CLI end to end against a different broken input, and each fixture repo is built differently. Each
  `git` call took 0.01–0.06 s and each CLI start took 0.08–0.18 s. The large wall times come from the host's load,
  not from repeated work.

## Findings

No significant waste or rot finding.

- **Wasteful work:** none significant. The 30 `git` calls build five fixture repos, and four of them use nearly
  the same files. One shared repo could not serve all four unreadable cases, because each case breaks a different
  input (ref, store, ledger, tree). The cost is about 0.1 s per repo, paid only at a landing that touches the files
  above. Polish, not fixed.
- **Growth with no bound:** none. Every write goes to a `tempfile.TemporaryDirectory()`, which is removed on exit.
- **Dead code:** none. Every helper (`_file_ev`, `_home_ev`, `_block_ev`, `_unblock_ev`, `_drop_ev`,
  `_supersede_ev`, `_close_ev`, `_dead_map`, `_init_fixture_repo`, `_tree_snapshot`) and import has at least one
  use [measured: grep count]. All seven `t_*` functions are in `main()`.
- **Two deciders of one fact:** none. The test calls `D.analyze`, `D.derive_mod_folders`, `D.format_plan`
  and `D.format_apply`, and gets every result from them. It computes no proof itself.
- **A requirement that is gone:** none found. The hold list is read from the control store, through
  `mod_owner_hold.load()`, with `RM_OWNER_HOLD_FILE` as test isolation (commit `97f0cc2819`). The fixture's
  `mod_owner_hold.json` is read only through that variable, which `mod_owner_hold.py:64` still honours.

## Polish noted, not fixed

- In case 3 of the unreadable test (missing ledger), the CLI runs with the inherited environment and no
  `RM_OWNER_HOLD_FILE` or `RM_CONTROL_DB`. `run_cli` reads holds before it reads the ledger
  (`dead_ticket_drop.py:550-551`), so this case reads the live control store, read-only, before it fails on the
  ledger. Nothing is written, and the case gives the right answer (rc 2, UNMEASURED). By
  `src/RimMandrake/rimflow/roles/code_review.md` this isolation has no named live write and no wrong reading, so it
  is polish. Cases 1 and 4 fail before the holds are read.

## Tests

Before: `python3 src/RimMandrake/rimflow/selftest_dead_ticket_drop.py` gave 7/7 passed. No code changed, so no
after-run and no fresh read are owed.

## NOT READ

- `dead_ticket_drop.py` itself (queue position of its own). I read only the lines that the CLI cases reach (481–575).
- `/proc`, systemd unit state and the time on a loaded Linux host: COULD NOT LOOK on macOS. The time per landing
  measured here is from the Work Desktop at load about 19.
- How often a landing runs this test: not measured.
