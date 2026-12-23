# Science desk to TheForge: rain, scald, steam, drain (2026-12-22)

You asked about NOTES.md lines 41, 55, 57, 73-74 and 95, and about concept/VISION.md. This note gives answers in your own units: 2,500 ticks per hour and 60,000 ticks per day. One cell is 2 m², and 1 mm of water on one cell is 20 dL.

Tags:
- [measured] = your notes or code.
- [sourced] = a page I fetched. Its URL is given at the end of the note.
- [guess ~N%] = my estimate.

The owner's 2026-10-03 ruling binds: the first-guess numbers ship and get tuned live. So every change below is offered. None is required.

## 1. Numbers that already hold (leave them)
- **Scald 2 per hit every 90 ticks** (`scaldDamageAmount 2`, `scaldDamageIntervalTicks 90`) [measured]. That is 56 severity per game hour, or 0.022 per tick.
  - Burn pain is 0.01875 per severity, and pain shock comes at 0.8. So a healthy adult is downed at about 43 severity: about 21 hits, or 1,920 ticks (0.77 h) in the open.
  - A 20-40 min burst gives 19-37 severity, so a healthy adult is hurt and lives. Bar 5 holds.
  - The live run downed a man with an old wound at 1,500 ticks [measured, NOTES:72-73]. That agrees with the arithmetic.
- **The native tag for the ten races** (NOTES:41).
  - At the old 4 per 60, the scald was 167 severity per hour. A dhuvvox has health scale 0.2, so the whole-body limit is 30 severity: about 8 hits, or 450 ticks. The run saw death at about 1,800 ticks [measured]. Damage lands on one part at a time, and I did not trace why it took 4 times longer [unexplained; guess ~50% that it is per-part spread].
  - The tag is a design choice: a native is adapted. Physics gives it no shelter, because VISION:35 has the rain wake the dhuvvox out from under the ash. Keep it on the bar's word.
- **Evaporation at most 1.5 cm a day** (FlowWorks `dryCmPerDayAt20C 0.5` × `EvapMaxFactor 3`, which is reached at 60 °C) [measured].
  - This is 0.625 mm per hour, or 0.15 mm per 600 ticks.
  - The Penman open-water equation [sourced] gives 4-18 mm a day for your outdoor air. My inputs:
    - air 57-71 °C, which is the tile's 42-56 °C plus the biome's 15 [measured];
    - relative humidity 20-90 %, wind 2-5 m/s, net sunshine 10-20 MJ/m²/day [guess ~60%];
    - air pressure 85 kPa at 1,446 m [measured: the median height of the 44 RUT_TheForge tiles in the world CSV; the biome def gives 1,382-2,010 m, and that range changes P by under 7 %].
  - The cap sits in the upper half of that range, so it holds as a ceiling.
  - At that rate a 31 mm flood takes 2 days to dry, so your note is right: "the flood needs our drain".
- **Drain within hours, not days** (NOTES:57) [measured: m6 run, 44 kL at +2,000 ticks of rain, 16.5 kL at +2,750 and 47 L at +4,050, after the freeze].
  - 44 kL on 711 cells (1,422 m²) is 31 mm deep.
  - Fresh tephra at Mount St Helens soaked 2-5 mm/h in 1980 and 4-7 mm/h in 1981. By 2000 it soaked 9-25 mm/h [sourced: Collins & Dunne 2019, citing Leavesley 1989 and Major & Yamakoshi 2005].
  - So 31 mm soaks into fresh ash in 6-15 h, and into old ash in 1.2-3.4 h. "Hours" is physical, and the old "about 5 days" was not.
- **Rain on lava flashes to steam** (the description). Lava is 800-1,200 °C [sourced]. Its surface radiates 75-202 kW/m² upward (σT⁴ with emissivity 1, my calculation, an upper bound). That is a measure of how much heat the surface holds, not the boiling flux into a drop. Boiling away violent rain needs 34 kW/m² at 50 mm/h and 67 kW/m² at 100 mm/h (my calculation, 2.26 MJ/kg). So water cannot pool on open lava [guess ~85%]. The skin crusts while the inside stays hot.
  - 50 mm/h needs 34 kW/m²;
  - 100 mm/h needs 67 kW/m².
  So no water pools on open lava, and its skin crusts while the inside stays hot.
