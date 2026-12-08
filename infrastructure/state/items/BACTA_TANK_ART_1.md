# BACTA_TANK_ART_1 — Bacta tank art from the ESB canon image

Replaces the procedural PIL placeholders in `src/RimStarWars/Bacta/Textures/` (each folder's `PLACEHOLDER.md`
lists every file and the constraints the real art must keep — two layers, a clear middle for the fluid column,
drawSize×128 canvases, no `_west`).

## state 2026-10-10 (FOUNDRY)
- Six artpipe jobs filed (`Transient/bacta_tank_art_jobs_20261010.json` (gone from disk; last copy in git at feabef60b5), priority 50): tank body north/south
  (128×256), east (256×128), medical droid, bacta canister, bacta spray. Each carries `install_to` at the exact
  texPath (art binds by texPath).
- `RSW_BactaPatch` already has two finished renders (`phfix_RSW_BactaPatch_a/_b`, 2026-10-08) awaiting a sheet ruling.
- NOT filed: `RSW_BactaTankShell_*` (the glass over the occupant). It must be mostly transparent with a clear
  middle, which an image model will not hold; keep the procedural shell unless a render proves otherwise.
- No ESB reference image is on disk and no canon-library entry exists for the bacta tank; the prompt describes it.

## NEXT
Renders land in `D:\ClaudeWork\rimmandrake\artpipe\done`; put them on an owner review sheet, then `art.py install`/`enact` what he keeps.

## state 2026-12-05 (WB-kind-HEAVY-BACTA-TANK-ART-1-20261205-121504)
- The six renders of 2026-10-10 were in the art store, never installed. A fresh Opus judge (art_judge_brief.md +
  PLACEHOLDER.md) kept `bacta_canister` and cut five: the tank bodies on geometry (glass ~0.44x0.74 cells cannot hold
  the 0.55x1.45 fluid column or the pawn), the droid (broken alpha, floating torso), the spray (a household trigger
  bottle). Verdicts: `infrastructure/state/delegated/2026-12-05/BACTA_TANK_ART_1.json`.
- The tank bodies were recomposed from the same renders (`src/RimStarWars/Bacta/art_source/recomp_tank_body.py`);
  a second fresh judge kept set C. Installed with the canister at 6d5434d09cac.
- Shell stays procedural (as ruled 2026-10-10). Patch icon: the bulk accept of 2026-10-18.
- OPEN, routed to the Conductor: droid and spray redraws. `fill_queue.py`'s eligibility gate (his rule of 2026-10-19)
  refuses a redraw of a slot with a bound render unless an art-eval REGEN record or his ruling exempts it; art-eval
  covers creatures, plants and machines only, so a delegated art_judge_brief CUT of an item or a plain building has no
  route. Hand-writing an art-eval record would forge the gate's input, so it was not done. The two job rows are ready:
  `src/RimStarWars/Bacta/art_source/rerender_jobs_20261205.json`. The live pictures stay the PIL placeholders.
- Found beside the art (filed separately): the fluid column in `CompBactaImmersion.PostDraw` ignores the tank's
  rotation and fills along x (`GenDraw.DrawFillableBar` fills along size.x), so the level shrinks sideways.

## state 2026-12-08 (detached take run, after the dated wait)
- The routed question was answered: CONDUCTOR DECISION 2026-12-05 (note 11) — a judge-cut, never-installed render with
  no owner keep counts as no art, so its slot may be drawn again. The redraws ran under
  RIMMANDRAKE_REMOVE_ART_QUEUE_BLOCK_OF_OCTOBER_ON_HIS_WORD; a fresh rm-judge kept `bacta_spray_v2` and
  `bacta_medical_droid_v3` (`infrastructure/state/delegated/2026-12-05/remove_art_block_redraws_judge.json`).
- Both installed with `art install` (sha256 match the verdicts): `RSW_MedicalDroid.png` = 329adbaa…,
  `RSW_BactaSpray.png` = c8e2489a…. The routed part of the shape is now a hash check.
- Not checked in game: the look with a pawn in the tank stays owed under BACTA_TANK_CORE_1 A6.
