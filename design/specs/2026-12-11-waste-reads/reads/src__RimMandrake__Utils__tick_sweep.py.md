# Whole waste read: tick_sweep.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 199.
Read all 776 lines (43,400 bytes) at origin/main `dfd6a79451f734eea96025e479b7e3203ef98aff` on
2026-12-16, on the Work Desktop (macOS) by detached waste worker w9. Source SHA256 before the fix:
`7889e779b4a4a5875dd5515b4e5768667d99c7e29a4ee6536cc94a4367db9e08`; after:
`652b28dbf844b7a941d79db510294c7e7a20aa68650945b497f1c4575e8292ed`.

## Before the read

The newest review of this file was the flag at `infrastructure/state/code_review/flags/BENCH.jsonl:85`,
2026-11-28. No clean record and no `reads/` report after 2026-12-11 covered it. The flag stays as debt; this
historical waste read does not clear it. The file's newest commit was `6912433f3c5ed2d0c1ecffd46ee20e016a57f0f1`.

## Callers

No timer reaches the file (queue entry `timer_chain: []`). Two importers, both tests:
`src/RimMandrake/Utils/selftest_tick_sweep.py` (run at `./publish` when its inputs change) and
`src/RimMandrake/rimflow/selftest_control_settings.py`, whose child probe imports the sweep and calls
`run_regime` three times without calling `main()`. Both run on the landing path, so a finding there is significant.

## Findings

- **Temp folder left by every importer that does not call `main()`, growth with no bound, fixed.** The module
  makes `ROOT` with `tempfile.mkdtemp` at import and removed it only in the `__main__` block (and in the selftest's
  own `main()`). The control-settings probe imports it and exits, so each run of that selftest left one folder.
  Measured on this machine: six `tick_sweep_*` folders in `$TMPDIR` dated 2026-12-15 19:38 to 2026-12-16 09:26,
  512 KB each, each holding exactly the probe's three regimes (`repo_stale.calm.0`, `repo_mixed.calm.0`,
  `repo_mixed.account_shut_2h.0`). The fix registers `shutil.rmtree(ROOT, ignore_errors=True)` with `atexit` at
  creation and drops the now-redundant `finally` in `__main__`. New check `t_root_removed_when_an_importer_exits`
  (page promise `root_removed_when_an_importer_exits`) imports the module in a child and asserts its `ROOT` is gone:
  FAIL on the old code (folder existed), PASS on the new. A run of `selftest_control_settings.py` after the fix
  left 0 new folders (6 before, 6 after). The six old folders were left in place: they came from other clones'
  runs and one may be live.
- **Dead parameter, dead code, fixed.** `run_regime(..., trace=False)`: `trace` was read nowhere in the body and no
  caller passes it (grep over `src/`: 0 callers). Removed.

## Measured and not a finding of this file

`selftest_tick_sweep.py` took 61.9 s wall against 5.1 s user + 14.9 s system CPU. A cProfile of one 12 h
`mixed.calm` regime (72 ticks, 3.7 s wall, 1.5 s CPU) put 1.51 s in `sqlite3.Connection.execute` (4,069 calls) and
0.97 s in `sqlite3.Connection.close` (872 calls, about 12 connections per tick): the control store opened and closed
by the real tick's modules, which the sweep runs on purpose. That cost belongs to the control-store readers, not to
this file; it is listed here for their reads.

## Tests

Before (unchanged origin/main): `python3 src/RimMandrake/Utils/selftest_tick_sweep.py` 0 FAIL, 61.6 s.
After: 0 FAIL, 71.4 s (one extra child import); `--red` 9 of 9 checks went red, 70.6 s;
`python3 src/RimMandrake/rimflow/selftest_control_settings.py` rc 0, 46 settings promises passed;
`boundary_check.py` promises covered 10 of 10.

## Not read

The real tick's modules that the sweep imports (maturation_dispatch, maturation_autonomy, control and the rest) were
read only where the sweep calls them. The sweep's regime outcome is unchanged by the fix (the quick grid read 0 STUCK,
0 touched, 4,433 cases in 14 regimes both before and after). Linux `/tmp` behaviour on the Archmagi seats: COULD NOT
LOOK from this Mac; the same import path applies there.
