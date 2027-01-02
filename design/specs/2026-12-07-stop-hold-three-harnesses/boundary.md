# BOUNDARY: the Stop hold for Claude, Codex and Gemini runs, with the start canary

Code: `src/RimMandrake/rimflow/stop_hold.py` (the Stop hold, three harness adapters, repo hook installer, start canary,
route-down book and Codex trust / Claude `--bare` checks), `.claude/hooks/filing_refusal_before_stop.py` (Claude
adapter delegating to `stop_hold.py`), `.codex/hooks.json`, `.agents/hooks.json`, and the start-canary wiring in
`src/RimMandrake/rimflow/run_codex_job.py`, `src/RimMandrake/rimflow/run_gemini_job.py`,
`src/RimMandrake/rimflow/detached_helper.py`.
Tests: `src/RimMandrake/rimflow/selftest_stop_hold.py`, one `t_` test per promise, with the promise's name.
Item: `RIMMANDRAKE_BUILD_STOP_HOLD_THREE_HARNESSES_START_CANARY` (slice 33 of
`design/specs/2026-12-07-one-decider/design.md` sections 11.1, 11.2, 11.4 and 15).
Failure that happened: Gemini and Codex filings passed with their refusals unanswered, because the Stop hook ran only on
Claude Code; and all three harnesses fail open on a crashing, malformed-JSON or timed-out hook (measured 2026-12-07 in
`~/dev/Dispatch/docs/research/2026-12-07-hooks-across-harnesses/FINDINGS.md`).

Offline simulation: no. The Stop hold, adapters, hook config installer and start canary are small deterministic code. The
tests run the real hook script, real canary subprocess, real launchers with fake providers, and the real Augur tap
scripts against isolated scratch directories and scratch repositories.

## ACCEPTS

- **harness.** One of `"claude"`, `"codex"`, or `"agy"`. Any other value raises `ValueError`.
- **unit and state.** `RM_ROLE_UNIT` (empty in an interactive window, where the hold allows the end at once),
  `RM_DISPATCHER_STATE` (holding `filing_refusals/<unit>.jsonl`, default `doorbell.DEFAULT_STATE`),
  `RM_STOP_BLOCKS_DIR` (per-unit block counter directory, default `tempfile.gettempdir()`), and `RIMFLOW_LEDGER` (for
  `order_signals.unordered_sets`).
- **repo or clone root.** A directory holding (or receiving) the harness's repo-level hook config:
  `.claude/settings.json`, `.codex/hooks.json`, or `.agents/hooks.json`.
- **route-down book and alarm store.** `<state>/stop_hold_routes_down.json` (or `RM_STOP_HOLD_ROUTE_DOWN`) and
  `refusal_contract`'s alarm store (`RM_REFUSAL_DIR`, subject `stop_hold_canary:<host>:<harness>`, id
  `REFUSAL_NOTHING_COULD_EVER_PASS`). Under a test process (`test_process.under_test()`) without redirected state dirs,
  the canary never writes live state.

## DOES NOT SURVIVE (not promised)

- **Dispatch's `door_agent.py` CLI flags.** On Archmagi (Codex CLI 0.167.0), `codex exec --help` supports
  `--dangerously-bypass-hook-trust` and does not yet have `--trust` (which Codex 0.174.0 added). Dispatch's external
  `door_agent.py` does not pass either flag yet; `stop_hold.codex_trust_args()` returns the flags supported by the
  installed `codex exec` for callers and slice 14's Codex launch adapter.
- **A model that ignores three consecutive holds.** After `MAX_BLOCKS` (3) holds, the hook lets the run end so it cannot
  loop forever; the job's end record (`done.json` `filing_refusals` or `detached_helper.finish`) still carries every
  unanswered refusal.
- **Pre-tool-use guards.** Built one guard at a time on a seen harm (design section 11.3), outside this slice.
- **Unmeasured live harness interactions outside this machine.** Live Codex API calls are under the 25% weekly leave
  line at build time; Augur tap coexistence is verified against the real `codex_hook_tap.sh` and `agy_status_tap.sh`
  scripts and hook config preservation.

