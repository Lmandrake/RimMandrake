# Boundary: the guard that keeps the retired name out of live things

Item `RIMMANDRAKE_RETIRE_RELENTLESS_NAMES_RENAME_LIVE_ONES_TO_MODERN_PIPELINES`. Result page:
`design/specs/2026-11-30-relentless-names-gone/one_page.md` (the path the item names; a dated record).

Code: `src/RimMandrake/rimflow/selftest_retired_word_gone.py`, a whole-tree check at `./publish`
(`src/RimMandrake/Utils/publish_tree_checks.json`). Tests: the `t_` functions in the same file, run by its `main()`
before it reads the tree. A failed test makes the verdict FAIL, never PASS.

## ACCEPTS

- **its-own-checkout.** `git ls-files` of the checkout the file sits in, and the bytes of each file in scope: `src/`,
  `.claude/`, `skills/` (not `skills/*/references/`), `infrastructure/agents/`, `infrastructure/stevedesktop/`, and
  the root files. A live settings file is read as its test fixture (`settings_source.settings_path`).
- **history-out-of-scope.** `design/`, `infrastructure/state/`, `conversations/`, `Transient/`, `infrastructure/bundles/`,
  `tickets/` and skill references are history. `*.jsonl`, `*.log`, `*_corpus.json`, `testdata/`, `modledger_readings/`,
  `art_source/`, recorded proof outputs and mod `Defs/`, `Languages/`, `About/` are recorded data or mod content.
- **item-names-kept.** An item name (three or more upper-case parts joined by `_`) is never a hit: item names are never
  renamed (CLAUDE.md §Queue items are NAMED).

## PROMISES

- **live-path-red.** A tracked live path whose name says the word is red.
- **code-name-and-string-red.** In Python, an identifier, or a string that is not a docstring, that says the word is
  red. In a test file only an identifier is red (a test's strings may replay recorded history).
- **json-setting-red.** In a JSON setting, a key or a string value that says the word is red, except under a key that
  starts `_` (a JSON comment).
- **unit-and-list-line-red.** In a shell, PowerShell, unit or list file, a line that is not a comment and says the word
  is red.
- **instruction-line-red.** In a live instruction file (`.md` in scope), a line that says the word and does not say the
  thing is past (`era_text.PAST`) is red.
- **history-and-comments-green.** A comment, a docstring, an item name, a test's recorded string, a past-tense line,
  history, a JSON comment and mod content are green.
- **allow-row-scoped-and-used.** An ALLOW row lets pass only the hits in its path that hold its text. A row with no
  reason, or one that matches nothing, is red.

## DOES NOT SURVIVE

- **comment-help-text.** A word in a docstring passes on purpose (provenance); a reader that prints its own docstring
  as help text can still show it.
- **built-strings.** A string built at run time from parts passes.
- **doc-keys-without-underscore.** A JSON value under a key such as `why` without the `_` prefix is read as a setting.

## The host half

`src/RimMandrake/Utils/retired_loops_check.py`, an arm of `deadman_check.py` (every 15 min), alarms when any
`rm-relentless*` unit file or mask exists in a state other than `transient`, when one is loaded, or when a path of its
`GONE_PATHS` exists. Its own test is `src/RimMandrake/Utils/selftest_retired_loops_check.py` (cases 5e, 5f, 5g). It
reads Archmagi only; SteveDesktop's link was deleted by hand on 2026-11-30 and nothing rechecks it.

## Offline simulation: yes or no, and why

No. The tree half is itself offline and deterministic over the checkout; the host half's `judge` is pure and its test
feeds it fake systemd and ps text.
