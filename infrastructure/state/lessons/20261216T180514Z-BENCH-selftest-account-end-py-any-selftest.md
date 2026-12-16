selftest_account_end.py (and any selftest that does tempfile.mkdtemp at import without cleanup) leaks one ~350 KB dir into the system TMPDIR per run; a harness that copies the tree into its own tmp does not catch it unless it also sets TMPDIR for the child. Measured 105 dirs / 36 MB on the Work Desktop 2026-12-16.
home: NONE
