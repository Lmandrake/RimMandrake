# The Kludged psychic emanator is redrawn so that it reads apart from the Wrecked one at play zoom

## why
`src/RimMandrake/WreckedMachines/selftest_wm_levels_at_glance.py` reads 19 of 20 lines PASS at cbd9c7486b. The one red
line is true: the Kludged psychic emanator reads 0.000 cells apart from the Wrecked one. The redraw of 2026-12-13
(3b9302d443) put small repair parts on the same dark grey body; about 17 of its 26 visible spots must change colour, and 2
do. An earlier sage-green recolour (327b60a070) passed the test and was reversed by that redraw as too neat. Source:
the result of worker rm-detached-bench-selftest-fix-wm-levels-at-glance-krjw-1797256064 and the note on
SELFTEST_FIX_WM_LEVELS_AT_GLANCE_KRJW.

The Conductor's direction (a delegated art call; the user has not ruled on this picture and has not kept it:
`owner_rulings.py --grep emanator` reads 0, no decisions file names it): a redraw, not a recolour. The repairs cover most
of the body in materials and colours of their own (patch plates, mismatched salvage panels, strapped parts, exposed
wiring), rough and hand-made, never neat. The Wrecked picture and the Refurbished picture stay as they are.

## what
1. Check for art that exists first: `python3 src/RimMandrake/Utils/artpipe/artpipe_state.py find` for the Kludged
   psychic emanator's texPath.
2. One art run (Codex makes the graphics) redraws the Kludged psychic emanator at its own def drawSize, in the style of
   the other Kludged pictures of WreckedMachines. A judge that did not make the picture checks it against the other
   Kludged pictures (`design/RimMandrake/art_judge_brief.md`); a picture the judge calls bad is not installed.
3. Install only through `art.py install` with `--why "delegated: art redraw of a picture that fails a locked bar"`.
4. Correct `design/concepts/WreckedMachines/version/build_state.md` row levels_told_apart, and remove the emanator from
   the open pick sheet `wreckedmachines_redraw_final_sheet_2026-12-13` or replace its picture there with the new one, so
   that the user is never offered the picture that fails.
5. Close SELFTEST_FIX_WM_LEVELS_AT_GLANCE_KRJW with the sha when the test reads green.

## acceptance test
Acceptance test: python3 src/RimMandrake/Utils/run_selftests.py --only selftest_wm_levels_at_glance.py (red now on the
emanator line at 0.000 cells; green when the emanator reads 0.27 cells or more apart and the planted rows still FAIL on
every line). The test is not changed to pass.
