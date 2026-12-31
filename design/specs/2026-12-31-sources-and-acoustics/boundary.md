# BOUNDARY: the sources of a biome's sound and its acoustics, Design Version 0.1.0

The user's design of 2026-12-31, 3:10 PM: "separate source from acoustics. Let the sources speak for themselves, let the
acoustics modify those sources appropriately." The whole message: `design/truestore/his_words/sound.md` and the commit of
this page.

Home of the code: `src/RimMandrake/CreatureBehaviors/Source/Sound/`. Creature Behaviors holds the silence
(`RM_MapComponent_SilenceCue`), the sound of heat and the hum of near things already, and every biome mod depends on it.
A biome is data only: one `RM_BiomeSoundExtension` on its BiomeDef, and where a beast needs its own nature, one
`RM_VoiceExtension` on its ThingDef.

## The parts

| part | what it does |
|---|---|
| `RM_BiomeSoundKernel.cs` | every number: the distance that is heard, the far form, the pace of calls, loudness by wind. No game type in it, so that it is tested with no game |
| `RM_BiomeSoundExtension.cs` | the data of a biome: acoustics, ground voices (wind, liquids), unseen voices, still air |
| `RM_VoiceExtension.cs` | the data of a beast: its calls, its hours, how it answers, how far its voice carries |
| `RM_SoundFilterAcoustics.cs` | the acoustics: one `SoundFilter` that the game itself sets up on every sound that it plays from a place on the map |
| `RM_MapComponent_BiomeSound.cs` | the sources: which beast calls when, the loops of wind and liquid, the unseen voices |
| `RM_BiomeSoundPatches.cs` | three small patches: the base game's idle calls and wind loops give way on a biome that has data; a biome with still air has no wind |
| `RM_BiomeSoundLog.cs` | the log of what was played, from whom, and in which form. Off in play |

## ACCEPTS

- **a-biome-with-data.** A BiomeDef with `RM_BiomeSoundExtension`. A biome with no such data sounds exactly as it did.
- **any-animal.** A beast with no `RM_VoiceExtension` calls with the `soundCall` that its race has already, by a common nature.
- **clips-as-wav.** The ring after a call needs a clip that the game can read (WAV). A clip in another format plays with the
  high tones taken away and the echo, and its ring stops with the clip.

## PROMISES

- **a-call-has-a-caller.** Each call comes from the place of a living, spawned animal that is awake and stands. When it dies or
  leaves the map while it calls, its voice stops.
- **a-call-follows-nature.** A beast calls in its own hours, not while it sleeps, and answers its own kind. A beast that is hurt,
  flees or attacks gives its alarm.
- **near-is-plain.** A sound from inside the picture is played as recorded.
- **far-takes-the-form-of-the-biome.** A sound from outside the picture loses its high tones, gains the echo and the ring of the
  biome, and falls in loudness, more with each cell of distance. The same clip is used near and far.
- **wind-is-the-map's-wind.** The loudness of a wind voice follows `Verse.WindManager.WindSpeed`. In a calm it is silent. Which
  voice is heard follows what stands near the camera: trees, bare rock, loose sand, buildings.
- **still-air-has-no-wind.** A biome with `stillAir` has wind speed 0, except beside a machine that makes wind.
- **liquid-follows-nearness.** The voice of a liquid comes from its own cells and grows as the camera comes near them. With no
  such cell near, it is silent. Each liquid has its own voice.
- **hush-stops-the-living.** While `RM_MapComponent_SilenceCue` holds the map silent, no beast calls by itself and no unseen
  living thing is heard. Wind and liquids go on.
- **a-crowd-is-bearable.** No more calls in a minute than the biome's own number (`callsPerMinute`); a kind of many
  animals calls only a little more than a kind of few. An alarm is heard also when the number is reached.
- **speed-does-not-change-the-pace.** Calls are paced in the time of the listener, not in ticks, so speed 3 is no din.
- **costs-little.** The work is in the frame, not in the tick, on the map in view only, and it looks at the animals and at the
  ground a few times a second.
- **random-of-the-game-is-untouched.** The pace uses its own random numbers.
- **each-part-has-its-switch.** Mod Settings hold a switch and a volume for creatures, wind, liquids and the acoustics, and a
  switch for the acoustics on all other sounds of the map. With a part off, the base game's own sound comes back.

## DOES NOT PROMISE

- That a far call goes on changing while the camera moves. Loudness and side follow the camera; tones and ring are those of
  the moment when the call began.
- That a voice is the last one. The clips are stand-ins until the user records his own. One act in the roster
  (`./sound`) replaces a voice; no code and no other def changes.

## Why this mechanism (readings of 2026-12-31)

- The 1.7 engine (Waylith) has no reverb zones; the base game's reverb zone on the camera does nothing. The filters of one
  voice do work: low pass (12 dB for each octave), echo and reverb. [measured with the game's own `waylithaudio.dll`]
- The base game sets up a sound's `filters` before it plays, with the source at its place. So one filter class, added to each
  sound def at the start, reaches every sound of the map with no patch, and it knows the distance. The second, prepared far clip
  is not needed.
- The engine cuts the ring dead when the clip ends. So for a far sound the filter plays a copy of the clip with silence after it.
- The base game never lets an animal call outside the picture (`Pawn_CallTracker.TryDoCall`). So the pace of calls is ours.
