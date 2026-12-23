# Greentide heat: is a wet jungle 12 C hotter, and how fast should it kill? (Science Desk, 2026-12-22)

**Answer.** As dry air, no. A dense wet canopy is **cooler** than the open: worldwide, the afternoon high under trees is
4.1 ± 0.5 C lower, and the cooling is largest in the tropics [sourced, De Frenne 2019]. The jungle's real danger is
**humidity**. In fog near saturation, sweat cannot cool a body. Read as a stand-in for humidity, **+12 C is right**. It is
the dry-air temperature that has the same wet-bulb as fog at 85 % RH, minus the air temperature: +11 to +12 C on 34-40 C
air and +13 C on the median Greentide tile, if the reference dry air is 40 % RH (ASSUMPTION; with a 30 % reference it is
+15 to +23 on the real tiles). The fog RH of 85 % is a guess too, so the 12 stays PROVISIONAL.
The owner's "hotter air on the thermometer" (card 2026-10-19) stands, and so does the 12.

**Survival.** Every Greentide tile on the map is past the human limit in the open. The tiles run 35.5 to 64.4 C, median
45.5 [measured, `outputs.txt`]. At 85 % RH that is a wet-bulb of 33 to 61 C [computed]. Young people at low activity
already lose heat balance at a wet-bulb of about 30.5 C [sourced, Vecellio 2022]. The 35 C wet-bulb model kills in about
6 h, or in about 3 h if death is taken as a core temperature of 43 C [sourced, Vanos 2023]. The game is **slower** than
that. In the open without sun, on the median tile, a naked crew is downed at about 11 h and dead at about 17 h [computed
from the game's own heatstroke numbers]. So the fast deaths the run saw are plausible, even mild. No number
needs to change to make survival plausible.

**Where physics disagrees with a ruling (evidence for the owner; the ruling is kept).** The card of 2026-12-22 says that
under the great crowns the added heat drops away (`canopyRelief` 1). The direction is right: trees give shade and cooler
air, and clearings are worse. But the fog's humidity stays under the trees. In the same felt-heat frame, the canopy's
cooler air takes off only 0.1 to 0.2 of the +12 in the afternoon, and near 0 on average [computed, `calc2.py`]. In the
real world shade saves you from the sun, not from the fog.

**Tests on the wrong tiles.** The run tested at 34 C and stages at 18 C. The coolest real Greentide tile is 35.5 C, and
only 3 of the 235 tiles are at or below the naked safe limit of 36 C. Under the crowns on the median tile a crew still
dies in about 39 h (on a cell of crown shade 0.6 or more, where the mod gives the full relief). The shade buys
time; it does not make the median tile liveable.

**The planet's dayside** (tile data, 21,872 tiles, arc = angle from the sub-solar point): arc 0-30 runs 49-66 C (median
58.7); arc 30-60 runs 29-59 C (median 44.4); arc 60-90 runs 9-40 C (median 24.8). The Greentide lies at arc 11-58.

Files: `for_greentide_inbox.md` (the delivery), `calc.py`, `calc2.py`, `calc3.py`, `tiles.py`, `gt.py`, `outputs.txt`.
