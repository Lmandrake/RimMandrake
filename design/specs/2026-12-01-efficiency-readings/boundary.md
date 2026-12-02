# Efficiency Readings Boundary

Code: `src/RimMandrake/Utils/efficiency_readings.py` and `src/RimMandrake/Utils/selftest_efficiency_readings.py`.
PLANNED: RIMMANDRAKE_BUILD_EFFICIENCY_READINGS_ONE_COMMAND_BASELINE_TONIGHT

Accept a time window (`--days N`, `--since <ISO date or timestamp>`, optional `--until <ISO date or timestamp>`),
optional repository and data-root overrides (`--repo`, `--data-root`), optional `--json <path>`, and optional sample
count (`--samples N`). Read only the repository ledger shards, Git commit history, mod version stage records,
maturation tick log, and refusal-contract log. Compute the seven readings of
`design/specs/2026-12-01-slender-pipeline/plan.md` section "How we know it worked", print one Markdown table (plus
optional sample tickets for the failure-ticket reading), and write matching JSON only when `--json <path>` is passed.

Every reading uses `probe_result` semantics: when a data source is missing, unreadable, malformed, or a subprocess
fails, the reading reports `could not look` with the cause and NEVER prints `0`. When a source is readable and zero
records match the window, a count reading reports `MEASURED` with `0` (`n=0`) while a mean, median, or share reading
reports `MEASURED` with `n/a (n=0 in window)` rather than `0`. The command never mutates repository state, ledger
shards, stage records, or runtime files, and never launches a model, helper, or game.

Offline simulation is yes. Synthetic temporary Git repositories, ledger shards, mod stage records, maturation tick
logs, and refusal logs exercise every reading, window filter, JSON export, failure-ticket classifier branch, and
missing-source `could not look` path without touching live host data or live settings. Historical completeness of host
logs (`ticks.jsonl`, `refusals.jsonl`) and Git commit history remain properties of the machine where the command runs.

## Reconciliation of Audit Definitions

Where the two 2026-12-01 audits (`design/specs/2026-12-01-efficiency-audit/audit.md` by Gemini and
`design/specs/2026-12-01-efficiency-audit-blind-fable/audit.md` by Fable) differed on a reading, this command applies
one deterministic rule:

1. **A ticket, filing to close, mean** (`plan.md`: 8.5 h, worked if under 4 h).
   - *Difference:* Fable (`led.py`) counted `file` to last `close` inside the 7-day window excluding fresh-read tickets
     (mean `8.46 h`, `n=591`; all tickets `8.75 h`, `n=1,050`). Gemini (`audit.md` §8) included both `file` and `spawn`
     opening events (non-review median `1.88 h`, `n=681`; with-run mean `7.81 h`, `n=846`).
   - *Rule used:* Distinct tickets opened (`file` or `spawn`) AND closed inside `[window_start, window_end]`, excluding
     fresh-read tickets, measuring `last_close_ts - first_open_ts`. *Why:* excluding fresh-read tickets keeps the row
     aligned with `plan.md`'s 8.5 h baseline so deleting review tickets does not mask the lead time of real work, while
     including `spawn` ensures automated failure and alarm tickets are never omitted.
2. **The wait before a run touches a ticket, share of the lead** (`plan.md`: 70%, worked if under 40%).
   - *Difference:* Fable computed `sum(first_claim_or_start_or_lease - first_file) / sum(last_close - first_file)` on
     claimed non-fresh-read tickets (`70%`, `n=430`). Gemini measured wait share against host-local detached run launch
     records (`65.8%` non-review, `63.6%` all).
   - *Rule used:* `sum(max(0, first_touch - first_open)) / sum(last_close - first_open)` across non-fresh-read tickets
     opened and closed in the window that have at least one `claim`, `start`, or `lease` event at or after opening.
     *Why:* self-contained in the Git-tracked ledger across all machines (detached run files are host-local) and matches
     `plan.md`'s 70% definition directly.
