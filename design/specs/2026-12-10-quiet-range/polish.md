# Polish: quiet-range

- `range_live.py rehearse` makes the empty base map (a quicktest and a 59x59 settlement, 25 to 93 s measured 2026-12-14 on Steve1 and Steve2) before it reads the loaded list, so a wrong list costs that minute before `MOD_NOT_LOADED`; reading the list first saves it.
- One `--scene command_yard` rehearsal of UtilityCreatures made 3439 `jawa/run_until`, 763 `rimbridge/get_bridge_status` and 750 `jawa/session` calls (bridge split WARN "batch them", Steve2, 2026-12-14); 748 of its 948 bridge seconds were outside calls.
- `src/RimMandrake/Utils/range_saves.py:352` (`restage`): risk: a corrupt `.rws` lifts `pending` and stands, because `record_scan` re-marks only `READ` scans.
