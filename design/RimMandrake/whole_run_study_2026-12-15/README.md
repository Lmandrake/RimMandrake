# whole_run_study_2026-12-15: the records behind `../whole_run_study_2026-12-15.md`

- `<Mod>.json`: one row per stage-6 live check (ticks with basis, cheapest test (a) to (d), the reading that proves a
  cheaper test agrees, source lines). Written by five read-only Sonnet helpers on `BRIEF.md`; the `rebuilds_site` field
  was normalized by the study for Graffiti and ExplosiveKnockback's Python scenes (the reader's note is kept).
- `timelines.json`: the transcript split of each mod's costliest run (`timeline.py`, on `time_split.py` of
  `../live_test_time_2026-12-14/`). `per_run.py` ranks the runs of `../live_test_time_2026-12-14/runs.json`.
- `clock_by_run.json`: game clock from scene traces inside each run's own tool calls (`call_windows.py`,
  `scene_runs_clock.py`, `run_games.py`).
- `calls.py`, `visit_split.py`, `trace_ticks.py`: Part 1 (the five-hour run's transcript, per-call log, traces).
- `tables.py`: the per-mod tables of the page from the JSON rows.

Paths inside the scripts are arguments; the inputs (transcripts, `bridge_calls.jsonl`, `scene_runs/`) live under each
machine's data root and age out.