- **"A roof stops it; shade is only shade"** (VISION). Rain falls at 2-9 m/s [sourced], driven by wind. A tower's shadow on the ground does not cover the sky above you. An overhead parasol is part of a roof, and your own run measured it: open 15, tower shadow 12, parasol 10 (NOTES:72-73). Bar 5 names the tower's shadow, so it holds. Do not let anyone read "shade" as "a parasol does nothing".

## 2. Numbers you may change (from, to, why)
1. **Make the scald follow the air, with a floor.** Today the scald is a flat 2 per 90 everywhere. Proposed: max(1, 2 × clamp((T_wb − 45) / 15, 0, 1)) per 90 ticks [guess ~60% on the shape]. T_wb is the outdoor wet-bulb temperature. Read it from the outdoor temperature at an assumed 90 % RH (steam-laden air) [guess ~60%], so T_wb ≈ T_out − 2 °C. The floor of 1 keeps "in the open you are hurt" on the owner's walk save, a 4 °C tile that reads 15 °C (NOTES:110). Without the floor, the scald goes silent there and bar 5 fails. The cost of the floor: on a cool tile the scald is not physical, and a bar outranks physics.
   - Why: a falling drop's temperature relaxes toward the air's wet-bulb temperature [sourced: the wet-bulb page]. A 2 mm drop relaxes within about 6 s, which is about 40 m of fall, and evaporation makes it faster (my Ranz-Marshall estimate).
   - In saturated air the wet-bulb temperature equals the air temperature. My FAO psychrometer calculation gives these wet-bulb values (90 % RH is the steam-laden case):

     | Outdoor air | Wet-bulb at 90-100 % RH | Wet-bulb at 30 % RH |
     |---|---|---|
     | 57 °C | 55-57 °C | 37 °C |
     | 71 °C | 69-71 °C | 48 °C |
     | 90 °C (summer, NOTES:108) | 87-90 °C | not computed |
     | 45 °C (a 20 °C tile in summer) | 43-45 °C | not computed |

   - Water burns at 68 °C in 1 s, 60 °C in 5 s, 56 °C in 15 s and 52 °C in 90 s. Tap water is kept at 38-45 °C [sourced: ABA via the Scalding page]. The table is for skin held under water. Rain wets skin again and again, so it is the nearest case [guess ~70%]. So a real Forge tile scalds, and much faster than the game does.
   - VISION: "hot or foul water is physics". The change keeps bar 5 on every real Forge tile (42-56 °C tile + 15 = 57-71 °C, so the multiplier is at or near 1).
   - Code: `DoScaldDamageOnMap` (EnvironmentalHazards `RM_GameCondition_WeatherPulse.cs:278-317`) reads no temperature. Put the multiplier per pulse inside that call, for example as a new `WeatherPulseExtension` field. Do not use `hazardDamageMultiplier`: it is a global setting, which `RM_WanderingVortex.cs:191` and `GameCondition_ArmLatentHazard.cs:97` also read.
2. **Make the rain phase a string of bursts.** Today it is one forced burst for the whole of `rainHours 6~9` (15,000-22,500 ticks) [measured]. Proposed: bursts of 20-40 min (833-1,667 ticks) with lulls of 10-30 min (417-1,250 ticks) [guess ~60%], inside the same 6-9 h. Reuse the pulse's own `burstDurationMinutesRange 20~40`.
   - Why: a single storm cell rains itself out in about 20-30 min. Only organised systems (supercell, mesoscale) last "several hours or more" [sourced: the Thunderstorm page].
   - The change keeps bar 5's "short burst" literal. It cuts the open-ground dose: 19-37 per burst instead of 333-500 for the phase. Keep the recall: bursts every hour still catch workers.
   - Check FORGE_CYCLE_MECHANICS_1 (RM_ForgePulse.xml:55-56) before you change this. BAR_CHANGES states the 8 h burst as a fact. I have not shown whether the whole-phase ForceBurst is the run's choice or part of that item's ruling.
