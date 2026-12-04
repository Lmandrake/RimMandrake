# LANTERNDEEPS_SHEET_ART_REDO_1, criterion A3: the eye-repaint creatures draw without eyes (2026-12-04)

Run: work bundle WB-kind-HEAVY-LANTERNDEEPS-SHEET-ART-REDO-1-20261204-145010, seat BENCH.

## What decides A3, and why no quicktest spawn

The game draws an animal's body from the PNG at the def's `texPath` in the deployed mod folder. Three readings decide
what a spawn would draw:

1. The deployed def binds the path. Both deployed copies of
   `RimMandrake.Biomes/Biomes/LanternDeeps/Defs/Fauna/RM_LanternDeeps_Fauna_ThingDefs_Races.xml` give
   `RM_BloodropMoth` the texPath `.../Animal/BloodropMoth/BloodropMoth` and `RM_MossBeetleLarvae` the texPath
   `.../Animal/MossBeetle/MossGrub` (every life stage). No other deployed mod rebinds those graphics (grep of every
   deployed XML that names the defs: FlowWorks ladder climbers, a damage patch and two comments only). No other
   deployed mod ships a file at those texture paths.
2. The deployed pictures are the repo's pictures (sha256, first 12 characters):

   | picture | repo HEAD | ArchBig | ArchSmall |
   |---|---|---|---|
   | BloodropMoth_east | 222073ce96a0 | same | same |
   | BloodropMoth_north | 5e0f7f2ca1df | same | same |
   | BloodropMoth_south | f37d6968ac56 | same | same |
   | MossGrub_east | a25b084f0994 | same | same |
   | MossGrub_north | 56be1bd3d025 | same | same |
   | MossGrub_south | 66d909dd6a4c | same | same |

3. The pictures show no eyes: `sheet_eyes.png` (all facings) and `heads.png` (the heads, zoomed). Looked at by the
   bundle worker, which did not make the art.

The check can fail: `before_repaint.png` shows the pictures before the repaint (moth east 8e06e17305ea, moth south
c208a19c2f5a, grub east before 3f8a26fb629). The moth's dark eyes read at once.

A quicktest spawn adds nothing that these three readings do not decide, so the cheaper test is the test
(`CLAUDE.md` §A live test declares its kind, "The cheapest test that decides the bar").

RM_FacetMothLarvae draws a cocoon with no eyes (row 3 of `sheet_eyes.png`); the owner's 2026-10-26 card keeps it.

## What A3 does not cover: the owner's pick

- **RM_Gembug Blue** still draws dark eyes. The live pictures carry the owner's keep. The keep on east came from the
  same sheet pick whose note asked for the change. `art.py install` refuses an agent install over a kept picture, and
  replacing kept art is one of his five acts. The render `deeps_gembug_eyes_v1` (`gembug_cmp.png`, bottom row) passed
  a naive Opus judge (OFFER). The sheet `Transient/biome_ffar/gembug_pale_gem_eyes_sheet_2026-12-04.html` puts it to
  him. Green, Red and Yellow derive from the Blue that he picks.
- **RM_Megapleura** still draws small eyes (east head, south). The eyeless renders `deeps_megapleura_eyes_v2` (column
  B) and `deeps_megapleura_eyes_v1` (column C) are on his pending sheet
  `narrow_back_views_kept_sheet_2026-12-03`, row RM_Megapleura. That row's prefill is A, the picture that ships now,
  with its eyes.

## The rest of the spec, read again today

- RM_Blinker draws the v2 render (`deeps_blinker_v2_*`, live sha b5cff32443b7, 4506f56c3903, f450a5acef92): three
  arms radiating out, no legs (`blinker.png`).
- The plant variants were installed at 12f840ad649 and 3f8a26fb629 (A1, L0).
