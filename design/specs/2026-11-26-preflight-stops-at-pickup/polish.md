# Polish beside the preflight page

One line per finding. Nothing here is a ticket or owed. The next Work Bundle that changes the named file takes the line.

- `boundary.md` DOES NOT SURVIVE: not handled: a door that crashes before the preflight runs; `Shadow.finish` then records verdict "pass" with 0 checks.
- `boundary.md` DOES NOT SURVIVE: not handled: `live-mods:` folder names are not resolved to packageIds (`mod_names.py` could), so C2 reads UNMEASURED for a list that holds folder names.

## (fresh read, WB-pipeline-read-rimflow-20261128-232156, 2026-11-28)

- `src/RimMandrake/rimflow/selftest_ticket_preflight.py` line 37: the check reads B4 but its label begins "C10 bad".
- `src/RimMandrake/rimflow/selftest_ticket_preflight.py`: the "repair proposes only real tiers" check finds no tier name in either FIX text today, so it guards only a future FIX text.

- `ticket_preflight.py:1011`: `timing(last=200)` parses all 3,652 timing rows (1,395,165 bytes at this read) before keeping the last 200; only the manual `rimflow preflight --timing` caller was found, so no recurring-path Problem is established. A later local bounded-tail change must retain malformed-line skipping, `last=0` history and the exact historical pickup statistics.
