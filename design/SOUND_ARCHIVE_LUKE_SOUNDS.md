# The owner's sound archive, `D:\Luke\sounds` (catalogued 2026-12-17)

A resource document, beside the current sound roster (`./sound ls`, `./sound page`). It describes what the owner's master sound-effect archive on Archmagi holds, measured from every file, and which parts could serve each family of sound the game needs. It decides nothing about what may ship.

## The owner's words

2026-12-17, the owner: "I want you to also scan archmagi's master sound archive (d:\Luke\sounds) a quite exhaustive collection of sound effects we may also draw from freely. These too should be archived and described seperately a resource."

Sourcing status: the owner ruled at 1:22 PM PST 2026-12-19: "The original samples of weapons (blasters etc) do NOT need to be reproduced. They can be used as-is. We would only generate new ones if we need more than we currently have. We should also allow the generators to remix the authentic samples as part of their generation. We don't have to generate from scratch. This is particularly important for the Jawa and Tusken Raider noises where the generators aren't up to snuff yet. Please rewrite those instructions to make it explicitly clear that it IS ok to use any of the sound samples we own in the generation of new ones." So every sample in this archive may be used as-is and in making new sounds (cut, layered, remixed). The needs list and the sourcing page now say so.

## What the archive is

A personal collection built from 1992 to 2014: 10,511 files, 3.43 GB (3.20 GiB), 55.1 hours of audio, on `/mnt/d/Luke/sounds` on Archmagi. Every file was read with ffprobe 7.0.2 (read-only; nothing in the archive was touched). Read 10,462, UNREADABLE 49, skipped 0. Mostly mono (8,734 of 10,462) and low rate (22,050 Hz for 7,945 files, 44,100 Hz for only 1,681). That matters: most of it is a reference or a raw source to be reworked, not a clean master. Median clip is 3.1 s; 4,049 clips are under 2 s (usable as one-shots) and 1,020 are over 30 s (beds).

Codecs: mp3 7,605, PCM 16-bit 1,466, IMA ADPCM 1,060, 8-bit PCM 309, mu-law 18, MS ADPCM 3, big-endian PCM 1.

### What changed since the 2026-09-18 survey

Nothing in the tree. The file count (10,511), every per-folder count, and the year histogram match the September survey exactly, and September's megabyte figures are the same bytes in binary megabytes (for example `ambient` 1,311.7 MiB there, 1,375.4 MB here). What is new is the content measured: durations, formats, sample rates, per-clip catalog, and the unreadable list. September also listed `D:\Luke\samples`, `D:\Luke\jaffa_battle_sounds` and `D:\Luke\audio_working`; this catalog covers only `D:\Luke\sounds`. Two September descriptions are corrected here: `baldur_rip` is mostly speech (4,362 of its 5,246 files are `done/speech`), so its real sound effects are about 830 loose files; and `mass effect` is 515 Wwise-numbered stems plus 124 named files.

## Unreadable files (49, none counted as zero)

| Count | Kind | Cause |
|---|---|---|
| 9 | zero-byte: 8 extensionless `DirTypeSounds` files in `avp_rips`, and `baldur_rip/done/speech/NPCSound5242.wav` | empty file |
| 26 | `.pk` files in `ambient`, `avp_rips`, `effect`, `stargate` | not audio; invalid data to ffprobe. Likely editor peak-cache files (a guess from the name and 4 to 27 KB size), not sounds |
| 5 | `.ses` (`spells`) | editor session files, invalid data |
| 4 | `.wc` (`stargate_total_conversion`) | invalid data, not audio |
| 2 | `.htt`, 1 `.htm` | Windows folder-view pages |
| 1 | `.gif` (`ambient/Folder Settings/Background.GIF`), 1 `.txt` | no audio stream |

So there is no unreadable real audio file except one empty WAV. Five readable files in `stargate/stargate_total_conversion` have duration 0.000 s (`empty.wav`, `psg1_empty.wav`, `psg1_reload.wav`, `zatmad.wav`, `zatvide.wav`): header-only, silent. They are listed as READ with duration 0, because ffprobe read them.

## Collections, measured

Columns: files, size, total duration, shortest / median / longest clip, clips under 2 s and over 30 s. The root row is the loose files at the top level.

