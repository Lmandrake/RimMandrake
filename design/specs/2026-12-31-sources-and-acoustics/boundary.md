# BOUNDARY: the sources of a biome's sound and its acoustics, Design Version 0.1.0

The user's design of 2026-12-31, 3:10 PM: "separate source from acoustics. Let the sources speak for themselves, let the
acoustics modify those sources appropriately." The whole message: `design/truestore/his_words/sound.md` and the commit of
this page.

Code: `src/RimMandrake/CreatureBehaviors/Source/Sound/RM_BiomeSoundKernel.cs`, `src/RimMandrake/CreatureBehaviors/Source/Sound/RM_BiomeSoundExtension.cs`,
`src/RimMandrake/CreatureBehaviors/Source/Sound/RM_VoiceExtension.cs`, `src/RimMandrake/CreatureBehaviors/Source/Sound/RM_SoundFilterAcoustics.cs`,
`src/RimMandrake/CreatureBehaviors/Source/Sound/RM_MapComponent_BiomeSound.cs`, `src/RimMandrake/CreatureBehaviors/Source/Sound/RM_BiomeSoundPatches.cs`,
`src/RimMandrake/CreatureBehaviors/Source/Sound/RM_BiomeSoundLog.cs`, `src/RimMandrake/CreatureBehaviors/prove_biome_sound_live.py`,
`src/RimMandrake/Utils/sound/voices.py`, `src/RimMandrake/Utils/sound/call_log.py`, `src/RimMandrake/Utils/lint_engine_members.py`.
Tests: `src/RimMandrake/CreatureBehaviors/selftest_biome_sound.py`, `src/RimMandrake/Utils/sound/selftest_sound_voices.py`,
`src/RimMandrake/Utils/sound/selftest_call_log.py`, `src/RimMandrake/Utils/selftest_lint_engine_members.py`.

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
| `RM_BiomeSoundLog.cs` | the log of what was played, from whom, and in which form. Off in play. Lines: `call`, `answer`, `alarm`, `unseen`, `liquid`, `carried` (a sound that a mechanic plays), `loop` (the loudness of a wind), `moving` (a loop with a place), `heard` (what the engine gave out), `stopped` (the caller is gone), `hush`, `hush-over` |
| `Utils/sound/voices.py`, `voices.json` beside this page | where each clip is cut from, who owns it, and its loudness; it cuts the clips and puts them through the door of `./sound`. `voices.py owners` prints the table of owners |
| `prove_biome_sound_live.py` (CreatureBehaviors) | the live proof of this page in a running game, and the call log for a recording (`--ear`) |
| `Utils/sound/call_log.py` | a recording for the ear from the calls that a live game made, through the game's own engine; the logs of the two recordings of 2026-12-31 lie in `live/` beside this page |

## ACCEPTS

- **a-biome-with-data.** A BiomeDef with `RM_BiomeSoundExtension`. A biome with no such data sounds exactly as it did.
- **any-animal.** A beast with no `RM_VoiceExtension` calls with the `soundCall` that its race has already, by a common nature.
- **clips-as-wav.** The ring after a call needs a clip that the game can read (WAV). A clip in another format plays with the
  high tones taken away and the echo, and its ring stops with the clip.

## PROMISES

Each has a test of its name in `selftest_biome_sound.py`, with no game.

- **the-data-of-a-biome-is-whole.** Every sound that a biome or a beast names exists; a biome with its own wind lets no wind loop of the base
  game play beside it; a biome with still air has no voice of wind.
- **near-is-plain.** A sound from inside the picture is played as recorded.
- **far-takes-the-form-of-the-biome.** A sound from outside the picture loses its high tones, gains the echo and the ring of the
  biome, and falls in loudness, more with each cell of distance. The same clip is used near and far.
- **a-beast-calls-in-its-hours.** A beast calls in its own hours, and an empty map is quiet.
- **the-near-ones-call-more.** Of the beasts of a kind, one near the camera calls more often, and a far one still calls.
- **a-crowd-is-bearable.** No more calls in a minute than the biome's own number (`callsPerMinute`); a kind of many
  animals calls only a little more than a kind of few. An alarm is heard also when the number is reached.
- **liquid-follows-nearness.** The voice of a liquid comes from its own cells and grows as the camera comes near them. With no
  such cell near, it is silent. Each liquid has its own voice.

## HELD BY THE LIVE PROOF

These need a map. `prove_biome_sound_live.py` prints a row for each (the row in brackets); no test without a game holds them.

