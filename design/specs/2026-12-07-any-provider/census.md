# CENSUS: the places where one provider works and another does not (2026-12-07)

Item `RIMMANDRAKE_MAKE_PIPELINE_JOINTS_WORK_FOR_ANY_PROVIDER`. The order (the user, 2026-12-07): the pipeline takes Claude,
GPT or Gemini almost anywhere along its length, as the accounts allow. Providers here: Claude (harness Claude Code), GPT
(harness Codex, `codex exec` through the one door), Gemini (harness `agy --print`; it can also run a `claude-*` model).
Readings are marked: **measured** (read or run in this session) or **read** (read from code, not run).

## Repaired in this run

| joint | takes from / hands to a run | Claude | Codex | Gemini (agy) | harm before | repair |
|---|---|---|---|---|---|---|
| Set-down judge (`set_down_judge.py`, `filing_gate.py`) | reads the filing run's transcript | works | **was off**: judge log, measured 2026-12-07: 32 of 32 Codex-unit results read `off: no CLAUDECODE` | **repaired 2026-12-09** (`RIMMANDRAKE_GIVE_THE_SET_DOWN_JUDGE_A_READER_FOR_AGY`, measured on Archmagi): reads `transcript.jsonl` via `ANTIGRAVITY_CONVERSATION_ID` or `conversation_summaries.db` | a Codex or Gemini run's set-down passed unread | `harness_transcript.py`: one `find(env)` and one `entries(path)`, one small reader per harness (Claude Code, Codex, `agy`); `wanted()` asks "a harness run or pipeline run?", not "Claude Code?". Measured on real Claude, Codex and `agy` transcripts. |
| Lost `CLAUDECODE` (19 detached Claude runs of 2026-11-30, 2026-12-01) | same | judged, then off | n/a | n/a | the same unread set-downs | The judge no longer rests on that one variable: it takes `CLAUDE_CODE_SESSION_ID`, `CLAUDE_CODE_ENTRYPOINT`, or the run's `RM_ROLE_UNIT`, and with no session id the newest recent transcript of the run's own folder. **The cause of the loss is still not found.** |
| End of a whole job (`job_clone_return.finish_job`) | hands the Conductor `done.json` | a Claude helper's run end names each unresolved filing refusal (`detached_helper.filing_refusal_lines`) | **nobody read them** (read) | same | a refusal that the run never answered was recorded and then ignored | `finish_job` puts `filing_refusals` on `done.json` (the same `run_end_lines`). |
| Gemini try cut at 3,600 s (`gemini_lane.run`) | the `agy` call's wall limit | no wall limit | 7,200 s default (`agent_runner.run`) | **3,600 s: it was `codex_lane.GIT_TIMEOUT_S`, a git call's limit**; voided a mod ticket's try on 2026-12-07 (read in code, measured by test) | a one-hour cut of a session that the worker's own guard lets run 24 h | `gemini_lane.RUN_HANG_S` = 24 h, the worker's `WHOLE_SESSION_HANG_S`. |

