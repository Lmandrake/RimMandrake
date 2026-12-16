# Whole waste read: raid_pause.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 90.
Read all 358 lines (18,089 bytes) at origin/main `8014d0dd40b8e40b40985db82f5f0c8eae8cf552` on 2026-12-16,
by detached waste worker w10 on the Work Desktop (macOS). Source SHA256:
`90f08862be1fc603706473cfe9e252e75a4fd26a2c39fdb952d87a06d8da9200`. Page:
`design/specs/2026-11-23-raid-tests-paused/boundary.md`.

## Before the read

`git pull --rebase` succeeded; the file exists. The newest clean record in `infrastructure/state/code_review/`
is cleanCount 4, dated 2026-12-05, before the rule date, so the read was owed. No reads/ report covered the file.
The newest source commit is `fb469bdcdf` (2026-12-05). The file is not flagged.

## Recurring callers

- Timer chain (queue.json): `rm-clone-return.timer` → `detached_helper.py` → `control.py` → `raid_pause.py`.
  The reach is `control.to_run_text` (`control.py:4567`), which calls `read_scenes` and `said` once per mod
  status line, and only when that mod's stage is `in_game`.
- Landing and launch paths: `maturation.py` (`ingame_tests`, `read_ingame_exit`, `paused_lines`, `raid_bars_decided`,
  `walk_brief_raid_why`, `unrun_live`), `testq/stage6_checks.py`, `testq/pipeline_admit.py`, `modcheck/runner.py`,
  `maturation_restricted.py::read_raid`, and every bridge call through `rimbridge_client._raid_refusal`.
- `census`, `show`, `lift`, `pause`, `allow` and `disallow` run only by hand. No timer or script calls them
  (grep of `src` and `infrastructure` for the command forms: 0 hits outside the docstring and refusal text).

## Measurements (macOS, a control store restored from `infrastructure/state/control/acts.jsonl` into a temporary db)

- `switch()` with the store: 0.150 s cold, 0.0062 s mean over 50 warm calls. Without a store: 0.0002 s, reads as paused
  with `unreadable` set, as the page promises.
- `read_scenes` on FlowWorks (the only mod with a `stages_raid` scene in the repo: 1 scene, 5 visit row files):
  0.444 s, 0.173 s and 0.064 s on three calls in a row. It reads once per `to_run_text`.
- `maturation.read_ingame_exit(FlowWorks)`: `switch` called 33 times (32 from `maturation.ingame_tests`, 1 from
  `read_scenes`), 0.106 s of the 2.43 s exit read (about 4 %). `ingame_to_run`: 57 `switch` calls.
- `refuse_call` reads the switch only after `raid_call` finds a raid call, so an ordinary bridge call costs no store read.
- `census()`: 5.60 s, 1 tagged scene, 16 script hits, 0 unread, 5 rows files opened. By-hand command only.

## Findings

- **Repeated switch reads, caller-side, listed.** 32 `switch()` reads in one exit read come from
  `maturation.ingame_tests` being called 32 times, each of which reads the switch for the tagged scene. The cost
  is measured at 0.106 s of 2.43 s. The fix (read the pause once per exit read) is in `maturation.py`, outside this
  file; listed for that file's read, not significant.
- **Repeated `read_scenes` in one walk-brief build, caller-side, listed.** `maturation.py` calls `read_scenes` separately
  from `paused_lines`, `raid_bars_decided`, `walk_brief_raid_why` and the gaps list (lines 5744, 5749, 5758, 7525).
  Each call costs 0.06–0.44 s measured. Whether one walk-brief build reaches all four: NOT MEASURED. Listed for `maturation.py`.
- **Two deciders of one result shape, polish.** `switch()` shapes its return dict twice (lines 65–72 and 88–93),
  and `main()` writes lift/pause/allow twice (store branch 306–331, file branch 332–354). The shapes agree today;
  no wrong reading was found. Polish.
- **File-writing branch reached only by tests, rot, listed.** The `main()` file branch (lines 332–354, 23 lines,
  with its `./publish` runner) runs only when `path` is passed or `SWITCH` is monkey-patched. Callers: 
  `selftest_raid_pause.py:347` and `selftest_maturation_restricted.py:457`; no production caller passes `path`. The steering keys
  moved into the control store (`raid_pause.json` `_doc`). Removing the branch changes two selftests in other files and
  what they read, so it is not a small fix here. Listed.
- **`census` walks all of `src` on each call, not significant.** 5.60 s, by-hand only, no recurring caller.

No dead code, unbounded growth or gone requirement met the evidence bar on a timer, landing, launch or loop path.

## Tests

`python3 src/RimMandrake/rimflow/selftest_raid_pause.py`: 15 of 15 pass (rc 0), including its two planted-fault
mutations. No code changed, so no after-run and no fresh read are owed.

## NOT READ

- The timer's real cadence and enabled state on SteveDesktop and the Linux hosts: COULD NOT LOOK (macOS, no systemd).
- `switch()` cost under SteveDesktop's pushed snapshot (`control_snapshot.use_snapshot`): COULD NOT LOOK on this Mac.
- How many `in_game` mods a `to_run_text` sweep covers at once on the live fleet: NOT MEASURED (FlowWorks reads `his_walk` now).
- The selftest file (queue position 223) was not read for its own waste.
