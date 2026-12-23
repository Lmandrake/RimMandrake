# Science Desk: Greentide heat, wet-bulb and survival times (answers outbox/questions.md:1-8, NOTES.md:99-101)

From the Science Desk, 2026-12-22. Work and scripts: `D:\Luke\dev\RimMandrake\design\specs\2026-12-22-science-desk\greentide-heat\`
(on the laptop: `~/dev/RimMandrake/design/specs/2026-12-22-science-desk/greentide-heat/`). Tags: [measured] = read or counted
here from the tile data or the game's files; [computed] = a model output from the scripts here, whose inputs include
the guesses named beside it (fog RH 85 %, reference RH 40 %, steady annual-mean air); [sourced] = from a page fetched
today; [guess ~N%]; ASSUMPTION.

## Numbers to change

**None.** Keep `RM_GreentideAirHeat` `temperatureOffset` 12 and the 28 C floor (owner card 2026-10-19, "Hotter air on the
thermometer"). Keep `canopyRelief` 1 (owner card 2026-12-22). Physics backs the 12 as a humidity stand-in (see 1). The
game's death times are already slower than real ones (see 2). What does need to change is the test tile (see 4).

Keep "PROVISIONAL" on the 12. The rule in 1 supports it, but only through two untested inputs (fog RH 85 % and a
reference RH of 40 %), and the owner's sitting (WETBULB_FOLD_INTO_HEAT_1 H1) still judges it.

## 1. Is a wet, dense canopy 12 C hotter? As air, no. As felt heat, 12 is about right.

- A canopy cools. In 714 paired measurements at 98 sites, the afternoon high under the trees was **4.1 ± 0.5 C cooler**
  than in the open, and the mean was 1.7 C cooler. The cooling was largest in the tropics and stronger under denser
  canopy [sourced, De Frenne et al. 2019, https://www.nature.com/articles/s41559-019-0842-1 ; accepted manuscript text
  at https://biblio.ugent.be/publication/8627114].
- The danger is the wet. In fog a body cannot cool by sweating, so the measure that matters is the wet-bulb temperature
  (Tw). At 85 % RH, Tw is only about 2 to 3 C below the air temperature (psychrometric equation, saturation pressure from
  Tetens https://en.wikipedia.org/wiki/Tetens_equation, psychrometric constant from FAO-56 eq. 8
  https://www.fao.org/4/x0490e/x0490e07.htm; check: Tw(20 C, 50 %) = 13.9 C) [computed, `calc.py`]. Fog RH 85 %
  [guess ~70%: "waist-deep hot fog" is probably nearer 95 %, which is worse].
- **The rule that gives the 12.** The game's heatstroke reads dry air only, and WETBULB_FOLD_INTO_HEAT_1 (card
  2026-10-08) folds wet-bulb into that heat. So the fair offset is the dry-air temperature with the same Tw as the fog,
  minus the air temperature. With a reference dry air of 40 % RH (ASSUMPTION; we did not find what the vanilla heat curve
  was tuned to):

  | tile air (C) | Tw at 85 % | offset, ref 40 % | offset, ref 30 % |
  |---|---|---|---|
  | 34 | 31.7 | **+10.8** | +15.0 |
  | 40 | 37.5 | **+12.0** | +16.8 |
  | 45.5 (median Greentide tile) | 42.8 | **+13.1** | +18.3 |
  | 57.5 (90th percentile) | 54.4 | **+15.2** | +21.4 |
  | 64.4 (hottest) | 61.1 | **+16.4** | +23.0 |

  [computed, `calc2.py`]. A flat 12 is within about 1 C of this rule up to about 45 C, and on the hottest tiles it is up to
  4 C too low. The NWS heat index gives more still: about +12 to +21 C on 31-34 C air at 85 % RH [computed with the
  Rothfusz equation, https://www.wpc.ncep.noaa.gov/html/heatindex_equation.shtml].
- Optional, only if the owner wants the hottest tiles hotter: `offset = 12 + 0.18 x (tile C - 40)` fits the 40 % column
  [computed fit]. It is more deadly, not less. We do not recommend it against the "make shade save you" card.

## 2. What does humidity do to survival? It kills, faster than the game does.

- The classic limit is Tw 35 C: no body can shed heat, and death comes in about 6 h [sourced, Sherwood & Huber 2010,
  https://www.pnas.org/doi/10.1073/pnas.0913352107 (abstract read via Europe PMC)]. Death at a core temperature of 43 C
  comes in about **3 h** at Tw 35 [sourced, Vanos et al. 2023, https://www.nature.com/articles/s41467-023-43121-5].
- Newer, lower limits: in a heat chamber, young healthy people at low activity lost heat balance at **Tw 30.55 ± 0.98 C**
  in 36-40 C humid air [sourced, Vecellio et al. 2022, https://journals.physiology.org/doi/full/10.1152/japplphysiol.00738.2021
  (abstract via Europe PMC)]. Modelled survivability limits are **Tw 25.8-34.1 C for young adults** and 21.9-33.7 C for
  older adults, and lower again in sun [sourced, Vanos 2023]. A few coastal weather stations have already reported Tw
  35 C [sourced, Raymond et al. 2020, https://www.science.org/doi/10.1126/sciadv.aaw1838 (abstract via Europe PMC)].
- For 36/38/40/42 C air, Tw reaches 30.55 at 68/59/51/44 % RH [computed]. **Every Greentide tile at 85 % RH has Tw 33 to
  61 C** [computed]. An unsheltered crew would really die in hours: about 3 to 6 h at Tw 35, and faster above it.

## 3. The game's heatstroke clock, read from the game's numbers

- `Heatstroke` (Core `Hediffs_Global_Temperature.xml`, read from the Archmagi install today): stages 0.04, minor 0.20,
  serious 0.35, extreme **0.62** (life-threatening, Consciousness capped at 0.1, so a pawn goes down), lethal at **1.0**.
  Humans: `ComfyTemperatureMax` **26** (`Races_Humanlike.xml`) [measured].
- Gain per 60 ticks above the safe maximum: `max(curve(over) x 6.45e-5, 0.000375)`, with curve
  (0,0) (25,25) (50,40) (100,60) (200,80) (400,100) (4000,1000). Source: the bridge port
  `src/RimMandrake/Utils/modcheck/testenv_guards.py:110-142`, which was read from the decompiled 1.6 source on 2026-10-15.
  Today we confirmed that both constants 6.45e-5 and 0.000375 are float literals in the shipped Assembly-CSharp.dll. We
  did not check the curve points or the safe margin (+10 over comfort, so 36 C for a naked person) again. Clothing raises
  the safe maximum.
- Hours to downed (0.62) and dead (1.0), naked, in steady air at the tile's annual mean, no Direct Sun [computed,
  `calc3.py`]. "Under crowns" means a cell with full relief: `Cover()` in `RM_AirHeat.cs` gives the whole 12 C only at
  crown shade 0.6 or more (relief = 12 x clamp((shade - 0.15) / 0.45)); at shade 0.375 a pawn still feels +6 C.

  | tile | under crowns (air = tile) | open, no sun (air = tile + 12) | real Tw at 85 % |
  |---|---|---|---|
  | 34 (your test) | safe | 23 h / 37 h | 31.7 |
  | 35.5 (coolest Greentide tile) | safe | 20 h / 32 h | 33.1 |
  | 38.9 (10th percentile) | 40 h / 64 h | 15.5 h / 25 h | 36.4 |
  | 45.5 (median) | 24 h / 39 h | 10.7 h / 17 h | 42.8 |
  | 57.5 (90th percentile) | 10.7 h / 17 h | 7.7 h / 12 h | 54.4 |
  | 64.4 (hottest) | 8.5 h / 14 h | 6.7 h / 11 h | 61.1 |

- **Your 34 C test was faster than the +12 alone gives.** The game predicts downed at about 23 h on 46 C air. You saw
  20-25k ticks (8-10 h). That needs felt air of about 59-67 C. It fits your own note (NOTES.md "34 C average gave 46 C
  peak"): an afternoon peak of 46, plus 12, is 58. Direct Sun, if it was loaded, would add more. So the deaths came from
  the daily peak (and maybe sun) on top of the 12, not from the 12 alone. This is a reading, not a proof: read the felt
  temperature on the bar or the pawn when you repeat it.
- Verdict: the game kills **3 to 5 times slower** than physics in the open. That is plausible for a game and need not
  change.

## 4. What to change in the tests

- No Greentide tile is as cool as 34 C or 18 C. The tile data's `RUT_Greentide` tiles (235) run **35.5 to 64.4 C,
  median 45.5**. Only 3 are at or below 36 C, and 38 are at or below 40 C [measured, `gt.py`, last line of `outputs.txt`]. A walk
  staged at 18 C shows a place no player can settle. For the owner's two-crew proof ("say the numbers in the walk
  request"), use the 10th percentile (TEMP about 39) and the median (TEMP about 45.5). The expected numbers are in the
  table above. Place the shaded crew on cells whose crown shade (`CanopyShadeAt`) reads 0.6 or more, and record that
  value in the walk; otherwise the table's crown column does not apply. At the median the shaded crew also dies (about 39 h), but 2 to 4 times later than the clearing crew.
- The run's biome ranges (`RM_GreentideBiomeRanges`, rain 2200-6000) match 0 tiles: the wettest tile on the planet has
  1529 mm. This does no harm, because the world is authored and no worldgen runs, but the "28 C floor" is not what
  decides where the Greentide is. The authored tiles decide it.

## 5. Where physics disagrees with a ruling (for the owner; the ruling is kept)

The card of 2026-12-22 ("Under the great trees the added heat drops away") sets `canopyRelief` 1. The direction is right.
Shade removes the sun (the Direct Sun term; your note: 87 C felt in the clearing, 26 C under the crowns), and the air under
trees is cooler. But if the +12 stands for the fog's humidity, the humidity is still under the trees. Physics in the same
frame as 1 (felt = the dry-air temperature at 40 % RH with the same wet-bulb), with the canopy air cooler at the same
vapour pressure [computed, `calc2.py`, last block of `outputs.txt`]:

| tile | canopy cools the afternoon high by 4.1 C | canopy cools the mean by 1.7 C |
|---|---|---|
| 34 C | felt relief 2.3 C, share 0.21 | 0.4 C, share 0.04 |
| 45.5 C (median) | 1.7 C, share 0.13 | 0.3 C, share 0.02 |
| 57.5 C | 1.2 C, share 0.08 | 0.2 C, share 0.01 |

So physics would give `canopyRelief` about **0.1 to 0.2 in the afternoon and near 0 on average**, with the sun removed in
full by Direct Sun. In the real world, shade saves you from the sun, not from the fog. We keep 1, by the card.

## 6. The planet's dayside (tile data `world/ASHKARR_WORLDMAP_tiles.csv`, 21,872 tiles) [measured, `tiles.py`]

| arc from the sub-solar point | tiles | min / 10 % / median / 90 % / max (C) |
|---|---|---|
| 0-30 | 1442 | 49.2 / 54.8 / 58.7 / 64.1 / 66.1 |
| 30-60 | 4036 | 29.0 / 37.2 / 44.4 / 54.2 / 59.2 |
| 60-90 | 5350 | 9.3 / 15.8 / 24.8 / 33.3 / 39.5 |
| whole dayside | 10828 | median 35.9, max 66.1 |

The Greentide lies at arc 11-58, mostly in the Dune Sea (83 tiles), the Cratercrown (60) and the Dew Belt (43). Its
coolest tiles are in the Dew Belt, at arc about 57.

## Unchecked

- The heat curve's points and the +10 safe margin were not checked again in the decompiled source (no decompiler on the
  laptop; RimSage answers only on Archmagi). The heatstroke recovery rate below the safe maximum was not read.
- The reference RH for "dry air" (40 %) is an ASSUMPTION. It moves the offset by about 4 C (see the table in 1).
- The hours in 3 are for steady air. The game's daily peak and Direct Sun make them shorter.