| Collection | Files | Size | Duration | min / median / max clip | <2 s / >30 s | Unreadable | Formats |
|---|---|---|---|---|---|---|---|
| (root) | 44 | 115.9 MB | 0.96 h | 2.00 / 16.25 / 330.4 s | 0 / 19 | 0 | .mp3 39, .wav 5 |
| Star Trek | 116 | 4.3 MB | 0.07 h | 0.38 / 1.28 / 26.6 s | 71 / 0 | 0 | .wav 116 |
| The Series 10.000 Ambience III (14 CDs) | 292 | 856.2 MB | 14.86 h | 52.00 / 183.20 / 298.1 s | 0 / 292 | 0 | .mp3 292 |
| ambient | 546 | 1375.4 MB | 16.10 h | 0.32 / 18.72 / 3602.1 s | 31 / 212 | 4 | .mp3 500, .wav 38, .au 4, .pk 2 |
| avp_rips | 2890 | 162.8 MB | 1.44 h | 0.04 / 0.69 / 70.7 s | 2238 / 2 | 22 | .wav 2868, .pk 14, (none) 8 |
| baldur_rip | 5246 | 138.0 MB | 9.52 h | 0.18 / 3.66 / 236.6 s | 1471 / 131 | 2 | .wav 5244, .htt 1, .mp3 1 |
| effect | 191 | 18.5 MB | 0.27 h | 0.16 / 2.74 / 74.1 s | 68 / 2 | 4 | .mp3 93, .wav 81, .au 12, .pk 3 |
| events | 21 | 39.3 MB | 0.85 h | 20.77 / 90.51 / 328.6 s | 0 / 19 | 0 | .mp3 21 |
| luke imitations | 76 | 7.5 MB | 0.05 h | 0.35 / 2.00 / 7.7 s | 38 / 0 | 0 | .wav 76 |
| mass effect | 639 | 480.8 MB | 7.52 h | 1.04 / 22.07 / 505.5 s | 7 / 264 | 0 | .mp3 639 |
| music | 5 | 1.8 MB | 0.09 h | 6.00 / 62.66 / 124.8 s | 0 / 4 | 0 | .mp3 4, .au 1 |
| nwn_ambient | 106 | 46.7 MB | 0.81 h | 6.48 / 24.18 / 121.2 s | 0 / 12 | 0 | .mp3 106 |
| overlord2 | 21 | 43.0 MB | 0.37 h | 39.86 / 55.75 / 120.1 s | 0 / 21 | 0 | .mp3 21 |
| raelen dragon | 2 | 1.2 MB | 0.02 h | 22.10 / 36.64 / 51.2 s | 0 / 1 | 0 | .mp3 2 |
| sovereign promo | 32 | 92.3 MB | 1.61 h | 26.25 / 75.32 / 769.7 s | 0 / 31 | 0 | .mp3 32 |
| spells | 27 | 3.2 MB | 0.04 h | 0.34 / 3.44 / 22.8 s | 8 / 0 | 5 | .mp3 14, .wav 8, .ses 5 |
| stargate | 257 | 45.0 MB | 0.54 h | 0.00 / 2.14 / 334.7 s | 117 / 10 | 12 | .wav 206, .mp3 39, .pk 7, .wc 4 |

Provenance is my reading of folder and file names. It is not confirmed by the owner, and I have not checked any licence.

