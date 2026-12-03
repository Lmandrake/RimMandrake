# Alien facial animation

- **Name:** Alien facial animation
- **Kind:** capability for a mod that does not exist yet
- **Gets:** the player sees the painted alien heads blink, look and speak in a way that fits each species, the inhuman faces most of all.
- **Added:** 2026-12-02
- **From ticket:** none. His words are on `SPECIES_HEADS_REDRAW_GREY_FOR_TINT` (ledger event of 2026-12-03 05:48Z).
- **Code:** none for animation. Measured 2026-12-02 with `grep -rIl -i 'FacialAnimation' src --include=*.xml --include=*.cs`: the only code is the opposite of this concept. `src/RimStarWars/StarWarsRaces/Defs/Misc/RSW_FacialAnimationOptOut.xml` and `src/RimStarWars/StarWarsRaces/Source/RSW_FacialAnimationOptOut.cs` switch the Facial Animation mod off for our species heads. `src/RimStarWars/StarWarsPatches/Patches/HuttEyes_RestoreRenderNodes.xml` and `src/RimMandrake/MandrakePatches/Patches/HeadSetForFA_Revive.xml` also name the Facial Animation mod.
- **Last offered:** never
- **His answer:** none yet

## His words

2026-12-02, about 9:48 PM PST (ledger: `SPECIES_HEADS_REDRAW_GREY_FOR_TINT`, 2026-12-03 05:48Z), after a judge ruled
that seven redrawn species head sets can be installed:

> "I would very much like to see these head art items. This is unexplored territory and will likely involve some
> intricacies as we must also align various animated aspects of the head to make the strange alien heads look right.
> But the results could be STUNNING, so it's worth it for sure. Especially for the really inhuman faces. There's an
> entire effort we haven't yet much undertaken to extend the facial animation to the aliens in a believable manner."

2026-12-02, about 9:50 PM PST (ledger: `SPECIES_HEADS_REDRAW_GREY_FOR_TINT`), after he saw the judge's comparison
sheets of the redrawn heads:

> "Ok. We can play with this, but putting eyes on their in detail is uncertain. We will need to conduct experiments to
> see what it looks like, especially wrt facial animation, ok? Perhaps we should pause that item until we can give it
> more attention. It's not really one of our active mods anyway..."

On those words the Conductor paused the species head redraw: `./pipe off item:SPECIES_HEADS_REDRAW_GREY_FOR_TINT`
(control act ct_000571), with its live run stopped at an easy spot (ct_000570). The judge's seven INSTALL rulings stay
on that item for the day it starts again.

## The experiments come first

He asks for experiments before more head art is made: what does a head look like in the game with its eyes painted in
detail, and what does it look like with facial animation? A design of this concept starts with those experiments, on a
few heads, and the inhuman ones among them. The result decides whether the eyes stay in the head picture.

## What is known today

- **The heads are painted whole.** The species head redraw (`SPECIES_HEADS_REDRAW_GREY_FOR_TINT`) paints each head in
  greyscale, with the eyes, the mouth and the skin markings in the picture. The game tints the skin with the pawn's
  skin colour. 28 head sets are in that redraw. On 2026-12-02, 20 were installed, and a judge ruled INSTALL on seven
  more (the note `JUDGE RULINGS ON SEVEN HEAD SETS` on that item).
- **The Facial Animation mod is switched off for our species.** If it were on, its human eyes and mouth would draw
  over every painted head. The switch ships in our mod (item `FACE_OPTOUT_REPAIR_ONLY_AT_HOME`, built at
  `dd394d076b96`). So a painted alien head does not blink or speak today.
- **The design of 2026-10-21** is `design/RimStarWars/face_art_reassessment_2026-10-21.md`. Its section 7 covers hair,
  beards and Facial Animation. Its section 5 covers the species with eyes outside the skull (Rakata, with eye stalks).
  The open design item is `FACE_ART_DESIGN_ALIGNING_EARS_AND_HELMETS` ("Re-assess all alien and human face art: design
  only, no work order").
- **Attachments already move apart from the head.** The Togruta montrals are a separate render node
  (`RSW_TogrutaMontrals`) that draws over the head. Some species have eye attachments (`RSW_Eyes_HugeRed`,
  `RSW_Eyes_Big`) and beard attachments (`RSW_Beard_chintendril`, `chinspines`, `fishmouth`).

## The intricacies that he named, with what the head redraw found

- **The animated parts must line up with a head that is not human.** The Gungan's eyes are on stalks above the skull,
  and its mouth is a long bill. The Rakata's eyes stand outside the skull width. A human blink or mouth drawn at the
  human place is wrong on these heads.
- **Each facing needs its own answer.** The judge of 2026-12-02 wrote that the Gungan front view is squat, because the
  bill points at the viewer. The side view carries the species. A mouth animation must work in both.
- **The eyes and mouth are baked into the head picture.** An animated eye or mouth needs that part of the picture to
  be a separate layer, or a set of frames of the whole head. The redraw of today makes neither.
- **The face is painted finer than the skull.** The judge named this as polish on every Togruta round. An animated
  layer drawn by a different hand would show the same seam more strongly.
- **The head canvas ends a short way below the chin.** Twi'lek and Gungan head-tails hang only about a quarter of a
  head below the chin today. A part that swings or hangs needs a larger drawn area first. The same limit holds the
  Togruta montrals shorter than canon (0.40 head heights above the crown; canon is about two thirds).

## Not decided

Everything. Nobody has designed this. Open questions that a design would answer first:

- Is the animation ours (frames or layers of our own heads), or an extension of the Facial Animation mod to our heads?
- Which species come first? He named the really inhuman faces.
- Which movements matter at play zoom: a blink, a look direction, speech, an expression for mood or pain?
- Does each head variant need its own animated parts, or does one set serve a species?

## Where to look at the heads

The judge's comparison sheets of 2026-12-02 (the art in the game, every redraw round, three facings, canon beside):
`D:\ClaudeWork\rimmandrake\showings\species_heads_20261202\` on Archmagi. That folder is a copy for looking, not a
record: the art itself is in the art ledger and in the mod's Textures folder.

## Offers
