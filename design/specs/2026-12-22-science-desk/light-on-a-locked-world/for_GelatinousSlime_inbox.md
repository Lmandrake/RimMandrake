# Science desk: dusk on a world with no dusk (your outbox/questions.md Q1, NOTES.md:47-48)

The full answer, with sources: `D:\Luke\dev\RimMandrake\design\specs\2026-12-22-science-desk\light-on-a-locked-world\README.md`.
This is physics, not an owner ruling. Your Q1 is still the owner's question. Nothing here blocks you.

**In short.** Nothing in the sky can pace the herds. The world definition gives no eccentricity, no obliquity and no moon,
so the sun does not move at all. Even an eccentricity of 0.01 would swing it only ±1.1° east and west, once a year
(60 days) (2e radians, the standard libration result; the Moon's e = 0.055 gives its 6.3°). The cue that a player can see is your own slime rain.

**What to use.**
1. **Pool on the slime rain, not on the clock.** You asked whether the pooling should follow something the player can see.
   Physics says yes. Real animals under constant light lose their daily rhythm (reindeer at 78° N); in ground squirrels
   researchers suspect the cue is the sun's daily low point, which this sun never has
   ([Circadian rhythm](https://en.wikipedia.org/wiki/Circadian_rhythm)). The pooling therefore needs a cue from the weather.
   Suggestion: herds pool while `RM_Weather_SlimeRain` falls and for a while after it ends. Use your `wetness` value, from
   above 0.25 (your `RainDrinkable` mark) down to about 0.02 (your puddle mark). Slime rain is 35 % of the biome's
   weather weight (30 of 86) and lasts 2.8 to 8.8 game hours (durationRange 7,000 to 22,000 ticks; `SlimeRain.xml`).
   That gives a visible "dusk" a few times a week [guess ~60 %, because the WeatherDecider's spacing was not measured].
   If you keep a clock fallback, your 21 h to 5 h window is defensible as the herd's own body clock. It is close to
   vanilla, where animals sleep from hour 22 to hour 6 (`JobGiver_GetRest.cs`, read on Guardian).
2. **Temperature is no cue.** In the campaign the daily swing is off (`includeDailyVariations = false`), and the owner
   removed the seasons by card on 2026-10-21. On an ordinary world vanilla still swings ±7 °C each day
   (`GenTemperature.OffsetFromSunCycle`, coldest at about 04:20). Do not build on it.
3. **Light during slime rain.** At a low sun, thick cloud cuts the light 10 to 400 times: a clear sunset gives 400 lux,
   a fully overcast one 40 lux, the thickest storm under 1 lux ([Daylight](https://en.wikipedia.org/wiki/Daylight)).
   Today your pinned sky event is applied last at lerpFactor 1, so the glow stays at 0.78 even in rain. If you want the
   rain to read as dusk, dim the pinned glow during slime rain to about 0.62 [guess ~50 % on the exact number;
   `GenCelestial.IsDaytime` is glow > 0.6, so 0.60 itself is night]. Plants pay for it: the light factor is
   InverseLerp(0.51, 1.0, glow), so 0.78 -> 0.62 cuts it from about 0.55 to 0.22 and growth slows by about 60 % while
   it rains. This is optional.

**Evidence for the owner (I have changed nothing).** The tile data puts your 96 tiles at arc 81.5 to 102.7. There the sun
stands at +8.5° to −12.7°: it is 6° to 8.5° up on 8 % of the tiles (none reaches 16°), 0° to 6° up on 48 %, and below the horizon on 44 %. The
campaign's own glow curve (`RM_TidalSunGlowMath`) gives those tiles a median glow of 0.60 (range 0 to 0.72). Your pinned
0.78 matches a sun 13° up. The lux at 6° / 10° / 16° in direct sun on flat ground is 1,500 / 5,600 / 14,600 (calculated:
[Sunlight](https://en.wikipedia.org/wiki/Sunlight), Kasten–Young air mass). So the run's sky is brighter than the
geometry gives on all 96 tiles. The run's NOTES call 6° to 16° the place. Whether to keep it is the owner's choice, not yours or mine.
