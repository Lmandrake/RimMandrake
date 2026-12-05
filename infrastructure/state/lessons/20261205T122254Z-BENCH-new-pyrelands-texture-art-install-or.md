A new Pyrelands texture (an art install or an alternateGraphic wire such as xart_drive.py wire) needs its own post_approval_art row in design/concepts/Pyrelands/scenes.json (coverage_rest inv_art_and_text), with its judge verdict path. Without the row, g12 of src/RimMandrake/Pyrelands/selftest_pyrelands_round6_gaps.py goes red at the next nightly and rings NIGHTLY_RED (6932d1552f added FireWaspVariant and FurnaceBeast_GiantVariant with no row; fixed at 64aa886104).
item: SELFTEST_FIX_PYRELANDS_ROUND6_GAPS_YLCL
home: src/RimMandrake/Utils/art/xart_drive.py
