# BOUNDARY: route journal for every start and its outcome

Item `RIMMANDRAKE_JOURNAL_EVERY_START_WITH_ITS_OUTCOME`. Design: `design.md` section 8 beside this page,
`tickets.md` section `RIMMANDRAKE_JOURNAL_EVERY_START_WITH_ITS_OUTCOME`, and
`design/specs/2026-12-10-who-starts-next/boundary.md` (waiting-start receipts and review-freeze attribution).

Code: `src/RimMandrake/rimflow/route_journal.py` (`journal_path`, `parse_iso_reading`, `record_start`, `record_end`,
`safe_record_start`, `safe_record_end`, `read_entries`, `read_job_usage`, `normalize_usage`, `normalize_outcome`,
`classify_detached_end`, `classify_whole_end`, `classify_lane_end`, `build_card`, `format_card`, `main`),
`src/RimMandrake/rimflow/detached_helper.py` (`main`, `_launch_locked`, `_launch_on_host`, `_journal_detached_start`,
`_journal_detached_end`, `finish`),
`src/RimMandrake/rimflow/list_dispatch.py` (`_router_why`, `execute`, `launch_bundle_row`, `launch`),
`src/RimMandrake/rimflow/run_host.py` (`plan`),
`src/RimMandrake/rimflow/whole_jobs.py` (`run`, `record_end`),
`src/RimMandrake/rimflow/codex_lane.py` (`plan`, `execute`, `reconcile_routed`, `work`),
`src/RimMandrake/rimflow/waiting_starts.py` (`started`, `freeze_cause`, `journal_end`, `restart_frozen`).
Tests: `src/RimMandrake/rimflow/selftest_route_journal.py`, `src/RimMandrake/rimflow/selftest_accept_route_journal.py`,
`src/RimMandrake/rimflow/selftest_waiting_starts.py`.

## ACCEPTS

- **Journal storage**: one JSON-lines file (`RM_ROUTE_JOURNAL`, default
  `/mnt/d/ClaudeWork/rimmandrake/dispatcher/route_journal.jsonl`), locked by `<journal>.lock` with `fcntl.flock` and
  updated atomically via temporary file and `os.replace`. Under a test process with no explicit path or
  `RM_ROUTE_JOURNAL`, `safe_record_start` and `safe_record_end` return `None` without writing. Direct `record_start`
  and `record_end` calls raise `TestWroteLiveJournal` against the live path.
- **Start record**: one line per start with `job`, `kind`, `level`, `reach`, `machine`, `harness` (`claude`, `codex`,
  `agy`), `provider` (`claude`, `codex`, `gemini`), `model`, `effort`, `account`, `unit`, `why_chosen`, `climb_step`,
  `launch_source`, `started_at`, and `missing_start` (`false`). Initial end fields (`ended_at`, `outcome`, `cause`,
  `landed_sha`, `usage`) start as `null`. Missing `job`, `model`, or `account` values store `"COULD NOT LOOK"`, and
  `machine` defaults to `"Archmagi"`. Current callers leave `level` and `reach` as `null` and pass `launch_source`
  (`"detached_helper"`, `"whole_jobs"`, or `"codex_lane"`). Under the 2026-12-22 naming ruling
  (`game_names.machine_id`), `detached_helper` stores `Guardian` as `SteveDesktop` while human-facing text prints
  `Guardian`. After writing the line, `record_start` calls `waiting_starts.started(job, unit, machine)` and logs any
  receipt `OSError` or `ValueError` to stderr without stopping the start.
- **End completion**: completes the last matching start line (matched by `unit`) with `outcome`, `cause`,
  `landed_sha`, `usage`, and `ended_at`. Completion backfills absent, `"unknown"`, or `"COULD NOT LOOK"` start
  metadata without overwriting recorded start facts. Allowed outcomes: `"landed at first start"`,
  `"landed after a climb"`, `"failed"`, `"killed by the system"`, `"left open"`, `"unknown"`. When `waiting_starts`
  is enabled, `record_end` reads `waiting_starts.freeze_cause(unit, ended_at=ended_at)` and calls
  `waiting_starts.journal_end(unit, success, ended_at=ended_at)`. Any non-landed outcome under an active or covering
  review freeze, or an unreadable freeze state, records `"killed by the system"` with that cause. An end with no prior
  start line appends one line marked `missing_start: true`.
- **Usage**: measured token usage when readable; literal `"UNMEASURED"` when absent, zero or unreadable.
- **Card command**: `python3 src/RimMandrake/rimflow/route_journal.py card [--days N] [--journal PATH] [--json]`
  prints counts by kind and by provider and model (`started`, `landed at first start`, `landed after a climb`,
  `failed`, `killed by the system`, `waiting`), suppresses rates below 20 ended jobs, and states that the better
  provider is unknown whenever two providers received different kinds of work. On an unreadable journal (`OSError`),
  `card` prints `COULD NOT LOOK` to stderr and exits `3`. Corrupt JSON lines are skipped, noted on stderr, and counted
  as `unreadable_lines` in `--json` output. `parse_iso_reading` returns a `probe_result` Answer (`value`, `empty`, or
  `could_not_look`).
