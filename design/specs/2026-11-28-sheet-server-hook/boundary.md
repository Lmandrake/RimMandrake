# BOUNDARY: the hook refuses a review-sheet server started outside serve_gated.py, Design Version 0.1.0

Code: `.claude/hooks/block_hand_edited_sheet.py`, its server-start check (`SERVER`, `PROSE_ARG` and the `run_segs` test in
`refused`). Item: `RIMMANDRAKE_SERVE_HELPER_SHEETS_OFF_POOL_CLONES_TWO_PINNED_TODAY`. Written 2026-11-28. Each promise
has a test of its name in `.claude/hooks/selftest_block_sheet_server_start.py`. The check keeps no state, so the page has
no LIFE CYCLES. The rest of the hook (hand edits, copies, game-art content) is tested by
`.claude/hooks/selftest_block_hand_edited_sheet.py` and is not on this page.

## ACCEPTS (the only inputs the check is built for)

- **a-bash-command.** The `command` of a Bash tool call, split into segments at `&&`, `||`, `;` and new lines.

## DOES NOT SURVIVE (not promised)

- **a-start-hidden-in-prose.** A server started from inside the quoted value of a long option or of `-m` (for example
  `--cmd "python3 serve_sheet.py ..."`) is not seen: such a value is read as prose.
- **a-start-through-indirection.** A start through a variable, an alias or a script that names the server is not seen.

## PROMISES (each one is owed a test of the same name)

- **a-direct-server-start-is-refused.** A segment that runs `serve_sheet.py`, directly or under `systemd-run`, is refused.
- **a-start-inside-bash-c-is-refused.** `bash -c "... serve_sheet.py ..."` is refused: the value of `-c` is not prose.
- **a-start-after-a-prose-segment-is-refused.** A `;` inside quoted prose does not hide a start in a later segment.
- **the-name-in-prose-starts-nothing.** The server's name in the quoted value of a long option (a ledger `--text`,
  `--why`, `--evidence`) or of `-m` (a commit message) is allowed.
- **read-only-and-gated-starts-pass.** `--status`, `--selftest` and `--help` starts, and any start through
  `serve_gated.py`, are allowed.
