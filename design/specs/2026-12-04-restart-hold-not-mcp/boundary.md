# BOUNDARY: an MCP server of a window never holds its restart, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/seat_restart.py` (`background_commands`, `_bash_tool_env`, `background_holds`,
`_why_counts`, `_cmdline`).
Test: `src/RimMandrake/rimflow/selftest_restart_hold_not_mcp.py`.
Item: `RIMMANDRAKE_FIX_RESTART_HOLD_COUNTS_MCP_SERVERS_AS_COMMANDS`. Evidence: on 2026-12-04 the two RimSage
`stdio.ts` MCP servers of the Conductor window held its restart for over 3 hours, read as background commands.

## ACCEPTS

- A window pid and a process table (`/proc`, or a fake root in the test). A child of the window is read by its
  `stat` (parent pid), `cmdline` and `environ`.

## PROMISES

- **mcp-server-never-holds-a-restart.** A child whose environ carries `CLAUDE_CODE_LAUNCHED_BY_SESSION_IDS` and no
  `CLAUDE_PID` is an MCP server of the window, and never holds a restart, though it carries `CLAUDE_CODE_SHELL`.
  A child that carries `CLAUDE_PID`, or that sources a shell snapshot, still holds, as before. Both MCP marks must read
  MCP to drop a child, so a harness change to either mark keeps the hold.
- **hold-line-names-command-and-why.** The reason line of a held restart names each command (a shell by its `-c` body,
  an exec'd command by its whole argv) and the marker that made it count.
- **hold-line-is-short.** The line goes into the window on each prompt while the hold stands, so each command is cut
  to its first 160 characters (`CMD_CUT`, with `…`) and the reason is one short clause. The cut line still names the
  pid, the head of the command and why it counts. MEASURED 2026-12-04: the window 2416c2f1 took a 1,137-character
  hold line on 12 prompts; the parent code makes an 826-character line for one log watcher, this code 251.

## DOES NOT SURVIVE

- A harness version that gives a Bash-tool shell the MCP mark and drops `CLAUDE_PID` from it: such a shell that exec'd
  away its snapshot command line would not hold. MEASURED 2026-12-04 on harness 2.1.332: every Bash-tool shell carries
  `CLAUDE_PID`, no MCP server does.
- A window that itself carries `CLAUDE_CODE_SHELL` keeps the command-line marker alone, as before.
