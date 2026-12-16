# waste read 309 (light): selftest_end_receipt_off_result.py

- source sha256 (after fix): a646456415c01125f8d812e797155bd6fd52600d977a21cf732368a81cfefa47
- origin/main sha: c80cfbcf2e1a9f0370678d775a638dcf18494c40
- light pass (owner card 2026-12-16: finish at lower cost); no recurring caller: repo-wide
  `grep -rn selftest_end_receipt_off_result` found only self-references (its own docstring/print
  line); no import of it, and no hit under `src/RimMandrake/Utils/systemd` or `infrastructure/*/`
  except ledger/review-log lines recording this very read.

## Findings

- fixed: `t_receipt(rid, unit)` took `unit` but never read it in its body (dead parameter).
  Threaded back through `t_intact()`'s return value and `main()`'s `t_receipt(*got)` call for no
  reason. Dropped the param; `t_intact` now returns just `rid`; call site is `t_receipt(got)`.
  Behaviour-preserving: `unit` was write-only, so nothing downstream changes.
- polish (not fixed, not clear dead code): `launch()`'s own docstring still says
  `-> (run record, rid, unit)` even though only `t_intact`/`t_receipt` dropped the unit; `t_empty`
  and `t_garbled` already discarded it (`run, _, _ = launch(...)`) before this fix, so `launch`
  itself still legitimately returns `unit` for callers that might want it. Leaving the docstring
  as-is since `launch`'s contract did not change.

## Tests

- Ran `python3 src/RimMandrake/rimflow/selftest_end_receipt_off_result.py` before and after the
  edit, on macOS (no user systemd here): both runs printed the same
  `UNRUN no user systemd here: the receipt can only be proved through a real unit` /
  `FAILED: 1 part(s) UNRUN` and exit 1. The systemd-backed assertions (`t_intact`, `t_receipt`,
  `t_empty`, `t_garbled`) did not execute on this machine either time, so this run cannot prove
  the fixed code path live; the syntax and call-site shape were checked with `ast.parse` and by
  inspection instead.

NOT READ: nothing else in the file; this was a light pass per the owner's card answer.
