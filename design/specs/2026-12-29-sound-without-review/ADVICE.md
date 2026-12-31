# Good game sound without hearing every clip

Research and advice, December 29–30, 2026. Gemini read our own sound work (191 files), then searched the web twice for each of five questions. Claude checked the sources and wrote this page.

The trial of this page ran on December 31, 2026. What it showed, and the way forward from it: `WAY_FORWARD.md` beside this page.

## The answer in ten lines

1. We found two makers who made 500 or more sounds with agents. Neither says that a person heard every clip first. A third, who makes a tool for this, tested AI judges and found that they pass bad sounds. [1] [2] [3]
2. In a tank game, the owner heard a bad sound while playing. The agent then removed every sound of that kind, not only the one clip. [1]
3. People still listened, but to a part. One person heard about 300 of 500 effects. The owner of the tank game chose one sound from nine clips. [1] [2]
4. Code alone does poorly on footsteps, doors and impacts. Sounds learned from real recordings passed the same test. One big space game does use code for engines and screen sounds. [5] [6] [7]
5. Good strange voices start with a person or an animal performing. The machine part comes after. [8] [9] [10] One exception is ours: on December 1 you called the R2-D2 sounds that Gemini wrote in code "OFF THE CHARTS amazing". Keep that method for droids that beep.
6. **Stop** making piles. Three of our sounds hold 1,102 of the 2,039 waiting clips.
7. **Stop** trying to build an AI judge of taste. Use programs only to throw out broken clips.
8. **Stop** listening pages with hundreds of rows. Ours hold 3,226 rows and not one answer from you.
9. **Start** with one default for each sound, chosen by a program, and a key in the game that says "that one was bad".
10. **You still have to hear something**: one example of each kind of voice and each sound you will hear all day. The listening is about 15 minutes in a chair, and about 20 more in short moments while you play. To hear every waiting clip once would take 125 minutes.

## Two facts about our own pile

**Nothing in the game plays most of these sounds yet.** We have 409 open sounds. 322 have clips and no choice, 22 have no clip at all, and 65 borrow a clip of the base game. I searched all our mod code for the names of the first two groups, 344 sounds. No mod calls any of them. All 65 borrowed ones are called. So listening to the 344 today would change nothing that you hear in the game. The time to hear a sound is when a mod has a moment for it.

**For 226 of the 322 there is nothing to choose.** Each of the 226 has exactly one clip. All 226 clips came from one night's run in which Gemini both made the sounds and gave the marks. You have never judged that run. Your nearest comment is from December 19: the generators were not good enough yet for Jawas and Tuskens. The clips may be fine or not. The trial below finds out.

## Three ways of working

None of the three needs a new paid service. I have no measured figure for the agent work, so each cost below says only what must be made.

### Way 1. Default in, complaints out

- **How.** Programs throw out broken clips. A program picks one default for each of the 387 sounds that have a clip: a real recording first, then a remix of real recordings, then a made one. Each mod gets its sounds as it is built. The 22 sounds with no clip stay silent until a mod needs them. When you hear something bad, you press a key. The game writes down the last sounds it played, and an agent replaces the bad one.
- **Cost.** One small mod part for the key. The game already has a hidden list of recent sounds for debugging, so the part has little to add. Then an agent connects the sounds, mod by mod.
- **Your listening.** Nothing up front. About 20 seconds for each complaint, to hear the old and the new. If you refuse 15 in 100, that is about 20 minutes, spread over weeks of play. *(Estimate.)*
- **Largest risk.** A whole kind can be bad, because one run made it all. And people stop noticing a bad sound that has been there for a while. [11]

### Way 2. One yes for each family

- **How.** The 409 sounds fall into 58 families (nine gods, Jawas, each kind of droid, shields, doors) and 81 single sounds. You hear one short card for each family, with at most four clips on it. One listening tool for agents sets the same limit. [4] Your yes covers the family. The single sounds play once each.
- **Cost.** An agent prepares the cards. No change to the game.
- **Your listening.** About 32 minutes: 58 cards at 25 seconds and 81 sounds at 6 seconds, in three sittings. *(Estimate.)*
- **Largest risk.** Way 2 asks for your time before the game needs the sound. The cards are a smaller form of the listening pages, and those were never answered.

