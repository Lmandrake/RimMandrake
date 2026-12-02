# Judge verdict v4: RSW_CarbonFreezingPress_north.png

Judge: a new blind judge (claude-opus-5-5), 2026-12-02. This judge did not make the art.
Picture: /mnt/d/ClaudeWork/scratch/carbon_art/out/RSW_CarbonFreezingPress_north.png (512x512 RGBA, drawSize 3, 2x2).
References: the _south and _east files in the same folder (they already passed and were not judged again).
Rules applied: design/RimMandrake/art_judge_brief.md (C2, C3, D3, D4), building_camera_perspective.md (ellipse 0.56, band 0.48-0.64),
generating-rimworld-sprites/SKILL.md "No lit light in permanent object art", standing_rulings.md "The judge refuses flaws, not polish".
Evidence images: /mnt/d/ClaudeWork/scratch/carbon_art/judge_v4/ (sen.png, north_crop.png, south_crop.png, leftside.png).

## Verdict: PASS (KEEP)

1. Top ellipse of the chamber (C3). PASS.
   - Measured on the ring by luminance profiles, not on the plinth. Outer outline top y=146/147. Front edge of the ring's
     top face y=267 (columns 236, 256, 276). Outer outline left x=154 and right x=357 at the widest rows (206 and 216).
   - Ratio: 121/203 = 0.60. The inner rim is (256-163)/(339-173) = 0.56. Both are inside the 0.48-0.64 band.
     The top face is visible and it is the brightest surface.
2. Plinth and chamber against south (C2, D3). PASS.
   - Plinth: top outline y 123 (north) and 124 (south). Front-top edge y 346 in both. Base y 427 in both.
     x 82 (north) and 83 (south) to 429 in both.
   - Ring rows and columns are the same in both views: top 146/147, front edge 266/267, sides 154/357. The base step
     ends at about y 316 in both.
   - Footprint: drawSize 3 puts the footprint at y 85-427. The highest pixel is y 95 (the top of the console). Nothing
     overflows and nothing floats.
3. Parts turned half a turn (C2). PASS.
   - The console sits centred on the far edge (x about 190-320). Its width matches south (about 134 px). Its top is 28 px
     above the plinth's back edge (south: 30 px above the front edge).
   - The console shows its back: a plain plate with 4 bolts. It shows no screens or toggles. That is correct for a rear view.
   - Both double coolant pipe runs leave the chamber's left and right sides. They run outward, then north along the
     plinth top, then inward along the far edge. They enter the bottom corners of the console. Both runs reach the
     console at the far edge.
   - The four corner clamps, the chamber band, the base step, the platen disc and the two inner pistons on the far
     inner wall are all present. Each one is consistent with a symmetric chamber turned half a turn.
     Nothing is added. Nothing is missing.
4. No lit light. PASS.
   - No screen, lamp or glow is drawn. Pixels with saturation above 0.35 at value above 0.3: 0.
   - All pixels with value above 0.9 (370) are neutral white (mean rgb 0.92/0.92/0.93), as specular highlights on the
     pipes and the rim.
   - Real alpha (D4): no backdrop, halo or cast shadow.

## Polish (blocks nothing, files no ticket)
- In south, each pipe joins the chamber at the foot of the rear clamp (y about 205). A strict half turn would put that
  joint at the foot of the front clamp in north. North joins the chamber's side wall between the clamps
  (y about 225). The join is still on the chamber's side, and at play zoom no one can tell the difference.
- North has one pipe coupling on each run. South has two or three. Only the detail differs.
