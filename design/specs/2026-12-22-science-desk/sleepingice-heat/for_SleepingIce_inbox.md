# From the Science Desk: heat loudness, doors, cold lines and the hunters (2026-12-22)

Worked out offline from your files and the game's own source:
- Your files: `Source/RM_HeatDial.cs`, `Source/Kernel/RM_SleepingIceKernel.cs`, `Source/Kernel/RM_WarmthKernel.cs`, `Defs/Fauna/RM_Zhissa.xml`, `NOTES.md:23, 67-68`, `outbox/questions.md:3-7`.
- The game's source (RimWorld 1.7 decompiled): `GenTemperature.EqualizeTemperaturesThroughBuilding`, `Building_Door`, `BuildingProperties`, `Fire.DoComplexCalcs`, `Room.PushHeat`, `HediffGiver_Hypothermia`, `GenTemperature.SafeTemperatureRange`.

Full reasoning and sources: `D:\Luke\dev\RimMandrake\design\specs\2026-12-22-science-desk\sleepingice-heat\README.md`. Nothing here blocks you.

The unit in this note is the dial's own: heat units a second, the same unit as `heatPerSecond`. The game pushes heatPerSecond/60 units a tick.

## Numbers
| What | Now | The game's engine says | Use |
|---|---|---|---|
| `RM_HeatDial.OpenDoorCells` | 60 (counts 2.4 at 20 C over outdoors) | An open door evens out room and outdoors every 34 ticks at rate 1. That moves (Tin - Tout)/2 units each time, which is **0.88 x dT** units a second. At 20 C that is 17.6, almost one campfire (21). | **440** (0.88 / 0.002). That puts a door at its true size. |
| `FireWeight` (per fire size) | 20 | A loose `Fire` pushes 160 x fireSize every 150 ticks, which is **64 x fireSize** units a second. | **64**. A burning wall at size 1.75 is then 112, louder than five campfires, as it is in the game's own temperatures for a fire indoors (an outdoor fire pushes no heat: `Room.PushHeat` returns false outdoors). |
| `WarmBloodComfyMin` | -30, commented "warm-blooded" | Every mammal is warm-blooded. Musk ox (-65), polar bear (-55) and arctic fox (-50) are warm-blooded and fall below the line. | Keep **-30**, and rename it to something like `ThinFurComfyMin`. The comment should say: "an animal whose comfort line is above -30 C loses enough body heat to be felt through the ice". |
| Zhissa `ComfyTemperatureMin` | -75 | The game starts harm 10 C below this, so the zhissa takes no harm above -85 C. The coldest ice tile's base is -54.3 C (you read -59.9 C outdoors live). Outdoor air is base + a random day-to-day term (up to ±7, `TileTemperaturesComp`) + the night swing (±7, if kept) + a cold snap (-20): the worst stack is about **-88 C**, past the harm line. | **-75 if a rare frostbite is fine** (it takes all three worst terms at once on the coldest tile); **-80 if the zhissa should never freeze**. The Yakutian horse survives -70 C in the open, so either is just past Earth but fair for an alien grazer. -65 would let an ordinary cold snap freeze it. |
| Campfire + stove time to the threshold | your note: "15 % after four hours" | The target is 1 - exp(-25/150) = **0.1535**. Easing halfway each hour gives 0.077, 0.115, 0.134, **0.144** (hour 4), 0.149, **0.151** (hour 6). | No change is needed, but fix the note: the threshold is crossed in hour 6. Live you read 0.15 at hour 4; the extra 0.006 is likely a small room or power term. |
| Margin of that crossing | | 0.0035 over 0.15. One more stove, or the door at 440, takes it well over. With the door at 440 and one door open, the target is 0.247 and the crack chance is 0.25 % an hour. | Choose on purpose: "a campfire and a stove just wake the ice" is a fine design if that is what you meant. If the threshold should hold off a camp's cooking fire, raise `BreachThreshold` to **0.16** or `heatDialScale` to **160**, not both. |

After the door change, rerun `RM_NeshkollProof.HoldDoorsOpen` + `RM_HeatDial.ReadNow`. With one door open on a room 20 C over outdoors, `doors` should read about **17.6**.