### Way 3. Change where the sounds come from

- **How.** You, or somebody else, performs for 30 to 45 minutes: nonsense talk, grunts, breaths, short droid lines. We cut that into voices for Jawas, Tuskens and the droids that talk. For the rest, an agent cuts and layers recordings that we already own.
- **Cost.** One recording session, then agent work for each voice. We own 55 hours of old recordings and 609 long professional ones, and the two big sound runs of December used neither.
- **Your listening.** 30 to 45 minutes of performing, if it is you, and about 10 minutes to say yes to the voices. The session covers about 80 of the 409 sounds, and those 80 are the hardest. The other 329 still need the minutes of Way 1 or Way 2. *(Estimate.)*
- **Largest risk.** The performance may not suit the character. Our earlier trials with your voice did well with Gemini in one round and badly in later ones. You have never judged them. The recordings also have a rights problem. The licence of the 609 professional ones forbids use with AI, and many of the old ones were copied out of other games. Before a public release, somebody must check each one that we use.

## My pick

**Way 1, with a small piece of Way 2 in front of it.** Before a mod with voices or all-day sounds goes in, you hear one card for that family. About 20 families need such a card: the droid voices, the ship, the gods, the alerts, Jawas and Tuskens. Everything else goes in as a default and waits for a complaint.

- **Your time in all:** about 35 minutes: 6 for the trial (the section "The smallest trial"), 9 for the 20 cards, and about 20 of complaints spread over play. Way 2 takes about as long. The difference is that only 15 of these minutes are in a chair, and none go to a sound that the game never plays.
- **Way 3 repairs what fails.** Way 3 means voices cut from a performance, and other sounds layered from real recordings. A family that you refuse twice goes to Way 3. Jawas and Tuskens go there at once, because you already found the generators too weak for them. For those two, the first step is to remix the real recordings, as you ruled on December 19.
- **What a person must hear:** the first example of a voice, the sounds that play all day, and the old against the new after a complaint.
- **What nobody needs to hear first:** background loops of places that you visit only now and then, small variations of a clip that you accepted, and the 1,102 clips of idle droid talk. A program removes the near copies there and keeps about 14 different lines for each droid. One guide to game chatter gives 14 for idle patrol talk. [12]

What changes for the agents:

- No more night runs that make sounds and mark their own work.
- Two failed tries with the same fault means a new method, not more tries. [1]
- The game can hide repeats once a sound has several clips. RimWorld already picks at random, avoids the recent ones and shifts the pitch a little. One guide's recipe is three to five clips. [13] So a sound that plays often and has one clip needs two more.
- The first real sounds go where the game now borrows one. At least 11 of the 65 borrowed sounds have a clip that was made for the same event under another name. *(I matched names. I did not listen.)* The other 54 or so keep the base game sound for now.

## The smallest trial: six minutes of your time, one day in all

The pick rests on one guess. 226 open sounds have only one clip, all from the same night's run, and the pick assumes that most of those clips can go in unheard. The trial tests the guess.

1. An agent draws 60 of the 226 at random, without Jawas and Tuskens. The agent mixes in 6 droid clips that you refused in September and 6 clips of the base game. You are told that some are planted, but not which.
2. The 72 clips play one after another, five seconds at most, with the name and one line on what the sound is for. You press a key **only when one is bad**. No scores, no notes.

**How to read it**

| What happens | What it means |
|---|---|
| You miss 2 or more of the 6 refused clips, or flag 2 or more of the 6 base game clips | This way of listening does not measure your ear. The trial says nothing about the 60. |
| You flag 9 or fewer of the 60 | Good enough to start. The flagged clips are replaced and the other defaults go in. With 9 flagged, the true share of bad clips is most likely between 7 and 27 in 100. |
| You flag 18 or more of the 60 | **The pick is wrong.** With 18 flagged, most likely 19 to 43 in 100 of those clips are bad, and playing would mean one complaint after another. We go to Way 3 and stop using that run's clips as defaults. |
| You flag 10 to 17 | Families with a flag wait for a card. The rest go in. |

