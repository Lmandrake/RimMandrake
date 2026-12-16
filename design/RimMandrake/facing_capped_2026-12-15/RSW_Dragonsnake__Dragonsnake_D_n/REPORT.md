# Dragonsnake D candidate set

Generated one new east master and separate south/north drawings derived from that master with built-in imagegen. Final `east.png`, `south.png`, `north.png` are 512×512 RGBA, adult drawSize 4 (128 canvas px/cell). Native 1254×1254 renders are retained as `*_raw.png`; prompts and uniform BOX conformance are recorded in `PROMPTS.json` and `CONFORM.json`.

This is the living land D slot, not the separate swim/corpse slot. The installed D and bottom canon variant supplied the slate/cream marbling, olive moss, red spines and tail fin. The stale luminous-spot retry text was not used.

Validation: east reference sprite check PASS with one faint-fringe warning (0.07%, inspected). All final candidates have clean corners and no transparency/boundary findings; distinct byte and pixel hashes are in `CANDIDATE.json`. Final/play-size preview inspected. Generic facing audit exits 1: major-axis spread 59.4%, consistent with shorter end views but still recorded as FLAG, not waived. Raw scale lint also flags north because the curved tail extends below the feet. A local hind-foot-row measurement (north row 349; source row 816) gives S/E height 1.078, N/E 1.087, N:S width 0.893, no rigid-body size or feet-offset flags. Shared calibration/ground-row records were not changed. Parent independent judging remains required.

Generation failures: none. Initial prior-output search used an incorrect script location, then succeeded at `Utils/artpipe/artpipe_state.py`; prompt-file patch attempts failed verification and were corrected. No judge, install, publish, source edit, shared state write, or ACCEPT decision. Retry setting read as 3 at revision 1191; no retries or counter resets.

Outside outputs (original generator files remain in place):
- `/home/mandrake/.codex/generated_images/01a27ce4-0153-78e0-a59f-a8493400eabd/exec-d0da046e-b6cf-47f7-8729-c8375b56c467.png`
- `/home/mandrake/.codex/generated_images/01a27ce4-0153-78e0-a59f-a8493400eabd/exec-9c3d22d7-39d2-4a2d-a84b-89f500faa35f.png`
- `/home/mandrake/.codex/generated_images/01a27ce4-0153-78e0-a59f-a8493400eabd/exec-504b5097-8991-4b1d-8567-a9e7235bdaa8.png`


Parent visual validation route: stage only after independent art_eval and parent-controlled install; select an adult `RSW_Dragonsnake` using exact alternate graphic `RimStarWars/SWBestiary/DragonsnakeCanon/Dragonsnake_D`, then inspect E/S/N at the same zoom. Expect the same marbled red-spined quadruped, front eyes and a closed rear with hidden head, feet at a common body row. A random dragonsnake spawn may select another alternate; PNG inspection alone does not prove deployment. This worker did not run live validation.