- **Switch**: none. `safe_record_start` and `safe_record_end` note write failures on stderr and return
  `probe_result.could_not_look` without raising or stopping a start or an end.

## DOES NOT SURVIVE (not promised)

- **Automatic routing or banning from the journal.** The journal file is a record only; no program refuses, holds or
  routes on `route_journal.jsonl`. `job_watch.hands` reads `route_journal.jsonl` only to audit direct and hand
  launches (`launch_source == "detached_helper"`). Start and end lifecycle calls notify `waiting_starts` when enabled,
  and `waiting_starts` never routes or bans models from journal outcomes.
- **Cross-machine live file locking over SSH.** Machines that do not share Archmagi's journal mount write to their
  local journal path. Remote `codex_lane` and `whole_jobs` runs settle their end lines through Archmagi's end step.
  Remote `detached_helper` runs launched from Archmagi with `--host Guardian` write a start line to Archmagi's journal
  via `_launch_on_host`, while Guardian's `detached_helper.finish` writes their end line only to Guardian's local
  journal. `run_host.relay_ends` does not update Archmagi's `route_journal.jsonl`, so those Archmagi rows remain
  `outcome: null` unless a relay completes them.
- **Bounded-cost append-only writes or automatic trimming.** `record_start` and `record_end` read and atomically
  rewrite the whole journal file on every write, and no program trims old lines.

## PROMISES

- **every_start_writes_one_line.** Every start (`record_start`, including hand launches and lane launches across
  Claude, Codex and Gemini) writes one line in the route journal with job, kind, machine, harness, model, effort,
  account, unit, why_chosen, climb_step and launch_source. Multiple starts for one job produce separate lines (one per
  start); a repeated start call for the same unit does not duplicate its line.
- **every_end_completes_its_line.** Every end (`record_end`) completes its matching start line in place with outcome,
  cause, landed_sha, usage and ended_at without adding a second line; an end with no prior start line still writes one
  line marked `missing_start: true`.
- **system_fault_is_never_counted_against_a_model.** A run killed by the system (signal, OOM, machine restart, timeout,
  hang guard, spend stop, pipe stop, route-down void, review freeze, or unreadable review-freeze state) records
  outcome `"killed by the system"`, counts only under `"killed by the system"` on the card, never increments
  `"failed"`, and is excluded from the denominator of the model's landing rate.
- **card_gives_no_rate_under_twenty.** In `build_card` and `route_journal.py card`, any cell with fewer than 20
  model-ended jobs (`landed at first start` + `landed after a climb` + `failed`) shows counts only and no rate; cells
  with 20 or more ended jobs show their rate. Where two providers got different kinds of work, the card states that the
  better provider is unknown.
- **missing_usage_reads_unmeasured.** When usage is missing, empty, zero or unreadable (for example, a Gemini job
  without a usage file or a corrupt `spend.json`), the journal line stores literal `"UNMEASURED"`, never `0` and never
  `None`.
- **journal_never_gates.** The route journal is a record only: no start or end is ever refused, held or routed on its
  contents, and a write failure (such as an unwritable path) is noted on stderr and returns
  `probe_result.could_not_look` without raising or stopping any start or end.
- **list_dispatch_records_router_plan_reason.** When `list_dispatch` starts a Claude run from a `work_router` plan row,
  `detached_helper` writes that row's `why` text to `why_chosen` in `route_journal.jsonl`. The journal records that plan
  reason on Archmagi, on a remote host such as Guardian (stored machine id `SteveDesktop`), and for a local Claude work
  bundle. `list_dispatch` also sets `RM_ROUTER_DECIDED=1` so `detached_helper` does not re-route. A hand launch
  (`"hand launch by Conductor"`), a direct line launch (`"direct line launch"`), and an unrouted `list_dispatch` launch
  (`"program launch (list_dispatch)"`) keep their own `why_chosen` text.

## LIMITS

- **MIN_ENDED_FOR_RATE = 20** (ended jobs per cell before a landing rate is displayed). Danger: reporting a percentage
  on a thin sample (such as 5 of 7) misleads ladder and model-ban decisions with small-sample noise.

## Offline simulation: yes

`selftest_route_journal.py`, `selftest_accept_route_journal.py`, and `selftest_waiting_starts.py` run the real
`route_journal.py`, `detached_helper.py`, `list_dispatch.py`, `run_host.py`, `whole_jobs.py`, `codex_lane.py`, and
`waiting_starts.py` code. `selftest_route_journal.py` covers all seven promises plus the
`t_repeated_starts_do_not_grow_sys_path` regression check. The test scripts use a fake clock, fake launchers and
runners, temporary clones, temporary hand-off journals, and a temporary `RM_ROUTE_JOURNAL`. No logic is copied. Live
systemd units, live SSH hosts, and live provider CLIs (`claude`, `codex`, `agy`) are not invoked.
