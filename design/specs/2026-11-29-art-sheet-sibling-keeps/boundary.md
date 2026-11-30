# BOUNDARY: a review sheet row's sibling context, Design Version 0.1.0

Code: `src/RimMandrake/Utils/art/art_sheet.py`, `sibling_keeps` and `subject_dir` (the "Already approved / live art for
this species" list beside each row of a sheet that `art_sheet.py` builds). Item:
`RIMMANDRAKE_SERVE_FLOWWORKS_ART_SHEETS_ONE_PICTURE_EACH_FOR_THE_LOOK`. Written 2026-11-29. Each promise has a test of
its name in `src/RimMandrake/Utils/art/selftest_sheet_sibling_keeps.py`. The list keeps no state between builds, so the
page has no LIFE CYCLES. The rest of `art_sheet.py` is not on this page.

## ACCEPTS (the only inputs the list is built for)

- **the-row-texpaths.** The texPaths that the row already shows, its key and defNames.
- **the-live-art-index.** `artledger.Index.live`: each live file of ours, with its sha, and the owner's keeps.
- **the-slot-subjects.** The slot map: texPath to the subjects that draw it.

## DOES NOT SURVIVE (not promised)

- **a-subject-in-a-generic-folder.** A texPath whose subject folder is a generic folder (`Things`, `Building`, ...) finds
  siblings only through the slot map, never through its folder.
- **two-subjects-in-one-folder.** Two subjects that share one subject folder list each other as siblings.

## PROMISES (each one is owed a test of the same name)

- **species-siblings-shown-as-context.** A row built from one texPath lists the subject's other live slots (other sex,
  colour variant, corpse) as context, with the owner's keep marked, and never its own slot or another subject.
- **look-folder-is-not-a-subject.** A texPath whose parent is a look folder (Scrapper, Industrial, Modern, Futuristic,
  Styles) is matched by no folder, because a look folder holds every building of that look and the folder above it a
  whole family of parts. Its row lists only the siblings that the slot map names. A row outside look folders keeps its
  own folder match, and no look-folder texPath joins it.

Later lists beside this page: `polish.md` and `next_version.md` (none yet).
