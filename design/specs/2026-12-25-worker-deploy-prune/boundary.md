# BOUNDARY: SteveDesktop worker prunes foreign game-only files on deploy and surfaces traceback causes, Design Version 0.1.0

Code: `infrastructure/stevedesktop/worker.py` (`Attempt.deploy_release`, `first_cause_line`, `Attempt.read_sheet`), `infrastructure/stevedesktop/deploy_memo.py` (`key_for`).
Item: `HARNESS_REPAIR_CAUSE_4E52E202_4`, written 2026-12-25. Each promise has a test of its name in `infrastructure/stevedesktop/selftest_steve_worker_deploy_prune.py`. This page covers only these parts of the files named; the rest of each file has its own pages or none.

The fault: on 2026-12-25, HanSolo runs deployed FlowWorks 0.3.0 (37 files not in RimMandrake `origin/main`, including 14 XML Defs and Patches never tracked in RimMandrake git history) into Steve1 and Steve2 `Mods/FlowWorks/`. When `testq` ran `J20261225T143215Z-be6ee8.a1` (and `J20261225T132833Z-3d65b9.a1`) from RimMandrake `origin/main`, `worker.Attempt.deploy_release` ran `deploy_custom_mods.py --mod FlowWorks --apply` without `--prune`. Because those 37 files were never tracked in RimMandrake git history, `deploy_custom_mods.repo_deleted` returned empty: `--apply` overwrote `RimMandrakeFlowWorks.dll` with `origin/main`'s older DLL while leaving all 14 HanSolo 0.3.0 XMLs in place and recording `deploy_memo.json` for the hybrid folder. RimWorld logged 15 missing-type errors and `modcheck` refused with `LaunchGateRefused` (exit 1, no sheet JSON). In addition, `worker.FIRST_CAUSE_RE` matched `Traceback (most recent call last):` ahead of `runner.LaunchGateRefused`, dropping `launch gate REFUSES to start a map: 15 missing type(s)` from `result.json`'s `note` so `invalid_class.classify` read `UNKNOWN` instead of `DELIVERY: launch_gate_missing_type`.

## Offline simulation

Offline simulation: no, and why — `Attempt.deploy_release`, `deploy_memo.key_for`, and `first_cause_line` are deterministic file and string operations. Offline unit tests run the real `deploy_custom_mods.main` against a throwaway git repo and throwaway Mods folder. One live `testq` re-run on SteveDesktop verifies the end-to-end FlowWorks run.

## ACCEPTS (the only inputs this is built for)

- **worker-release-deploy.** A `testq` attempt running `Attempt.deploy_release` without `TESTQ_CMD_DEPLOY`, against a mod in `RUNNER/src`. The game `Mods/` folder may hold unheld foreign files beside files held by `src/DEPLOY_HOLD.txt`.
- **deploy-memo-file.** A `TESTQ_HOME/deploy_memo.json` written either before this change (no `"prune"` key) or after it (`"prune": True`).
- **no-sheet-modcheck-log.** A `modcheck.log` from an exit-nonzero `modcheck` run that wrote no sheet JSON. The log may carry a `REFUSED` line, a Python traceback followed by atexit lines, or a truncated traceback.

## DOES NOT SURVIVE (not promised)

- **held-foreign-files.** A game-only file matching a pattern in `src/DEPLOY_HOLD.txt` is kept by `deploy_custom_mods.py --apply --prune` by design.
- **external-deploy-override.** Lanes that set `TESTQ_CMD_DEPLOY` (such as `archmagi_phases.py`) control their own deploy commands and do not use `deploy_custom_mods.py` here.
- **chained-tracebacks-beyond-first.** `first_cause_line` returns the closing exception line of the first traceback block when no earlier `REFUSED` or error line precedes it; later chained exceptions stay in `modcheck.log`.

## PROMISES (each one is owed a test of the same name)

- **worker-deploy-prunes-foreign-game-only-files.** `Attempt.deploy_release` passes `--prune` to `deploy_custom_mods.py` on both the plan and `--apply` calls. Unheld game-only files that were never tracked in git history are removed on `--apply`, updated repo files are copied, files held in `DEPLOY_HOLD.txt` survive, and a subsequent in-sync run skips `cmd_down` and `--apply`.
- **deploy-memo-misses-pre-prune-entries.** `deploy_memo.key_for` includes `"prune": True`. A `deploy_memo.json` written without `"prune": True` misses `Attempt.memo_hit` even when the source tree and game file signature match, forcing a pruned deploy. A memo saved after this change hits `Attempt.memo_hit` while source trees and game files stay unchanged.
- **worker-no-sheet-note-names-traceback-exception.** `first_cause_line` and `Attempt.read_sheet` lead the no-sheet `note` with the closing exception line of a Python traceback (so `runner.LaunchGateRefused: launch gate REFUSES to start a map: ...` survives atexit lines and classifies in `invalid_class.classify` as `("DELIVERY", "launch_gate_missing_type")`), rather than `Traceback (most recent call last):`. A `REFUSED` line before any traceback still wins, and a truncated traceback with no closing exception line falls back to `Traceback (most recent call last):`.
