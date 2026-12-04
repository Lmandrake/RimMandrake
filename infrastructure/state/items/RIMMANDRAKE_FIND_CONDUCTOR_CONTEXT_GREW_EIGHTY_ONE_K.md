# RIMMANDRAKE_FIND_CONDUCTOR_CONTEXT_GREW_EIGHTY_ONE_K

The Conductor window's turn costs about a quarter more since the five small agent-work-to-code items went live. Found by
`RIMMANDRAKE_READ_SMALL_ITEM_MEASUREMENTS_THEN_PICK_OF_FIVE` as the must-not-get-worse reading of rank 5
(`RIMMANDRAKE_CARRY_RESULT_IN_CONDUCTOR_WAKE_408_FILES_OPENED`: "the average turn of the Conductor window (25k to 37k): a
long wake that stays in the context raises it"). Readings and windows:
`design/specs/2026-11-23-agent-work-to-code/small_items_measured.md` §Findings beside the rows.

## Finding `[measured]`

Over `~/.claude/projects/-home-mandrake-rm-bench` on Archmagi (the census's `window.scan`, repeats out):

| window | sessions | turns | weighted | mean turn | median turn | cache read a turn | cache write a turn | output a turn | Fable share |
|---|---|---|---|---|---|---|---|---|---|
| baseline, 7 days to 2026-11-23 7:56 PM PST | 127 | 6,443 | 193.3M | 30.0k | 23.4k | 217k | 3.5k | 745 | 84% |
| A, 2026-11-24 to 2026-12-01 12:30 AM PST | 67 | 7,233 | 273.2M | 37.8k | 30.8k | 298k | 3.5k | 933 | 97% |
| B, 7 days to 2026-12-04 5:00 AM PST | 71 | 7,568 | 293.6M | 38.8k | 30.7k | | | | |

- About +80M a week on the Conductor. The first 50 turns of a session cost more too (28.0k -> 39.3k).
- Cache writes a turn are flat, so new text is not written again each turn. The standing context is about 81k tokens
  larger.
- `CLAUDE.md` grew from 40.9k bytes (2026-11-20) to 87.0k bytes (2026-12-04), about 11k tokens of the 81k.
- Not split yet: the run-end wake that stays in the context (rank 5), other hook and SessionStart text, longer sessions,
  and the model mix (a Fable turn and an Opus turn have different prices).

## spec

1. Split the standing context of the Conductor's turns by block, before and after 2026-11-24: system prompt and
   `CLAUDE.md`, SessionStart and other hook text, run-end wake text (`run_end_wake.py`), tool results, and the rest. Read it
   from the transcripts (the size of each block that enters the context, and how long it stays).
2. Separate the model mix: the mean turn at fixed model, before and after.
3. Write `design/specs/2026-11-23-agent-work-to-code/conductor_context_cause.md` with one line that starts `CAUSE:` and
   names the blocks that grew, with their share of the 81k.
4. Cut the block that grew without a use, in the same run, test first: for the wake, a shorter form that still saves the
   `fetch_result` turns (rank 5's gain, 408 -> 47 a week, must hold); for `CLAUDE.md`, a ticket to its curation.

## verify

`path-has:design/specs/2026-11-23-agent-work-to-code/conductor_context_cause.md::CAUSE:`. The file does not exist on
2026-12-04, so the check fails (seen). Acceptance test of the reading: none, it is a measurement; a cut that follows
carries its own red-first test.

## criteria

- The cause file names each block's share of the growth, with the command that read it.
- A cut, if made, keeps `fetch_result` under 100 turns a week (rank 5's good-result bar).
