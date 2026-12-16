# RM_Sytheclaw__dessicated_n candidate

Generated one complete set with built-in `image_gen.imagegen`: new east master, south derived from east, north derived from east with south as a scale/style reference. Final files are `east.png`, `south.png`, and `north.png`, each 512×512 RGBA for adult drawSize 3. Native 1254×1254 outputs are retained as `*_raw.png`; prompts are in `PROMPTS.json`. Uniform premultiplied-alpha BOX scaling preserved each drawing's aspect. No copied or rotated facings.

The exact corpse slot is `Things/Pawn/Animal/Pyrelands/Sytheclaw/Dessicated_Sytheclaw`. Installed references were extracted from HEAD into `refs/` and inspected. No Sytheclaw canon entry exists in the library. The current race XML supplied the low plated body and serrated forelimb blades; the corpse references supplied exposed ribs, pale weathered plates, dried rust tissue, and the plated tail. All outputs remain dried skeletal remains. North hides the face; south presents the skull toward the viewer.

Validation: all three have the rule canvas, real alpha, clear corners, no canvas contact, limited mid-alpha, and distinct pixel hashes. Full-resolution and 32 px/cell previews were inspected (`validation/preview.png`). The reference sprite validator **rejects all three** for changed spans/aspects and, on front/rear, changed origins; north also has an area warning. All three retain native faint-alpha warnings (east 1.37%, south 0.56%, north 0.55%), contained within the visible silhouette. No validator acceptance is claimed.

The offline facing audit **flags** 53.1% major-axis spread: the side is 493 px long while the foreshortened front/rear are 299/305 px wide. Palette and other audit gates did not flag. Standard facing-scale lint **flags** the rear tail's bottom as a feet offset of +0.0762 canvas. A separate diagnostic using the visually observed rear hind-foot row 377 has no scale flags; it does not override the standard result or create a shared ground-row annotation. These measurements and all final SHA-256 values are in `CANDIDATE.json` and `validation/`. Independent art evaluation must decide the projections and remaining size concerns. No judge or in-game validation was run.

The initial prior-art search used a missing `Utils/artpipe_state.py` path; it was corrected to `Utils/artpipe/artpipe_state.py`, and the required names-only search succeeded before drawing (23 raw hits). No generator call failed. The retry setting was read as 3 at revision 1191; no counters were reset and no retry/ACCEPT was issued. One complete candidate set was the stopping point.

Outside outputs, retained at their exact generator paths and copied into this subject folder:

- `/home/mandrake/.codex/generated_images/01a27cce-1271-7e23-971a-cd25d25365ea/exec-73c4266b-3c63-4c7d-a961-86e5314957b2.png` — east.
- `/home/mandrake/.codex/generated_images/01a27cce-1271-7e23-971a-cd25d25365ea/exec-4155671e-2256-4c9c-bf84-845d15d87e55.png` — south.
- `/home/mandrake/.codex/generated_images/01a27cce-1271-7e23-971a-cd25d25365ea/exec-f975f409-3104-4b87-849b-6b21dd81a831.png` — north.

No installed textures, source, ledger shards, or shared batch state were changed; nothing was installed or published. Parent retains art-evaluation, landing, and installation ownership.

PROVE: after parent-approved installation, inspect a desiccated `RM_Sytheclaw` corpse using this exact texPath in east, south, and north.
EXPECT: one weathered plated skeleton, straight serrated forelimb blades, front skull toward camera in south, pelvis/tail and hidden face in north, stable apparent body scale at play zoom.
LIES: looking at this preview proves neither installed texPath resolution nor in-game rotation; a different corpse slot or bare-path fallback could display different art. This live check remains UNRUN.
