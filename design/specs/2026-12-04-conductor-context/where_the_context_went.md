# Where the Conductor window's context went, 2026-12-04

Item: `RIMMANDRAKE_MEASURE_WHY_CONDUCTOR_CONTEXT_GROWS_PAST_ITS_LINE` (measured in the run of
`RIMMANDRAKE_FIX_RESTART_HOLD_COUNTS_MCP_SERVERS_AS_COMMANDS`). His words, about 6:05 PM PST 2026-12-04: "Your
context is crazy right now BTW, likely want to look into why that keeps happening..."

## How each count is made

Program: `src/RimMandrake/Utils/context_ledger.py` (test: `src/RimMandrake/Utils/selftest_context_ledger.py`).

```
P=/home/mandrake/.claude/projects/-home-mandrake-rm-bench
python3 src/RimMandrake/Utils/context_ledger.py $P/f1f1cbb7-626b-4fdc-a828-d12e07d55c4e.jsonl --items 40
python3 src/RimMandrake/Utils/context_ledger.py $P/2416c2f1-0678-4db4-b88b-01a1a4327511.jsonl --items 40
```

Unit: TOKENS. Each main-thread API call records its usage; its context (input + cache read + cache write) is a
measured token count. The growth from one call to the next is measured. Inside one step, the call's own output takes
its measured `output_tokens` (thinking takes its measured `thinking_tokens`), and the inputs that arrived in the step
(tool results, hook text, notices, his words) share the rest by their characters. So each total below is measured,
and its split inside one step is by characters. An image weighs as 4,000 characters in that split. The checks:

- The categories sum to the last measured context (546,573 and 438,800). No step shrank, so nothing is unallocated.
- Thinking in f1f1cbb7 sums to 60,570 tokens, the same as the session's own `cost-state` record (`thinkingTokens`).
- Thinking stays in the context: no step shrank after a turn with thinking.

## The main cause: a false restart hold, now fixed

- f1f1cbb7 woke at 9:57 AM PST at 96,383 tokens. It crossed the line at 3:02 PM PST (400,449 tokens). [measured]
- The Dispatcher asked for its restart at about 3:06 PM PST (418,839 tokens). The window's own two RimSage MCP servers
  held that restart for over 3 hours, read as background commands. The window went on working, to 546,573 tokens at
  6:16 PM PST: 146,124 tokens past the line, 127,734 of them after the restart was asked. [measured]
- The fix: `6a239b4d` (page `design/specs/2026-12-04-restart-hold-not-mcp/boundary.md`), with the fresh reader's test
  repair `33cd16f3`. Before the fix, the morning window 2416c2f1 had the same hold (it peaked at 438,800 tokens).
- Below the line the growth was gradual: about 300,000 tokens over 5 hours of work. Apart from the fixed start and the
  role file read (26,210 tokens), no single input was over 10,200 tokens. So the line is reached by many ordinary
  reads, and the hold decided how far past it went.

## Tokens by kind, largest first

| kind | f1f1cbb7 tokens | share | 2416c2f1 tokens | share |
|---|---:|---:|---:|---:|
| the wake and the role file (wake prompt, role file reads, wake output, his words) | 65,374 | 12.0% | 40,241 | 9.2% |
| the window's own thinking (kept in the context) | 60,570 | 11.1% | 14,356 | 3.3% |
| the window's other commands (Bash command text) | 57,633 | 10.5% | 41,445 | 9.4% |
| log reads (conductor log, task output, journalctl) | 54,194 | 9.9% | 34,420 | 7.8% |
| CLAUDE.md files, once at the start | 51,800 | 9.5% | 51,788 | 11.8% |
| item reads (`rimflow show`, item prose) | 47,294 | 8.7% | 7,424 | 1.7% |
| briefs written in the window | 28,619 | 5.2% | 14,774 | 3.4% |
| tool definitions, once | 26,250 | 4.8% | 26,244 | 6.0% |
| scripts written in the window (`python3 - <<`) | 22,770 | 4.2% | 8,517 | 1.9% |
| status reads (pipe show, status, query, acct) | 20,921 | 3.8% | 13,270 | 3.0% |
| log appends and ledger notes written | 17,911 | 3.3% | 4,003 | 0.9% |
| the window's own text | 13,435 | 2.5% | 11,226 | 2.6% |
| code reads (sed -n, grep -n, git show) | 12,048 | 2.2% | 15,543 | 3.5% |
| skill, agent and tool lists, once | 11,117 | 2.0% | 11,128 | 2.5% |
| hook messages on each prompt | 9,459 | 1.7% | 13,515 | 3.1% |
| monitor events (Conductor log lines) | 6,942 | 1.3% | 10,873 | 2.5% |
| publish and git | 5,954 | 1.1% | 2,415 | 0.6% |
| background-task notices | 5,833 | 1.1% | 964 | 0.2% |
| system prompt, once | 5,447 | 1.0% | 5,446 | 1.2% |
| files written in the window | 5,396 | 1.0% | 3,282 | 0.7% |
| run-end wakes (Stop hook and queued) | 4,552 | 0.8% | 19,832 | 4.5% |
| other file reads (2416c2f1: two whole reviews) | 0 | 0% | 59,347 | 13.5% |
| images read | 0 | 0% | 9,478 | 2.2% |
| the rest (other Bash, rule files, small tools, his words) | 13,054 | 2.4% | 19,268 | 4.4% |