- **a-call-has-a-caller.** Each call comes from the place of a living, spawned animal that is awake and stands. When it dies or
  leaves the map while it calls, its voice stops. (`calls-from-real-pawns`, `a-dead-caller-is-silent`)
- **wind-is-the-map's-wind.** The loudness of a wind voice follows `Verse.WindManager.WindSpeed`. In a calm it is silent. Which
  voice is heard follows what stands near the camera: trees, bare rock, loose sand, buildings. (`wind-follows-the-wind`, `wind-has-its-voice`)
- **still-air-has-no-wind.** A biome with `stillAir` has wind speed 0, except beside a machine that makes wind. (`still-air`)
- **hush-stops-the-living.** While `RM_MapComponent_SilenceCue` holds the map silent, no beast calls by itself and no unseen
  living thing is heard. Wind and liquids go on. (`the-sentinel-silences`, `the-sound-comes-back`)
- **a-beast-warns-of-the-hush.** A kind with `criesBeforeHush` gives its alarm at the moment when the map falls silent: the ollareth.
  (`a-beast-warns-of-it`)
- **a-swimmer-is-heard-in-travel.** A beast under the sand rumbles while it moves and for 2 seconds after, and not while it lies still.
  (`only-a-moving-swimmer`)
- **heard-from-under-the-sand.** A voice with `fromUnderSand` is heard while its beast swims under the sand and cannot be seen: the muurrok.
  (`heard-from-under-the-sand`)
- **costs-little.** The work is in the frame, not in the tick, on the map in view only, and it looks at the animals and at the
  ground a few times a second. (`cost-is-small`, `a-crowd-is-bearable`)
- **each-part-has-its-switch.** Mod Settings hold a switch and a volume for creatures, wind, liquids and the acoustics, and a
  switch for the acoustics on all other sounds of the map. With a part off, the base game's own sound comes back. (`the-switches-work`,
  `the-switch-of-the-wind`, `the-switch-of-the-liquids`; no row reads the volumes, nor that the base game's sound comes back)
- **an-alarm-and-an-answer.** A beast that is hurt, flees or attacks gives its alarm (`a-hurt-beast-cries`, for a blow). A beast answers a call
  of its own kind: the lines `answer` of the call logs in `live/`.
- **speed-does-not-change-the-pace.** Calls are paced in the time of the listener, not in ticks, so speed 3 is no din. (the row of this name)

Read in the code, and measured by nothing:

- **a-herd-is-heard-when-it-comes.** The wait for the next call of a kind is a part of its mean time, so it shortens as beasts come.
- **random-of-the-game-is-untouched.** The pace uses its own random numbers.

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
- Each clip stays one file for near and far, so a new recording by the user is one file.
- The Unity types that the game loads (`UnityStubs.dll`) have fewer members than the Unity files that we compile against. A call of a missing
  one fails only in play, in every sound of the map. `winbuild.py` refuses such a DLL (`lint_engine_members.py`).
- What the engine gives out for a voice can be read after its filters and before its loss by distance. So the live proof measures the filters
  there, and the loss by distance follows from the engine's own rule (`near` / distance), which `call_log.py` holds.

## What the live games showed (2026-12-31, headless, the small list of each biome, map 250 x 250)

| promise | Fever Wood | Stillsand |
|---|---|---|
| calls come from living animals on the map | all | all |
| calls off screen take the far form | all | all |
| calls a minute | 3.6 to 6.8, by 12 to 17 beasts | 1.0 to 1.7, by 6 beasts |
| one clip near, and 66 cells off screen (filters only; the distance comes on top) | -27.7 dB, 4166 Hz; -45.4 dB, 1818 Hz | -27.0 dB, 3991 Hz; -44.6 dB, 1848 Hz |
| 60 beasts more | 18 calls a minute, 2 voices at once | 13 calls a minute, 3 voices at once |
| cost in each frame, as played and with 60 beasts more | 0.016 ms, 0.007 ms | 0.012 ms, 0.020 ms |
| wind | speed 0, no loop | speed 0.06: loudness 0.00; speed 3.81: open 1.00, sand 0.81; cloth 0.22 among 51 walls, 0 on bare sand |
| liquid | no pool 0; over a pool 0.54; 30 cells beside it 0.17 | no liquid |
| the same crowd at speed 1 and at speed 3 | 24 and 20 calls in a minute | 12 and 4 |
| a beast that gets one blow | it cries | it cries |
| a caller that is killed | its voice stops | its voice stops |
| the silence of the sentinel | one scream, then 0 calls in 40 s and no bed; both come back | no sentinel |

The rows are printed by `prove_biome_sound_live.py --biome <RM_Biome> --out <folder>`; a later run may read other numbers on another map.
