# Sound needs: the master list (2026-12-17)

The live record of every need, its candidate samples and its locked official sound is now the sound roster
(`./sound ls`, `./sound page`; `design/specs/2026-12-19-sound-roster/boundary.md`), seeded 2026-12-19 from this page,
our mods' SoundDefs and the generator runs. This page stays as the 2026-12-17 inventory and its reasons.

The owner asked on 2026-12-17: "make one big master sounds need document please and save it in the design docs area as a
markdown", and then: "That sound spec doc should also take inventory of the sounds the game and these mods already
come with".

This page is the one list of every sound the game needs, with what already exists beside it. It is the input for
Cantina, the HanSolo variant that makes sounds from a spec (`~/dev/HanSolo/design/specs/2026-12-17-cantina/design.md`).
Each family below becomes one Cantina sound spec (the `.voice.yaml` form of
`~/dev/MandrakeAudio/droid_synth/specs/`) once the owner picks it and writes its bar.

**How it was made.** Five read-only scouts on 2026-12-17 read the game data on Archmagi, every def under `src/`, the
design docs under `design/`, the tickets, the owner's rulings and the MandrakeAudio project. Counts are tag counts from
XML unless a line says otherwise. Nothing here was heard: "has sound" means a def names a sound, not that it sounds right.

## How to read the state column

| State | Meaning |
|---|---|
| OWNED | our own audio ships in the mod |
| PROTO | rendered by us, not yet judged by the owner |
| APPROVED / REJECTED | the owner's ear ruled on it |
| STAND-IN | the def plays a vanilla or donor clip (often pitched); it works but is not ours |
| SPECCED | designed on paper, nothing rendered |
| WISH | asked for or proposed, no spec |
| NONE | the thing exists in the game and makes no sound of its own |
| CUT | the owner or a design removed it |

## Rulings that bound this list

- 2026-10-03 15:06Z, the owner: "Just use vanilla for now, don't even bother retuning. We haven't really started all the
  sound work yet, and that's ok." And 2026-10-04 04:25Z: "Just use vanilla until we get around to sound work." Every
  STAND-IN below is allowed by these rulings; none is a final decision.
- 2026-11-09, the owner's goals: "our goals of Star Wars sounds (weapons, explosions, spaceships, alien voices, droid
  voices, ambient scifi settings, alien landscapes, and if at all possible... Jawa chatter!). But at first we're
  focusing on the droid voices." (`~/dev/MandrakeAudio/research/2026-11-09_gpt_ten_experiments_prompt.md:9-12`)
- 2026-11-09, canon Star Wars audio may be a reference and may ship in the Star Wars tiers
  (`~/dev/MandrakeAudio/research/2026-11-09_gpt_review_prompt.md:25-27`). A packed vanilla clip is referenced by its
  `clipPath`, never extracted (`design/RimMandrake/sound_sourcing_options_2026-10-02.md`).
- 2026-12-19 1:22 PM PST, the owner: "The original samples of weapons (blasters etc) do NOT need to be reproduced. They can be used as-is. We would only generate new ones if we need more than we currently have. We should also allow the generators to remix the authentic samples as part of their generation. We don't have to generate from scratch. This is particularly important for the Jawa and Tusken Raider noises where the generators aren't up to snuff yet. Please rewrite those instructions to make it explicitly clear that it IS ok to use any of the sound samples we own in the generation of new ones." So it IS ok to use any sound sample we own (the
  `D:\Luke\sounds` archive, the droid corpus, the Armoury blasters, his voice takes) in making new sounds, cut,
  layered, remixed or whole; an original sample that does the job is used as-is, and a sound is generated only where
  we need more than we have. This replaces the sourcing page's old "reference only" rule for the archive and the
  droid corpus. Whether a public Workshop release may carry ripped or commercial clips is not part of this ruling: it
  is the open question in `design/SOUND_ARCHIVE_LUKE_SOUNDS.md`.
- 2026-12-01 18:41Z, droids first sound like Star Wars droids, "LONG before we make any emotional language or agreed upon
  meanings".
- 2026-12-07 18:34Z: "Gemini is uniquely able to interact with audio files. It has the ability to natively LISTEN to
  audio like other models SEE images… If only it could emit native audio too"
