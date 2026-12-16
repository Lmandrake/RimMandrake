# Dragonsnake C whole-set candidate

Generated one new east master and individually derived south and north with built-in `image_gen.imagegen`: three successful calls, no regeneration retries. Raw files are 1254 × 1254 RGBA; final `east.png`, `south.png`, and `north.png` are 512 × 512 for adult drawSize 4.0. This is the living land C slot; XML assigns swimming to the separate `_Swim` slot.

Used and inspected the installed C facings extracted from HEAD plus the canon concept sheet. Retained dark olive/slate scales, glowing yellow-green spots and throat sac, pale belly, short dorsal spines, four short legs and long tapering tail. South shows eyes and jaw toward the viewer; north hides the face. All facings are drawings from the east master, never image rotations or copies.

Conformed all drawings using one uniform scale and BOX resampling, aligned feet to row 349, and removed subvisible alpha 1–31. Original raw output is preserved. `ground_rows.json` records north’s manually inspected foot row separately from its forward-projecting tail. `inspection.png` was inspected at large size and 128 px full-canvas play size; it is only an inspection artifact.

Validation: each final has RGBA, clear corners, zero faint-alpha pixels, and no `art_checks.transparency_real` or `boundaries_respected` findings. All three pixel hashes differ. `facing_scale_lint.truth` with the local SHA-bound foot-row annotation returns `ok`, with S/E body-height 1.367, N/E 1.289, N/S 0.943 and no feet offsets. The unannotated result remains recorded.

Unresolved checks: `facing_set_audit.py --no-llm` exits 1 for 40.5% major-axis spread, 12.5% silhouette-bottom drift, and mean-RGB distances 44 (north/south) and 52 (south/east). Foreshortening and the foreground tail affect the first two; south is visibly lighter, so palette/coherence needs the independent judge. The installed-reference sprite validator exits 1 on all facings for geometry changes (east height/aspect; south width/height/aspect/origin; north width/height/aspect/origin). These are retained as failures, not claimed passes. Logs and measurements are in `validation/`; every candidate SHA is in `CANDIDATE.json`.

No generator call failed. The initial prior-art lookup used an incorrect Utils path; rerunning the actual `Utils/artpipe/artpipe_state.py find --names-only --no-resolve --no-legacy RSW_Dragonsnake` succeeded before drawing (27 prior raw hits). The retry setting was read as 3 at revision 1191; no counters were changed. No judge, install, publish, model worker, source change, Textures write or shared-state write was performed. Acceptance remains pending with the parent.

Outside output files (automatic built-in generator destination; each copied into `raw/`):

- `/home/mandrake/.codex/generated_images/01a27ce3-fb23-7173-ba1d-3e34b311e846/exec-2bcba7e6-475a-43f6-bf9b-4d005616c670.png`
- `/home/mandrake/.codex/generated_images/01a27ce3-fb23-7173-ba1d-3e34b311e846/exec-c183408d-86a1-4fdb-b128-0038beff8f7f.png`
- `/home/mandrake/.codex/generated_images/01a27ce3-fb23-7173-ba1d-3e34b311e846/exec-acbc3ff4-2153-46d7-9468-43ae20a45f8b.png`
