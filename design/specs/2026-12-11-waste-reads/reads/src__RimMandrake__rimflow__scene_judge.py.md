# Whole waste read: scene_judge.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 44.
Read all 713 lines (37,392 bytes) at origin/main `07ec197718145b8072b6983d56c76fe90a0c1e06` on 2026-12-16
on the Work Desktop (macOS), detached worker w2. Source SHA256 before the fix:
`2e150e2685f93940aab6504cc065cf9b53abd04157f720916ed75997a2f87701`; after:
`0ad0800e4e6af5492246af84943f5ea89337b96ca170f2e9f6dfdd1526876b06`.

## Before the read

The newest clean records are `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1241` (2026-11-26) and
`infrastructure/state/code_review/BENCH.jsonl:5611` (2026-11-28). Both are before the 2026-12-11 rule date, so this read was owed.
The flag at `infrastructure/state/code_review/flags/BENCH.jsonl:288` (2026-12-04) remains debt. This read neither clears the flag
nor declares the component CLEAN. The source's newest commit was `d3834a6cf6e3d247d5b108a93e93ee108fcda36a` (2026-12-14).
No `reads/` report covered the file.

## Callers

- `src/RimMandrake/Utils/scene.py` `judge()` and `accept()`: every acceptance run judges each judged run folder once after the
  script, and `scene.py judge <run_dir> [--rejudge]` judges by hand. The queue's static timer chain is
  `rm-clone-return.timer` → `rm-clone-return.service` → `detached_helper.py` → `scene.py` → this file. The chain is a may-run path.
  Enabled timers and executed branches were not measured (no systemd on this Mac).
- `src/RimMandrake/Utils/flight_frames.py judge` uses `Trace` by hand.
- Selftests: `selftest_scene_judge.py`, `Utils/selftest_scene_accept_ledger.py`, `Utils/selftest_scene_identity_ignores_ledger.py`,
  `Utils/selftest_site_watch.py`, `Utils/selftest_scene_mutants.py`.

## Findings

- **Each kept file read twice in one judgement, wasteful, fixed.** `_judge` read the trace, `receipts.jsonl` and `run.json`
  (and `checks.json` when present) whole with `read_bytes` to hash them, then read each whole again with `read_text` to parse it.
  Measured with a `Path.read_bytes`/`read_text` counter on the selftest fixture: 2 reads each of `trace_*.jsonl`, `receipts.jsonl`
  and `run.json` before the fix, 1 each after. The parse now decodes the hashed bytes, so the evidence hash and the
  parsed evidence come from one observation of the file. Before the fix, the bytes that were hashed could differ from the bytes
  that were parsed. Real kept-trace sizes: COULD NOT LOOK. No `trace_*.jsonl` is in the repo; the run folders are on the
  game machines. So the saving per judgement in bytes and time is not measured, only the read count.
  Test: `t_judge_reads_each_kept_file_once` (promise `judge-reads-each-kept-file-once`, added to
  `design/specs/2026-11-23-scene-judge/boundary.md`). The test failed on the old code
  (`kept files read more than once: {'trace_run_fixture.jsonl': 2, 'receipts.jsonl': 2, 'run.json': 2}`) and passes on the
  new code. The test also checks that the kept `evidence_hash` is unchanged.
- **Per-tick frame walk, listed, not fixed.** `Trace.frames()` yields a frame for every tick from start to stop, including ticks
  with no change and no event. `readings()` evaluates every declared role tree on each frame. Measured by setting
  the fixture's span: 2,500 ticks 0.01 s, 60,000 ticks 0.27 s, 600,000 ticks 2.78 s (five roles, one machine). That is about
  4.6 µs per tick. The `stays` node counts ticks between frames, and `first`/`hits`/`misses` record the tick of the first
  hit, so skipping unchanged ticks changes what the evaluator reads. That is not a small fix by this job's rule. The largest
  `# advance-for:` advance in the repo is 1,721,784 ticks (about 8 s by this measure); most are at most 60,000 (under 0.3 s).
  The cost is paid once per judged run, not per timer firing. Polish unless a run of a million or more ticks is judged often.
- **scene_verdicts ledger read twice on a rejudge, polish.** `ledger_append` calls `SV.read` and then `SV.add_run` or
  `SV.add_class`, each of which reads `scene_runs.jsonl` whole again. Counted on a copy of the largest ledger
  (`design/concepts/Ignition/version/scene_runs.jsonl`, 136,541 bytes, 238 lines): 2 whole reads per call, 0.002 s.
  This is once per judged accept run, and a fix would cross into `scene_verdicts.py`. Listed only.

No dead code, duplicate decider or retired requirement met the evidence bar.
- The `old`/`new` keys of a link row (line 193) have no writer in the current companion: `JawaBenchCastCore.cs:126` writes
  `from`/`to`. The selftest's `t_alias_needs_link` uses `old`/`new`. Whether kept traces on the game machines carry the
  older keys is COULD NOT LOOK. This is not called dead.
- `giver_refused` (line 358) and `source == "mod_says"` (line 137) have no writer in the C# found by `git grep`, only the judge
  and its selftest. Both are on the page (`giver-refusal`, `advisory-record`). A writer outside the repo's C# was not ruled
  out, so neither is called dead.

## Tests

Before the fix, all on unchanged origin/main: `selftest_scene_judge.py` 37 of 37. After the fix: `selftest_scene_judge.py`
38 of 38 (the new test included), `selftest_scene_accept_ledger.py` 7/7, `selftest_scene_identity_ignores_ledger.py` OK,
`selftest_site_watch.py` PASS (0 failures), `selftest_scene_mutants.py` 17 of 17.
`boundary_check.py design/specs/2026-11-23-scene-judge/boundary.md --tests src/RimMandrake/rimflow/selftest_scene_judge.py`
reads 23 of 23 promises covered.

## NOT READ

- `conds.py` (`Compiler`, `Evaluator`), `scene_core.Receipt`, `scene_hands.trace_fault`, `scene_cond.probe_name` and
  `scene_verdicts.py` were read only where this file calls them.
- Real kept traces and their sizes, and the judgement wall time on a real run: COULD NOT LOOK (no kept run folder on this Mac).
- Whether the timer chain fires: COULD NOT LOOK (no systemd here).
- Daily growth of `verdict_history.jsonl` (appended once per rejudge, never read by this file): not measured. It is
  not read whole by this code, so it is not unbounded-growth waste here.

## Fresh read

Owed, UNRUN. `fresh_reader.py read --wait --fix d453f6fff147d40e60ad9c19d1ba7501477871df src/RimMandrake/rimflow/scene_judge.py
src/RimMandrake/rimflow/selftest_scene_judge.py` read COULD NOT LOOK on every try for 10 minutes on 2026-12-16 and was stopped.
Codex had no room above its line. Gemini on Archmagi was over the load line (2.33 per CPU), and SteveDesktop and the Work Desktop
could not take whole jobs. Claude had the owner's start pause of 2026-12-15 6:28 PM PST, until the 12:00 PM PST reset on 2026-12-16.
Run the same command when a reader has room.
