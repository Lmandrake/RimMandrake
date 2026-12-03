# Work bundle WB-cause-MURRINCATCH-REDRAW-KEPT-BUT-OUTSHONE-20261203-160848 (cause:MURRINCATCH_REDRAW_KEPT_BUT_OUTSHONE)

State 2026-12-03, Archmagi, clone RIMMANDRAKE_SHOW_MURRINCATCH_SWAP_SHEET_ON_ARCHMAGI.det. Group 1 of 1 done.

| ticket | class | outcome | commits |
|---|---|---|---|
| `RIMMANDRAKE_SHOW_MURRINCATCH_SWAP_SHEET_ON_ARCHMAGI` | REAL | fixed; sheet built and gated on Archmagi | c5133ec383aa (fix), c595864dc59b (polish), 19b317f63ac (fresh reader repair; art.py flagged) |

- Cause: each machine has its own art store. The redraw b9104858 was installed on SteveDesktop, so Archmagi's store had
  no bytes for it and the row had no scale panel (gate req 2). 217 live pictures were in that state on Archmagi; all
  were put back from their Textures files (`art.py doctor --heal-store`; `doctor` now reports none).
- RULED OUT: a deleter of store bytes, the 07:31 PST store cleanup of RIMMANDRAKE_RESTART_QUIET_FILE_SCAN_3580_NEVER_READ
  (its manifest names none of the 217), and the purge and x-delete paths.
- The sheet's row: NEW (IN GAME, the dead murrin) and OLD (his kept silver-fish heap) at true scale beside the human,
  REVERT offered. Sources on main: the run folder, the decisions file and the snapshot.
- To show it: in a seat clone, `python3 src/RimMandrake/Utils/art_eval/shadow.py build murrincatch_redraw_20261202`,
  read the row, then `serve_gated.py` (a helper clone is refused by design).
- Page: `design/specs/2026-12-03-swap-sheet-on-any-machine/boundary.md`; tests `src/RimMandrake/Utils/art/selftest_art_store_heal.py`.
