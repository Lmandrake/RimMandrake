# Polish beside design/specs/2026-11-24-treecheck-slots/boundary.md

- src/RimMandrake/Utils/treecheck_slots.py `_live_tickets`: the `except FileNotFoundError` after `_try_lock(p, keep=False)` never fires, because `_try_lock` opens with O_CREAT: a ticket that left the line is made again, probed FREE and removed. Probe the ticket without O_CREAT, or drop the dead branch.