## PROMISES (each one is owed a check of the same name)

- **each-harness-holds-on-unanswered-refusal-and-allows-clean-end.** For each of `claude`, `codex` and `agy`, a unit
  with an unanswered filing refusal is held with exit 0 and JSON on stdout in that harness's answer form (`claude` and
  `codex`: `{"decision": "block", "reason": ...}`; `agy`: `{"decision": "continue", "reason": ...}`) naming the ticket
  id, title and the three resolution flags (`--did-it`, `--not-now`, `--not-worth-it`); never by exit code alone. A unit
  with no refusal, a resolved refusal, or an empty `RM_ROLE_UNIT` is allowed to end cleanly (`claude`: empty stdout;
  `codex`: `{}`; `agy`: `{"decision": "stop"}`).
- **hold-allows-end-after-three-blocks-with-refusals-on-end-record.** For each harness, the Stop hold blocks 3 times
  (`stop 1 of 3`, `stop 2 of 3`, `stop 3 of 3`), and on the 4th stop lets the run end (noting so on stderr) while the
  run's end record (`job_clone_return.finish_job` `done.json` `filing_refusals` for Codex and Gemini, and
  `filing_gate.run_end_lines` for Claude) still carries the unanswered refusals.
- **crashing-bad-json-or-timeout-hook-fails-canary-and-blocks-start.** At job start, the canary plants one synthetic
  filing refusal in an isolated temp directory and executes the harness's configured Stop hook command. A healthy hook
  passes without touching real state. A hook that crashes (exit 1), prints bad JSON, returns an allow or wrong decision,
  ignores the planted refusal, times out past `CANARY_TIMEOUT_S`, or is missing from the config fails the canary, marks
  the `(host, harness)` route down, rings the one alarm (`REFUSAL_NOTHING_COULD_EVER_PASS`, subject
  `stop_hold_canary:<host>:<harness>`), and prevents the job launcher (`run_codex_job.run`, `run_gemini_job.run`,
  and `detached_helper.launch`) from starting the job. A later passing canary clears the route-down
  mark and the alarm.
