# Kept narrow-view sheet, 2026-12-03 (item RIMMANDRAKE_WIDEN_BACK_VIEWS_DRAWN_NARROWER_THAN_FRONT)

- `sheet_defs.txt`, `sheet_question.json`, `sheet_refs.json`: the inputs of the gated sheet
  `narrow_back_views_kept_sheet_2026-12-04` (in `Transient/biome_ffar/`; rebuilt 2026-12-04 when the four *Variant norths its rows named were redrawn, item RIMMANDRAKE_REDRAW_NARROW_BACK_VIEWS_OF_UNKEPT_CREATURES). Rebuild on any clone with `art_sheet.py
  --subjects $(cat sheet_defs.txt) --reopen $(cat sheet_defs.txt) --references sheet_refs.json --question
  sheet_question.json --hide-sets _Meat_ --name narrow_back_views_kept --label "Kept creatures whose back or front view
  is drawn narrower" --lead "<p>…</p>"` (the exact command, lead included, is `build_sheet.sh`; the sheet's img/ files are not in git, so another machine rebuilds before it serves). On a machine without Archmagi's paths set RM_GAME_USERDATA, RM_VANILLA_TEX and
  ARTPIPE_STATE_DIR first.
- `../src/...`: the widened candidates that the sheet offers. They widen owner-kept pictures, so they are not installed:
  replacing a kept picture is his act 2.
- `kept_list_*.txt` / `kept_verdict_*.md`: the blind judges' verdicts on those candidates (37 passed; MegaphoridLarva
  and Zhiil refused, now redraw rows).
- `judge_verdict*.md`: the blind verdicts on the 7 non-kept pictures installed by art install (published a69023e831).
- `prereview_judges/`: the three naive pre-review judges' row verdicts behind the sheet's `.prereview.json`.
- `gate2.json`, `groups.json`: the facing_scale_lint gate and the class of each open row when the sheet was built.
- `*.py`: the run's scratch scripts that made these files.

## 2026-12-10 (run 2 of the item)

- He had not answered the sheet (its decisions file reads `prefill`). The gate read 177 open, 145 pictures N:S width:
  126 kept, 19 not kept. 18 of the 19 were new since 2026-12-03: colour variants made by program from kept adults
  (2026-12-05, 2026-12-08) and Young sets wired 2026-12-02.
- `2026-12-10/`: `judge_verdict_rescale.md` (blind PASS of 4 not-kept Young norths widened by `facing_scale_lint.py fix`:
  Gelagrub, Qormot, Groundrunner, Bolotaur), `judge_verdict_redraw.md` (the redraws), `nsw.py` and `gen4.sh` (the redraw
  driver of the 2026-12-04 run, its work folder made an env var), `shift_east.py` (VulptexYoung's east moved down onto the
  south's feet row). KEEP records: `infrastructure/state/delegated/2026-12-10/`.
- Sheet inputs changed: row RSW_Convor added (Convor_f, kept by him 2026-12-06, prefill keep); the rows of kept adults whose
  colour variant was made by program from them say his answer covers the variant. The served sheet must be rebuilt from
  `build_sheet.sh`, and the new RSW_Convor row needs its pre-review verdict.
- VulptexYoung's east was also drawn smaller than its south (ear to feet 175 px against 224), which the lint does not
  flag. It was redrawn (`fit_east.py`); the first judge refused a 1 px dark keyline (`judge_verdict_east_refused.md`,
  its check `test_no_keyline.py` and fix `defringe.py`); a judge new to the fix passed it (`judge_verdict_east.md`).

## 2026-12-11 (owner look)

- He answers by numbered pick images (34 pages, 115 decisions), not by the HTML sheet: the sheet buries the widened
  option about 3000 px below each question, and its Blixus prefill rested on a misreading ('No new art!' on 2026-10-08
  is a complaint that no new art was shown, with verdict redo; the 2026-12-04 pre-review took it for "keep"). The
  `sheet_question.json` row for RSW_Blixus now reads redraw.
- `2026-12-11/build_pick_images.py` makes the images and `pick_map.json` (number, group, narrow textures, candidate files
  with their art-store sha and `base`, the sha of the picture each was made from). Rows are in three groups: A a widened
  view exists for every narrow picture (31), B for some (4), C redraw only (80).
- His answers are carried out by `src/RimMandrake/Utils/art/narrow_views_apply.py --map 2026-12-11/pick_map.json
  --owner-said "<his words>" [--answers "7=K,9=R"] [--apply]`. W installs the candidates with `art.py install
  --owner-said`; R and the redraw part of group B go to `redraw_list.json` (new art for Codex, filed by a run with
  `2026-12-10/nsw.py`); the 10 colour variants of kept adults are remade after with `xart_recolour.py`.
- The candidates are in the art store (`art.py put`, 2026-12-11), so the install needs no file in Transient.
