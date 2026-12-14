# Wrecked Machines 0.2.0: scope proposal

Written 2026-12-14 by the Designer (detached BENCH helper of line
`RIMMANDRAKE_BRING_HIM_WRECKEDMACHINES_S_NEXT_VERSION_SCOPE`). This page proposes a scope. It opens nothing.
The user picks the scope: his words of 2026-12-14, 11:23 AM PST: "Make sure to ask me design decisions to pick the next versions. That is not an automated process." His answer then goes into `../VERSION.json` as `scope_answer`
(`src/RimMandrake/rimflow/roles/designer.md` §A mod's next Design Version). No bar of 0.1.0 moves.

## Why now

- The user, 11:12 AM PST 2026-12-14: "let's design the next versions of working mods with meaningful tests in place so
  we can validate that we still can do what we used to succeed at. It's possible the crystallization hurt our process
  somehow. Let's design the next versions of those three done mods and let them take the time instead."
- So 0.2.0 has two jobs: give the player something worth having, and prove that the pipeline still takes a mod from
  design to a pass. Every new bar below has an offline check, a live scene of kind A, and a PASS and a FAIL reading
  written before the first run.

## The version number

- **0.2.0.** The user named it: "0.2.0 Wrecked Machines includes the story of kludged->refurbished through the color,
  regularity of presence, and animated flickering or pulsing lights as well" (about 10:45 PM PST 2026-11-30), and by
  card at the 0.1.0 pass: "When does WreckedMachines 0.1.0 pass? → Pass now, art is the next version"
  (`OWNER:1797204171928281588`, 2026-12-13). New features with no change to a saved game's meaning: a MINOR step.

## Where the mod stands (read 2026-12-14)

- 0.1.0 passed on 2026-12-13 (`../passes/0.1.0.json`, tag `mod/WreckedMachines/v0.1.0`, commit `092ab5896f`). His
  walk said of the mechanics: "Otherwise all tests pass." He refused the pictures (`OWNER:1797200262478153335`).
- **Main is already past the passed version.** The redraw item
  `RIMMANDRAKE_REDRAW_WRECKEDMACHINES_LEVELS_SMELTER_IS_PROTOTYPE` closed at `1b030dceac` (2026-12-14 04:10Z): 292 new
  pictures for 19 machines in every level and facing, installed in `src/RimMandrake/WreckedMachines/Textures/` with 17
  `Patches/WreckedMachines_*Redraw.xml` files and the power cell and emanator art patches; the Smelter's 16 approved pictures stay. Its pick sheet and keeper save
  `WRECKEDMACHINES_REDRAW_20261213_R9_FIXED` wait for the user's picks
  (`src/RimMandrake/WreckedMachines/art_source/Redraw_2026-12-13/LOOK.md`). The Kludged emanator was redrawn again at
  `f7c7caf378`.
- The pass record lists 32 checks under `unchecked` and 16 bars under `bars_without_certificate`. The quiet-range port
  of the mod's live scenes (`RIMMANDRAKE_PORT_WRECKEDMACHINES_SCENES_ONTO_QUIET_RANGE`) is landing now. The 0.2.0 live
  pass is where those old scenes run again on the range, on the new art.
- All permanent art is cold: no picture holds a lit lamp, flame or glow (his rule of 2026-11-30, the redraw's
  `LOOK.md`: "All comparison art is cold and unlit"). The smelter's fire layers exist in
  `src/RimMandrake/WreckedMachines/art_source/NextArt_2026-11-30/smelter_lights/layers/` (12: Kludged, Refurbished,
  Pristine; four facings) and are not installed.

## The blocks

Legend: **New art**: the block needs pictures that do not exist today. **His call**: only the user can decide it.

### Block A. The machines look their level (the redraw) — RECOMMENDED

- **What the player sees.** Each machine tells its repair story at a glance, in every facing. The wreck is a broken
  machine, not debris. Kludged looks wrong and barely working, with problems still in view. Refurbished is a competent
  repair made with older, wrong technology, and is never the original's picture. The original machine is redrawn and
  is the cleanest of the four, as the Smelter is.
- **Size.** Built. Left: his picks on the sheet, a redo of any picture he refuses, and a rebuilt walk map.
- **New art.** Made already (292 pictures). A refused picture needs a redraw by Codex and the second judge
  (`design/RimMandrake/art_judge_brief.md`).
- **His call.** Yes. The choice in plain words: for each of the 19 machines and each level, keep the new picture or
  send it back for a redraw. The sheet and the keeper save are ready (`LOOK.md`).
- **The bar (proposed).** `levels_tell_their_story`: "Each machine's four levels tell the repair story at a glance in
  every facing: the wreck is a broken machine, Kludged barely works and looks wrong, Refurbished is a competent repair
  in the wrong technology and not the original's picture, and the original is the cleanest of the four."
- **How it is tested.**
  - Experience that passes: a fresh reader names the level of every machine in every row and facing from captures,
    and calls each wreck a machine.
  - PASS reading: every level named right in every facing; for each line, the Refurbished picture differs from the
    original over more of the machine than the planted row does.
  - FAIL reading: one level named wrong in one facing, or one Refurbished picture as close to its original as the
    planted row.
  - Offline check: extend `T_LEVELS_AT_GLANCE` (`selftest_wm_levels_at_glance.py`) from Wrecked against Kludged to
    each neighbouring pair (Kludged/Refurbished, Refurbished/original) in every facing, with its two readings
    (`src/RimMandrake/Utils/two_readings.py`). A reading between them is UNDECIDED, and the look decides it.
  - Live scene: `sc_three_looks_rows` (it already stages one row for each facing of a machine that turns), kind A.
    The cheapest test that decides: a fresh judge beside the keeper save (`judge_beside.py`) on captures of the
    rotation grids that exist, if the deployed build matches; no new staging.
  - His look: the sheet picks, then his walk. A `TO HIS EYE` grant does not pass this bar.
- **Old checks it could break.** `levels_told_apart` (`sc_three_looks_rows`, `sc_marks_agree`, `T_LEVELS_AT_GLANCE`,
  `selftest_wm_glance_draw_size.py`, `selftest_wm_autofarmer_picture.py`); `inv_smelter_line`
  (`selftest_wm_smelter_cold_art.py`); `T_ONBOARDED_SET` and `T_ONBOARDING_COMPLETE` (texture slots of every line);
  `wreck_is_found` ("a machine, not debris"); `switch_gives_machine_back`: the Redraw patches change the original's
  picture with no condition, so a machine whose line is off comes back working but drawn in the new original picture.
  That is his order ("The original art should also be redone"); the scene `sc_switch_machine_off` must read it as
  expected, not as a fault.

### Block B. The smelter's fire tells its level — RECOMMENDED

- **What the player sees.** A smelter with no power or no work stands cold and dark. When it works, fire shows inside
  it, and the fire tells its level. Kludged: the fire gutters, dies in some openings and not others, burns a dirty
  uneven colour, and smoke leaks. Refurbished: a clean fire in every opening, held steady, with a surge of power now
  and then. The original: a steady clean fire. A Wrecked smelter never lights.
- **His words.** "Lights should turn on when power is connected not as part of permanent art" and "I think it would be
  very cool if the light flickered and erratically shone in the kludged and held solid in the refurbished with
  occasional pulses of power from within" (about 10:36 PM PST 2026-11-30); "The smelter's lights don't come from
  bulbs. It is a smelter. It's the presence of (or malfunctioning levels of) flame and smoke within." (about 10:48 PM
  PST 2026-11-30). His style pick, by card (about 9:24 AM PST 2026-12-01): "Which fire style should the smelter get →
  Row 2: gutter and surge".
