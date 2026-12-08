# BOUNDARY: route journal for every start and its outcome

Item `RIMMANDRAKE_JOURNAL_EVERY_START_WITH_ITS_OUTCOME`. Design: `design.md` section 8 beside this page, and
`tickets.md` section `RIMMANDRAKE_JOURNAL_EVERY_START_WITH_ITS_OUTCOME`.

Code: `src/RimMandrake/rimflow/route_journal.py` (`journal_path`, `record_start`, `record_end`, `safe_record_start`,
`safe_record_end`, `read_entries`, `read_job_usage`, `normalize_usage`, `normalize_outcome`, `classify_detached_end`,
`classify_whole_end`, `classify_lane_end`, `build_card`, `format_card`, `main`),
`src/RimMandrake/rimflow/detached_helper.py` (`main`, `_launch_locked`, `_launch_on_host`, `_journal_detached_start`,
`finish`),
`src/RimMandrake/rimflow/list_dispatch.py` (`_router_why`, `execute`, `launch_bundle_row`, `launch`),
`src/RimMandrake/rimflow/run_host.py` (`plan`),
`src/RimMandrake/rimflow/whole_jobs.py` (`run`, `record_end`),
`src/RimMandrake/rimflow/codex_lane.py` (`plan`, `execute`, `reconcile_routed`, `work`).
Tests: `src/RimMandrake/rimflow/selftest_route_journal.py`, `src/RimMandrake/rimflow/selftest_accept_route_journal.py`.

## ACCEPTS

- **Journal storage**: one JSON-lines file (`RM_ROUTE_JOURNAL`, default
  `/mnt/d/ClaudeWork/rimmandrake/dispatcher/route_journal.jsonl`), locked by `<journal>.lock` with `fcntl.flock` and
  updated atomically via temporary file + `os.replace`. Under a test process with no explicit path or
  `RM_ROUTE_JOURNAL`, writers never touch the live journal.
- **Start record**: one line per start with `job`, `kind`, `level`, `reach`, `machine`, `harness` (`claude`, `codex`,
  `agy`), `provider` (`claude`, `codex`, `gemini`), `model`, `effort`, `account`, `unit`, `why_chosen`, `climb_step`,
  `started_at`, and `missing_start` (`false`).
- **End completion**: completes that same line (matched by `unit`) with `outcome`, `cause`, `landed_sha`, `usage`, and
  `ended_at`. Allowed outcomes: `"landed at first start"`, `"landed after a climb"`, `"failed"`,
  `"killed by the system"`, `"left open"`, `"unknown"`. An end with no prior start line appends one line marked
  `missing_start: true`.
- **Usage**: measured token usage when readable; literal `"UNMEASURED"` when absent, zero or unreadable.
- **Card command**: `python3 src/RimMandrake/rimflow/route_journal.py card [--days N] [--journal PATH] [--json]`
  prints counts by kind and by provider and model (`started`, `landed at first start`, `landed after a climb`,
  `failed`, `killed by the system`, `waiting`), suppresses rates below 20 ended jobs, and states that the better
  provider is unknown whenever two providers received different kinds of work.
- **Switch**: none. A write that fails is noted and never stops a start or an end.

## DOES NOT SURVIVE (not promised)

- **Automatic routing or banning from the journal.** The journal is a record only; no program refuses, holds or routes
  on it.
- **Cross-machine live file locking over SSH.** Machines that do not share the journal mount write to their local
  journal path or settle through Archmagi's end step.

## PROMISES

- **every_start_writes_one_line.** Every start (`record_start`, including hand launches and lane launches across
  Claude, Codex and Gemini) writes one line in the route journal with job, kind, machine, harness, model, effort,
  account, unit, why_chosen and climb_step. Multiple starts for one job produce separate lines (one per start); a
  repeated start call for the same unit does not duplicate its line.
- **every_end_completes_its_line.** Every end (`record_end`) completes its matching start line in place with outcome,
  cause, landed_sha, usage and ended_at without adding a second line; an end with no prior start line still writes one
  line marked `missing_start: true`.
- **system_fault_is_never_counted_against_a_model.** A run killed by the system (signal, OOM, machine restart, timeout,
  hang guard, spend stop, pipe stop, or route-down void) records outcome `"killed by the system"`, counts only under
  `"killed by the system"` on the card, never increments `"failed"`, and is excluded from the denominator of the
  model's landing rate.
- **card_gives_no_rate_under_twenty.** In `build_card` and `route_journal.py card`, any cell with fewer than 20
  model-ended jobs (`landed at first start` + `landed after a climb` + `failed`) shows counts only and no rate; cells
  with 20 or more ended jobs show their rate. Where two providers got different kinds of work, the card states that the
  better provider is unknown.
- **missing_usage_reads_unmeasured.** When usage is missing, empty, zero or unreadable (for example, a Gemini job
  without a usage file or a corrupt `spend.json`), the journal line stores literal `"UNMEASURED"`, never `0` and never
  `None`.
- **journal_never_gates.** The route journal is a record only: no start or end is ever refused, held or routed on its
  contents, and a write failure (such as an unwritable path) is noted without raising or stopping any start or end.
- **list_dispatch_records_router_plan_reason.** When `list_dispatch` starts a Claude run from a `work_router` plan row,
  `detached_helper` writes that row's `why` text to `why_chosen` in `route_journal.jsonl`. The journal records that plan
  reason on Archmagi, on a remote host such as SteveDesktop, and for a local Claude work bundle. `list_dispatch` also
  sets `RM_ROUTER_DECIDED=1` so `detached_helper` does not re-route. A hand launch (`"hand launch by Conductor"`), a
  direct line launch (`"direct line launch"`), and an unrouted `list_dispatch` launch (`"program launch (list_dispatch)"`)
  keep their own `why_chosen` text.

## LIMITS

- **MIN_ENDED_FOR_RATE = 20** (ended jobs per cell before a landing rate is displayed). Danger: reporting a percentage
  on a thin sample (such as 5 of 7) misleads ladder and model-ban decisions with small-sample noise.

## Offline simulation: yes

`selftest_route_journal.py` and `selftest_accept_route_journal.py` run the real `route_journal.py`,
`detached_helper.py`, `list_dispatch.py`, `run_host.py`, `whole_jobs.py` and `codex_lane.py` code. Both test scripts
use a fake clock, fake launchers/runners, temporary clones, temporary hand-off journals and a temporary
`RM_ROUTE_JOURNAL`. No logic is copied. Live systemd units, live SSH hosts and live provider CLIs (`claude`, `codex`,
`agy`) are not invoked.
