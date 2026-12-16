# Whole waste read: mod_next.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 100.
Read all 360 lines (16,557 bytes) at origin/main `4f634588b2dac3f8cf44e42108e7dbeea022a99f` on 2026-12-16
by detached waste worker w9 on the Work Desktop. Source SHA256 before the repair:
`99e78298008fd4c09150a59223cc905c5d11e82526d5100269a2568ebd21c0a4`; the source's newest commit was
`bf1610fdcdc742f809a3ccd099a6c018d2fe4433`.

## Before the read

The newest clean record is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:850`, 2026-12-02 (before the
rule date), so this read was owed. The flag at `infrastructure/state/code_review/flags/BENCH.jsonl:195`
(2026-12-02) remains debt; this read neither clears it nor declares the component CLEAN. No `reads/` report
covered the file.

## Recurring callers

- `src/RimMandrake/Utils/maturation_now.py::mod_next_text`, on `rm-maturation-page.timer` (`OnUnitInactiveSec=15min`
  and on change). One `readers()` mapping is shared over every versioned mod of a page gather and dropped at the
  next gather (`_READERS.pop`). 32 `design/concepts/*/version` folders exist in this clone.
- `control.py::why` (`./pipe why <Mod>`, one mod) and the control status page's `tick_reading`/`tick_rows`.
- `maturation.py::next_step` (`maturation.py next`), one mod.
- The queue's static chain `rm-clone-return.timer -> detached_helper.py -> control.py -> mod_next.py` reaches the
  module by import.

## Measured findings

- **Pause state read once per mod, not once per page; wasteful, fixed.** `readers()` memoized every store by its
  arguments. `pause(now)` takes `now`, and each `next_for` call takes its own `time.time()`, so the memo key never
  repeated: the cache that read the holds once per page read `pipeline_pause.state` (pause.json plus the control
  store's switches) once per mod. Measured with counting stand-ins over one shared mapping and 10 mods: pause 10
  reads, holds 1 read. One `pipeline_pause.state` read against a restored copy of the live control store (1.38 MB)
  took 1.29 ms mean over 20 reads on this Mac, so the saving is about 31 store opens and ~40 ms per 32-mod page
  build, not a large wall-clock change. The pause is now memoized without its argument (read at the first caller's
  time, within one gather). `t_shared_readers_read_the_pause_once` failed on the old code with
  `{'pause': 10, 'holds': 1}` and passes with `{'pause': 1, 'holds': 1}`; it also checks that `cache=False` still
  reads on every call. Promise added to `design/specs/2026-11-22-mod-next/boundary.md`.
- **`blocked(spec)` read once per mod; listed, not waste.** The spec differs per mod (mod and stage), so one read
  per mod (10 in the measurement) is the real question per mod, not a repeat.
- **`tick_of` rebuilds `tick_rows(rd)` twice per call; polish.** Measured 32 calls at 1.3 ms total; not significant.
- **`_from_tick(live_clean)` has one caller, always `True`; polish (dead parameter).** The `False` branch
  (`HELD by the Dispatch tick`) is unreachable from inside this module; counted 1 caller in `src/`, 0 outside.
  Listed, not removed: removing it changes a reachable-by-design branch the boundary page names
  (a-lift-binds-before-the-tick).

No duplicate decider, unbounded growth or retired requirement met the evidence bar: the module keeps no state
beyond the per-mapping memo, which `maturation_now.gather` drops each build.

## Tests

Before and after: `selftest_mod_next.py` 0 failed (77 PASS after, with the new test),
`selftest_mod_next_equivalence.py` 0 failed, `selftest_mod_live_cap_claude_only.py` ALL PASSED.
Pre-existing on unchanged origin/main, identical with and without the repair:
`src/RimMandrake/Utils/selftest_maturation_now.py` crashes at `t_graph_fonts_loaded_once_per_style`
(`OSError: cannot open resource`, a font path missing on the Mac), and `selftest_item_identity.py` reads 8 of 9
(`t_a_waiting_mod_names_what_it_waits_for`: no row in `maturation_now.TICK_WAIT`).

## NOT READ

The live page's real pause.json and control store on Archmagi: COULD NOT LOOK from the Mac (the default pause path
is under `/mnt`, read-only here); the per-read cost above is on a restored copy. Timer firing counts and the page's
real mod count were not measured on the host that runs the timer. Callers' modules (`maturation_now.py`,
`control.py`, `pipeline_pause.py`) were read only at their call sites.
