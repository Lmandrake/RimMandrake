# Gullipud swimming corrected candidate, whole set r2

Retained the settled new east master byte-for-byte from `/home/mandrake/rm/scratch/BENCH/cx-facing-capped-redraw-stubborn-1add332a-1797389460/design/RimMandrake/facing_capped_2026-12-15/RSW_Gullipud__Gullipud_Swimming_n/east.png`. Generated south and north separately with built-in `image_gen__imagegen`, each derived directly from `/home/mandrake/rm/scratch/BENCH/cx-facing-capped-redraw-stubborn-1add332a-1797389460/design/RimMandrake/facing_capped_2026-12-15/RSW_Gullipud__Gullipud_Swimming_n/east_raw.png`. Two new generation calls succeeded, no generation retry. Exact prompts are in `PROMPTS.json`; raw renders are preserved as `south_raw.png` and `north_raw.png`. East raw is also copied here. Every view differs from the installed art. This is one whole replacement candidate set, pending parent blind judging; no art acceptance is claimed.

Read the sprite, facing, built-in imagegen and canon skills, Gullipud entry, r1 candidate/report/source, XML and extracted canon/installed pictures. The canon entry's named image files are absent from its directory in this clone; the inspected copies are the existing r1 extracted references under `/home/mandrake/rm/scratch/BENCH/cx-facing-capped-redraw-stubborn-1add332a-1797389460/design/RimMandrake/facing_capped_2026-12-15/RSW_Gullipud__Gullipud_Swimming_n/refs`. Each extracted swimming reference matches its current installed source byte-for-byte. Source XML `/home/mandrake/rm/scratch/BENCH/cx-facing-capped-redraw-stubborn-1add332a-1797389460/src/RimStarWars/SWBestiary/Defs/ThingDefs_Races/RSW_Gullipud.xml` uses this swimming slot at drawSize 0.75 and 1.0; `common.canvas_for_cells(1.0)` gives **256×256**. All final PNGs are RGBA at that canvas. Control hook returned exit 0 with no stop before each work unit. Read `./pipe settings testing.art_eval.regen_rounds_before_escalate`: value **3**, revision **1191**. No shared round state changed.

South redraw has a fuller arched dome, face and pale throat toward the viewer, a single longitudinal midline stripe, bare stripe center, and lateral paired hooks. The old transverse shoulder band and solitary central spine are absent in my inspection. North shows rump folds and rear paddles, hides face and eyes, and has small hooks on the near haunches, with the larger hooks farther forward. Orange/peach skin, pale belly, folds and swimming legs follow east. No water, ground or cast shadow observed. Final checkerboard preview inspected at native 256 px and 32 px alongside canon.

South and north were fitted independently from their new raws by **uniform** premultiplied-alpha BOX resizing and integer translation. No anisotropic stretch, rotation, reflection, painted anatomy edit, alpha cleanup or recolor. Their target breadth is 208 px and lower visible anchor 170 px. The initial 206 px fit flagged 15.3% major-span spread; its images, conformation and checks remain in `initial_fit/`. A small uniform breadth adjustment resolves that metric flag; no extra art generation was used. North's full-canvas placement begins at y=-17, but only empty alpha is clipped (verified in `CANDIDATE.json`).

Final visible bounding-box extents at alpha >16 are **east 238×92, south 208×109, north 208×110 px**. These include legs and hooks, so they are not direct anatomical torso-height measurements. The new front dome is visibly fuller; physical volume and camera correctness still need the parent's art evaluation.

Actual offline results:

- `facing_set_audit.py --no-llm`: exit 0, metric PASS, **14.3%** major-axis spread and **0.4%** bottom-anchor drift. Alpha, corners, coverage, palette and unique facing hashes passed its gates. Viewpoint judge explicitly skipped.
- `facing_scale_lint.truth(..., 'elevation', 'quadruped')`: **ok**, no flags or feet offsets. Height/east ratios: south **1.163**, north **1.185**; north/south breadth **1.000**.
- Installed-reference `validate_sprite.py --drawsize 1.0`: **REJECT for every facing**, exit 1. East has two geometry rejections; south and north have five each. Changed span/aspect/origin differs from old art, including its water and dorsal north geometry. Rejections are preserved in `validate_*.txt`, not waived.
- All three have real alpha and clear corners. Faint-alpha warnings remain: east **0.94%**, south **1.02%**, north **0.96%** of canvas at alpha 1–31. Raw alpha was preserved through uniform conformation. These are warnings, not a claim of perfectly clean alpha.

**Unresolved:** old-reference validators reject; faint-alpha warnings remain. North still exposes a substantial dorsal surface and its small central rump/tail taper is subtle. Although the paired rear hooks are smaller and the view shows no face or eyes, the parent must decide whether this is a convincing raised-ground rear camera and whether volume/spine correspondence holds through the turn. No independent judge or in-game validation ran.

R1 baseline check: all 30 recorded existing files unchanged. No installs, publication, Textures/source-code edits, shared-state mutations, new workers, or `RESULT.md` by this worker. All intentional workspace outputs are here. Tool-managed generator originals are the exceptions listed below and in `OUTSIDE_OUTPUTS.json`; their raw copies hash identically.

New generation paths:

- south: `/home/mandrake/.codex/generated_images/01a27cf2-5788-7211-aee2-9dad0a96d245/exec-24d30b2d-5b63-42b6-9be1-4e661e939b36.png`
- north: `/home/mandrake/.codex/generated_images/01a27cf2-5788-7211-aee2-9dad0a96d245/exec-7df05cb4-6411-408e-8d7a-c49ea177fca9.png`

Inherited east generator path (not an r2 generation): `/home/mandrake/.codex/generated_images/01a27cdc-f39e-7262-ac4f-3dbdc463e963/exec-e12a4d2f-6508-4442-bfc8-e19c450ff6c8.png`.

Final SHA-256:

- east: `520657b13d4791d3ed1bbae979dc40ec515888685c8504852e58fd06ca3281d8`
- south: `6cbb472bc0e9881573dfa74650eeb45c1592af6b5dfd97660237197b69d7fdfb`
- north: `ae4df914547572e1e5a7599b4dc0e950576be658e3717c7d5bfa5fd7e7ef9ac9`

`CANDIDATE.json` records hashes, source references, exact derivation, conformation and actual checks. Parent owns blind judging and publication.
