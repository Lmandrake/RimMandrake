# Light on a locked world (science desk, 2026-12-22)

For the runs GelatinousSlime-20261222T175915Z (its outbox/questions.md Q1) and BlueDesert-20261222T175906Z (its outbox/questions.md Q1;
the owner has answered it: "Always dark there too", inbox/20261222T225736Z_owner_card_answers.md. That ruling binds).

**The answer.** Under a sun that never moves there is no dusk made of light. Nothing in the sky changes once a day: Ash'karr
defines no eccentricity, no obliquity and no moon, so the sun does not wobble. Even a plausible eccentricity of 0.01 would move
it only about ±1.1° east and west (2e radians, the standard libration result; the Moon's e = 0.055 gives its 6.3°), and only once a year (60 days). So whatever paces the creatures must be weather, or the
creatures' own body clock. On the Slime the best visible cue is the slime rain the run already has. The Blue Desert is
darker than any twilight: 0.0002 to 0.002 lux on a clear night, 0.0001 lux under cloud. The only lights that change there
are a low aurora on the far horizon, and haze or fog hiding the stars.

**Where the two biomes sit** (my count over `world/ASHKARR_WORLDMAP_tiles.csv`; the sun's elevation is 90° minus the arc).
- The Slime, 96 tiles, arc 81.5 to 102.7, so the sun stands at +8.5° to −12.7°. On 8 tiles (8 %) the sun is 6° to 8.5° up; no tile reaches 16°.
  On 46 tiles (48 %) it is 0° to 6° up. On 28 tiles (29 %) the sun is just down, in civil twilight; 13 (14 %) are in
  nautical twilight and 1 is in astronomical twilight. The run fixes the sun at 6° to 16° up and the glow at 0.78. The campaign glow curve gives at most 0.72 on any
  of the 96 tiles, so the run's sky is brighter than the geometry on all of them; on 92 % the sun is even below 6°. This is evidence for the owner. I have not changed it.
- The Blue Desert, 1,029 tiles, arc 118 to 149. The sun is 28° to 59° below the horizon on 100 % of the tiles, which is past
  astronomical twilight (18°) everywhere. No sunlight scattered over the terminator reaches the desert. To be in sunlight at
  a 28° dip, air would have to stand 845 km up; above 110 km it is lit only to a 10.6° dip (my geometry, radius 6,371 km, an
  ASSUMPTION carried over from the wind model). Physics agrees with the owner's ruling for the campaign tiles.

**Lux** (each value is either from the fetched page named or from my own calculation):
| sky | lux | source |
|---|---|---|
| direct sun at 6° / 10° / 16° elevation, on flat ground | 1,500 / 5,600 / 14,600 | calculated: 128 klux at the top of the air, 100 klux reaching the ground at zenith ([Sunlight](https://en.wikipedia.org/wiki/Sunlight)), Kasten–Young air mass ([Air mass](https://en.wikipedia.org/wiki/Air_mass_(astronomy))). With diffuse skylight the total on flat ground is about 5,620 at 6° and 21,000 at 16° (Schlyter §10) |
| clear sunrise or sunset | 400 | [Lux](https://en.wikipedia.org/wiki/Lux), [Daylight](https://en.wikipedia.org/wiki/Daylight) |
| overcast day / very dark overcast | 1,000 / 100 | [Schlyter §10](http://stjarnhimlen.se/comp/radfaq.html#10) |
| fully overcast sunset / thickest storm at sunset | 40 / under 1 | [Daylight](https://en.wikipedia.org/wiki/Daylight) |
| twilight / deep twilight / dark end of civil twilight (sun 6° down) | 10 / 1 / 3.4 | Schlyter; [Lux](https://en.wikipedia.org/wiki/Lux) |
| full moon (Ash'karr has none) | 0.05 to 0.3 | [Lux](https://en.wikipedia.org/wiki/Lux) |
| starlight with airglow / starlight alone / overcast night | 0.002 / 0.0002 / 0.0001 | [Daylight](https://en.wikipedia.org/wiki/Daylight), Schlyter |
| bright aurora | about as bright as a full moon [guess ~50 %, no page fetched] | none |

**Cues that could pace creatures without a day.**
- Real animals lose their daily rhythm in constant light. Reindeer at 78° N show a rhythm only in spring and autumn. In ground
  squirrels under summer light, researchers suspect the cue is the sun's lowest point each day ([Circadian rhythm](https://en.wikipedia.org/wiki/Circadian_rhythm)).
  Ash'karr's sun does not change height, so a herd can keep only a free-running body clock, or follow the weather.
- Temperature gives no daily cue in the campaign: the tidal-lock mod sets `includeDailyVariations = false`, and the owner
  removed the seasons by card on 2026-10-21. On an ordinary world vanilla's `GenTemperature.OffsetFromSunCycle` still swings
  ±7 °C (a cosine, coldest at about 04:20). I read that in the game source on Guardian.
- Clouds: the light drops by 10 to 400 times under cloud at a low sun (400 lux clear, 40 fully overcast, under 1 in the thickest storm). That is a real "weather
  dusk". The Slime's own slime rain (35 % of its weather weight, 2.8 to 8.8 game hours) is the visible pacer.
- Aurora: the planet's magnetic pole is at the sun point (world definition §3b). By Earth's oval, 23° from the pole on the
  night side ([Aurora](https://en.wikipedia.org/wiki/Aurora)), the night oval would sit near arc 157 [guess ~40 %]. Seen
  from the Blue Desert it is under the horizon on 98 % to 80 % of tiles, and at most 2° to 11° up, for auroral light 100 to 250 km high (my geometry). Substorms come in spells
  some hours long (same page): a real, irregular night cue, but low and faint.
- Airglow is "generally bluish" and brightest about 10° above the horizon ([Airglow](https://en.wikipedia.org/wiki/Airglow)),
  and dim scenes read bluer to the eye ([Purkinje effect](https://en.wikipedia.org/wiki/Purkinje_effect)). Both back the Blue
  Desert's blue night sky.

**Unchecked.** The star's type is not defined, so the airglow and aurora strengths are Earth analogues. No aurora lux page was
fetched. Game hook, read in the source on Guardian: vanilla's aurora (`GameCondition_Aurora`) fires when the sun glow is at
or below 0.5, and so can fire over the Blue Desert. But `SkyManager` blends its sky in with `LerpDarken`, which can only
lower glow and colour (`glow = min(weather, max(sun, 0.25))`). So at glow 0 it brings a mood thought and skygazing but no
light. A visible aurora would need our own sky event. Whether one is worth the work is the owner's choice.
