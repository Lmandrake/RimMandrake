# BOUNDARY: a bridge call that waits on the game's own wall budget is not cut by the client first

Code: `src/RimMandrake/Utils/rimbridge_client.py` (`SERVER_WAITS`, `server_wait_s`, the stretch and the deadline clamp in
`RimBridge._call_one`, the `jawa/pawn_need` line of `RimBridge.looks_read_only`). Tests:
`src/RimMandrake/Utils/selftest_rimbridge_server_wait.py`.

Item: `HARNESS_REPAIR_CAUSE_DE655A6A`. Evidence: testq job `J20261210T214537Z-095b45` (Pyrelands, burn_line) lost its
whole sheet. Its `jawa/order_pawn` call passed `timeoutSeconds=50`, and the client cut the call at its own 30 s socket
timeout. The cut call kept an UNKNOWN outcome, so the client refused every later call, the pure read
`jawa/pawn_need action=list` included. That refusal raised out of the chain, and modcheck wrote no sheet.

## ACCEPTS

- **a-waiting-tool.** A call to a tool in `SERVER_WAITS`, with its wait parameter given as a positive int or left out
  (the C# default then holds).
- **a-kill-deadline.** `RIMBRIDGE_CALL_DEADLINE` set or unset, as `selftest_rimbridge_deadline_clamp.py` already covers.

## DOES NOT SURVIVE

- **a-new-waiting-tool-elsewhere.** A C# tool that waits on a parameter with another name than `timeoutSeconds` or
  `timeoutMs`, or on a wait that its signature does not show. The table test does not see such a tool.
- **slow-work-after-the-wait.** A limit that would cut the wait is raised to the wait plus one more call limit, not plus the
  connect timeout (`selftest_rimbridge_call_limit.py`). The default limit (`time_budget.BRIDGE_CALL_S`, 900 s) already covers
  every table wait (the longest is 300 s) with 600 s or more after it.
- **jawa-safe-advance.** Its start wait keeps its own rule (stretched only when `timeoutMs` is given).

## PROMISES (each one is owed a test of the same name)

- **the-call-covers-the-servers-own-wait.** For a tool in `SERVER_WAITS`, the call's socket timeout is at least the
  server's wait (given, or the C# default, capped at the server's own cap) plus the connect timeout, and a raised call has the client's own call limit after the wait. The client's
  timeout comes back after the call.
- **a-short-server-wait-never-shrinks-the-call.** A shorter server wait, or a tool not in the table, leaves the
  client's timeout as it was.
- **the-deadline-clamps-the-server-wait-with-the-call.** When `RIMBRIDGE_CALL_DEADLINE` clamps the call, the client also
  sends a wait parameter that ends before the clamped call ends, so the game gives up first.
- **the-wait-table-matches-the-csharp-tools.** Every C# `[Tool]` that takes `int timeoutSeconds` or `int timeoutMs`
  (except `jawa/safe_advance`) is in `SERVER_WAITS` with its C# default, and the table holds no other tool.
- **a-pawn-need-list-is-a-read.** `jawa/pawn_need` with `action` `list` or no action reads as read-only. With `need` or
  `thought`, the call still reads as a mutation.

## LIMITS

- The stretch has no limit of its own: the server's cap (300 s for `timeoutSeconds`, 120 s for `artboard_capture`,
  the caller's `timeoutMs` for `run_scenes`) bounds the wait, and `RIMBRIDGE_CALL_DEADLINE` bounds the call.

## OFFLINE SIMULATION: no

Each promise is one decision on one call's parameters. Plain tests with a replaced `_request` decide each promise.
