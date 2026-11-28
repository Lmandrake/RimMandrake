# Polish beside the work bundle monitor page

One line per finding. Nothing here is a ticket or owed. The next Work Bundle that changes the named file takes the line.

- `boundary.md` Words "role": the code also reads `RM_CONTROL_STAGE`, `ROLE_MARKS` and `next_act_owner`, which the page does not list.
- `boundary.md` DOES NOT SURVIVE: not handled: in `bundle_commits`, a member unit with no run record stretches the bundle's life to now (0 of 26 units in multi-member bundles lacked a record, 2026-11-28).
- `work_bundle_monitor.py` `closes_index`: risk: a `verify` fail after a close counts as a reopen only with `afterClose` set, but the page says "a `verify` fail after close"; 7 verify fails came within 3 days of a close without the flag (the last 2026-11-05), and are not counted as reopens.
