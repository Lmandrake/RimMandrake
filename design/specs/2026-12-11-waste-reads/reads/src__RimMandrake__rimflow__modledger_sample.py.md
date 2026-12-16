# waste read 339 (light): src/RimMandrake/rimflow/modledger_sample.py

- source sha256: `4550bdce9a7636c5995b87550075c8fbab44f1c56586094f17d1cf9382d0bbbe`
- origin/main sha: `97eed9fe3354204976ef84e7fb91d0a9543a5fe2`
- light pass (owner card 2026-12-16: finish at lower cost); no recurring caller: checked
  `src/RimMandrake/Utils/systemd`, `infrastructure/*/`, `.claude/settings.json` (no hit) and
  `grep -rn modledger_sample` repo-wide. Only hit beyond this file and the ledger shard/census
  entries is `selftest_modledger_backfill.py:807-810`, an acceptance script (`SMP.draw(...)`) —
  not a recurring caller, noted and not blocking.

## Findings

- No dead code found: every import (`argparse`, `json`, `os`, `random`, `subprocess`, `sys`, `M`)
  is used; every `draw()` and `main()` parameter and every argparse flag (`--mod`, `--seed`,
  `--out`, `--n`, `--round`, `--root`) is read. No unused function, constant, or branch.
- Nothing to fix. No polish items beyond what the existing census/selftest already track
  (`time_budgets.json`'s 60s subprocess timeout, already on the standing census).

## Tests

- Not run: no change made (dead-code-only fix rule; nothing qualified).

## NOT READ

- `modledger.py`, `modledger_reader.py`, `modledger_backfill.py` (imported/related modules) —
  out of scope for this single-file light pass.
