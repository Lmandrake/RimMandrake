Generated one complete candidate set for `RM_CrimsonOpee`, exact source slot `Things/Pawn/Animal/SeaBeasts/CrimsonOpee/CrimsonOpee`. Three individual built-in image_gen calls: east master from installed/canon references, then south and north separately derived from that master. Raw files and exact prompts are in `raw/`; extracted references are in `refs/`. Final canvases are 1024×1024 for adult drawSize 9 (113.78 px/cell, skill ceiling). Uniform premultiplied BOX downsampling and transparent seating only; no rotation or anisotropic stretching.

Source resolution: the task's Irqit corpse sentence conflicts with the named subject, source target path, owner notes and XML. Followed the exact source slot: living Crimson Opee swimmer. Rust-red barnacles, open tongue, two long purple-tipped lures, pectoral fins and broad tail fan are coherent in this candidate. The new lure count follows related canon rather than the old multi-lure sprite.

Validation: `art_checks` reports no alpha, boundary, duplicate, height or symmetry findings. Elevation facing-scale lint is `ok` with no flags: S/E height 1.073, N/E 1.077, N:S width 0.874. Corners transparent, facings distinct. Artist inspected raw images and the checkerboard preview at 32 px/cell; no independent acceptance verdict is claimed.

Outstanding findings: offline facing-set audit FLAGs major-axis spread 29.3% (east899 / south768 / north671 opaque px), while anchor drift is 0.1%; parent must assess true foreshortening and physical scale. All three installed-reference sprite comparisons REJECT changed size/aspect/origin, with faint in-silhouette alpha warnings; detailed logs are in `validation/`. No distortion was applied to force the old geometry. Rear camera, canon/style and swimming readability remain for the parent's independent review. No judge or game was launched, no art installed, no counters reset, no ACCEPT marked.

The first prior-output lookup used an absent tool path and failed; corrected to `src/RimMandrake/Utils/artpipe/artpipe_state.py` and completed the required names-only search. Read retry setting 3 at revision1191; used no retries and changed no round state. All three generator calls completed; there is no missing facing.

Final SHA-256:
- `east.png`: `1c73a41293540066ba4d1521eef5502d6c42901eccf3555d840ceabcba052cd9`
- `south.png`: `1f88de61458babf17c28743d660275280d414a13a32aa5bd131794b4afa389f1`
- `north.png`: `9a27fa1a970ba423a4ffc1ac8166ff5e6d0d3e3e8fea9810466c1db01e929e5b`

Outside output files (originals retained; local raw copies verified):
- `/home/mandrake/.codex/generated_images/01a27cc7-70e0-77e3-9530-d5ae306c1092/exec-cfd1c3da-fce3-4a2e-90ac-5ab5f1b11567.png`
- `/home/mandrake/.codex/generated_images/01a27cc7-70e0-77e3-9530-d5ae306c1092/exec-3b8bde1b-ad6d-4733-9678-61545a1828e2.png`
- `/home/mandrake/.codex/generated_images/01a27cc7-70e0-77e3-9530-d5ae306c1092/exec-bad19175-2ae1-40fc-9f7e-0199138208b5.png`

Only this subject output folder was intentionally written in the workspace. `OUTSIDE_OUTPUTS.json` and `CANDIDATE.json` record exact paths and checks. Parent owns `RESULT.md`, judging, landing and install.

PROVE (parent, after any authorized install): spawn `RM_CrimsonOpee` in deep water, turn east/south/north, view close and at32 px/cell.
EXPECT: one rust-red swimming animal; east profile, front eyes/tongue, rear fan with hidden face; no size jump on turning.
LIES: a sheet does not prove the game's selected texture or load order, and symmetric rear pixels do not alone prove a ground camera. In-game check UNRUN here.
