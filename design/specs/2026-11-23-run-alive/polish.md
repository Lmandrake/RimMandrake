# Polish of run_alive (a record; nobody fixes these lines)

From the one fresh reader, 2026-11-23. The reader found nothing significant.

- `run_alive.facts`: `START_S` covers a unit that is up. A record under 120 s old whose unit has not started reads
  `gone` for one look; nothing is lost.
- `run_alive.facts`: `at` is stamped before the clone is cut; about 1% of launches pass `START_S` before Claude is up.
- `spend_talk.strip` lets "You've hit your weekly limit" through and keeps "needs 5 dollars of budget" (older than this page).
- `run_alive.fence_check` reads only the DISPATCH shard of origin: a rival that wrote lines and was then revoked reads void.
- `run_alive.last_message`: a resumed run that dies before it speaks shows the earlier session's message.
- `run_alive.commits_of`: another seat's commit that names the item counts as the run's.
- src/RimMandrake/rimflow/run_alive.py: CMD_S is 300 s in the code and 120 s in the page's LIMITS; facts() tells a remote run by socket.gethostname() alone while relay_host_ends() honours RM_HOST first.

- design/specs/2026-11-23-run-alive/boundary.md: promise a-lane-hang-ends-only-a-windows-child-that-never-ran still says "On NO SIGN OF WORK", while LIMITS and code end it at NEVER_RAN_AGE_S (996 s).
