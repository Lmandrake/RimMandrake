# The mod Repaint in the running game, 2026-12-31

The first part of the big mod Baroque Basics. Game: ArchBig, RimWorld 1.7.5041, all five expansions, the small list `repaint_walk` (13 mods). Read by
`src/RimMandrake/Repaint/repaint_live.py`. The pictures lie in `D:\ClaudeWork\art\baroque-basics-2026-12-31` (`review`: the review map; `game`: the same
boards without the mod; `ours`: the first look, before the corrections; `proof`: the exported pictures and the game logs).

## Does the game take our pictures

- `prove`, 03:02 PST: 14 pictures of the base game and of each expansion, 84 in all, written out by the game from our paths. 84 of 84 are ours (size and
  colours agree with the file in the mod, and are farther from the game's own picture).
- 182 things that draw a folder of pictures: 0 count a picture twice. The game finds each picture twice (`Beer=2/4`: 2 drawn, 4 found); the
  patch `OnePictureOnce` keeps one of each.
- 43 boards with 799 things: 0 exceptions.
- The review save `BaroqueBasicsReview` (ArchBig's Saves folder; 737 of the 799 things, 780 signs) was loaded in ArchSmall at 04:10 PST, put on its
  brightest hour, saved and loaded again: 0 exceptions, 0 errors, clear weather, no game condition. The pictures in `review` were taken from that load.
  Steam geysers of the map stand under a few boards.

## Cost

| | without the mod | with the mod |
|---|---|---|
| launch to a ready bridge, seconds | 24.9, 24.7, 26.1 | 29.8, 29.4, 31.8, 41.7, 32.3, 30.3, 30.4 |
| video memory of the mod's textures | 0 | 687 MB (3,260 textures, packed by the game as BC7) |
| disk | 0 | 198.5 MB, no file over 3 MB |

About 6 seconds more at each start (the 41.7 is one start that waited for Steam). With texture compression switched off in the game's options the video
memory would be 2,746 MB by calculation; that was not measured.

## What the look on the boards found

| thing | fault | what was done |
|---|---|---|
| vac barrier, the energy field | the see-through field was a solid grey plate | left out: the game's own picture shows |
| ancient small shelf, side view | stood 0.18 of its picture too far right | moved at the build (`PUT_RIGHT`) |
| butcher table, front and back | 12 percent too narrow | stretched at the build (`PUT_RIGHT`) |
| mechband dish, psychofluid pump, wall torch in the spikecore and totemic styles, hair Spikes | the south side showed the game's own picture | the south side is now ours (`ALSO`) |
| blackboard, back | stayed white on wood | a tint mask is shipped (`TINTED`) |

The game was asked for a south side that the census lacks (48 families: these five have one) and for a tint mask that the census lacks (138 pictures of
things that take a material's colour: the blackboard's back has one).

Seen, and not of this mod: parts that nobody has painted yet stand beside painted ones in the game's own style (the blades of the wind turbine and the
watermill, the outfit stands, the statue, the flesh mass bed, the ancient defender turret, the top of the cerebrex core).

## Not seen

- Pictures on a pawn (mechanoids, entities, hair) and icons: only the 84 samples were read, none was looked at on a pawn or in a menu.
- The side view of the ancient small shelf: the game does not turn that thing by hand, so only the file was measured.
- The things that act (hive, pit, monolith, condition machines) stand on the boards of `ours`, not in the review save.
