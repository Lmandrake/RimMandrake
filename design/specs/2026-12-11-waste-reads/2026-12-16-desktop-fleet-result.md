# Waste-read queue: positions 29–365 settled by the Work Desktop fleet (2026-12-16)

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`. Queue: [queue.json](queue.json) (365 entries).
Positions 1–28 were read by the Codex job `rm-codex-job-00e1470d29184c879eb2a9586e1fc419`, which stopped at the
account leave line under the owner's order of 6:02 AM PST 2026-12-16 ("No more codex"). The Work Desktop window
claimed the ticket at 6:51 AM PST and ran detached Claude workers on positions 29–365, on the owner's card answers
of 2026-12-16 ("load the machine up! Let's see how much we can do"; "Finish at lower cost" for the small tail).

## Outcome

Every queue entry, 1–365, now has a whole-read report in [reads/](reads/) or is settled by earlier evidence
[measured: 337 report files; every position 29–365 holds a DONE or SETTLED-ALREADY result].

| positions | files | settled by earlier read | files with a fix | fixes |
|---|---|---|---|---|
| 29–99 (Opus, full read) | 71 | 0 | 49 | 60 |
| 100–199 (Opus, full read) | 100 | 2 | 29 | 31 |
| 200–257 (Opus, full read) | 58 | 10 | 18 | 18 |
| 258–365 (light Sonnet pass; 15 flagged files got a full Opus read) | 108 | 7 | 16 | 17 |
| total | 337 | 19 | 112 | 126 |

- Each fix landed test-first with its own commit (subject `waste read <position>: …`), and each code fix had a
  fresh read; a reader's TEST GAP or FIX repair landed as its own commit.
- The light pass (positions 258–365, none timer-reachable in the queue's census) fixed only proven dead code. A light
  worker that found a recurring caller (a registered hook, a door or tree check, a preflight job) stopped; those 15
  files then got the full read: 298, 311, 313, 319, 321, 324, 325, 327, 331, 334, 344, 352, 353, 356, 364.
- All 174 historical flags in the queue are retained: a waste read settles the historical read, not a flag.

## Findings worth a later ticket (listed, not fixed: each changes a shared module or a decision)

- `.claude/hooks/first_line_before_tools.py` (every Conductor tool call): about 40 ms of its remaining 87 ms median is
  importing the 4,688-line `seat_restart.py` for three record readers; moving them to a small shared module would cut
  most of it. Report: [reads/.claude__hooks__first_line_before_tools.py.md](reads/.claude__hooks__first_line_before_tools.py.md).
- `selftest_maturation_dispatch_reads.py`: its door manifest budgets 0.2 s; it measured 0.25–0.44 s.

## Bookkeeping faults met (orchestrator side, not in the repo)

- The fleet's local result file lost 12 lines when the orchestrator stopped the first worker loops at 11:26 AM PST;
  the files had published normally and their results were recovered from each run's own output.
- Sonnet sessions sometimes wrapped the RESULT line in backticks; the orchestrator's parser was fixed and the
  affected lines re-read from each run's output.
