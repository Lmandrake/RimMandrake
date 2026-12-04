# RIMMANDRAKE_INSTALL_GEMBUG_MEGAPLEURA_EYES_AFTER_HIS_PICK — the eye repaints of the Lantern Deeps sheet that wait on his pick

Remainder of `LANTERNDEEPS_SHEET_ART_REDO_1`. The owner's notes on the Lantern Deeps sheet of 2026-10-05
(`Transient/biome_ffar/lanterndeeps_sheet_2026-10-05.decisions.json`):

- RM_Gembug (blue): *"I like it but the eyes are too warm-blood-style. Make them more like pale blue gems. Rimmandrake tier."*
- RM_Megapleura: *"I like but remove eyes, Mandrake tier"*

The live pictures of both creatures carry his keep. Replacing kept art is one of his five acts, and
`art.py install` refuses an agent install over a kept picture. So each repaint installs only on his pick.
Evidence of the state on 2026-12-04: `Transient/biome_ffar/lanterndeeps_eyes_a3_2026-12-04/README.md`.

## spec

- Gembug Blue: he picks on `Transient/biome_ffar/gembug_pale_gem_eyes_sheet_2026-12-04.html` (gated, pre-reviewed).
  Column E is the render `deeps_gembug_eyes_v1` (pale blue gem eyes, east/north/south). A naive Opus judge read it:
  OFFER. To serve it: `python3 src/RimMandrake/Utils/art/refresh_sheets.py --force --only gembug_pale_gem_eyes`, then
  `serve_gated.py` (skill `rimworld-review-sheets`).
- Gembug Green, Red and Yellow: after he picks a Blue with gem eyes, derive each colour set's eyes from it (an artpipe
  edit of each live colour set, eyes only). A judge agent reads them; install with `art install`.
- Megapleura: he picks on his pending sheet `narrow_back_views_kept_sheet_2026-12-03`, row RM_Megapleura. Columns B
  (`deeps_megapleura_eyes_v2`, south only) and C (`deeps_megapleura_eyes_v1`) are the eyeless repaints. The prefill A
  keeps the picture that ships now, with its eyes.
- Install each pick with `art.py enact <decisions.json>` (dry run, then `--apply`).
- A pick that keeps the eyes is his choice: close the part on that pick.

## verify

The item's effect: the Gembug Blue east is no longer `09ea2845f712` and the Megapleura south is no longer
`e3e16342f0c8` (`art.py status`). Then a look at the live pictures shows gem eyes on all four Gembug colour sets and
no eyes on the Megapleura.
