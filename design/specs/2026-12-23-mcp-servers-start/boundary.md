# BOUNDARY: every MCP server of `.mcp.json` starts where runs start, Design Version 0.1.0

Code: `src/RimMandrake/Utils/mcp_start_check.py`, and in `src/RimMandrake/Utils/deadman_check.py` the call of
`mcp_start_check.arm()` and the arm list of `phone_worthy`. Item:
`RIMMANDRAKE_START_RIMSAGE_SOURCE_READERS_ON_GUARDIAN`. Tests: `src/RimMandrake/Utils/selftest_mcp_start_check.py`.

The danger guarded: a run starts on a machine where a server of `.mcp.json` cannot start, goes on without the RimWorld
source search, and nothing says so (Guardian held no bun and no checkout on 2026-12-23; four designers reported it).

## ACCEPTS

- **a-config.** A `.mcp.json`. Only its stdio servers are started (an `http` server is not of one machine). `${VAR}` and
  `${VAR:-default}` expand from the environment of the machine that starts the server.
- **the-machines.** Archmagi and Guardian (`live_line.HOSTS`): the two machines where runs start.

## DOES NOT SURVIVE

- **a-run-that-reads-another-config.** A HanSolo run reads its own `.mcp.json`; the check reads the repo's. The command of
  `rimsage17` is the same in both.
- **a-server-that-answers-wrongly.** One `search_source` query is asked of a server that offers it. The other tools are
  only listed.

## PROMISES (each one has a test of the same name)

- **a-server-that-cannot-start-is-named.** A missing program or script, a server that exits or stays silent, and a
  search that fails are each a fault naming the server and the machine.
- **a-working-server-is-no-fault.** Every server answers on every machine: the arm reads kept.
- **an-unread-machine-is-neither.** A machine that could not be reached is UNREAD: with no fault elsewhere the arm is
  left out of the pass, so no open ticket is closed and none is filed.
- **the-reading-is-written.** Each pass writes `ops_watch/mcp_servers.json` with one answer for each machine.