- **Size.** Medium. One comp on the smelter's levels that draws the fire layer over the cold picture, with a strength
  that moves by level; one Mod Settings switch (on by default); the 12 layers installed at the size of the installed
  cold pictures (`install_cold.py` halved the cold pictures; the layers must match). The suggested motion numbers are
  in `art_smelter_lights_2026-11-30.md` (they are not bars).
- **New art.** No. The 12 layers exist and passed `lights.py check` and two judge rounds.
- **His call.** Whether the block is in 0.2.0 (the scope pick). He picked the style already. His walk decides how
  it looks.
- **What "working" reads.** The comp draws the layer only when the machine has power and a process is running. The
  builder reads the running state from the factory mod's processor comp, which this mod already patches
  (`CompAdvancedResourceProcessor`, `Source/RM_ProcessLists.cs`). [guess ~70%] that this comp exposes a running state
  without a new patch; the builder confirms it first.
- **Guiding principles.** Entry 4: the fire suggests that the machine works, and it is shown only when the machine
  works. Entry 5: the load is a draw on each spawned smelter, with no tick and no map grid; the strength is a function
  of the game's real time and the machine's id, so nothing is saved.
- **The bar (proposed).** `fire_shows_work`: "A smelter with no power or no work stands cold and dark. A working
  smelter shows fire inside it, and the fire tells its level: Kludged gutters, dies in places and leaks smoke;
  Refurbished holds a clean fire with a surge now and then; the original burns steady. A wreck never lights."
