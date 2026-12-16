# Job continuation record

This is a worker continuation record after context compaction, not a seat reboot signal.
The inherited BENCH seat is the launcher seat. `handoff.py` correctly refused a Codex worker's BENCH handoff.
No seat identity was invented and no reboot is requested.

## The one thing to carry forward

Whole-read progress is separate from clean-code debt. Keep every historical flag. Queue order is immutable;
fetch origin, check current read evidence and ownership, and run the control hook before each source read.
Published reports in `reads/` are the audit evidence. Later clean records can settle historical owed reads.

## What the owner should see

Measured shared-retention design debt remains in the handoff, incident, refusal and run-alive stores.
The audit does not delete history or invent age limits. Local repairs have exact-output and lower-read-count tests.

## What is half-done, and where it stops

- `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT` — doing; NEXT: continue the first still-owed queue entry after checking origin evidence and ownership.
- Ordered worker `/root/ordered_reads` owns queue positions 21–40 in order and writes source-local fixes, tests, pages and reports. The parent owns publication and required fresh reads.
- At this checkpoint, positions 2–20 were read whole; reports 18–20 await publication. Position 21 repair and report are ready; 22 is read whole; worker is investigating 23. Position 1 already had whole-read evidence.
- The refusal-contract fresh reader is repairing its test gap in its own resumed Codex session. Required earlier fresh reads are sealed; parent must record all repair commits in progress.
- No game or bridge action was taken. No bridge hold was acquired. No live game state is inferred.

## Traps learned

None unfiled. The existing handoff guard prevents a Codex worker from claiming the launcher's BENCH seat.

## Uncommitted ownership

Parent: source18/19/20 reports, preflight polish, tweak polish citation repair, this continuation record.
Worker: fresh_read_beside source/test/page/report; job_result report; subsequent ordered reports.
Fresh reader: refusal-store test repair through its own publication path.

## Result and evidence location

The job RESULT.md, progress.md, audit_status.py and audit-status.json live in the launcher's job folder
`/home/mandrake/rm/runs/conductor_jobs/00e1470d29184c879eb2a9586e1fc419`.
The final RESULT.md must pass `job_result.py check`; the ticket remains open until all 365 queue entries settle.
The account gate and control hook remain binding. No new Codex run starts while the account gate answers NO.

## Account-line stopping point

All source reads through position28 are complete. No source at29 or later was read by this job after the leave
line. The next source is `src/RimMandrake/Utils/guiding_prose.py` at29. The whole_jobs effort repair is published
as `c88ae44231304ea9e583714e7bafe37d306bd077`; its independent read is blocked by all-scope stop ct_001203.
The ordered worker has reported and is idle. No game/bridge state changed. Resume only after the account gate
and control store permit it, with fresh evidence and ownership checks.
