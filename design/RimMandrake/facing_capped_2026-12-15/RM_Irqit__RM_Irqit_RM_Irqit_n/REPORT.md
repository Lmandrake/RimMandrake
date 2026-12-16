# RM_Irqit desiccated corpse candidate

Generated one complete whole-set candidate using built-in `image_gen.imagegen`: new east master, then separate south and north drawings each referencing `east_raw.png`. Finals: `east.png`, `south.png`, `north.png`, all 256×256 RGBA for XML drawSize 0.5. Full-resolution raw renders are 1254×1254 each. Exact prompts, derivation, candidate SHA-256 hashes and measurements are in `CANDIDATE.json` and `prompts.json`.

The exact slot is `Things/Pawn/Animal/Rat/RM_Irqit/RM_Irqit` (`dessicatedBodyGraphicData`), not the living slot. Installed corpse and living references were extracted from HEAD into `refs/` and inspected before drawing. No subject-specific canon folder was found. Stale prompt instructions requesting glossy wet skin were discarded for this corpse slot. Prior art was searched with `artpipe/artpipe_state.py find --names-only --no-resolve --no-legacy RM_Irqit`.

Validation: independent structural checks pass on all three files (rule canvas, alpha, clear corners, no clipping, fringe under 2%, mid-alpha under 10%). `facing_scale_lint.truth(..., 'elevation', 'lowslung')` returns `ok`: equal 105px height, shared bottom row 178, N:S width 0.924. Conforming only trims, uniformly scales with premultiplied-alpha area averaging, and places; no rotation, stretch, copy-facing or recolouring.

Unresolved flags: `facing_set_audit.py --no-llm` exits 1 for major-axis spread 74.8% and south/east mean-RGB distance 41 (threshold 40). The first compares long profile length to foreshortened front/rear widths; the second reflects a lighter front. Neither is waived. Installed-reference sprite validation rejects all three for geometry changes (east +7% height/aspect; front/rear narrower and repositioned); soft-fringe warnings also remain. Logs are saved. Thus this is a generated candidate with useful validation, not a clean validation pass or an art acceptance.

Self-inspected all raw images and `validation_preview.png`, including 128px/cell and 32px/cell copies. East is profile, south exposes the hollow sockets, north hides face and eyes. All remain dried corpses. Front/rear fins lean to one side and overlap; camera and fin consistency still need the parent's independent art_eval. No judge, install, publication, round-counter reset, ACCEPT mark or shared-state/source/Textures changes performed. The live setting `testing.art_eval.regen_rounds_before_escalate` was read as 3; no retries applied.

Tool diagnostics: initial artpipe search and facing-scale help calls used obsolete guessed paths and returned missing-file errors. Located the current tools under `Utils/artpipe/artpipe_state.py` and `Utils/art/facing_scale_lint.py`; reran the relevant work successfully. A shell glob lookup for optional design files also returned no matches. All three image-generation calls succeeded.

Every outside output file (originals retained, copied into this subject folder):
- `/home/mandrake/.codex/generated_images/01a27cc7-644a-7ed1-a439-02a60caea6c9/exec-0da8bbd9-4565-40b1-ad96-73b90f53e4cd.png`
- `/home/mandrake/.codex/generated_images/01a27cc7-644a-7ed1-a439-02a60caea6c9/exec-34336651-e3ab-4484-863e-e934b9f15a26.png`
- `/home/mandrake/.codex/generated_images/01a27cc7-644a-7ed1-a439-02a60caea6c9/exec-e7a3eca9-3657-49a9-8c47-43377ab56241.png`

Only the parent writes RESULT.md and decides independent judging, landing and install.
