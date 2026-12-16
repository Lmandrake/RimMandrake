# Whole waste read: scene_hands.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 115.
Read all 247 lines (13,470 bytes) at origin/main `743b4112d4bad229717b3303ca0dfa20e98a9f23` on
2026-12-16 08:30–08:40 PST, on the Work Desktop (macOS). Source SHA256:
`e5a0a1dc6d75f4b6bf257cf218cead90fb4787bd040eb22b50fbf0b6fd87206b`.

## Before the read

The newest clean records were `infrastructure/state/code_review/BENCH.jsonl` (2026-11-28) and
`OUTSIDE_REVIEWER.jsonl` (2026-11-25; the queue cites line 1214, 2026-12-03). All of them are before the rule date,
so the read was owed. No `reads/` report covered the file, and the file has no flag. The file's newest commit is `089518f17d`.

## Recurring callers

The queue's static timer chain is `rm-clone-return.timer` → `rm-clone-return.service` → `detached_helper.py` →
`scene.py` → `scene_hands.py`. In `detached_helper.py` the only mention of a scene is the prompt text at line 194, so
that chain reaches the module only through a launched worker that runs `scene.py`, not on every timer firing.
The real callers are: `scene.py` (the hand objects at :685/:689/:1175/:1177; the trace checks at :1035–:1071
and :1203), `scene_compare.py` (:90, :174), `rimflow/scene_judge.py` (`Trace.__init__`, :90), and
`selftest_scene_library.py`. The cost of each `RunUntil`/`Slice` method is one or two bridge calls; this module adds no loop
or wait of its own (polling lives in `scene.py`).

## Measurements

- **Trace checks, per-row cost, polish.** A 100,000-row synthetic trace measured `trace_fault` 0.0105 s,
  `ran_on` 0.0052 s, `unreadable` 0.0196 s, `last_values` 0.0028 s. At 1,000 rows each took ≤0.0001 s.
  `trace_fault` makes 5 full passes over the rows (measured by an iteration-counting list): three `recs()` filters,
  the `n` list, and a fourth `recs("close")`. One pass would do. The largest checked-in trace-like records are
  41,620 lines (`design/specs/2026-11-23-bridge-v2/experiments/rand_trace_runs_300.json`), so the saving is
  under 5 ms for each scene run. That run waits seconds to minutes on the game. Listed as polish, not fixed.
- **Repeated call at the caller, polish.** `scene.py:1203` calls `hands.trace_fault(rows)` twice when the trace is
  not whole. This happens only on the dead-driver takeover path (`_found_run`) and costs the same ≤10 ms. It is in `scene.py`, not this file, so it is
  listed as polish for that file's read.
- **Two deciders, none.** `REFUSALS` (refusal-name mapping) and `WHY` (Slice state → why) are each decided only here.
  `scene_judge.Trace` imports `trace_fault` instead of copying it. No duplicate was found.
- **Dead or retired code, none proven.** The `Slice` docstring says "Kept until jawa/run_until has landed". `jawa/run_until`
  exists in `JawaBenchHands.cs`, but `scene.py:689/:1177` still falls back to `Slice` for a game whose companion
  has no `jawa/run_until`, and `jawa/scene_slice` is still a live tool (`JawaBenchSceneTick.cs`, `scene_recorded.json:1959`).
  No proof shows that every game's deployed companion has `jawa/run_until`. Deployed companion versions: NOT READ (no game was reached).
  Removing `Slice` would change what a check reads, so it is reported here and was not made.
- **Unbounded growth, none.** `RunUntil.names` grows with the probes of one plan for each hand object. A hand object is made for each
  session (`scene.py:685`), so the growth is bounded by the session.

No significant finding: nothing in this file runs on a timer, landing, launch or loop path at a cost that can be measured.

## Tests

`python3 src/RimMandrake/Utils/selftest_scene_library.py` on unchanged origin/main `743b4112d4`: rc=1, 60.7 s wall.
"scene library: 22 of 22 checks passed"; "other promises of the pages: 71 of 72 passed". The one FAIL is
`test_open_refuses_owner_hold_under_an_inherited_take` ("wrong lock setup": the live control store holds a
`pipe off game:ArchSmall` TEMPORARY STOP, act ct_000035, "his walk"). The red comes from the environment and is not
caused by this file. Nothing was changed, so there is no run after a change.

## NOT READ

Live bridge behaviour of either hand (no game reached from this Mac). Real trace sizes from game runs (the
`recordDir` traces live on the Windows games). Which deployed companions lack `jawa/run_until`. The C# side of the
wire. Fresh read: n/a (no code changed).
