# BOUNDARY: shared reading helper for alarm monitors, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/monitor_read.py`, and the Class 1 monitors moved onto it:
`src/RimMandrake/rimflow/role_launch.py` (`chain_sweep`), `src/RimMandrake/Utils/door_reads_refresh.py` (`_fetch`,
`_read_json`), `src/RimMandrake/rimflow/work_bundle.py` (`overlay`), `src/RimMandrake/rimflow/list_dispatch.py`
(`park_gate`, `_need`, `execute`), `src/RimMandrake/rimflow/seat_restart.py` (`_wake_clone_rows`, `seat_clones`),
`src/RimMandrake/rimflow/run_peek.py` (`check_ids`, `calls`, `row_ends`, `live`),
`src/RimMandrake/Utils/deadman_check.py` (`_json`, `stamps`, `units_arm`),
`src/RimMandrake/Utils/ops_clocks.py` (`installed_units`), `src/RimMandrake/Utils/ops_watch.py` (`read_json`),
and `src/RimMandrake/rimflow/selftest_gemini_scan_census.py` (`tmpdir` prefix).
Item: `RIMMANDRAKE_CLEAN_SHARED_READING_HELPER_FOR_ALARM_MONITORS`.
Record: `design/specs/2026-12-02-brittle-tools-cleanup/record.md` (Conductor reading of 2026-12-09, class 1).
Each promise has a test of its name in `src/RimMandrake/rimflow/selftest_monitor_read.py`.

Offline simulation: no. This helper is a stateless retry-and-classification layer over `probe_result.py` and live-state
alarm builders; its tests run real files, git repositories, and monitor functions in temporary folders.

## ACCEPTS (the only inputs this helper is built for)

- **a-monitor-read.** A callable, file path (JSON or text), or command runner whose result is classified into one of
  the four `probe_result.Answer` kinds (`value`, `empty`, `could_not_look`, `failed`) after at most one retry by
  default.
- **a-live-alarm-state.** A subject identifier, its live reading or verdict, optional dated refusal records, and
  optional live ticket state.

## DOES NOT SURVIVE (not promised)

- **a-permanent-outage.** A read that fails on both the first try and the retry returns `could_not_look` or `failed`
  with its cause; the helper never loops forever and never turns a blind read into `empty()` or `value(0)`.
- **a-missing-test-clone-path.** In `seat_restart._wake_clone_rows`, a recorded clone path that does not exist on disk
  keeps its recorded line rather than being silently dropped, so synthetic wake fixtures remain valid.

## LIMITS

- `RETRY_DELAY_S = 0.2`: danger is a single transient 9p ENOMEM or git ref-lock race ringing a false outage alarm
  (78 kernel ENOMEM lines in 24 h on 2026-12-02; 1 of 64 `rm-door-reads-refresh` runs lost a ref race on 2026-12-03);
  one 0.2 s retry rides out a passing hiccup without stalling any tick.
- `ops_watch.read_json` reads each attempt through `enomem_read.read_json`, so an ENOMEM refusal still gets three
  backed-off retries (`design/specs/2026-12-02-windows-drive-read-retries/boundary.md`; danger: a 9p refusal that
  outlasts one 0.2 s retry blinds Operations; test `src/RimMandrake/Utils/selftest_enomem_read_retried.py`).

## PROMISES (each one is owed a test of the same name)

- **transient-read-error-retries-once.** A callable, JSON read, text read, or command that hits one transient read
  error (`OSError`, `TimeoutExpired`, or configured transient output) succeeds on the single retry; a persistent error
  stops after one retry and returns `could_not_look` with its cause.
- **four-answers-stay-apart.** `monitor_read` returns `probe_result.Answer` values that keep `could_not_look`,
  `failed`, `value(0)`, and `empty()` strictly separate; zero is always `value(0)` (never `empty`), a parse or schema
  error is `failed` (never `could_not_look`), and an I/O error is `could_not_look` (never `empty` or `0`).
- **alarm-reason-uses-newest-live-state.** `newest_refusal` selects the newest refusal by timestamp and returns `None`
  when newer non-refusal work supersedes it; `build_alarm_reason` returns `None` when live state is closed (`done`,
  `dropped`, `superseded`) and formats `could_not_look`, `failed`, `value(0)`, and `empty()` distinctly.
- **record-entry-old-bundle-refusal-does-not-override-newer-work.** Real record entry (`record.md`, "An alarm recites
  an old refusal after the work moved on"): in `work_bundle.overlay` and `list_dispatch.park_gate`, an older bundle
  refusal never overrides a newer bundle refusal, a newer non-refusal bundle, or a newer Work attempt.
- **record-entry-wake-rechecks-landed-clone-live.** Real record entry (`record.md`, "A wake line calls landed commits
  unlanded"): `seat_restart._wake_clone_rows` rechecks an existing git clone on disk against live `origin/main` and
  omits it when every commit is already landed and the tree is clean.
- **record-entry-passing-read-error-recovers-on-retry.** Real record entry (`record.md`, "One passing read error rings
  an outage"): a single transient `OSError(ENOMEM)` in `role_launch.chain_sweep`, `deadman_check.stamps`,
  `run_peek.check_ids`, and `ops_clocks.installed_units` recovers on retry without ringing or going blind.
- **record-entry-done-ticket-and-unread-verdict-never-ring-false-failure.** Real record entries (`record.md`, "The
  ticket lane rings for a ticket that is already done" and "A line for the Conductor says 'its outcome check still
  fails' when the check passes"): `list_dispatch.execute` skips ringing `NEEDS CONDUCTOR` when live state is `done`,
  and `list_dispatch._need` distinguishes `could_not_look` and `failed` verdicts from `"still fails"`.
- **record-entry-cut-selftest-temp-folder-uses-selftest-prefix.** Real record entry (`record.md`, "A cut self-test
  leaves a temp folder that rings the scratch cleaner's end alarm"): `selftest_gemini_scan_census.py` names its temp
  folders with the `selftest_` prefix recognized by `scratch_reap.runner_named`.
- **correct-cases-stay-green.** An unlanded clone with real local commits still appears in `_wake_clone_rows`, a
  current bundle refusal still stops in `park_gate`, a failing check still reports `"still fails"`, and a persistent
  read outage still alarms after its retry fails.

Later lists beside this page: `polish.md` (none yet).
