# Whole waste read: test_camera.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 149.
Read all 151 lines (7,470 bytes) at origin/main `af8ba9a1408988be0e3a21089b7c81169229808a` on
2026-12-16 by detached waste worker w8 (Work Desktop, macOS). Source SHA256:
`7e83a5c6172b5a10343f4c38702689aeab5bff1da38c8d87a1f49194a7d795cd`.

## Before the read

The newest clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:3474`,
2026-12-07; the flag at `infrastructure/state/code_review/flags/BENCH.jsonl:535` (2026-12-07) has the
same SHA256 as the source read here. No reads/ report covered this file. The source's newest commit
was `d3b13ce05f` (2026-12-07). This waste read neither clears the flag nor declares the file CLEAN.

## Recurring callers

Queue timer chain: `rm-clone-return.timer` -> `rm-clone-return.service` -> `detached_helper.py` ->
`scene.py` -> `scene_names.py` -> `test_camera.py`. Callers by import: `scene_names.py` (`point` in
s.stage, s.shot, and a reload; one call per staging), `scene_sitting.py` (`SiteAim(Aim)`: `seen` on every
bridge call, `before_clock` at the hold point), `validation_core.py` (`prepare_site`, one `point`),
`FlowWorks/northstar/concept_scenes.py` (`Aim`: `seen` on every bridge call, `before_clock` per `ticks`),
`modcheck/runner.py` (one `point` per chain). Every path is a live-test run against a game; no path runs
without a bridge round-trip beside it.

## Measured findings

Measurements on the Work Desktop with the module imported from this clone; no game was attached.

- **Per-call cost of `Aim.seen`, not waste.** 1.46 us per staging call, 0.15 us per other call
  (10,000 calls each). A bridge call costs milliseconds, so the camera adds well under 0.1% to a call.
- **`before_clock` re-sorts the whole site, not significant.** With 500 distinct cells in the site,
  each `before_clock` took 0.396 ms (1,000 calls; one jump, 999 skipped as "already on site"). The site
  set grows only with distinct staged cells and is reset at each load, and `before_clock` runs once per
  clock advance, not per tick. Listed, not fixed: no measured run approaches a cost a person pays.
- **`Aim.notes` is written and never read, dead state, polish.** `before_clock` appends each jump's note
  to `self.notes`; a grep of `src/` finds 0 readers of `aim.notes` (callers keep the returned note
  themselves: `concept_scenes.py` into `receipt['camera']`, `scene_sitting.py` into `hold['camera']`).
  Growth is bounded by jumps: at most one per load plus one per site move of `MOVED` (12) cells. Listed
  as polish; removal changes no reading and saves no measurable cost.

No duplicate decider, unbounded growth or retired requirement met the method's evidence bar.
`SITE_MAX` (60) and `MOVED` (12) each state the view they guard in their comment.

## Tests

`python3 src/RimMandrake/Utils/selftest_test_camera.py`: 6 of 6 checks passed (before; no code changed,
so no after run is owed).

## Not read

The live cost of a `rimworld/jump_camera_to_cell` call: COULD NOT LOOK (no game on this machine).
The timer's real firing cadence and how many scene runs reach this module per day: NOT READ (systemd
does not run on macOS). The callers' own code beyond their calls into this module: NOT READ.
