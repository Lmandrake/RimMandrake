# RIMMANDRAKE_REDRAW_WRECKEDMACHINES_LEVELS_SMELTER_IS_PROTOTYPE

The user walked WreckedMachines 0.1.0 on 2026-12-13 (walk map save `WRECKEDMACHINES_0.1.0_WALK_REBUILT_20261213_111405`,
stations 1 to 4: each machine row shows Wrecked, Kludged, Refurbished, then the factory mod's or the base game's own
machine). The checks at the stations passed. The pictures did not. The user's words are on this item's ledger event.

## What the user asked for

1. **Refurbished** is never the original machine's art used again: that looks cartoonish. Draw each Refurbished
   machine new: a competent repair made with the wrong technology, and beautiful.
2. **Kludged** today looks like a Refurbished machine. Draw each Kludged machine to look obviously wrong: a machine
   that barely works, with problems that remain in view.
3. **The original machine** (the fourth column) is redrawn and improved, as the Smelter's was.
4. **The Smelter is the prototype to follow** for every machine. Its sources are in
   `src/RimMandrake/WreckedMachines/art_source/AutomatedSmelter/` and
   `src/RimMandrake/WreckedMachines/art_source/NextArt_2026-11-30/` (`smelter_pristine`, `smelter_grades`,
   `smelter_lights`); its installed pictures are in
   `src/RimMandrake/WreckedMachines/Textures/WreckedMachines/Factories/AutomatedSmelter/`; its patch is
   `src/RimMandrake/WreckedMachines/Patches/WreckedMachines_PristineSmelterArt.xml`.
5. **Rotations.** When a machine has pictures for more than one facing, stage a grid like stations 1 to 4 that shows
   each facing of each level, for the user's look. A machine with one facing today owes no grid yet.

## Rules that bind this work

- Only Codex makes graphics (the user's reservation of 2026-12-07). Install pictures only with `art install`. Check for
  existing regenerated art before a slot is queued (`design/RimMandrake/standing_rulings.md` §Check for existing
  regenerated art).
- A second judge reads each picture against the Smelter prototype before the user sees a sheet
  (`art_judge_brief.md`). The user judges from one clean pick sheet, each option large and labelled, shown at true
  scale beside a vanilla human.
- This is art only: no bar of 0.1.0 changes and no check changes.

## Done when

Every machine on walk stations 1 to 4 has new Wrecked-to-original pictures that a fresh judge reads as: Wrecked is a
broken machine; Kludged barely works and looks wrong; Refurbished is a competent wrong-technology repair and is not the
original's picture; the original is improved after the Smelter. The walk map is rebuilt with them, and the rotation
grid stands where facings exist.
