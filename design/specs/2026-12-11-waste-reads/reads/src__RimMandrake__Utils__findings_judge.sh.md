# Whole waste read: findings_judge.sh

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 177.
Read all 65 lines (3,859 bytes) at origin/main `97e7d5fa30b65b22ba0dcfcf091b4a1776f24c75` on
2026-12-16 by a detached waste worker on the Work Desktop (macOS). Source SHA256:
`a145467c67daae2b1a129f92ec0df21dd04fa49df7ab0c3a9ec2281e71e09f59`.

## Before the read

No report in `reads/` and no clean `code_review` record dated after 2026-12-11 covers this file. The newest clean
record is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1304` (2026-12-02). The flag at
`infrastructure/state/code_review/flags/BENCH.jsonl:314` (2026-12-04) stays as debt; this read does not clear it
and does not declare the file CLEAN. The newest source commit is `c5f6c391f1` (2026-12-04).

## Recurring caller

`rm-findings-judge.timer` (`OnCalendar=*-*-* 07:20:00`) → `rm-findings-judge.service` → this file, **once a day**
on BENCH's clone. One run starts one `claude -p` session (opus) through `claude_bounded.sh`; the longest measured
run is 637.2 s (the service's budget comment). On an account-death exit the script arms **one** retry
(`FINDINGS_JUDGE_RETRY=1` stops a second). No loop and no store read whole.

## Measurements

Counted in the source (systemd, `/mnt/d` and a live `claude` run are not on this Mac):

- Process starts before the model run: `./sync` 1, `date` 3, `cat` 1 (2 on Friday), `python3` 2
  (`job_title.py name`, `effort.py level`), `mkdir` 1. After it: `python3` 1 (record). Retry path only:
  `python3` 2 (`findings_judge_retry.py decide`, due time), `awk` 1, `systemd-run` 1.
  Total 10 starts on a normal day, 14 on a retry day, against one model session of minutes.
- Store reads: `run.json` is read once; no other store is read. `history.jsonl` and `retries.jsonl` are
  append-only and the script never reads them.
- The selftest `selftest_findings_judge_retry.py` ran the script for real with stubs: `ALL PASS`, rc 0,
  19.27 s wall (`/usr/bin/time -p`) on this machine.

## Findings

- **Wasteful work: none significant.** The two `python3` starts for the title and effort level run once a day
  beside a model session of up to 637 s; each is under one second. Polish at most; not fixed.
- **Growth with no bound: none by the method's definition.** `$OUT/history.jsonl` gains one line per run
  (one record, about 250 bytes: count from the record's fields), `retries.jsonl` one line per retry. Neither is
  read by this script, and `git grep` finds no program that reads either. Live size: COULD NOT LOOK
  (`/mnt/d/ClaudeWork/rimmandrake/findings_judge` is on the Windows machine, not reachable as a path here).
- **Dead code: none.** `FINDINGS_JUDGE_FRIDAY` is the documented manual route of the closed item
  `RIMMANDRAKE_WIRE_FRIDAY_JUDGE_TO_EXAMINE_FLAGGED_FILES_WEEKLY`; `FINDINGS_JUDGE_SYSTEMD_RUN` is the selftest's
  seam (`selftest_findings_judge_retry.py:70`); `FINDINGS_JUDGE_OUT` and `_MODEL` are set by the retry unit.
- **Two deciders of one fact: none.** The retry decision is delegated to `findings_judge_retry.py decide`; the
  title to `job_title.py`; the effort to `effort.py`.
- **A requirement that is gone: none.** The FOUNDRY retirement is the reason the file exists; no code serves FOUNDRY.

## Tests

`python3 src/RimMandrake/Utils/selftest_findings_judge_retry.py`: ALL PASS before. No code changed, so no after run.

## NOT READ

The prompt files `findings_judge_prompt.md` and `findings_judge_friday.md` (rule prose, outside the code queue);
`claude_bounded.sh` (its own report); the live output folder's size and the timer's real firing record (COULD NOT
LOOK from this Mac); the model's judging quality.

Result: no significant waste, no fix.
