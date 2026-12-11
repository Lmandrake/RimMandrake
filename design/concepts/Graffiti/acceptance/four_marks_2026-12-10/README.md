# Four marks: offline acceptance evidence

Item: RIMMANDRAKE_REDRAW_GRAFFITI_FOUR_MARKS_LOST_AT_PLAY_ZOOM.

The four imagegen edits retain the dripping skull, two monster pastes and bowed guilty figure.
The independent Codex judge passed all four at 64 px high on wall grey.
The panels also show 32 px and full-size views beside the originals and unchanged siblings.
The current verdict is `infrastructure/state/delegated/2026-12-10/graffiti_four_marks.json`; its hashes match the installed PNGs in `install.json`.
`*.generation.json` retain prompts, original and candidate hashes, raw image paths and canvas dimensions.
The initial guilty figure failed the no-outline rule for an exterior keyline.
`initial_verdict.json`, `guilty_0.rejected.png` and `guilty_0.initial_comparison.png` retain that evidence.
The focused repair removes that border while retaining the subject and passes the same judge.
`originals/` preserves the shipped input textures; `sprite_validation.txt` records all four final mechanical passes.

The four originals carried old art-install records which falsely treated a Conductor ruling alone as owner keeps.
`provenance_correction.json` records the before/after checks and the art tool's correction; no user words or card keep was released.
Every replacement went through `art.py install`, archiving the old hash first; the art guard reports zero unledgered changes.

Staging landed at 2622151d91e4e36d00d0ec0581c4d480913c209d.
`staging_evidence.txt` records three red-first missing-maker/ideoligion cases, their green results, existing play-zoom and static-call checks, and the successful DLL build.
`staging_fresh_read.json` is the independent sealed read. The reader fixed false success after failed dirt batches at cd01892e1026cfd084d01f291cce2be0cd81344d; `staging_fresh_read_repair.json` seals the repair.
The final five staging tests pass, including exact dirt-control coordinates and failed dirt-placement refusal.

This item closes offline as its criteria allow. The next-version full gallery look remains UNRUN.
Run `python.exe src/RimMandrake/Graffiti/stage_gallery_look.py` on the small-list quicktest, then `python3 src/RimMandrake/rimflow/judge_beside.py look Graffiti live_game --scene sc_gallery`.
The offline look does not prove the full gallery, final in-game tint, lighting, icon rendering or vanilla dirt pairs.
The user's existing 0.1.0 pass stands; this work changes no locked bar and sends no stage back.

Prior-art search: artpipe_state.py find could not read a local artpipe store (the done directory is absent).
The remote Archmagi read failed SSH authentication. No claim that the prior-art search found nothing is made.
