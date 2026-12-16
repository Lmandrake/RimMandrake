# Whole waste read: spend_watchdog.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 130.
Read all 211 lines (10,400 bytes) at origin/main `1d59b019ff914ff87b86c2c62b2f2ad3f4870ca8` on
2026-12-16 (the source is unchanged at `bd34973ccfb83f5f2591659f26c40b59bb90c028`). Source SHA256:
`1aeeb92e5b02a7b60d8b22b8b2f93f0591302baebf03a1736597f9ce8a61ff0a` (newest source commit `5b6a5a84ca7d383c6256a3e6218f5c303adc8c2b`). Read by a detached waste worker (w4) on
the Work Desktop (macOS).

## Before the read

The newest clean record is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:620`, dated 2026-12-02.
That record is before the rule date, so the read is still owed. No report in `reads/` and no standard-scan
finding covers this file.

## Callers

The watchdog is a wrapper process. Every capped launch runs it: `detached_helper.py:2029` (every detached run,
this run included), `role_launch.py:4196` (role runs from timers), `coverage_judge.py:1366` and `:2046`,
`judge_beside.py:5270` (stage judges), and `Utils/testq/steward.py:776` (`wrap_shell`). The recurring path is
the poll loop in `run` (`spend_watchdog.py:148`). The loop runs once every `poll_s` (30 s) for the whole life of
each capped run.

## Findings

- **Whole transcript re-read on each poll, wasteful in shape, polish (not significant).** Each poll calls
  `over_cap` → `role_launch.transcript_usage`, which reads the session's transcript and its subagent files whole
  again, although only new lines can change the answer. Measured on the three largest session transcripts on this
  machine: 143 MB in 9 files took 0.144 s with a peak of 4.6 MB traced memory; 60 MB in 5 files took 0.056 s;
  64 MB in 12 files took 0.094 s (`time.perf_counter` around `over_cap`, cap 1e9 so no stop). The median of the
  103 RimMandrake transcripts of the last 3 days is 1.0 MB (max 1.6 MB). The worst measured case is 0.5 % of one
  30 s poll interval and uses one core. An incremental reader would need offsets per file and resume-time
  filtering, and it would change what the spend stop reads. Listed, not fixed.
- **`rate(model)` ignores its argument, polish.** Since the switch to weighted_v2, every model has the same rate
  (`spend_watchdog.py:52`). The argument is kept by 5 call sites (`detached_helper.py:2212`, `judge_beside.py:5270`,
  `selftest_spend_blind_agents.py:185`, `:200`, and the file itself). The argument causes no runtime cost and is
  not a second decider. No fix.
- **Wrapper start cost, measured, no finding.** `/usr/bin/time -l` on the usage path: 0.12 s real, 24.8 MB max RSS.
  This cost is paid once for each launch.

No dead code: every function (`rate`, `wrap`, `wrap_shell`, `_opt`, `pin_session`, `measure`, `over_cap`,
`_stop`, `run`, `main`) has a caller (a grep of `SW.`/`spend_watchdog.` across `src`). No duplicate decider:
the token count comes only from `role_launch.run_tokens`/`transcript_usage`. No stale requirement: the
`--max-budget-usd` ban that this wrapper serves still stands (root `CLAUDE.md` §No launched agent is told its spend).
No unbounded growth: the file appends to no store, and the stdout buffer holds one run's output.

## Tests

Nothing changed, so there is no before/after pair. These tests were run on unchanged origin/main:
`selftest_spend_blind_agents.py` PASS (0 failed), `selftest_control_settings.py` PASS (46 promises) and
`selftest_report_cards.py` PASS (0 failed; it runs longer than 120 s).

## NOT READ

- Real poll counts per run and the transcript size at each poll in a live capped run: COULD NOT LOOK (no capped run
  was instrumented). The figures above are for whole finished transcripts. A transcript is at most that size at
  its last poll.
- SIGTERM/SIGKILL behaviour of `_stop` against a real claude child: not exercised.
- `role_launch.py` itself (the transcript reader) is a different queue entry. Only its cost when called from
  here was measured.
