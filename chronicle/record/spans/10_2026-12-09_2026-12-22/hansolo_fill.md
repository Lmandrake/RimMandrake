# Span 10 fill-in: HanSolo, the agent let off its chains

Written 2026-12-20 (Pacific) for the painter of span 10, by the owner's exception (his words, 10:56 PM PST 2026-12-20, are
in `chronicle/art/BRIEF_FOR_CODEX.md` §"Span 10: the owner's exception (2026-12-20)"). Span 10 is the last span. The pool
for span 10 was frozen 2026-12-13 and its GPT readings are missing; this file stands in for the days after 2026-12-13.

Rules of this file. Every quotation is the owner's words word for word, from `infrastructure/state/said/said.jsonl` (the
words he typed; each carries its session id) or from a file a HanSolo run kept in its `inbox/` as his words. Times are
Pacific (PST, UTC-8), converted from the stored UTC time. A count I did not measure reads UNMEASURED. The pictures-in-git list
and counts of span 10 stop on 2026-12-13 and say nothing about these days.

## 1. What HanSolo is, in the words a painter needs

- **One agent, one mod.** HanSolo is one strong model (Claude Fable 5.2, or Opus 5.5) that builds one RimWorld mod alone. It
  gets the live game, the bridge, the build and deploy tools, a one-page vision, a few "bars" (what a player must be able to
  do) and its own notes. It does not get the project's ledger, stage cards, role texts or rule files (`~/hansolo/README.md`).
  Its brief is about 20 lines.
- **A run refines; it does not simply finish.** It keeps working until it is told to stop, and it writes a walk request when a
  human look would help (`src/RimMandrake/rimflow/roles/conductor_cards/hansolo.md`).
- **The human's look is the only check that closes a run.** The owner "walks" the mod in the live game (section 4).
- **The study behind it** (written 2026-12-16): "Pipeline versus Solo: has the RimMandrake pipeline become a cage?" It
  quotes a December 2026 paper: "For weaker models these presets are a crutch; for frontier models they become a cage."
  Its own finding, tagged by the study as a judgment and not a measurement: the rule prose each agent read in its inner loop
  was probably a cage, while the outer checks (a human who looks, hidden tests, separate checking sessions) were not
  (`~/dev/MandrakeWorkflows/design/research/Pipeline_vs_Solo/REPORT.md` §2).

## 2. The shift: from the Maturation Pipeline's gates to one agent with one mod