- **augur-tap-still-writes-session-record-with-hold-installed.** Installing the Stop hold into `.codex/hooks.json` or
  `.agents/hooks.json` preserves any existing hooks (including Augur's `codex_hook_tap.sh` on `Stop` and other events)
  and never modifies `agy`'s `statusLine` settings. Running the real Augur Codex hook tap (`codex_hook_tap.sh Stop`)
  beside the installed Codex Stop hold still writes `$AUGUR_CODEX_STATUS_DIR/sessions/<session_id>.json`, and running
  the real Augur `agy` status tap (`agy_status_tap.sh`) beside the installed `agy` Stop hold still writes
  `$AUGUR_AGY_STATUS_DIR/sessions/<conversation_id>.json` and `latest.json`, while the Stop hold still holds open
  refusals.
- **repo-hooks-installed-codex-trust-flags-and-no-claude-bare.** Repo-level `.claude/settings.json`,
  `.codex/hooks.json`, and `.agents/hooks.json` exist, parse as valid JSON, and wire the Stop hold for their harness.
  Installing into a clone that lacks them adds the hook config cleanly and removes launcher-created hook files on
  cleanup so clone return sees no untracked files. `codex_trust_args` returns only flags supported by `codex exec`, and
  `check_no_claude_bare` refuses `claude --bare` (which `detached_helper.launch_argv` never emits).
- **unreadable-refusals-or-unwritable-counter-never-loops.** An unreadable refusal record prints `could not look` to
  stderr and lets the run end without crashing. An unwritable block counter prints `did not run` to stderr and lets the
  run end. Unordered ticket sets under one `--caused-by` parent (`order_signals.unordered_sets`) are held on all three
  harnesses.
- **agy-hook-runs-from-its-hooks-folder.** agy runs a Stop hook with its working folder at `.agents/` (a probe with the
  real agy on Archmagi, 2026-12-14). The committed and the installed agy command climb to the clone first (`cd
  "$(git rev-parse --show-toplevel)"`), and the start canary runs agy's hook from `.agents/`, so a command that works
  only from the clone root fails the canary. (The relative command failed 4,249 times in Archmagi's agy logs to
  2026-12-14 and never held an agy job; found by `RIMMANDRAKE_A_LANE_JOB_THAT_HANGS_ON_A_DEAD_CHILD`.)
- **a-test-that-patches-under-test-rings-no-live-alarm.** A test that patches `test_process.under_test` to False and runs
  the canary writes its own route book and never the live alarm store. The open row that such a test left would hide the
  first real canary failure.
- **a-unit-absent-from-the-ledger-skips-the-ledger-parse.** Before it parses the whole ledger for the run's sets, the
  hook searches the raw bytes of each ledger file for the unit's JSON string. When no file holds it, the run filed
  nothing, the hook gives the same answer and parses the ledger 0 times; a unit present in a file is parsed once as
  before. A unit that JSON escapes, or a file it cannot read, goes to the parse. (Waste read 58, 2026-12-16: every
  Stop of every job had parsed the 69.9 MB ledger, 0.45 s CPU and 243 MB peak memory on the Desktop.)

- **a-run-is-held-while-a-scratch-clone-it-made-holds-work.** A run in its own `claude-seat` scope is held while a scratch
  clone that it made (`scratch_clone.left_by_run`: born after the run's launch and named in its own tool calls) holds work
  nowhere else. The reason names each folder and what it holds. The same 3-block cap applies, and a scan that cannot look
  lets the run end. (Failure that happened, 2026-12-28: a run ended with 6 scratch clones outside its seat folder, asked
  by a note only to delete them; `disk.pool_breach` rang, work_belt-20261229005325.)
- **a-run-without-unbounded-bg-wait-is-held-while-its-subagent-runs.** Detached launches, role launches, and
  `claude_bounded.sh` default `CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0` so Claude Code `-p` waits indefinitely for
  running background subagents and wakes the model when they finish instead of stopping them after 10 minutes (four
  detached runs lost subagent work to that ceiling, including Graffiti port `1797460604` on 2026-12-16). In any Claude
  run without `CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0`, the Stop hold inspects `<session>/subagents/agent-*.jsonl`
  directly (hermetic, stale cutoff `SUBAGENT_STALE_S = 3600` covering detached `BASH_MAX_MS` waits) and holds the turn
  while any subagent is alive (naming each live subagent, under its own `MAX_BLOCKS` counter so subagent waits never
  spend the run-end filing-refusal counter; malformed hook stdin or an unreadable transcript reports `could not look`
  and lets the run end). When `CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0` is set, Stop does not burn its blocks while
  Claude Code waits to wake the model.

## LIMITS

- **`MAX_BLOCKS = 3`.** Maximum Stop blocks per unit before the hold lets the run end. Danger guarded: a model that
  answers DONE again without repairing the refusal would loop without end. Evidence: measured 2026-12-07 in
  `~/dev/Dispatch/docs/research/2026-12-07-hooks-across-harnesses/FINDINGS.md` (Codex answered DONE again without
  complying in 2 of 6 measured holds); design section 11.1 specifies 3 blocks.
- **`CANARY_TIMEOUT_S = time_budget.CALL_S` (1800 s).** Hang guard for executing the start canary's Stop hook subprocess
  (overridable via `timeout_s=` for tests or harness-specific bounds). Danger guarded: a hung hook would fail open
  under all three harnesses (measured 2026-12-07) or stall job pickup forever, while a tight timeout could falsely mark
  a route down on a heavily loaded machine. Evidence: `time_budget.CLASSES["call"]`.
