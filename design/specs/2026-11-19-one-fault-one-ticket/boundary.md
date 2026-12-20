# BOUNDARY: the dead-man sweep files one ticket per fault, Design Version 0.1.0

Code: `src/RimMandrake/Utils/deadman_check.py`, the part that turns one pass's broken promises into filings:
`cause_key`, `cause_id`, `arm_id`, `host_id`, `hosts_of` (with `shared_hosts`, which it calls) and the filing loop of `sweep`. Item:
`RIMMANDRAKE_KEY_AUTO_FILERS_ONE_FAULT_ONE_TICKET` (owner by card 2026-11-19, "One fault, one ticket"), written
2026-11-19. The census of every program that files tickets on its own, and why this is the one changed:
`census.md` beside this page. Each promise has a test of its name in
`src/RimMandrake/Utils/selftest_deadman_check.py`. Each test except `a-lone-fault-keeps-its-own-ticket` (a must-stay-green
guard) was seen red on the code before this item. Seven planted faults in the code each turn at least one test red.

Why: on 2026-11-08 one moved settings path made 23 hooks read "hook X is not wired in <settings>", and the sweep filed 23
LIVE_RESTORE_* tickets in 30 minutes. One timer stopped under 45 fixes reopened 45 items
(RIMMANDRAKE_CHARGE_SHARED_OUTAGE_ONCE_FORTY_FIVE_DEATHS).

## ACCEPTS (the only inputs the filing is built for)

- **one-pass-of-rows.** The rows of one sweep pass: `{"item", "line", "why"}`, where `line` is a `live_line` promise
  (`unit=` / `hook=` / `role=` subject) or None (an arm), and `why` is the checker's reason, or None when the promise is kept.
- **the-ledger-items.** `items`, the ledger's replayed items. They are read for state (retired or not), `live_broken` and
  `live_repeats`.

## DOES NOT SURVIVE (not promised)

- **two-faults-that-read-alike.** Two independent faults whose reasons are the same once each subject's own name and
  every digit are masked are filed as one cause ticket. The merge is bounded: the ticket names every member. When the
  group falls to one member, that member files its own ticket and the cause ticket is put back.
- **a-reason-that-names-another-subject.** Only the row's own subject name is masked. A reason that names a different
  unit (or a path with a changing name) makes a different key, so that one fault can still file two tickets.
- **a-same-subject-host-off-the-baseline.** A same-subject host (`shared_hosts`) that is not itself a baseline promise
  and was filed before this item has no marker, so it is not put back when its outage ends.
- **phone-pushes.** `phone()` still pushes once per phone-worthy broken row, not once per cause. Its route is off
  (Todoist retired, 2026-11-19).

## PROMISES (each one is owed a test of the same name)

- **one-cause-files-one-ticket.** Two or more promises with different subjects that break in one pass for one reason
  (same `cause_key`) file one ticket, `LIVE_RESTORE_CAUSE_<8 hex>`. Its reading names every member's item.
- **a-repeat-reopens-the-same-ticket.** The same cause in a later pass, with its members in any order, reopens that same
  id. It does not spawn. While the ticket is still broken, the cause files nothing more.
- **two-causes-stay-two-tickets.** Different reasons make different keys and different tickets. A hook and a timer with
  the same words are two kinds, so they make two tickets.
- **a-lone-fault-keeps-its-own-ticket.** A promise broken for a reason that no other promise in the pass shares files
  under its own id (`item_id` or its ledger item), as before this item.
- **members-file-no-ticket-of-their-own.** A member of a shared outage spawns, reopens and raises nothing of its own.
  This covers one subject under many fixes, and one cause across subjects. Only the host is filed.
- **the-cause-ticket-is-put-back-when-the-cause-clears.** A broken host (its reading starts `shared outage of `) that
  holds no member this pass is read `kept`. When one member is left broken, that member files its own ticket in the
  same pass.
- **a-retired-cause-ticket-gets-a-successor.** A dropped or superseded cause ticket is never reopened. The key's next
  generation id is filed, and is that cause's ticket from then on.
- **no-filing-lands-on-a-retired-item.** No reading of a pass is filed onto a dropped or superseded item, by any road:
  an arm, a baseline line, a ledger promise, a cause host or a same-subject host. An arm whose fixed id
  `LIVE_RESTORE_<ARM>` is retired files the arm's next generation id (`arm_id`), spawned once, and that id is the arm's
  ticket from then on. A same-subject host whose fixed id is retired gives way to its next generation (`host_id`) the
  same way (`LIVE_RESTORE_RM_OPS_WATCH`, dropped while 30 swept promises named its timer, 2026-11-27). Why: the ledger
  refuses a write onto a retired item, the refusal made `rm-deadman.service` exit 1, and TIMER_FAILED rang for a sweep
  that worked (`LIVE_RESTORE_UNITS` and `LIVE_RESTORE_OPS_WATCH`, 2026-11-25 and 2026-11-26; OPS_TIMER_REPAIR_PRXC_XKGA).
