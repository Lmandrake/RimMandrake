# The Conductor's context a turn, one week after the rebuild (window C)

Item `RIMMANDRAKE_REMEASURE_CONDUCTOR_CONTEXT_AFTER_REBUILD_WEEK`, read on 2026-12-12 from 12:08 AM PST by a Workshop
Pipeline run (seat BENCH). Window C is the seven days from 2026-12-05 12:00 AM PST to 2026-12-12 12:00 AM PST
(08:00Z to 08:00Z). The baseline and window A are those of `../2026-11-23-agent-work-to-code/conductor_context_cause.md`.

RESULT: the mean context of a Conductor turn fell from 301.2k (window A) to 233.0k in window C. That is 12.4k over the
baseline of 220.6k. The weighted turn fell from 37.8k (A) to 28.2k, under the baseline's 30.0k.

- The cuts of 2026-12-04 show as the page predicted: the role file read (-21.6k against A), the overflowed outputs read
  back (-17.8k) and the window's own output (-11.8k). The run-end wake fell too (-10.4k).
- Three blocks are new or larger than in the baseline: the other Stop-hook wakes (+5.3k), `CLAUDE.md` and the other
  instruction files (+5.5k), and the Bash reads (+23.4k). Most of the Bash rise is the wake moving from Read to Bash
  (`seat_restart.py wake`, `cat`), and status and code reads.
- A fresh window recovers without the hand-written note. The note was written by 1 window of the week (2 calls of
  `handoff.py`). Fresh windows ran `seat_restart.py wake` in 55 sessions, and the Conductor wrote 173 judgment records
  (`conductor_record.py add`) in 32 sessions.
- One recovery fault was found and fixed in this run: in 34 of 50 restarts, the wake's "last reply" was a reply to a
  machine event that covered the reply to his last message. See "The quiet restarts", below.

## How it was read

```
# on Archmagi, in ~/rm/bench (the census scripts at the same blob ids as this clone):
python3 design/specs/2026-11-23-agent-work-to-code/census/ctx_turns.py --start 2026-12-05T08:00:00 \
    --end 2026-12-12T08:00:00 --out /mnt/d/ClaudeWork/rimmandrake/scratch/ccg_C/C.jsonl
#   rows=6713 unread_files=0
# on SteveDesktop, with base.jsonl, A.jsonl and B.jsonl of the first reading:
python3 design/specs/2026-11-23-agent-work-to-code/census/ctx_split.py base.jsonl C.jsonl
python3 design/specs/2026-11-23-agent-work-to-code/census/ctx_split.py A.jsonl C.jsonl
python3 design/specs/2026-11-23-agent-work-to-code/census/ctx_split.py base.jsonl C.jsonl --model claude-fable-5-2
```

