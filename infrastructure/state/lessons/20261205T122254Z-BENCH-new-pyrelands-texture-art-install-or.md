A new Pyrelands texture (an art install or an alternateGraphic wire such as xart_drive.py wire) needs its own post_approval_art row in design/concepts/Pyrelands/scenes.json (coverage_rest inv_art_and_text), with its judge verdict path. Without the row, g12 of src/RimMandrake/Pyrelands/selftest_pyrelands_round6_gaps.py goes red at the next nightly and rings NIGHTLY_RED (6932d1552f added FireWaspVariant and FurnaceBeast_GiantVariant with no row; fixed at 64aa886104).

Corrected 2026-12-07 (crystallize 2026W50): the red above no longer happens. a426cb41e02 (2026-12-07, RIMMANDRAKE_GREEN_PYRELANDS_T_ROUND6_GAPS_SUPPORT_RED) deleted selftest_pyrelands_round6_gaps.py, and no Python file in the repo reads post_approval_art now (git grep, 2026-12-07). A missing row turns no nightly red; do not add a row to quiet g12.
item: SELFTEST_FIX_PYRELANDS_ROUND6_GAPS_YLCL
home: src/RimMandrake/Utils/art/xart_drive.py
