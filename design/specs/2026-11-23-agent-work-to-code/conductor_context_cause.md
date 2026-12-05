# Why the Conductor's turn grew from 30.0k to 37.8k weighted tokens

Item `RIMMANDRAKE_FIND_CONDUCTOR_CONTEXT_GREW_EIGHTY_ONE_K`, read on 2026-12-04 from 11:30 PM PST, by a Workshop Pipeline
run (seat BENCH). The finding that started it: `small_items_measured.md` §Findings beside the rows.

CAUSE: the mean context of a Conductor turn grew by 80.6k tokens (220.6k -> 301.2k), and no single block caused it.
These blocks grew:
- the run-end wake: +13.5k (17%);
- the window's own output, its thinking included: +13.0k (16%);
- overflowed command outputs read back from `tool-results/`, mostly the boot reads `seat_restart.py wake` and
  `handoff.py --wake`: +12.4k (15%);
- status reads (`./pipe show`, `list_dispatch.py status`, `cli.py seat` and similar): +10.6k (13%);
- `CLAUDE.md` and the other instruction files at the start: +9.4k (12%);
- reads of the role file `roles/conductor.md`: +8.1k (10%);
- item reads: +7.1k (9%);
- code reads: +5.3k (7%);
- the tool list: +3.7k (5%);
- the system prompt: +1.4k (2%).
The other blocks together fell by 3.9k (-5%): task notices, skill bodies, prompt hooks and Agent results fell, and the other Bash and Read kinds rose a little. Two causes act on all blocks: the
blocks enter faster (2.0k -> 2.7k tokens a turn), and each token stays longer (68.7 -> 76.5 turns). Of the 7.8k
weighted tokens a turn, the move to Fable (84% -> 97% of turns) gives 2.5k and the larger context gives 5.3k.

## How it was read

The two programs and their test are beside this page:

```
# on Archmagi (the Conductor's transcripts, -home-mandrake-rm-bench); copy census/ctx_turns.py, census/window.py and
# src/RimMandrake/Utils/context_ledger.py into one folder, and put the rimflow folder on PYTHONPATH (window.py imports role_launch):
python3 ctx_turns.py --start 2026-11-17T03:56:00 --end 2026-11-24T03:56:00 --out base.jsonl
python3 ctx_turns.py --start 2026-11-24T08:30:00 --end 2026-12-01T08:30:00 --out A.jsonl
python3 ctx_turns.py --start 2026-11-27T13:00:00 --end 2026-12-04T13:00:00 --out B.jsonl
# anywhere:
python3 census/ctx_split.py base.jsonl A.jsonl                          # the table below
python3 census/ctx_split.py base.jsonl A.jsonl --model claude-fable-5-2 # at fixed model
python3 acceptance/ctx_split_accept.py                                  # PASS 5/5; red on a planted fault
```

- `ctx_turns.py` writes one row for each main-thread turn: its usage and the characters of each block that entered the
  context since the turn before. It reproduces the census exactly: baseline 127 sessions, 6,443 turns, 193.3M, mean
  30.0k; window A 67 sessions, 7,233 turns, 273.2M, mean 37.8k (`window.scan`, the same message-id rule).
- `ctx_split.py` uses one identity. In a segment (a session, or the part after a compaction) of n turns, the sum of the
  contexts is n times the start plus each step's growth times the turns that it stays. The tokens of each turn are
  exact (input + cache write + cache read). The turn before's `output_tokens` take their share of a step first. The
  thinking stays in the context (`clear_thinking`, `keep: all`, in every api-request). The rest of the step is shared
  by characters among the blocks that entered in it. A step that shrinks is a context edit, and it is its own
  negative block. The kinds of a Bash call or a Read are `context_ledger.py`'s kinds.