**The cage.** From 2026-08-13 the project grew a heavy pipeline around its agents: a ledger, the Maturation Pipeline (stage
gates, blind judges, report cards), a large body of rule prose, and a Conductor window that routed everything. The study
measured the drift: from November about 95% of commits did not touch mod content and about half had subjects that began
`ledger:` (REPORT.md §2; the number is the study's).

**The first release.** The first HanSolo run, SharedWorkSpots (one mod, a vision and seven bars), took four sessions, 2.3 hours
and 7.38M weighted tokens with no subagents (REPORT.md; the figure is the study's, not remeasured here). The owner walked it
at about 9:58 PM PST on 2026-12-16:

> "Good lord. This is superb! Full functionality, placement interface looks great. Bars were honored. I know this is a simple case, but VERY well done! I'm not sure what else to ask for..."

**The order that stopped the pipeline.** 9:37 AM PST, 2026-12-19 (`S20261219T173751Z-29d1`), to the Conductor window:

> "Ok, hold this window, don't restart it until I tell you to. Conductor, I need to update you on a few things. You remain an important window and primary control point, but we are significantly changing operations. The Maturation Pipeline, for now, should not be operational. Leave the machinery in place, but do not run it. Global stop on the mod pipeline. We are instead experimenting heavily with the HanSolo process, a new Fable and Opus-based single agent builder in the spirit of Artisan that is given a low-context, low-constraint environment and allowed to iterate to completion. It has been so successful so far that it likely will replace the heavier pipeline machinery in the future. In the meantime, we have a large number of HanSolo jobs that are still churning away (they refine, not just "complete", so they kind of run until you ask them not to often), and some of them are ready for human walk review. That requires coordination of the live games. There are also some that are on SteveDesktop and some that are on Archmagi. Please make a note of what I'm telling you efficiently in an operations manual for HanSolo for yourself so that you get better at this over time, as we will be doing it a lot. I need to work with you to make efficient ways to organize and control and walk these runs. I have another agent already working on solo.html, a beautiful website that will present the dashboard view to me. But I need you to equip yourself with the information necessary to clealy set up, start, monitor, stop, prepare for walk, etc. these jobs. Scan through the project's history to see how they've been going so far. There is a second repo I believe that stores this information at the moment, though that might not remain true in the long term. For now, please indicate that you've stored this information and ask any question you may have. Please also strip all the material in your bootup context for this window that is specialized to the Maturation Pipeline and set it aside in a conditionally loaded markdown file with just a pointer in your context indicating that IF you need to understand Maturation, that's where you go. It's wasteful to load that at this point every time."

The program recorded it as a Temporary Stop on the Maturation Pipeline's families and mods: "HanSolo replaces the Maturation
Pipeline for now; machinery stays in place, unrun", ending when "he says turn the Maturation Pipeline back on" (`./pipe show`).
The Conductor's own boot file was stripped of Maturation rules (`design/RimMandrake/maturation_context.md` holds them now).

**The window's role changed.** The Conductor, once the pipeline's router, became the steward of HanSolo runs: it starts,
watches, chains reviews and fix passes, and readies walks (`conductor_cards/hansolo_steward.md`, held by the Conductor from
about 9:55 AM PST 2026-12-19).

**His statement that the pipeline would not return.** 11:13 AM PST, 2026-12-20 (`S20261220T191339Z-9c84`):

> "Hey... we're unlikely to go back to the Maturation Pipeline. I'm not asking you to decomission it right now, but I am suggesting that you now evaluate your own instructions as Conductor to optimize you more for running multiple Solo runs and the WholeGame agent, tracking their needs, etc. Please evaluate your window restart policies, your Conductor behavior, etc. in that context. Also evaluate remaining Pipeline machinery that is running (like dispatch and operations) to ensure we're not wasting tokens or time on unnecessary checks (like the maturation pipeline selftests), that the clones are properly configured for re-use by Solo agents rather than pipeline runs, etc. For instance, you are past your context limit right now, and I don't know why you aren't resetting."

**The pipeline's limits were already lifted.** 4:24 PM PST, 2026-12-19 (`S20261220T002426Z-f5bc`): "Remove the limit of no faction work. Remove the held biome restriction. Remove Flight test restriction, just warn the agents that they are hard to check due to fast behavior that's difficult to capture. I think one agent did try recently, might want to check the HanSolo runs already."

**The cost of the old way, in his words** (the loud ones, so the painter knows what the chains felt like):
- 6:58 PM PST, 2026-12-16 (`S20261217T025818Z-f754`): "Debug and repair the failed Rebuild directsun walk save. That game has spent 6 hours and 300k tokens pathetically repairing a badly written test." (His message goes on; these two sentences are its start.)
- 7:21 PM PST, 2026-12-16 (`S20261217T032111Z-0fd9`): "Please file a ticket but don't work it that we must rebuild ALL the testing for the active mods to make them work: modern library calls and companion calls and bridge function usage, telemetry mandated and enforced by determistic python calls, eliminated waste waiting, modern quiet map creation procedures... all of it. No more waiting and testing tech debt."
- 2026-12-19 4:13 PM PST (below): "The pipeline did not work as an experiment. It was too clumsy and restricted."

## 3. The many forms HanSolo took (all measured by `ls` on SteveDesktop's copy of `~/hansolo/runs/`; the other machine's runs, such as DroidVoices, are UNMEASURED here)

The folder holds 59 runs: 13 builder or helper runs and 46 review runs. Each run is one folder with its own brief, notes, `inbox/`
(his words and the reviewers' findings), `outbox/` (the walk request, findings, questions) and `DONE`.

| form | what it is | runs on this machine |
|---|---|---|
| **A mod's builder run** | one agent builds one mod to its bars, then dreams past them. Labels read `SOLO: <mod> review/helper`. | SharedWorkSpots (the first, from 2026-12-16), Graffiti, FlowWorks, Pyrelands (with the Deep Desert Tribes), MovingDunes, Stillsand, WreckedMachines, ExplosiveKnockback |
| **A review run** | a fresh Opus or Sonnet reviewer, who did not build, checks every bar in the live game and writes findings. Fix pass: the builder fixes EVERY finding in one batch, then ends (his words: "That's ridiculous! Yes, absolutely, fix ALL fixes in a batch, then end the fixer.", 1:43 PM PST 2026-12-19). | 46 review folders: SharedWorkSpots 9, Graffiti 8, MovingDunes 6, WreckedMachines 5, ExplosiveKnockback 4, FlowWorks 4, Pyrelands 3, Stillsand 2, FirstLanding 2, Balance 2, Arms 1 |
| **A cross-mod "coherence" line** | one builder owns one quality across all mods: weapon and armor numbers (Arms), the balance anchors (Balance) | Arms, Balance |
| **The spine** | FirstLanding keeps the whole game loading and playable from the landing: the Jawa steal the ship from a Hutt scrap yard and launch | FirstLanding |
| **A helper on a topic** | not a mod: sound (GeminiAudio, using Gemini), droid voices (DroidVoices), a "Cantina" kind of run | GeminiAudio here; others UNMEASURED |
| **WholeGame** | the most daring form (below): one Fable 5.2 run that is not a mod's builder but the orchestrator of the other runs | WholeGame |
| **The Steward** | the Conductor window itself, retuned to start, watch, chain and walk HanSolo runs | the Conductor window |

**WholeGame, the bold ask.** 4:13 PM PST, 2026-12-19 (`S20261220T001331Z-3c2b`):

> "Ok, this is a VERY bold ask. New experiment! I want to make another HanSolo type run, but this time rather than running a live game, I want it to consider (Fable) "How do we orchestrate these HanSolo runs to build the whole game? How do we develop these mods coherently? How do we manage the Fixers and Reviewers to make excellent mods? What's would Fable do if it were responsible for these different lines of mod development? How would it judge "good enough" to move on to the next mod? Then there's the whole game itself, normalizing weapons, ensuring the art everywhere is good enough, the biome definitions, the plot, the dungeons... we have so much guiding material and great content already planned or built... but how do we bring this together? The pipeline did not work as an experiment. It was too clumsy and restricted. Now we're moving to just letting Fable approach the problem with guiding "bars" to achieve and letting it build and go. So can we take that same approach here? Can we let Fable... orchestrate and build the intended game itself? Without a pipeline, without us holding all the context in our own heads, and without building unnecessary pipelines, constraints, rules, claude.md's, etc. Melt away the crutch vs. cage of agentic orchestration and just trust Fable 5.2 to do a great job? That's the HanSolo run you are to do next. Now, work on this prompt, improve it, and then build that Hansolo run and let Fable 5.2 actually work on THAT problem. It can read ANYTHING in the whole project, the guiding docs, the git history, anything. The problems with the pipeline... whatever it thinks will help. Don't "fix" anything, we are starting anew. Leverage the awesome power of these HanSolo approaches we've experimented with. Sounds Graphics code, mods, content, story, 5 live games, 2 machines, so many accounts, limited human review time. Go!"

WholeGame's own account of how it works (`runs/WholeGame-20261220T001505Z/outbox/HOW_I_RUN_IT.md`, written by that agent 2026-12-19): "The
game gets made by **playing it**." Its lines of work: the spine (FirstLanding), mod lines, and coherence lines. It chooses a line when the played game shows a player would miss
it. "Only your walk closes a line." It starts runs itself, writes questions for him (`FOR_HIM.md`), and was told to halt for his walks (9:30 AM PST 2026-12-20).

**His check on it,** 9:41 PM PST 2026-12-19 (`S20261220T054126Z-999a`): "Please deeply assess the Wholegame agent. Is it a good use of tokens? Are they being efficient and running the Solo games competently? Evaluate them and provide a concise bulleted assessment. How should we incorporate its experiences to improve it over time? How should it improve the Solo agents that are building the mods over time? The secret of all agents doing better is the ability to learn and grow. How shall we incorporate that here without just making a giant rulebook that constrains rather than informs? Like it's going to be in the form of deterministic checker building and making knowledge stores that can be accessed by agents to help them remember solutions from the past."
Result: a lessons store (`~/hansolo/recall/`, `harness/recall.py`), with each new run given a pointer to the lessons and not the whole book. His card answer (about 12:36 AM PST 2026-12-20, a question card): "Build all of it now but don't force a new agent to read all the lessons. Instead they just get the pointer to the lessons as a resource." The assessment's own figure, quoted from the card text and not remeasured: 84.2M weighted tokens across 9 runs in one night.

**And the stronger question,** 9:26 AM PST 2026-12-20 (`S20261220T172654Z-ad40`), asking for the report on Pipeline versus Solo versus WholeGame: "I'd like the report to focus not on measurable data, but on valid conclusions, results, and implications for future development a human operator would want to know that's based on and consistent with the dat, not the data itself."

## 4. The walks: the human sitting back, the agent building the scene

A **walk** is the owner's look at a finished build, in the live game, led by signs the agent placed. What it must be, in his words:

- 10:17 AM PST 2026-12-19 (`S20261219T181740Z-3c48`): "I need marked stations in the game with text that indicate what I'm being shown, what to check for. I need a clear list of open questions to consider or open issues to resolve. I need a list of the passes and what they each fixed. These should be put into a map in the game, so all the information I need is right there in the game." (He asked next for "simple bullets for ALL the capability the mod is supposed to have, and how far along we are in terms of accepted, working/testing, and future.")
- 10:51 AM PST 2026-12-19 (`S20261219T185128Z-810a`), after a Graffiti walk: "I think you're asking me to review detailed mechanisms. That's not what I review. A walk reviews the mod's intention, its guiding capabilities and requirements, the bar-level items. Scenarios should be set up to let me see that happen that make it clear how it works. It's not to confirm individual fixes or tickets took hold, that's the job of review. Please record this in the hansolo documentation and walk documentation. I agree with your assessment, let one more fixer round get it fully up to speed to be ready to show me. I don't see any feedback to offer with this experience. Walk finished and released."
- 9:30 AM PST 2026-12-20 (`S20261220T173013Z-97ec`): "Remember what a walk means. This is no small ask. The human needs beautiful scenarios set up that really show off the capabilities and bars and design dreams of the mod, not little mechanical tests that confirm tickets closed or bugs are gone. They should ALSO happen to confirm those tickets are gone, that's just not the focus. Prepare those scenarios for me, then set them up on Archmagi for me to walk. That should be the focus of our current burn now, ok? I am at the keyboard at Archmagi now. Other work should safely come to a halt without losing any work at their next natural break point."
- 10:52 AM PST 2026-12-20 (`S20261220T185257Z-1257`): "Make the scenario walks for the walkthroughs as reusable as possible, so that we can save them, keep them, and then as we continue working the mods, we can just start with them ,modify them a little bit, and get ready much faster next time."
- 7:37 PM PST 2026-12-20 (a run's inbox file): "For review walks, it is obvious that you would provide them with all the food and water they could possibly need unless you are testing hunger and thirst, right? That's just obvious... same for mode testing scenarios."
- 8:01 PM PST 2026-12-20 (a run's inbox file): "Yes, I want the Tusken crew. I'll always want to see the Star Wars version when possible please."

**The walk's setting:** a handsome map at a good hour of light, with a board of signs (CAPABILITIES / PASSES / DECIDE / ISSUES) and
numbered station signs; the save is loaded, paused and in front; the map is quiet (no raids, no traders, the crew fed and calm)
(`~/hansolo/SOLOWALK.md`). The human walks; the agent has made the scene.

**The verdicts, in order:**
- 9:58 PM PST 2026-12-16, SharedWorkSpots on ArchSmall: "Good lord. This is superb! ..." (full words in section 2).
- 8:45 AM PST 2026-12-17, Graffiti: "I need to be able to dig into this more, but I need to go to work right now. Let's count this as a valid pass for now and set it aside, I certainly don't see anything wrong."
- 10:51 AM PST 2026-12-19, Graffiti (above): "I don't see any feedback to offer with this experience. Walk finished and released."
- **About 10:32 to 10:50 PM PST 2026-12-20, the Pyrelands showcase walk on ArchSmall, with the Deep Desert Tribes** (the run's inbox holds his answers during the walk and the verdict):
  - On the burn: "I LOVE the shimmering air over a heat source, the cinders from fires! That's amazing. But I really need the ability to induce wind direction and intensity for debugging purposes. IT's also a big deal with Ignition here, so it should be on the right as importantly as any weather condition or temperature. And add those debug abilities to "dial in" whatever wind we need. I wanted to test the fire movement, but it's never windy."
  - On the ash and fire: "Question 6: ash dusted grass looks ok to me right now. Is there a way to have the grass actually LOOK like it's partially buried in fluffy ash, like objects look half-covered in water when they're in shallow water? That may be too hard, but it would be cool. Q7: lightning fires are ok to be rare, but you should calculate how often they are to ensure they're not so rare the player never sees them. (Remember in Utinni the players never stay one place too long)."
  - On faults he saw (the agent then fixes them): "We noted that traders came in to the settlement: That should NOT be happening in a quiet test map! Control for that stuff." And: "MAN do we need to improve all manner of graphics for the Tusken Raiders, they look absolutely ridiculous."
  - **The verdict, 10:51 PM PST 2026-12-20:** "I think I'm done walking the Pyrelands. That was... amazing. This feels TOTALLY different than walking with the Maturation Pipeline. Amazing! Well done."

## 5. The Firehawk flight, 2026-12-20

The Firehawk is the project's long-struggling flyer, and the thread the painter of span 08 chose (that picture holds the bird lifting
into clean air after "It's a PASS! FINALLY!", 2026-11-24, 7:03 PM PST). Flight art went through many failed sheets (his words on 2026-11-07 about wings that doubled, tore or bobbed). Until 2026-12-19 a rule kept agents from live flight tests; he lifted it at 4:24 PM PST that day (above).

What he said, 10:05 PM PST 2026-12-20, after a live flight test of the Firehawk (`S20261221T060549Z-6051`):

> "I just did a live flight test of the Firehawk! It looks fantastic! We finally have a successful flight image generation process! Please record this in all Flight-related tickets everywhere, this is a very big deal. And all four directions of the Firehawk looks awesome during flight."

And, as the ledger recorded it at 10:16 PM PST for a second item: "Don't just look at Firehawk. There have been outstanding tickets for "do a live flight test" forever. We just did it!"

Not measured here: which tool or run generated the working flight frames (UNMEASURED; the art route, Codex, was "back" and free at 1:29 AM PST 2026-12-20, his words: "Codex is back! Please allow agents free generation of art, generate art for the chronicler art project panels that are ready."). The painter may show the bird in flight and the hand-made world finally moving, as a mark of the freedom, and need not draw a particular tool.

## 6. What the days felt like (the owner's, in his own words about the process)

- Delight at the freedom of the new way: "This feels TOTALLY different than walking with the Maturation Pipeline."
- Trust given: "Melt away the crutch vs. cage of agentic orchestration and just trust Fable 5.2 to do a great job?"
- Impatience with the old way: "The pipeline did not work as an experiment. It was too clumsy and restricted." and "We're done taking so long." (7:21 PM PST 2026-12-16, same card as above.)
- Surprise that the agents kept working while he was away: "I'm surprised they're still running. Are they actually doing useful work, or just generating polish level improvements?" (4:06 PM PST 2026-12-19); "I'm surprised some of those solo jobs are still going. Any sign some of them are nearly finished making my walks?" (3:48 PM PST 2026-12-20).
- Pacing: "In the meantime, please slow account burn so that we can last until Wednesday in our experiments. Any highly productive runs may continue, reviewers that are just grinding down smaller bugs or polish should pause." (11:35 AM PST 2026-12-20, a note on the account budget; Graffiti and SharedWorkSpots were marked "tentatively ... complete pending human walk" there.)
- Letting go: "I am effectively AFK on my phone until tonight. I wil lreview your answers there." (11:36 AM PST 2026-12-20). The agents work for hours with no human at the keyboard; he returns to walk the finished scenes and give a few words.
- His exception for this picture (10:56 PM PST 2026-12-20): "This has been so transformative I can't really fully capture it." and "we're going to be entirely Solo-based for the rest of this span."

## 7. What the days show, in plain things a painter can use

Each is a fact of the record; how to draw it is Codex's choice.

- **The chain and the room.** The pipeline was a large set of rules, gates and judges around every agent (the study counted the
  always-read rule text at 37,011 words, about 185 times the prompt of the harness that won in the paper it cites: the study's
  figures, [measured] there). Solo runs get a one-page vision and about ten bars. What fell away: the stage cards, the ledger, the judges between the agent and the game.
- **What remained:** the live game, the bridge, a vision, bars, and a human's look at the end (and a fresh reviewer's look before it).
- **The agent's world in a run:** a desk of its own notes, screenshots it takes of its own scenes (it must look at them and fix what looks poor before offering a walk), signs it places in the game, a save it stages. It "dreams" in phase B: it writes down tools it wishes it had (`tool_dreams.md` in the Pyrelands run) and builds the best.
- **The human's part:** a few sentences in a message box, a verdict in a file, a card answer; and then the walk, standing in a quiet map the agent set up, reading signs the agent wrote, saying "Amazing!"
- **The games and machines:** two machines (Archmagi, where he walks, and SteveDesktop), five live games between them (ArchBig, ArchSmall, Steve1, Steve2, Steve3), many accounts (his words: "5 live games, 2 machines, so many accounts, limited human review time").
- **The worlds built in this stretch** (each a HanSolo run; the vision of each is `~/hansolo/concepts/<Mod>/VISION.md`): Pyrelands (a grass savanna that has burned for millennia, with the sacred Tusken-style Deep Desert Tribes harvesting scorch-fruit behind the burn), Ignition (fire, wind, cinders, heat shimmer), FlowWorks (earthworks that fill with water, tar and fuel; 21 walk stations in its showcase walk, per the run's DONE), MovingDunes (sand, ash and snow that drift with the wind), Graffiti (a colony's walls as a record of its people), SharedWorkSpots (two benches that share one work spot), Stillsand (the poster desert: giant skeletons on a sea of sand under a sun that never sets), WreckedMachines (the Jawa find dead machines and bring them back one grade at a time), ExplosiveKnockback (blasts that throw what is near), Arms (368 weapon and armor numbers reset, per the run's note), Balance, GeminiAudio and DroidVoices (sound), FirstLanding (the Jawa's theft of the ship in the Hutt scrap yard, the landing and the camp).
- **What is not finished and the painter should not claim:** the whole game is not done; WholeGame's own list of open questions for him (who comes when the alarm runs out, how far the first launch reaches) is open; the Tusken Raiders' art "looks absolutely ridiculous" and is to be redrawn; Explosive Knockback's bar 8 was skipped for the walk on his word; the Maturation Pipeline is stopped, not removed ("I'm not asking you to decomission it right now").

## 8. UNMEASURED in this file

- Total tokens and hours of all HanSolo runs (only the study's SharedWorkSpots figure and a card's 9-run figure are quoted, as theirs).
- The number of reviews that found nothing (each fresh review "finds two to six, mostly polish", per WholeGame's note; not counted by me).
- The other machine's runs and their count (this file counts the 59 folders on SteveDesktop's copy).
- Who generated the Firehawk's working flight frames (the owner's words say a "successful flight image generation process"; the tool is not named in these records).
- The number of walks the owner has taken (four verdicts above are on file in run inboxes; others may be recorded elsewhere).
