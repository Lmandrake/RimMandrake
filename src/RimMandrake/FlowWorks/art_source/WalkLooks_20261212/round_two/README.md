# FlowWorks walk looks, round two

Scope: four offline picture rows requested by the 7:40 AM PST card of 12 December 2026. Nothing is installed. The owner judges these pictures and chooses again. The collar follows the prior yes; its review asks about alignment rather than reopening the collar choice. Other rows from the earlier sheet are not reopened.

## Plan and evidence

1. Read the whole captured card and the unabridged water and monitor replies.
2. Draw the water and pit joins from their physical geometry. Redraw the monitor housings while retaining one screen animation.
3. Run the small geometry and screen-reuse checks, including dry/unchanged cases. These checks do not decide appearance.
4. Show every revised set at true cell scale beside the vanilla colonist. Give the pictures to an independent image judge.
5. Rebuild the four scene rows and land the source, pictures, and judge record. Leave installation for the owner's next pick.

## Read the pictures

`pictures/` holds the rendered review evidence, including all three fountains in six states, the four monitor styles, shared screen states, pit joins and accepted collars. `picture_hashes.json` binds the evidence to the reviewed bytes. `scale_facts.json` gives canvas scale and its source. Fountain padding is part of the scene, never fitted back into the original dry-art quad.

The fountain stills are 768 px/cell; the dry art maps to 1 x 1.5 cells. The monitor housing uses the existing one-cell draw quad. Scale boards show 128 and 32 px/cell. Pit scenes retain the capture's 196 px/cell spacing; the crossing is 49 pixels below the collar ground entry, 98 pixels below the surface arm. A vanilla colonist is composed by the existing `scale_panel.human_sprite` builder from Core body, shirt, head and hair textures.

## Rebuild

From the repo root, choose an output folder and run:

```sh
python3 src/RimMandrake/FlowWorks/art_source/WalkLooks_20261212/fountain_options.py Transient/flowworks_round_two/fountain --round-two
python3 src/RimMandrake/FlowWorks/art_source/WalkLooks_20261212/sheet.py Transient/flowworks_round_two --round-two
```

The existing commissioned scene-sheet renderer makes `flowworks_walk_looks_PICK.html`. This is an offline scene proposal sheet, not an installable-texture ledger sheet. No canonical art-sheet stamp or server is claimed. The standard art_sheet references are read-only and cannot express these scene choices without treating a scene as an installed texture.

## Sources and generation

Water and pit positioning extend the existing code-native renderers. The accepted collar source is preserved unchanged as `pipe_descent_kept.png`; rebuilding these rows does not depend on the old untracked renders folder. The existing tracked dry fountain art and the owner's station 92 capture supply the retained stone and ground.

`monitor_bodies.png` is a new transparent family plate generated with the built-in image-generation tool. Its four body silhouettes are independently drawn; it is not four recolorings. `monitor_generation_prompt.md` holds the prompt. Three identical screen textures are mounted on every body by `monitor_options.py`. Normal, undersupply, oversupply, and warning are offline sketches of the planned shared animation, not implemented game behavior.

## Checks

```sh
python3 src/RimMandrake/FlowWorks/art_source/WalkLooks_20261212/selftest_walk_fountain_round_two.py
python3 src/RimMandrake/FlowWorks/art_source/WalkLooks_20261212/selftest_round_two.py
python3 src/RimMandrake/FlowWorks/art_source/WalkLooks_20261212/selftest_monitor_round_two.py
```

The new geometry APIs were absent on the red-first run. Water checks cover measured notch edges, the upper pool, landing surfaces, spout-basin margin, a wind miss reaching ground, supply head, fixed scale, and dry supply. Pit checks inspect rendered pipe placement and rock occlusion while preserving the outside surface runs. Monitor checks verify the same animation mapped into every glass aperture and verify that animation moves no machine pixels.

Acceptance is the pictures, judged by the owner. No acceptance test was requested. Runtime rendering, liquid simulation, installation, and game animation are outside this picture task.

The first monitor image look returned REDO. The retained first plate and first checksum manifest bind that earlier report. The revised plate dims the static status lenses and increases scrapper frame contrast; the shared animation fills measured apertures and uses larger status symbols. `judge_monitor.md` is the repair verdict.

For a portable single-file copy add `--standalone <absolute-output.html>` to the sheet command. The export embeds every picture and GIF and opens full-resolution pictures in a local dialog. No image depends on the scratch clone after export.

The tiered bowl has three carved channels separated by two raised stone sections. `pictures/fountain_R2_rim_geometry.png` shows the same rim dry and running at the same crop and scale. The water follows the carved channels.

The final independent verdicts are `judge_monitor.md`, `judge_pit.md`, and `judge_water.md`; the whole delivered sheet is checked by `judge_sheet.md`. The source keeps the first monitor plate as history; only `pictures/` is the current offered set. No rejected drawing is an option on the sheet.

Verification also found that the earlier tar-footprint selftest used a fully transparent art fixture and old board coordinates/orientation. The test now uses visible neutral art and measures the actual footprint marks independently of layout. No tar art or runtime code changed. The final scoped checks are 14 fountain, 4 pit, 2 monitor, and 4 earlier walk-look checks (24 total).

Fresh code reads completed for the landed units. The readers added checks for warning-screen blinking, uninterrupted pit crossing, complete splash bounds, and the presence of every tar proposal row. The readers changed tests; the reviewed picture bytes did not change.