- "Sound is never judged solo"; it is judged with the owner present (the Abyss tickets).

---

## Part A. What already exists

### A1. RimWorld 1.7 and the five expansions

Read from `Data/<Expansion>/Defs/` on Archmagi. Clips are packed in Unity bundles; these are definitions we can name.

| Expansion | SoundDefs | SongDefs |
|---|---:|---:|
| Core | 597 | 42 |
| Royalty | 60 | 13 |
| Ideology | 99 | 1 |
| Biotech | 175 | 0 |
| Anomaly | 171 | 13 |
| Odyssey | 131 | 8 |
| **Total** | **1,233** | **77** |

What a Star Wars desert mod can reuse today:

| Need | Vanilla and DLC sounds that exist |
|---|---|
| Animal voices (Call, Angry, Wounded, Death) | Core: Dromedary, Cobra, Iguana, Rhinoceros, Elephant, Warg, Cougar (no Call), Bear, Tortoise, Boomrat, Rodent, Monkey, Thrumbo, Muffalo, Bison, Horse, Donkey, Goat, Sheep, Wildboar, Duck, Goose, Chicken, Chick, Dog, Cat. Insects: Megascarab, BigInsect, Spelopede. Odyssey: Alligator, Frog, Gorilla, Macaw, Megavole, Wolverine, Otter, Penguin, Pinniped, Crab, and nine birds (Sparrow, Crow, Bluebird, Quail, Flamingo, Peacock, Swan, Heron, Vulture). Ideology: Dryad and its castes. Anomaly horror voices: Revenant, Shambler, Ghoul, Devourer, Chimera, Gorehulk, Nociosphere, Noctol, Sightstealer, fleshbeasts. |
| Machine voices (droid stand-ins) | Core mechs: Centipede, Scyther, Pikeman, Termite. Biotech: Militor, Lifter, Constructoid, Fabricor, Agrihand, Cleansweeper, WarUrchin, Paramedic, Warqueen, Centurion, Diabolus. Odyssey drones: Hunter, Wasp, Sentry. Nothing R2-like (no chirp or whistle voice). |
| Humanlike | Biotech gene voices Pigskin and Furskin; baby crying and giggling; birth and labour; berserk trance; throne speech. |
| Weather | Wind: Clear, Fog, Storm, Desolate. Rain, TorrentialRain (Odyssey), thunder on and off map, Tornado, AltitudeWind. **No sand or hot-wind sound: Odyssey's Sandstorm reuses `Ambient_Wind_Storm`.** |
| Fire and explosions | FireBurning, the flamethrower set, 11 Core explosions (Bomb, Stun, Flame, EMP, Smoke, GiantBomb, Rocket, Vaporize, Thump, two firefoam), 7 mortar sounds, Anomaly meat explosions. |
| Weapons | 13 firearms, charge rifle, charge blaster, charge lance, inferno and thump cannons, bows, grenade, molotov; Royalty plasma and mono swords and Zeus hammer; Biotech slugthrower, spiner, needle gun, mini flameblaster, hellsphere cannon; orbital beam. |
| Ships and vehicles | Odyssey gravship (engine start, loop, stop, antigrav loop, retro thrusters, landing servos, touchdown, launch, land, engine ambient); Core shuttle (landing, leaving, crash landing, idle, takeoff); drop pods (fall, impact, open, leaving). **No wheeled or hover vehicle engine.** |
| Machinery | Moisture pump, water mill, wind turbine, geothermal, generators, scanners; Biotech pumps (hemo, glucosoid, psychofluid), growth vat, gene assembler, mech charger; Odyssey oxygen pump and ancient vent; work sustainers (construct metal, machining, smith, smelt, brew, cook, surgery). |
| Alarms | Thin: `MechanoidsWakeUp`, activator countdown and proximity, security door, bombardment pre-impact. |
| Biome ambience | Only night and day insects and wind. **Desert and ExtremeDesert ship no ambience at all.** |

Third-party mods on the test list add almost nothing: Harmony, RimBridgeServer, the camera mod and Character Editor ship
0 SoundDefs; Camera+ ships 2.

