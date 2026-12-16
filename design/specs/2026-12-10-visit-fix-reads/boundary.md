# Visit fix reads beside the visit

Design: `design/specs/2026-12-10-lean-live-visits/design.md`, Part F.
Code: `src/RimMandrake/rimflow/visit_fix_reads.py`, `src/RimMandrake/rimflow/maturation.py`,
`src/RimMandrake/rimflow/fresh_reader.py`, `src/RimMandrake/rimflow/report_cards.py`,
`src/RimMandrake/rimflow/waiting_starts.py`, `src/RimMandrake/rimflow/work_router.py`, `src/RimMandrake/rimflow/control.py`.
Tests: `src/RimMandrake/rimflow/selftest_visit_fix_reads.py`.

## PROMISES

- **all_recorded_fixes_get_reads.** A row may list earlier fixes in `mod_fixes` beside its deciding `mod_fix`. Every distinct fix gets a read job and holds the pass tag until read; repeated commits get one job. Completion accepts either field. UtilityCreatures visit 1 supplies the recorded multi-fix case.
- **visit_row_queues_independent_read.** Recording a landed mod fix offers its own read through the existing ticket lane. The deterministic ticket has no provider order. The read does not wait for a finished visit or a steward slot. Repeated records retain one job. The row writer starts a plain Python filing helper through the controlled transient-service door and returns while publication is blocked. The independent service is not bound to the visit service and survives its end. A per-visit kernel lock coalesces requests; the helper drains requests received during filing before releasing ownership.
- **paperwork_holds_tag_not_visit.** An owed fresh read of a tested fix leaves the Stage 6 exit met and stays visible as pass paperwork. The pass tag refuses while any visit fix lacks its independent read. A stale census alone also holds the tag, while walk preparation continues. Actual failures, broken mod files and unread evidence remain failures.
- **completed_read_clears_debt.** A read job records sound only after the existing fresh-reader evidence check passes; a missing reading clears nothing. The job also brings the build census up to date.
- **live_loop_first_after_emergency.** An emergency repair starts first. A live judge, repair or retest starts before a build and a paperwork read, including reads of fixes made during a live visit. Existing capacity and stop gates bind.
- **no_owed_job_reads_no_ledger.** A filing pass whose visit offers no owed read job files nothing and does not read or replay the ledger.
- **passing_visit_stays_green.** A visit with passing checks and no mod fix still meets its exit.

## Offline simulation: yes

Temporary mod records and the recorded UtilityCreatures visit decide queue discovery and pass paperwork. A fake filing command observes the exact production enqueue arguments. Router replay uses the existing route function and recorded dependency facts; no game or account state changes.

## Use and recovery

`visit_fix_reads.py sync <Mod>` queues outstanding visit reads. `visit-row` starts a plain Python helper for the same discovery when a fix is recorded; the visit does not wait for publication. The helper writes `fix_read_enqueue.log` beside the visit record. A failed filing leaves its pending marker; `sync <Mod>` takes the same worker lock and reconciles that intent. A marker is removed only after successful filing and only when no newer request replaced it. A failed filing is reported and the next sync retries the deterministic job. A worker reads the fixed files and runs `visit_fix_reads.py complete <Mod> <visit> <sha>` after the independent read and census update. The normal lane chooses the provider. The pass tag reads all visit paperwork again; no switch disables this rule.
