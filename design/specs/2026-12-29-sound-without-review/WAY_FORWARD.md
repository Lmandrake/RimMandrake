# The way forward for sound, after the trial of December 31, 2026

Design Version 0.4.0 of "sound without review". Written on 2026-12-31 by the direct line
`RIMMANDRAKE_BIOME_SOUND_AS_A_SCORE_AND_A_RULE_AND`; on the same day a fresh judge
(`RIMMANDRAKE_SOUND_PAGE_A_FRESH_JUDGE_HEARS_THE_TWO_BIOME`) made both scores again and wrote §The first proof, §What makes
a collage and §What is weak. This page follows `ADVICE.md` and replaces its pick where the two differ.
A figure marked **measured** was counted by a program on this day. A line marked **guess** was not.

## What the user did and said

The user finished the six-minute trial on December 31, 2026, at 10:26 AM PST. He marked 30 of the 60 new clips, 1 of the 6
planted droid clips and 3 of the 6 base game clips. Then he said, at 10:29 AM and 10:31 AM PST:

> "MANY of the biome sounds were just white noise like staticy wind with very slight variations. Biomes shouldn't just be a slightly windy sound and that's that. It should be a rich symphony of calls, wind, rattles, etc. unique to that place. It should tell you a lot about a place. The animal noises were clearly produced with a synthesizer and rather poorly. The furnace beast just sounded like yet more white noise. The firehawk was a badly synthesized cry mixed with white noise. And yes, I've been expanding what I consider acceptable for droids mostly out of necessaity."

> "For animals, I think I can do a lot of recording myself with my voice to get us partly there, and then we can distort the animals the rest of the way. The worst droid voices ALSO have white noise added to them or via distortion of some kind of filter. I'm never going to want that. Sound files should be clean unless they actually DO represent wind or waves or something. And the ship backgrounds and tech noises had that same defect. Very few technological environments just have ambient growling white noise."

The trial's own table (`ADVICE.md` §The smallest trial) says for 18 or more marks: "The pick is wrong." He marked 30. The
planted clips failed, so the trial cannot say that an unmarked clip is good. The 30 marks stand, and they are recorded.

## What is recorded

- The 30 marked clips carry his refusal in the sound record, with the date and the place (`./sound show <need>` prints
  `[refused 2026-12-31]`). A refused clip is never locked again. Enforced by: `roster.py` `door`, test
  `t_verdict_refused_never_locks`.
- The 30 unmarked clips carry `passed-trial` and nothing more. No clip was locked. Enforced by: test
  `t_verdict_passed_is_no_approval`.
- No mod played any of the 60: each had one candidate and no lock (**measured**, 60 of 60). So nothing had to go back to
  an older sound.

## What the refused clips share

All 60 clips have one maker: the night run of 2026-12-19, in which Gemini wrote Python that builds each sound from sine
tones and filtered noise. None is a recording and none is a remix (**measured**, 60 of 60). All were levelled to the same
loudness for the trial. So the maker and the loudness cannot explain why one clip was marked and another was not.

| What was compared | marked (30) | passed (30) | Reading |
|---|---|---|---|
| Animal voice | 8 | 0 | every one refused |
| Biome bed | 4 | 2 | |
| Weapon, vehicle, hoist, machine | 12 | 6 | |
| Droid and droid workshop | 4 | 4 | |
| Weather and conditions | 2 | 3 | |
| Voice of a god, body of the old ship | 0 | 10 | every one passed |
| Old ship and old computer | 0 | 4 | every one passed |
| Interface | 0 | 1 | |
| A short event (under 5 s) | 14 | 7 | events are refused more than loops |
| A loop (the first 5 s were played) | 16 | 23 | |
| Program: plain steady noise over the limit | 12 | 20 | noise beds were NOT what he marked |
| Gemini: "a lot of noise" inside a sound of a thing | 16 | 3 | the strongest sign |
| Gemini: "mostly noise" | 5 | 11 | pure atmospheres passed more often |
| Gemini: no noise or a little | 9 | 16 | |
| Gemini: hard attack | 8 | 4 | |
| Gemini: soft attack | 11 | 18 | |
| Gemini: "it fits its name" | 17 | 20 | no difference |
| Sharp peak (above -10 dBFS at equal loudness) | 15 | 12 | no difference |

All rows are **measured**: the first eight from the names, the program rows by `noise.py` and the trial's own file, and
the Gemini rows by Gemini's ear on all 60 clips (it knew the name and the line of each, as the user did).

What follows from the table:

