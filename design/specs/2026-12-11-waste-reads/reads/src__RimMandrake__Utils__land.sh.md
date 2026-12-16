# Whole waste read: land.sh

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 122.
Read all 187 lines (11,186 bytes) at origin/main `978a097e5afbbd2c01a960e6cd5d8ff60050ca7f` on 2026-12-16
on the Work Desktop (macOS), by detached waste worker w5. Source SHA256 before the fix:
`d48e34d10c791ba5b836d219916df7f939f19acf986c1383ba992a802b665b5f`.

## Before the read

The file exists. The newest clean record is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:21`
(2026-11-30). The later flag at `infrastructure/state/code_review/flags/BENCH.jsonl:752` (2026-12-12, the
guarded-landing lease) remains debt; this historical waste read neither clears the flag nor declares the file CLEAN.
No reads/ report covered this file.

## Recurring callers

Queue timer chain: `rm-clone-return.timer` (`OnUnitInactiveSec=1h`) → `rm-clone-return.service`
(`detached_helper.py return --all`) → `conversations_land.py --apply` → `land.sh -m <msg> <up to 200 paths>`
(`BATCH = 200`). Other program callers: `rm-seat-tidy.service`, `role_clones.py`, `maturation_dispatch.py`,
`designer_stage.py`, `transient_pin.py`, `seat_sync.py`, `handoff.py` (grep of `land.sh` over `src/`).
Every `./publish`-free landing of a worker goes through it.

## Measured findings

- **One whole-index rewrite per listed path in `-m` mode, wasteful, fixed.** `build()` seeded a temp index from
  origin/main and then ran one `git add -A` or `git rm --cached` per listed path. Each call reads and rewrites the
  whole temp index: this repo's index holds 84,564 entries (12.3 MB). Measured in this clone (git 2.55.0, Mac) with
  the same commands on a temp index and N edited files, per-path calls against one call for all:
  N=1 0.16 s vs 0.15 s; N=3 0.39 s vs 0.16 s; N=10 1.02–1.04 s vs 0.17–0.25 s; N=50 3.75 s vs 0.23 s. The trees
  written were identical in every run. Each call is also repeated on every race rebuild. A `conversations_land.py`
  chunk of 200 paths, by the measured ~75 ms per path, spent ~15 s per build (extrapolated from N=50, not run at 200).
  The fix collects present paths and absent paths into two NUL lists and stages them with one `git rm` (first) and
  one `git add -A`, both `--pathspec-from-file --pathspec-file-nul` under `--literal-pathspecs`; the per-path
  existence check and its refusal message are unchanged. The rm runs first because `add -A <folder>` already drops a
  deleted path under a listed folder, and an rm of that path afterwards would match nothing and die.
  Tests `-m mode: four present paths stage in one index call` and `-m mode: one present and two deleted paths take
  one add and one rm` (in `selftest_land.py`, through a git shim that logs index calls) failed on the old code
  (calls `['add','add','add','add','add']` and `['add','rm','rm']`) and pass on the new; they include a path with a
  space and a leading `-`, and a listed path that is absent from the worktree but present on origin.

## Other categories

- **Growth with no bound:** none. land.sh keeps only `$TMPDIR/land.$$*` temp files, removed by the EXIT trap.
- **Dead code:** none found. Every env knob (`LAND_REPO`, `LAND_REMOTE`, `LAND_BRANCH`, `LAND_SYNC`,
  `LAND_RACE_PAUSE_MAX_S`, `LAND_UNCONFIRMED_MAX`, `LAND_EXPECT`) has a caller or a selftest case.
- **Two deciders:** the race retry policy mirrors `publish.py`'s (stated in the comment at the loop). Not shown to
  give a different answer on any input; not measured. Listed, not a finding.
- **Stale requirement:** none found.
- The retry loop's `git ls-remote` per failed push is one network call per race, bounded by origin's progress or
  `LAND_UNCONFIRMED_MAX`; polish at worst.

## Tests

Before the fix: `selftest_land.py` 30 PASS, ALL PASS on unchanged origin/main; with the new checks added on the old
code, 2 FAIL. After: 32 PASS, ALL PASS. `selftest_land_door.py` and `selftest_conversations_land.py`: ALL PASS after.

## NOT READ

- The real `rm-clone-return` timer cadence and how many paths a real `conversations_land` chunk holds per firing:
  COULD NOT LOOK on the Mac (no systemd). The daily saving is not claimed.
- The SteveDesktop/WSL cost per index call: COULD NOT LOOK; only the Mac was measured.
- `seat_sync.py` and `land_door.py`, which land.sh calls, are their own queue entries.
