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
