# Polish: stage-host

- `src/RimMandrake/rimflow/selftest_stage_host.py`: isolate `RM_ROUTE_JOURNAL` under `TMP` beside the other `os.environ` redirects (lines 18-25) so importing and calling `main()` outside a `selftest*.py` process without `RM_UNDER_SELFTEST=1` cannot reach live `route_journal.jsonl`.
- `src/RimMandrake/rimflow/selftest_stage_host.py`: `t_a_resumed_session_stays_here` (line 204) checks `"--by-program" in seen[1]` without pinning the `"maturation"` argument after `--by-program`.
