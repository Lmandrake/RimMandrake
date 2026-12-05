# Boundary: the answer-first measure, Design Version 0.1.0

Item RIMMANDRAKE_BUILD_CONDUCTOR_REBUILD_STEPS_THREE_TO_SEVEN_AND_SOFT_RESTART, step 3 of `summary_and_plan.md`. His
card answer of about 9:17 AM PST 2026-12-04: "Answer first, always". A measure, never a gate: nothing blocks a reply.

Code: `src/RimMandrake/rimflow/answer_first.py` (all of it), and the daily digest's answer-first line: `AnswerLine`,
`project_answer` and `_answer_section` in `src/RimMandrake/contracts/blind.py`, the measures `answer_count` and
`answer_seconds` in `src/RimMandrake/contracts/blind_core.py`, and `answer_read` in
`src/RimMandrake/rimflow/delegated_digest.py`. It uses `seat_restart._is_human_input` and
`seat_restart._queued_as_user`, which keep their promises in `selftest_seat_restart.py`.

## ACCEPTS

- **a-transcript.** A Claude Code session transcript (JSONL). The default folder is the projects folder of the
  Conductor's clone `/home/mandrake/rm/bench`. Sidechain records are skipped.

## DOES NOT SURVIVE (not promised)

- **a-first-line-that-does-not-answer.** The first assistant text after his message is taken as the first line of the
  answer. A message queued while a turn ran gets the next text, which may continue the earlier work. The measure
  reads the time, not whether the line answers him.
- **a-transcript-older-than-two-days.** The report skips a file last written two days before the asked day.

## PROMISES (each one is owed a check of the same name)

- **first-line-apart-from-the-finished-work.** For each of his typed messages: the time to the first assistant text
  after it, and apart from it the time to the first ended turn after it.
- **machine-input-is-not-his.** A task notification, a ring, an sdk prompt and a message from a seat peer are not
  counted.
- **queued-message-is-timed-from-its-own-time.** A message that he typed while a turn ran is timed from its own time.
- **no-answer-is-never-a-time.** A message with no answer is counted as such, never as 0. No message at all reads `no
  typed message of his (looked)`. A missing folder reads `COULD NOT LOOK`.
- **report-keeps-the-pacific-day.** `report --date D` keeps only the messages of the Pacific day D.

- **digest-line-reaches-the-page.** Part 2 of RIMMANDRAKE_FINISH_CONDUCTOR_REBUILD_MISSING_PARTS_CARD_FREEZE_DIGEST_QUIET.
  His daily digest (`delegated_digest.py`) carries one answer-first line for the Pacific day before the digest:
  messages, first-line median, nine in ten within, over one minute, finished-work median, not answered, in whole
  seconds and counts, through the digest's closed page (never his words). A day with no message of his is a measured
  zero. Transcripts that cannot be read make the line UNMEASURED.

## LIMITS

- None that ends work. The two-day file skip is a cut of what is read, named on the page.

## LIFE CYCLES

- **a day line:** `answer_first.py report [--date D]` → one line: count, first-line median and p90, count over 1 min,
  finished-work median, count with no answer, and its source.
- **the digest:** the Conductor's pre-step builds the digest → `answer_read(date)` → `digest_fields(the day before)` →
  the closed `AnswerLine` → the `## Answer first` section of his digest.