1. **He refuses a thing that is made of noise.** A clip that must be an animal, a tool or a weapon, and that Gemini hears
   as tones with a lot of noise mixed in, was marked 16 times in 19. This fits his words: "a badly synthesized cry mixed
   with white noise".
2. **A pure atmosphere passed, and it has the defect too.** 20 of the 30 unmarked clips measure as beds of plain noise: 8
   of the 10 voices of the gods and of the ship's body, both loops of the old ship and computer, both unmarked biome
   beds, all 3 unmarked conditions and 5 machines. He said afterwards that "the ship backgrounds and tech noises had that same defect". So "passed the trial" is
   not "clean".
3. **A judge that hears the name does not replace him.** Gemini said "it fits" for 17 of the 30 clips that he refused. In
   the check of the new scores, Gemini called a collage of real recordings "synthetic" and the old synthesized Stillsand
   bed "a real field recording". Gemini describes what is in a sound well. It cannot say whether a sound is real, and it
   cannot say whether he will like it.
4. **Guess:** the gods passed because nobody knows how a god in old bronze sounds. Everybody knows how an animal sounds.
   The nearer a sound is to something from life, the less a synthesizer can fake it.
5. **The planted clips, read again.** 5 of the 6 droid clips that he refused in September passed. His words explain it:
   he widened what he accepts for droids "out of necessaity". Of the 3 base game clips that he marked, one measures over the noise limit (the huge
   explosion) and one is a low engine bed (the waiting shuttle). His ear did not fail. His bar for droids had moved, and
   his bar for noise is stricter than the base game's.

## The clean-sound rule

His rule of 2026-12-31: a sound is clean. No white noise, hiss, static, bit crushing or noisy filter, in a droid, an
animal, a ship or a machine. Noise stands only in a sound of a thing that truly is noise: wind, waves, rain, steam, sand,
fire.

- The rule stands in the Truestore (`design/truestore/the_game.md` §The pillars) and on the boundary page
  `design/specs/2026-12-31-clean-sound/boundary.md`.
- Enforced by: `./sound add` and `./sound lock` (`roster.py` `door`, `noise.py`); tests `t_door_refuses_plain_noise` and
  `t_noise_measure_tells_a_bed_from_a_voice` in `selftest_sound_noise.py`.
- The measure: the share of a file's sounding time that is noise-like (flat inside each narrow band) and steady (its
  spectrum hardly moves in 128 ms). The limit is 35% of the time, and 1 second in all.
- The limit was set from his marks and from real recordings. Read on the whole files, as the door reads them
  (**measured**): the door refuses 11 of the 30 clips that he refused, among them 3 of the 4 refused biome beds and all 3
  refused furnace-beast voices. It passes all 773 real animal recordings of the base game. The table above counts the
  first 5 seconds, the part that he heard: 12 of 30 there.
- **It misses the fourth refused bed and both fire-hawk voices.** The Greentide bed reads 34% against the limit of 35%.
  The fire-hawk's death reads 0.98 s of plain noise against the limit of 1 second. The fire-hawk's hurt cry reads 0: it
  is a cry whose noise moves with the cry. By this measure a real hiss or growl looks the same: 3 real bison snorts of
  the base game reach the 35% and pass only because they are short. No program here tells a badly synthesized cry from
  a real harsh one. His ear, or a real source, does.
- **The door also refuses 21 of the 30 clips that he did not mark** (whole files). He said afterwards that the ship and
  machine sounds "had that same defect", so most of these are true catches by his rule, not false alarms; nobody has
  marked them one by one.
- A need that is the sound of a real noise says so: `./sound need set <need> noise=wind`. The door then lets a noise bed in.
- What breaks the rule today (**measured**): 38 of the 1,085 clips that mods play
  (`noise_census_2026-12-31.md`; all 38 are owned game and donor clips), and 134 of the 2,035 waiting clips (129
  generated, 5 remixed, 0 of the 1,095 owned ones). `./sound noise` prints the first list at any time.

## Which kinds our present way makes well enough

"Our present way" is code that builds a sound from tones and noise.

