# Swimming Blarth: corrected r2 whole set

Add visible hanging pale translucent saliva strands to the r1 side and front mouths only: three on east, two on selected south, attached at the lips/lolling tongue and confined within r1 full-body extent. North is an exact-byte copy of r1 because the mouth is occluded.

`east.png`, `south.png`, `north.png`: **256×256 RGBA**, real alpha and transparent corners. All three differ from installed references. North matches r1 byte-for-byte. Every r1 sprite input hash remains unchanged. Built-in imagegen edited east and south separately, each from its own r1 image as the sole input. All prompts and raw outputs are retained. South attempt 1 had four strands; attempt 2 with two is selected. Retry setting read before rendering: **3**, revision 1191.

Canvas/alpha/extent/hash assertions pass; transparency and boundary checks have no findings. Both reference validators against r1 exit 0, each warning about faint alpha within the silhouette (east 0.98%, south 1.11%). Full numeric facing-set audit exits 0: size spread 12.2%, opaque bottom drift 0.4%. Scale lint is `ok`, no flags. Camera/model judgment was skipped with `--no-llm`.

Symmetry flags remain and are disclosed: north 0.7569 (identical r1 baseline), south 0.7825 (r1 0.7864), below 0.80. The asymmetric curled tails affect the whole-silhouette proxy. Author inspected the checkerboard comparison and enlarged mouth crops in `inspection.png`: east retains side profile, south the front face, north the occluded rear mouth. Numeric symmetry does not establish orientation; parent judges.

Raw edits are 1254×1254. Uniform BOX fitting keeps visible height and bottom row **198** unchanged and stays entirely inside the r1 extent. Visible widths: east **248→246**, south **224→220**. The generated edit resamples skin/details, so east/south do not preserve all unrelated pixels exactly. `CONFORM.json` and `validation.json` record the actual geometry and changes. No anatomy was manually drawn or replaced.

No Claude, independent judge, installation, publishing, source-code, Textures, or shared-state writes. This run wrote only r2 plus the recorded built-in generator originals. Two r1 provenance metadata files changed concurrently through another process (`east_door_receipt.json`, `east_provenance.json`); this run made no r1 writes. Parent owns acceptance and publishing.

Candidate file SHA-256:

- `east.png`: `4a4c1a0c904ad3754687c35ca4c67f89036e83cebf69ec27339107f9c0b5ab01`
- `south.png`: `f8ca533a609e1aad4e7b611c09a11eaa64c53f4373cbf45185f006fb74d48782`
- `north.png`: `363f3529d90df692b27fe275f9d0e6ed70fa4847abf671d1f273b445f8470e97`

Outside original imagegen outputs (exact-byte raw copies and hashes in `OUTSIDE_OUTPUTS.json`; all originals retained):

- `/home/mandrake/.codex/generated_images/01a27d01-192a-70f2-9949-1f6312cbae57/exec-163ab162-7f5b-4527-a956-5bf4fa0efada.png` → `east_raw.png` (selected).
- `/home/mandrake/.codex/generated_images/01a27d01-192a-70f2-9949-1f6312cbae57/exec-fee63047-6baa-4634-bae9-dd95f1f09558.png` → `south_attempt1_raw.png` (discarded attempt).
- `/home/mandrake/.codex/generated_images/01a27d01-192a-70f2-9949-1f6312cbae57/exec-a06f5093-0d06-4928-8c7d-1f74ba271f7e.png` → `south_raw.png` (selected).

PROVE: open the current hashed finals and `inspection.png`; rerun the exact commands in `validation_commands.json`.
EXPECT: three visible fine pale hanging saliva threads on east, two on south, rear mouth occluded on unchanged north; one adult swimming body each, matching r1 size/camera/palette and fixed visible bottom row.
LIES: raw black-looking previews cannot establish alpha; numeric size/symmetry cannot establish drool or camera. The checkerboard and visual mouth inspection address these limits; parent independent review remains pending.
