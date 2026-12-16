# Whole waste read: waiting_starts.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 65.
Read all 519 lines (26,829 bytes) at origin/main `1298577f46c8ac8249eb7df140c7510c7d7f8f49` on 2026-12-16
by detached worker w3 on the Work Desktop. Source SHA256 before: `51c917e28d4f826bf08ec999d0720aa44f81f9c28e2cf323791980649f7c58c8`;
after the repair: `61f2b8157a9dd212cd7ede75233f109e9a1f03220e728524e90090d7c8786b0a`.

## Before the read

The file exists; its newest commit was `f7eb76c3a8`. No `reads/` report or clean `code_review` record dated after
2026-12-11 covers it. The two flags (`flags/BENCH.jsonl`, 2026-12-10; `flags/BENCH_FRESH_READER.jsonl`, 2026-12-12)
remain debt; this waste read neither clears them nor declares the file CLEAN.

## Recurring callers

- `rm-list-dispatch.timer` (every 10 min) runs `work_router.py plan --admit` (`list_dispatch.py:882`), which calls
  `admit()` (`work_router.py:2222`) on each tick, dry or applied, unless `router_child_idle` skips the child.
- Each routed start calls `admit()` (`work_router.py:2134`) when the rule is on; `route_journal.record_start` calls
  `started()` on each start; `route_journal.record_end`, `run_void.py:547`, `codex_lane.py:1611` and
  `outside_reviewer_keeper.py:684` call `freeze_cause`/`journal_end`/`ended`/`restart_frozen` on each end.
- `maturation_now.py:1682` reads `status_line()` on each page build.

## Measured live state

Read over Tailscale on Archmagi at about 07:45 PST 2026-12-16: `/mnt/d/ClaudeWork/rimmandrake/dispatcher/waiting_starts.json`
is 65,871 bytes, last written 07:36 today. `policy()` there reads `{'enabled': False}`. It holds `waiting` 22,
`running` 17, `granted` 27, `frozen` 0, `lost` 0, `events` 0.

## Findings

- **The rule-off admission rewrites the whole state with nothing to do, wasteful, fixed.** With the rule off,
  `admit()` took the lock, read the file and saved it back whenever the file existed, although `maintain()` can act
  only on a frozen unit. On a copy of the live file, 50 calls made 1.0 write per call (~1.05 ms each) and moved the
  file's mtime with equal content; after the repair, 0 writes per call (~0.28 ms) and the mtime did not move. This
  also stops the dry list-dispatch tick from writing this file when nothing is frozen, which is part of the
  `a-dry-tick-writes-nothing` breach listed in `list_dispatch.md` (the `--admit` flag on dry ticks stays that file's
  finding). The off path with a frozen unit still thaws it (`t_switch_off_is_unchanged` green).
- **`plan()` projected each offer twice, wasteful, fixed.** `ordered=[dict(project(o,snap),**rank(project(o,snap),snap))…]`
  called `project` 6 times for 3 offers; now 3, same rows and order. Paid on each rule-on plan or admission.
- **Granted and running rows that no caller removes, unbounded-growth, listed.** All 27 `granted`, 17 `running` and
  22 `waiting` rows on the live file are 131–140 h old (the rule was on around 2026-12-10/11). None of the 17 running
  units is known to `systemctl --user list-units --all` on Archmagi (0 of 17). With the rule off, `started()`
  returns early (L412) and `route_journal.record_end` calls `journal_end` only when the rule is on, so these rows are
  never removed; with the rule on, a granted row whose start never journals also stays for ever, and each admission
  reads and rewrites them all. The rows hold 27,722 + 14,302 + 23,767 bytes of the 65,871. Growth while off: zero
  (no writer adds rows). Smallest change: drop a `running` row whose unit systemd no longer knows and a `granted` row
  older than its start's launch window, at admission. Not made: it changes what a shared store holds for
  `run_alive.py`, `freeze_cause` and the router, and needs a rule for when a grant is abandoned (no invented age limit).
- **`events` list appended with no trim, unbounded-growth, polish.** `maintain` and `_thaw_before_forget` append
  one event per freeze/thaw/keep and nothing trims it; the file is read whole on every call. Live count: 0 events,
  so no measured growth; listed only so a rule-on period is measured.

No dead-code, duplicate-decider or stale-requirement finding met the evidence bar. `read()` is called up to twice
in `transaction` + the new off-path check only when a frozen unit exists (rare; not measured).

## Tests

Before: `python3 src/RimMandrake/rimflow/selftest_waiting_starts.py` PASS: 28. The new
`t_switch_off_writes_nothing_without_a_freeze` failed on the old code (one `save` call with unchanged content) and
passes on the new; it also checks one projection per offer. After: PASS: 29. Also green after:
`selftest_visit_fix_reads.py`, `selftest_run_alive.py`, `selftest_provider_order_leaves_out_provider.py`.
`selftest_codex_lane.py` fails with the same single failure on unchanged origin/main and on the repair
(`t_a_whole_runs_clone_returns_with_its_work_saved`: no `/proc/self/cgroup` on macOS): pre-existing, platform.

## NOT READ

The rule-on cost of a real admission tick on Archmagi (needs the rule on; COULD NOT LOOK). The CPU of `plan()` over
the live 22 waiting rows with a real `route`. `systemctl` freeze/thaw effects (no systemd on macOS). How often the
dry tick actually reached `admit()` versus `router_child_idle` skipping it (journal not read).