- **cause-ids-are-item-names.** A cause id passes `model.mint_problems`, so `rimflow spawn` takes it.
- **a-stale-reading-is-no-restart-wait.** `just_restarted` (called by `real_check`) excuses a broken promise as the wait
  for a timer's first run after a restart only when the promise's reading was still within its max_age at the moment of
  that restart. A reading that was already older than its max_age when the timer restarted is broken, however often the
  timer restarts. Why: on 2026-11-28 `testq-tick.timer` restarted every 0.5 to 4 h, and the promise on
  `steve_both_busy.json` (max_age 6 h, last written 02:44 AM PST) read kept in every sweep for about 14 h, so no ticket
  reopened (RIMMANDRAKE_GRILL_OPERATIONS_SEVEN_DAYS_MISSES_AND_FALSE_ALARMS). This promise also covers `just_restarted`,
  which is outside the filing part named at the top of this page.
- **a-timer-awaiting-its-first-firing-after-boot-waits.** A boot wipes the last firing of a timer that is not
  Persistent. For a promise with no reading whose timer has no last firing, `just_restarted` excuses the promise only
  while the timer started within one max_age of now. A timer that started longer ago and never fired is broken, and a
  start that cannot be read or is dated in the future excuses nothing. Why: on 2026-12-04 Archmagi booted at 04:30 AM
  PST, and the 04:48 sweep read `rm-clone-return.timer` (OnBootSec=25min) as "has no last firing" and reopened
  RIMMANDRAKE_SWEEP_DEAD_RUN_CLONES_FINISH_NEVER_RAN, 8 min before the timer's first firing.
- **windows-and-wsl-paths-group-into-one-outage.** `shared_hosts` and `cause_key` normalize Windows drive paths
  (`D:\a\b`, `d:/a/b`) in broken reasons to their WSL mount form (`/mnt/d/a/b`, via `live_line.local_path`) before
  grouping, while leaving different files and URL schemes distinct. Why: on 2026-12-06T07:18-07:19Z,
  `rm-maturation-dispatch.timer`'s `reading.json` went 2800 s stale; 22 promises written with `/mnt/d/...` grouped into
  `LIVE_RESTORE_RM_MATURATION_DISPATCH`, while `RIMMANDRAKE_AUTOMATE_MATURATION_HAND_STEPS_MODS_SAT_WAITING` used
  `D:\...` for the same file and reopened alone as a separate death.
- **deployed-fix-checks-runner-overlay-pointer.** `deployed_fix` (called by `_confirmed_failures` in `sweep`) checks
  whether a closed fix `sha` is an ancestor of the runner clone's running code commit
  (`verified_pointer.running_code_ref`), not `HEAD`. When a runner clone (`rm.runsVerified=true`) holds an older
  verified-pointer overlay behind `HEAD`, `deployed_fix` returns `False` for commits after the overlay pointer so
  `sweep` keeps the item pending and never reopens it; once the overlay pointer includes `sha` (or on a non-runner
  clone), `deployed_fix` returns `True`. An unreadable overlay in a runner clone returns `False`. Why: on 2026-12-09,
  `RIMMANDRAKE_SET_LIVE_RUN_COUNT_FROM_SUPPLY_AND_DEMAND` closed at `793013eb2b2d` while `/home/mandrake/rm/dispatch`
  ran the `3a323b5fe64d` overlay; `deployed_fix` checked `HEAD`, falsely read the fix as deployed, and reopened the
  item at 09:48 PST.
- **an-item-with-two-promises-gets-one-verdict.** An item can hold several promises in one pass (its own `live` line and
  an arm's ticket, as `arm_id` names it). The filing loop of `sweep` gives it one verdict: `broken` while any of its
  promises is broken, its detail naming every broken one, and `kept` only when all are kept. Why: on 2026-12-19 16:03
  PST `LIVE_RESTORE_UNITS_5B47353D` read kept on both its promises, the pass wrote `kept` twice, the ledger refused the
  second ("no outage for `kept` to end") and `rm-deadman.service` exited 1; a `kept` from one promise could also end
  the outage while the other was still broken.
