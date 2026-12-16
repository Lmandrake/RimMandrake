# RM_Huldu_n candidate

Generated one whole-set candidate: `east.png`, `south.png`, `north.png`, each RGBA 256×256 for adult drawSize 0.8. Built-in imagegen made each facing individually at native 1254×1254. East is the new master; south and north derive from it. Raw drawings, prompts, references and reproducible conformity script are retained here.

Current XML describes luxurious fur, two gripping arms and a horizontal whale-like fluke. Kept the installed warm brown/cream palette, corrected to a suspended swimming pose with no rear legs, and preferred current XML over the stale hairless brief. No Star Wars canon entry found; read the older local stocked-pool entry and recorded its conflict. The first north was too elongated/dorsal with an oversized fluke; one targeted north correction is selected, and the first attempt is retained. All four generator calls completed. No judge was launched.

Validation: rule canvases and distinct pixel hashes confirmed; reference-independent alpha checks have no findings. Facing-size lint returned `ok`, with south/east height 1.073, north/east 1.088, north/south width 0.916 and no anchor offsets. Maker inspected the checkerboard and 32 px/cell preview.

Unresolved findings: `facing_set_audit.py --no-llm` returned FLAG for 122.6% major-axis spread; anchor drift is 0%. Front/rear are naturally shorter than the long profile, but that flag is retained for parent review. The installed-reference validator returned REJECT for changed span/aspect/origin on each view, and soft-fringe WARNs. These checks compare against the old upright art; none is reported as a pass. Full logs are in `validation/`. Rear camera and perceived size remain for independent art_eval; no ACCEPT or successful art verdict is claimed.

Read retry setting: `testing.art_eval.regen_rounds_before_escalate = 3`. Source round remains 3; no counters reset or ledger/shared state changed. No publishing, installation, Textures/source edits or RESULT.md writes. XML's existing colour multiplier will tint these textures; no live check performed.

Exact candidate SHA256:

- `east.png`: `aeaf1e8c4fa7cfba2a36783daba98fded087baee7b73fae39e4284dd8eb1df96`
- `south.png`: `d032a1a18f04d95fbe7e817617d5f0d96d2d400afe0522ff1c0674b4bdb58a18`
- `north.png`: `fea3f0b3967e5cddefc533ce72d3a1cfb48f76c1884df421896555442b8ef946`

All outside output files (generator originals, left in place):

- east: `/home/mandrake/.codex/generated_images/01a27cd5-7d84-7c22-8669-f4c4d16f26a2/exec-396eaea5-736a-4270-b6d2-991d2637c79d.png`
- south: `/home/mandrake/.codex/generated_images/01a27cd5-7d84-7c22-8669-f4c4d16f26a2/exec-99f316bf-9f34-4db5-b7c8-21461660bfd9.png`
- north_attempt1: `/home/mandrake/.codex/generated_images/01a27cd5-7d84-7c22-8669-f4c4d16f26a2/exec-7800e937-f55b-45cf-bff9-d3715191fff9.png`
- north: `/home/mandrake/.codex/generated_images/01a27cd5-7d84-7c22-8669-f4c4d16f26a2/exec-0c9ec625-dfef-4baa-a2fb-3ee4c8ed1a5d.png`

`OUTSIDE_OUTPUTS.json` maps originals, local raw copies, prompts and references. `CANDIDATE.json` records hashes and validation. Parent coordinates independent judging and all landing/install work.