The trial leaves three things untested. The refused droid clips were very bad, so they prove that you catch a bad fault, not a small one. The 96 sounds where a program picks among several clips are not in it. And 60 clips say something about the whole night's run, not about each family.

The trial also does not test the Way 1 key, which reports a bad sound while you play. The key comes next. Its first test is the 11 sounds that now borrow a base game clip and have a clip of our own ready, because the game already plays those moments.

## Why not a better judge?

We built a program, `droid_judge`, to tell good droid sounds from bad ones. The program failed its test for all three kinds of droid that we tried. The studies say such a failure is normal, and worst in the case that we have.

- One judge of spoken voices agreed with people on 76 of 100 pairs when the two clips came from different makers. When both came from the same maker, it was 56 of 100, close to a coin toss. We nearly always compare clips from the same maker. [14]
- On laughs, sighs and coughs, the best general AI model agreed with experts clearly less than the experts agreed with each other. [15]
- Tools that score quality do find broken clips. Once both clips are clean, they cannot tell which one people prefer. [16]
- Tuning sound to please five such tools at once raised all five scores. People heard no improvement. [17]
- We found no study that tested an AI judge on creature, robot or invented sounds.

What programs can do for us: refuse hiss, clipping, silence and wrong length (ours refuses plain hiss since 2026-12-31: `design/specs/2026-12-31-clean-sound/boundary.md`), and catch a sound that is plainly the wrong thing. The tank game of [1] found that a program heard one of its dirt hits as a coin dropping. [18]

Free tools that run on our own machine did that kind of coarse check as well as a large paid model. [19] One warning: a common speech-to-text tool "heard" words in 44 of 100 clips that had no speech, so it cannot be trusted alone to find stray English in Jawa talk. [20]

## The evidence

**Measured** means that somebody counted or ran a test. **Practice** means that a maker tells what they do.

