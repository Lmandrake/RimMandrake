# Bursa swimming candidate

Generated one complete candidate set with built-in `image_gen.imagegen`: new east master, then individual south and north drawings derived from east. Final files are `east.png`, `south.png`, `north.png` (512×512, adult drawSize 3). Full native 1254×1254 outputs are retained as `*.raw.png`. Exact prompts, references, generator paths and SHA-256 hashes are recorded in `CANDIDATE.json` and `OUTSIDE_OUTPUTS.json`.

Artist inspection: tawny spotted coat, pale facial markings, short tusks, brown crest and low swimming pose remain consistent. South faces the viewer; north hides eyes and snout and shows rump, tail and trailing hind paws. Inspected `inspection.png` with canon and at 32 px/cell. This is an internal contact sheet, never a generation source.

Validation: independent alpha/canvas/corner/margin checks pass; all final hashes differ. Facing-scale `truth()` returns `ok` for quadruped and lowslung elevation requests. N:E height is 1.126; S:E is 1.005; N:S width is 0.826. Bottom-anchor drift is 0.2%.

Unresolved findings: general set audit returns exit 1 for 72.7% major-axis spread. Installed-reference sprite checks also return exit 1 for geometry changes: east height/aspect, and front/rear size/origin (south also aspect). Logs retain every rejection and faint-edge warning. None is reclassified as PASS. North is narrower than south and still shows the receding spine; parent should assess bulk and camera. No art_eval judge, ACCEPT, install, publishing, counter reset, shared-state write or source-code change was performed.

Tool issues: initial lookup paths for artpipe_state.py and facing_scale_lint.py were wrong; located the correct tools and completed both checks. No generator call failed. Retry setting was read as 3; no extra redraw round was attempted.

Outside output files (generator originals retained):

- `/home/mandrake/.codex/generated_images/01a27cca-275f-7b51-9b2f-1905a7e82889/exec-ae2cfc5d-e7f6-4138-b48c-da9d7ad7de4e.png`
- `/home/mandrake/.codex/generated_images/01a27cca-275f-7b51-9b2f-1905a7e82889/exec-22dda168-ccb8-4ed3-b7a7-d6f097b676c9.png`
- `/home/mandrake/.codex/generated_images/01a27cca-275f-7b51-9b2f-1905a7e82889/exec-bdac9754-23f6-4925-b366-f970033a2261.png`

No other outside output file was written. Parent owns independent art_eval and all landing/install steps.