3. **Fresh-read tickets filed in a week** (`plan.md`: 482, worked if under 20).
   - *Difference:* Fable counted `482`; Gemini counted `498` using a broader `RIMMANDRAKE_READ_*` prefix that swept in
     non-fresh-read reading tasks (such as account-plan and art-sheet checks).
   - *Rule used:* Distinct tickets opened (`file` or `spawn`) in the window matching `fresh_reader.py`'s exact signature:
     ID matches `^RIMMANDRAKE_READ_FIX_` or ends with `_WITH_FRESH_EYES`, or `effect` names `fresh_reader.py`, or title
     starts with `Fresh read of a fix:`. *Why:* grounded in `src/RimMandrake/rimflow/fresh_reader.py` with zero
     false positives from unrelated `RIMMANDRAKE_READ_*` items.
4. **Pipeline code, commit to main, median** (`plan.md`: 10 min, worked if under 3 min).
   - *Difference:* Gemini measured `10.1 min` (`n=1,120`) from `git log %ct - %at` across all pipeline code commits on
     `main`. Fable cited `11.0 min` for wide pipeline jobs (`>=50` tests) from local `.git/publish-jobs/` logs (2-day
     single-host retention).
   - *Rule used:* Median of `committer_ts - author_ts` (`%ct - %at`, non-negative) across commits in `git log HEAD`
     whose committer timestamp falls in the window and that touch at least one pipeline code file under
     `src/RimMandrake/Utils/`, `src/RimMandrake/rimflow/`, `src/RimMandrake/bridgetools/`, `.claude/` (extensions `.py`,
     `.cs`, `.sh`, `.ps1`, `.psm1`, `.bat`, `.cmd`) or a top-level pipeline command script (`publish`, `pipe`, `bridge`,
     `game`, `tweak`, `mirror`, `sync`, `measure`, `testq`, `acct`, `deploy`). *Why:* Git history covers every landing
     from every machine across any chosen window, unlike ephemeral local publish-job logs.
5. **A minor mod version, lock to his walk, active time** (`plan.md`: 29 h, worked if under 20 h).
   - *Difference:* Gemini reported `29.1 h` median active time (clock minus `owner_hold` from `maturation/ticks.jsonl`)
     across three minor versions (`ExplosiveKnockback 0.2.0` `38.17 h`, `Pyrelands 0.2.0` `27.43 h`,
     `GimmeSomeSlack 0.2.0` `29.09 h`, where `GimmeSomeSlack 0.2.0` passed 1.8 h before the strict 7d cutoff). Fable
     reported clock and run wall hours separately.
   - *Rule used:* Scan `design/concepts/*/version/stage_record*.json` for minor or patch versions (semantic version
     `(major, minor, patch) > (0, 1, 0)`) whose first move to `his_walk` (or to `passed` if `his_walk` was bypassed by a
     one-command pass) falls inside the window. Compute `(t_walk - t_lock) - owner_hold_s`, integrating `owner_hold`
     ticks from `<data_root>/dispatcher/maturation/ticks.jsonl` (each inter-tick gap capped at 300 s). Report the median
     across matching versions; report `could not look` if `ticks.jsonl` or stage records cannot be read. *Why:* removing
     `owner_hold` separates pipeline time from the owner's own schedule, directly measuring `plan.md`'s active-time goal.
6. **Refusals of his pass** (`plan.md`: 9, worked if 0).
   - *Difference:* Fable counted `9` from `refusal_contract/refusals.jsonl` (`walk_build 3, order 3, owner_said 2,
     exit_met 1`), which included two non-pass stage advances (`FlowWorks@0.1.0` `exit_met` and `order` to `in_game`).
   - *Rule used:* Read `<data_root>/refusal_contract/refusals.jsonl` for `family == "maturation_advance"` and
     `kind == "refusal"` inside the window, and count entries targeting his pass: `record.clause in ("owner_said",
     "walk_build")`, or `record.observed` matching `\bto passed\b`, or `record.would_pass` matching `--to\s+passed\b`.
     Total `maturation_advance` refusals are also recorded in JSON details for visibility. *Why:* counts refusals of his
     pass specifically, matching `plan.md`'s target `0`.