- **How it is tested.**
  - Experience that passes: the player can tell a working Kludged smelter from a working Refurbished one by its fire
    alone, and sees no fire on a smelter that has no power, no work, or is a wreck.
  - PASS reading: in the live state read, the layer is drawn on each working smelter (Kludged, Refurbished, original)
    and on none of the cold ones; over the sampled seconds, the Kludged strength drops near zero at least once and
    differs between openings, the Refurbished strength holds and rises above its hold at least once, and the original
    stays constant.
  - FAIL reading: a layer drawn with no power, with no work, or on a wreck; or a Kludged trace that a reader cannot
    tell from the Refurbished one.
  - Offline check: the strength function and the on/off rule as shipped kernel code against a fake clock and a fake
    machine (the pattern of `Source/SelfTest/RepairWalk.cs`), red first on a planted rule that lights an unpowered
    machine and on a planted Kludged curve copied from Refurbished. Plus `lights.py check` on the installed layers
    (cold plus layer rebuilds the working picture).
  - Live scene: `sc_fire_shows_work`, kind A. Staged: one smelter of each level on a powered net, each with a running
    process; one Refurbished smelter with its net cut; one with no process. Read: the comp's drawn state and strength,
    sampled over a few real seconds; a strip of frames at near zoom for a fresh judge. Control: a planted Kludged
    smelter that uses the Refurbished curve; the judge must call the two not told apart. The cheapest test that
    decides: one state read with no pawn and no time advance; the frame strip is the look.
  - His walk: one station with four working smelters beside one cold one.
- **Old checks it could break.** `sc_marks_agree` (the no-power and breakdown marks must still show; the fire must
  not show on the cut net); `sc_three_looks_rows` (its rows are unpowered, so they stay cold: the scene states that);
  `inv_mod_settings` and `sc_all_switches_off` (a new switch); `sc_old_save` (a 0.1.0 save loads with the new comp);
  `T_LINT_DEFS`.

### Block C. A relic's value is left out of colony wealth — RECOMMENDED

- **What the player sees.** Restoring machines does not make the colony a bigger target. A Wrecked, Kludged or
  Refurbished machine adds nothing to the colony wealth that raids are sized by, and still sells for its value. A
  machine restored to the original counts as the base game counts it.
- **Source.** `README.md` entry "A relic's value is left out of colony wealth" (the bench's note of his card of
  2026-10-03; record decisions `d_feasible_wealth`, `d_wealth_next_version`). Today it is the 0.1.0 bar
  `inv_wealth_exclusion` with scope `later`.
- **Size.** Small. One Harmony patch where the game counts building wealth. It covers this mod's Wrecked, Kludged and
  Refurbished defs, read from the machine lines; the original (the factory mod's or the base game's machine) still
  counts, because the base game counts it.
- **New art.** No. **His call.** Whether the block is in 0.2.0 (the scope pick); nothing else.
- **The bar (proposed).** `relic_brings_no_raids`: "A repaired machine standing in the colony does not raise the
  colony's wealth, so restoring machines does not bring bigger raids; the machine keeps its trade value."