| Kind | May the present way go on? | Evidence |
|---|---|---|
| Interface tones, alarms, computer beeps, bells | Yes, as pure tones with no noise layer | 4 clips that Gemini heard as tones with no noise are unmarked: the trade chime, the full-charge chirp, the repair chime, the soft bell. His praise of the code-made R2-D2 sounds of 2026-12-01 stands. |
| Voices of the gods, the body of the old ship | The tonal part yes. The noise layer no. | All 14 passed, but 10 of them measure over the limit, and his words refuse a growling bed in a ship. Each one is made again without its noise layer, and the door checks it. |
| Droid speech | Left alone | Another run makes a grammar of droid speech from real droid sounds. |
| Animal voices | **No** | 8 of 8 refused. "clearly produced with a synthesizer and rather poorly" |
| Biome backgrounds | **No** | 4 of 6 refused, and all 6 measure as noise beds. "Biomes shouldn't just be a slightly windy sound and that's that." |
| Weapons, vehicles, hoists, machines | **No**, for an event that must sound like a real thing | 12 of 18 refused. Owned samples come first, as he ruled on 2026-12-19; none of the 1,095 waiting owned clips breaks the rule. |
| Weather and conditions | **No** | They are real noises (wind, fire, water). A real recording of the real thing is the honest source. |

## The other way: real sounds, cut, shaped and layered

This is how film sound is made, and `ADVICE.md` [8] [9] [10] says the same of creature voices.

1. **A source that he owns or that is free.** The user's own archive `D:\Luke\sounds` comes first: he said "draw from
   freely" (2026-12-17). No licence of it was checked, so it is for private use, and git holds no sound of it, only the
   path. Free: the Yellowstone Sound Library of the US National Park Service, whose page says the files are "public
   domain. They may be downloaded and used without limitation". Tried and set aside
   (**measured**): Wikimedia Commons answered most searches with "too many requests", and most of its bird recordings are
   CC BY-SA, which would bind the mod to the same licence. Not tried: freesound (CC0 clips need an account key) and
   xeno-canto (mostly non-commercial licences).
2. **Cut the single sounds.** `score.py events <file>` lists each call in a recording with its place and how far it
   stands over the background.
3. **Shape little.** Speed (pitch and length together), a high or low cut, distance. Gemini heard the noise gate as
   "warble" and "metallic ringing" at every strength that was tried, and heard strong speed changes as "cartoonish". The
   final scores use the recordings as recorded, with speed changes of at most 14% for animal calls.
4. **Layer in time and place.** A score, below.

**Animals wait for his voice.** He will record animal voices himself, and another run builds the page on which he records.
This job made no new animal voice. The animals inside the two scores (birds, insects, frogs and an elk) stand in for the
time being.

## A biome is a score

A score has three kinds of part. `score.py check` refuses a score with no ground or with fewer than 3 single parts.

| Part | What it is | How the game plays it (design; not built) |
|---|---|---|
| The ground | One quiet layer that never draws the ear: far small animals, or real wind where the place has wind | The biome's ambient sound, a loop. A wind ground says `noise=wind`. |
| The voices | The calls of the animals that live there | Each animal's own call, played by the animal itself where it stands. The game already does this. "Each animal literally makes its own noise and just adds together". So the roster of a biome is its choir, and an empty map is quiet. |
| The single sounds of the place | A drip, a creak, a gust, sand that slides, a tick, a far cry | Each is its own SoundDef with several clips. One small part of a mod plays them at random places near the camera, by the hour, the weather and what is near (a pool, a dune, a wreck). |
| The moments | What the place does: the crown falls silent, a swimmer passes | Tied to the mechanic that already exists: the pool that has heard something, the swimmer that cruises. The sound is the warning. |

The statement about the game's ambient sound and animal calls is a **guess** from knowledge of the base game (about 85%
sure). The run that builds the first biome score reads the 1.7 code first.

What each biome holds comes from `./lore` and the pages of `design/truestore/`. Each score file names the lines that it
rests on (`truth`), and says in one line what a listener should learn of the place (`learn`).

## The first proof: two biomes

Files: `scores/FeverWood.score.json` (45 seconds) and `scores/Stillsand.score.json` (42 seconds) beside this page.
`score.py render` makes the same performance again from the score file and the named recordings, sample for sample.

