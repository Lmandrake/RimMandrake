# UtilityCreatures 0.1.0 pipeline readiness

Read 2026-12-05 between 3:47 PM and 5:10 PM PST, at origin/main `b41d84f60f`, by the BENCH helper of item
`RIMMANDRAKE_DESIGN_UTILITY_CREATURES_FIRST_TOUCH_TWO_ANIMALS` (work bundle
`WB-cause-RIMMANDRAKE-FLESH-OUT-UTILITY-CREATURES-AND-SHARED-SPOTS-HIS-PICK-20261205-234512`). No mod build, no deploy,
no game. The route runs from where UtilityCreatures stands (Designer stage 1, his turn) through Designer stages 2 to 5,
the 0.1.0 lock, the first build, the offline tests, the live plan, the live pass and his walk. This page reads the
pipeline that carries the mod. The mod's design is the Designer's folder (`record.json`, `turn_01.md`, later
`sheet.md`, `tree.json`, `plan.md`, `scenes.json`, `floor.json`).

## Verdict

**NOT READY for a build, because the design is not locked.** This is the state of the mod, not a pipeline defect. No row
below reads BLOCKS for the step that is next (the Designer's stages 1 to 5, which are design text). Read this page again
when stage 5 locks the tree. Before the first build launches, these rows must read Looked with no BLOCKS: the coverage
judge, the small list, the shared settings kit, and the neighbours FlowWorks and Odyssey.

## Readings in path order

| Component | Evidence in this pass | Reading |
| --- | --- | --- |
| Holds and switch | `./pipe why UtilityCreatures` at 4:59 PM PST: "may run: waiting (a Designer turn waits on him (stage 1))". `mod_owner_hold.py show`: UtilityCreatures is not held. His card of 2026-11-28 ("After FlowWorks passes") is met: FlowWorks 0.1.0 passed and is tagged (`mod/FlowWorks/v0.1.0`). The Conductor unblocked the item on 2026-12-05. | Looked. Nothing holds the design. |
| Designer launcher and chain (stages 0 to 1) | `role_launch.py run-now --role Designer --concept design/concepts/UtilityCreatures --apply` at 3:48 PM PST. Stage 0 needed three launches. Runs `rm-role-designer-1796514606` and `rm-role-designer-1796516375` died before claude started: `./sync`'s `git fetch` timed out after 300 s in `/home/mandrake/rm/roles/Designer` (exit 75; the `.err` files are in `D:\ClaudeWork\rimmandrake\dispatcher\roles`). Both runs were classed `void_system`, and the chain launched the stage again by itself. Run `rm-role-designer-1796517544` ended stage 0 done. Run `rm-role-designer-1796517945` ended stage 1 `waiting_owner` at 4:56 PM PST. | Looked. Works, and recovers from a sync failure by itself. The fetch timeout shows in 2 of the 1,135 role `.err` files, both today: RARE. Each voided run was still charged its whole 3,940,000 reservation as `unmeasured` (`stage.json` budget.spent 7,880,000 of 4,000,000). The budget is advisory, and `loop_void_refs` keeps void charges out of the loop ceiling, so the charge stops nothing: NOT ON PATH. |
| His turn (stage 1) | `designer_stage.py turns`: one turn waits on him with three asks (`a_root`, `a_which_animals`, `a_digger_habit`). Each ask carries `evidence_against`. Page: `design/concepts/UtilityCreatures/turn_01.md`. | Looked. The Conductor serves the turn as cards. His answer is recorded on the item, and then a new press runs stage 2. Silence advances nothing. |
| Stage 2 asks still to come | `record.json` holds five draft asks for later turns (`ask_which_two_animals`, `ask_digger_meta_rule`, `ask_cutter_own_behaviour`, `ask_ordered_dig_result`, `ask_training_form`). It also holds open contradictions: vanilla Odyssey's `Dig` trainable (the megavole mines designated rock) against his meta-rule "standard mountain-type mining", and vanilla Odyssey's `AttackTarget` trainable. | Looked. Design work for stage 2, with him. |
| Exam (stage 4) and coverage judge (stage 5) | `refusal_contract.py calibrate --no-run` at about 5:00 PM PST: `coverage_judge` UNTESTED ("12 planted case(s) ran and came out as planted": the brief's text changed after its calibration). | Looked. Only a refusal from a CALIBRATED brief sends work back (`standing_rulings.md` §A refusal carries its path to pass). Before stage 5, read this row again, and recalibrate if it still reads UNTESTED. RARE now; stage 5 is turns away. |
| Neighbour: FlowWorks pits | An ordered dig makes a real hole of the FlowWorks kind (his meta-rules; `admission_proposal.md`). FlowWorks is at 0.2.0, locked (`design/concepts/FlowWorks/version/VERSION.json`). | Looked. A dependency, not a block. The design must name what it takes from FlowWorks' dig (a contract, `CLAUDE.md` §A need that crosses two mods has one contract and one home) and read `PIT_SUPERDEEP_COLLAPSE_1` before it designs the hole. |
| Neighbour: vanilla Odyssey trainables | Found by Designer stage 0 (`result.rm-role-designer-1796517544.json`): `TrainableDef Dig` exists. | Looked. A design question, open in `record.json` contradictions. Not a pipeline defect. |
| New species: art and rosters | Open until his answer to `a_which_animals`. A new species needs art (`art install`, its own schedule), a home biome (`design/RimMandrake/biome_rulings.md`: one biome per animal) and a name by the naming tiers. | UNMEASURED until he picks. When he picks new species, add a row for the art pipeline and the roster. |
| Mod Settings kit | `SETTINGS_KIT_BUILD_GREY_SWITCHES_AT_LAST` (open, filed 2026-10-14): the shared kit cannot grey sub-settings. | NOT ON PATH for the design. At the build, read it again: RARE unless a bar asks for greyed sub-settings. |
| Small list | `design/concepts/UtilityCreatures/version/small_list.json` does not exist (`small_list.py check` names no UtilityCreatures row). | Owed when the first build nears (`admission_proposal.md`). Not owed for design. |
| Mod folder | `src/RimMandrake/UtilityCreatures` does not exist (proposal: `mandrake.rm.utilitycreatures`, namespace `RimMandrake.UtilityCreatures`, prefix `RM_`). | Looked. Created by the first build. |
| Games | `./pipe why` at 4:59 PM PST: ArchBig FREE; ArchSmall FREE. | Looked. No live work before the live plan. |

## Open tickets read against this path

Searched on 2026-12-05: every live item file in `infrastructure/state/items/*.md` that names the Designer, the coverage
judge, `concept_tree`, `seat_sync`, a fetch timeout, a superdeep pit or a trainable (62 files). None names
UtilityCreatures except this item. None reads BLOCKS for the Designer's stages. `SETTINGS_KIT_BUILD_GREY_SWITCHES_AT_LAST`
is the one ticket that the first build may touch (row above). `RIMMANDRAKE_PATCH_SHARED_WORK_SPOTS_BOTH_STAND_IN_IT`
is the sibling concept of the same card, in another mod: NOT ON PATH.
