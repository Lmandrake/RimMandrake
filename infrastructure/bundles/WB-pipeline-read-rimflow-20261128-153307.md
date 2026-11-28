# WB-pipeline-read-rimflow-20261128-153307 (pipeline:read-rimflow)

Five fresh-reader tickets, ten files, each read once at its present bytes. This run read red_dispatch itself; four Opus
subagents of this run read the other four (none of them made the fix it read). Scratch:
`D:\ClaudeWork\rimmandrake\scratch\wb153307`, `WB-153307-rerun`, `reader_tp`, `wbm_reader`, `WB153307_mutants`.

| member | outcome | commits | live reading |
|---|---|---|---|
| RIMMANDRAKE_READ_FIX_A448AC967E_WITH_FRESH_EYES | Problem fixed: unlistable run records crashed `gather` before `decide` could read blind (`unreadable-run-records-launch-nothing`); red then green; both files FLAGGED | 20217b7025 | offline only (a tick reads real records; not staged) |
| RIMMANDRAKE_READ_FIX_730D788C03_WITH_FRESH_EYES | Problem fixed: C2 stopped a correct ticket whose `live-mods:` list names folders or relies on Core/DLC/bridge; `(auto)` clashes stopped a pickup; FLAGGED | cc843cb9bc, polish 66b8f65acf | - |
| RIMMANDRAKE_READ_FIX_60476423B1_WITH_FRESH_EYES | Problems fixed: rerun_relation stale-DLL member relation; work_bundle_monitor counted the editing turn before the edit; both FLAGGED | cc843cb9bc, polish 66b8f65acf | - |
| RIMMANDRAKE_READ_FIX_60476423B1_4E9BED_WITH_FRESH_EYES | the two selftests lacked the cases above; repaired with the fixes; both FLAGGED | cc843cb9bc | - |
| RIMMANDRAKE_READ_FIX_BBC412458D_WITH_FRESH_EYES | CLEAN: 81 of 81 planted mutants red, real build green; mark-clean | (record only) | - |

Also: `preflight_spine_accept.py` asserted that relentless*.py files exist (retired); repaired, red on a planted
relentless file, green on the real build.
