# Dragonsnake A candidate set

Generated one whole set with built-in image_gen: a new east master, then individually drawn south and north using that master. Finals: `east.png`, `south.png`, `north.png`; each is 512×512 RGBA for adult drawSize 4 (128 px/cell). Raw generations and exact prompts are retained. `CANDIDATE.json` records every final SHA, transformations and validation; `OUTSIDE_OUTPUTS.json` lists the generator artifacts.

Exact XML slot is the living `Dragonsnake_A` body, despite the source row's stale “swimmer” module. The separate `_Swim` and desiccated slots were not touched. Variant A's slate-olive scales, muted moss, small spots, brown spines, pale belly and leaf paddle guided all views. References extracted from HEAD are only in `refs/` and were inspected before drawing.

Validation: alpha/boundary checks found no issues; facing pixel hashes are distinct. `facing_scale_lint.truth(..., elevation, quadruped)` returned `ok`, no flags or ground-row drift. S:E and N:E height ratios are 1.113 and 1.124; N:S width ratio is 0.837. Maker inspected the conformed set at full canvas and 32 px/cell.

Outstanding flags: the broad facing-set audit exits 1 for 46.7% major-axis spread (480 / 362 / 302 px); its camera judge was skipped. East's reference comparison passes with a small faint-edge warning. South and north comparisons fail old dimensions/origin/aspect, recorded in `sprite_comparison.json`. Those comparisons pin the earlier inconsistent art, but their failures are preserved for the parent to assess. North's rear camera and actual cross-view apparent size still need independent art_eval. No accepted verdict is claimed.

All three imagegen calls succeeded. Initial prior-art lookup used a stale utility path and failed; the corrected `Utils/artpipe/artpipe_state.py find --names-only --no-resolve --no-legacy RSW_Dragonsnake` succeeded (27 raw matches). Retry setting read as 3; no counters changed, no retries beyond this set. No judge, installation, publish, Textures/source/shared-state changes, or RESULT.md were performed.

Outside generator files (originals retained; copied into this folder as raw PNGs):

- `/home/mandrake/.codex/generated_images/01a27cd1-67c6-7310-ac1f-a4ef812a3a0e/exec-f003eb48-78d5-401e-9f6e-a4d823d706d6.png`
- `/home/mandrake/.codex/generated_images/01a27cd1-67c6-7310-ac1f-a4ef812a3a0e/exec-520459f6-b5b4-4fbe-af76-01c512f10cb4.png`
- `/home/mandrake/.codex/generated_images/01a27cd1-67c6-7310-ac1f-a4ef812a3a0e/exec-37df7a00-2b3d-479e-b48e-fb247a1fb131.png`
