# Whole waste read: mod_work.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 118.
Read all 237 lines at origin/main `f87840816b36893f7b127a73871f155a043e4335` on 2026-12-16, 08:30–08:55 PST,
by detached waste worker w12 on the Work Desktop (macOS). Source SHA256 before the read:
`dbbcd461abf167f45406d989ae63312256611992e420a09b19194c88b9153c83`; after the repair (226 lines):
`4566dcf569cca27cf6ac59d1cb3f40f3adcd0ddd23031fe581a9d070b01fb104`.

## Before the read

The newest clean record for this path was `infrastructure/state/code_review/BENCH.jsonl`, dated 2026-11-28,
before the rule date. The later flag in `infrastructure/state/code_review/flags/BENCH.jsonl` (2026-12-02, prose
read failure masked by a pipeline home) remains debt; this historical waste read neither clears the flag nor
declares the component CLEAN. No reads/ report covered the file. The newest source commit was `1ea25c6b45`
(2026-12-10).

## Recurring callers

`rm-list-dispatch.timer` (`OnUnitActiveSec=10min`) runs `list_dispatch.py tick`, whose `gather` reads
`mod_work.reading` for each open ticket through one per-gather memo (`mw_seen`), and whose `held_work` calls
`hold_reading`. Other import sites: `maturation_nonmod.py`, `maturation_trend.py`, `list_home.py`,
`list_effect.py`, `work_bundle.py`, `work_router.py`, `codex_lane.py`, `maturation_dispatch.py`,
`dead_ticket_drop.py`, `direct_record.py`, `visit_first.py`, `whole_jobs.py`, `conductor_stops.py`,
`bundle_replay.py`, `gemini_worker.py`, `detached_helper.py`.

## Measured findings

- **Dead function `status`, dead code, fixed.** `mod_work.status(r)` had 0 callers in `src/` (searched
  `MW.status`, `mod_work.status`, `getattr(MW`; selftests included). `list_dispatch.py:2302` and `:2311` write the
  same two sentences inline. The 11 lines were deleted. No behaviour changes; no test can fail on its absence,
  so the evidence is the zero-caller search and the green selftests below.
- **Per-gather cost of the readings, polish.** A dry `list_dispatch.gather({})` on the live ledger (temporary
  control store restored from `acts.jsonl`) made 1 `mods()` call, 1,009 `reading` calls (one per open ticket,
  none repeated) and 1,059 `prose_of` calls (50 ticket ids read twice, by callers outside the memo). The time
  spent inside `reading` was 0.24 s and inside `prose_of` 0.17 s, out of a 126.9 s gather. That is under 0.4% of the
  gather, so a further memo would save little.
- **`heading_mod` scans every mod per title, polish.** Over 976 open tickets with 141 mods, `heading_mod` made
  49,935 `_spaced_mod_name` calls in 0.145 s. Of the titles, 356 have the heading shape and 132 head keys name a mod. Precomputing the spaced
  forms would save under 0.15 s per caller pass. Listed only.

No duplicate decider, unbounded growth or retired requirement met the evidence bar. `heading_mod` and
`heading_head` both match the heading regex. They decide different questions (one mod only, against the
heading's mod whatever else is named), and each docstring says so. They are not two deciders of one fact.

## Tests before and after

All passed before and after the repair, on this clone: `selftest_one_mod_rule.py` (0 failures),
`selftest_list_dispatch.py` (PASS, 0 fail), `selftest_lane_sweep.py`, `selftest_list_effect.py`,
`selftest_host_work_switch.py`, `selftest_whole_jobs.py`, `Utils/selftest_maturation_nonmod.py` (30),
`Utils/selftest_maturation_trend.py` (14).

## NOT READ

The whole `list_dispatch.py tick` could not be measured on this Mac. It writes under `/mnt`, which is a read-only
filesystem here (`OSError: [Errno 30] Read-only file system: '/mnt'`). The per-tick call counts above come from
`gather` alone. Timer enablement and the cadence the timer really runs at on the Linux hosts: COULD NOT LOOK (no
systemd here). Which callers make the 50 repeated `prose_of` reads was not traced.
