# BOUNDARY: the redraw of refused owed facings

Code: `src/RimMandrake/Utils/art/xart_drive.py` (`face_jobs`, `face_version`, `face_state`, `derived_file`,
`faces_spec`, `verdict_fixes`, `verdict_rows`, `redraw_rows`, `cmd_faces_derive`, `faces-file --from-verdict` and
`faces-file --regen-from`).
Item: `CREATURE_FACINGS_REDRAW_ONE_PICTURE_ZOO`. Tests: `src/RimMandrake/Utils/art/selftest_xart_faces_redraw.py`.

This page covers the path that redraws the owed facings of a creature after a judge refused part of the set. The rest
of `xart_drive.py` (the commissioned looks, `wire`, `install`, `rescue`, `refile`) has no page yet.

## WHY

On 2026-12-02 a facing set of a creature drawn on one picture came back from the judge part KEEP and part REDO (Oovanam:
north KEEP, south REDO; Tarnn: south KEEP, north REDO), and the KEEP facings were installed. The driver could then only
draw every facing of the set again, and only from an art-eval run's REGEN decision, not from the delegated verdict
file. Five sets stood refused twice, three of them for one cause each that a new draw from the def's words brought back
(Hesuun's invented legs, Sand Stalker's "heavy shoulders", Oddu drawn as rock).

## ACCEPTS

- A kind of `FACE_KINDS` whose texPath the facing census owes, with its artpipe jobs `owedface_<kind>_v<n>_<facing>`.
- An art-eval run (`infrastructure/state/art_eval/runs/<run>/decisions.jsonl` and `regen_jobs.json`) whose REGEN
  decision on `<kind>__faces` names the candidate it judged.
- The newest delegated verdict file `infrastructure/state/delegated/<date>/<kind>__faces__r<n>.json` of the set:
  `candidate` and `verdicts[]` with `facing`, `verdict` (KEEP, REDO, UNSURE) and `would_pass`.
- For `faces-derive`: an installed facing to mirror, or a done owedface job of the same kind whose render is taken as
  drawn.

## DOES NOT SURVIVE (not promised)

- **two-redraws-in-one-round.** A derive and a `--from-verdict` filing for the same kind in one round: the second sees
  the version the first made, and `--from-verdict` then refuses (the verdict judged the version before). Two derives
  of one kind share a version (promise below).
- **a-verdict-of-more-than-nine-versions.** `face_version` reads versions 2 to 9; a `r10` file sorts before `r2`.
- **a-derived-candidate-on-another-machine.** A derived candidate lives in the machine's data dir (`rm_path("xart")`),
  as the rescued renders do; the installed picture in the repo and its art ledger event are what lasts.

## PROMISES

- **a-later-version-redraws-only-the-refused-facings.** At a version above 1, a facing with no job at that version
  that is installed under `src/` is left out of the set's jobs; the set is judged with the installed picture in its
  place and that facing is not installed again.
- **a-missing-facing-that-is-not-installed-is-never-left-out.** A facing that has no job at the newest version and is
  not installed stays among the jobs, and the set's spec is refused until it is drawn.
- **the-verdict-of-an-older-version-is-refused.** `--from-verdict` files nothing from a verdict whose candidate is not
  the newest version of the set.
- **only-refused-facings-are-filed-with-their-own-fix.** `--from-verdict` files one row a REDO facing of the newest
  verdict, each with its own `would_pass` fix; a KEEP facing is not filed. By default the row draws from the one
  picture as `canon_reference`.
- **a-previous-redraw-edits-the-refused-render.** A kind marked `previous` in `FACE_REDRAW_FROM` files each refused
  facing as an edit of its own refused render (`derive_from`); a kind marked `master` as an edit of the one picture
  (`reference`).
- **a-derived-candidate-is-judged-like-a-render.** `faces-derive` writes the next version's candidate of one facing:
  the installed picture of another facing mirrored left to right, or a done job's render as drawn, with a sidecar
  naming its source sha and how it was made. The candidate counts as that version's done render; a source that is not
  a done owedface job of the kind is refused.
- **a-master-edit-refused-only-by-the-validator-is-taken-as-drawn.** A master edit carries the one picture of another
  view as its `reference`, and the daemon validates it as a reskin of that view (aspect, footprint). `faces-derive
  --render` takes such a failed render as drawn, with the validator's REJECT lines in the sidecar; a failed render of a
  kind not marked `master` is refused. A derive lands in the newest version when that version has nothing for its
  facing, so the two facings of one set land in one version.
- **a-regen-redraws-only-the-facings-not-installed.** `--regen-from <run>` files the next version of the facings of a
  REGEN set that are not installed, each with the run's regen prompt as its fix and the run as `source_run`; a run
  whose decision judged an older version files nothing for that kind.
- **a-whole-redraw-draws-a-new-east-and-derives-the-rest.** A kind marked `whole` (a one picture that is not
  owner-kept) files a new east drawn from the one picture as a first draft, and its south and north as edits of that
  new east (`derive_from`); the drawn east is one of the set's jobs, judged and installed with the others.
- **a-drawn-facing-is-fitted-by-the-lint-and-a-derived-one-never.** Before the judge, a drawn south or north goes
  through `facing_view_fit.fit_new_views` (the facing lint's own size rule, as `look_spec` does); a derived candidate
  reaches the judge as it was made.
