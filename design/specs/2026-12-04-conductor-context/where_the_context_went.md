# Where the Conductor window's context went, 2026-12-04

Item: `RIMMANDRAKE_MEASURE_WHY_CONDUCTOR_CONTEXT_GROWS_PAST_ITS_LINE` (measured in the run of
`RIMMANDRAKE_FIX_RESTART_HOLD_COUNTS_MCP_SERVERS_AS_COMMANDS`). Program: `measure_context.py` beside this page. Run it
again with `python3 design/specs/2026-12-04-conductor-context/measure_context.py <transcript.jsonl>...`.

Unit: CHARACTERS of the text that enters the model, a stand-in for tokens. The true context size is the API usage of
each assistant message (input + cache read + cache write), in tokens. Thinking blocks store no text in the transcript
(143 blocks in f1f1cbb7, 328,336 characters of encrypted signature), so thinking is UNMEASURED here.

## The main cause: a false restart hold, now fixed

- f1f1cbb7 (woke 9:57 AM PST): 96,383 tokens after the wake. It crossed 400,000 tokens at 3:02 PM PST. [measured]
- The restart asked for at about 3:06 PM PST was held for over 3 hours by the window's own two RimSage MCP servers,
  which the hold check counted as background commands. The window grew to 546,573 tokens by 6:16 PM PST. [measured]
- So about 146,000 tokens past the line came from the false hold, not from a cost of one input. The fix landed at
  `6a239b4d` (`design/specs/2026-12-04-restart-hold-not-mcp/boundary.md`). [measured]
- The growth to the line was gradual: no single step after the wake added more than 8,400 tokens. The three largest
  steps (34,144, 15,559 and 9,859 tokens) were at the wake, the reads of the role file. [measured]
- The morning window 2416c2f1 (woke 6:39 AM PST) peaked at 438,800 tokens, also with no compaction. [measured]

## Characters by kind, largest first

| kind | f1f1cbb7 chars | n | 2416c2f1 chars | n |
|---|---:|---:|---:|---:|
| tool call inputs (Bash command text, other) | 176,568 | 220 | 97,206 | 139 |
| instruction files (CLAUDE.md and the like), once at the wake | 140,699 | 1 | 140,699 | 1 |
| results of status reads (status, next, query, pipe show, waitalive) | 109,240 | 59 | 47,942 | 26 |
| results of item reads (`rimflow show`, item prose) | 101,120 | 33 | 12,885 | 9 |
| results of other Bash | 82,570 | 33 | 54,239 | 20 |
| Read of the role file and rule files (`conductor.md`: 68,876 of it, 2 reads) | 73,020 | 3 | 68,876 | 2 |
| briefs written in the window (tool input) | 67,539 | 10 | 34,801 | 6 |
| results of log reads (log.md, journalctl, tail) | 57,489 | 60 | 57,380 | 55 |
| Read of other files | 0 | 0 | 167,056 | 7 |
| the window's own text | 38,778 | 35 | 32,586 | 22 |
| skill listing, once | 35,389 | 1 | 35,485 | 1 |
| helper and background notices (task-notification) | 25,021 | 33 | 32,860 | 17 |
| hook messages on each prompt and tool (hook_success) | 19,585 | 67 | 26,215 | 59 |
| queued commands (run-end wakes delivered mid-turn) | 4,242 | 6 | 33,471 | 20 |
| the wake prompt | 535 | 1 | 535 | 1 |

By command (f1f1cbb7 results): `grep` 92,760 (42 calls), `tail` 91,182 (50), `rimflow` 52,155 (35), `cat` 36,338
(31), `seat_restart.py wake` 16,312 (1, the wake's state block). [measured]

## The five largest avoidable sources, each with a cheap change

1. **The false restart hold** (about 146,000 tokens past the line). Fixed in this run at `6a239b4d`.
2. **Long Bash command text** (176,568 chars, 220 calls). The window writes multi-step shells with inline Python edits
   and launch functions (one launch line seen live was over 2,000 characters). Change: a launch verb that takes the
   item and a brief file only, so the window writes no shell function each time.
3. **Status and log reads by `grep`, `tail` and `cat`** (184,000 chars over 92 calls; status reads 109,240). Change:
   one short status verb that prints the lines that changed since the last call, with a default line cap.
4. **The role file read whole at the wake** (68,876 chars in 2 reads, and the 34,144-token step). Being fixed:
   `da1ed964` (RIMMANDRAKE_REWRITE_CONDUCTOR_IDENTITY_AND_SPLIT_ROLE_FILE_INTO_CARDS) split the role file into cards.
5. **`rimflow show` of whole items** (101,120 chars, about 3,000 per read). Change: a `--brief` form that prints
   state, title, criteria and the last note only.

Also seen: briefs written in the window (67,539 chars). A brief written from the item by a tool keeps it out of
the window.

## Fixed in this run, and what goes to step 5

- Fixed: source 1 (`6a239b4d`, the fresh reader's test repair `33cd16f`).
- Not fixed in this run: sources 2, 3 and 5. Each is a change to a shared tool's output, which other seats read,
  and the account of this run was at its line. They go to step 5 of the Conductor rebuild
  (`design/specs/2026-12-04-conductor-review/summary_and_plan.md`). Source 4 is in flight in that rebuild.
