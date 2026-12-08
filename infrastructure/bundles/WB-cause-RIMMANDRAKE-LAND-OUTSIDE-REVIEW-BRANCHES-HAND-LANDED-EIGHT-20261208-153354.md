# WB-cause-RIMMANDRAKE-LAND-OUTSIDE-REVIEW-BRANCHES-HAND-LANDED-EIGHT-20261208-153354

State: done, one group (fifteen DEF_AUDIT reader tickets, one cause), plus the lander rule that ends the hand step.

| ticket | outcome | commit |
|---|---|---|
| RIMMANDRAKE_READ_OUTSIDE_REVIEW_CODE_B35688871261 (AcousticScanner, AUDIT 0) | closed, landed with receipt | b6b2d3dab8 |
| RIMMANDRAKE_READ_OUTSIDE_REVIEW_CODE_4C1E6D47EEF4 (Aftermath, AUDIT 0) | closed, landed with receipt | b6b2d3dab8 |
| RIMMANDRAKE_READ_OUTSIDE_REVIEW_CODE_E975ADC48D90 (AftermathRites, AUDIT 0) | closed, landed with receipt | b6b2d3dab8 |
| RIMMANDRAKE_READ_OUTSIDE_REVIEW_CODE_C9FE785C0CFA (Antiquities, AUDIT 0) | closed, landed with receipt | b6b2d3dab8 |
| RIMMANDRAKE_READ_OUTSIDE_REVIEW_CODE_2FAD0EE4B42A (Armoury, AUDIT 0) | closed, landed with receipt | b6b2d3dab8 |
| RIMMANDRAKE_READ_OUTSIDE_REVIEW_CODE_FBA39FEE1302 (AshkarrInhabited, AUDIT 0) | closed, landed with receipt | b6b2d3dab8 |
| RIMMANDRAKE_READ_OUTSIDE_REVIEW_CODE_B2F421A7BD1C (AshkarrLandmarkArt, AUDIT 0) | closed, landed with receipt | b6b2d3dab8 |
| RIMMANDRAKE_READ_OUTSIDE_REVIEW_CODE_141F11FE2A03 (AshkarrWeatherSuite, AUDIT 0) | closed, landed with receipt | b6b2d3dab8 |
| RIMMANDRAKE_READ_OUTSIDE_REVIEW_CODE_F7D94B1D49BA (AssailantSalvage, AUDIT 0) | closed, landed with receipt | b6b2d3dab8 |
| RIMMANDRAKE_READ_OUTSIDE_REVIEW_CODE_DDBCBFDDE764 (Atlas, AUDIT 0) | closed, landed with receipt | b6b2d3dab8 |
| RIMMANDRAKE_READ_OUTSIDE_REVIEW_CODE_6857C774828A (AtmosphericBase, AUDIT 0) | closed, landed with receipt | b6b2d3dab8 |
| RIMMANDRAKE_READ_OUTSIDE_REVIEW_CODE_9414DA0ED488 (Bacta, AUDIT 0) | closed, landed with receipt | b6b2d3dab8 |
| RIMMANDRAKE_READ_OUTSIDE_REVIEW_CODE_63681991EEC6 (BeskarArmorer, AUDIT 0) | closed, landed with receipt | b6b2d3dab8 |
| RIMMANDRAKE_READ_OUTSIDE_REVIEW_CODE_712879E6A858 (BirthHatchDemo, AUDIT 0) | closed, landed with receipt | b6b2d3dab8 |
| RIMMANDRAKE_READ_OUTSIDE_REVIEW_CODE_48A799BA65EE (Bones, AUDIT 0) | closed, landed with receipt | b6b2d3dab8 |

Fix in the run: outside_review_lander.py lands a def audit report that reads zero findings, and a reader's receipt now decides a tip before any landing rule (16d61425f9; test t_a_zero_finding_def_audit_lands red 8 FAIL before, green after; polish 8bb3ac9816, 40cb46681b). Fresh read sealed: lander clean; reader repaired two test gaps in 5a100e1c42.
Live: the Archmagi runner (/home/mandrake/rm/dispatch) runs the verified pointer's code; the rule goes live when the tip check moves the pointer past 16d61425f9. At 08:33 PST the beat still ran the old rule (pointer c0758400860f).
