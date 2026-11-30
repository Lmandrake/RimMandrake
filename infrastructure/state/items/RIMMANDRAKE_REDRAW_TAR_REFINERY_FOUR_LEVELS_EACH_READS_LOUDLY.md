# RIMMANDRAKE_REDRAW_TAR_REFINERY_FOUR_LEVELS_EACH_READS_LOUDLY

Redraw the FlowWorks tar refinery in its four levels (Wrecked, Kludged, Repaired, Pristine), four facings each, by the
owner's guidance of 2026-11-30. His verdict on the image of 2026-11-29 is NO. His words and what binds a redraw are in
`design/concepts/FlowWorks/version/next_version/works_four_levels_guidance_2026-11-30.md`. Read that page whole first.

## spec

The image that he refused:
`D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261129\pick_redraw\flowworks_tar_refinery_one_machine_three_states.png`
(`/mnt/d/ClaudeWork/rimmandrake/showings/flowworks_art_sheets_20261129/pick_redraw/`). Look at it first. Its faults, in
his words: "the wrecked isn't wrecked enough, and that leaves little room for the Kludged to look Kludged and the
repaired to look different than the pristine." In that image Repaired cannot be told from Pristine, Kludged differs by
one green tank and two straps, and Wrecked is the same machine with soot.

The art that shows the progression he wants: the pilot smelter of WreckedMachines, three levels and four facings, in
`/home/mandrake/rm/bench/src/RimMandrake/WreckedMachines/Textures/WreckedMachines/Factories/AutomatedSmelter/`
(`Wrecked/`, `Kludged/`, `Repaired/`). Look at all twelve pictures before you draw. The prompts that made them are in
`/home/mandrake/rm/bench/src/RimMandrake/WreckedMachines/art_source/AutomatedSmelter/briefs/`. He says the smelter art
is not perfect. Take the progression from it, not its faults.

What the redraw keeps from the run of 2026-11-29 (`design/concepts/FlowWorks/version/next_version/art_one_machine_three_states_2026-11-29.md`,
files in `src/RimMandrake/FlowWorks/art_source/NextArt_2026-11-29/tar_refinery_three_states/`):

- the machine: the part map on a 4 x 2 footprint (`geometry.py`), and the four pristine pictures;
- the rule that the three other levels are that one machine, with wounds that agree across the four facings.

What the redraw changes:

- **The whole surface changes at each level.** The run of 2026-11-29 kept every pixel of the pristine picture outside a
  few small wound regions. That method cannot make a level that reads loudly. Each level now repaints the whole
  machine. The part map and the blockout still hold each part in its place, so that it stays one machine.
- **Wrecked** goes much further. His words: "ancient, scavenged, abused, and has clearly survived a devastating attack.
  Rusted, corroded, missing key parts, and utterly non-operational. It is a broken memory of what it once was, holding
  only enough of its original shape to inspire visions of what it could once have been." Parts are gone. The outline of
  the machine is broken. Holes go through the shells. Rust and old tar cover what is left.
- **Kludged** is the Wrecked machine forced back to work with the wrong things. His words: "The wrong hoses, pipes,
  plates, cables, computers, and other technology have been brought to bear to force the old machine back to life.
  It's wrong... very much wrong... for smelters, flames and smoke leak out of yet-unrepaired holes. Hoses leak, conveyor
  belts remain half-jammed and nonfunctional. But some functionality has returned enough to value the machine." For a
  tar refinery: tar leaks and drips, steam or smoke comes from holes that are still open, a part still hangs dead.
- **Repaired** is whole again, and still plainly wrong. His words: "Wrong-colored metal patches seal over the old
  damage more-or-less competently. Insides are again inside, though clumsy extensions of once elegant shapes bulge out
  to contain the messy repairs that remain within. It reads immediately wrong still: 'This is a device that was mended
  by those who do not understand it fully.' Like a computer with a clamp still holding the case closed."
- **One story across the levels.** Each large wound of Wrecked has its place on the part map. The same place carries
  the wrong fix in Kludged and the wrong-coloured patch or the bulge in Repaired.
- He allows better prompts ("please feel free to modify and improve these guidance prompts to ensure the mod produces
  the best product"). Write each improved prompt on the result page beside his paragraph, and say what you changed and
  why. Do not change his words on the guidance page.

Order of work, so that a wrong direction costs little:

1. The south facing of Wrecked, Kludged and Repaired. Then the blind check of `## verify` on those three and the
   pristine south.
2. Only when the south facing passes: the east, north and west facings.

Install nothing: no def, no texture in `Textures/`, no C#. The three other works (Desal Plant, Detox Works, Pumping
Station) are not in this ticket. They follow his verdict on this image.

## verify

- **The blind check.** A judge that drew no picture gets each picture alone, at the size of the game (64 px a cell),
  with no label and in a mixed order. The judge names its level, and answers "could this pass for the pristine
  machine?". Each picture must be named right, and each of Wrecked, Kludged and Repaired must get "no".
- **One machine.** The same judge sees the four levels of one facing side by side and answers "is this one machine in
  four states?".
- **Rotation.** Each large wound, fix and patch is in the place that the part map gives it, in each facing that shows
  that place.
- Look at each picture yourself at the size of the game before the judge sees it.

## criteria

- The pictures are committed under `src/RimMandrake/FlowWorks/art_source/NextArt_2026-11-30/tar_refinery_four_levels/`,
  with the wound map and the prompts.
- One pick image for the owner:
  `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261130\pick\flowworks_tar_refinery_four_levels.png`. The
  rows are Wrecked, Kludged, Repaired and Pristine, in that order. The columns are south, east, north and west. Each
  row and column has its plain label. The pictures are large. A vanilla human stands at true scale. Below the matrix,
  one strip shows his smelter at Wrecked, Kludged and Repaired (south), labelled "your smelter, for comparison". The
  ground is the warm dark brown of the other pick images.
- One result page, `design/concepts/FlowWorks/version/next_version/art_tar_refinery_four_levels_2026-11-30.md`: the
  improved prompts beside his paragraphs, the method, the judge's answers picture by picture, what failed, and what the
  three other works need. The page gives the full Windows path of the pick image.
- `./publish` prints PUBLISHED. Close this item with the sha of the commit that lands the result page.

## refs

file: design/concepts/FlowWorks/version/next_version/works_four_levels_guidance_2026-11-30.md
file: design/concepts/FlowWorks/version/next_version/art_one_machine_three_states_2026-11-29.md