[1] **Practice.** A tank game built with a coding agent ships 566 sounds. The owner "heard a little boing all through battles and found it on a listening page". The fix removed every sound of that kind. Later the owner picked a reload sound "from a nine-clip listening set". Their rule for agents: "when a prompt fails twice with the same defect: change the prompt or the approach". [Sound notes](https://github.com/Kevin-Liu-01/Claude-of-Tanks/blob/main/docs/AUDIO.md), [agent rules](https://github.com/Kevin-Liu-01/Claude-of-Tanks/blob/main/docs/audio-generation/SKILL.md)

[2] **Practice.** A pack of 500 effects made by an agent: "A person listened to all the music and about 300 of the effects along the way, and sent back what did not work." [Pack notes](https://github.com/zaffre001/game-audio-by-genre/blob/main/README.md)

[3] **Measured.** A toolkit for agent-made sound tested its own AI scores against a person: "sounds that failed by ear had passed the models' checks". [Test report](https://github.com/Leonxlnx/earshot/blob/main/docs/VALIDATION.md)

[4] **Practice.** A listening tool for agents: "Drop defeated variants to keep rows scannable; keep max 4 cards per row". [Tool notes](https://github.com/JimCline/game-audio-kit/blob/main/skills/game-audio-audition/REFERENCE.md)

[5] **Measured.** The same toolkit as in [3] lists what failed by ear: "Sounds invented from formulas for real things (footsteps, jumps, landings, punches, explosions, doors, switches, taps and toggles)". Sounds learned from real recordings passed all 24 side-by-side checks. [Test report](https://github.com/Leonxlnx/earshot/blob/main/docs/VALIDATION.md)

[6] **Measured.** In a listening test of made footsteps, older code methods were "the lowest rated". [Study](https://arxiv.org/html/2110.09605v2)

[7] **Practice.** The space game *Elite Dangerous* used code-made sound for engines and screen sounds. [Article](https://daracrawford.com/audio-blog/what-is-procedural-audio)

[8] **Practice.** Ben Burtt on R2-D2: keyboards alone "didn't have life"; the voice is "about 50% vocal, 50% electronic". [Interview](https://www.theguardian.com/film/article/2024/aug/15/star-wars-ben-burtt-sound-design-raiders-of-the-lost-ark-alien)

[9] **Practice.** For Jawa speech, Burtt recorded Zulu speakers, wrote a script from those sounds, had actors speak it, and sped it up. The account comes from a fan site. [Language guide](https://www.completewermosguide.com/jawaese.html)

[10] **Practice.** For creatures in *The Lord of the Rings*, human and animal sounds were mostly not stacked: "they played sequentially to keep the variety up". [Interview](https://designingsound.org/2010/09/30/david-farmer-special-the-lord-of-the-rings-exclusive-interview/)

[11] **Practice.** A game audio writer on placeholder sounds that have "just 'stuck'": you cannot hear the obvious "because you have become used to them". [Article](https://www.gamedeveloper.com/audio/in-the-loop-planning-for-feedback-in-video-game-audio-production)

[12] **Practice.** A design guide gives 14 lines for idle patrol talk and 4 for a rare warning. [Guide](https://gamedesignerx.com/blog/barks-that-don-t-wear-out-budgets-cooldowns-and-priority-for-reactive-dialogue)

[13] **Practice.** "Record or generate three to five versions of a frequent sound", with playback speed shifted between 0.94 and 1.06. [Guide](https://comfyengine.org/blog/game-audio-basics/)

[14] **Measured.** 76.40% agreement with listeners across makers, 55.80% within one maker. [Study](https://arxiv.org/html/2612.18832)

[15] **Measured.** On a scale where 1 is full agreement, the best general model scored 0.468 against experts. Experts scored 0.589 to 0.699 against each other. [Study](https://arxiv.org/html/2606.15888)

[16] **Measured.** "Once both clips are clean, no single predictor reliably identifies the preferred sample." A predictor is a program that guesses the score a listener would give. The test used speech. [Study](https://arxiv.org/html/2609.13150)

[17] **Measured.** "Jointly optimizing five predictors likewise raises all five predicted MOS values without statistically significant perceptual improvements." MOS is the average score that listeners give. The test used speech. [Study](https://arxiv.org/html/2612.16096)

[18] **Measured.** "One shipped earth graze was heard as a coin dropping." The same page says that "the owner's ear still rules". [Quality notes](https://github.com/Kevin-Liu-01/Claude-of-Tanks/blob/main/docs/audio-generation/quality.md)

[19] **Measured.** For broad kinds of sound, the free tool CLAP scored 87.8% and the best Gemini model in the test 85.6%. Both fell far on fine differences. [Study](https://arxiv.org/html/2608.02397)

[20] **Measured.** Whisper "still produces non-empty transcripts for 44.25%" of clips without speech. [Study](https://arxiv.org/html/2609.04561)

Also worth knowing, though the advice does not rest on it:

- **Practice.** RimWorld's own maker told his sound designer that he did not want "nine variants of meticulously perfected sounds for the muffalo". [His post](https://tynansylvester.com/2013/12/email-dredging-cutting-polish-and-nonlinear-results/)
- **Practice.** One developer replaced 149 creature voice sets with generated ones in one day, a week before release. [Diary](https://dudungsil.com/en/devlog/internal-test-testflight/)
- **Measured.** 8% of game audio professionals said in 2025 that they use generative AI in making game sound. Most of that is placeholder speech. [Survey](https://www.gamesoundcon.com/post/gamesoundcon-game-audio-industry-survey-2025)
- **Practice.** A game studio team scored sounds by how much they annoy during play, because a sound can be fine alone and still spoil the game. [Article](https://www.asoundeffect.com/game-audio-immersion/)

## How far to trust this page

- Gemini brought 274 claims with links. For 269 of them, a program found the quoted line on the page itself. The other 5 pages would not open, so I dropped those claims.
- For the claims that this page rests on, I also read the passage around the line. I dropped 4 more claims, or the figures in them, because the page said less than Gemini did.
- No seller's claim is used here.
- We found no published count of hours, or of clips thrown away, for a game mod that did this.
- We found no maker who publishes how many of their unheard defaults later drew a complaint. The six-minute trial of this page would give us our own number.
- The minutes marked *(Estimate)* are my sums from clip lengths and a guess at your pace. Only the trial measures your pace.
- What we tried before, with numbers, is in `WHAT_WE_KNOW.md` beside this page.
- All 274 claims, with links and quoted lines, are in `claims.json` beside this page.
