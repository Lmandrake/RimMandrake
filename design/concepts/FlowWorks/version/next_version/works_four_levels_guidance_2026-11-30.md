# The four works of FlowWorks: his guidance for the four levels (2026-11-30)

His verdict on the method image of the tar refinery
(`D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261129\pick_redraw\flowworks_tar_refinery_one_machine_three_states.png`),
typed at about 6:30 AM PST 2026-11-30. The verdict is NO. The four levels are Wrecked, Kludged, Repaired and Pristine.
The four works are the Desal Plant, the Detox Works, the Pumping Station and the Tar Refinery.

## His words

> For the tar refinery: NO, the wrecked isn't wrecked enough, and that leaves little room for the Kludged to look Kludged
> and the repaired to look different than the pristine. I'm going to write you paragraphs to guide your four levels now.
> Also look at the art I was playing with in the original wrecked machine spec. It's not perfect, but it does show you
> the progression I was seeking. Each of the levels must immediately read loudly of their state, and NONE of them should
> pass for the Pristine version. (please feel free to modify and improve these guidance prompts to ensure the mod
> produces the best product)
>
> Wrecked: The device is ancient, scavenged, abused, and has clearly survived a devastating attack. Rusted, corroded,
> missing key parts, and utterly non-operational. It is a broken memory of what it once was, holding only enough of its
> original shape to inspire visions of what it could once have been.
>
> Kludged: The wrong hoses, pipes, plates, cables, computers, and other technology have been brought to bear to force the
> old machine back to life. It's wrong... very much wrong... for smelters, flames and smoke leak out of yet-unrepaired
> holes. Hoses leak, conveyor belts remain half-jammed and nonfunctional. But some functionality has returned enough to
> value the machine.
>
> Repaired: It's not what it was, but it's ressurection is complete. Wrong-colored metal patches seal over the old damage
> more-or-less competently. Insides are again inside, though clumsy extensions of once elegant shapes bulge out to
> contain the messy repairs that remain within. It reads immediately wrong still: "This is a device that was mended by
> those who do not understand it fully." Like a computer with a clamp still holding the case closed.

## What binds a redraw

- Each level reads loudly as its own state at one glance. None of Wrecked, Kludged or Repaired can pass for Pristine.
- Wrecked must be wrecked much further than the image of 2026-11-29, so that Kludged and Repaired have room.
- His earlier rule still stands: Wrecked, Kludged and Repaired are one machine, made from the pristine one, with wounds
  that agree across the facings.
- Read the art that he tried in the original wrecked machine spec first. It shows the progression that he sought. He
  says it is not perfect. The Conductor's reading of "the original wrecked machine spec" (not yet confirmed by him): the
  first WreckedMachines design (`src/RimMandrake/WreckedMachines/DESIGN.md`,
  `design/Jawa/wrecked_machines_resurrection.md`), whose art is the pilot smelter in three levels and four facings:
  `src/RimMandrake/WreckedMachines/Textures/WreckedMachines/Factories/AutomatedSmelter/Wrecked/`, `Kludged/` and
  `Repaired/`. The prompts that made the pictures are in
  `src/RimMandrake/WreckedMachines/art_source/AutomatedSmelter/briefs/`. The folder
  `design/specs/2026-11-26-wrecked-machines-fable` holds one ticket page and no art.
- What the smelter pictures show, and the tar refinery image of 2026-11-29 does not: each level changes the whole
  surface of the machine, not a few places on it. Wrecked is rust all over, with black holes through the shell and
  parts gone. Kludged is covered in wrong plates, straps, hoses and a bolted-on box, with fire in the gaps. Repaired
  still shows patches of the wrong colour over the old holes.
- He allows the guidance paragraphs to be improved for the best product. Keep his words here unchanged; write an
  improved prompt beside them, and say what changed.

## The redraw

Ticket: `RIMMANDRAKE_REDRAW_TAR_REFINERY_FOUR_LEVELS_EACH_READS_LOUDLY`.

## His verdict on the four-levels image (typed about 8:05 AM PST 2026-11-30): a refine round, then the rotations

The image: `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261130\pick\flowworks_tar_refinery_four_levels.png`
(result page `art_tar_refinery_four_levels_2026-11-30.md` beside this file).

> For tar refinery, MUCH closer artwork. You're using clamps really wrong, they look terrible: C-clamps that aren't
> clamping anything but just adhered to the outside flat, or even half-clamps for no reason. The tied-together cloth
> fasteners are excellent. We will need to think about leaving light/smoke/flame in the graphics themselves vs.
> animating them as a layer on top of the artwork (I'd prefer the later if we can afford the performance hit). I would
> also like the final Pristine version to have some semblance of scifi nature to it. Some glowing LED's and futuristic
> tech. That increases the contrast when it's repaired with baseline tech or modern tech styles overlaying the old
> pristine spacer-type art. Try again, but you're now refining rather than fixing the art. Nicely done! Then we must
> face the dragon of doing this with rotations: you may need to generate all the rotations of the Pristine building
> first, then attempt to degrade all of them at the same time to get consistent effects. At least that's what we had to
> do with our own art (those pics you found of my original work were based on the VFE actual smelter for example, take
> a look).

What binds the refine round:

- The look of the four levels is accepted as close. The round refines it; it does not start again.
- A clamp grips something: its two jaws close on two parts, on a seam, or on a patch and the wall under it. No clamp
  lies flat on a surface. No half clamp.
- The cloth fasteners that tie parts together stay. He called them excellent.
- Pristine is spacer technology: a science-fiction machine with glowing LEDs and futuristic parts. The repairs of
  Kludged and Repaired are in baseline or modern technology, so that they stand out against it.
- Light, smoke and flame: he prefers a layer that is animated on top of the picture, if the game can afford it. The
  Conductor's call for this round (he can veto it): the pictures hold no smoke and no flame; a list names each place
  where smoke, flame or a moving light belongs, for each level and facing; a steady LED may stay in the picture. The
  cost of the layer in the game is not measured.
- The rotations: make the Pristine machine in all four facings first. Then degrade the four facings of a level
  together, so that the wounds agree. His own smelter pictures were made that way, from the smelter of a published mod
  (he names it "the VFE actual smelter").

Ticket: `RIMMANDRAKE_REFINE_TAR_REFINERY_CLAMPS_GRIP_PRISTINE_GLOWS`.
