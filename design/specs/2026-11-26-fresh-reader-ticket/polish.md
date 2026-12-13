# Polish beside design/specs/2026-11-26-fresh-reader-ticket/boundary.md

- `src/RimMandrake/rimflow/selftest_fresh_reader.py` (lines 23-24): register `atexit` cleanup (or use `TemporaryDirectory`) for the module-level `tempfile.mkdtemp(prefix="fr_ld_")` and `tempfile.mkdtemp(prefix="fr_wb_")` directories (risk: every invocation leaves two empty directories under `/tmp` on exit).
