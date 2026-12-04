# Part A: what guides the Conductor

Gathered 2026-12-04 from a clone level with origin/main at 5:15 AM PST, and from the Conductor window transcripts of 2026-11-27 4:00 AM PST to 2026-12-04 5:18 AM PST. Sizes are characters (Python `len` of the file text), MEASURED. "Windows" means the 64 interactive Conductor windows of the week (transcripts in `~/.claude/projects/-home-mandrake-rm-bench/` with entrypoint `cli`; the 6 `sdk-cli` transcripts there are the scheduled findings judge, not the Conductor). Read counts are MEASURED from the windows' Read tool calls and Bash calls that print the file (`cat`, `sed`, `head`, `tail`, `grep`, `awk` on the path), extracted by `/mnt/d/ClaudeWork/scratch/conductor_review/extract.py`.

## The material, copied whole into `guiding/`

| file in this packet | what it is | characters | when the Conductor meets it |
|---|---|---|---|
| `guiding/wake_prompts.md` | `src/RimMandrake/Utils/install_wt_seat_profiles.py` lines 140-196 (LAUNCH, WAKE_PROMPT, RESTART_WAKE_PROMPT), `seat_restart.py` lines 115-141 (relaunch prompts), the built CONDUCTOR command line (model `claude-fable-5-2`, effort `low`) | 10454 | The first prompt of every window. A fresh launch (boot, fleet launch, account switch) gets WAKE_PROMPT["BENCH"] (525 characters); a relaunch after a Dispatcher restart gets CONDUCTOR_PROMPT or CONDUCTOR_STOP_PROMPT. Of the 64 interactive windows of the week, 8 began with WAKE_PROMPT and 56 with CONDUCTOR_PROMPT (MEASURED, see B_events.md). |
| `guiding/CONDUCTOR.md` | `infrastructure/agents/CONDUCTOR.md` | 1243 | Injected at every window start by the SessionStart hook (set_session_title.py) as the identity text, with a "What changed while you were away" block. 0 of 64 windows also read the file with a tool (MEASURED). |
| `guiding/roles_conductor.md` | `src/RimMandrake/rimflow/roles/conductor.md` | 65681 | Read at wake by instruction of CONDUCTOR.md ("Read it at wake"). 64 of 64 windows read it, in 81 Read/cat calls (MEASURED). The Read tool cuts it at line 694 of 826 (the read notice; `wc -l` gives 825) (25,283 tokens), so a window reads it in two calls. |
| `guiding/roles_conductor_restart.md` | `src/RimMandrake/rimflow/roles/conductor_restart.md` | 10936 | On demand: conductor.md line 137 points at it for the restart mechanics. 3 of 64 windows read it (MEASURED). |
| `guiding/roles_messenger.md` | `src/RimMandrake/rimflow/roles/messenger.md` | 2971 | The role of the Messenger window (Sonnet, since 2026-12-03), not of the Conductor. The Conductor meets its output: his words through the door arrive by the Stop hook (hooks file). 3 of 64 windows read the file (MEASURED). |
| `guiding/repo_CLAUDE.md` | `CLAUDE.md` (repo root) | 86878 | Loaded by Claude Code into the first user message of every window (86,977 characters in the 2026-12-04 window). |
| `guiding/user_CLAUDE.md` | `~/.claude/CLAUDE.md` | 34100 | Loaded by Claude Code into the first user message of every window (33,852 characters in the 2026-12-04 window). |
| `guiding/memory_MEMORY_index.md` | `~/.claude/projects/-home-mandrake-rm-bench/memory/MEMORY.md` (the index only) | 16888 | Loaded by Claude Code into the first user message of every window (17,045 characters). The memory folder holds 82 files: MEMORY.md and 81 other .md files (MEASURED: `ls ~/.claude/projects/-home-mandrake-rm-bench/memory/ | wc -l` = 82; `ls .../memory/*.md | grep -v MEMORY.md | wc -l` = 81). The other files are not copied here. |
| `guiding/CHARTER.md` | `infrastructure/agents/CHARTER.md` | 20317 | On demand: CLAUDE.md and CONDUCTOR.md bind the window to it. 2 of 64 windows read it (MEASURED). |
| `guiding/Agent_Policy.md` | `infrastructure/agents/Agent_Policy.md` | 27869 | On demand (model ladder, subagent rules). 0 of 64 windows read it with a tool (MEASURED). |
| `guiding/delegation_policy.md` | `design/RimMandrake/delegation_policy.md` | 19593 | On demand (what the Conductor may decide). 1 of 64 windows read it (MEASURED). |
| `guiding/standing_rulings_headings.md` | headings of `design/RimMandrake/standing_rulings.md` with each section's size (the file itself is 325,358 characters and is not copied) | 9617 | On demand, one section at a time, where CLAUDE.md points at a section. 15 of 64 windows read from it, in 21 calls (MEASURED). |
| `guiding/hooks_in_conductor_window.md` | `.claude/settings.json`, `~/.claude/settings.json`, and real samples of each hook's text | 23700 | SessionStart at each window start; the OWED line on each typed message; run-end wakes and door messages by the Stop hook; others as named in the file. |
| `guiding/samples_wake.md` | real outputs of `handoff.py --wake`, `seat_restart.py wake --seat BENCH --gen ...` and `seat_restart.py wake --seat BENCH --full` | 42272 | The first commands of each window (the wake prompts order them). The full wake is run on demand. |
| `guiding/samples_closeout_handoff_quickcheck.md` | `conductor_closeout.py` docstring and a real run, a real close-out block from the Conductor log, two real `handoff.py --check` outputs, the headless quick check's schedule row, two real quick-check prompts and their results | 33016 | The close-out at a goodbye or a context restart; the handoff check when the window says HANDOFF READY; the quick check is a separate headless Opus run (not the window): its reports reach the window through the Conductor log and the wake. |
| `guiding/handoff_skill_SKILL.md` | `~/.claude/skills/handoff/SKILL.md` (user-level handoff skill, symlink into ~/dev/MandrakeWorkflows/skills/handoff) | 16947 | When a prompt says "wake" or a handoff phrase, by the user-level rule. 0 Skill calls named handoff in the week's 64 windows (MEASURED: Skill tool calls by name; question-card 28, night-shift-orchestration 2, rimflow-operations 3, using-rimflow 1, effort-high 1, deep-design-3x2 1, chatgpt-consult 1). |

