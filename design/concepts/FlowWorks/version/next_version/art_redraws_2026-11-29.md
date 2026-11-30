# FlowWorks art redraws by his notes on his picks, 2026-11-29

Item `RIMMANDRAKE_REDRAW_FLOWWORKS_ART_BY_HIS_NOTES_ON_PICKS`. Nothing here is installed. His look at the pick images decides each
redraw. A second run (`RIMMANDRAKE_INSTALL_FLOWWORKS_ART_PICKS_HE_GAVE_PLAIN_SWAPS`) installs his other picks.

- Pictures, scripts and the sheet files: `src/RimMandrake/FlowWorks/art_source/NextArt_2026-11-29/redraw_his_notes/`
  (`redraw.py gen | build | judge | sheet`; `judge_redraw.py`). The sheet files: `flowworks_redraw_his_notes.question.json`
  and `flowworks_redraw_his_notes.references.json`, with `pick_labels.json`.
- Pick images: `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261129\pick_redraw\`, three images
  (`flowworks_redraw_his_notes_pick_1.png` to `_pick_3.png`). Each row shows his pick ("your pick, before") or what ships,
  then each redraw. The steel and drawbridge rows also hold a 2x close-up, labelled "not an option", because the change
  is too small to see at sheet scale.
- The judge: GPT through `gpt_consult.py` (`judge.py` of this art run), a model that drew none of these pictures. It
  judged against his words, his pick, `design/RimMandrake/art_judge_brief.md` and, for the reel, his photo. Verdict
  records: `infrastructure/state/delegated/2026-11-29/flowworks_next_art_redraw_<steel|sign|reel|gate>.json`. Raw answers:
  `src/RimMandrake/FlowWorks/art_source/NextArt_2026-11-29/judge_raw/gpt_redraw_*.txt`.

## 1. Steel bridge railings: his three picks

His words: "Steel bridge: fence should not "lean away" from the bridge in both directions, but "lean away" to the north
and "lean over" to the south, like other game perspectives, and should be over walking pawns on the bridge (from the
south only of course). Scrapper: A welded scrap pipe fence; Industrial: B gunmetal posts. Steel bridge Futuristic: B the
same thin cables plus stays fanned."

What changed: before the redraw, the game drew the railing edge texture on each open deck edge, turned by the edge's
rotation. So the south railing was the north strip turned 180 degrees: it stood upside down and leaned away from the
deck. In the redraw, the south railing is the same strip upright, not turned. Its foot is on the south deck edge, and it
rises towards the north over the deck. It is its own layer, drawn after the pawn, so it covers the lower body of a pawn
on the deck. The north railing, the cables, the stays and the towers are his picks, unchanged. The redraw differs from
his pick only in the south railing band (measured: no other pixel differs). Vanilla's metal fence atlas
(`Fence_Atlas_Metal`) also draws an east-west run upright on every side of a cell, which is his rule.

| look | offered picture | north layer | south layer (draws over pawns) |
|---|---|---|---|
| Scrapper A | `redraw_his_notes/steel_Scrapper_A_lean_over.png` | `steel_Scrapper_A_rail_north.png` | `steel_Scrapper_A_rail_south_over.png` |
| Industrial B | `redraw_his_notes/steel_Industrial_B_lean_over.png` | `steel_Industrial_B_rail_north.png` | `steel_Industrial_B_rail_south_over.png` |
| Futuristic B | `redraw_his_notes/steel_Futuristic_B_lean_over.png` | `steel_Futuristic_B_rail_north.png` | `steel_Futuristic_B_rail_south_over.png` |

The judge (one round): KEEP on all three, at full size and at play zoom. Its pick is Industrial B, where the overlap reads
most clearly. Polish remarks: the Futuristic overlap is subtler than the Industrial one, and the Scrapper pipe fittings
become faint at play zoom. Removed: none.

For the install run: today `Building_SuspensionRailing.Print` turns one edge texture by `Rot4.AsAngle`. To match these
pictures, the south edge must use the south layer unturned, at an altitude above pawns. That is a C# change, not only a
texture swap. Modern keeps what ships.

Pick image: `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261129\pick_redraw\flowworks_redraw_his_notes_pick_1.png`.

## 2. The sign over a body under tar

His words: "Sign over a body option A, though it should likely be more generic so we can use it for animals too."

What changed: three Codex `$imagegen` edits of his pick A's own drawing (`g9_11_raw/corpse_A_hump.png`). Each one keeps
the same glossy tar hump, the material and the light. None has a human length, outline, head or limbs. Each picture is
shown in the scene that he saw: a 4 x 3 cell tar pool, with the living sign as it ships on the left.

| mark | offered picture | sprite |
|---|---|---|
| A | `redraw_his_notes/sign_A1_low_mound.png`: a short, rounded, slightly lopsided mound | `sign_A1_low_mound_sprite.png` |
| B | `redraw_his_notes/sign_A2_lumpy.png`: an irregular hump of two or three soft lumps | `sign_A2_lumpy_sprite.png` |
| C | `redraw_his_notes/sign_A3_ridge.png`: a shorter, broader uneven ridge | `sign_A3_ridge_sprite.png` |

The judge (one round): KEEP on all three. No anatomy or froth was seen, and each sign reads at play zoom. Its pick is A,
the compact single hump. Polish remark: C's thin profile makes the buried mass less plain than A. Removed: none.

Pick image: `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261129\pick_redraw\flowworks_redraw_his_notes_pick_2.png`.

## 3. The Modern hose reel

His words: "wrt the hose+reel combo, NO the modern hose should be the tan of modern firehoses, and the reel should be
changed accordingly. Here's an actual image from a fire truck: [Image #1]." The photo is
`src/RimMandrake/FlowWorks/art_source/NextArt_2026-11-29/owner_reference/firetruck_hose_reel_owner_2026-11-29.png`.

What changed: every picture of the shipped Modern reel is recoloured, with the same shapes. That is six reel pictures
(side, north and south; deployed, and hooked to a pump) and both laid strands, so every facing agrees. The red hose on
the drum and the laid hose both became tan, with the weave and shading kept. As in the photo, the flanges (the side
plates and the end discs) became fire-engine red, and the frame, stand and pipes became bright metal. In the two south
pictures, the outlet coupling showed its dark open bore while the pipe lies along the ground (brief rule C6, "bent up").
The coupling now ends closed, seen from above. The bore fault is in the shipped pictures as well. Each version's full set
of textures is in `redraw_his_notes/reel_<A|C>_textures/`.

| mark | offered picture | what it is | median laid-hose colour |
|---|---|---|---|
| A | `redraw_his_notes/reel_A.png` | the tan of his photo, a pale linen tan | (202, 195, 180) |
| C | `redraw_his_notes/reel_C.png` | a warmer, browner tan | (194, 167, 124) |

Does the tan differ from what ships? Yes. The laid hose that ships now is a yellow beige, median (189, 179, 152). Tan A,
the photo's hose, is lighter and greyer: nearly off-white linen. Tan C is browner and more saturated. Neither one equals
the shipped beige, and the drum hose now matches the laid hose in both versions.

The judge (three rounds):
- Round 1: reel B was REDO, and B is removed. B painted the whole reel red, but his photo shows red flanges on bright
  metal (E4). Its redo brief was version A, so B was not drawn again. A and C were UNSURE only because I had not attached
  the true-scale panel beside a vanilla human. That fault of form was repaired.
- Round 2: A and C were REDO on C6, the open bore in the two south views. The fault was fixed as above.
- Round 3: A and C are KEEP. The judge's pick is C, whose hose reads more clearly as tan at play zoom. Polish remark: A
  approaches ivory, which fits the washed-out fabric in the photo.

Pick image: `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261129\pick_redraw\flowworks_redraw_his_notes_pick_2.png`.

## 4. The steel drawbridge, Modern look

His words: "Drawbridge: All option A's shown for each 4 styles approved and preferred, though Modern option A should be
closely examined where its gate sits wrt the bridge itself... something isn't right there. I think it's missing a
vertical support pole?"

What differs. The hinge frame of the drawbridge has two upright posts and a crossbar. The game cuts each post from a
narrow centre strip of the look's open-gate east picture (`RM_DrawbridgeGate_Open_<Look>_east`). In Scrapper, Industrial
and Futuristic, that picture is one upright post seen from the side, so the strip is a solid post. In Modern, that
picture is the whole gate seen from the front: two legs and a lintel with a chain hoist, and pale concrete feet. Its art
pipeline job record (dated 2026-10-20) asked for "two posts joined by a lintel". So the centre strip falls in the empty space
between the arch's legs. The north post draws as a hollow pale outline, and the south post, below the leaf, does not
draw at all. He is right: a vertical support pole is missing, with the leaf lowered and raised. Modern's closed-gate east
picture is already the correct single blue-grey post, and only the open one is wrong.

What changed: the Modern open-gate east picture is replaced. A: the Modern look's own closed-gate east post. B: the
side-view post that the art pipeline drew for the open Modern gate on 2026-10-21 (`rd1a`), recoloured from the look's
earlier red to the shipped blue-grey. B has a pulley cap like the open frame's pulley heads. Both are shown before and
after, in the scene that he saw, with a 2x close-up of the hinge.

| mark | offered picture | the new east picture |
|---|---|---|
| before | `redraw_his_notes/gate_Modern_A_before.png` (his pick) | `RM_DrawbridgeGate_Open_Modern_east.png` as it ships |
| A | `redraw_his_notes/gate_Modern_A_after.png` | `redraw_his_notes/RM_DrawbridgeGate_Open_Modern_east.png` |
| B | `redraw_his_notes/gate_Modern_B_after.png` | `redraw_his_notes/RM_DrawbridgeGate_Open_Modern_east_B.png` |

The four looks' east pictures side by side: `redraw_his_notes/gate_east_pictures_compared.png`.

The judge (one round): KEEP on A and B. Both have two solid upright posts, with the leaf hinged between them in both
positions. Its pick is A, whose broader near post shows the repaired support most clearly. Removed: none.

Pick image: `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261129\pick_redraw\flowworks_redraw_his_notes_pick_3.png`.

## Minor notes

- `pick_image.py` sorts every tile marked "now" first, so a close-up tile stands between "your pick, before" and the
  redraw. Each close-up is labelled "not an option".
