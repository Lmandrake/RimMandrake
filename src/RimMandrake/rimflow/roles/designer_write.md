# Designer packet: Stage 3, Write
- The launcher injects this file with `designer.md` and `designer_scene_contract.md`.
- Write `sheet.md`, the tree, `plan.md`, `scenes.json` and `floor.json`.
- Stage 3 is `done` when `concept_tree.py lint` passes and `designer_stage.py check` accepts the scenes, the showcase set and the floor.
- Stage 1 approves the root text **before** this stage. The approval is the user's approval, or an approval delegated under the Evidence-for-Ask rule in `designer.md`.
- Write the tree once, against that approved root.
- Stages 4 and 5 then examine, sign and gate the tree at that version.

## The sheet

- `sheet.md` is the short view the user reads. It cites sources by compact ids: `OWNER:<tsn>` or a bar id.
- The complete evidence lives in `record.json` and the tree.
- Write `sheet.md` as plain bullets under the `# ` title, in the sections below.
- `## the user's words`: the user's words, verbatim, with the date.
- `## does`: one `- [leaf:<bar id>]` line per bar, with the bar's says.
- `## later`: optional. It holds what the user put off to the next version.
- A `[core]` line anywhere blocks the gate.
- The other sections (the definition, the costs, the edges) are for the user to read.
- `lint` does not check the prose of other sections (the definition, the costs, the edges).

## The tree: six-part bars

- The build step accepts only six-part bars, as `designer_cleanse.md` defines them.
- `concept_tree.py write` refuses a mod draft with `experience`, `false_pass` or `red` leaves.
- A locked tree with `experience`, `false_pass` or `red` leaves still lints. Write its next version in six-part bars.
- Write draft JSON. Then run `python3 src/RimMandrake/rimflow/concept_tree.py write design/concepts/<Mod> --draft <file>`.
- The draft holds `subject, kind, root_ref, floor_off, exam_waived, waived, advisory, leaves, whole, checks, rules, meetings`. Add `capabilities` when the draft keeps an inventory.
- The writer, `concept_tree.py write`, stamps the rest: it fills the other fields and voids any signature.
- After the write, run `lint <dir>`. `lint` judges each bar part by part, with the same checks as the cleanse pass. Each refusal starts `definition:` and names the bar, the part and what passes.
- Make each statement in the tree one of three kinds. Never mix them.
- A **bar** (a leaf) is **an experience a player would notice, never a tuning number**. Without it, the user would reject this version. Only bars decide a pass.
- No `says`, `accept`, `reject` or figurative `accept` pins a number, a percentage, a count of asset variants or "every field". Put numbers in `range` or `sees`, or in a check. `lint` refuses the number and names it.
- A **check** (`checks`: `{id, what}`) is a regression reading that we keep.
- A **rule** (`rules`: `{id, rule, touches}`) is a choice we made about how to build it. A builder may attack it (a rule).
- Each bar has these parts. Give each bar every part below. `lint` refuses a bar that lacks one.
- `id`: a letter, then letters, digits or `_`. The sheet names it as `[leaf:<id>]`.
- `says`: one sentence: who notices what, where.
- Write a mechanic in `says` as the conditions it reads: "the mat dies in Direct Sun", not "on Rot maps only".
- `meant`: `{intent, source, figurative}`.
- `source` is the user's words by event, a standing ruling, or `delegated: from what`.
- `figurative` lists each word not to be held literally: `{word, stands_for, accept}`. Write `[]` when no word is figurative. This part prevents the fault of holding a phrase such as "A line of fire" literally.
- `accept` and `reject`: two or more pictures each. Make one accept picture depart from the literal wording. Make one reject picture satisfy the literal wording.
- `lazy`: the laziest build that satisfies the words, word for word one of the reject pictures. Or write `none: <why the words are tight>`.
- `range`: `{varies, left_out}`: the situations the bar holds across, and what is left out.
- `sees`: `{instrument, start, on, control, reset}`: the cheapest instrument that truly tells pass from fail, what must be switched on for its reading to count, and a control against the cheapest other explanation.
- `touches`: every state, geometry or moment the bar shares with other bars and rules.
- `live_only`: `true` or `false`.
- A bar with `live_only: true` adds `live_only_why`: why nothing cheaper can see it.
- Beside the bars, `whole` names the one whole bar: the mod complete, every mechanic on, nothing locked, across its cycle, with a mid-way reload and a second order of the main actions. `lint` refuses a whole bar that lacks the mid-way reload or the second order of the main actions.
- Write one `meetings` entry per thing that two or more bars or rules touch: `{thing, members, holds_together, why}`.
- `holds_together` is `argued` (say it), `measured` (cite it) or `unknown` (name the `## ` heading of `models.md` that would settle it).
- A bar that must re-pass after a renormalization or a new art variant is not a bar. Say the experience instead: "nothing in this biome feeds a forager", "the Doublemaw outruns a colonist".
- Run in-game bars on the home biome. A bar that needs worldgen is refused.
- Read a flyer's flight from `Pawn_FlightTracker` state. A live flight test is allowed, but flight is fast and hard to capture: stills show airborne state, track and speed, not animation smoothness (the Pyrelands hawk run). Say which you used in `sees`.
- To turn what the user says on looking into a bar, use `designer_examples.md` (the quotation table). A remark such as "Looks ridiculous" alone is not a bar. Write your candidate `says` and a reject picture, and let the user correct them.
- Keep the scope the user gave the remark.
- Inherit the floor by hash. Never copy the floor. State only where this mod differs, in `floor_off`, with the user's words.

