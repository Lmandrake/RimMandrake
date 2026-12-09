# MACBENCH_HANDOFF_202612090025 — READ FIRST on wake

Follows `MACBENCH_HANDOFF_202612082335`. Everything below is committed and pushed unless a line says otherwise.

## The one thing to carry forward

<!-- The single most important thing learned. Not a list — the thing that would cost the next session hours if it had to rediscover it. If nothing qualifies, write 'nothing this wave' and mean it. -->
The Work Desktop Gemini worker (`com.mandrake.rimmandrake-gemini-worker`) ran cleanly for 9.5 hours today (10 completions landed, 6 bugfixes) after landing self-restart (`b0ad519018`), stale `index.lock`/parallelism/bookkeeping-skip fixes (`d3d8c9e913`, `9275c5ab04`, `af25d055f6`), refreshed control-read clock + unretryable receipt void + `CLEAR_FINDINGS_TOOLS` (`3ca77b97d6`, fresh-read repair `162078c890`), and the `whole_job_room.json` heartbeat (`291618a244`), and is now intentionally STOPPED & DISABLED by owner order (`launchctl disable` + `bootout`, Door message `52`, 0 open takes on `origin/main` after landing `ddecda9ed3`). (see: `design/specs/2026-12-01-work-desktop-gemini-worker/boundary.md`)

## What the owner should see

<!-- Findings that need the owner's eye or decision: a number nobody ruled on, a change they can veto, anything shipped deliberately with a flag raised. Empty is a legitimate answer. -->
- `com.mandrake.rimmandrake-gemini-worker` is stopped and disabled (`launchctl disable` + `launchctl bootout`, 0 running worker processes; Door message `52` sent to Archmagi Conductor); plist remains at `/Users/mandrake/Library/LaunchAgents/com.mandrake.rimmandrake-gemini-worker.plist` so it stays off across reboots until explicitly re-enabled.
- Cleanup reclaimed ~92 GB on Work Desktop (removed unused RimMandrake worktrees `rm-afk20-desktop` and `rm_flyer_sixacts`, dead Dec 2–3 `interactive_slots` 65 GB and `treecheck-kept` 27 GB, empty `.git/rm-dirty-parked`, and all temp scratch clones; `/Users/mandrake/ClaudeWork/gemini_worker` is 56 GB, all active `slots/`).
- Stranded local commit `17bd1ab663` (closing `art_size_audit.py` quiet-scan take `gw-23bc375323e9` + 2 clean review marks) was safely landed on `origin/main` at `ddecda9ed3`; `claims.jsonl` on `origin/main` has 0 open takes for `MT-515497`.
- Two kept `pending.json` patches remain under `/Users/mandrake/ClaudeWork/gemini_worker/kept/`: `gw-2c8f7621075b` (`HARNESS_REPAIR_CAUSE_04403525`, paused under `mod:Pyrelands` hold `ct_000777`) and `gw-273cd909263a` (`quiet_scan:src/RimMandrake/Utils/art_eval/selftest_facing_truth_gate.py`, failed `lint_def_existence.py` and failed backup-branch push on `:` in `gemini-worker/quiet_scan:...`).

## What is half-done, and where it stops

<!-- Anything left mid-flight, one bullet each: `- ITEM_OR_TOPIC — state; NEXT: <one imperative action>`. A pointer without a NEXT: measured ~0% pickup; with one, near-100%. -->
- `GEMINI_WORKER_WORK_DESKTOP` — stopped and disabled by owner order (`2026-12-08 16:22 PST`, Door message `52`), 0 open takes on `origin/main`; NEXT: when Lukas orders restart, run `launchctl enable gui/$(id -u)/com.mandrake.rimmandrake-gemini-worker` and `bash /Users/mandrake/dev/RimMandrake/infrastructure/agents/gemini_worker/install_launchd.sh`, then verify `whole_job_room.json` freshness and Archmagi `desktop_room()`.
- `KEPT_QUIET_SCAN_BRANCH_COLON_BUG` — `/Users/mandrake/ClaudeWork/gemini_worker/kept/gw-273cd909263a/pending.json` (`quiet_scan:src/RimMandrake/Utils/art_eval/selftest_facing_truth_gate.py`) failed `lint_def_existence.py` and failed `git push` because `gemini-worker/quiet_scan:...` contains `:` which git parses as a refspec separator; NEXT: sanitize `:` out of kept-fix backup branch names in `src/RimMandrake/rimflow/gemini_worker.py` with an offline test and inspect or discard `gw-273cd909263a`.
- `RIMMANDRAKE_MOVE_WRITERS_TO_HANDOFF_FORM_SINGLY` — carried from `MACBENCH_HANDOFF_202612082335`, waits until `2026-12-09T15:00Z`; NEXT: read the 06:20 PST `rm-close-check` assessment and close the ticket if `census --check` holds.
- `RIMMANDRAKE_PAIR_RUNNER_DATA_WITH_HELD_CODE` — carried from `MACBENCH_HANDOFF_202612082335`, fixed at `84ec3749e0` (closed); NEXT: confirm `~/rm/dispatch`'s verified pointer has moved past `84ec3749e0` and `dfa3b227ca`.
- `HANDOFF_FIX_RESTART_TWENTY_SECONDS` — carried from `MACBENCH_HANDOFF_202612082335`, ready; NEXT: on its next close pass `--live unit=rm-metronome.timer max_age=10m`.