| | The Fever Wood (lush) | The Stillsand (bare) |
|---|---|---|
| A listener should learn | A high, crowded canopy of strange birds over still black water, where no wind blows, and something in the water that every animal fears. | An open, empty desert of wind and running sand with almost nothing alive in sight, and something very large moving under the sand. |
| Parts | 2 grounds (one long jungle recording; a few far frogs), 3 fluting birds, 1 alarm, 2 sounds of the pool; 9 sounds | 2 grounds of wind, 2 gusts, falling grit, 1 far cry, ticks, a drum, a swimmer in 4 parts; 28 sounds |
| Recordings | 7: 1 public domain, 6 from his archive | 8: 3 public domain, 5 from his archive |
| Plain noise, old bed | 92% | 49% |
| Plain noise, new score | 2% | 45% (wind and a rumble; the need says `noise=wind`) |
| Steady sound over 2 kHz (the hiss), old and new | -22 dB and -21 dB under the whole (now birds and insects) | -35 dB and -40 dB |
| Samples at full scale | none | none (the first score had 7 clipped drum beats) |
| Gemini, blind: richness of the old bed (1 to 5) | 1 | 2 |
| Gemini, blind: richness of the new score | 3 in the last round, 4 beside the old bed | 4 in the last three rounds |
| Gemini learned | still air, standing water, a crowd of animals, a sudden silence, then something large going into water | a dry desert, no water, one large far animal, "something colossal moving beneath the terrain", falling grit |
| Gemini objected to | some warble in the crowd; the silence is abrupt; the splashes are "pasted on"; it hears barks like a monkey's | the drum sounds like a film's; the grit is too near |

The judge did not know the biomes, and the file names were hidden.

The page for the user's ear: `http://localhost:8866/` on Archmagi, served by an instance of the user unit
`rm-sound-compare@.service`, which starts again with the machine. Folder: `/mnt/d/ClaudeWork/art/sound-score-2026-12-31/page`.
`compare_page.py answers <folder>` prints his answers.

## What makes a collage

The first Fever Wood score was real recordings, and Gemini called it synthetic in every round. Each part was then played
alone. The long grounds sounded real (8 to 10 of 10). The short calls did not: the lark 0, the snipe 1, the crane 2, the
squirrel 4. Each of them brings the hiss of its own recording, which switches on with the call and off after it. Cures:

- **One long recording of one real place is the ground**, with its own near and far in it. Three grounds from three
  places, laid over each other, were tried and were worse (richness 2, "synthetic").
- **Few single sounds, each from a quiet recording**, and never one whose background can be heard to come and go.
- **One shared space** (`space`) for the single calls, so that they stand in the same place.
- **A crowd does not stop within one second.** The crown falls silent over 4.5 seconds and comes back over 7 (`hush_slow`).
- **A ground overlaps itself** where it repeats. The first performer left a hole there.

## What is weak

- **Nobody with ears has heard the scores.** The maker and the judge measured them, and Gemini heard them. Gemini called an
  old synthesized bed "real" (8 of 10), so its word is weak.
- **The Fever Wood may sound like a jungle on Earth**, and the two splashes may sound laid on.
- **The swimmer under the sand is a low rumble.** Its energy lies mostly under 600 Hz, so small speakers play little of it.
- **The animals are Earth animals.** They are stand-ins until his voice.
- **Not everything is what it seems.** The ticks are an axe on kindling, the drum is a far thud, the soorrak is an elk, and
  the rumble and the splashes come from the sounds of a game in his archive. No licence of the archive was checked.
- **The performance is not the game.** A program placed the sounds of a score. What the game itself does stands in the next section.
- **The door misses a noisy cry**, as said above, and reads breath as noise in 17 real creature voices that mods play.

## The sources of the two biomes, and who owns each sound

The user's design of 2026-12-31, 3:10 PM: "separate source from acoustics. Let the sources speak for themselves, let the acoustics modify
those sources appropriately." So no mod plays a score. The mods `FeverWood` and `Stillsand` play sources: an animal calls from its own place, the
wind sounds by the real wind of the map, a pool sounds when the camera is near. The acoustics of the biome change each of them by distance.
Page: `design/specs/2026-12-31-sources-and-acoustics/boundary.md`.

In the Stillsand score, the soorrak, the duumma and the drazzik had sounds, and so had a great swimmer. All four exist in the mod: the swimmer is the
muurrok, and every beast that swims under the sand has the rumble. Only two sounds have no visible owner, and they stay "unseen".
Each clip is a stand-in until the user records his own; `./sound` replaces one voice in one act.

