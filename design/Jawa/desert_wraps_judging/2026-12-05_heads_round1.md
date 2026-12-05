# Judge: devolved nomad heads (Pot, Ridged), in-game render, 2026-12-05

Judge: fresh blind art judge (claude-opus-5-5); did not make the art; changed nothing in the repo.
Brief: design/RimMandrake/art_judge_brief.md (C1, C2, C4, F1) and the bar in the launch brief:
> "A pawn with this head reads in every facing as one coherent head of a desert nomad people: the head sits on the neck, faces the way the pawn faces, and nothing that the game draws on the head (eyes, beard) lands in a place that breaks the face."

Evidence: sheet_heads.png, sheet_heads_with_beard.png, the 384 px single renders, and bare_Male/bare_Female for the vanilla comparison.
Zoomed crops (2x of render box x100-300, y40-240): judge_heads_crops/zoom_pot.png, zoom_ridged.png, zoom_vanilla.png, zoom_pot_beard.png.
Def: DesertWraps_DevolvedNomadHeads.xml sets no `eyeOffsetEastWest`, `beardOffset` or `beardOffsetXEast` (vanilla Core HeadTypeDefs use all three), so gene eyes and beards land at the vanilla anchors.

Root cause of every refusal: the south and east textures have their own painted dark dot eyes. Genes Expanded Eyes (a hard dependency) draws a second pair of eyes at the vanilla anchor, which is not where the painted eyes are. Pixel positions are measured on the 384 px renders.

| Head | Facing | Verdict | Flaw (one line) | Path to pass |
|---|---|---|---|---|
| Male Pot | south | REFUSED | Four eyes: the painted dark dots at render y~134 and the orange gene eyes about 13 px below them, stacked. | Use one pair of eyes. Either remove the painted dots from HeadPot_south.png so the gene eyes are the eyes, or repaint the dots at the gene-eye anchor so the two coincide (as vanilla heads do). Re-render. |
| Male Pot | north | PASS | Back of the head, no face, seated on the neck. | none |
| Male Pot | east | REFUSED | Two eyes in profile: the painted dot at (219,131), and the gene eye at (231,152) sits on the front outline, half outside the head. | Set `eyeOffsetEastWest` on the Pot HeadTypeDefs so the gene eye lands inside the profile at the painted-eye spot (about 12 px back and 20 px up at 384 px render), or drop the painted dot from HeadPot_east.png and put the gene eye inside the face. |
| Female Pot | south | REFUSED | The same four-eye stack as Male Pot south (the same texture). | Same fix as Male Pot south. |
| Female Pot | north | PASS | Clean back of the head on the neck. | none |
| Female Pot | east | REFUSED | The same as Male Pot east: the gene eye straddles the front edge, below the painted dot. | Same fix as Male Pot east. |
| Male Ridged | south | REFUSED | The painted dark dots peek out just above the pink gene eyes (about 8 px apart), so each eye reads as doubled. | Remove the painted dots from HeadRidged_south.png, or align them with the gene-eye anchor. |
| Male Ridged | north | PASS | Domed back with the brow ridge band, no face, on the neck. | none |
| Male Ridged | east | REFUSED | The painted eye sits under the brow at (230,119). The gene eye is about 25 px lower at mouth level, where it reads as a pink mouth spot: two eyes, one in the wrong place. | Set `eyeOffsetEastWest` on the Ridged defs so the gene eye lands under the brow, and drop or align the painted dot in HeadRidged_east.png. |
| Female Ridged | south | REFUSED | The same doubled-eye stack as Male Ridged south (the same texture). | Same fix as Male Ridged south. |
| Female Ridged | north | PASS | Clean back of the head on the neck. | none |
| Female Ridged | east | REFUSED | The same as Male Ridged east: the blue gene eye sits at mouth level below the painted eye. | Same fix as Male Ridged east. |

All 12 cells pass the seating and facing parts of the bar. Every head sits on its neck, every east view faces east, and every north view shows no face. The refusals come only from the "eyes land in a place that breaks the face" clause.

**Beards:**
- **Pot south: PASS.** VanDyke and Circle sit on the jaw.
- **Pot east: REFUSED.** The Circle beard (Female Pot) floats as a hook in front of and below the chin, mostly outside the face. The VanDyke beard (Male Pot) juts forward past the face, and its sideburn sits mid-cheek. Path to pass: set `beardOffsetXEast` (and `beardOffset` if needed) on the Pot defs so the beard sits back on the jaw, then re-render east.
- **Ridged: UNSURE, not given.** The manifest shows that both Ridged "with beard" pawns had NoBeard, so no beard render exists for Ridged. A re-render with a beard is owed.

**Overall:**
- **Pot: REFUSED.** South and east fail on doubled eyes, east also fails on the beard, and north passes. The shape itself reads as a blunt bucket head of one people.
- **Ridged: REFUSED.** South and east fail on doubled eyes, north passes, and the beard is unjudged. The shape reads as a domed, brow-ridged skull.

The criterion is sound and attainable. The fix is a def offset plus a texture edit, with no redesign of either shape.
The refusals are owed to the maker. Per the launch brief, I changed nothing in the repo.

## Polish (blocks nothing)
- On pale skins the head renders a greyer mauve, clearly darker than the neck, so it reads a little like a mask on the body. On dark skins the match is closer.
- Pot north: the dark shading band at the base of the head reads a little like a cast shadow.
- West was not rendered. It is assumed to mirror east.
