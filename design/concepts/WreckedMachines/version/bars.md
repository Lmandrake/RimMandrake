# WreckedMachines 0.1.0: the bars, locked as they stood on 2026-11-27

Locked by pipeline (RIMMANDRAKE_ENACT_EVIDENCE_FOR_ASK_VERSION_ASKED_EVERY_TIME). Nothing here edits a bar: this file points at the bars and pins their bytes. State: locked.

Lock commit: `063eb68488bc5cccc3dd2671617fff0a731a591c`. Written by `maturation.py lock-bars` with the first record of the locked bars.

## The locked files

| file | git blob at the lock or recorded re-pin | role |
|---|---|---|
| `design/concepts/WreckedMachines/tree.json` | `156d9349790ba1f899a46c09128c44a826fdff57` | locked input |
| `design/concepts/WreckedMachines/sheet.md` | `0b8ee17f1f2c160dd16d945adcbf5feda4be61c7` | locked input |
| `design/concepts/WreckedMachines/scenes.json` | `bdb6121031bf6a78e786424a10edfe64262113b7` | locked input |
| `design/concepts/WreckedMachines/floor.json` | `73b0861e65894ece17077bc35e206d95f852e511` | locked input |
| `design/concepts/WreckedMachines/exam.json` | `783f32a66ad4c4d2a73fcae39945563ac35bc418` | locked input |
| `design/concepts/WreckedMachines/record.json` | `a2e58febf6a4bb548655e79ea5c90acf1cf43060` | locked input |
| `design/concepts/WreckedMachines/plan.md` | `b5d58825f5a36b713a3b07315ebcfa47d90b1713` | locked input |
| `design/concepts/WreckedMachines/stage.json` | `1addfe1b634282178a0a77acabafcb547b0302a0` | locked input |
| `design/concepts/WreckedMachines/coverage_verdict.json` | `968012c171ae80feaca58aab0e05b94f50344a1b` | locked input |

## Counts at the lock

- Bars: **30**, the ids in `locked_bars.json`.
- A locked file changed after the lock ONLY in test text, check wording or bookkeeping fields is re-pinned here with a journal line; a changed bar is his card (re-pin rule, 2026-11-14).

## Re-pin of 2026-12-10 (the Conductor's repair of three blind-round bar texts)

Conductor act `CONDUCTOR:1796913835462511749` on `RIMMANDRAKE_REPAIR_WRECKEDMACHINES_BARS_THAT_CONTRADICT_OTHERS`: `record.json` holds the repaired text of `inv_power_cell_line`, `inv_smelter_line` and `inv_distillation_module`, with decision `d_blind_round_bar_text_repair`; its pin above is the new bytes. `tree.json` and `sheet.md` are unchanged, so the Stage 4 exam stays valid. `plan.md`'s pin also moves: the art-method pointer that commit 747c8915cd added changed no bar. `stage.json` is re-pinned because the Designer's re-pin wrote it. All 30 locked ids are unchanged and no bar is loosened; `journal.md` holds the before, the loss and the undo. This re-pin certifies no new exam or coverage verdict.

## Re-pin of 2026-12-11 (the Conductor's repair of the text of `inv_smelter_line` and `inv_more_factory_machines`)

Conductor brief of 2026-12-11 (per-ruling `CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM`; item `RIMMANDRAKE_WRECKEDMACHINES_0_1_0_REPAIR_THE_TEXT_OF_INV`). The blind judge (look `LOOK-WreckedMachines-blind_round-1-1a5713` and its loop of 2026-12-12) classed `inv_smelter_line` BAR FLAWED. `record.json` now holds the restated text: `inv_smelter_line` says that the player sees the smelter at four levels with a picture of its own each (Wrecked, Kludged, Repaired for Refurbished, Pristine for the Original), that the wreck does no work but can be studied where it stands and taken apart, and that the smelter is the first factory machine treated, not the only one; `inv_more_factory_machines` loses "Only the smelter is treated today". It cites the user's card of 2026-11-27 "All 18 machines" (`OWNER:1795761534460592124`) and his words on onboarding every machine (`OWNER:1795755673273656447`). The pin moves from `aa5bf35424` to `d52e2302c9`. `tree.json`, `sheet.md` and every other locked file are unchanged, so the Stage 4 exam stays valid; all 30 locked ids stand, and no check, number or code moved. `no_setting_named` (the neutral fixer's "flawed") is left as it is: its terms are defined in its own `meant` and `range` in `tree.json`, and a change to `tree.json` voids the exam.

## Re-pin of 2026-12-11 (the Conductor's repair of the text of `inv_grade_changed_signal`)

Conductor brief of 2026-12-11 (per-ruling `CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM`; item `RIMMANDRAKE_RESTATE_WRECKEDMACHINES_FLAWED_BAR_TEXT`). The blind judge (look `LOOK-WreckedMachines-blind_round-1-aec803`, unit `rm-card-look-wreckedmachines-1-b5c6db39660b`, sealed 2026-12-12T02:41:06Z) classed `inv_grade_changed_signal` BAR FLAWED: its text ended "Not built." while `RM_MachineRepair.cs` sends `RM_WM_LevelChanged` and the bar's own check `T_REPAIR_STATE_WALK` walks it. `record.json` now holds the restated text (one signal on each change of grade, naming the machine and its grade before and after), with `impl` present and a true `search_scope`. The pin moves from `d52e2302c9` to `a2e58febf6`. `tree.json`, `exam.json`, `sheet.md` and every other locked file are unchanged, so the Stage 4 exam stays valid; all 30 locked ids stand, and no check, number or code moved.
