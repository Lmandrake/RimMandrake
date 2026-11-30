# RIMMANDRAKE_CLAIM_ALARM_AT_ONCE_LANE_FIXED_IT_TWICE

Two programs work one nightly red, and the second does not see the first. On 2026-11-30 the ticket lane launched a
fixer on an alarm ticket that an Operations run had fixed and closed four minutes before. The fixer changed no code.
Cost: one Opus run of 452 s.

## spec

What happened, from the ledger of `SELFTEST_FIX_SCENARIOS_MAP_JJBZ` (all MEASURED, times UTC, 2026-11-30):

- 12:13:47 the nightly red reopened the alarm ticket; 12:14:01 it was raised to the BENCH queue.
- The Operations run `rm-role-operations-1796042361` fixed the test in its role clone: commit `91318e5bc57f` at
  12:51:42, `verify` at 12:56:44, `close` at 12:56:51.
- That run wrote no `start` on the ticket. Its ledger events reached origin only at 13:01:31 (commit `506cec2415`,
  "ledger: BENCH role run (role clone Operations)").
- 13:00:22 the ticket lane launched `rm-detached-bench-selftest-fix-scenarios-map-jjbz-1796043622` on the same ticket.
  Origin still showed the ticket open, with no worker on it.
- 13:08:04 that run ended: the test was green, the ticket was closed, no code changed.

The outcome that the fix must give: when a role run works an alarm ticket, the ticket lane and `red_dispatch.py` start
no second run on that ticket. Two ways are known; the worker picks one, or a better one:

- the role run writes its `start` on the ticket and lands that one event on origin at once, before it works; or
- the lane reads, at launch, whether a live role run works the ticket (the Dispatcher knows each live role run).

Also check the fix of the same night for a sibling case, `8f53feb940` (a lapsed claim started a second build), and reuse
its mechanism if it fits.

The two tests of `CLAUDE.md` §Touching code has a cost: test 1 holds, because a failure happened in ordinary operation
(each nightly red goes to an Operations alarm run and to the lane). Test 2: the Conductor window writes no code, so the
fix goes to a worker.

## verify

Acceptance test: none at filing. Reason: the Conductor window writes no code and no test (`roles/conductor.md`, "You
do not do the work"). The worker writes the test first and sees it red on the base:

- a tick of the lane (fake clock, fixture ledger) with an alarm ticket that a live role run works launches no fixer on
  that ticket; on the base it launches one;
- a planted fault (the role run's claim removed) makes the test launch the fixer again.

## criteria

- The new test is red on the parent commit and green on the fix.
- The boundary page of the changed file carries the promise, with a test of the same name.
- `./publish` prints PUBLISHED, and the fresh reader of the fix is filed (`fresh_reader.py file`).
- Level that is enough: the one case above. Do not hunt other races.
