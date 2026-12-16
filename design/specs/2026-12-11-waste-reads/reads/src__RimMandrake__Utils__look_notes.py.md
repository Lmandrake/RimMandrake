# Whole waste read: look_notes.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 114.
Read all 298 lines (13,599 bytes) at origin/main `4967ab85dde810f55fb626f1058bb0bb905f3cad` on
2026-12-16 at 08:35 PST, by detached waste worker w5 on the Work Desktop (macOS). Source SHA256:
`94a266923addcabfbc081a00bd0ccbfa088526a1aa6fa95b6d210744e1c07df0`.

## Before the read

`git pull --rebase` succeeded and the source matched origin/main. The newest clean records,
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1199` (2026-12-03) and
`infrastructure/state/code_review/BENCH.jsonl:5346` (2026-11-27), predate the 2026-12-11 rule date, so
the read was owed. No flag is recorded for the file. The source's newest commit is `90489a1194`.

## Recurring callers

The queue's static timer chain is `rm-clone-return.timer` → `rm-clone-return.service` →
`detached_helper.py` → `brief_commands.py` → `maturation.py` → `look_notes.py`. `brief_commands.py` names no
`look_notes` symbol; the reach is through `maturation.py`'s import. In `maturation.py`, `LN.notes` is called
by the walk-brief writer (line 7520) and by `walk_brief_pins_why` (line 5845) inside the walk-brief check
(line 7611); `LN.save_why` is called by the same gate. These run once per walk-brief write or check of one mod,
not on every timer firing. Enabled timers and executed branches were not measured (systemd is not on this host).
Hand callers: `roles/walk_brief.md` (paste the notes) and `conductor_cards/walk.md` (`pin`).

## Measured findings

- **Cost of one `notes` call, measured, no finding.** `notes` was run for every one of the 51 folders under
  `design/concepts/` with `open` counted: 51 open attempts in total (one `pins.json` attempt per mod), zero pins
  files present, zero listed rows, 0.63 ms for all 51. The walk-brief gate calls `notes` a second time after the
  writer's call, one extra failed open per brief: polish.
- **Per-pin re-read of the reader's file, polish.** `read_now` opens and reads `read.path` once per pin, so two pins
  on one file read it twice. Measured live pin count: 0 in all 51 mods. No growth on a timer path today.
- **`save_why` reads every cells file, polish.** `LC.looks` parses all `look_cells/*.json` of the mod to pick one
  (38 cells files exist across concepts). It runs only when a pin is listed, which no mod can reach today (0 pins).
- **Dead code: none.** The in-file `--selftest` and its five `case_*` functions are the item's recorded acceptance test
  (`look_notes.py --selftest` prints `PASS 5/5`) and are reused by `selftest_look_notes.py`.
- **Two deciders, retired requirement, unbounded growth: none found.** `pins.json` grows only by the user's own passes
  through `pin`; a re-pin replaces its entry.

No significant finding; no code changed.

## Tests

`python3 src/RimMandrake/Utils/selftest_look_notes.py`: ALL PASS (11 checks).
`python3 src/RimMandrake/Utils/look_notes.py --selftest`: PASS 5/5. No change, so no after-run.

## NOT READ

`look_changed_labels.py` and `maturation.py` were read only at the call sites named above. Enabled timers,
real cadence of walk-brief checks and any live `pins.json` on other machines were not measured (COULD NOT LOOK
from this host for timers; the repo holds no pins file).