## Traps learned

<!-- Instruments that lied, silent failures, commands that ate their own input. ONE line each, ending with where it now lives — append it to the lessons file the moment it is learned, then cite `(filed: LESSONS)` or `(see: <doc>)`. Never re-explain a trap that is already recorded. -->
- Direct `./publish` from Work Desktop (Mac) works cleanly by restoring a temp replica from `infrastructure/state/control/acts.jsonl` via `control_settings.restore(...)` and passing `PUBLISH_INLINE=1 RM_CONTROL_DB=<replica.db> CLEAR_FINDINGS_TOOLS=$HOME/dev/MandrakeWorkflows/skills/clear-findings/tools ./publish` (see: `infrastructure/state/lessons/20261208T221250Z-BENCH-work-desktop-mac-publish-dies-after.md`).
- `resolve_model()` calls `gemini_lane.listed_models(refresh=True)` (`agy models`, ~70 s live on Mac, skipped under tests), so any pass clock captured beforehand trips `_check_door_snapshot_age` (`in the future`) — fixed in `3ca77b97d6` (see: `design/specs/2026-12-01-work-desktop-gemini-worker/boundary.md`).
- On the Work Desktop, `handoff.py` requires `HANDOFF_SEAT=MACBENCH` (see: `infrastructure/state/handoffs/MACBENCH_HANDOFF_202612031934.md`).

## Commits

```
ddecda9ed3 quiet scan: record review and close take for src/RimMandrake/Utils/art_size_audit.py (Work Desktop)
ccb9f375d1 outside-reviewer: PREFLIGHT on Archmagi (0 jobs left across kinds 1-5)
cd35a55c00 outside-reviewer: mark restamp-parked-mod-certificates boundary and list rows clean
ca3c36a230 outside-reviewer: PREFLIGHT on Archmagi
6b15ef43e4 ledger: RIMMANDRAKE_RESTAMP_PARKED_MOD_CERTIFICATES_AFTER_PIPELINE_EDITS close
39a3e04ae9 RIMMANDRAKE_RESTAMP_PARKED_MOD_CERTIFICATES_AFTER_PIPELINE_EDITS: use probe_result and budgeted GIT_APPLY_TIMEOUT_S in judge_certificate.py
bede27242f RIMMANDRAKE_RESTAMP_PARKED_MOD_CERTIFICATES_AFTER_PIPELINE_EDITS: restamp OFF advancing mods, replay applicable red_seen patches, refuse slim clones for media deciders
0bec15689b ledger: RIMMANDRAKE_FIX_TIP_CHECK_RED_C29B92B3 note
aee50361c7 ledger: ops_watch alarm(s) note:SCRATCH_DIRTY_END:disk.scratch_dirty_end
ee0563d85f outside-reviewer: PREFLIGHT on Archmagi (0 jobs left across Kinds 1-5)
06548e9306 ledger: RIMMANDRAKE_VERIFY_WORK_DESKTOP_OPUS_SEVEN_JOBS_LANDED_IN_PIPELINE file
c3fb840d76 ledger: RIMMANDRAKE_REVISIT_GUIDING_DOCS_CRYSTALLIZATION_AFTER_RESET file
```

## Tree state at wrap

- upstream: origin/main, pushed

Working tree clean.

