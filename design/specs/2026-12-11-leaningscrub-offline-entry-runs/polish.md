# Polish: LeaningScrub table maker runs offline scene entries

- `design/concepts/LeaningScrub/version/pilot_throwaway/make_test_table.py`: in `runnable(tid)` (L204), check `t["kind"] == "offline"` before `t.get("entry")` so a failing offline scene entry does not read `runnable == True`, and update the stale docstring log path on L11 (`leaningscrub_preflight\runs` -> `version/evidence/offline_runs`).