| sound | owner | in the score that he liked | the stand-in is cut from |
|---|---|---|---|
| `RM_Brathek_Call` | brathek (roster) | no | yell-YELLChopKindling20160913T0011 |
| `RM_Chellow_Angry` | chellow (roster) | no | animals, bird, water3 |
| `RM_Chellow_Call` | chellow (roster) | fluting bird, a falling double call; a short call far off | animals, bird, water4, animals, bird, water |
| `RM_Drommath_Call` | drommath (roster) | no | animal, bullfrog |
| `RM_FeverWood_PoolStir` | the black pools (liquid) | the black pool: a small sound in the silence | waterplop1 |
| `RM_FeverWood_PoolUnder` | the sekkulaath: a limb of it goes back under | the black pool: something large goes under | waterplop1 |
| `RM_Grolth_Call` | grolth (roster) | no | animals, monster, pudding3, animals, monster, jelly2 |
| `RM_Kasselith_Call` | kasselith (roster) | no | animals, monster, chittering beast3 |
| `RM_Murrelith_Angry` | murrelith (roster) | no | animal, owl, shrill hooting |
| `RM_Murrelith_Call` | murrelith (roster) | fluting bird, the answer | animals, bird, water5, animal, owl, shrill hooting, animals, bird, water2 |
| `RM_Ollareth_Scream` | ollareth (roster) | the alarm: one scream from the crown | yell-ElkBugle2 |
| `RM_Skellick_Angry` | skellick (roster) | no | animals, crow |
| `RM_Skellick_Call` | skellick (roster) | no | animals, crow |
| `RM_Thornbug_Call` | thornbug (roster) | no | animal, cricket, single |
| `RM_FeverWood_CrownHum` | unseen: frogs and insects of the wet floor, far below | the wet floor far below, a few frogs | wild night - swamp insects & pig frogs |
| `RM_Aurrok_Call` | aurrok (roster) | no | yell-YELLMM8K2005914Bison |
| `RM_Drazzik_Angry` | drazzik (roster) | no | animals, monster, huge reptile6, animals, monster, bear12 |
| `RM_DrumLureBeat` | drazzik (roster) | drazzik, a drum under the sand: two beats and a rest | boom (distant thud) |
| `RM_DrumMaskBeat` | duumma (roster) | duumma, ticking like an empty husk | yell-YELLChopKindling20160913T0011 |
| `RM_Gaanok_Call` | gaanok (roster) | no | animal, owl, hooting |
| `RM_Muurrok_Call` | muurrok, the great swimmer | no | animal, monster, growl |
| `RM_Oommok_Call` | oommok (roster, stands on few maps) | no | yell-YELLMM8K2005918Bison |
| `RM_Qorrax_Angry` | qorrax (roster) | no | animals, monster, huge reptile6, animals, monster, huge reptile3 |
| `RM_Qorrax_Call` | qorrax (roster) | no | yell-YELLChopKindling20160913T0011 |
| `RM_SandSwimBreach` | each sand swimmer when it breaks the sand | the sand pours off its back | pebblefall_1, pebblefall_2 |
| `RM_SandSwimRumble` | each sand swimmer (vekka, qorrax, muurrok, drazzik) while it cruises | a swimmer comes under the sand; the swimmer passes | PreEarthquake |
| `RM_Soorrak_Angry` | soorrak (roster) | no | yell-ElkBugle2 |
| `RM_Soorrak_Call` | soorrak (roster) | soorrak, one far cry from high rock | yell-ElkBugle2 |
| `RM_Stillsand_Wind_Cloth` | the wind where a settlement stands | no | animal, bird, flapping |
| `RM_Stillsand_Wind_Open` | the wind over open sand | wind over open dunes; the two gusts | yell-YELLCabinSoundsWind20160912T032 |
| `RM_Stillsand_Wind_Rock` | the wind where bare rock stands | the wind moans in far rock | wind, gentle, deep |
| `RM_Stillsand_Wind_Sand` | the wind where sand lies loose | no | wind, sandy |
| `RM_Vaalok_Call` | vaalok (pack animal) | no | yell-YELLMM8K2005918Bison |
| `RM_Vekka_Angry` | vekka (roster) | no | animal, wildcat, snarling, animals, monster, bear20 |
| `RM_Vekka_Call` | vekka (roster) | no | animal, wildcat, snarling, animal, tiger, angry |
| `RM_Stillsand_SandFall` | unseen: sand running off a crest in the wind | sand running off a dune crest; sand falls back into the wake | pebblefall_2, pebblefall_1 |

The table is printed by `src/RimMandrake/Utils/sound/voices.py owners design/specs/2026-12-31-sources-and-acoustics/voices.json`.

## What comes next

1. The user hears `http://localhost:8867/`: the score that he liked beside what the game plays, for both biomes.
2. Then he listens in the game: how soft a far call may be beside music and other sounds, and whether the far form is haunting.
3. The voices of the gods and the ship are made again without the noise layer, a few at a time, and each passes the door.
4. The animals wait for his recordings (the voice booth).
5. The next biome needs data only: its `RM_BiomeSoundExtension`, its `voices.json` and its clips.
6. The 38 clips of `noise_census_2026-12-31.md` wait for his ear: a short page of the 3 ship backgrounds and the 10
   engines would settle the kinds that he named.
