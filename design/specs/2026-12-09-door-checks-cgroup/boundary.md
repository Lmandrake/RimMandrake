# BOUNDARY: the publish door's checks run in a bounded cgroup slice in place of the load-average cap, Design Version 0.1.0

Code: `src/RimMandrake/Utils/door_cgroup.py` (`probe`, `bounded_info`, `run`, `in_verifier_slice`, `_child_main`),
`src/RimMandrake/Utils/systemd/rm-door-checks.slice`, `src/RimMandrake/Utils/systemd/ops_clocks.json`,
`src/RimMandrake/Utils/publish.py` (`_run_tree_checks`), `src/RimMandrake/Utils/treecheck_slots.py` (`check_slot`),
and `src/RimMandrake/Utils/test_budget.py` (`workers_now`).
Item: `RIMMANDRAKE_BOUND_DOOR_CHECKS_BY_CGROUP_NOT_LOAD_AVERAGE` (plan `design/specs/2026-12-03-publish-gate-cost/03-merged.md` A4),
written 2026-12-09. Each promise has a test of its name in `src/RimMandrake/Utils/selftest_door_cgroup.py`.

Why: on 2026-12-03 on SteveDesktop (8:53–9:07 PM PST), three wide publishes held slots and the load average reached
30.6 on 18 cores while CPU pressure `some avg10` was 4.5 and I/O pressure `some avg10` was 74; one publish's six checks
waited 1,954 s in sum for check slots under the load-average cap. The operating system now bounds the door's own checks
in `rm-door-checks.slice` (`CPUQuota`, `MemoryMax`, `IOWeight`), and each check runs in its own transient scope inside
that slice, in place of the load-average cap on check slots.

## ACCEPTS (the only inputs this is built for)

- **linux-cgroup-v2-user-systemd.** A Linux host with cgroup v2 (`/sys/fs/cgroup/cgroup.controllers`) and a working
  `systemd-run --user --scope` that places scopes inside `rm-door-checks.slice` with numeric `memory.max` and bounded
  `cpu.max`.
- **door-checks-run-through-publish.** Every check launched by `publish._run_tree_checks` outside `rm-verifier.slice`.

## DOES NOT SURVIVE (not promised)

- **hosts-without-cgroup-v2-or-systemd-run.** On macOS, hosts without cgroup v2 or `systemd-run`, when a probe scope
  cannot prove a bounded slice, or when `RM_DOOR_CHECK_NO_CGROUP=1` is set, the door fails closed to uncontained runs
  and keeps the `treecheck_slots.load_cap` load-average cap as its safety net.
- **verifier-checks-in-rm-verifier-slice.** `door_reads_refresh.py` and `tip_check.py` already run inside
  `rm-verifier.slice` (`RM_PUBLISH_CHECK_SLOT_HELD=rm-verifier.slice`); `_run_tree_checks` leaves them in
  `rm-verifier.slice` so they do not consume `rm-door-checks.slice`'s share.
- **hosts-without-delegated-io-controller.** `rm-door-checks.slice` sets `IOAccounting=yes` and `IOWeight=50`; when the
  user manager does not yet delegate the `io` controller, systemd accepts the slice without error and enforces `CPUQuota`
  and `MemoryMax`, and `IOWeight` takes effect automatically once `io` is delegated.

## PROMISES (each one is owed a test of the same name)

- **slice-defines-cpu-memory-and-io-bounds.** `src/RimMandrake/Utils/systemd/rm-door-checks.slice` sets `CPUQuota`,
  `MemoryAccounting=yes`, `MemoryMax`, `IOAccounting=yes` and `IOWeight`, and `ops_clocks.json` classifies
  `rm-door-checks` under `outside`.
- **checks-run-at-checks-n-over-planted-load-average.** Under a planted load average over both the launch line and the
  alarm line with processors idle, a publish's checks run at `checks_n()` at once (including `checks_n()` above 6) and
  each check runs inside the bounded slice.
- **check-past-slice-memory-is-contained-unmeasured-and-others-go-on.** A check that spawns children past its slice's
  memory is contained by the kernel (OOM-killed, its surviving children reaped, read as `UNMEASURED`, never refused as
  red — even if the check catches its child's death and exits non-zero), while sibling checks in the same publish run
  to completion and go green.
- **real-red-check-still-refuses-inside-slice.** A check that fails normally (non-zero exit with no cgroup OOM kill)
  inside the slice still refuses the publish.
- **door-reads-hook-is-clean-inside-slice.** Running a pipeline check inside the slice records the check's own file
  reads through `door_reads_hook` without polluting the record with `door_cgroup.py`.
- **hung-check-reaps-its-entire-cgroup.** A check that spawns a detached descendant and hits its timeout has its whole
  scope killed via `cgroup.kill`, leaves no live descendant, and reads `UNMEASURED`.
- **unbounded-fallback-uses-load-cap-and-verifier-stays-in-its-slice.** With `RM_DOOR_CHECK_NO_CGROUP=1` or a failed
  probe, `bounded_info` returns `(None, why)`, `_run_tree_checks` falls back to `treecheck_slots.load_cap`, and
  `test_budget.workers_now` applies `load_cap`; when bounded, `workers_now` ignores `load_cap`; inside
  `rm-verifier.slice`, `in_verifier_slice` returns True so verifier checks stay in their own slice.

## LIMITS

- **`rm-door-checks.slice` `CPUQuota=700%`**: danger=unbounded door checks take processors from live games and runs
  (Archmagi 2026-11-29: load 47 under 3 publishes on 14 cores); evidence=`checks_n()` is half the cores (7 on Archmagi's
  14 cores, 9 on SteveDesktop's 18 cores), so 700% keeps half of Archmagi (39% of SteveDesktop) for the rest of the
  machine.
- **`rm-door-checks.slice` `MemoryMax=8G`, `MemorySwapMax=1G`, per-check `PER_CHECK_MEMORY_MAX=2G` with
  `MemorySwapMax=0`**: danger=runaway checks or their children exhaust VM memory (Archmagi 2026-11-29: ENOMEM);
  evidence=largest of 33 selftest processes measured 275 MiB (Archmagi 2026-12-02 5:48 PM PST); per-check 2 GiB (clamped
  to the slice's `memory.max`) is >7x the largest check, and 8 GiB holds concurrent checks while isolating a single
  runaway check without killing siblings.
- **`rm-door-checks.slice` `IOWeight=50`**: danger=door checks saturate shared disk I/O beside live runs and games
  (2026-11-24 SteveDesktop 100% busy; 2026-12-03 I/O pressure `some avg10` 74); evidence=50 against default 100 yields
  I/O priority to games and runs when the `io` controller is active.

## Offline simulation

Yes: `selftest_door_cgroup.py` exercises real `systemd-run --user --scope` containment on a temporary throwaway slice
(`rm-probe-door-*.slice`) and planted load averages in fixture repos without touching live games or live publishes.
