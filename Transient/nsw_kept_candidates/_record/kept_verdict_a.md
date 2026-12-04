# kept_verdict_a: blind judge, list A (20 creatures, from kept_list_a.txt; the brief's {LIST} placeholder was left unfilled)
# Measures are alpha>128 bounding boxes on full-resolution PNGs. N/S means north over south: w = width, h = height, A = sqrt(area). gnd = lowest opaque row.
# Bar applied: C2 "Facings agree on size, proportions and palette. If one facing looks huge or small, that is REDO." A candidate passes when north's size agrees with south's better than the current does, and north does not rise clearly above both south and east in its solid body.
# Tools: judge_a_work/{meas,ratios,body,fringe}.txt. Resample check (edge_cmp.png): the edges are clean and slightly softer, with no halo. Canon: a uniform resample keeps every canon trait. Canon folders were listed: harvesterbeetle, ysalamir, shiro, corellianhound, runyip, hawkbat.

RSW_MegaphoridLarva RSW_MegaphoridLarva__MegaphoridLarva: REFUSED: C2 "If one facing looks huge or small, that is REDO". Current N/S: w0.68, h1.01, A0.83. Candidate N/S: w0.85, h1.26, A1.04; N/E h1.27. The solid body forms the top, so the larva grows by a quarter when it turns away. This shows at 300 ppc and at play zoom. Would pass: a north redrawn at about the south's height (≈96/256 px, ground row 179) and width ≈90 px. A uniform rescale cannot do this, because the heights already matched.
RM_CathedralRoach RM_CathedralRoach__RM_CathedralRoach: PASS: N/S w0.70→0.86, A0.78→0.96. The h1.23 is the antenna tips; the body matches the south. Ground rows 202/203/202. On canvas, no edge contact.
RSW_FrilledGorg RSW_FrilledGorg__FrilledGorg_j: PASS: N/S w0.69→0.85, h0.95→1.16, A0.85→1.05. Ground row 159 for all facings. Clean resample.
RM_BedBug RM_BedBug__RM_BedBugV_E: PASS: N/S w0.69→0.85, A0.83→1.02. The h1.23 includes the antennae (body ≈1.08 by eye). Ground rows 200/199/199. On canvas.
RM_Zhiil RM_Zhiil__RM_Zhiil: REFUSED: C2 "If one facing looks huge or small, that is REDO". In the current, north is already taller than south (h1.10, w0.70). In the candidate, north is h1.34 of south (N/E h1.29) and its top sits at canvas row 1, so north towers over the other facings. The largest N/S mismatch got worse (0.30→0.34). The ground shift (all facings to row 228) is fine. Would pass: north redrawn at about the south's 170 px height and ≈100 px width. A rescale cannot fix this.
RM_GreentideAnt RM_GreentideAnt__RM_GreentideAnt: PASS: N/S w0.70→0.85, A0.80→0.97. The h1.18 is the mandibles. Ground rows 400/401. On canvas.
RSW_HarvesterBeetle RSW_HarvesterBeetle__HarvesterBeetle_j: PASS: N/S w0.71→0.85, A0.86→1.03. The h1.20 is the antenna loops; the shell matches the south. North ground row 207 vs south 203 (4 px, polish).
RM_IllothLarvae RM_IllothLarvae__Smogapillar: PASS: N/S w0.71→0.85, h0.96→1.14, A0.79→0.94. Ground row 393 for all facings.
RSW_Maguana RSW_Maguana__Maguana: PASS: N/S w0.71→0.85, h1.00→1.19, A0.89→1.06. The largest mismatch drops from 0.29 to 0.19. Ground rows 450/452. On canvas (top 22).
SWPotF_ysalamir SWPotF_ysalamir__ysalamiri: PASS: N/S w0.72→0.85, h1.00→1.19, A0.82→0.97. Ground row 329 for all facings. Canon unaffected.
RM_Grusk RM_Grusk__RM_Grusk: PASS: N/S w0.72→0.85, h0.92→1.09, A0.87→1.02. All facings shift down 13 px to ground rows 247/248. The north apex tip reaches row 0 (2 px, alpha 157), and the tip reads whole at 6x.
RSW_Shiro RSW_Shiro__ShiroB: PASS: N/S w0.73→0.85, h0.99→1.16, A0.90→1.05. Ground row 384 for all facings.
RM_Krissek RM_Krissek__RM_Krissek: PASS: N/S w0.73→0.84, h1.01→1.17, A0.84→0.97. Ground row 194 for all facings.
RM_Ikee RM_Ikee__RM_Ikee: PASS: N/S w0.75→0.86, h0.85→0.97, A0.76→0.87. Ground rows 204/208/204. The north top sits at row 2, on canvas.
RM_Megapleura RM_Megapleura__Megapleura: PASS: N/S w0.75→0.85, h0.97→1.11, A0.86→0.98. Ground row 331 for all facings.
RSW_CorellianHound RSW_CorellianHound__CorellianHound: PASS: N/S w0.75→0.86, h1.00→1.13, A0.93→1.06. Ground rows 199/200/199.
RSW_Runyip RSW_Runyip__Runyip_j: PASS: N/S w0.75→0.84, h0.99→1.13, A0.86→0.97. All facings shift down to ground row 204. The north antler tips reach row 0 (alpha ≤139), and the tips read whole at 6x.
RM_Durrok RM_Durrok__RM_DurrokV_B: PASS: N/S w0.75→0.85, h0.93→1.06, A0.82→0.93. Ground row 193 for all facings.
RSW_FeralNerf RSW_FeralNerf__FeralNerf: PASS: N/S w0.77→0.86, h0.95→1.07, A0.85→0.96. Ground row 204 for all facings.
RSW_Hawkbat RSW_Hawkbat__Hawkbat: PASS: N/S w0.76→0.85, h1.00→1.11, A0.95→1.07. Ground rows 237/238/237. The north wing tips sit at row 1, on canvas. The south moved +8 px in x as well as down, which centres it (polish).

## Polish (blocks nothing)
- polish: Maguana and ysalamir north now stand ≈19% taller than south. They read slightly big at 286–300 ppc. This is the owner's call on the sheet.
- polish: Hawkbat's current north was narrow mostly because the south's tail sweeps the box wider (area A0.95 already). The candidate's gain is small (area +7%, height +11%).
- polish: Grusk, Runyip, Zhiil and Hawkbat candidate norths touch canvas row 0–1. No visible clip, but there is no headroom.
- polish: the candidate edges carry 2–3x more semi-alpha pixels than the current (fringe.txt). The softening shows at 4x and not at play zoom, with no halo.
- polish: HarvesterBeetle north ground row is 4 px below south (207 vs 203 of 256).
- polish (pre-existing, untouched): FrilledGorg and Smogapillar carry heavy black keylines (B1a). Ikee south touches canvas row 0.
- note: the brief's creature list arrived as an unfilled "{LIST}" placeholder. This judge used /mnt/d/ClaudeWork/scratch/nsw/kept_list_a.txt (20 rows), which matches the verdict file's "_a" name.
