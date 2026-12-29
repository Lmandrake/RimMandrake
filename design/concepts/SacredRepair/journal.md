# SacredRepair: journal

This is the mod's memory for the Maturation Pipeline (`design/specs/2026-11-13-maturation-pipeline.md` §5, "The steward and the journal").
The top part, **the mod as it stands**, is rewritten at every stage change and stays under two screens. The
**history** below it is only ever added to.

SacredRepair entered the pipeline as the RimUtinni-tier specialization of `WreckedMachines` (the holy aspect of repair
on the Jawa god-ship), admitted after generic `WreckedMachines` 0.1.0 locked (2026-11-27, `063eb68488`) and passed
(2026-12-13). Owner's words on `RIMMANDRAKE_ADMIT_WRECKED_MACHINES_FABLE_GENERIC_FIRST` (2026-11-19 ~8:35 AM PST,
`OWNER:1795106694655684530`): "It has a generic possible implementation and then the Utinni-specific weaving it into
the god-ship concept. ... Then the Utinni specialization would bring in the holy aspects of repairing the work."
Ticket: `RIMMANDRAKE_DESIGN_UTINNI_HOLY_REPAIR_AFTER_GENERIC` (Conductor delegated call `CONDUCTOR:1795106957887418537`,
`CONDUCTOR:1795106994878118341`).

## The mod as it stands

- **Waiting on:** the Designer first-touch pass (Stage 1, stages 0-5 via role_launch.py run-now --role Designer --concept design/concepts/SacredRepair)
- **Stage now:** Stage 1, the Designer, since 2026-12-15 7:09 PM PST (`version/stage_record.json`).
- **Mod:** `src/RimUtinni/SacredRepair` (`mandrake.rut.sacredrepair`, namespace `RimMandrake.Utinni.SacredRepair`, prefix `RUT_`), the RimUtinni holy-repair companion to `mandrake.rm.wreckedmachines`. Not built yet.
- **Design Version:** 0.1.0, open (`version/VERSION.json`). No locked design yet; the Designer's Lock step cuts it.
- **Input:** grounded pre-Designer spec in `design/concepts/SacredRepair/design.md` (naming Sacred Scrap × repair coexistence, Ninefold `RM_WM_LevelChanged` wiring, Mourning escape valve, Guiding Principles 1–5, and offline simulation), plus historical fiction inputs `old-designs:design/Jawa/worldbuilding/ship_deck_plan.md`, `old-designs:design/Jawa/wrecked_machines_resurrection.md`, and `src/RimMandrake/WreckedMachines/V2.md`.
- **Next:** run the formal Designer pass (Stages 0–5) via `role_launch.py run-now --role Designer --concept design/concepts/SacredRepair` when scheduled.

## History

- 2026-12-15, BENCH (`RIMMANDRAKE_DESIGN_UTINNI_HOLY_REPAIR_AFTER_GENERIC`): confirmed generic `WreckedMachines` 0.1.0
  locked (`design/concepts/WreckedMachines/version/VERSION.json`, locked 2026-11-27 at `063eb68488`) and passed
  (2026-12-13). Authored `design/concepts/SacredRepair/design.md` grounding the RimUtinni specialization against shipped
  `WreckedMachines` (`CompWreckedMachine`, `RM_WM_LevelChanged`, `WreckedMachineGrade`, `RM_Lift`, `deconstructible=true`)
  and `RimUtinni/Rites` (`GameComponent_Ninefold`, `Patch_BuildingDeconstructed`, `Patch_BuildingRepaired`), reconciling
  `packageId` to `mandrake.rut.sacredrepair` per `naming_lint.py` and `design/NAMING_SCHEME_PLAN.md`, and specifying how
  Sacred Scrap and both repair paths (in-place `CompWreckedMachine` and vanilla `replaceTags` /
  `PlaceWorker_BuildOverLowerGrade`) coexist without setting `deconstructible=false`. Seeded at Intake and initialized
  `stage.json` via `designer_stage.py init`.

### 2026-12-15 7:09 PM PST, stage change: ideas waiting (Intake) to Designer (Stage 1) (by BENCH)

- Why: admitted after generic WreckedMachines 0.1.0 locked (2026-11-27, 063eb68488) and passed (2026-12-13); item RIMMANDRAKE_DESIGN_UTINNI_HOLY_REPAIR_AFTER_GENERIC
- Checks passed: order, by, version, hold, intake_closed.
- Was, "Stage now": - **Stage now:** Intake, ideas waiting, since 2026-12-15 7:10 PM PST (admitted this sitting; see history).
- Was, "Waiting on": - **Waiting on:** the Designer's first-touch pass (Stage 1, stages 0–5 via `role_launch.py run-now --role Designer --concept design/concepts/SacredRepair`); nothing waits on the user.
- Record: `version/stage_record.json`.