- Rows: `D:\ClaudeWork\rimmandrake\scratch\ccg\` on SteveDesktop (`base.jsonl`, `A.jsonl`, `B.jsonl`, `split_*.txt`).
  The table is reproduced from the commands above.

## The split, tokens a turn (baseline -> window A)

| block | baseline | A | change | share of +80.6k |
|---|---:|---:|---:|---:|
| start: `CLAUDE.md` and other instruction files | 33.0k | 42.4k | +9.4k | 11.7% |
| start: tool list | 23.3k | 26.9k | +3.7k | 4.6% |
| start: system prompt | 3.4k | 4.9k | +1.4k | 1.8% |
| start: other (skill list, hooks, first prompt) | 21.3k | 20.1k | -1.2k | -1.4% |
| run-end wake (`run_end_wake.py`) | 3.1k | 16.6k | +13.5k | 16.8% |
| own output (text, tool calls, thinking) | 45.6k | 58.6k | +13.0k | 16.1% |
| Read: overflowed output read back | 6.3k | 18.7k | +12.4k | 15.3% |
| Bash: status reads | 9.0k | 19.6k | +10.6k | 13.1% |
| Read: role file (`roles/conductor.md`) | 13.7k | 21.8k | +8.1k | 10.0% |
| Bash: item reads | 8.4k | 15.5k | +7.1k | 8.8% |
| Bash: code reads | 7.1k | 12.4k | +5.3k | 6.6% |
| Bash and Read: the other kinds | 30.2k | 32.0k | +1.8k | 2.2% |
| task notices, skill bodies, prompt hooks, Agent results, other | 16.3k | 11.9k | -4.4k | -5.5% |
| **mean context** | **220.6k** | **301.2k** | **+80.6k** | 100% |

- Window B (7 days to 2026-12-04 5:00 AM PST) gives the same picture: +79.6k. One block differs. The run-end wake is
  +4.7k, not +13.5k. Its state block prints only the changed rows since `b775fe26d9` (2026-11-26 9:35 PM PST), and window
  A holds two days from before that commit.
- The overflowed outputs, read back in window A: 98 outputs, 2.2M characters. Most of them came from the boot reads:
  `seat_restart.py wake` (19 reads, 767k characters), the `date; echo ...` boot and status blocks (16 reads, 776k) and
  `handoff.py --wake` (3 reads, 122k). The baseline had 36 such outputs and 758k characters.
- Sessions: 127 segments of 50.7 turns -> 67 segments of 108.0 turns. But a token stays only 11% longer (68.7 -> 76.5
  turns), so the longer sessions are a small part. The rate at which blocks enter is the larger part (+35%).

## The model mix

| model | baseline turns | weighted a turn | context | A turns | weighted a turn | context |
|---|---:|---:|---:|---:|---:|---:|
| Fable 5.2 | 5,393 | 33.0k | 247k | 7,013 | 38.4k | 307k |
| Opus 5.5 | 823 | 15.9k | 91k | 220 | 17.3k | 119k |
| Sonnet 5.5 | 227 | 9.9k | 70k | 0 | - | - |

- The mean weighted turn: 30.0k -> 37.8k (+7.8k). With each model at its baseline cost and the turns of window A, the
  mean is 32.5k. So the mix gives +2.5k, and the cost of each model's turn gives +5.3k.
- At fixed model (Fable only), the context grew 246.8k -> 307.0k (+60.2k), and its weighted turn grew 33.0k -> 38.4k. The
  blocks grew in the same order: Bash results, Read results, the run-end wake, `CLAUDE.md`, own output.

## What is cut, and by whom

- **The role file read** (+8.1k): cut on 2026-12-04 by `da1ed96481`. The role file went from 65,681 to 2,859
  characters, and the work kinds went into cards that a window reads when that work starts.
- **The boot reads that overflow** (most of +12.4k): changed on 2026-12-04 by `707e798749` (a compact wake with the
  judgment records), `84c969b6e1` (the cut wake words printed once) and `wake_screen.py` (step 5 of the Conductor
  rebuild). The effect cannot be read until a week of windows exists on the new code.
- **The run-end wake** (+13.5k in A, +4.7k in B): not cut in this run. The whole last message is rank 5's design: it
  removed the `fetch_result` turns (408 -> 47 a week, about 14M weighted a week). A token costs 4 weighted when it
  enters a Fable context (the 1-hour cache write) and 0.05 for each turn that it stays (the cache read)
  (`role_launch.MODEL_PRICES`). In window B the wake costs 4.5M a week more than the baseline's wake: 0.68M more
  tokens entered (2.7M) and their stay (1.8M). So the wake gives a net gain of about 9M a week. In window A, before the
  slim state block, it cost 12.0M a week more, and it took back most of the gain. The state block was the part with no use, and `b775fe26d9` cut it. The next
  change to the wake is step 4 of the Conductor rebuild: `run_end_class.py` classes each ended run silently for a week
  beside today's delivery, by his card of 2026-12-04 ("each step is seen working before the next").
- **`CLAUDE.md`** (+9.4k in A, +11.8k in B): it grew from 35,069 bytes (2026-11-17) to 86,998 (2026-12-04). His
  ruling of 2026-11-19 drained it to rule lines and pointers at 41,213 characters (`standing_rulings.md` §The root
  CLAUDE.md holds rule lines and pointers only). Every window of every seat loads it at every start. Its curation is the
  ticket `RIMMANDRAKE_DRAIN_ROOT_CLAUDE_MD_BACK_TO_RULE_LINES`.
- **Own output and thinking** (+13.0k): Fable starts at effort low since `274b0db660` (2026-12-03). Its effect also needs
  a week of windows.
- **Status, item and code reads** (+23.0k together): each read is small, and the window needs most of them for its work.
  The steps of the rebuild move machine events out of the window. The one-session ledger of 2026-12-04
  (`design/specs/2026-12-04-conductor-context/where_the_context_went.md`) names the next cuts: a short item read for a
  run's end, and a log read by time range.

## Read it again

Read window C (seven days that begin after 2026-12-05) with the commands above, against the same baseline. The cuts of
2026-12-04 should show as falls in the rows of the role file, the overflowed outputs and own output.