7. **Tickets filed from a failure that happened, in a week** (`plan.md`: baseline of tonight, worked if not above
   baseline by more than a quarter).
   - *Rule proposed and applied:* On each distinct ticket's opening event (`file` or `spawn`) inside the window:
     1. Exclude ceremony and planned work first: `fresh_reader` tickets, `new_machinery_review` tickets,
        `kind in ("owed", "design", "notice", "review")`, and routine maturation stage spawns
        (`^RIMMANDRAKE_(AUTOBUILD|DRIVE|JUDGE|STEWARD|ADVANCE|CONFIRM|RETAKE)_`).
     2. Count as a failure that happened if **F1** ID starts with `OPS_`, `LIVE_RESTORE_`, `RELAPSE_`, `SELFTEST_FIX_`,
        `HARNESS_REPAIR_`, `STEVE_LANE_`, or `NIGHTLY_`; OR **F2** `kind in ("bug", "fix", "alarm")`.
     3. Otherwise, if `ownerSaid` is set, exclude as an owner feature, study, or policy order (bugs the owner saw during
        a walk carry `kind=bug` and are already included by F2).
     4. Otherwise, count as a failure that happened if **F3** ID starts with
        `(RIMMANDRAKE|RIMMASTER)_(FIX|REPAIR|UNSTICK|RESTORE|RECOVER|GREEN|TRIAGE)_`; OR **F4** the title contains an
        explicit observed-failure marker (`fail/failed/failing/failure`, `throws`, `exception`, `crash`, `broken`,
        `outage`, `unreachable`, `relapsed`, `stuck`, `hung/hangs`, `timeout/timed out`, `dead`, `died`, `red decider`,
        `is red`, `went red`, `checks red`, `refused/refusal`, `stalled`, `corrupt`, `torn`, `leak`, `regression`,
        `wrong mod/list/value/path/seat/stage/result/count`, `unmatched`, `oom`, `infinite loop`,
        `false positive/false death`, `blocks wearing`, `cannot allocate`).
   - Every classified ticket carries its matched rule tag (`F1`..`F4` or `excl:...`), and `--samples 20` prints 20
     evenly spaced tickets from each side so any reader can audit precision and recall directly.

## Rule Text Owed

`CLAUDE.md` is held tonight by the owner's crystallize run and is not edited by this workstream. Once `CLAUDE.md` is
free, add this pointer under the efficiency/measurement section:

> - **Slender pipeline readings:** `python3 src/RimMandrake/Utils/efficiency_readings.py --days 7` prints the seven
>   readings of `design/specs/2026-12-01-slender-pipeline/plan.md` ("How we know it worked") directly from the records,
>   each tagged `MEASURED` or `could not look` (`design/specs/2026-12-01-efficiency-readings/boundary.md`).

## Promises

- **all_seven_readings_present.** Running the command prints one Markdown table containing all seven readings of
  `plan.md` in order, each tagged `MEASURED` with its count or `could not look` with its cause.
- **missing_source_reports_could_not_look_never_zero.** When the ledger, Git history, stage records, maturation ticks,
  or refusal log is missing or unreadable, the affected reading reports `could not look` with the cause and never
  prints `0`.
- **window_flags_days_and_since_filter_records.** `--days N` and `--since <date>` restrict every reading to records
  inside `[window_start, window_end]`, excluding records outside the window.
- **json_output_matches_table_readings.** Passing `--json <path>` writes a JSON document whose seven reading entries
  match the status, value, and count printed in the Markdown table.
- **failure_ticket_classifier_separates_failures_and_samples.** The programmatic failure-ticket rule counts failure
  prefixes, bug/fix/alarm kinds, fix-verb IDs, and observed-failure titles while excluding fresh-read, machinery-review,
  owed/design/notice, routine-stage, and non-bug owner-order tickets, and returns up to `N` sample tickets of each side.
- **minor_mod_active_time_subtracts_owner_hold.** Minor mod version active lock-to-walk time excludes `0.1.0` versions,
  includes versions reaching `his_walk` (or fast-forwarded `passed`) in the window, and subtracts integrated
  `owner_hold` tick duration.
- **read_only_leaves_records_untouched.** Running the command without `--json` creates or modifies no file in the
  repository or data root.
