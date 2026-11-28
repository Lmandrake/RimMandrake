# WB-pipeline-read-rimflow-20261128-092425

Twelve fresh-reader tickets, folded to 16 files (16,728 lines), all DIRTY at the start (2026-11-28 ~01:30 PST).
Reads: six Opus rm-builder readers (report-only) and the bundle worker itself (check_once.py, sitecustomize.py).
Reader reports: /mnt/d/ClaudeWork/scratch/rimmandrake/WB-pipeline-read-rimflow-20261128-092425/ (A-F).

Problems found and fixed (each test red, then green):
- check_reads_hook/sitecustomize.py: a module with a valid .pyc kept the old verdict when its source changed. ea7cc31113bf.
- maturation_now.py (fix in maturation_dispatch.reading): held or off mods' lines listed under Needs the Conductor,
  since the reading never carried klass. 8b8fadece891.
- lane_sweep.py: the live-bundle no_ender hold was popped each tick and never fired; new promise
  live-bundle-with-no-run-found. c771f0196ce9 (polish 2831b446b72b).
- judge_certificate.py (+ Utils/scene_empty_game.py): refused acts counted only to 20. 6c808fcb11dd.
- maturation.py: next_version journal named no moved path (7b98607f60b2); ledger_ended / ledger_items_caused_by
  disagreed with the ledger fold (verify-done, reopen) (24a88f83ab0e); polish live-row (9ccf40bc24f6).
Nothing significant: maturation_hands, close_remainder, maturation_read_cache, plant_record, mod_work,
maturation_autonomy, run_seconds_transcript.jsonl, check_once, list_shape, list_home, bundle_replay.
Polish lines beside the pages: 4134b23bde42.
Records: 5 files FLAGGED, 11 marked clean.

Next: close each of the 12 tickets on its `fresh_reader.py holds` check. The bundle's end files the fresh reader of
the fixes (maturation_dispatch.py, scene_empty_game.py and the flagged files are never reread).
