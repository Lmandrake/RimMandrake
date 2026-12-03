# Polish for the messenger window

One line per claim, beside `boundary.md`. The next Work Bundle that changes a named file takes its line and removes it.

- `src/RimMandrake/rimflow/messenger.py` (`install-home`): the first window of a new home waits at the folder trust
  dialog and never registers with Remote Control. risk: on a new machine or after the home folder is deleted, the
  owner opens the MESSENGER tile and no session appears on his phone (seen live 2026-12-03 1:20 PM PST: no session for
  15 minutes; the Conductor wrote `hasTrustDialogAccepted` for `/mnt/d/ClaudeWork/rimmandrake/messenger` into
  `~/.claude.json` by hand and opened a second tab, which registered). The change: `install-home` writes that trust
  entry before the first launch.