The fixed start of every window is about 96,000 tokens: CLAUDE.md files, tool definitions, the skill list and the
system prompt. His words to the window were 520 tokens (f1f1cbb7) and 235 tokens (2416c2f1).

The largest single inputs of f1f1cbb7, after the fixed start: the Read of `roles/conductor.md` (26,210 tokens), the
wake's second status block (`seat_restart.py words`, the account, helpers, games, pipe and log tail, 10,106), a grep of
the conductor log for the old window's state note (9,353), two whole items by `rimflow show` (8,111), and the restart
wake with `handoff.py --wake` in one call (7,367; the same 7,520 characters of his words printed twice). In 2416c2f1
they are a Codex review read whole (37,660) and a saved tool result read whole (21,687), both for the Conductor review.

## The five largest avoidable sources, each with a cheap change

1. **The false restart hold: 146,124 tokens past the line.** Fixed at `6a239b4d`. In this run, the hold line that
   repeats on each prompt while a real hold stands is cut: each command to 160 characters, the reason to one clause
   (826 characters to 251 for one log watcher; promise `hold-line-is-short`).
2. **The wake and the role file: 65,374 tokens.** The role file was read whole (58,034 characters), read again in
   part (10,842), and printed again by `cat` with `CONDUCTOR.md` (14,245). The cheap change is landed: `da1ed964`
   (10:23 AM PST, after this window woke) split the role file into cards, so a wake now reads 6,850 characters of
   identity and role file. In this run: a second short wake no longer prints his cut words again (promise
   `cut-words-print-once`; about 3,700 tokens per wake).
3. **Log reads: 54,194 tokens in 60 reads.** The window reads the conductor log by time range with `awk` and `grep`,
   while its own Monitor already delivers each escalation line. Change: one reader that prints the log lines since this
   window's last read, with a line cap and the count of lines left out.
4. **Item reads: 47,294 tokens in 32 reads.** Most of them ask how a helper run ended. Change: a `rimflow show
   --brief` form (state, title, open criteria, last note), and the run-end wake already carries the run's last message.
5. **What the window writes: 74,696 tokens** (briefs 28,619, inline scripts 22,770, log appends and notes 17,911, files
   5,396). Each brief carries its own `## Rules for this run` block, though the launcher's footer already carries most
   of those rules; the state note for the next window is a hand-written log append. Change: the brief card names only
   what the footer lacks, and step 5's wake screen replaces the hand-written state note.

Seen and not cheap: the thinking kept in the context (60,570 tokens; the harness keeps it), and the CLAUDE.md files at
every start (51,800 tokens, paid by every window of every seat; only a shorter root `CLAUDE.md` reduces it).

## Fixed in this run, and what goes to step 5

- Fixed, test first, red on the parent: the short hold line (`selftest_restart_hold_not_mcp.py`,
  `t_hold_line_is_short`) and the cut words printed once (`selftest_wake_reads_once.py`, `t_cut_words_print_once`).
- For step 5 of the Conductor rebuild (`design/specs/2026-12-04-conductor-review/summary_and_plan.md`, "One wake
  screen"): sources 3, 4 and 5 above. Each changes what the window reads or writes at each act. Step 5's wake screen
  and short judgment records are where they belong. The long documents read whole in 2416c2f1 (59,347 tokens) belong to
  the design-talk card: a subagent reads a long review and returns its findings.
