# RIMMANDRAKE_FIX_RESTART_HOLD_COUNTS_MCP_SERVERS_AS_COMMANDS

Found by the Conductor at its wake of 4:36 AM PST 2026-12-04, from the Conductor log.

## spec
The Conductor window 9ecc6950 stood over its hard context limit (400000 tokens) for more than 4 hours on 2026-12-04.
The seat restart was held the whole time. The log names the holders (lines of 09:22Z, 09:25Z and 12:22Z in
`D:\ClaudeWork\rimmandrake\conductor\log.md`): `background command(s) running: pid 2119462
/home/mandrake/checkout/RimSage16/src/stdio.ts; pid 2119463 /home/mandrake/checkout/RimSage17/src/stdio.ts`.

Those two processes are the RimSage MCP servers of the window. They live as long as the window lives. They are not
background commands of the agent, and they never end. So the restart could never reach a safe boundary. A machine
power-off at 4:29 AM PST ended the window.

The fix: the check that holds a seat restart for a running background command does not count an MCP server process of
the window (a child that the harness started from the MCP configuration). A real background command of the agent still
holds the restart.

Offline simulation: yes. The test gives the real hold check a fake process table.

## verify
The selftest of the seat restart's hold check (find it from `seat_restart.py`), red before the fix.

## criteria
- A process table that holds only the two RimSage `stdio.ts` servers under the window does not hold the restart. Today
  this check is red.
- A process table that holds a real background command of the agent (a `./publish`, a Monitor loop) holds the restart.
- The reason line of a held restart names the command and why it counts.

## refs
file: src/RimMandrake/rimflow/seat_restart.py