- Rows and outputs: `D:\ClaudeWork\rimmandrake\scratch\ccg\` on SteveDesktop (`C.jsonl`, `split_base_C.txt`,
  `split_A_C.txt`, `split_B_C.txt`, `split_base_C_fable.txt`). The restart readings and their scripts:
  `D:\ClaudeWork\rimmandrake\scratch\ccg_C\` on Archmagi (`restarts_C.txt`, `recover_C.txt`, `run_end_report.txt`).
- The transcripts are those of `~/.claude/projects/-home-mandrake-rm-bench` on Archmagi, as in the first reading.

## The split, tokens a turn

| block | baseline | A | C | C - baseline | C - A |
|---|---:|---:|---:|---:|---:|
| start: `CLAUDE.md` and other instruction files | 33.0k | 42.4k | 38.6k | +5.5k | -3.9k |
| start: tool list | 23.3k | 26.9k | 21.9k | -1.4k | -5.1k |
| start: system prompt | 3.4k | 4.9k | 4.7k | +1.3k | -0.2k |
| start: SessionStart hook | 1.6k | 1.6k | 3.6k | +2.0k | +2.0k |
| start: skill list | 13.3k | 12.5k | 11.9k | -1.4k | -0.6k |
| run-end wake (`run_end_wake.py`) | 3.1k | 16.6k | 6.2k | +3.1k | -10.4k |
| other Stop-hook wakes (log watcher, idle assets, Troubleshooter prod) | 0.0k | 0.0k | 5.3k | +5.3k | +5.3k |
| own output (text, tool calls, thinking) | 45.6k | 58.6k | 46.8k | +1.2k | -11.8k |
| Read: role file and wake | 13.7k | 21.8k | 0.2k | -13.5k | -21.6k |
| Read: overflowed output read back | 6.3k | 18.7k | 0.8k | -5.5k | -17.8k |
| Read: other file reads | 7.1k | 8.2k | 3.2k | -3.9k | -5.0k |
| Bash: wake and role file | 4.6k | 2.5k | 10.9k | +6.2k | +8.4k |
| Bash: status reads | 9.0k | 19.6k | 15.4k | +6.4k | -4.2k |
| Bash: item reads | 8.4k | 15.5k | 11.5k | +3.1k | -4.0k |
| Bash: code reads | 7.1k | 12.4k | 14.3k | +7.2k | +1.9k |
| Bash: log reads | 12.4k | 12.1k | 8.3k | -4.1k | -3.8k |
| Bash: other Bash | 2.7k | 5.5k | 6.9k | +4.2k | +1.4k |
| all other blocks | 26.0k | 21.4k | 22.5k | -3.5k | +1.1k |
| **mean context** | **220.6k** | **301.2k** | **233.0k** | **+12.4k** | **-68.2k** |

- Turns: 6,443 (baseline), 7,233 (A), 6,713 (C). Segments: 127, 67, 64. Turns a segment: 50.7, 108.0, 104.9.
- Tokens that enter a turn: 2.0k, 2.7k, 1.9k. Turns that a token stays: 68.7, 76.5, 76.9. So the fall from A is in the
  rate at which blocks enter, not in the length of the sessions.
- Window B (to 2026-12-04 5:00 AM PST) to C: 300.2k to 233.0k (-67.2k), the same picture as A to C.
- The other Stop-hook wakes of window C, by their first words: the Conductor log watcher 177 deliveries (349k
  characters), the Troubleshooter prod (`troubleshooter_prod.py`) 76 (204k), the idle assets check 42 (194k).

## The model mix

| model | baseline turns | weighted a turn | context | C turns | weighted a turn | context |
|---|---:|---:|---:|---:|---:|---:|
| Fable 5.2 | 5,393 | 33.0k | 247k | 6,160 | 29.6k | 239k |
| Opus 5.5 | 823 | 15.9k | 91k | 142 | 19.4k | 118k |
| Sonnet 5.5 | 227 | 9.9k | 70k | 411 | 9.7k | 184k |

- The mean weighted turn: 30.0k (baseline), 37.8k (A), 28.2k (C). Against the baseline, the model mix gives +1.2k and
  the cost of each model's turn gives -3.1k.
- At fixed model (Fable only), the context went 246.8k (baseline) to 239.0k (C), -7.8k.

## The quiet restarts: does a fresh window recover without the hand-written note?

From the Dispatcher journal (`D:\ClaudeWork\rimmandrake\dispatcher\journal.jsonl` on Archmagi), window C holds 70
restart requests of the Conductor seat (33 quiet, 25 hard, 10 soft, 1 ready, 1 goodbye) and 50 kills. Each kill is
followed by a fresh window (50 relaunches). By the class of the last request before each kill: 28 quiet, 11 hard,
9 soft, 1 ready, 1 goodbye.

- **The hand-written note is not used.** In the 60 last records of each old window, a hand-note marker (`handoff.py`,
  HANDOFF READY, a handoff file, or the Conductor log path) shows in at most 5 of 28 quiet kills; the count also takes
  reads of the Conductor log, so it is an upper bound. Over the week, `handoff.py` was called twice, in one
  session. In the first 25 commands of each fresh window, a handoff file was read in 2 of 50 windows.
- **The fresh window starts from the wake.** All 50 fresh windows ran the wake. The judgment records are in use:
  173 `conductor_record.py add` calls in 32 sessions. The records file
  (`D:\ClaudeWork\rimmandrake\conductor\records.jsonl`) holds 160 records, the first of 2026-12-04 11:17 PM PST.
- **His first words after a quiet restart.** His typed messages after the 28 quiet restarts were read by hand. Three
  show a loss:
  - 2026-12-11 12:32 AM PST, "You forgot you are the troubleshooter!": a mode that the old window held lived only in
    its own wakeup. Fixed 3 minutes later by `troubleshooter_prod.py` (`13685642ce`, 12:35 AM PST, a timer outside the
    window); its prod is the 76 deliveries above.
  - 2026-12-10 8:38 PM PST, "Please tell me what your response was when I sent a very large message to you tonight.":
    the old window answered him at 7:29 PM, then answered a run-end wake at 7:46 PM, and was restarted at 8:00 PM. The
    wake showed the run-end reply as "the old window's LAST REPLY". The fresh window found his answer by reading the
    old transcript by hand.
  - 2026-12-10 4:58 PM PST, "Continue our discussion it was interrupted.": the fresh window went on with the work of
    the marker. Whether that was the discussion he meant is not decided by this reading.
- **The covered reply, measured.** In 34 of the 50 old windows, the texts after his last message came before a
  machine input (a run-end wake, a prod, a task notice), so the wake's last reply was not his answer (read with the
  fixed `seat_restart.reply_to_his_last` over the real transcripts). The blocks of his reply are small: median 2,860
  characters, max 6,572.
- **Fixed in this run:** `seat_restart._wake_last_reply` now prints the machine's last reply marked "Do not copy it",
  then his last message's head and the old window's texts after it, and orders only that reply copied to his screen.
  Promise `his-reply-shows-when-a-machine-reply-covers-it` on `../2026-11-26-wake-reads-once/boundary.md`, test of the
  same name in `src/RimMandrake/rimflow/selftest_conductor_reset_mode.py` (red on the parent, 2 FAIL; green after).

## Step 4 of the rebuild: the classes of machine events

Step 4 of `summary_and_plan.md` moves machine events out of the window, one class at a time.

| class | state on 2026-12-12 | reading | next |
|---|---|---|---|
| the class of each ended run, silent beside the delivery | built 2026-12-05 (`run_end_class.py`); the silent week is complete | `run_end_class.py report` over window C: 712 ends; 164 quiet and not delivered; 64 quiet and delivered; 74 read and not delivered; 410 read and delivered | answered: the Conductor keeps both rules (2026-12-12); nothing more is owed (see below) |
| the Conductor log watcher | moved 2026-12-06 (`33e9fe142d`): a standing watcher in the `run_end_wake.py` Stop hook, not a background command of the window | 177 deliveries in window C, 349k characters | none |
| the clean-up acts after a Codex or Gemini job | moved, but for direct tickets: a job that ends `done` on an open ticket with no `build_mod` is classed `read` ("still the Conductor's"), and its hand-off record goes to nobody (`handoff_routes.json` row `done-open-ticket`), so the ticket lane and its holds carry the ticket on | 36 such ends on 23 tickets in window C, none delivered; on 2026-12-12, 19 tickets done, 2 blocked by a hold, 1 never started (the Conductor read it), 1 direct ticket open two days after its fix landed (`RIMMANDRAKE_FIX_DIRECTSUN_BAR_SOURCE_NAMES_NO_FILE`) | fixed in this run: a direct ticket's job end writes its line (`whole_jobs.ticket_kind`, promise `a_direct_ticket_job_end_reaches_the_conductor`); the stale reason of the class goes with the first class's decision |

- The 64 quiet ends that were delivered: 40 "it ended success and closed its own item", 24 "work left:
  left_open_continue carries it on".
- The 74 read ends that were not delivered: 36 the Codex or Gemini clean-up above, 30 "leftovers bundled", 4 "its item
  is done and the closer could not be read", 1 each of: an item closed by `rm-list-effect.service`, an item dropped
  whose closer could not be read, a `void` end, an OWED end.

## The first class: the decision of the Conductor

The silent week shows the class and the delivery disagree on 138 of 712 ends, and the larger cells follow standing
rules, not faults:

- 39 of the 64 quiet ends that were delivered are direct launches. `detached_helper.finish` delivers each by the rule
  "a direct line's end always wakes the Conductor: it is his job".
- 25 are LEFT OPEN ends that `left_open_continue` carries on. The Gates promise `left-open-or-owed-words-still-report`
  (`../2026-12-01-slender-pipeline/gates/boundary.md`) delivers each.
- 30 of the 74 read ends that were not delivered are leftovers bundled at a clone's return; their only record is the
  ledger note of the clone return, which no reader shows the Conductor. Whether they hold lost work is not read here.

Which of these leave the window is a choice between two goals: a lighter window (step 4) and a Conductor that sees
the end of every run it launched or left open. That choice was the Conductor's.

The Conductor's answer (2026-12-12 1:20 AM PST): keep both rules unchanged. The end of a run that the Conductor
launched directly always reaches the window, and a run that ends with work left reaches it under its standing promise.
A lighter window is not worth an unread end, and nothing more is owed on step 4. So the 64 quiet-but-delivered ends
are delivered by rule, not by fault, and `run_end_class.py` and `detached_helper.finish` stay as they are.

The leftover bundles keep the reader that they have: the clone return writes a note on the item that names the bundle
and the restore command (`run_store.Effects.restore_bundle`), and the next run on that item reads the note in its item
packet. For example, the take run of 2026-12-15 on this item read its own bundle note in its packet.
