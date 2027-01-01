# WreckedMachines

_Authored mod. `packageId: mandrake.rm.wreckedmachines`, namespace `RimMandrake.WreckedMachines`, prefix `RM_WM_`._

Ancient machines are found wrecked, carried home, studied and repaired where they stand, in two steps: Wrecked to
Kludged, Kludged to Refurbished. No repaired machine works as well as the Original, which is the donor mod's own machine.

The Design Version, its bars and its tests are in `design/concepts/WreckedMachines/` (`version/VERSION.json`,
`version/test_table.md`, `journal.md`).

## What lives where

| Path | What it is |
|---|---|
| `About/About.xml` | Mod metadata. Depends on Vanilla Furniture Expanded - Factory. |
| `DESIGN.md` | The build's contract: names, files and behaviours that the code, the defs and the tests agree on. Read it first. |
| `MACHINES.md` | The picture lane: which machines get pictures and how each picture is made. |
| `Defs/`, `Patches/` | The onboarding table (`Defs/MachineLines`), the level defs, the projects, the jobs. |
| `Textures/` | The Wrecked and Kludged pictures, in the layout the game loads. |
| `Source/*.cs` | The C# (`python3 src/RimMandrake/Utils/winbuild.py WreckedMachines`). |
| `Source/onboard.py` | Stamps a machine's level defs and projects from its row and the donor, and lands a line. |
| `Source/grab_source_art.py`, `briefs.py`, `facing.py`, `fit_sprite.py`, `check_sprite.py`, `judge_packet.py` | The picture tools (`MACHINES.md`). |
| `Source/onboarding_staged/` | Rows and stamped defs of machines whose pictures have not passed the art judge yet. The game never loads it. |
| `art_source/` | The picture workshop of the smelter. Later machines are made in a work folder outside the repo (`--root`). |
| `selftest_*.py`, `validation.py` | The offline tests and the live scenes (`version/test_table.md` lists them). |

`Source/`, `art_source/` and `*.md` are not deployed: the game receives `About/`, `Assemblies/`, `Defs/`, `Patches/` and
`Textures/`. Deploy with `python3 src/RimMandrake/Utils/deploy_custom_mods.py --mod WreckedMachines` (a plan; `--apply`
writes).

## 0.2.1 (fixes of review 001, 2026-12-20)
- **Study** is a job like bench research: the work stays on the machine, and the researcher breaks off to eat and sleep.
- **Words on the machine** (`Source/RM_Grades.cs`): its speed against the original, the ground its repair needs and the research for that ground, and why an
  ordered repair waits (also an alert). The same speed stands in its description, read from the ratio in Mod Settings.
- **An uninstall or a move** ordered during a repair stops the repair at once; the materials come back.
- **A line switched off** leaves standing machines at their grade's speed and takes the study words away.
- **The smelter's fire** is drawn after the night's darkness, lights the floor round it while the machine works, and in the Kludged one burns behind the whole
  grate (`tools/kludged_fire.py` of the run; the kept cold picture is untouched).
- **The distillation module** (only beside FlowWorks) is machine line 21: found, studied, repaired, with pictures of its own. It was on the build menu before.
- **Dungeon symbols** of the emanator and the distillation module always face north: they have one picture.

## 0.2.0 (RimWorld 1.7)

- **Runs on 1.7** (About.xml supports 1.6 and 1.7; built against the 1.7 PipeSystem and VFE Factory assemblies).
- **Lights tell the story.** The permanent pictures are cold. A machine with power shows its light, and the light tells its
  level: Kludged gutters (each opening on its own, with drop-outs and flares), Refurbished holds steady and now and then
  surges, the Original is steady. A wreck, a machine without power and a broken-down machine are dark. The smelter's light is
  its fire (low while it waits, full while it works, and while it works smoke leaves it: in fits from a Kludged smelter,
  evenly from the others); the vanometric power cell and the psychic emanator have lamps.
  `Source/RM_Lights.cs`, `Source/Kernel/RM_WreckedMachinesLights.cs`, `Patches/WreckedMachines_Lights.xml`. Mod Setting
  "Lights tell the story".
- **A relic brings no raids.** A Wrecked, Kludged or Refurbished machine (standing or minified) adds nothing to colony wealth;
  it keeps its market value for trade. A minified relic in a caravan is left out of the caravan's wealth too.
  `Patch_RelicWealth`, `Patch_RelicCaravanWealth`. Mod Setting "A relic brings no raids".
- **Where machines come from** (the owner, 2026-12-20). The smelter starts aboard The Utinni: the start save stages
  `RM_WM_AutomatedSmelter_Wrecked` on factory floor, this mod places nothing by the landing. Later machines come from the Utinni's
  dungeon maps. The Mod Setting "Now and then a wreck lies on a new map" is therefore off as shipped; ancient ruins still hold wrecks.
  A dungeon layout (KCSG) places one by its symbol, `RM_WM_Symbol_<machine>_Wrecked` with an optional facing (`Defs/DungeonSymbols/`).
- **The art** is the redraw of 2026-12-13/14 plus the Smelter's 16 kept pictures; the Refurbished drill platform was redrawn in 0.2.0 (it was the
  Original's picture with a new head); the owner's pick sheet is in the run's
  `outbox/pick_sheet/`.