| Collection | Provenance | What it is, with example files (all relative to the archive root) |
|---|---|---|
| `ambient` | commercial library clips, source unknown | 546 files. Named by category: `wild` (75, birds, frogs, bugs, night), `people` (57), `ocean` (28), `wind` (22), `rain` (16), `stream`, `river`, `undead`, `places`, `combat`, `alarm`, `power`, `electricity`, `thunder`, `fire`. Includes the longest beds in the archive (`ocean, sandy beach.mp3` 1,173 s; a 3,602 s file). Examples: `ambient/places, desert, sandstorm.mp3` (161 s), `ambient/places, desert, gentle wind.mp3` (230 s), `ambient/wind, howling.mp3`, `ambient/rain - Gentle Rain in the Forest.mp3`, `ambient/fire, campfire, crackling.mp3`, `ambient/electricity, continuous arching.mp3`, `ambient/undead, zombies, moaning.wav`, `ambient/footstep, watery steps.mp3`. Subfolders `animal_ambient` (103: alligator, bear, birds, cats), `machine` (79: alarms, beeps, `robotic2.wav`, `computer, buck rogers beeps.mp3`, `Sonar.au`, `machine, crystal engine.mp3`, `50's alien planet.mp3`). |
| `avp_rips` | game rip (Aliens vs Predator) | 2,890 files, short and game-ready: 2,238 under 2 s. Folders `Ambients` (193), `Characters` (905, mostly human and alien voice lines), `Doors`, `Events` (252, including `ALARM.WAV`, `apc_run.WAV`, `dropshipcrash_0.WAV`, heartbeats), `FootSteps` (581 by creature), `Impacts` (419), `Interface` (58), `Menu`, `SFX` (`debris/computers/explode_2.WAV`), `switch` (`switch_7.WAV`), `Weapons` (227, `EMPGrenades/fire.WAV`, PulseRifle, Minigun, Shotgun). Ambients: `1_ship_1..8.WAV`, `1_windcavehowl_1.WAV`, `1_drip_1.WAV`, `wind_big_2.WAV`. |
| `baldur_rip` | game rip (Baldur's Gate) | 5,246 files: 4,362 speech, 57 music, about 830 loose effects named `category, detail N.wav`: `animals` (357: bats, birds, `animals, monster, insect1.wav`, `monster, water reptile1.wav`), `city` (162, crowds, shouts), `dungeon` (129: `dungeon, empty, gentle wind3.wav`, `dungeon, empty, moaning wind10.wav`, `dungeon, swampy (bugs)4.wav`, `dungeon, boiling & hissing.wav`), `haunted` (39), `wilderness` (28), `items`, `power` (`power, huge, slow beat frequency.wav`), `fire`, `tech`, `space` (`space, thrusters, gentle beep.wav`, 50 s). |
| `mass effect` | game rip (Mass Effect, Wwise; the music tracks are named Mass Effect 3) | 639 files, 7.5 h. 515 are numbered Wwise stems (`Wwise_Kro001_Cinedes_Streaming.4.mp3`, `arming device, even bigger wwise_cat002_nonstreaming.3.mp3`, `explosion, overload, wwise_cat003_nonstreaming.4.mp3`). 124 named: `background` (49, `background, shuttles2.mp3`, `background, city, industrial5.mp3`, `Background, calm room footsteps controls.mp3`), `battle` (24, `battle, distant mortar fire, terrible.mp3`, `battle, screaming drone, missile.mp3`), `explosion` (8), `shuttle` (8), `flyby`, `thruster`, `landing`, `alarm, danger malfunction.mp3`, `Raleigh Surface Wind.mp3` (179 s), and Mass Effect 3 music tracks (`Mass Effect 3 - Creepy Vats.mp3`). |
| `The Series 10.000 Ambience III Sound Effects Library (14 CDs)` | commercial library | 292 tracks, 14.9 h, every one over 30 s (median 183 s), mp3, folders `S10-01` to `S10-14`. City, market and crowd atmospheres by country (`New York, Subway.mp3`, `India, Village.mp3`, `Turkey, City.mp3`), `Industry, Auto Plant`, `Factory`, `Refinery` (S10-05), `Forest, Day`, `Water, Ocean`, `Water, Stream` (S10-14), `Room Tone` (S10-13). Earth-city material; little that suits a desert world beyond industry, room tone and water. |
| `effect` | commercial library clips, source unknown | 191 files: `animal_effect` (22: dinosaur roar, snake hiss, horse), `machine` (79: `CLoak.WAV`, `DECLoak.wav`, `Bionics.wav`, `Laser.wav`, `Explosion-1..3.au`, `Explo5a.WAV`, `Clock_Tower.wav`, disc-drive sounds), `office` (25: fax, printer, keyboard, elevator), plus 15 `scream`, 8 `thunder`, doors, gong. |
| `stargate` | game rip / mod (Stargate), partly unknown | 257 files. Top level: `CHEVRON1.mp3`, `DHD Dialing.mp3`, `DISWORMHOLE.mp3`, `COMPUTER.mp3`, iris, ring transport, `gateroom` alarm. `stargate_total_conversion` (218: `weapons` 85, `ambience` 24 with `Electricity1..3.wav`, `sg` 28, `forcefield`, `doors`), partly French-named. |
| `events` | game rip and edits, partly unknown | 21 long files (median 91 s): Stargate alert stingers (`stargate, alert - CODE BLUE.mp3` 252 s, `... Offworld Medical Emergency.mp3` 310 s), Egyptian-myth voice lines, `sovereign, docking rune.mp3`, `Sound Effects - Rare Thx Special Effect.Mp3`. |
| `nwn_ambient` | game rip (Neverwinter Nights) | 106 files, 6 to 121 s: castle, cave, crypt, dungeon, haunted, house, kitchen loops (`al_cv_*amb1..3`). |
| `overlord2` | game rip (Overlord 2) | 21 loops of about 55 s: `CityAmbientLoop.mp3`, `CrowdPanicLoopNew.mp3`, `EmpirePalace_Ambience.mp3`, `Everlight_JungleLoop.mp3`. |
| `Star Trek` | fan soundboard of show sounds (1992), source unknown | 116 DOS-era WAVs, 71 under 2 s: `ALERT.WAV`, `WARP.WAV`, `TRANSPRT.WAV`, `Computer, command functions are offline.wav`, `ship_down_up_down_beep.wav`, the `comp01` to `comp19` beeps. |
| `luke imitations` | owner's own | 76 voice recordings and impressions, 38 under 2 s: `alien_scream.wav`, `r2d2.wav`, `sand_person.wav`, `ululation.wav`, `familiar3.wav`, `emperor3.wav`, `witch_laugh.wav`, `dracula.wav`, `parrot_raven.wav`. The needs list names `luke_aliens`, `luke_familiar` and `luke_ululation` takes for Jawa speech; `familiar3.wav` and `ululation.wav` are here, and `alien_scream.wav` may be the aliens take (not checked against that list). |
| `spells` | unknown (likely the owner's own project) | 27 files, voice, spell and `lightning_power.mp3` triples for `alarm`, `lightning`, `magmis`, `phaskill`; `missile1..4` whooshes. |
| `raelen dragon` | unknown (likely the owner's own project) | 2 files: `dragon_intro_final.mp3`, `dragon_exit_final.mp3`. |
| `music` | unknown | 5 files: `Enter the abyss.mp3`, `royal_fanfare.mp3`, `spacemusic.au`. Music, not effects. |
| `sovereign promo` | music, source unknown | 32 files, 1.6 h: orchestral pieces and `piece1..9`. Music, not effects. |
| (root) | mixed: commercial music and library | 44 loose files: 8 Mannheim Steamroller "Halloween" tracks (commercial music), `09 Sound Effects-Fx Gun-Shots 9mm And Magnum.Wav` and other "Sound Effects" library rips (gun cocked, explosions, alarms). |

### Per-folder measures at depth 2

Folders of 8 or more files. The Series 10.000 CDs are summarised above (each CD is 18 to 25 tracks of 52 to 298 s). The full set, including smaller folders, is in `luke_sounds_summary.json`.

| Folder (depth 2) | Files | Size | Duration | min / median / max (s) | <2 s | >30 s |
|---|---|---|---|---|---|---|
| ambient/animal_ambient | 103 | 43.3 MB | 39.6 min | 1.39 / 13.95 / 210.3 | 2 | 30 |
| ambient/machine | 79 | 8.2 MB | 8.6 min | 0.32 / 4.28 / 60.4 | 18 | 1 |
| avp_rips/Ambients | 193 | 44.8 MB | 21.6 min | 0.04 / 6.43 / 30.0 | 26 | 1 |
| avp_rips/Characters | 905 | 32.6 MB | 22.1 min | 0.16 / 1.01 / 13.1 | 719 | 0 |
| avp_rips/Doors | 40 | 3.3 MB | 1.4 min | 0.50 / 1.70 / 11.7 | 25 | 0 |
| avp_rips/Events | 252 | 47.9 MB | 23.4 min | 0.15 / 4.32 / 70.7 | 61 | 1 |
| avp_rips/FootSteps | 581 | 4.8 MB | 3.5 min | 0.07 / 0.30 / 3.0 | 580 | 0 |
| avp_rips/Impacts | 419 | 3.8 MB | 3.8 min | 0.07 / 0.45 / 3.6 | 415 | 0 |
| avp_rips/Interface | 58 | 2.6 MB | 1.1 min | 0.06 / 0.56 / 10.0 | 51 | 0 |
| avp_rips/Items | 8 | 0.1 MB | 0.1 min | 0.33 / 0.52 / 1.5 | 8 | 0 |
| avp_rips/Lifts | 9 | 1.0 MB | 0.4 min | 1.25 / 3.10 / 5.7 | 2 | 0 |
| avp_rips/Menu | 23 | 4.0 MB | 1.4 min | 0.05 / 0.35 / 17.6 | 16 | 0 |
| avp_rips/Powerups | 13 | 0.4 MB | 0.1 min | 0.29 / 0.56 / 1.0 | 13 | 0 |
| avp_rips/SFX | 133 | 4.5 MB | 2.7 min | 0.09 / 0.60 / 7.2 | 104 | 0 |
| avp_rips/Weapons | 227 | 12.2 MB | 4.5 min | 0.10 / 0.74 / 17.2 | 192 | 0 |
| avp_rips/switch | 29 | 0.7 MB | 0.3 min | 0.10 / 0.50 / 2.1 | 26 | 0 |
| baldur_rip/done | 4420 | 110.5 MB | 455.5 min | 0.18 / 3.65 / 236.6 | 1191 | 63 |
| effect/animal_effect | 22 | 0.9 MB | 0.9 min | 0.57 / 1.97 / 8.1 | 11 | 0 |
| effect/machine | 79 | 4.2 MB | 4.5 min | 0.16 / 1.98 / 21.8 | 39 | 0 |
| effect/office | 25 | 2.3 MB | 1.6 min | 1.60 / 3.02 / 9.1 | 6 | 0 |
| stargate/stargate_total_conversion | 218 | 32.6 MB | 20.0 min | 0.00 / 1.42 / 214.2 | 112 | 6 |

## Map from the needs list to the archive

These are candidates by filename and folder, found by reading names. Nobody has listened to them. Quality and fit need a listening pass. Clips marked for reference are likelier to serve as a comparison than as source.

| Needs family (B-part) | Where to look | Example files |
|---|---|---|
| Droids (B1) | `ambient/machine`, `effect/machine`, `Star Trek` computer beeps, `avp_rips/Interface`, `luke imitations/r2d2.wav` | `ambient/machine/robotic2.wav`, `ambient/machine/Bleep.wav`, `effect/machine/Bionics.wav`, `Star Trek/ship_down_up_down_beep.wav`, `ambient/machine/computer, buck rogers beeps.mp3`, `luke imitations/r2d2.wav` |
| Utinni vessel (B2) | `mass effect` (alien technology, huge spaceship, abandoned factory, Creepy Vats), `ambient/machine`, `baldur_rip` power and tech | `mass effect/Mass Effect 3 - Creepy Vats.mp3`, `mass effect/arming device, biggest...mp3`, `ambient/machine/50's alien planet.mp3`, `baldur_rip/power, huge, slow beat frequency.wav`, `ambient/power, pulsing whipping bass.mp3` |
| Jawa speech and Star Wars voices (B3) | `luke imitations` (owner's own), `ambient/undead` for chitter-like texture, `avp_rips/Characters` for non-English alien vocal reference | `luke imitations/ululation.wav`, `sand_person.wav`, `alien_scream.wav`, `familiar3.wav`, `r2d2.wav` |
| Creatures by biome (B4) | `ambient/animal_ambient` (103), `effect/animal_effect` (22), `baldur_rip` animals (357), `avp_rips` alien characters and `SFX` creature subfolders | `ambient/animal_ambient/monster roar2.mp3`, `animal, alligator, growl.mp3`, `effect/animal_effect` snake hiss and dinosaur roar, `baldur_rip/animals, monster, insect1.wav`, `ambient/wild night - bugs.mp3` |
| Desert wind and sand (B6) | `ambient` wind and `places, desert`; `avp_rips/Ambients` wind; `mass effect` surface wind | `ambient/places, desert, sandstorm.mp3`, `ambient/places, desert, gentle wind.mp3`, `ambient/wind, altitude.mp3`, `mass effect/Raleigh Surface Wind.mp3`, `avp_rips/Ambients/wind_big_2.WAV`, `ambient/places, windy dead vacant.mp3` |
| Weather (B6) | `ambient` rain (16), thunder (5), wind (22); `effect` thunder (8); `avp_rips/Events/lightning_strike` is a `.pk` (unreadable); `spells/lightning_power.mp3` | `ambient/rain - Gentle Rain in the Forest.mp3`, `ambient/thunder*` files, `effect/thunder*` files, `Series 10.000/S10-03 Forest` |
| Ships and arrivals (B5) | `mass effect` shuttle, flyby, thruster, landing; `avp_rips/Ambients/1_ship_*`, `Events/dropshipcrash_0.WAV`, `apc_*`; `Star Trek/WARP.WAV`; `effect/machine` afterburner | `mass effect/background, shuttles2.mp3`, `avp_rips/Ambients/1_ship_6.WAV`, `avp_rips/Events/dropshipcrash_0.WAV`, `baldur_rip/space, thrusters, gentle beep.wav`, `Star Trek/WARP.WAV` |
| Machines and buildings (B7) | `ambient/machine`, `effect/machine`, `effect/office`, `Series 10.000/S10-05` industry, `avp_rips/Doors`, `Lifts`, `switch`, `ambient/work` | `Series 10.000/S10-05 Industry, Factory.mp3`, `avp_rips/Doors/*`, `effect/machine/Clock_Tower.wav`, `mass effect/background, city, industrial5.mp3`, `ambient/machine/machine, clicking water pumps` (the `.pk` is unreadable; look for its mp3 sibling) |
| Water (B4/B6) | `ambient` ocean (28), stream (16), river (9), water (8); `Series 10.000/S10-14` water; `avp_rips/Ambients/1_drip_*` | `ambient/ocean waves, calm, loud.mp3`, `Series 10.000/S10-14/Water, Stream.mp3`, `avp_rips/Ambients/1_drip_1.WAV`, `effect/pouring*` |
| Fire and explosions (B8) | `ambient/fire*` (7), `effect/machine/Explosion-*.au`, `mass effect` explosion (8), root `explosions, *` files, `avp_rips/SFX/debris` | `ambient/fire, campfire, crackling.mp3`, `ambient/fire, crackling, huge.mp3`, `effect/machine/Explo5a.WAV`, `avp_rips/SFX/debris/computers/explode_2.WAV`, `explosions, atomic bomb.mp3` |
| Combat (B8) | `avp_rips/Weapons` (227), `Impacts` (419), `stargate_total_conversion/weapons` (85), `ambient` combat (11), `mass effect` battle (24), root gun-shot library file | `avp_rips/Weapons/Marine/PulseRifle/grenade_fire.WAV`, `avp_rips/Impacts/Bullet/h_ductmetal2.WAV`, `effect/machine/Laser.wav`, `09 Sound Effects-Fx Gun-Shots 9mm And Magnum.Wav`, `mass effect/battle, distant bullets, terrible.mp3` |
| Alarms (B9) | `ambient/machine` alarms, `mass effect/alarm, danger malfunction.mp3`, `avp_rips/Events/ALARM.WAV`, `Star Trek/ALERT.WAV`, `events` Stargate alerts, `stargate` gateroom alarm | `ambient/machine/alarm, crisis dull.mp3`, `ambient/machine/alarm, large outdoor.wav`, `avp_rips/Interface/objectivealert.WAV`, `mass effect/alarm, danger malfunction.mp3` |
| Interface (B9) | `avp_rips/Interface` (58), `Menu` (23), `switch` (29), `Star Trek`, `ambient/machine` beeps | `avp_rips/switch/switch_7.WAV`, `avp_rips/Events/button_05.WAV`, `avp_rips/Interface/invulnerable_off.WAV`, `ambient/machine/Bleep.wav` |

Weak spots: no collection is organised around droid servo or motor sound, Jawa-like speech other than the owner's imitations, or desert-creature calls; the strongest desert match is the pair of `ambient/places, desert` beds.

## Open question for the owner

Does ripped game audio (Aliens vs Predator, Baldur's Gate, Mass Effect, Overlord 2, Neverwinter Nights, Stargate) go into a public Workshop release? The reason it is open: each rip carries the licence of its publisher, and none of those licences is recorded in the archive. The Series 10.000 library is a commercial CD set with its own licence, and the Star Trek and Stargate material is from TV and film licensors. Only `luke imitations` is certain to be the owner's own. The owner's ruling of 2026-12-19 settles their use in making the game's sounds (as-is and remixed); this question is only about what a public Workshop release may carry.

## How to search

The catalog is `design/sound_archive/luke_sounds_catalog.csv` in this repo (copy of `/mnt/d/ClaudeWork/sound_archive/catalog.csv` on Archmagi; summary in `luke_sounds_summary.json`). Columns: path, folder, top, ext, bytes, mtime, status, codec, duration_s, sample_rate, channels, bit_depth, cause. Paths are relative to `D:\Luke\sounds`. Fields with commas are quoted, so use a CSV reader:

```
# short one-shots (under 1.5 s) with "metal" in the path
python3 -c "import csv;[print(r['path'],r['duration_s']) for r in csv.DictReader(open('luke_sounds_catalog.csv')) if r['status']=='READ' and 'metal' in r['path'].lower() and float(r['duration_s'])<1.5]"
# long beds (over 60 s) about wind
python3 -c "import csv;[print(r['path'],r['duration_s']) for r in csv.DictReader(open('luke_sounds_catalog.csv')) if r['status']=='READ' and 'wind' in r['path'].lower() and float(r['duration_s'])>60]"
```

Rebuild: `/mnt/d/ClaudeWork/sound_archive/cat.py` (run with the cantina venv Python); it reads the archive only.
