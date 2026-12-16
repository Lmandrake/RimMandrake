# Whole waste read: selftest_modledger_version_bars.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 243.
Read all 299 lines (16,510 bytes) at origin/main `c3e7d10d252a938607a386533baeaff85629f2ec` on
2026-12-16, by detached waste worker w7 on the Work Desktop (macOS). Source SHA256:
`56c059f20cacfde2051726437d83d9e9e83c5bec060c7532b31e09299be46320`.

## Before the read

The source matched origin/main. Its newest commit was `89936de0da` (2026-12-03). The newest clean record was
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1497`, dated 2026-12-05. No reads/ report or clean
record dated after 2026-12-11 covered this file. The queue entry has no flag and an empty static timer chain.

## Recurring caller

No timer reaches this file (queue.json `timer_chain: []`). The landing is its recurring caller:
`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_modledger_version_bars.py.json` runs it at
`./publish` when the boundary page `design/specs/2026-11-25-ledger-follows-version-bars/boundary.md`,
`modledger.py`, `modledger_backfill.py` or `maturation.py` changes. That record declares 0.5 s.
`maturation.py` changes often: 299 commits since 2026-11-01 (`git log --since=2026-11-01 -- maturation.py | wc -l`).
The page's index (`src/RimMandrake/Utils/boundary_pages.d/2026-11-25-ledger-follows-version-bars.boundary.md.json`)
names this file.

## Measurements

- One run: 33 `ok` lines, `selftest_modledger_version_bars: 0 failures`, rc 0. Wall time 0.85 s to 1.18 s real
  over four runs (`/usr/bin/time -p`), 44.1 MB peak resident set (`/usr/bin/time -l`). The run was 0.50 s
  under cProfile, and 0.23 s of that was imports.
- Subprocess starts, counted by wrapping `subprocess.Popen.__init__`: 0. The two `lock-bars` CLI cases patch
  `_git_show` and `_git_blob`, so no `git` runs.
- Control-store reads: 81 `control_settings.read_snapshot` calls per run, all from `modledger.config`, which
  is called by `modledger.reduce` (71 calls) and by appends. That cost (0.16 s cumulative) belongs to
  `modledger.py`, and that file's own read already measured and repaired it (`reads/src__RimMandrake__rimflow__modledger.py.md`).
  This file calls `reduce` once per check that needs a state. No check reduces the same ledger twice without a write in between.
- Leftover temp trees: 0 `sel_mlvb_*` folders in `$TMPDIR` after the runs. All six tests remove their trees in `finally`.

## Findings

- **Wasteful work:** none significant. Each case builds its own temp ledger, and that isolation is what each
  case needs. Polish: 20 `ResourceWarning: unclosed file` under `python3 -X dev`, from bare
  `open(...).write` and `json.dump(..., open(...))` / `json.load(open(...))` at lines 61, 101, 103, 115-117, 179,
  195 (six times), 235, 246, 256, 271, 281 and 283. CPython closes these handles at once by refcount, so each one
  costs nothing measurable. Listed, not fixed.
- **Growth with no bound:** none. Every write goes into one `tempfile.mkdtemp` tree, removed in `finally`.
- **Dead code:** none significant. Every helper (`ev`, `vdir`, `base`, `ledger`, `lockrec`, `bars_of`,
  `_lock_setup`) has a call site, and every name the file calls or patches still exists (`M._status_of`,
  `M.cited_file_exists`, `M.designer_step_line`, `M.packet`, `B.sync_bars`, `MT.lock_bars`, `MT._git_show`,
  `MT._git_blob`). Polish: no caller passes `ev`'s `version` parameter (0 calls out of 5), so it always takes its default.
- **Two deciders of one fact:** none. The file only reads what the code under test decides.
- **A requirement that is gone:** none found. The page's six promises still have one test each, and
  `lock-bars` still writes the ledger, as the passing CLI cases show.

Fixed: none. Listed: none. Polish: 20 unclosed test file handles, and `ev`'s unused `version` parameter.

## Tests

`python3 src/RimMandrake/rimflow/selftest_modledger_version_bars.py`: 0 failures, rc 0. No code changed,
so no after-run and no fresh read is owed.

## NOT READ

The internals of `modledger.py`, `modledger_backfill.py` and `maturation.py` beyond the called entry points
(each has its own queue position). How often `./publish` actually selects this test: COULD NOT LOOK, because no
landing-selection log was read. A Linux (Archmagi) timing: COULD NOT LOOK from this Mac.
