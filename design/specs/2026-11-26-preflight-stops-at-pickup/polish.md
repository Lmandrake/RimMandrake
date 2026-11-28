# Polish beside the preflight page

One line per finding. Nothing here is a ticket or owed. The next Work Bundle that changes the named file takes the line.

- `boundary.md` DOES NOT SURVIVE: not handled: a door that crashes before the preflight runs; `Shadow.finish` then records verdict "pass" with 0 checks.
- `boundary.md` DOES NOT SURVIVE: not handled: `live-mods:` folder names are not resolved to packageIds (`mod_names.py` could), so C2 reads UNMEASURED for a list that holds folder names.