Tests: `selftest_filing_gate.py` (three tests for the judge's reader, one for the job end), `selftest_gemini_lane.py`
(`t_a_gemini_session_is_not_cut_by_the_git_limit`). Boundary page: `design/specs/2026-11-24-filing-gate/boundary.md`.

## Other joints found (not repaired; with their size)

| joint | Claude | Codex | Gemini | harm | size of the repair |
|---|---|---|---|---|---|
| Stop hook that holds a helper run until each filing refusal is answered (`.claude/hooks/filing_refusal_before_stop.py`) and every other repo hook (dozens under `.claude/hooks`: PreToolUse guards such as `block_blanket_git_stage`, `block_worktrees`, `block_shared_tree_merge`) | runs (`.claude/settings.json`) | **does not run.** `~/.codex/hooks.json` has the same event names (Stop, PreToolUse, …) but holds only the Augur telemetry tap. **measured** | **does not run** (`agy` has no known hook layer; **unmeasured**) | a Codex or `agy` whole job ends with refusals open and without the shared-tree guards. The git-level guards (`./publish`, pre-push hooks) are harness-independent and still hold. | LARGE: see "For the user's decision" |
| Roles that can name a provider | all | Stage 3 build (`build_provider`), and steward runs: route-back, form repair, fault repair, offline fixer, non-resuming holder (`steward_provider`); also whole jobs and Conductor jobs (`rm-codex-job-*`, `rm-gemini-job-*`, `rm-codex-lane-*`) (read, `maturation_dispatch.py:234`, `whole_jobs.py:31`) | same | Designer, blind challenge and examiners, coverage judge, the Test Pilot and bridge drivers, the walk brief, Operations and the Conductor have **no provider setting: Claude only** (read: `roles/*.md`, `role_launch.py`) | the Claude account is the only door for these | MEDIUM each; see "For the user's decision" |
| Launch door | `detached_helper.py launch --model fable\|opus\|sonnet` (Claude models only) | `whole_jobs.py` / `codex_lane.py` / `gpt_door.py agent` | `run_gemini_job.py`, `gemini_lane.py`, `gemini_worker.py` | three launch doors with three record shapes (run record, job folder, lane record) | LARGE |
| Sign of life (`run_alive.py`, "its transcript grew") | reads the Claude transcript | not read: a Codex job has only the 60 h hang guard (`WHOLE_JOB_HANG_S`) | not read: `run_gemini_job` stops a job only when a round adds no line to `progress.md` | a silent hung Codex run holds a slot and a clone for hours before anything notices | SMALL to MEDIUM: `harness_transcript.find` now locates a Codex rollout; `run_alive.silence` can take its mtime. Not done: it needs the unit-to-rollout link for jobs, which is **unmeasured** |
| Spend metering | per-run usage from the transcript | measured from the rollout (`agent_runner.rollout_usage`), `UNMEASURED` when absent | `gemini_lane.run` records account, provider and model only: **no usage field** (read) | Gemini spend reaches the account plan only through the Augur pool reading | SMALL if `agy` prints usage: **unmeasured** (no `agy` on this machine) |
| Resume by session id (`--resume`), `claude -p` bare calls, `--agent` | works | `fresh_read_beside` resumes a Codex thread (`CODEX_THREAD_ID=resume`); `agent_runner.run(agent=…)` prepends `.claude/agents/<name>.md` | neither: a fresh `agy` round each time by design (`run_gemini_job`: "no --continue") | a long Gemini job continues from `state.md` and `progress.md`, not from a carried context | none needed |
| Skills (`~/.claude/skills`, the Skill tool) | loaded | `~/.codex/skills` exists; the whole-job rules tell Codex to read `CLAUDE.md` (`run_codex_job.RULES_WHOLE`) | not loaded: reads `CLAUDE.md` only if the prompt says so | a skill-only rule is not seen | none: the prompt carries the rules |

## Tied by ruling (not a defect)

- **The one Codex door.** All Codex work goes through Dispatch (`gpt_door.py`), one sign-in folder. No API key. Standing ruling
  §One Codex door, one sign-in.
- **The Codex leave line (25% of the Codex week) and the account lines** (`./acct`). A job sent to Codex or Gemini obeys them;
  Claude jobs obey theirs.
- **Blind boundaries.** The fresh reader of a fix, the blind round (Stages 4 and 5), a judge that did not make the work: each
  starts fresh and may be a different harness on purpose (`fresh_read_beside.read_with_codex`). A resume never crosses one.
- **The set-down judge is one bare Claude call whatever harness filed** (`claude -p`, no tools): a judge is a separate
  context; its model is the environment's alias. A Codex run's set-down is judged by Claude, not by itself.
- **Mod builds on Claude by default** (item `RIMMANDRAKE_ROUTE_LIST_TICKETS_TO_GEMINI_CLAUDE_KEEPS_MOD_BUILDS`, `codex_lane.py`); the
  provider setting overrides it.
- **No Claude run from a Codex job** (`run_codex_job.RULES_WHOLE`: "Never start a Claude run"): a rule of the whole-job brief, written under the user's order of 2026-12-01 to route whole items to Codex.

## For the user's decision

1. **A hook layer for Codex and `agy` runs (the Stop hold and the shared-tree guards).**
   - Buys: a Codex or Gemini whole job is held at its end while a filing refusal is open, and meets the same
     `PreToolUse` guards a Claude helper meets.
   - Costs: days. The Codex hook payload and its "block" answer must be measured first (**unmeasured**); `~/.codex/hooks.json`
     is user-level, shared by every Codex use on the machine and owned by the Augur tap, so the entry needs a
     machine-by-machine install and an `agy` equivalent that may not exist.
   - Cheaper: (a) what is done now: the refusal is on `done.json` and the Conductor wake shows it (small, landed);
     (b) put the Stop-hold's rule in the whole-job prompt (`RULES_WHOLE`): "end only when `rimflow` shows no refused filing";
     (c) rely on the git-level guards (`./publish`, pre-push), which already hold for every harness.
   - Recommendation: (a) plus (b); build the hook layer only if a Codex whole job is seen to end on an open refusal.
2. **A provider for the roles that have none** (Designer, blind round, coverage judge, walk brief).
   - Buys: those stages run when the Claude account is at its line.
   - Costs: a prompt and a harness adapter for each role (each role file assumes Claude Code's tools and `Agent`), and
     a fresh calibration of each judge on the new model (the judge brief rule: a judge is calibrated).
   - Cheaper: the build and steward settings already take any provider; extend by one role at a time, starting with the
     one that blocks most when Claude is at its line.
3. **One launch door** for all three providers (a launcher, a record shape).
   - Buys: one place to see, stop, resume and meter a run.
   - Costs: a rewrite of three launchers and their records; weeks.
   - Cheaper: one read-only adapter that lists live runs of all three (`whole_jobs.fleet_runs` already does for jobs).

## Untested

- A live Codex run filing a set-down: the shell's `CODEX_THREAD_ID` is not measured here. The reader falls back to the run's
  own folder, which is tested against a fixture rollout.
- Any `agy` behaviour: `agy` is not on this machine; the Gemini rows are read from code.
