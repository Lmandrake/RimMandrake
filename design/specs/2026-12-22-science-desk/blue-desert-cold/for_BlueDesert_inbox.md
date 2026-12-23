# From the Science Desk: the blue-ice cold hold and the blast rule (2026-12-22)

Worked out offline from your files (`Source/RM_LooseIce.cs`, `Source/Kernel/RM_BlueKernel.cs`, `Defs/ThingDefs_Items/RM_BlueIce.xml`,
`concept/VISION.md:70-72`, `outbox/ship_notes.md:9,14`), the game's own source (RimWorld 1.7 decompiled: `GenTemperature`,
`RoomTempTracker`, `CompHeatPusher`, `GenDate`, Core `Buildings_Temperature.xml`) and the planet's tile table. Full reasoning and sources:
`D:\Luke\dev\RimMandrake\design\specs\2026-12-22-science-desk\blue-desert-cold\README.md`. Nothing here blocks you. Each change is small.

## The one physics fault: ice cannot melt at -5 C
Pure ice melts at 0 C. Your def says the ice is "distilled-grade", so it has no salt to lower that. In a hold kept at -5 C, a block only
warms from the outdoor cold up to -5 C. Then it stops working, still solid. The words "melting as it works" and the stop at -5 C cannot both be true.

Pick one. Recommended: **keep -5 C and drop "melting"**. A block warms, is spent, and leaves a block of "spent" (warm) ice that chills
again if hauled outdoors. The tile is -42.6 C, so outdoors re-chills it for free. This turns a consumable into a loop the player runs.

The other way, **keep "melting"**, means setting the stop to 0 C and the block to about 1,754 units (364 to warm from -42.6 C to 0 C,
plus 1,390 to melt). A room held by melting ice sits at 0 C, which is above the cold wax's -1 C safe line, so this way fails the wax.
If you keep today's code unchanged, call 500 a design number in the def comment, and stop saying the ice "melts".

## Numbers
| What | Now | Physics says | Use |
|---|---|---|---|
| Heat one block absorbs (`coldPerBlock`) | 500 | 321 at the median tile (-42.6 C); 123 to 453 across the 1,029 tiles | **320**, or keep 500 as a stated design number |
| What 1 heat unit is | (undefined) | 720 J: the vanilla Heater gives 21 units a second for 175 W, and a game second is 60 ticks = 86.4 s | note it in the comment |
| Draw per pile (`energyPerSecond`) | -12 (100 W) | about 6 for one block (50 W), about 110 for a full 75-stack (900 W) [guess ~60%] | keep -12: in a closed hold the wall leak sets the draw, not this cap |
| Stop temperature (`targetTemperature`) | -5 C | fine, if the ice is not said to melt (see above) | -5 C |
| Melting, if you go that way | | about 1,754 units a block at the median tile (warm to 0 C, then 3 kg x 333.55 kJ/kg); the room then sits at 0 C | stop 0 C; fails the wax's -1 C |
| Chain that betrays you from orbit | 12 blasts in 600 ticks | 600 ticks = 14.4 min, about one full-disk picture of a weather imager (5 to 15 min) | **keep 12 in 600**; one vhaulk blast counts alone (keep) |
| Tile median | -42.6 C | -42.6 C over 1,029 tiles [measured]; 60 % lie below the shields' -40 C cold-seize line | keep "most tiles trip it" |

How 321 is made: one block takes 3 kg x 2.05 kJ/(kg K) = 6.15 kJ per degree, which is 8.54 units per degree. From -42.6 C to -5 C is
37.6 degrees, so 37.6 x 8.54 = 321 units.

## Why a hold in your biome needs ice at all (and when it does not)
The game's own wall leak (every 120 ticks: walls 0.00017, thin roof 5e-5) puts a 5 x 5 hold with no ice and one wall against a
21 C room at **-31 C** on its own at the median tile. Ice is needed only when the hold is walled in by heated rooms. A 5 x 5 hold walled
in by 21 C rooms settles at +3.9 C. Holding -5 C there costs 2.5 units a second, so one 320-unit block lasts 3.1 h. If you test
the hold live, test that walled-in case. In the other case the hold is cold without any ice and the test proves nothing.

## Unchecked
The map's own temperature swings around the tile mean are not modelled. The draw figures rest on an assumed air film. No file defines the charges'
energy, so "a 1 to 10 kg blast is 24 to 240 times weaker than a lightning flash (about 1 GJ)" is a guess (~50 %). It is the reason one blast is not enough and a chain is.
