# BOUNDARY: the root disk's two-days line has one decider, set from the measured falls, Design Version 0.1.0

Code: the `DISK_TWO_DAYS` target on `disk.root_free_gb` in `src/RimMandrake/Utils/ops_watch_rules.json`, and
`PRESSURE_GB` and `pressure_line_gb` in `src/RimMandrake/Utils/scratch_reap.py`. Line:
`RIMMANDRAKE_CENSUS_WHAT_HOLDS_THE_ARCHMAGI_ROOT_DISK_FLAG`, written Thu 2026-12-17. Each promise has a test of its
name in `src/RimMandrake/Utils/selftest_scratch_reap_pressure_line.py`.

## Why

The `DISK_TWO_DAYS` flag stood 240 h on Archmagi at 284 GB free under a line of 420 GB. The line was two of the
207 GB scratch day of 2026-10-26, from before the Maturation Pipeline. A census on 2026-12-17 reclaimed about 70 GB and
moved 28 GB to `D:`. After that, every holder over 10 GB on `/` was a KEEP. The reaper kept its own copy of the line
(`PRESSURE_GB = 420`), so two deciders held one fact.

The record since then: `growth.jsonl` (`disk_grower`, one reading every 10 min) holds 6,047 readings from 2026-11-05 to
2026-12-17. The worst fall of free space in any 24 h was 166.7 GB (2026-11-18). After that day's retirement of the
relentless build tick, the worst was 132.8 GB, and since 2026-12-01 it was 108.6 GB.

## The design

- The line is 340 GB: two of the worst measured 24 h fall (333.4 GB), rounded up.
- `scratch_reap.pressure_line_gb` reads the line from the rule. `SCRATCH_REAP_PRESSURE_GB` overrides it, and
  `PRESSURE_GB` (equal to the rule) is used only when the rules file cannot be read.

## The danger the limits guard

- **DISK_TWO_DAYS = 340 GB.** It guards two days of the worst measured growth that leave the root disk full, where
  git, builds and the ledger fail together. The `DISK_LOW` alarm at 210 GB (one worst day) is unchanged.

## ACCEPTS (the only inputs this is built for)

- **the-ops-watch-rules-file.** `ops_watch_rules.json` with one `DISK_TWO_DAYS` target on `disk.root_free_gb`.

## DOES NOT SURVIVE (not promised)

- **a-worse-day-than-measured.** A day that falls more than 170 GB makes this line hold less than two days. The
  `disk.root_fall_gb` alarm names such a fall within a tick.

## PROMISES (each one is owed a test of the same name)

- **the-line-is-read-from-the-rule.** A rules file whose `DISK_TWO_DAYS` value is X gives the reaper the line X.
- **an-unreadable-rule-falls-back.** With no readable rules file the line is `PRESSURE_GB`, and
  `SCRATCH_REAP_PRESSURE_GB` overrides both.
- **the-fallback-equals-the-rule.** `PRESSURE_GB` equals the rule's value in the frozen settings fixture
  (`src/RimMandrake/rimflow/fixtures/settings/Utils/ops_watch_rules.json`), which this change set to the shipped value.
  A test may not read the shipped file (`selftest_tests_read_no_live_settings.py`), so a later edit of the shipped
  value alone is not seen.
- **the-line-holds-two-measured-worst-days.** The fixture's line is at least two of the worst measured 24 h fall
  (166.7 GB) and above the `DISK_LOW` alarm line.

## Offline simulation: yes

A temp rules file and the shipped files decide every promise.
