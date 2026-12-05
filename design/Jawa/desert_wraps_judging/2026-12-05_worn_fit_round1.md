# Desert wraps worn fit: judge verdict, 2026-12-05

Judge: a fresh art judge (claude-opus-5-5) that did not make the art. Repo clone `DESERT_WRAPS_ART_COMMISSION_1.det` at 459486b35e4; nothing in the repo was changed.
Brief: `design/RimMandrake/art_judge_brief.md`; `standing_rulings.md` §The judge refuses flaws, not polish; §A refusal carries its path to pass.

**The bar (the promise, quoted):** "A pawn of any body type wearing the wrap reads as wearing a desert wrap that sits on its body: the garment covers the body it is drawn for, with no floating, no offset, and no bare body showing where the garment's own coverage says cloth should be, in every facing." Coverage is OnSkin full body: neck, torso, shoulders, arms, hands, legs, feet.

**Evidence:** colonist-bar renders (jawa/pawn_portrait, ArchSmall, 2026-12-05), `D:\ClaudeWork\scratch\desert_wraps_look_20261205\` (sheets and 384 px singles). Judge aids in `judge_crops\`: `cmp_south.png`, `cmp_north.png`, `cmp_east.png` (bare beside the four styles, body crop); `exp_<Style>_<Body>__<facing>.png` (bare skin left showing, painted magenta); `overhang.png`.

**How each cell was decided.** Every cell was judged by eye against the bare body of the same row and facing. A measure backs the eye: skin = an opaque, non-outline pixel below y=205 (under the chin) with R-B > 35 (the wrap renders blue-grey, R < B), counted where the bare render also has skin (`judge_crops/exposure.txt`, `components.txt`). Sanity: every bare image reads 100%. A first measure ("pixel unchanged from bare") was blind (it read 0% on Spiral Thin east, which plainly shows skin) and was discarded. Overhang = wrap pixels where the bare render is transparent (cloth outside the body outline).
Line drawn between flaw and polish: REFUSED if one bare patch is >= 150 px at 384 px (about 12 x 12 px, about 9 x 9 px at sheet scale, readable as bare body), or the bare skin totals >= 5% of the body below the neck, or the cloth hangs off the body outline by a readable lobe (offset or box). A thinner sliver along the outline is polish. The threshold is a judge aid, not a requirement (Rule 3).

**Path to pass (the same for every REFUSED cell; one way to close the hole, not a new requirement):** redraw that style's `src/RimStarWars/Armoury/Textures/SWApparel/DesertWraps/<Style>/Wraps_<Body>_<facing>.png` on the vanilla naked body of the same body type and facing (`Things/Pawn/Humanlike/Bodies/Naked_<Body>_<facing>`) used as a mask and an anchor. The cloth fills the silhouette from neck to feet, edge to edge inside the outline, on the same centre. A drawn flare (a cape, a hem) may pass the outline by a few px but never as a box or an offset. Re-render the same 15-cell sheet. A cell passes when no bare patch reads at sheet scale (the measure above gives < 150 px largest patch and < 5% total) and no cloth hangs in the air off the body. Attainable: yes, at the cost of a texture redraw per cell; Segmented Male east and Spiral Thin south and north already meet the bar with these designs.

| style | body type | facing | verdict | flaw (what shows, where) [bare px, largest patch px, % of body below neck] |
|---|---|---|---|---|
| Spiral | Male | south | REFUSED | Bare skin strips ~7 px wide down both sides (arms) from shoulder to hip; the wrap is narrower than the Male body. [527, 322, 8.8%] Path: redraw `Spiral/Wraps_Male_south.png` on `Naked_Male_south` as above. |
| Spiral | Male | north | PASS | (polish: 131 px sliver at the right shoulder) [131, 108, 2.2%] |
| Spiral | Male | east | PASS | (polish: 88 px notch at the front chest; 252 px cloth band past the back outline) [88, 88, 2.0%] |
| Spiral | Female | south | REFUSED | Bare right hip (viewer right): the wrap is narrower than the Female hourglass at the hips. [449, 393, 7.2%] Path: redraw `Spiral/Wraps_Female_south.png` on `Naked_Female_south` as above. |
| Spiral | Female | north | REFUSED | Bare right hip and flank (viewer right). [1020, 1018, 16.2%] Path: redraw `Spiral/Wraps_Female_north.png` on `Naked_Female_north` as above. |
| Spiral | Female | east | REFUSED | Bare back and buttock (viewer left); the wrap covers only the front half of the side view. [1334, 1190, 23.8%] Path: redraw `Spiral/Wraps_Female_east.png` on `Naked_Female_east` as above. |
| Spiral | Fat | south | REFUSED | Bare lower flanks on both sides of the Fat belly. [813, 554, 6.4%] Path: redraw `Spiral/Wraps_Fat_south.png` on `Naked_Fat_south` as above. |
| Spiral | Fat | north | REFUSED | Bare right flank and lower sides of the Fat body. [2300, 1984, 18.1%] Path: redraw `Spiral/Wraps_Fat_north.png` on `Naked_Fat_north` as above. |
| Spiral | Fat | east | REFUSED | Bare front belly (viewer right); the wrap covers only the back half of the Fat side view. [3793, 2848, 30.7%] Path: redraw `Spiral/Wraps_Fat_east.png` on `Naked_Fat_east` as above. |
| Spiral | Hulk | south | REFUSED | Bare arms on both sides; the boxy wrap hangs 1760 px past the tapering Hulk outline at the lower corners. [785, 612, 6.5%] Path: redraw `Spiral/Wraps_Hulk_south.png` on `Naked_Hulk_south` as above. |
| Spiral | Hulk | north | REFUSED | Bare shoulders, flanks and feet on both sides; the wrap is narrower than the Hulk back. [2238, 1065, 21.7%] Path: redraw `Spiral/Wraps_Hulk_north.png` on `Naked_Hulk_north` as above. |
| Spiral | Hulk | east | REFUSED | Bare chest and front (viewer right) and back-bottom; 326 px of cloth past the back outline. [2227, 1256, 21.8%] Path: redraw `Spiral/Wraps_Hulk_east.png` on `Naked_Hulk_east` as above. |
| Spiral | Thin | south | PASS | (polish: 36 px of specks at the bottom corners) [36, 9, 1.2%] |
| Spiral | Thin | north | PASS | (polish: 7 px speck) [7, 7, 0.2%] |
| Spiral | Thin | east | REFUSED | Bare front strip down the whole body; cloth sits past the back outline (wrap offset backwards). [643, 640, 21.9%] Path: redraw `Spiral/Wraps_Thin_east.png` on `Naked_Thin_east` as above. |
| Banded | Male | south | REFUSED | Bare legs and feet in a band across the bottom; the wrap stops short of the Male body bottom. [1340, 1336, 22.3%] Path: redraw `Banded/Wraps_Male_south.png` on `Naked_Male_south` as above. |
| Banded | Male | north | REFUSED | Bare right shoulder wedge (about 10 x 28 px at 384 px), visible at sheet scale. [215, 179, 3.6%] Path: redraw `Banded/Wraps_Male_north.png` on `Naked_Male_north` as above. |
| Banded | Male | east | REFUSED | Bare front strip from chest to hip (viewer right). [798, 744, 17.9%] Path: redraw `Banded/Wraps_Male_east.png` on `Naked_Male_east` as above. |
| Banded | Female | south | REFUSED | Bare right hip (viewer right). [561, 561, 9.0%] Path: redraw `Banded/Wraps_Female_south.png` on `Naked_Female_south` as above. |
| Banded | Female | north | REFUSED | Bare right hip and flank (viewer right). [935, 935, 14.9%] Path: redraw `Banded/Wraps_Female_north.png` on `Naked_Female_north` as above. |
| Banded | Female | east | REFUSED | Bare back and buttock (viewer left); 398 px of cloth past the front outline (wrap offset forward). [2011, 1982, 35.9%] Path: redraw `Banded/Wraps_Female_east.png` on `Naked_Female_east` as above. |
| Banded | Fat | south | REFUSED | Bare right flank (viewer right) of the Fat belly. [1973, 1838, 15.5%] Path: redraw `Banded/Wraps_Fat_south.png` on `Naked_Fat_south` as above. |
| Banded | Fat | north | REFUSED | Bare flanks on both sides of the Fat back. [2448, 2079, 19.3%] Path: redraw `Banded/Wraps_Fat_north.png` on `Naked_Fat_north` as above. |
| Banded | Fat | east | REFUSED | Bare front belly and back; the wrap is a narrow column in the middle of the Fat side view. [4268, 2926, 34.5%] Path: redraw `Banded/Wraps_Fat_east.png` on `Naked_Fat_east` as above. |
| Banded | Hulk | south | REFUSED | Wrap offset left: 1332 px of cloth past the left outline while the right flank shows bare. [2010, 1808, 16.6%] Path: redraw `Banded/Wraps_Hulk_south.png` on `Naked_Hulk_south` as above. |
| Banded | Hulk | north | REFUSED | Wrap is a rectangle wider than the tapering Hulk body: 2265 px of cloth hang in the air outside the body outline at both lower corners and the shoulders (skin only 1%); reads as a box drawn beside the body, not on it. [101, 74, 1.0%] Path: redraw `Banded/Wraps_Hulk_north.png` on `Naked_Hulk_north` as above. |
| Banded | Hulk | east | REFUSED | Bare chest and front (viewer right); 511 px of cloth past the back outline. [2029, 1404, 19.8%] Path: redraw `Banded/Wraps_Hulk_east.png` on `Naked_Hulk_east` as above. |
| Banded | Thin | south | REFUSED | Bare right strip (viewer right) down the body; wrap offset left. [651, 651, 20.9%] Path: redraw `Banded/Wraps_Thin_south.png` on `Naked_Thin_south` as above. |
| Banded | Thin | north | REFUSED | Bare right strip (viewer right) down the body. [461, 461, 14.8%] Path: redraw `Banded/Wraps_Thin_north.png` on `Naked_Thin_north` as above. |
| Banded | Thin | east | REFUSED | Bare front strip down the body. [690, 612, 23.5%] Path: redraw `Banded/Wraps_Thin_east.png` on `Naked_Thin_east` as above. |
| Segmented | Male | south | REFUSED | Bare legs and feet in a band across the bottom and at the sides; the wrap ends above the feet. [1683, 1683, 28.1%] Path: redraw `Segmented/Wraps_Male_south.png` on `Naked_Male_south` as above. |
| Segmented | Male | north | REFUSED | Bare legs and feet in a band across the bottom and at the sides. [1702, 1543, 28.5%] Path: redraw `Segmented/Wraps_Male_north.png` on `Naked_Male_north` as above. |
| Segmented | Male | east | PASS | (polish: 616 px of cloth past the outline at the cape flare and the back hip) [0, 0, 0.0%] |
| Segmented | Female | south | REFUSED | Bare ring around the hips and feet at the bottom. [933, 931, 14.9%] Path: redraw `Segmented/Wraps_Female_south.png` on `Naked_Female_south` as above. |
| Segmented | Female | north | REFUSED | Bare ring around the hips and feet at the bottom. [707, 706, 11.3%] Path: redraw `Segmented/Wraps_Female_north.png` on `Naked_Female_north` as above. |
| Segmented | Female | east | REFUSED | Bare back and buttock (viewer left). [533, 398, 9.5%] Path: redraw `Segmented/Wraps_Female_east.png` on `Naked_Female_east` as above. |
| Segmented | Fat | south | REFUSED | Bare flanks on both sides of the Fat belly. [2247, 1827, 17.7%] Path: redraw `Segmented/Wraps_Fat_south.png` on `Naked_Fat_south` as above. |
| Segmented | Fat | north | REFUSED | Bare right flank (viewer right). [1307, 1182, 10.3%] Path: redraw `Segmented/Wraps_Fat_north.png` on `Naked_Fat_north` as above. |
| Segmented | Fat | east | REFUSED | Bare front belly (viewer right). [3012, 2456, 24.3%] Path: redraw `Segmented/Wraps_Fat_east.png` on `Naked_Fat_east` as above. |
| Segmented | Hulk | south | REFUSED | Bare legs and feet in a band across the bottom, bare arms at the sides; 859 px of cloth past the outline at the shoulders. [2331, 1817, 19.2%] Path: redraw `Segmented/Wraps_Hulk_south.png` on `Naked_Hulk_south` as above. |
| Segmented | Hulk | north | REFUSED | Bare legs and feet in a band across the bottom. [2510, 2034, 24.3%] Path: redraw `Segmented/Wraps_Hulk_north.png` on `Naked_Hulk_north` as above. |
| Segmented | Hulk | east | REFUSED | Bare back and legs (viewer left and bottom); 1898 px of cloth past the front outline (wrap offset forward). [2020, 2020, 19.8%] Path: redraw `Segmented/Wraps_Hulk_east.png` on `Naked_Hulk_east` as above. |
| Segmented | Thin | south | REFUSED | Wrap ends at mid-body: the lower half (legs, feet) is bare. [1669, 1669, 53.6%] Path: redraw `Segmented/Wraps_Thin_south.png` on `Naked_Thin_south` as above. |
| Segmented | Thin | north | REFUSED | Wrap ends at mid-body: the lower half (legs, feet) is bare. [1488, 1488, 47.7%] Path: redraw `Segmented/Wraps_Thin_north.png` on `Naked_Thin_north` as above. |
| Segmented | Thin | east | REFUSED | Wrap ends at mid-body and sits back: the lower half and front are bare. [1424, 1424, 48.4%] Path: redraw `Segmented/Wraps_Thin_east.png` on `Naked_Thin_east` as above. |
| Draped | Male | south | PASS | (polish: 161 px of skin specks between the hem teeth) [161, 69, 2.7%] |
| Draped | Male | north | REFUSED | Bare legs and feet in a band below the ragged hem. [1275, 979, 21.3%] Path: redraw `Draped/Wraps_Male_north.png` on `Naked_Male_north` as above. |
| Draped | Male | east | PASS | (polish: 130 px notch at the front chest under the chin) [142, 130, 3.2%] |
| Draped | Female | south | REFUSED | Bare hips on both sides and skin below the hem; 6.0% of the body below the neck shows, in patches. [375, 82, 6.0%] Path: redraw `Draped/Wraps_Female_south.png` on `Naked_Female_south` as above. |
| Draped | Female | north | PASS | (polish: 277 px (4.4%) at the right waist and between the hem teeth) [277, 93, 4.4%] |
| Draped | Female | east | REFUSED | Bare back (viewer left); 397 px of cloth past the front outline. [582, 223, 10.4%] Path: redraw `Draped/Wraps_Female_east.png` on `Naked_Female_east` as above. |
| Draped | Fat | south | REFUSED | Bare left flank (viewer left) of the Fat belly. [929, 442, 7.3%] Path: redraw `Draped/Wraps_Fat_south.png` on `Naked_Fat_south` as above. |
| Draped | Fat | north | REFUSED | Bare flanks and bottom of the Fat back. [3065, 2236, 24.2%] Path: redraw `Draped/Wraps_Fat_north.png` on `Naked_Fat_north` as above. |
| Draped | Fat | east | REFUSED | Bare front belly (viewer right). [4383, 2975, 35.4%] Path: redraw `Draped/Wraps_Fat_east.png` on `Naked_Fat_east` as above. |
| Draped | Hulk | south | REFUSED | Bare lower half (legs, feet) and skin through cracks across the torso. [4514, 4401, 37.2%] Path: redraw `Draped/Wraps_Hulk_south.png` on `Naked_Hulk_south` as above. |
| Draped | Hulk | north | REFUSED | Bare legs and feet in a band below the hem. [3165, 2255, 30.6%] Path: redraw `Draped/Wraps_Hulk_north.png` on `Naked_Hulk_north` as above. |
| Draped | Hulk | east | REFUSED | Bare back of the legs (viewer left, bottom); 938 px of cloth past the outline. [688, 328, 6.7%] Path: redraw `Draped/Wraps_Hulk_east.png` on `Naked_Hulk_east` as above. |
| Draped | Thin | south | REFUSED | Bare lower body (legs, feet) below the hem. [1063, 1014, 34.1%] Path: redraw `Draped/Wraps_Thin_south.png` on `Naked_Thin_south` as above. |
| Draped | Thin | north | REFUSED | Bare lower body (legs, feet) below the hem. [553, 525, 17.7%] Path: redraw `Draped/Wraps_Thin_north.png` on `Naked_Thin_north` as above. |
| Draped | Thin | east | REFUSED | Bare front strip; 493 px of cloth past the back outline. [793, 777, 27.0%] Path: redraw `Draped/Wraps_Thin_east.png` on `Naked_Thin_east` as above. |

## Verdict per style

- **Spiral: REFUSED**, 11 of 15 cells. It passes only Male north, Male east, Thin south and Thin north. The wrap is drawn narrower than the Female, Fat and Hulk bodies, and in the east facings it is set back from the front. The Hulk south is a box wider than the body at the bottom.
- **Banded: REFUSED**, 15 of 15 cells. It fails every cell. It is offset sideways on Hulk south and Thin south, a box off the body on Hulk north, short of the feet on Male south, and a narrow column on every Fat and Female view.
- **Segmented: REFUSED**, 14 of 15 cells. It passes only Male east. The wrap ends above the feet on Male, Female and Hulk, and at mid-body on Thin (47-54% of the Thin body bare). It is narrower than the Fat body.
- **Draped: REFUSED**, 12 of 15 cells. It passes Male south, Male east and Female north. The ragged hem stops above the legs on Male north, Hulk and Thin. The Hulk south shows skin through cracks across the torso. It is narrower than the Fat body.

## Overall verdict: REFUSED

52 of 60 cells are REFUSED and 8 pass. No style meets the bar on any body type other than Male in some facings, and Thin in Spiral south and north. The fault is the same in all four styles: the per-body-type textures are not drawn to the silhouette of the body type that they belong to. The Female, Fat and Hulk views and every east view show the most bare body. This is a broken promise (Rule 1, first reason), not polish: bare body shows where an OnSkin full-body wrap says cloth is, at colonist-bar scale.

**The criterion (assessment): sound and attainable.** Vanilla full-body apparel is drawn per body type to fit the silhouette, and the Segmented Male east cell already meets the bar. One note for the owner's design: if Draped's ragged hem is meant to show the shins, its coverage (legs, feet) and its picture disagree. Either the hem is lowered, or the bar accepts the legs below the hem on Draped. The cell verdicts above hold the coverage as written.
West was not given; it mirrors east. The 32 px play-zoom copy was not given; at that zoom the large patches (Fat east, Thin Segmented, Hulk Draped) still read as two-tone bodies.

## Polish (blocks nothing)

- Spiral Male north: 131 px sliver at the right shoulder.
- Spiral Male east: 88 px notch at the front chest; 252 px cloth band past the back outline.
- Spiral Thin south: 36 px of specks at the bottom corners.
- Spiral Thin north: 7 px speck.
- Segmented Male east: 616 px of cloth past the outline at the cape flare and the back hip.
- Draped Male south: 161 px of skin specks between the hem teeth.
- Draped Male east: 130 px notch at the front chest under the chin.
- Draped Female north: 277 px (4.4%) at the right waist and between the hem teeth.
- Draped Hulk south: thin bright crack lines inside the cloth read as a light web; this is tied to the REFUSED skin-through-cracks issue, so fix it in the same redraw.
