# The mod Repaint in the running game, 2026-12-31

The first part of the big mod Baroque Basics. Game: ArchBig, RimWorld 1.7.5041, all five expansions, the small list `repaint_walk` (13 mods). Read by
`src/RimMandrake/Repaint/repaint_live.py`; the later readings (from 07:00 PST) on Steve2 with the same list. The pictures lie in
`D:\ClaudeWork\art\baroque-basics-2026-12-31`: `review` and `game` (43 boards with and without the mod), `review_pawns` and `game_pawns` (mechanoids, entities,
hair: 8 sheets each), `review_acting` and `game_acting` (65 things that act by themselves, not in the save), `review_menus`, `doors`, and `look.html`, the page of
the user's look, which shows all of them.

## Does the game take our pictures

- `prove`, 08:39 PST: 84 pictures of the base game and of the five expansions, written out by the game from our paths. 84 of 84 are ours (size and colours agree
  with the file in the mod, and are farther from the game's own picture).
- The game holds some pictures from before the mods load (static fields, pooled materials, the buttons of the build menus). `HeldPictures` renews them:
  `renewed fields=124 materials=2 left=0`. Before the renewal the blades of the wind turbine, the urns and the sign "Cut plants" stayed the game's.
- 182 things that draw a folder of pictures: 0 count a picture twice. The game finds each picture twice (`Beer=2/4`: 2 drawn, 4 found); the
  patch `OnePictureOnce` keeps one of each.
- 43 boards with all things, 09:02 PST: 0 exceptions, 3 log errors; the first is an exit that has no cave below it on a test map, the other two were not read.
- 135 machines, 45 entities and 111 people with painted looks, 07:35 PST: 0 exceptions.
- The review save `BaroqueBasicsReview` was loaded at 08:05 PST and at 08:37 PST: 0 exceptions, 0 errors. The pictures in `review` were taken from the first of those loads.

## Cost

| | without the mod | with the mod |
|---|---|---|
| launch to a ready bridge, seconds | 24.9, 24.7, 26.1 | 29.8, 29.4, 31.8, 41.7, 32.3, 30.3, 30.4 |
| video memory of the mod's textures | 0 | 676 MB (3,250 textures, packed by the game as BC7) |
| disk | 0 | 196.5 MB, no file over 3 MB |

About 6 seconds more at each start (the 41.7 is one start that waited for Steam). With texture compression switched off in the game's options the video
memory would be 2,705 MB by calculation; that was not measured.

## What the look on the boards found

| thing | fault | what was done |
|---|---|---|
| vac barrier, the energy field | the see-through field was a solid grey plate | left out: the game's own picture shows |
| ancient small shelf, side view | stood 0.18 of its picture too far right | moved at the build (`PUT_RIGHT`) |
| butcher table, front and back | 12 percent too narrow | stretched at the build (`PUT_RIGHT`) |
| mechband dish, psychofluid pump, wall torch in the spikecore and totemic styles, hair Spikes | the south side showed the game's own picture | the south side is now ours (`ALSO`) |
| blackboard, back | stayed white on wood | a tint mask is shipped (`TINTED`) |

| blades of the wind turbine and the watermill, urns, synthread, menu signs | the game held its own picture from before the mods | `HeldPictures` renews them |
| hair `FancyBun` | the game's own hair showed: a mod's picture is found by exact letters only | written with the letters of the def |
| chimera, gorehulk, sightstealer | one look ours, the other looks the game's | left out until each look is painted |
| void metal | the game's black line stood round our picture | the line goes with its picture |
| the three obelisks | wholly red: the mask had lost its clear parts, and `CutoutComplexBlend` reads them | the game's own mask goes in |

The game was asked for a south side that the census lacks (48 families: these five have one) and for a tint mask that the census lacks (138 pictures of
things that take a material's colour: the blackboard's back has one).

Two judges read each pair of boards (Gemini through `picture_judge.py`, then the eye of the builder of this page); the sheets of pawns, acting things and menus as well.
22 things (60 pictures) that passed the drawing judge stay out of the mod: `left_out.txt`.

Orders written and held until the user has talked about art styles (`artpipe/_held_vanilla_until_styles_talk`), for parts where the game's own look still stands beside
painted parts: sheets `vrp_0829` to `vrp_0857` (outfit stands, flesh mats, brain of the cerebrex core, creature
looks, 66 menu signs, and the second states of painted things: closed sarcophagus, dead grav reactor and stabilizer, full gestator tank, cooling grav engine, ladder, ropes).

## Not seen

- The side view of the ancient small shelf: the game does not turn that thing by hand, so only the file was measured.
- The world map's own ground and the settings screens: nothing of them is painted.
