# Blue Desert: does loose blue ice hold a hold at -5 C? (science desk, 2026-12-22)

Run `BlueDesert-20261222T175906Z` (Guardian). Its numbers: `Source/RM_LooseIce.cs` (draw -12 a second per pile, 500 per
block, stop at -5 C), `Source/Kernel/RM_BlueKernel.cs` `Absorb`, `RM_BlueIce` Mass 3 kg; `concept/VISION.md:70-72`;
`outbox/ship_notes.md:9,14`. Arithmetic: `calc_blue_ice.py`, output `calc_out.txt`.

**The answer.** 500 a block is too big, and its cause is wrong. At -5 C pure ice cannot melt: water ice melts only
at 0 C. In a hold kept at -5 C a block only warms from the outdoor cold to -5 C and then stops working, still solid.
At the median tile that warming is worth **321** of the game's heat units, not 500 (range 123 to 453 across the
biome's tiles). Melting would be worth about 1,754 units at the median tile (364 to warm to 0 C, then 1,390 to melt), but only in a
room above 0 C, and a room held by melting ice sits at 0 C, above the cold wax's -1 C line. So pick one: keep "melting" and
let the ice stop at 0 C, or keep -5 C and let the ice warm, be spent, and chill again outside. The second fits the
place: outdoors at -42.6 C re-chills spent ice for free. The fuse rule (12 blasts in 600 ticks) is sound: 600
ticks is 14.4 minutes, about one picture cycle of a weather satellite's imager. The tile median of -42.6 C is right.

**The game's heat unit, from its own code.** A room's temperature changes by energy / cell count
(`GenTemperature.ControlTemperatureTempChange`), so one unit warms one cell by 1 C [measured]. "Per second" means per
60 ticks (`CompHeatPusher` and `Building_Heater.TickRare`: per-second figure x 4.1666665 every 250 ticks, and 250/60 = 4.1666) [measured]. A day is 60,000 ticks, so 60 ticks
are 86.4 s of game time (`GenDate`) [measured]. The vanilla Heater gives 21 units a second for 175 W (Core
`Buildings_Temperature.xml`) [measured], so **1 unit = 175 W x 86.4 s / 21 = 720 J**. The pile's -12 a second is
then a 100 W sink.

**The ice.** One block is 3 kg [measured, def]. Ice takes 2.05 kJ/(kg K) to warm (at -10 C,
[heat capacities](https://en.wikipedia.org/wiki/Table_of_specific_heat_capacities)) [sourced] and 333.55 kJ/kg to melt
([enthalpy of fusion](https://en.wikipedia.org/wiki/Enthalpy_of_fusion)) [sourced]. So a block takes 8.54 units per degree it warms, and 1,390
units to melt once it is at 0 C. Ice's heat capacity falls to about 1.8 kJ/(kg K) near -58 C, so the coldest
figures below are 5 to 10 % high [guess ~70%]. Quarried at the tile's air temperature (1,029 tiles in `ASHKARR_WORLDMAP_tiles.csv` [measured]):
coldest -58.0 C gives 453 units; 10th percentile -55.1 C gives 428; median -42.6 C gives 321; 90th percentile
-30.2 C gives 215; warmest -19.4 C gives 123. Ice melts below 0 C only if it holds salt (salt brine freezes down to
-21.1 C, [brine](https://en.wikipedia.org/wiki/Brine)) [sourced]. The def calls this ice "distilled-grade", so the salt
route does not apply.

**Where the ice matters.** The game's walls leak heat (`RoomTempTracker`, every 120 ticks: walls 0.00017, thin roof
5e-5) [measured]. At the median tile, a 5 x 5 hold with no ice and one wall against a 21 C room settles at
**-31 C** by itself. A 5 x 5 hold walled in on all sides by 21 C rooms settles at +3.9 C. Holding it at -5 C costs
2.5 units a second, so a real 321-unit block lasts 3.1 h there and 500 lasts 4.8 h. So the ice works only for a hold
inside a heated base, which is the case the design needs.

**The draw.** The game gives each pile -12 a second whatever its size. A real block pulls about 50 W (6 units a
second) at first. A full stack of 75, piled as a 0.63 m cube, pulls about 900 W (110 units a second), and the pull falls as the ice warms
[guess ~60%: air film coefficient 10 W/(m2 K), the low end of
[heat transfer coefficient](https://en.wikipedia.org/wiki/Heat_transfer_coefficient)'s "air 10 to 100" (marked
citation needed there)]. This is polish: in a closed hold the leak sets the draw, not this cap.

**The blasts.** 600 ticks x 1.44 s is 14.4 min [measured]. GOES-16's imager takes a full-disk picture every 5 to 15
minutes at 0.5 to 2 km [sourced, [GOES-16](https://en.wikipedia.org/wiki/GOES-16)]. Its lightning mapper sees 8 to
14 km pixels every 2 ms [sourced, same page]. A lightning flash carries about 1 GJ (200 MJ to 7 GJ,
[lightning](https://en.wikipedia.org/wiki/Lightning)) [sourced]. 1 kg of TNT is 4.184 MJ
([TNT equivalent](https://en.wikipedia.org/wiki/TNT_equivalent)) [sourced]. A 1 kg charge is about
240 times weaker than a typical lightning flash; a 10 kg one 24 times [guess ~50%: no file gives the charge size]. One short flash is easy to miss.
A dozen flashes within one imager cycle are hard to miss. So "a chain, not one blast" is the physical rule, and a
vhaulk's 15-cell blast counts on its own. Keep 12 in 600.

**Unchecked.** The tile temperature is the CSV's mean, and the map's own swings are not modelled. The draw estimate
uses an assumed film coefficient. The charges' energy is not defined anywhere, so it is a guess. Hull cold-seize at
-40 C is ShipShields' number and is not checked here; 60 % of the tiles lie below it [measured], so "most tiles
trip it" holds.