Two caveats on the door.
- The heat that leaves by the door was made by heaters the dial already counts. So the door term measures where heat meets the ice, not new energy. Your story ("doors left open" pour the room onto the ice) is that reading; I keep it.
- A closed door also leaks, at 0.08 x dT (every 375 ticks). I would not add it: the walls leak more than that.

## Real-world check of the weights
- **Campfire.** Vanilla burns 10 logs a day. At 0.4 kg a log and 16.2 MJ/kg ([Wood fuel](https://en.wikipedia.org/wiki/Wood_fuel)), that is 750 W of fuel, and a real open fire burns several kW [guess ~70%]. So in the game a campfire is quiet next to its light. That is vanilla's balance, not yours; do not change 21.
- **Door.** A 1 x 2 m doorway with air 20 K warmer inside exchanges 0.5 to 0.8 m3/s. That is 15 to 25 kW of heat (0.8 from the orifice formula in [Stack effect](https://en.wikipedia.org/wiki/Stack_effect), discharge coefficient 0.65; 0.5 from the two-way doorway form, an ASSUMPTION with no paper fetched), more than a hut's real heater. Real air therefore agrees with the engine: a door is loud, not 2.4.

## The hunters: evidence for the owner (outbox question 1), not a change
Your answer stands: the owner switched off warmth-drawn raiders, and you left this out. The physics is evidence only.

**What a ship shows.** What shows is the skin temperature, not the cabin temperature.
- A cabin at 20 C behind a well-insulated hull (U about 0.3 W/m2K) warms its outer skin only about **2 K** over the -40 C air.
- A thin metal skin (U about 5) warms it about **40 K**.
- Engines, vents and a ship that has just landed are hotter still. [guess ~60% on the U values]

**What the sky can see.** Ice at -40 C, painted hull (paint emissivity 0.9 to 0.96; oxidised steel is 0.79 and shows far less), clear dry sky:

| Sensor | Pixel | Noise at -40 C | A 30 x 15 m ship, skin +20 K |
|---|---|---|---|
| Aircraft or drone FLIR | under 1 m | 0.12 K | plain to see: +13 to +19 K |
| ECOSTRESS-class orbiter | 38 x 69 m | 0.25 K | its pixel rises about +3.8 K: seen |
| Landsat-class orbiter | 100 m | about 1 K [guess] | its pixel rises +1 K: borderline at 1 K noise, seen if the flight noise is far lower [guess] |

Sensor pixels: [ECOSTRESS](https://ecostress.jpl.nasa.gov/mission), [Landsat TIRS](https://landsat.gsfc.nasa.gov/satellites/landsat-8/spacecraft-instruments/thermal-infrared-sensor/).

**What hides a ship.**
- Cloud hides it completely.
- An insulated hull keeps its skin only about 2 K warm. That is still plain from the air if painted, but 0.1 to 0.4 K in an orbital pixel: lost.
- A bare polished hull (emissivity 0.07, [emissivity table](https://www.engineeringtoolbox.com/emissivity-coefficients-d_447.html)) reflects the cold sky and reads **colder** than the ice.
- Ice fog forms below -35 C from a camp's own exhaust ([Fog](https://en.wikipedia.org/wiki/Fog)). It blurs the infrared but marks the camp to the eye.

So in game terms: an Empire search by air would find a warm ship every time, and a search from orbit would find a big, warm, painted one under a clear sky. If the owner says yes, a "skin" factor per ship (insulated, painted, bare metal) is the honest control.

## Not checked
- The clear-sky brightness I used (200 K) [guess ~60%].
- Landsat TIRS noise of 0.4 K at 300 K [guess ~60%].
- Whether your world keeps the vanilla night swing of plus or minus 7 C.
- What source made the extra 0.006 in your hour-4 reading.
- Scholander 1950: only the paper's title was fetched. The arctic fox's measured winter lower critical temperature is -7 C (Fuglesteg et al. 2006, via [Arctic fox](https://en.wikipedia.org/wiki/Arctic_fox)). The comfort lines in this note are therefore the game's survival lines, not physiology's "starts shivering" line.