The launch line of the CONDUCTOR profile: `claude_bounded.sh --dangerously-skip-permissions --name 'CONDUCTOR' --model claude-fable-5-2 --effort low --remote-control 'CONDUCTOR' '<WAKE_PROMPT>'`, inside `seat_loop.sh BENCH` (full line in `guiding/wake_prompts.md` §1). MEASURED: `install_wt_seat_profiles.build("BENCH")`. The live first API request of window ec631506 (2026-12-04) carried `"model": "claude-fable-5-2"`, `"output_config": {"effort": "low"}`, `max_tokens` 128000 and adaptive thinking (MEASURED: its `api-request` record).

The headless quick check is a different agent: role `Conductor` in `dispatcher_schedule.json`, model `opus`, run by `claude -p` in `/home/mandrake/rm/roles/Conductor` at 08:00 and 20:00 local and on incidents (run-now). Its instructions are the same `roles/conductor.md`. In the week it ran 75 times: 12 slot runs and 63 incident run-nows (MEASURED: the `Trigger:` line of each `rm-role-conductor-*.prompt.md` in `D:\ClaudeWork\rimmandrake\dispatcher\roles` modified since 2026-11-27T12:00Z).

## What enters a fresh window's context on its first turn, in order

Measured on window ec631506-9bc8-404b-96c8-d3098d02c604, a fresh launch with WAKE_PROMPT at 2026-12-04 12:35 UTC (4:35 AM PST), the newest fresh window of the week. Source: the transcript's `api-request-shape`, `api-request-blob` and `prompt_snapshot` records, which hold the exact request that Claude Code sent. A relaunched window (CONDUCTOR_PROMPT) gets the same blocks except row 17, where the relaunch prompt is 600-700 characters.

| # | text | where | characters |
|---|---|---|---|
| 1 | Claude Code system prompt (harness) | system | 14434 |
| 2 | Tool definitions: 17 tools (Agent 4,867, Artifact 26,683, AskUserQuestion 5,368, Bash 3,798, Workflow 5,837, SendFeedback 5,618, ScheduleWakeup 4,778, others) | tools | 71168 |
| 3 | SessionStart hook text: identity (CONDUCTOR.md) and "What changed while you were away" | system addition | 2209 |
| 4 | Environment block (harness) | system addition | 1777 |
| 5 | Deferred tools list (harness) | system addition | 735 |
| 6 | MCP servers still connecting (harness) | system addition | 503 |
| 7 | Agent types for the Agent tool (harness; includes the rm-* agents of this repo) | system addition | 6157 |
| 8 | Artifact tool instructions (harness) | system addition | 2077 |
| 9 | Skill listing (every registered skill with its description) | system addition | 30050 |
| 10 | UserPromptSubmit hook: the OWED line | system addition | 188 |
| 11 | Reminder header ("Codebase and user instructions are shown below...") | first user message | 213 |
| 12 | `~/.claude/CLAUDE.md` | first user message | 33852 |
| 13 | repo `CLAUDE.md` | first user message | 86977 |
| 14 | `memory/MEMORY.md` (auto-memory index) | first user message | 17045 |
| 15 | userEmail context (harness; the address is not copied here) | first user message | 1465 |
| 16 | Git attribution reminder (harness) | first user message | 878 |
| 17 | The wake prompt (WAKE_PROMPT["BENCH"]) | first user message | 525 |
| | **Total before the first reply** | | **270253** |

MEASURED total in tokens: the first assistant record of the window reports `input_tokens + cache_read_input_tokens + cache_creation_input_tokens` = **96,647 tokens** for this request.

Then, in the same first turn, the window ran the wake (these entered the context before its first reply to him; MEASURED from the same transcript):

| # | text | where | characters |
|---|---|---|---|
| 18 | `handoff.py --wake` output | tool result | 4715 |
| 19 | `roles/conductor.md`, Read lines 1-694 (cut by the Read tool at 25,283 tokens) and a truncation notice | tool result | 58636 |
| 20 | `roles/conductor.md`, Read from line 695 to the end of the file | tool result | 10842 |
| 21 | `rimflow seat ready` and other first checks (one Bash call) | tool result | 19211 |
| 22 | `seat_restart.py wake --seat BENCH --full`, cut by the window to 1,500 columns and 120 lines | tool result | 19936 |

In this window the first reply to him came only at the end of the first turn: 54 tool calls and 35 minutes after the wake prompt (12:35:49 to 13:11:10 UTC), with the context at **249,578 tokens** at the reply (MEASURED: usage of the assistant record that ended the turn). See D_conductor_acts.md for the same measure over other windows.
