# waste read 338 (light): lint_reads_dispatch_trio_breaks_accept.py

- source sha256: `8864721118917adb0effbb20fc8944228153b0fb48450a6fe3ae9a0941a775a2`
- origin/main sha: `97eed9fe3354204976ef84e7fb91d0a9543a5fe2`
- light pass (owner card 2026-12-16: finish at lower cost); no recurring caller: grepped the
  whole repo (code, systemd units, `infrastructure/*/`, `pipeline_tests.d/`) for
  `lint_reads_dispatch_trio_breaks_accept`. Only non-recurring callers exist: the pipeline
  test registry (`src/RimMandrake/Utils/pipeline_tests.d/tests/
  rimflow.acceptance.lint_reads_dispatch_trio_breaks_accept.py.json`, run only when its
  declared inputs — this file and the two boundary pages — change at `./publish`) and the
  sibling script's doc comment (`lint_reads_failed_before_breaks_accept.py:7`, "Built like
  lint_reads_dispatch_trio_breaks_accept.py"), which is prose, not a call. No timer, `.service`,
  `.timer`, or hook names it.

## Findings

- No dead code: AST-checked imports (`contextlib`, `importlib`, `io`, `os`, `sys`,
  `boundary_check as B`) — all used (`contextlib.redirect_stdout`, `importlib.util`/
  `import_module`, `io.StringIO`, `os.path`/`os.environ`, `sys.path`/`sys.modules`,
  `B.test_name`/`B.promises`). `_run_one(mod, st_name, test, src_override=None)`: all four
  parameters read. `PAGES` and `MUT` both consumed by `main()`. No pyflakes available in this
  environment; checked by hand and by AST walk instead.
- No growth with no bound, no duplicate decider found in this file: `main()` does one pass
  over `MUT`, comparing against one `expected` set built once from `PAGES`.

## Tests

- Ran the file directly (it is its own acceptance check; no separate `selftest_*.py` exists
  for it): `python3 src/RimMandrake/rimflow/acceptance/lint_reads_dispatch_trio_breaks_accept.py`
  → `RESULT: 6 of 6 planted faults caught`, exit 0.
- No code change made (no dead code found to remove), so this one clean run stands as both
  before and after reading.

NOT READ: `maturation_dispatch.py`, `card_capture.py`, and their `selftest_*_reads.py` files
(the systems under test) — out of scope for this file's light pass.