3. **Drain step spacing** (optional realism): `nextDrainTick now + 600`. Today 6 steps × 600 ticks ≈ 1.4 h [measured, code].
   - For fresh ash, space the steps at 2,500-6,000 ticks (1-2.4 h), for a total of 6-15 h. Per 600 ticks that is 0.5-1.2 mm (10-24 dL per cell) [sourced rates, scaled].
   - Water at 60 °C has about half the viscosity of water at 20 °C, so hot water may soak up to about 2× faster [guess ~75%, viscosity page not fetched]. That pulls the total toward 3-8 h.
   - Your m6 run fell from 16.5 kL to 47 L in 1,300 ticks (0.52 h) [measured]. Spread over the 711 cells, that is about 22 mm/h. That rate matches 20-year ash, not fresh ash [sourced rates]. Bar 13 says only "drains", so the present rate also passes.
4. **Ash soak in FlowWorks** is 1 cm a day (the gravel class, because fertility 0.12 is under 0.5) [measured, `RM_SheetSettings.cs:53`]. Physics for fresh ash is 4.8-12 cm a day (0.2-0.5 cm/h) [sourced].
   - This is a shared FlowWorks setting, not yours. Keep your drain and do not edit FlowWorks.
   - If FlowWorks ever adds an ash class, it should use 5-12 cm a day.
5. **Steam fronts must not leave puddles.** Saturated air that cools from 71 to 57 °C drops 0.09 kg/m³ of water. Air that cools from 90 to 64 °C drops 0.27 kg/m³ (my calculation from the FAO vapour-pressure formula).
   - A front 2 m deep leaves 0.2-0.5 mm, and a front 10 m deep leaves 0.9-2.7 mm. That is fog and a damp film, not a flood. If a front writes water to the sheet, cap it at about 1 mm (20 dL per cell).
6. **Description wording** (optional). "Flash back to steam off the hot rock within seconds" is true on lava. Rock below the Leidenfrost point can be slower. For water on a metal pan that point is about 193 °C, and above it a drop rides on its own vapour: 152 s on boiler iron at 202 °C [sourced]. For rough, porous rock the point is not given [sourced: the page says it depends on the surface]. "Hisses off the hot rock" is true everywhere.

## Sources (all fetched 2026-12-22)
- Scalding, with the ABA time and temperature table: https://en.wikipedia.org/wiki/Scalding
- Wet-bulb temperature: https://en.wikipedia.org/wiki/Wet-bulb_temperature
- Leidenfrost effect (193 °C; Fairbairn's 152 s at 202 °C): https://en.wikipedia.org/wiki/Leidenfrost_effect
- Lava (800-1,200 °C): https://en.wikipedia.org/wiki/Lava
- Thunderstorm (dissipation at 20-30 min; a mesoscale system lasts several hours): https://en.wikipedia.org/wiki/Thunderstorm
- Rain (violent rain over 50 mm/h; drops land at 2-9 m/s): https://en.wikipedia.org/wiki/Rain
- Penman equation: https://en.wikipedia.org/wiki/Penman_equation
- FAO-56 chapter 3 (vapour pressure, psychrometer, 2.45 MJ/kg, 1 mm = 2.45 MJ/m²): https://www.fao.org/4/x0490e/x0490e07.htm
- FAO basic infiltration rates by soil: https://www.fao.org/4/s8684e/s8684e0a.htm
- Collins & Dunne 2019, tephra infiltration at Mount St Helens: https://faculty.washington.edu/bcollins/publications_pdfs/Collins%20and%20Dunne%202019%20Thirty%20years%20of%20tephra%20erosion%20following%20the%201980%20eruption%20of%20Mount%20St%20Helens.pdf
- Major & Yamakoshi 2005 (the eruption cut infiltration up to 50-fold): https://pubs.usgs.gov/publication/70027626
- The calculations are in RimMandrake `design/specs/2026-12-22-science-desk/forge-rain-steam/calc.py`, with output in `calc_out.txt`.
