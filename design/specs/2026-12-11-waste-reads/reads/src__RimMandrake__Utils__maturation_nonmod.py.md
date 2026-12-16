# Whole waste read: maturation_nonmod.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 12.
Read whole: all 1,530 current source lines (the dated queue has 1,529), 83,687 bytes, at origin/main
`bb011becf9a9f38ec9a731b3d4d2c582776ee8bc`; source commit
`a597c1c3b5dbfb816ec6d9c2168a5b0a6a48fb47`, SHA256
`3d1c2c875a38c769a217212a5168ce6b3daebdcc76b2491e4b50bb80d38929fe`.
Four contiguous untruncated chunks covered 1-390, 391-780, 781-1170 and 1171-1530.

## Before the read

2026-12-16 01:19:41 PST: stop hook silent, origin/main fetched, source bytes equal origin/main.
No newer whole or clean evidence existed: the old clean record is BENCH.jsonl:5463, November 28.
The flags in `infrastructure/state/code_review/flags/BENCH.jsonl:147` and `:176` remain debt.
The only ticket service was this job. Its ordered worker owned run_selftests.py and later entries;
same-job fresh readers owned earlier changed tests. No other worker claimed this file.
This audit writes no clean or unflag record.

## Reachability, counted work and measurement

`maturation_now.gather` calls `read_stores` and `safe_section`; `rm-maturation-page.timer` builds the page
60 seconds after the preceding build. `read_stores` receives the already-read events, folded items and run
records from live_facts rather than reading those stores again. It reads the red reading/state, alarms,
Workshop reading, bundles and SteveDesktop reading separately because those stores decide different facts.
The mod folders are read once for a section; `mw_seen` shares one mod-work reading per ticket between
classification and stage facts. The section's additional passes over in-memory events and run records do
not imply additional disk-store reads.

`cause_line` reverse-searches the event list once per displayed live run. A read-only probe on the current
118,798-event ledger and this ticket visited 365 events, returned the ticket's actual filing reason, and
spent 0.000131 seconds in that function. The events were already in memory; the timing excludes loading them.
This measured path does not justify adding an index or changing the file. Costs for other filing ages or a
larger live-run list were not measured. Source shape alone is not reported as an expensive full-store replay.

`page_class` is shared with the ticket graph; `mod_work_reader` and the section's own mod-work closure both
call the same mod_work implementation for their respective page builds. No differing decision was demonstrated.
The local OPEN_STATES tuple currently equals model.OPEN_STATES; equal constants alone are not a conflicting
second decider. `bundle_size` and `run_size` derive distinct promised measurements from one supplied bundle
mapping. Required retained history is not called unbounded waste merely because the mapping can grow.
The renderers cap visible rows while their headings keep the full measured counts.

## Outcome and unknowns

No new significant waste or rot was established. The non-mod section boundary was read for the stated
classification, store and rendering contracts. No source, test, state, configuration or runtime process was
changed. No real page build or game query ran; no new broad test was needed for this historical source read.
Full render time, remote query latency, peak memory, daily event growth and current bundle retention cost
remain unmeasured. The existing flags remain for their separate examination; this report settles only the
historical whole-file waste read.
