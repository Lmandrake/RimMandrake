# Whole waste read: selftest_look_changed_labels.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 159.
Read all 130 lines (6,360 bytes) at origin/main `ec83ec258baf765b8f0a2f3fb7a2fec0b7f102c5` on
2026-12-16 at 09:12 PST, on the Work Desktop (macOS), by detached waste worker w5. Source SHA256:
`1721fcc9f8979fc1bdddc2671533f33319068007a4b7dc987a2849d639eb7d20`.

## Before the read

Before 2026-12-11, the newest review record was the clean record of 2026-12-05 (`infrastructure/state/code_review/BENCH.jsonl:5959`).
The 2026-12-03 flag by OUTSIDE_REVIEWER (leaked temporary trees, `RM_UNDER_SELFTEST`) was unflagged on 2026-12-05.
No reads/ report or clean record after 2026-12-11 covers this file. The file's newest commit is `9f3ac8ff7d` (2026-12-03).

## Callers

- `look_changed_labels.py --selftest` (`selftest()`, line 188) imports this module and calls `main()`.
- `pipeline_tests.d/tests/Utils.selftest_look_changed_labels.py.json` runs this file at `./publish` when
  `design/specs/2026-11-26-look-changed-labels/boundary.md` changes. The declared time is 0.5 s.
- The nightly and door test lists (`design/specs/2026-12-11-tests-earn-their-place/inputs/`) name this file.
- The queue's timer chain (`rm-clone-return.timer` → `detached_helper.py` → `brief_commands.py` → `maturation.py` →
  `look_changed_labels.py` → this file) is a static path only. `maturation.py` reaches `look_changed_labels` only through
  brief text (line 9242). Nothing on that path imports this selftest. The only recurring caller is a test run: the publish gate, the nightly or the door.

## Findings, each with its measurement

- **Run cost: not significant, no fix.** Three runs of `python3 src/RimMandrake/Utils/selftest_look_changed_labels.py`
  took 0.12, 0.15 and 0.11 s wall (0.03 s user) [measured]. That is below the declared 0.5 s.
  An in-process run took 0.035 s with 7 temp trees, 9 `label_cells` calls and 10 `record` calls [measured].
  `second_save()` is built again by three tests (3 trees, about 1/3 of the work). Sharing it would save at most about 0.01 s per run [measured share of 0.035 s].
  The tests would then share state, so this is polish only.
- **Growth with no bound: none.** The `_TREES` temp trees are removed in `finally`. After 3 runs,
  `$TMPDIR/look_changed_*` was 0 [measured].
- **Dead code: none.** All six `t_*` functions are in `main()`'s list, and each helper has a caller.
- **Two deciders of one fact: none.** The test asserts on `LC.LABEL_*` and `LC.sign_name`, and it restates no label text.
  The one exception is the station-name prefix, which comes from `walk_twins` and is checked on purpose.
- **A requirement that is gone: none.** The six tests map one to one onto the six PROMISES of
  `design/specs/2026-11-26-look-changed-labels/boundary.md`.
- **False statement in the caller, fixed (text only).** The `look_changed_labels.py::selftest` docstring said "the five
  promises of the page". The page has six, and this file runs six. The text now says six. Behaviour is unchanged.

## Tests

Before: `PASS 6/6` (3 runs). After: `python3 src/RimMandrake/Utils/look_changed_labels.py --selftest` gives `PASS 6/6`, rc 0.
No new test: no significant finding needed a code fix.

## NOT READ

`look_changed_labels.py` was not read whole. Its own read is a separate queue entry; only its `selftest()` and the
lines around it were read. Live use of the labels in a walk save was not exercised. The publish gate's real-time
overhead for this test, from process start to verdict, was not measured on Archmagi or SteveDesktop.
