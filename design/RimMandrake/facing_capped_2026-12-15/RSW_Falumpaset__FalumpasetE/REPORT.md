# RSW_Falumpaset__FalumpasetE candidate set

Generated one whole-set candidate using built-in image_gen: new east master, then separately drawn south and north derived from that master (north also received south for scale). Three calls, no retries. Final `east.png`, `south.png`, `north.png` are 512×512 RGBA for adult drawSize 4.0; all three 1254×1254 raw renders are retained. Exact prompts are in `prompts.json`, transforms in `conform.json`, full SHA256 values and validation in `CANDIDATE.json`.

Read the source row, race XML, current canon description and both CGI images, installed E facings and a sibling east, art judge brief, owner decision item, both sprite skills and system imagegen skill. Ran the requested prior-art find. Control hook returned no stop before each generation and validation unit. Read retry setting: 3; no round counter or ACCEPT state changed.

Validation: ground-camera `facing_scale_lint.truth` returns `ok`, no flags. S/E and N/E height ratios 1.005; N/S width 0.996. Visible alpha>16 boxes: east 480×370, south 222×370, north 221×370; all seated to exclusive ground row 450. All canvases, real-alpha, clear corners, unclipped margins, pixel-hash uniqueness, palette and duplicate/symmetry checks measured. `art_checks` transparency_real, facing_symmetry and duplicate_facings return no findings. Inspected full size and 32 px/cell checkerboard preview (`inspection.png`); this preview is assembled only after individual renders, never a drawing source.

Checks that did not pass: old-reference sprite validator passes east with a faint-edge warning; it rejects south/north for dimensions/origin differing from installed art (south width -14%, height -12%; north height -18%, changed aspect). The old north touches the top edge and exposes head/neck; this candidate hides the head and matches east standing height. The major-axis facing audit flags 26.6% spread because east's body-length axis is 478px while front/rear standing-height axes are 370px; the ground-camera scale check passes. These flags remain recorded, not waived. Soft alpha fringe is confined to the silhouette (east 0.10%, north 0.06%, south 0.05%); no alpha dust extends the visible box.

Visual concern for parent judging: the short north tail ends near the upper hock but a little below the belly underside; the strict source wording that the tuft be above the belly line is not cleanly met. Lower-leg darkening is gradual/subtle, consistent with realistic canon rather than chocolate stockings. No independent art_eval or aesthetic acceptance is claimed.

No generation tool failed. Two initial check discovery commands used an unsupported audit --help and an incorrect lint path; the correct audit (--no-llm) and lint truth API then ran and their actual outputs are saved. No Claude, helper, judge, publish, install, Textures edits, ledger edits, source edits, or shared batch state writes were performed. Parent owns independent judging and any landing/install.

Outside output files (built-in generator originals, retained; copied into this subject folder):

- east: `/home/mandrake/.codex/generated_images/01a27cd9-3fef-73a3-ae57-20ac784fce1f/exec-c34871c2-5fc0-46c3-949d-2afc4bc61492.png`
- south: `/home/mandrake/.codex/generated_images/01a27cd9-3fef-73a3-ae57-20ac784fce1f/exec-7873d95b-8f82-4ab8-b378-1fd568c59035.png`
- north: `/home/mandrake/.codex/generated_images/01a27cd9-3fef-73a3-ae57-20ac784fce1f/exec-b794551f-8992-4473-a69f-7b897133e1c4.png`

No other outside output artifact files were created.
