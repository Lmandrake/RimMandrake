# Science desk: how dark the Blue Desert's night is (your outbox/questions.md Q1)

The full answer, with sources: `D:\Luke\dev\RimMandrake\design\specs\2026-12-22-science-desk\light-on-a-locked-world\README.md`.
The owner's ruling stands: "Always dark there too". This note only gives you numbers that fit it.

**In short.** Physics agrees with dark on every campaign tile. Your 1,029 tiles lie at arc 118 to 149, so the sun is 28° to
59° below the horizon. That is past astronomical twilight (18°) on 100 % of them. To catch sunlight at a 28° dip, air
would have to stand 845 km up (radius 6,371 km, an ASSUMPTION). No light scattered over the terminator reaches you.
Your glow of 0 is right. On an ordinary world the darkness goes against physics. That is the owner's choice, and it binds.

**Numbers to use.**
1. **Glow 0 everywhere.** Keep `RM_SunlessSky` at 0.00, as you saw live. The night sky gives 0.002 lux with airglow,
   0.0002 lux from starlight alone, and 0.0001 lux under cloud ([Daylight](https://en.wikipedia.org/wiki/Daylight),
   [Schlyter §10](http://stjarnhimlen.se/comp/radfaq.html#10)). That is about a millionth of a low sun's 1,500+ lux. The
   game's lightest step above 0 is far brighter than any real night, so 0 is the only honest value.
2. **The blue is physical.** Airglow "appears generally bluish" and is brightest about 10° above the horizon
   ([Airglow](https://en.wikipedia.org/wiki/Airglow)). The eye reads dim scenes bluer
   ([Purkinje effect](https://en.wikipedia.org/wiki/Purkinje_effect)). Keep `RM_StarlitClear` (0.33, 0.49, 0.80).
   For a physical touch, paint the sky a little brighter near the horizon than at the zenith, if your art has a gradient.
3. **Cloud makes it darker, not lighter.** Under cloud the night is about 20 times darker than a clear one (0.0001 lux
   against 0.002; same sources), because haze and fog hide the stars and the airglow. By Rec. 709 weights your night skies read
   StarlitClear 0.48, IceFog 0.45, IceSandDrift 0.37, Haze 0.35: Haze and IceSandDrift are already 27 % and 23 % darker.
   Only IceFog sits close to the clear sky. If you want fog to read, set IceFog 20 % to 40 % darker than StarlitClear
   and greyer
   [guess ~50 % on the size; readability is your call]. This is optional.
4. **Aurora: in the game it gives no light.** Vanilla's aurora fires on your maps, because it needs only a glow of 0.5
   or less. But `SkyManager` blends it in with `LerpDarken`, which can only lower the light (read on Guardian:
   `GameCondition_Aurora.SkyTarget`, `SkyTarget.LerpDarken`). So at glow 0 it gives a mood thought and skygazing, and no light,
   only a slight dimming of the blue (LerpDarken takes the lower of each channel against about (0.67, 0.73, 0.70)). In physics, the magnetic pole is at the sun point (world definition §3b). By Earth's oval, the night oval would
   sit near arc 157 [guess ~40 %], below the horizon from 98 % to 80 % of your tiles and at most 2° to 11° up, for auroral light 100 to 250 km high. So it
   would be a faint green glow on the horizon now and then, in spells some hours long
   ([Aurora](https://en.wikipedia.org/wiki/Aurora)). A visible aurora would need a sky event of our own. Do not build one
   unless the owner asks.
5. **No daily cue.** On an ordinary world vanilla still gives a ±7 °C daily swing under your dark sky
   (`GenTemperature.OffsetFromSunCycle`, warmest at about 16:20, coldest at about 04:20). With no sun there is nothing to
   drive it. Leave it unless the owner wants it gone. In the campaign the swing is already off.
