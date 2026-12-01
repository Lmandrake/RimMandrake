# Boundary: the guard that keeps the retired name out of live things

Item `RIMMANDRAKE_RETIRE_RELENTLESS_NAMES_RENAME_LIVE_ONES_TO_MODERN_PIPELINES`. Result page:
`design/specs/2026-11-30-relentless-names-gone/one_page.md` (the path the item names; a dated record).

Code: `src/RimMandrake/rimflow/selftest_retired_word_gone.py` (the tree half, a whole-tree check at `./publish`) and
`src/RimMandrake/Utils/retired_loops_check.py` (the host half, an arm of `deadman_check.py`, every 15 min).

## What it accepts

- The tree half reads `git ls-files` of its own checkout and the bytes of each file in scope: `src/`, `.claude/`,
  `skills/` (not `skills/*/references/`), `infrastructure/agents/`, `infrastructure/stevedesktop/`, and the root files.
- History is out of scope: `design/`, `infrastructure/state/`, `conversations/`, `Transient/`, `infrastructure/bundles/`,
  `tickets/`, skill references. Recorded data is out of scope: `*.jsonl`, `*.log`, `*_corpus.json`, `testdata/`,
  `modledger_readings/`, `art_source/`, recorded proof outputs, mod `Defs/`, `Languages/`, `About/`.
- An item name (`ITEM_ID`, three or more upper-case parts) is never a hit: item names are never renamed.
- The host half reads `systemctl --user list-unit-files`, `list-units --all`, `ps -eo pid,args`, and whether each path in
  `GONE_PATHS` exists.

## What it promises

- P1. A tracked live path whose name says the word is red.
- P2. In Python, an identifier, or a string that is not a docstring, that says the word is red. In a test file, only an
  identifier is red (a test's strings may replay recorded history). Comments and docstrings are never red.
- P3. In a JSON setting, a key or a string value that says the word is red, except under a key that starts `_`.
- P4. In a shell, PowerShell, unit or list file, a line that is not a comment and says the word is red.
- P5. In a live instruction file (`.md` in scope), a line that says the word and does not say the thing is past
  (`era_text.PAST`) is red.
- P6. Each ALLOW row lets exactly the hits it names pass, and has a reason. A row that matches nothing is red.
- P7. The checker proves itself first: nine probes plant each kind of remnant (red) and each kind of history (green).
  A failed probe makes the verdict FAIL, never PASS.
- P8. Nothing read is "could not look": `git ls-files` failing, or no file read, exits 2.
- P9. The host half alarms on any `rm-relentless*` unit file or mask in any state but `transient`, on a loaded one, and
  on any path of `GONE_PATHS` that exists. A run's transient unit whose item name holds the word is no alarm.

Tests of the same names: the probes in `selftest_retired_word_gone.py` (P1 to P8) and cases 5e, 5f and 5g of
`src/RimMandrake/Utils/selftest_retired_loops_check.py` (P9).

## Failures it does not survive

- A word inside a comment or docstring passes on purpose (provenance). A reader that prints its own docstring as help
  text can still show the word.
- A string built at run time from parts (`"relent" + "less"`) passes.
- A JSON value under a key named `why` or `doc` without the `_` prefix is read as a setting (P3).
- The host half reads Archmagi only. SteveDesktop's link was deleted by hand on 2026-11-30, and nothing rechecks it.

## Offline simulation: yes or no, and why

No. The tree half is itself offline and deterministic over the checkout; the host half's `judge` is pure and its test
feeds it fake systemd and ps text.
