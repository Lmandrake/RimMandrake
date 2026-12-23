# Sleeping Ice: how loud is heat, and can hunters see a ship (2026-12-22)

Question SleepingIce-20261222T175932Z (`NOTES.md:23, 67-68`, `outbox/questions.md:3-7`). This is offline physics only: no code was changed and no game was run.
Code read: `Source/RM_HeatDial.cs`, `Source/Kernel/RM_SleepingIceKernel.cs`, `Source/Kernel/RM_WarmthKernel.cs`, `Source/RM_DeepIce.cs`,
`Source/RM_SleepingIceMod.cs`. Game source read: RimWorld 1.7 decompiled `GenTemperature`, `RoomTempTracker`, `Building_Door`,
`BuildingProperties`, `Fire`, `Room`, `HediffGiver_Hypothermia`, `MapTemperature`, plus the Core defs. Calculations are in
`D:\ClaudeWork\scratch\science-desk-2026-12-22\sleepingice-heat\calc\ir.py` (output `ir_out.txt`). The scratch folder is on the Mac at the same path under `~/ClaudeWork`.

**The answers.**
1. **An open door is counted about 7 times too quietly, by the game's own heat engine.** An open vanilla door evens out the room and the outdoors
   every 34 ticks at rate 1. So the room loses 0.88 heat units a second per degree of difference [computed from the code]. At 20 C over outdoors
   that is 17.6 units a second, almost one campfire (21). The dial counts it as 2.4 (60 cells x 0.002 x 20). Run 4 read 2.7 live.
   A closed door still leaks 0.08 units a second per degree (every 375 ticks).
   One caveat: the heat that leaves by the door was made by heaters the dial already counts. Weighting the door at its true size
   therefore measures "heat poured onto the ice at one spot", not new energy. That fits the mod's own story ("doors left open", the frost
   needles), but it is a design reading, not a physics one.
   Real air agrees on the size. A 1 x 2 m doorway at a 20 K difference carries 15 to 25 kW, which is more than a heated hut's whole heater.
2. **Campfire plus stove sits at the edge of the threshold, and it gets there in hour 6, not hour 4.** Its target is 0.1535 against the 0.15
   threshold. With the dial easing halfway each hour, it reads 0.144 after four hours and 0.151 after six [computed from the code].
   The margin is 0.0035, and a pass that close counts as a finding. At 0.15 the crack chance is 0.09 % an hour, about one crack in 44 days.
   A loose fire is also too quiet: the game's `Fire` pushes 160 x size every 150 ticks, which is 64 x size a second. The dial weights it 20.
   The campfire building is not a `Fire` thing, so this changes only real fires.
3. **The -30 C "warm-blooded" line really marks insulation.** Every mammal is warm-blooded. Musk ox (-65), polar bear (-55) and arctic fox (-50) are all
   warm-blooded, and the line leaves them out. What the line does separate is fur good enough that the animal puts little heat into the ice.
   Keep the -30 C number, but rename the line and its comment.
4. **The zhissa at -75 C clears all but the rarest stack of cold; -80 would clear it all.** It is past every Earth mammal on record: the Yakutian horse lives in the open down to -70 C. But the zhissa is an alien grazer of this ice. Harm starts 10 C below the
   comfort line (the game's safe band), so -75 means no harm above -85 C. The coldest ice tile has a base of -54.3 C (run 4 read
   -59.9 C outdoors live, so the air goes colder than the base). Outdoor air is base + a random day-to-day term (up to ±7,
   `TileTemperaturesComp`) + the night swing (±7, `GenTemperature`, if the mod keeps it) + a cold snap (-20). The worst stack
   is about -54.3 - 7 - 7 - 20 = -88 C, below the -85 harm line. That needs all three at their worst at once on the coldest
   tile. Keep -75 if a rare frostbite there is fine; use -80 (harm below -90) if the zhissa should never freeze.
5. **The hunters (evidence for the owner, not a ruling).** Yes, a heated ship on the ice can be seen in thermal infrared, if its skin is warm and painted.
   - From the air, with a 1 m pixel and a camera that resolves 0.05 to 0.1 K, a painted skin (emissivity about 0.95) even 1 K over the
     ice shows. Oxidised steel (0.79) at +5 K reads -0.1 K, because it reflects the cold sky: invisible.
   - From orbit at ECOSTRESS's 38 x 69 m pixel, a painted 30 x 15 m ship with skin 20 K over the ice lifts its pixel about 3.8 K, about 15 times the noise.
   - At Landsat's 100 m pixel the same ship lifts its pixel 1 K. Against a 0.4 K noise
     that is borderline; if the flight noise is nearer 0.05 to 0.1 K, it is seen [guess ~60 %: the noise was not fetched].
   - Three things hide a ship: cloud (total), a well-insulated hull (skin only about 2 K warm), and bare polished metal (emissivity 0.07). Bare metal reflects the cold sky and reads colder than the ice.
   - Ice fog forms below -35 C from the colony's own exhaust. It blurs the infrared contrast, but it marks the camp to the eye.

**Sources.** Real-world sources:
- Wood heat value 16.2 MJ/kg: [Wood fuel](https://en.wikipedia.org/wiki/Wood_fuel).
- Door flow: the orifice formula Q = C A sqrt(2 g h dT/T) from [Stack effect](https://en.wikipedia.org/wiki/Stack_effect) gives the 0.8 m3/s end. The 0.5 end, from with the two-way doorway form (Cd/3) W sqrt(g H^3 dT/T) is ASSUMPTION: no paper was fetched for it.
- Basal metabolism 70 w^0.75 kcal/day: [Kleiber's law](https://en.wikipedia.org/wiki/Kleiber%27s_law).
- Arctic fox lower critical temperature -7 C in winter (Fuglesteg et al. 2006, cited in [Arctic fox](https://en.wikipedia.org/wiki/Arctic_fox)). This differs from Scholander 1950's often-quoted -40 C. That figure is [guess ~70%]: only the paper's title was fetched, from [Europe PMC 14791423](https://europepmc.org/article/MED/14791423).
- Yakutian horse to -70 C: [Yakutian horse](https://en.wikipedia.org/wiki/Yakutian_horse).
- Landsat 8 TIRS 100 m pixel: [NASA TIRS](https://landsat.gsfc.nasa.gov/satellites/landsat-8/spacecraft-instruments/thermal-infrared-sensor/).
- ECOSTRESS 38 x 69 m pixel, noise 0.1 K or less predicted, 0.15 K typical measured: [ECOSTRESS mission](https://ecostress.jpl.nasa.gov/mission).
- Microbolometer noise down to 20 mK: [Thermographic camera](https://en.wikipedia.org/wiki/Thermographic_camera).
- Emissivity: smooth ice 0.966, oxidised steel 0.79, polished steel 0.07 ([Engineering ToolBox](https://www.engineeringtoolbox.com/emissivity-coefficients-d_447.html)).
- Ice fog at -35 C or below, from exhaust: [Fog](https://en.wikipedia.org/wiki/Fog).

**Also checked.** Dial timeline: 0.077 after hour 1, 0.144 after hour 4 (run 4 read 0.08 and 0.15 live; the extra 0.006 is likely a small
room or power term). Campfire wood: 10 logs a day x 0.4 kg x 16.2 MJ/kg is 750 W of fuel.

**Not checked.** The detail calculations rest on these unchecked values:
- A clear-sky brightness of 200 K [guess ~60%].
- A Landsat TIRS noise of 0.4 K at 300 K [guess ~60%].
- Whether the mod's world removes the vanilla daily swing of plus or minus 7 C.
- The FueledStove's heat class.
