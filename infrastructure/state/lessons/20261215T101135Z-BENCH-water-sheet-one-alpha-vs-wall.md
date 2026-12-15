WATER_ONE_SURFACE_LIVE's ONE_SHEET_PER_WET_SQUARE ('one surface, one alpha': no mixed-colour triangle) reads FAIL 3/3 on its walk save since 9e1f95e899 (2026-12-14, walk_look St 26/28) made drowned wall pieces taper the sheet's alpha by depth (WallSheetColors). The check and the look fix disagree; which picture is right is the owner's look, so the check was left as it is (scene walk 2026-12-15, capture caps/wos_6_22.png in the walk's scratch).

Resolved 2026-12-15: he passed the depth taper at the live sitting ("Looks right."); ONE_SHEET_PER_WET_SQUARE now passes one sheet whose alpha grades by depth (graded part on the sheet colour's hue) and still fails a second sheet draw, a second flat tone, a graded part of another colour, or a sheet stacked over the square (line RIMMANDRAKE_THE_FLOWWORKS_WATER_ONE_SURFACE_CHECK_ALLOWS_THE).
item: RIMMANDRAKE_REPAIR_SHORTEN_AND_CHECK_EVERY_LIVE_TEST_OF
home: design/concepts/FlowWorks/version/test_table.json