Enforcement: none, no program reads this section's requirements; the run that takes the role or reads the rule applies them

## floor.json: per-line applicability

- `concept_floor.json` is the bar every mod inherits. In `floor.json` in the mod's folder, give every floor line one status:

  ```
  {"lines": {"<line id>": {"status": "applicable"}, "clickable": {"status": "not_applicable",
    "evidence": "nothing is drawn larger than its cell: src/.../Things.xml has only 1x1 defs"},
    "memory": {"status": "applicable", "evidence_mode": "compressed", "establishes": "..."}, ...}}
  ```

- Test every `applicable` line.
- A numeric `applicable` line may set `evidence_mode` to `measured` (default), `compressed`, `decomposed` or `inferred`. In `compressed`, `decomposed` or `inferred` mode, also set `establishes`. In `establishes`, name which properties that run establishes and which stay inferred.
- Never require a 30-day soak. A 30-day soak is 30 in-game days of advance in one live test.
- When the colony is safe, a live test may make a long clock advance. Follow `design/RimMandrake/debug_process.md` §A long clock advance.
- When this mod lacks a line's object or behaviour (no selectable art, no motion, no visible states), mark the line `not_applicable` with `evidence` that shows the absence. A `not_applicable` line is not a waiver. It needs no words from the user.
- Never use `not_applicable` to excuse a failed applicable line.
- Treat `mod_settings`, `log`, `load_order`, `naming`, `text`, `test_isolation`, `dlc`, `worldgen` and `multiplayer` as applying to every mod.
- Use `disabled` only for an authorised exception, with a matching tree `floor_off` that carries the user's words.
- Never disable a standing ruling (`waivable: false`). The standing rulings are no multiplayer support, no worldgen of any kind, every DLC assumed, mechanics written universal, no live flight test without the user, our names and superb Mod Settings.
- In a basic checkout, cover the canonical supported mod list.
- Document in `save_compat` the consequences of removing the mod from a save.
- A removal test and external compatibility are extended checks. Run them only when asked.
- Numeric lines stay advisory and reported (`src/RimMandrake/rimflow/concept_floor.json`). No calibration is owed until a measured failure asks for one.

## plan.md

- `plan.md` holds structure, reuse, order and risks. In the order, put first the instruments that `sees` and `models.md` name.
- Give three designs in `plan.md` only when there is a real choice.
- Keep every proof obligation of `plan.md`. Never drop one.
- Put every scene in `scenes.json`. This is checked.
- File a build item for every missing script entry point or control step. Name that item in the scene's `entry_point_item`.
- Never file a build item for a missing restoration step. A reset is the harness's job (`designer_scene_contract.md`, "Reset is housekeeping").
- Write no code.
- When the coverage judge returns a run to this stage with gaps, end the run by writing `coverage_fixes.json`. In it, write one claim with evidence for each gap that the run fixed (`designer_lock.md` item 3). The judge treats a gap with no claim as still open.

## The showcase set

- `scenes.json` also holds the ordered `showcases` and `coverage_rest` lists. The full contract is in `designer_scene_contract.md`, "The showcase set".
- Showcase 1 is the user's flagship.
- Pick each next showcase greedily: the scene that covers the most new capabilities. Its functionality must be very different from every showcase already picked.
- Stop when every built or in-scope inventory capability is covered. A capability is covered when a showcase exercises it, or when `coverage_rest` names its cheaper scene or leaf check.
- Run `designer_stage.py showcases <dir>` before `done`.
- Orthogonality (the rule of very different functionality) only chooses showcases. It deletes nothing: every interaction check and the whole bar stay.
- Cite a Conductor instruction with `--per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM`, never as the user's quotation. The rules are in `designer.md`. For who may decide, read CLAUDE.md §Only the user's acts stay with the user; the Conductor may do the rest.

Enforcement: none, no program reads this section's requirements; the run that takes the role or reads the rule applies them