- **How it is tested.**
  - PASS reading: the colony's building wealth is the same before and after a Refurbished power cell and a Kludged
    smelter are installed, and each machine's market value reads above zero.
  - FAIL reading: the building wealth rises by about the machines' value.
  - Offline check: the set of excluded defs equals the mod's level defs from `Defs/MachineLines/` and holds no
    original, red first on a planted list that adds the base game's power cell.
  - Live scene: `sc_relic_wealth`, kind A, one state read on a quicktest map, no pawn, no time. Control: the base
    game's power cell installed the same way raises the reading (the exclusion is not a broken counter). On the 0.1.0
    build the main read is red (the README's acceptance test).
- **Old checks it could break.** `T_LATER_STAYS_OUT` (its wealth row must leave, because the bar moves from `later`
  to approved: the version's changed check); `sc_old_save`.

### Block D. Test housekeeping that 0.2.0 owes anyway — RECOMMENDED

- **What the player sees.** Nothing. These lines make the version's tests cheaper and stronger.
- **Size.** Small.
- The cannery scene runs on the small list (`README.md` entry): `sc_cannery_tier` moves to `wreckedmachines_solo`.
  This saves one cold load each live pass. Acceptance test in the entry.
- The five wording lines of the Cold Reader exam in `../polish.md` are taken: 0.2.0 changes `tree.json`, and the
  polish list says the run that changes the tree takes them and then takes the exam again (`exam_retake.py plan`).
- The capture packet of `sc_three_looks_rows` records the shuffle key and each machine's inspect text beside the
  captures (two lines of `../polish.md`), so a judge reads the picture against the text directly. Block A's bar
  rests on this scene.

### Not recommended for 0.2.0

| Block | What the player would see | Size | Why not now |
| --- | --- | --- | --- |
| Fire and lights for the other 19 machines (**new art**) | Every working machine lights up by its level, as the smelter does | Large: about 219 new layers (18 machines × 3 lit levels × 4 facings, and the emanator's 3) and a judge round | His rule is met without it: every picture is cold, and no false light shows. Proposed for 0.3.0, after the smelter proves the comp. The Conductor decides. |
| A salvaged turret (**new art**) | A turret found as a wreck and repaired like the others | Large: art, combat behaviour at each level | Not in his statement of what 0.1.0 supports; needs its own design. |
| Onboarding helped by a program | Nothing in game | Medium | A tool for us, not the player. |
| Distillation moves to FlowWorks | The same machine, onboarded from FlowWorks | Medium, crosses two mods | FlowWorks has its own version in the pipeline; doing both at once ties the two passes together. |
| The salvage rule gets its own home | Nothing in game | Medium | Its home mod is the first decision, and the rule works as built. |
| Repair of ship components | Repair on ship parts | Large | Design work (`RIMMANDRAKE_EXTEND_WRECK_REPAIR_TO_SHIP_PARTS_NEXT_VERSION`). |
| The Utinni holy repair | A god-ship repair rite | Large | A separate design in the RimUtinni tier. |
| A quest that points at a wreck (**his call**) | A quest leads to a wreck or rewards an Ancient Component | Medium | His call: the Designer read "via plot" as the campaign's story, not this mod's. A word from him moves it. |

## The recommended scope

**0.2.0 = Blocks A, B, C and D.** Three new bars: `levels_tell_their_story`, `fire_shows_work`,
`relic_brings_no_raids`. The 30 bars of 0.1.0 stay with their words, except that `inv_wealth_exclusion` moves from
`later` to approved under Block C.

- **Worth playing.** Every machine looks its level, the smelter shows its repair state in its fire, and restoring
  machines stops being a hidden raid cost.
- **Small enough to pass in days.** Block A is built and waits only on his picks. Block B is one comp, one switch, 12
  installed layers and one scene. Block C is one patch and one state read. Block D is housekeeping.
- **It proves the pipeline.** Each new bar runs the full path: offline check red first, then green; blind round on the
  three new checks; a kind A live scene; his walk. The old bars are proved again where the change touches them (the
  lists under each block, selected by `rerun_relation.py`), and the live pass runs the old scenes on the quiet range
  for the first time.
- **If he wants it smaller,** cut Block C first: A and B are what the user named as 0.2.0.
- **Early look.** A and B change what the player sees. When the scope opens, the Designer writes
  `Early look: 0.2.0 (the redrawn machines in every facing; the smelter's fire by level)` into `../../plan.md`.

## Offline simulation: yes, for Block B only

- **Yes for Block B.** What it covers: the fire's on/off rule (power, a running process, the level, the switch) and the
  strength over time for each level and each opening. The inputs varied: each level, power on and off, a process
  running or not, the switch on and off, and the clock over at least 60 s of game real time. Left out: the drawing
  itself, the shader and the look. Form: the shipped C# kernel compiled against a fake clock and a fake machine, as
  `T_REPAIR_STATE_WALK` does. The live state read of `sc_fire_shows_work` checks it.
- **No for Block A**: art; a look decides it, and `T_LEVELS_AT_GLANCE` already measures the pictures offline.
- **No for Block C**: one cheap state read decides it; the offline check is a def-list check, not a simulation.
- **No for Block D**: no logic changes.

## Decisions on this page

- **The user:** which blocks open 0.2.0 (A to D, or a smaller set), by his answer to the design questions
  (`design/RimMandrake/next_version_design_questions_2026-12-14.md`); and his picks on the redraw sheet (Block A).
- **The Conductor:** writes his answer into `../VERSION.json` as `scope_answer` and opens the version on it.
