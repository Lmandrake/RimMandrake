# Bridge ecosystem code review: merged report and system-level report, 2026-12-13

Packaged for the Conductor. Read-only review; nothing under `src/`, `skills/` or any other path was changed. This
folder holds the results as produced, with no interpretation added by the packager.

## What is here

| Path | What it is |
|---|---|
| `MERGED_REPORT_v3.md` | The merged report of the 26 unit reviews. Read this first. |
| `MERGED_FINDINGS_v3.json` | The same findings as data (508 findings; passes the code-review skill's checker). |
| `CHANGES_FROM_V2.md` | What changed between the v2 and v3 merges and why. |
| `OPEN_MEASUREMENTS.md` | The unverified Problems, each with the one measurement that settles it and where that measurement can run (live game, Archmagi, SDK source). |
| `fable/REPORT.md` | The system-level report: how much of the system is needed versus redundant, with a size estimate, a usage census and ranked consolidation candidates. |
| `fable/tables/` | Its supporting tables and the census script. |
| `CONTRACT_DIFF_SUMMARY.md` | Output of a deterministic C#-to-Python contract check. A hand sample found 68% of its hits false (11 of 34 kept after one-by-one checking); the merged report uses only the kept ones. |
| `unit_reviews/<unit>/` | The 26 per-unit reports and findings as filed (`cs01` to `cs18` C# companion, `py01` to `py08` Python). They predate the owner rulings below and were reclassed in the merge; the merged report supersedes them. |

## What was reviewed, and when

- Scope: the RimBridge client and its JawaBench companion, the Python drivers, proofs and selftests, and the
  `rimbridge` and `rimbridge-companion` skill text. "Drawbridge" and "suspension bridge" game content in FlowWorks is
  not included.
- Merged report, scanned commit and hold check: Problems were checked against `origin/main` at `2f6fbda88c`; 197 of 199
  held at that tip. The two that did not hold are named in the report.
- System-level report: counts come from the scanned commit `2f6fbda88c`, read from the bare mirror on Archmagi. The
  Windows checkout there was 166 commits past it, with 11 Bridge files differing; 7 of 10 sampled quotes held, 0 were
  contradicted, 3 could not be checked.
- Units were reviewed against a Laptop checkout that was behind `origin/main`; each reported Problem was re-checked
  against `origin/main` by script in the merge.

## Owner rulings the classes follow (2026-12-12 and 2026-12-13)

- The code-review skill supersedes RimMandrake's local review rules everywhere. A claim that states a concrete case and
  has not been measured is a Problem marked `unverified`, action `measure`.
- Provably dead code is a Problem (sub-class `dead-code`).
- A tool reply that says `success: true` when the game did nothing or the write only partly happened is always a
  Problem (sub-class `false-success`), even when the true flag is also in the reply.
- A Description, result description, docstring or documented result shape that does not match what the code takes or
  returns is always a Problem (sub-class `description-mismatch`). The nine proof scripts that exit by uncaught
  traceback where their docstring promises exit 2 are classed here, because the SteveDesktop worker already books a
  traceback as UNMEASURED.
- A harm that needs a misnamed or omitted parameter counts as ordinary use where the platform drops unknown
  arguments silently (sub-class `caller-error`).
- One cause means one code path. The one exception is the omitted `cancellationToken` family: owner-ruled one cause,
  371 sites, unverified, measured by reading the SDK's `InvokeAsync`.
- Impact decides whether a rare failure is a Problem.

## Not done

- No fix was made anywhere. No ticket was filed. The 33 unverified Problems were not measured (none can run on the
  Laptop; see `OPEN_MEASUREMENTS.md`).
- The system-level report did not read any tool or kernel body, so most duplication groups rest on names and first
  description lines. It did not read the six Python client stacks' code, SteveDesktop's logs or the skill trap files, and
  it skipped the lifecycle check and the open measurements by instruction.
- The sampled precision (39 of 39 Problems confirmed) used samples the reviewer chose, so it overstates precision.
- Weighted-token cost is not available for the agent model mix; costs are raw subagent tokens (about 8.2M for the 26
  units).

## Produced with

The code-review skill, `MandrakeWorkflows/skills/code-review-standard/` (its design notes record each ruling above with
the owner's words).