### A2. Our own mods today

| Mod | Audio files | SoundDefs | What they are |
|---|---:|---:|---|
| RimStarWars/SWBestiary | 585-586 | 577-597 (the scouts' counts differ; see Gaps) | about 90 per-species voice sets `RSW_Pawn_<Species>_<Event>` |
| RimStarWars/Armoury (KotOR donor, "staged for retirement") | about 407-440 | 304 | blasters (about 120), lightsabers and blades, ship engines (16), ship weapons (43), land vehicles (18), ship ambience creaks and hums (17), doors (10), shields, holograms, GUI. Ship and vehicle defs are marked "do NOT deploy until it retires". |
| RimStarWars/StarWarsRaces | 15 | 3 | the "SandP" devolved voice (Call, Wounded, Death), used only by `RSW_SandVoiceGene`, which no xenotype carries |
| RimStarWars/StarWarsPatches | 4 | 4 | Lumi blast doors |
| RimMandrake biome mods | 14 | about 80 | almost all point at vanilla clips, pitched; our own audio is `RM_ScaldBreath` (TerminalBiomes), the mantis call (TheRot) and files in LanternDeeps and TheRot |
| **RimStarWars/Droidworks** | **0** | **0** | no sound fields, no SoundDefs, no C# sound calls |
| **RimUtinni (all 36 mods)** | **0** | **0** | |
| SongDefs anywhere | | **0** | RimTunes plays the game's music; `Config/RimTunes/` is empty |

### A3. Prior sound designs and inventories (link, do not copy)

| Document | What it holds |
|---|---|
| `design/RimMandrake/sound_sourcing_options_2026-10-02.md` | the first count (about 75-90 clips over about 35 SoundDefs), the machine's audio assets, four sourcing routes. Predates the 2026-10-03 vanilla ruling and the biome rewrites. |
| `design/RimMandrake/music_protocol.md` | music through RimTunes |
| `~/dev/MandrakeAudio/design/utinni_vessel_soundspec.md` | the Utinni vessel, the nine gods and the Narrator bed, with the owner's brief verbatim |
| `~/dev/MandrakeAudio/research/2026-12-01-rimworld-droid-audio-coverage.md` | droids: 11 acoustic archetypes by 16 event categories; the corpus (2,018 reference files) |
| `~/dev/MandrakeAudio/design/droid_voice_candidates.md` | a voice card per droid family |
| `~/dev/MandrakeAudio/droid_synth/specs/*.voice.yaml` (9) | droid specs with the owner's approved and rejected anchors |
| `~/dev/MandrakeAudio/research/utinni_sound_audit.md` | RimUtinni's hook points and placeholders |
| `~/dev/MandrakeAudio/docs/MANDRAKE_VOICE_RECORDING_SHEET.md` | the owner's voice-take cue list |
| `design/RimMandrake/atmospheric_base_mod_definition.md` §3 | the AtmosphericBase sound channel (beds, stings, acoustic territory) |
| `design/Jawa/mods/required_mods.md` lines 1131-1160, 1248-1286 | audio mods adopted and rejected |
| `~/dev/HanSolo/design/specs/2026-12-17-cantina/design.md` | Cantina, the Maker-and-Listener loop that will make these |

---

## Part B. What is needed

Families are ordered by the owner's stated priority: droids first, then the vessel, races and creatures, the world, and
the rest. Each row names the events that need a sound, the state, and the source.

### B1. Droids (59 races, 80 PawnKinds, 0 sounds) — first priority

The races (`src/RimStarWars/Droidworks/Defs/Races_*.xml`) by chassis family: Battle 18, Heavy 18, Labour 10, Astromech 5,
Protocol 3, Probe 2, Primitive 2, Power 1. Every droid inherits Human and makes no droid sound.

**Events every droid needs** (coverage plan §2): idle chatter; social positive and negative; curious query; order
acknowledged; happy; warning and alarm (including low power under 15%); angry and combat; pain (including the ion-stun
stutter); death and shutdown (unbootable, detonation, power run out); boot and reboot; restraining bolt clamp and
remove; data-spike hack loop with success and fail stingers; memory wipe (with the vocoder-glitch quirk); charge hum and
full-charge chime; a locomotion loop per chassis (mouse zip, astromech wheel, probe repulsor, heavy servo, spider
clatter). Per-droid variation: pitch ±10-14% keyed by `thingIDNumber`. Chatter is built from 2-5 syllables per
utterance in C#; drama events get 4-6 authored variants.

| Archetype | Races | Sound wanted | State |
|---|---|---|---|
| `astromech_classic` | Astromech, R-8009, 3C, IT | R2 and BB-8 style whistles, ring-mod chirps, 35-55 Hz burbles | APPROVED (Wave 1 idle, about 80-85% R2 proximity) |
| astromech "clear cousin" | the family voice | 10 discourse briefs and 3 signature tokens (double-blip, chord, ping) | PROTO (90 phrases, no pick) |
| `astromech_grumpy` | T3-M4, Salvage Assist | raspier, lower astromech | REJECTED Wave 1; Wave 2 PROTO, unjudged |
| `mouse_mse` | MSE-6 | two independent harmonic stacks, quack-barks | REJECTED Wave 1 (Round 1 "wrong"); Wave 2 PROTO |
| `power_gonk` | GNK | the "gonk" honk, baritone formant, power-cell thrum | REJECTED Wave 1; Wave 2 PROTO |
| `probe_viper` | KX-12 utility and assassin, G0-T0 | radio rasp, scan sweep, repulsor hum | REJECTED Wave 1 (`probe-xw` "close"); Wave 2 PROTO |
| `pit_primitive` | DUM pit, G2 repair, Junker | clipped nasal chatter, servo clank, "Jawa frantic comic timing" | REJECTED Wave 1; Wave 2 PROTO |
| `insect_buzz` | Pistoeka buzz, Muckraker crab, DSD1 spider | metallic saw, chitter, drill | REJECTED Wave 1; Wave 2 PROTO |
| `util_medical_labor` | FX-7, KM1 mining and excavation, GE3 and Imperial labour | clinical telemetry beeps, pneumatic hiss | APPROVED (Wave 1) |
| `heavy_assault` | Droideka, Destroyer, Assault Mk I and IV, Devastator, Sentinel, Demolition, LR-57 | sub-bass servo groan, target-lock ping, shield-charge hum | APPROVED (Wave 1 idle) |
| `battle_cadence` | B1 family, BX, AQ, patrol | speech droid ("Roger roger"): Droidese cadence or vocoded English, undecided | WISH (Piper TTS prototype) |
| `protocol_tactical` | Protocol, Tactical, HK, KX security, MagnaGuard, B2 | "Oh dear" register; same open choice | WISH |

Also: six Wave 1 misses kept as original voices with no droid yet (`cargo_horn`, `telemetry_modem`, `junker_squeak`,
`scout_chirp`, `chopper_kazoo`, `geiger_crawler`); per-family A/B voice cards for KM-1, KX-12, Sentinel, GE3, T3, HK,
Droideka, MagnaGuard, Demolition and the primitives (`droid_voice_candidates.md`, choices prefilled, not owner-confirmed).
Body foley is rendered apart from the voice.

Robotic creatures outside Droidworks borrow vanilla mech voices: `RM_CathedralRoach` (Scorcher), `RM_LivingBolt` and
`RM_HullBolt` (Scyther), `RM_Borehulk` (Tunneler), `RM_Watcher` (Scyther, no Call); `RM_Piinnok` and
`RM_AncientServitor` have NONE.

### B2. The Utinni vessel (SPECCED, nothing rendered)

The owner's brief, 2026-09-18, verbatim: "This is ancient tech different than modern Star Wars stuff. We intend it to
sound like huge ancient bronze and brass sounds, heavy flanks and ultra bass thrums and strange rising and falling
breathing sounds. The sound should be layered so that we can alter different layers individually. The deeep steady low
thrum should be able to increase and decrease in tempo for overall energy level. Sometimes the breathing should have
faint almost voices whispering. When the ship is threatened a profoundly ancient, huge, metallic boom should sound like a
city sized bell. Another deep metallic sound warns of impending ship launch."

| Layer | Sound | State |
|---|---|---|
| L1 keel-thrum | sub-40 Hz thrum with bronze overtones, about 5 tempo steps for energy | SPECCED |
| L2 breath | rising and falling breath, a depth axis, faint "almost voices" | SPECCED |
| L3 bronze body | flank creaks and settling clanks | SPECCED |
| L4 Bell of Threat | a "city sized bell", strike-intensity variants | SPECCED |
| L5 launch-herald | a deep rising metallic voice before launch | SPECCED |
| nine god layers | Ishko, Mobunloo, Ohm, Oomo, Ozzik, Rekko, Shkaar, Tabaa, Zizzik; each on a favour-to-anger axis | SPECCED |
| Narrator bed | a unique bed under his words | SPECCED |
| summons motif | calls the Jawa to review | SPECCED, no mechanic found |
| dying state | pitch and tempo falling at different rates | WISH |

First deliverable named in the spec: replace the placeholder clips of `RUT_HumLayers.xml` (Rust Cathedral hum).

### B3. Star Wars races and Jawa speech

- **Jawa speech (Jawaese).** Today it is text only: `src/RimStarWars/JawaVoice/` puts Jawaese bubbles with an English
  gloss on SpeakUp interactions. No audio. The owner wants "Jawa chatter!" (2026-11-09). A probe was proposed: performed
  language at tape-speed 1.25, 1.5 and 1.8 from the owner's `luke_aliens`, `luke_familiar` and `luke_ululation` takes,
  for calls, bargaining, reactions, summons, disputed price, excited discovery and warning
  (`~/dev/MandrakeAudio/research/2026-11-09_gpt_ten_experiments.md:395-411`). State: WISH. Known fault to fix first:
  the bubbles fire on `INITIATOR_faction==PlayerColony`, so they leak onto player droids and non-Jawa colonists.
- **Jawa pain, death and combat voice.** WISH. Realistic Human Sounds covers humans only, so Jawa stay silent under it;
  options listed, undecided (`required_mods.md:1150-1156`).
- **The other 69 species** are xenotypes of Human (`StarWarsRaces/Defs/XenotypeDefs/RimMandrakeXenotypes.xml`). Only a
  few carry a vanilla voice gene: Bothan and Wookiee (`VoiceRoar`), Gamorrean (`VoicePig`), Gand (dryad voice),
  Geonosian and Kubaz (insect voice), and Ewok, Gungan, Ithorian, Nelvaanian and Tusken (`Outland_UnusualSpeech`).
  The rest fall through to the human voice. State: NONE.
- **The Tusken** have a ready voice set unused: `RSW_SandVoiceGene` and its 15 SandP clips are wired to no xenotype.
- **Canon sound notes in the reference sheets** (`design/RimStarWars/canon_references/*/description.md`), reference only:
  Gand, Herglic ("hauum" blowhole), Kowakian monkey-lizard (shrill laughter, mimicry), Gutkurr ("between a roar and a
  hiss"), Hrumph, Blarth, Can-cell (jet-engine buzz), krayt dragon cry, Kwazelmaw roar, Cathar growl, Feeorin, Rancor,
  Wampa roars.

### B4. Creatures by biome

459 roster species over 28 BiomeDefs; 215 make no vocal sound. `RSW_` species mostly have SWBestiary voices
(117 voiced, 11 silent); `RM_` species are mostly silent or vanilla stand-ins (125 voiced, 200 silent); `RUT_` 0 of 4.
About 150 more race defs sit in no roster (mostly sea beasts and TerminalBiomes extras, nearly all silent). 52 creatures
fly in; about 21 of them are silent.

No design names a signature animal per biome. The few creature-level signatures in the defs are named; elsewhere the
top-weight row stands in.

| Biome | Species | Silent | Signature or top rows | Designed sound |
|---|---:|---:|---|---|
| Greentide | 32 | 5 | RM_Illisk, RM_Yammeth (flier), RSW_Gizka | humming grove: trees at different pitches, owner-approved 2026-09-22 ("that's pretty magical"); buildable |
| Stillsand | 22 | 13 | RM_Vekka, RM_Qorrax, RSW_Kreetle, RSW_WarWyrm | sand-swimmer rumble growing with size; owner: "Focus on wind and sand noises and then ominous rumbling"; bone harps; singing dunes in 0.2.0 |
| Warscar | 15 | 4 | RM_Tetchik, RSW_Mynock | a humming projector ring when the ship is near |
| Sleeping Ice | 4 | 1 | RM_Zhissa, RSW_Wampa, RSW_Tauntaun | zhissa: a low grumble under the ice, growing; a blue-white snap |
| Cracked Lands (Flooded Canyon) | 13 | 2 | RSW_SandPillar, RSW_Gornt | tarruq call: "long low tones the canyon carries"; STAND-IN built |
| Webwork | 6 | 5 | RM_Vennick, Skennet, Quarrok | a hush, "owed" |
| Fever Wood | 19 | 3 | RM_Thornbug, Kasselith, RM_Chellow | sentinel crown hum (STAND-IN built); each bird its own call; chellow "like a lamp with a bellows" |
| Rust Cathedral | 4 | 1 | RM_CathedralRoach, RM_LivingBolt | "A circuit board the size of a country, humming to itself in its sleep" (STAND-IN hum layers) |
| Wastes | 21 | 15 | RM_Scumslider, Gripper, Frethik | storm dosimeter clicks, cinderwire crackle and whine (STAND-IN) |
| Pyrelands | 16 | 3 | RSW_Gizka, RSW_Nuna, RM_FireHawk (flier, silent) | distant burn tied to the burn line (WISH) |
| Twilight Sea | 22 | 21 | RM_Niim, Noolim, Pallu (fish) | none |
| Grey Sea | 9 | 9 | RM_Nissik, Grusk, Thollim | none |
| The Chill | 10 | 10 | RM_Heemin, Fessu, Krellik | none |
| The Scald | 10 | 10 | RM_Eesh, Doss; signature RM_Saal | scald breath (OWNED) |
| Contagion | 23 | 21 | RM_Gawpsack; apex RM_Gorekite (flier) | none |
| The Rot | 20 | 3 | RM_Shambles, Dustveil | coil hum; a ping whose pitch tells the core's soundness |
| Blue Desert | 12 | 10 | RM_Vekkit, Utikka, Ossivel | ossivel choir silence alarm, virr's rising pitch: CUT 2026-10-23 |
| The Forge | 14 | 5 | RM_Dhoggur, Colossal Aerofleet | the forge voices: turbine throb, vent cough, boiling-rain hiss, basalt tick, glass singing, cracking pulse, phase stinger, nodule click (STAND-IN built) |
| Miasma | 40 | 18 | RM_Karravel; signature RM_Ollamane | wet click-and-chitter of the arthropod floor, swarm hum, channel slap |
| Long Shade | 55 | 14 | RSW_Bantha, RSW_Sketto, RM_Dunejelly | heat and footfall beds |
| Abyss | 16 | 3 | RM_Lirrith, RM_Gharrek | gharrek quill rattle before the lunge; gusts and the Dark muffling all sound (spike built; "Ship on, adjust later", 2026-10-31) |
| Lantern Deeps | 12 | 10 | RM_Shoal, Sipper | a persistent hum, stone that answers a half-beat late; owner: "natural caverns that grumble and moan are great" (STAND-IN `RUT_DeepHum`, `RUT_DeepChorus`) |
| The Sump | 10 | 8 | RM_SumpMouse, Gulveth | derrick creak; the click and its pause letter (none today) |
| Gelatinous Slime | 11 | 1 | RM_Gelatid, Gappo | faint moving-through sound |
| Weeping Stones | 24 | 0 | RSW_Ollopom, RM_Murrin; apex RM_Vhakk | "An oasis is heard before it is seen": wind through vanes, a chord per oasis (not built) |
| Leaning Scrub | 58 | 17 | RM_Fuzzrunner, RSW_Gorg family | tikkit click-chorus; the Stall silences it; owner: "A rich soundscape of bugs and birds and stranger animals in the wind" (2026-09-28); built |
| Cauldron | 22 | 5 | RSW_Neebray (flier), RM_Garsulix | Vexxiss bellow CUT; vapour hiss CUT |
| Umbra | 1 | 1 | RUT_BurnerAscendant (apex) | none |

Other creature wishes: the Ikee pet "a tiny, wrong sound" (`design/V2_DREAMS.md:2171`); RimUtinni's living bolt
(per-band voice), coolant eel, cathedral and scar roaches, fire-hawk, furnace-beast (`utinni_sound_audit.md:169-186`).

### B5. Ships, vessels and arrivals

| Thing | Events | State |
|---|---|---|
| Utinni fall-line wrecks (`RUT_FallWreckIncoming_*`), `RM_WreckFallIncoming` | descent, impact, slag; a low rising anticipation sound about 100 ticks before impact (`fall_line_arrival_mechanism_spec.md:228`) | STAND-IN (vanilla skyfaller) / SPECCED |
| Landed wrecks; Crawler Road wrecks | ticking hot metal, groaning | STAND-IN (`RSW_WreckMetalTick` pitched `UI/TickTiny`, provisional) |
| Jawa return tow (`RUT_JawaReturnTow`), ship break | tow engine, arrival, hull breaking | NONE |
| Cargo hoist | rope, cage and pulley, "a sound, a fade" | WISH |
| Rust Cathedral borehulk | grinding horn `RM_BorehulkGrind`, travelling rumble `RM_LineCycleRoll` | ticketed |
| Ship shield generator | hum, hit, overload, collapse | STAND-IN hum; hits and collapse NONE |
| Gravship landing, keel hoist, ship vermin | engine, landing, winch | NONE (no sound code) |
| Star Wars ships (YT-1300, Gozanti, corvette) | engine and interior ambience | donor KotOR clips held back, not deployed |

### B6. Weather and biome ambience

- 59 WeatherDefs: almost all borrow vanilla wind and rain; about 15 have no ambient at all (among them `RM_Stall`,
  `RM_AbyssDark`, `RM_ContagionBurn`, `RM_RoilWeather`, `RM_MiasmaWeather`, `RM_SurgeWeather`, `RUT_DuneHaze`).
- **The sandstorm has no sand.** `RSW_SW_Sandstorm` and `RSW_SW_DrySandstorm` name `AmbientWind_Storm`, which may not
  resolve (vanilla is `Ambient_Wind_Storm`), and vanilla has no sand sound. A desert world needs: sand hiss, saltation,
  gust impacts, hot dry wind, dune song. Stillsand already plays `RM_SandHiss` and `RM_SandSaltation` (STAND-IN) from C#.
- 37 GameConditionDefs set no start, end or ambient sound. Wanted: forge pulse, canyon flood (STAND-IN roar), smoky sky
  (fire roar), dark aurora, settling, tidal flooding.
- Biome ambience: 5 of 43 BiomeDefs set `soundsAmbient` (Webwork, Fever Wood, Greentide, Pyrelands, Gelatinous Slime);
  Sleeping Ice is silent on purpose. Vanilla's desert has none either. The owner's 2026-11-09 priority: "rich ambient
  backgrounds for many biomes".
- Pyrelands black rain: nothing called for yet.

### B7. Machines and buildings, by mod

| Mod | Things | Events | State |
|---|---|---|---|
| FlowWorks | pumps (3 tiers), drill, tap; fountains; sprinklers; pool intake; sluice, five weirs, drawbridge and winches, canal doors; pipes and tanks; desalination, detox, tar refinery, still, vats | pump run, start and stop; drill whine; trickle and splash; river flow; gate and winch; weir breach rush; flood surge; tank fill; works running and fault | NONE (no SoundDef in FlowWorks) |
| Ignition | fire roar, firefoam, sprayer | roar sized to fire, pop, ignition | STAND-IN |
| ExplosiveKnockback | the whoosh | "One sound and one screen shake for each whoosh: a deep whump, then rushing air", sized by the burning area | SPECCED (vanilla flame blast for now) |
| KineticArms | rifles, thump cannon, shells | cast, tail, impact | STAND-IN |
| Graffiti | painting, scrubbing | spray hiss, scrub | STAND-IN (designation and cleaning sounds) |
| GimmeSomeSlack | aerial wires, shock floor | wire click, retract, snap, shock crack | STAND-IN; no shock sound |
| WreckedMachines | wrecks | sparks, groan | STAND-IN |
| ColdStorage, Cuisine | coolers, stasis lockers | cooler hum, locker seal and open | NONE |
| DeepDrill | drills | running | NONE |
| Stillsand | sun lance, giant skeletons | beam loop, bone-harp wind | STAND-IN |
| Scarlands | old-line turret, aerosol screen, geiger choir | shot, geiger tick, projector hum | STAND-IN |
| ExplosiveGrowth | trees | creak, split, pop, rupture | STAND-IN |
| EnvironmentalHazards | crack falls, tree falls, vent flash, tar pour | creak, crash, flash | STAND-IN |
| DivingInteraction | dive hatch, suit charger, collectors | hatch, dive, zap | STAND-IN |
| AtmosphericBase | beds, stings, acoustic territory | "include the hooks for different background sound effects (hum, ambient noise)" | SPECCED |
| RimUtinni island computer | consoles, crater ignition, command codes | "throb", instability cycle | SPECCED |
| Droidworks workshop | repair outcomes; charger | stingers (fine, honest, shoddy, neglected); nimbus hum | WISH |

### B8. Combat

- Blasters, lightsabers and ship weapons exist in the Armoury donor set (KotOR, staged for retirement). Owner goal:
  "weapons, explosions". By the owner's ruling of 2026-12-19 these original weapon samples are used as-is ("The
  original samples of weapons (blasters etc) do NOT need to be reproduced. They can be used as-is."); a new weapon
  sound is generated only where we need more than we have, and may remix them. No weapon sound of our own making exists.
- RimMandrake weapons and explosions are all vanilla; ExplosiveKnockback's whoosh is the one designed blast sound.
- Droid combat barks and target-lock ping: see B1.

### B9. Interface, letters, announcements, music

- **Music:** 0 SongDefs of ours. RimTunes is in dynamic mode with an empty config, so the game is "scoring the game right
  now with nothing of ours in it" (`design/V2_DREAMS.md:317`). Wanted: tags for `SW_Sandstorm` and `SW_DrySandstorm`;
  a desert score.
- **Plot announcements:** the eight `ScavengerEvents` incident workers, the ship-mind reveal
  (`GameComponent_ShipMemory.Reveal()`, "the ship stirs"), the antiquity reading loop. WISH.
- **Letters:** 14 LetterDefs, none with its own sound.
- **Droid interface chimes:** full charge, reprogram success and fail, clamp, boot, order acknowledged (throttled).
- **Phone alerts (outside the game):** owner 2026-11-23: "a real alert should use one of the louder noises I had
  indicated previously".

---

## Part C. A first order for Cantina

The owner picks. A proposal from what exists and what he asked for first:

1. **The six Wave 2 droid rebuilds** wait on his ear. They are PROTO now; his marks decide whether Cantina's first
   family is a droid one.
2. **Desert wind and sand**: the gap vanilla leaves (no sand sound, no desert ambience) and every desert biome needs it.
3. **The Utinni vessel L1 keel-thrum and L4 Bell of Threat**: fully specced, with his own brief, and the first named
   deliverable.
4. **Jawa chatter**: his "if at all possible"; it needs his voice takes first.
5. **FlowWorks water and machines**: a whole mod with no sound at all.

## Gaps in this inventory

- The SWBestiary counts differ between scouts (577 or 597 SoundDefs). One scout noted that 597 equals Core's total
  exactly, which may mean SWBestiary re-declares Core's SoundDefs; open its XML before counting it as new content.
- The Armoury file count differs (407 or about 440) by what each scout counted as a clip.
- Nothing was heard. No clip of ours was listened to for this page.
- C# sound hooks (`PlayOneShot`, sustainers) in about 35 mod `Source/` folders were not all read; a creature with
  "NONE" here may still make a sound from code.
- Human pain and death sounds were not traced (vanilla sets them on the race, not as named SoundDefs).
- `design/Jawa/narrator_corpus/` was not read.
