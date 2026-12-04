# Kept-art facing-size candidates, judge B (blind), 2026-12-03
Brief: design/RimMandrake/art_judge_brief.md (C2, C4, D2, D3, D4); one look per creature.
How measured: PIL, alpha>128 box WxH; ground = lowest opaque row. Mass check: the resampled facing's alpha sum equals f^2 times the current's within 0.5% for all 19, so nothing is clipped (judge_b_work/mass.py). The 3x crops at f 1.10-1.22 are sharp. Both zooms viewed. Evidence: /mnt/d/ClaudeWork/scratch/nsw/judge_b_work/ (measures.txt, crops, play_0..2.png).

RSW_Bantha RSW_Bantha__BanthaV_H: PASS — N 120x197 -> 135x220 against S 157x180; body and horn curls now match S width. N stays taller, because the head is farther from the camera. Ground 224 for all three. N top at row 5, on canvas. Crop sharp.
RM_Thuum RM_Thuum__RM_Thuum: PASS — N 183x183 -> 205x205 against S 241x190; ground 333/333/334 (1 px resample rounding on 512). Whole.
RM_AbyssalColo RM_AbyssalColo__AbyssalColo: PASS — S 124x165 -> 150x201 against N 169x159; sqrt-area S/N 0.846 -> 1.027; claw spread now matches N. Ground 328 for all three. 3x crop sharp.
RM_JuggernautBeetle RM_JuggernautBeetle__RM_JuggernautBeetle: PASS — N 143x180 -> 160x201 against S 187x152; shell width closer. Ground 211 for all three.
RM_Sallik RM_Sallik__RM_Sallik: PASS — N 170x173 -> 189x192 against S 222x195; N ground 213 -> 216, so all three stand on 216.
RSW_Gorg RSW_Gorg__GorgV_N: PASS — S 138x83 -> 166x100 against N 186x96; ground 175/176/176, unchanged. 3x crop sharp. Canon design unchanged.
RM_Kroffa RM_Kroffa__RM_Kroffa: PASS — N 292x324 -> 321x356 against S 378x389; ground 411 for all three. 3x crop of the outlined plates sharp.
RSW_Bantha RSW_Bantha__BanthaR: PASS — N 138x205 -> 151x225 against S 178x202. E and S shifted +1, so ground is 225 for all three. N horn tips reach row 1 and stay whole (mass ratio 0.999 of f^2).
RM_Gulveth RM_Gulveth__RM_Gulveth: PASS — N 107x109 -> 118x120 against S 138x115; ground 180 for all three.
RM_Wuum RM_Wuum__RM_Wuum: PASS — N 191x139 -> 209x152 against S 246x191 and E 238x129; ground 194 for all three.
RSW_Diggerpede RSW_Diggerpede__Diggerpede: PASS — N 96x80 -> 105x87 against S 123x83; ground 170 for all three.
RM_Gawpsack RM_Gawpsack__RM_Gawpsack: PASS — S 158x215 -> 186x254; S area 15128 -> 21052 against E 22002 and N 19453. E shifted down 10. N shifted down 8 and left 4, which centres it. Ground (dangling tentacle tips) 250/253/249; the current was 240/243/241, the same spread, at 0.007 cell. S apex at row 0 and tentacle tips at row 255 are whole in the 3x crop (mass 0.9996 of f^2).
RSW_Klorslug RSW_Klorslug__Klorslug: PASS — N 256x325 -> 278x353 against S 327x278; ground 410 for all three. Canon design unchanged.
RM_Immu RM_Immu__RM_Immu: PASS — N 147x208 -> 158x225 against S 186x212. E and S shifted +8, so ground is 225 for all three. N top at row 1 and whole (mass 0.9985 of f^2).
RM_Ysvaltha RM_Ysvaltha__RM_Ysvaltha: PASS — N 144x171 -> 155x185 against S 183x205; N crest span now closer to the S crest. Ground 223/224/224.
RM_TheUnfinished RM_TheUnfinished__RM_TheUnfinished: PASS — N 152x228 -> 164x245 against S 193x255. N ground 249 -> 253, against E 253 and S 254. In the 3x crop the hoof at row 255 is whole.
RSW_Mastmot RSW_Mastmot__Mastmot_m: PASS (narrow) — N 364x642 -> 393x693 against S 462x643; sqrt-area N/S 0.934 -> 1.008. Body widths at ground-300 and ground-450 move toward S: 347 -> 374 against 453, and 298 -> 329 against 368. N height is now +50 px, and the hips at ground-150 are 348 against S 311 (see polish). E and S shifted +1, so ground is 693 for all three. N horn tips at row 1 and whole.
RM_BedBug RM_BedBug__RM_BedBugV_D: PASS — N 99x145 -> 107x156 against S 125x130; small gain, no loss. Ground 198/198/197.
RSW_Behemoth RSW_Behemoth__JawaBehemoth_f: PASS — N 214x318 -> 229x340 against S 272x284. N shell max width 214 -> 223 against S 238; sqrt-area 0.911 -> 0.977. Ground 366 for all three. Canon design unchanged.

## Polish (blocks nothing)
- polish: RSW_Mastmot N candidate ears (~+7%) and hind-leg span slightly exceed S. Against the current it is mixed (better area and body width, worse height); the owner decides on the sheet.
- polish: RSW_Behemoth and RSW_Bantha BanthaV_H: the N/S height gap widens (Behemoth +34 -> +56 px, BanthaV_H +17 -> +40 px). Perspective explains it (back view shows the far head or shell), and the widths agree better.
- polish: RM_Gawpsack, RM_Immu, RSW_BanthaR, RSW_Mastmot: the resampled facing has 0-1 px margin at the canvas edge. It is whole, but there is no headroom left.
- polish (pre-existing, untouched): RM_BedBug, RM_JuggernautBeetle, RSW_Gorg, RSW_Klorslug and RSW_Behemoth draw N as a top-down dorsal view (C1). BedBug N is still about half the S body width, which a redraw fixes and a resample does not.
- polish (pre-existing): RM_Wuum S is a tall upright blob, but E and N are low mounds. RM_Kroffa and RM_Thuum carry drawn outlines (B1a). RM_Thuum S and N sit 43 px right of canvas centre (cx 299/512). RSW_Behemoth S is a translucent overlay of shell and head. RM_TheUnfinished S current touches row 0.
