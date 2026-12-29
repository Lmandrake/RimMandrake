# Diagnosis: how we build after the HanSolo runs

Written Sunday, December 27, 2026, 6:25 PM to 7:05 PM PST, by one Fable 5.2 worker on Archmagi, on your words of 6:20 PM.
It read both machines (Archmagi and Guardian), all 269 HanSolo runs, the rule files, the timers and the disks. It started
no helper and changed no rule, timer or run. It used the free game ArchSmall for ten minutes for one check, then stopped it.

Every number is **MEASURED**, **ESTIMATE** or **UNMEASURED**. A small mark like [n4] points to the note at the end that
names the source. "M" is million weighted tokens (`weighted_v2`). The Conductor read this page whole at 7:10 PM and corrected
three statements: Guardian's load, "nothing was ever loaded together", and the mark of the pipeline's minute tick. The other
figures are the worker's own and were not measured a second time.

---

## The answer on one screen

### Why the old pipelines were the wrong way

1. **We cut the mod into pieces, and no piece could see the game.** One agent that holds the whole mod and plays it finds
   its own faults in minutes. *Evidence: a HanSolo line reached a reviewed build for a fifth to a tenth of the old cost [n1].*
2. **We checked the work against paper. Only the game and your eyes are the truth.** *Evidence: your walk found faults
   that the last review missed in 23 of 25 walks [n2]; the old gates did no better (FlowWorks 0.1.0 came back from your
   walk four times after passing them [n1]).*
3. **Every failure became a rule, and every rule became a program.** The factory grew faster than the game. *Evidence:
   about 2.8 of 3.4 billion tokens went to work that was not a mod [n1]. The factory is 1.3 million lines of Python and
   2,011 test files today [n3].*
4. **We made the ticket the unit of work. The unit is the mod.** A ticket carries a task and drops the reason. *Evidence:
   2,657 tickets were filed in two weeks of November [n4]; the five worst stuck states cost about 200 hours [n4].*
5. **We added judges to make an agent's word safe. A fresh player is cheaper and better.** *Evidence: a builder says "all
   bars pass", and the first fresh review agrees in 1 case of 41 [n5].*
6. **We spent your attention on the machine.** Now it goes to the game. *Evidence: your recorded words then ("Keep
   SteveDesktop busy. Man I'm tired of saying that.") against your words now, which are about light, sand and droids [n1].*

### Your theory, tested: "freeing the workers from our rules released the creativity"

**Half right.** The freedom that mattered was freedom from the split and from the paper gates, not from the rule text.

- The rule text is cheap. A RimMandrake helper starts with 51,600 tokens loaded and a HanSolo builder with 26,400
  (MEASURED [n6]). The difference costs about 5M a day, about 3% of what HanSolo spends (ESTIMATE [n6]).
- The model is not the cause. Builds that started on Opus 5.6 failed fewer bars at their first review (25%) than builds
  that started on Fable (30%), for half the tokens (MEASURED, 9 against 32 builds, not the same mods [n7]).
- The creativity is mostly yours. Left alone, builders made working features on weak ground: the Warscar was "just a big
  blob", the first Rust Cathedral "mazes stuck on a circuitboard". After a deep design pass with you, the same biome got
  "GREAT JOB, huge progress!" [n8].
- HanSolo is not rule-free. It has a harness of 38,600 lines and 40 test files, written in 11 days [n9]. It is on the
  same road as the factory, only earlier.

### Retire now

| What | It costs today | Safe? |
|---|---|---|
| The stopped pipeline's status page | 2.3 processor-hours a day [n10] | SAFE NOW |
| The stopped pipeline's minute tick. It also keeps the clone level that every timer runs from, and ends stops at their time | 5.9 processor-hours a day [n10] | NEEDS A LOOK |
| The timers of three things you turned off on Dec 17 and 18 (quiet scan, outside reviewer, its lander) | they wake every 10 to 15 minutes to do nothing | SAFE NOW |
| The six models of our own process from October | tests and reading time; you called them "useless in my eyes" | SAFE NOW |
| The test lane tick that looks for tests while no mod may run | 9.6 processor-hours a day [n10] | NEEDS A LOOK |
| The checks that keep landings fast, on both machines | 30 processor-hours a day [n10] | NEEDS A LOOK |
| 117 GB of role clones and kept check trees on Archmagi | disk only [n11] | NEEDS A LOOK |
| 152 bridge tools that no run called | reading time for every agent that lists the tools [n12] | NEEDS A LOOK |

The one decision that frees most of it is yours: your order of Dec 19 says "machinery stays in place, unrun". It is not
unrun. Section 7 has the full list.

### Build next, in this order

1. **One load of all our mods together, with the game's own list of who patches what.** Ten minutes of game. My trial
   found 201 game methods that two or more of our mods patch, and five mods that each rewrite the wind (section 1).
2. **A walk rehearsal check and one shared walk stager.** 10 of 41 first reviews said the walk could not be walked [n5].
3. **A look bench**: one kit from the three offline picture simulators built today. Your walks find look faults; a look
   page on your phone finds them before the build.
4. **A biome tile sweep on the free headless games.** The Abyss had 2,800 plants at +2 °C and none at -5 °C [n13].
5. **One table of numbers for the balance talk**, each row checked by a live count.

### What still plagues us, by cost

1. **Your walk hours.** 56 mods have a build run; 16 have been walked; 5 parts have a passed walk on record [n14]. More
   builders do not change this.
2. **The new builds have not been loaded together.** Each was built alone on its own small list. The full list last ran on
   Dec 19 and 20, with about 61 of our mods, before most of these builds existed.
3. **The Conductor's load**: 1,245 record entries, 407 open items, about 890 commits a day, 80% of them ledger lines [n3].

---

## 1. Simulators

### Which past ones changed a decision

| Simulator | When | What it decided | Verdict |
|---|---|---|---|
| Account plan sweep: the real plan code through a simulated week, 378 cases | Nov 25 | Found 5 kinds of wrong account switch before any happened live [n4] | **Changed a decision.** Real code, fake world |
| Ignition engine proof: two fire rules and three smoke rules, no game | Dec 2 | You picked "moving edge and plumes", and long embers "only in a visible extreme" [n15] | **Changed a decision.** "That was some beautiful simulating" |
| Explosive Knockback sight lines against the game's own code | Nov 25 | 0 of 999,162 lines differ, so the mod's model can be trusted [n4] | **Changed what we trust.** Real game code |
| One Light and carried light: offline pictures from real captures | Dec 27 | The rule of light for roofs, pits and lamps; who carries a light | **Changed a decision.** It matches the game: five readings agree within 0.009 (I ran its check today [n16]) |
| Buried things: offline pictures with the game's textures | Dec 27 | Burial is one way, by a thing's real height | **Changed a decision.** Its check could not run on my Python (no scipy): COULD NOT LOOK |
| Kernel fuzz in 13 mods | Nov | Caught 21 of 21 faults planted in the kernel and 0 of 31 planted in the code that calls it [n4] | **Half.** Sound for the pure part, blind above it |
| Pyrelands burn model, fitted to your walk saves | Nov | UNMEASURED: no record shows a decision that waited on it | **Unknown** |
| Balance graphs (weapons, armour, creatures) | Dec 20 | Nothing yet. Its first review found 21 lines that "would mislead the talk" [n17]; the talk has not happened | **Not proven** |
| Six models of our own process (tickets, seats, loops) | Oct 27 to Nov 1 | Nothing. They model a process that no longer exists. Your words, Nov 1: "useless in my eyes" [n15] | **Only looked good** |
| Router simulator | Dec 1 to 8 | It shaped the router of a pipeline that stopped 11 days later | **Changed a decision that no longer matters** |

**The pattern.** A simulator paid when two things were true: it ran real code or was checked against a game reading, and
a decision was waiting for it. It only looked good when it modelled us.

**Do they still pay in the HanSolo era?** Yes, but the class moved. Builders write their own physics models when they
need them, without being asked: a gas model (Watchers), a delta model (Miasma), a map model (Abyss), cloth and flight
models (Kept). Only 3 of 727 wishes in the runs' wish lists ask for a simulator [n18]. So do not build physics
simulators centrally. Build the ones that no single builder can build, because they need all the mods or need you.

### What deserves building now, ranked

Ranked by faults and live-game hours saved. Costs are ESTIMATES against one median mod build (28M [n19]).

| # | Simulator | The question it answers | What it reads | How we check it against the game | Cost | What would prove it useless |
|---|---|---|---|---|---|---|
| 1 | **Clash list** | Which of our mods change the same game method or the same map layer? | The game's own patch list with every mod loaded; the mods' source for map layers | It *is* the game's reading; the source scan is checked against it | under 5M | The first ten rows, tried live in pairs, show no fault |
| 2 | **Look bench** | Will this look right before we build it? | Game textures, real captures with their cell maps, the rule as a few numbers | Its own check: the same scene in the game and in the picture, within a set difference (One Light does this today) | 15M to make one kit of the three | Your walks of mods built from a look page still find look faults as often |
| 3 | **Biome tile sweep** | On which tiles does this biome work? | Each biome, generated on 5 temperatures and 3 seeds on the free headless games; a count of plants, animals, water, hazards | It is the game | 10M | No biome reads differently between tiles |
| 4 | **Number table** | Is each weapon, armour, food, creature and hazard in line with the base game? | Every definition of our mods and of the base game | A live count for a sample of rows (the Balance run found its worst error this way) | 30M | The balance talk changes no number |
| 5 | **Tick budget** | How fast is the game with all our mods at once? | One timing read per mod on its home map (the bridge has the tool; 38 runs used it [n12]) | Load five mods together; the sum must be within 30% of the reading | 10M | The sum is wrong by more than 30% |
| 6 | **Game seat sweep** | Where does a run wait with a free game beside it? | The real next-step and game-lock code against a simulated day | Replay of last week's lock history (18,571 lines exist [n20]) | 20M | It finds no stuck state that the week did not already show |
| 7 | **Per-mod physics** | fire, gas, sand, liquid | - | - | - | Do not build centrally: builders already do |

### The trial of number 1, with what it showed

I wrote a scan (about 150 lines of Python, no game) that reads the C# source of every mod of ours, the newest HanSolo
copy first, and lists the game methods each mod patches and the shared map state each mod writes.

**What it showed (MEASURED [n21]).**

- 163 mods read, 140 with C# source. They patch 994 different game methods. **201 of those are patched by two or more of our mods.**
- The worst: `Pawn.Kill` (11 mods), the prey rule (8), pawn buttons (8), trade execution (8), reachability (7), plant harvest (7).
- **Five mods each patch the wind tick**: Abyss and Sleeping Ice hold the air still, Leaning Scrub runs a wind calendar,
  Terminal Biomes adds a shore wind, and Moving Dunes writes "the one wind" back for every reader. I read all five in the
  source: all five are real. A research note of Dec 22 said that no mod of ours patched the wind manager. Five days later
  five do, and none names the others in what the worker read, because each was built alone.
- Shared map state: 64 mods set terrain, 22 change the weather, 18 touch wind, 18 start fire, 79 interrupt pawn jobs.

**The check against the real game.** I started ArchSmall on its present list (25 mods, five of ours with patches), asked
the game for its real patches on 159 types, and stopped it.

| | Count |
|---|---|
| Real patches of our five mods on the asked types | 222 |
| Of those, named by the scan | 188 (85%) |
| Real patches that the scan missed | 34: patches made in a loop, and property getters |
| Scan names that were not real patches | 40 of 228 (18%): a mod's own helper methods, and methods that a patch only calls |

**Good:** it is right often enough to rank pairs for a live scene, and it found the wind clash that no review can find.
**Bad:** it is a copy, with an error of 15 to 18%. The game holds the exact list. The bridge tool that reads it
(`jawa/harmony_patches`) answers one type at a time and was called by 6 of 268 runs [n12]. So the right form is not my
scan: it is **one load of all our mods and one dump of the game's whole patch list**, which has no error at all. Keep
the scan only for the map layers, which the game's list cannot show. The result rows are committed beside this page [n21].

---

## 2. Testing tools and recommendations

### What we asked for and what happened

You asked the runs three ways: a page of testing ideas, two "tool dreams" lists, and a wish list at the end of each run.

| Asked for | Built? | Used? (of 268 runs [n12]) |
|---|---|---|
| A calm map: reload and stop the event, instead of running again | Yes, `calm_profile` | **215 runs.** The most used tool we have |
| Read the game log after every load | Yes, `logcheck.sh` in the kit | 229 runs |
| Label the cells in a picture | Yes | 56 runs |
| Watch over time, not one frame (frame bursts, strips) | Yes | 32 runs (bursts), 62 (board captures) |
| A speed meter in the bridge | Yes, `tps_report` | 38 runs |
| "Who interrupted this job?" | Yes, `job_trace` | 28 runs |
| A fixed daylight for captures | Yes, `fixed_sun` | 78 runs |
| A shared stage kit (spawn, wipe, roof, terrain) | Partly: `make_site.py`, 174 runs | Runs still wrote their own: 7,355 tool files, a count inflated by copies in review folders [n22] |
| A film or flip-book capture | No kit tool | 61 film scripts lie in run folders [n22] |
| Read a mod's own number grid (sand, snow) as a sum and a difference | No | Each powder mod writes its own |
| A save that refuses to carry a test fixture | Not found in the calm map's source | - |
| Paired seeds with a stopping test | No: the words stand only in the ideas page | 0 |
| Load every kept save on each new build | No kit tool found by a search | UNMEASURED |

**Verdict.** What was built was used heavily. The calm map alone repaid the whole exercise. What was not built is
mostly staging, and each run pays for it again.

### What the 727 wishes say [n18]

| Theme | Wishes | Runs |
|---|---|---|
| Captures, zoom, film | 85 | 67 |
| The game log and errors | 86 | 64 |
| Clicking and reading the game's windows | 74 | 56 |
| Ordering pawns: draft, jobs, needs | 73 | 62 |
| Staging recipes: a healthy crew, a site, a camp | 70 | 56 |
| Game time: advance, speed, days | 68 | 56 |
| The game lock: wait, claim, adopt | 68 | 54 |
| Deploy, build, version | 57 | 49 |
| Headless games | 28 | 21 |
| Tool argument names and error texts | 27 | 25 |
| One lasting bridge client | 25 | 25 |
| A simulator | 3 | 3 |

Three wishes repeat in the runs' own words:

- **A tool that answers wrong without saying so.** A map search given a rectangle in the wrong form returned the whole
  map with "success". A list cut at its limit said nothing. A pawn list came back empty for a filter it did not know.
- **Tool names that must be guessed.** Runs called 607 different tool names that do not exist, 1,352 times, in 181 of
  268 runs [n12]. The top guesses: `spawn_thing`, `cell_info`, `teleport_pawn`, `destroy_thing`, `list_tools`.
- **A crew that dies of the staging.** "Two hiding plays died of my staging before the third told me something."

### What to build next

1. **Walk rehearsal and one walk stager.** The walk-staging script exists in 65 run folders [n22]. 10 of 41 first
   reviews said the walk could not be walked [n5]. One walk showed every one-picture thing upside down [n2]. A check
   that loads the walk save, visits each station in order and reads back each sign would catch all three kinds.
2. **Answer the 30 most guessed tool names**, each with the real name. One table. It ends 1,352 dead calls.
3. **Three crew recipes in the kit**: healthy crew, shut-in crew, unattended camp, each with a read-back that the food arrived.
4. **A film tool in the kit.**
5. **Make silent answers loud**: a search that cannot read its rectangle refuses; a cut list says "cut at N".

---

## 3. The bridge and its companions

**Honest state.** The bridge is the best thing the pipeline months left us. Every HanSolo run stands on it.

| | MEASURED [n12] |
|---|---|
| Companion tools | 481, in 106,000 lines of C# |
| Called by at least one HanSolo run | 329 |
| Never called in 268 runs | 152 |
| Tools that carry 90% of all calls | 95 |
| Tools used by ten or more runs | 126 |
| Commits to the bridge since the pipeline stopped | 24 of 7,431 (0.3%) [n3] |

**The biggest gaps.**

1. **Wishes do not reach the bridge.** The runs wrote 727 wishes; the bridge got 24 commits. A HanSolo run may not write
   to RimMandrake, so it writes its probe into its own mod instead, and the next run writes it again.
2. **Silent wrong answers** (section 2). This is the fault our "four answers" rule exists for, inside our own tool.
3. **The generic escape hatch is among the twenty most used tools.** 109 runs used `static_call`, 729 times. Each use is a
   tool that is missing or was not found.
4. **Games run different companion builds.** ArchSmall refused my claim today for an old build. A run that moves between
   games can meet a tool on one and not on the other.
5. **Each call starts a new Windows Python, about 2 seconds.** One run made a lasting client and reported its checks 40
   times faster [n18]. The kit still starts a new one for each call (MEASURED: `harness/run_tools/rbpy.py` calls `rb.sh`).

**Dead tools.** 152 never called. Not all are dead: 20 `world_*` tools wait for the planet, which is painted once at the
end. The likely dead ones are those of retired tests and one-time jobs: the Gimme Some Slack playtest collectors, the
oracle tools, the telemetry marks, the character-roster tools. The list is committed beside this page [n12]. The raid
tools of Dec 17 are used: `fire_raid` by 22 runs, `raid_preview` by 10. The C# scene runner is not: 0 runs.

---

## 4. What the HanSolo runs taught

### The numbers (both machines, read 6:30 PM Dec 27)

| | MEASURED |
|---|---|
| Runs with at least one session | 269: 65 builders, 204 reviews [n19] |
| Topics | 64, of which 56 are game mods |
| Weighted tokens | 1,784M, a floor (663 of 748 sessions measured): builders 1,220M, reviews 564M (32%) |
| Active hours | 1,637: builders 980, reviews 657 |
| For one mod, builder and reviews | median 28M and 27 hours; the middle half 18M to 44M; the largest 97M (Moving Dunes) |
| Reviews for one mod | median 2; 13 mods have six or more; the most is 15 (Small Things) |
| Builder sessions by model | 251 Fable 5.2, 233 Opus 5.6, 45 Opus 5.5 [n7] |
| Review sessions by model | 218, all Opus |
| Harness spend against mod spend, last 7 days | 92.5M against 1,271M: 7% [n9] |

**Passes.** 5 parts have a passed walk on record: Pyrelands, the Deep Desert Tribes, the Stillsand, Shared Work Spots
and Explosive Knockback [n14]. So a pass cost, so far, about 350M each if all spend is charged to them, which is unfair:
the spend bought 56 built mods, not 5. The fair statements are two. **A reviewed build costs about 28M. A passed walk
is limited by your hours, not by tokens.** The pipeline's record was 13 passed versions of 8 mods in 24 days [n1];
HanSolo's is 5 parts in 11 days. By passes a day, HanSolo is not ahead. By mods built, it is far ahead.

### What reviews find, and what you find

| | MEASURED |
|---|---|
| First reviews read | 41 [n5] |
| Bars failing at the first review | 187 of 647: 29% |
| First reviews with no failing bar | 1 of 41 |
| Findings in a first review | median 14; 615 in all |
| First reviews that say the walk cannot be walked | 10 of 41 |
| Walks with a record of what the review missed | 25 [n2] |
| Walks where the review missed nothing | 2 |

What you find that reviews miss is almost always **look and intent**: flames beside their holders, sand that reads as a
flat layer, art that reads as modern steel and not old bronze, droids that obey like colonists, a station that asks you
to confirm a fix. A review checks bars. Nobody compares the look with the Utinni ship. That is a fact about what a
review is for, not a fault to tune away.

### Where the hours went [n23]

Of 1,667 hours of run time on both machines:

| | Share |
|---|---|
| The model thinking and writing | 35% |
| Asleep until a background command printed something | 15% (248 hours) |
| Other shell commands | 12.5% |
| Deploy, start and load of a game | 11% (189 hours) |
| Pictures | 7.5% |
| Other bridge calls | 3.4% |
| Waiting for a game lock, in the open | 4.9% (81 hours) |
| Compile | 2.6% |
| Game clock advance | 2.4% |

The 248 hours asleep cannot be split by the record: a run sleeps while a lock wait, a long scene or a load runs behind
it. So the true wait for a game is between 81 and 329 hours: UNMEASURED inside that range.

### What HanSolo still does badly

1. **It does not know when it is done.** 1 builder claim in 41 held.
2. **It cannot judge look.** 23 of 25 walks.
3. **It stages walks badly.** A quarter of first reviews.
4. **It designs weakly when left alone.** Your words, Dec 24: "Many of the biomes are weak in design and it shows in their walks."
5. **It never meets another mod.** 201 shared methods; nobody has loaded the new biomes and the wind mod together.
6. **Review loops run long.** 13 mods have six or more reviews, though the guard says two after all bars pass. (The guard
   starts again at each walk; how many loops it truly allowed is UNMEASURED.)
7. **Its builds do not come home by themselves.** Two builds that you accepted on Dec 21 had not reached RimMandrake on Dec 24 [n8].
8. **Its harness grows.** 103 scripts in 11 days.

---

## 5. Why the old pipelines were the wrong way

The six bullets are on the first page. Here are the rival causes, weighed.

| Rival cause | For it | Against it | Weight |
|---|---|---|---|
| **One agent holds the whole mod** | The cost fell 5 to 10 times on four of five mods that both methods built [n1]. The old stuck states were all hand-over states [n4] | Solo runs started from the pipeline's code on the older mods | **Large** |
| **Direct contact with the game** | A fresh player finds a median 14 faults in a first review; the old gates read records | - | **Large** |
| **Your design talks and cards before the build** | Weak biomes without them, strong after. Your words went from 40 to 90 a day (Dec 16 to 19) to 190 to 330 a day (Dec 20 to 27) [n24] | - | **Large, and it is the part people miss** |
| **A stronger model (Fable)** | Fable found 7 real faults where Opus found 3 in the blind test [n7] | Opus found all planted faults too, at the same price for each fault; Opus-started builds failed fewer bars at first review | **Small for building, real for design** |
| **Engine and tools inherited from the pipeline months** | Every run uses the bridge, the calm map, small lists, the kit | - | **Large, and silent: HanSolo did not start from nothing** |
| **Laxer judging** | "A player would mind" replaced a proof for each bar | Your walk is as strict as ever, and it still returns most mods | **Small** |
| **Freedom from the rule text** | Builders load half the text | 5M a day; helpers with the full text do good direct work every day | **Small** |

**What the evidence cannot separate.** The whole-mod agent, the game contact and your design time all arrived in the
same week. No run has one without the others.

**The cheap experiments that would.**

- *Rule text:* build one new middle-sized mod twice from the same guide, same model. One builder loads RimMandrake's
  two rule files as well. Compare tokens and failing bars at the first review. Cost: two builds, about 55M.
- *Design time:* build one biome from a one-page vision with no cards, and one after a card sitting. You walk both
  blind. Cost: two builds and one hour of yours. This is the experiment I would run first, because its answer changes
  how you spend your evenings.

---

## 6. Harmful rules

The test for "harmful": the rule costs more than the danger it guards, by a measurement.

### Rules that cost more than they protect

| Where | The line | Evidence | Do |
|---|---|---|---|
| Global file, "A prose requirement with no program that enforces it is an unenforced fault"; RimMandrake `CLAUDE.md`, "A prose requirement names the program that enforces it" | "Count a requirement no program enforces as an unenforced fault and repair it" | This is the engine of point 3 on the first page. It turns each sentence into code, a test and often a timer. Result today: 1.3 million lines, 2,011 test files, 68 timers of ours on Archmagi [n3][n10] | Replace both with HanSolo's line: "No new rule, file or tool until the fault it answers has cost something twice." Its commit check already exists |
| RimMandrake `CLAUDE.md`, "After a change, only the checks that the change touches run again" | "re-run only the checks whose declared reads or exercises a change touches" | The promise is cheap landings. The machinery that keeps the promise costs 30 processor-hours a day on two machines [n10], for a repo where 80% of commits are ledger lines | Keep the idea. For a commit that changes only records, run nothing |
| RimMandrake `CLAUDE.md`, "Code is clean when its promises are tested" | "write new pipeline pages before code, and keep Gemini scanning unread pipeline files" | You stopped the Gemini scan on Dec 17 and 18. The line is false today, and its timer still wakes | Delete "and keep Gemini scanning unread pipeline files". Keep "page before code" only for code that many runs read: the publish door, the game lock, the account plan |
| RimMandrake `CLAUDE.md`, twice ("Known work is done directly" and "Code is clean") | "one fresh reader who did not make the fix reads the fixed files once" for each fix | Your own ruling for mods, Dec 19: "fix ALL fixes in a batch, then end the fixer", with one review for the batch. The per-fix read is the old way. Its cost is UNMEASURED | One fresh read for a landing, not for a fix. Keep the per-fix read for the three shared pieces named above |
| RimMandrake `CLAUDE.md`, "Any provider can do any pipeline job" | "Build every pipeline component and joint so Claude, Codex, and Gemini can run it" | The pipeline is stopped. HanSolo builds on Claude. The rule triples the surface of machinery that does not run | Move to the page that loads only when the pipeline does |
| Your order of Dec 19 | "machinery stays in place, unrun" | It runs: 38.5 processor-hours a day on Archmagi [n10] | Decide that the pipeline does not return as it was. Section 7 follows from that |
| RimMandrake `CLAUDE.md`, "Every mod ships superb Mod Settings" | "plain on/off switches" for everything | One review spent 1.5 game days checking 233 switches and found 0 bad [n8]. About 12% of review findings concern a switch [n25] | Your call. My view: a switch for what a player would turn off, not for each patch |

### Rules that only look harmful

- **The 38 KB global file in every helper.** It holds sections that cannot apply on Archmagi (macOS settings, JPL web
  sites, mail, Slack, citations). They cost about 5M a day in all (ESTIMATE [n6]). Cutting them is free but small.
  HanSolo already shows how: one launch option keeps the global file out.
- **The long item names.** My own run is called by a name of 58 letters, cut short in its unit name. It costs reading
  time, not work. Your rule; I would cap a name at five words.

### Rules that earned their place: do not cut

| Rule | Its evidence |
|---|---|
| Your walk is the only verdict; one fresh review before it | 1 of 41 builder claims held |
| "Could not look", "failed", "zero" and "empty" are four answers | A watch on Guardian read a failed call as "a seat is missing": 216 false starts [n8]. The runs' worst tool complaints are this fault |
| Never invent a number or a quote | A check found 13 of 38 "quotes" that were not your words [n1] |
| Claim the game before you drive it | Two drivers leave a bridge stuck |
| Test on a calm map | 215 runs |
| Never let a game run long; project the rate | One run let a game run three game years, about 7 hours [n20] |
| Develop on small lists | A 22-second load against 15 minutes. But add the one full load of section 1 |
| Known work goes on the direct line | It is the RimMandrake twin of a HanSolo run: one worker, start to end |
| A limit names the danger it guards | Five runs restarted on the wrong model and spent the scarce Fable week for an hour [n9] |
| Fix everything in one batch, then one review | Your ruling of Dec 19 |
| Commit and push at once | October inputs were lost in an untracked folder |

---

## 7. Retire now

I retired nothing. Costs are processor-hours on Archmagi in the 24 hours to 6:40 PM Dec 27, unless marked [n10]. Part
of today's "dumb things" repair landed inside that day, so tomorrow's figures will be lower for the rows it touched.

| Thing | Costs today | What breaks if it goes | Undo | Mark |
|---|---|---|---|---|
| `rm-maturation-dispatch.timer` (every minute) | 5.9 h | No mod starts today either: 18 stops stand and the count of mods at once is 0. But the same tick keeps the clone that every timer runs from level with main, and ends stops and pauses at their time: those parts must move first | `systemctl --user enable --now` | **NEEDS A LOOK** |
| `rm-maturation-page.timer` | 2.3 h | The pipeline status page goes stale | same | **SAFE NOW** |
| `rm-quiet-scan.timer`, `rm-outside-reviewer-keep.timer`, `rm-outside-review-land.timer` | small, UNMEASURED each | Nothing: all three are stopped by your orders until December 2027 | same | **SAFE NOW** |
| The six process models and their six tests in `src/RimMandrake/Utils/sim` (not the account sweep) | test time; reading time | Nothing reads them | `git revert` | **SAFE NOW** |
| The false line in `CLAUDE.md` about the Gemini scan | it misleads each reader | Nothing | `git revert` | **SAFE NOW** (a rule file: the Conductor's act) |
| `testq-tick.timer` and its three watchers | 9.6 h | The test lane to Guardian. Whether a HanSolo landing still sends live checks through it: I could not tell | same | **NEEDS A LOOK** |
| `rm-tip-check.timer` | 10.1 h | The record of the last checked commit on main | same | **NEEDS A LOOK**: run it for commits that change code, not ledger lines |
| `rm-door-reads-refresh.timer` | 9.0 h here, 10.8 h on Guardian | Landings get slower | same | **NEEDS A LOOK** after the read of Dec 28, 4 PM that the Conductor already owes |
| `rm-public-monitors.timer` | 3.2 h | The public pages | same | **NEEDS A LOOK**: who reads them? |
| The Workshop timers: list dispatch, list effect, red dispatch, bundle monitor, router page | under 1 h together | Open list items stop getting helpers | same | **NEEDS A LOOK** |
| Daily model runs by timer: the findings judge (Opus), the follow-through reader, the weekly crystallize pass | tokens, UNMEASURED | Their daily reports | same | **NEEDS A LOOK**: does anyone act on the reports? |
| `~/rm/roles` on Archmagi: 52 GB of clones for pipeline roles | disk | A role that returns needs a new clone. Two were last touched Dec 3 and Dec 11 | clone again from the store | **NEEDS A LOOK**: read `git status` in each first; the Dec 24 health check found unlanded files in another clone |
| `~/rm/treecheck-kept` on Archmagi: 65 GB, 16 entries | disk | Landing checks may rebuild a tree once | it rebuilds | **NEEDS A LOOK** |
| 152 bridge tools that no run called | reading time | The planet tools are still needed | `git revert` | **NEEDS A LOOK**, tool by tool |
| Ledger lines as single commits | half of 7,431 commits; each wakes the checks above | Nothing, if they are batched | - | **NEEDS A LOOK**: one push every few minutes |

**The decision above the table.** Most rows wait on one sentence from you: "the Maturation Pipeline does not come back
as it was." Until you say it, the correct act under your Dec 19 order is to keep it all, and we pay for it daily.

### What was retired on December 28, 2026, with the cost before and after

Landed as commit cc34d1915da4 on December 28, 8:50 AM PST; the last clones were removed at 10:15 AM. "Before" is the 24 hours to 6:40 PM on
December 27. "After" is 80 minutes of December 28 (8:56 AM to 10:16 AM PST) multiplied up to a day. That time held about ten
landings of code, so the two checks of landings read high in it (an ESTIMATE until a whole day has passed).
All other figures are MEASURED. Retired unit files and saved work stand in `D:\ClaudeWork\rimmandrake\retired_units_20261228\` on each machine.

| Thing | Before | After | What was done | Undo |
|---|---|---|---|---|
| All timers on Archmagi together | 54.5 processor-hours a day | 32.6 (ESTIMATE) | the rows below | the rows below |
| Our timers on Archmagi | 76 timers of all kinds | 53 of all kinds | 24 timers retired | copy the `.timer` and `.service` back to `~/.config/systemd/user`, then `systemctl --user daemon-reload` and `systemctl --user enable --now <name>.timer`; the code comes back with the revert in the next row |
| Files, Python files and test files on main | 97,560; 7,690; 3,159 | 95,580; 6,864; 2,659 | 493,280 lines deleted and 6,476 added in 2,582 files | `git revert cc34d1915da4`; to read only: `./old-pipeline show PATH` |
| `rm-maturation-dispatch.timer` | 5.9 h | 0 | retired; the clone level, the ends of stops and the helper budget moved to programs that already run | `git revert cc34d1915da4` |
| `rm-maturation-page.timer` | 2.3 h | 0 | retired | the same |
| Quiet scan, outside reviewer, its lander | 0.4 h | 0 | retired | the same |
| `testq-tick.timer` and its watchers | 9.6 h | 0 | retired; no HanSolo landing and no direct worker used the lane | the same |
| Workshop timers: list dispatch, list effect, red dispatch, bundle monitor, router page | 1.0 h | 0 | retired | the same |
| Six process models and their tests | 24 files in `src/RimMandrake/Utils/sim` | 9 files | retired; the account sweep stays | the same |
| `rm-tip-check.timer` | 10.1 h | 12.4 h (ESTIMATE, high) | kept; commits that change only `infrastructure/state/` start no test (1 s and 24 s in two readings) | none needed |
| `rm-door-reads-refresh.timer` | 9.0 h on Archmagi, 10.8 h on Guardian | 10.3 h and 30.6 h (ESTIMATE, high) | left alone; the Conductor reads its cost on December 28, 4 PM | none needed |
| `rm-public-monitors.timer` | 3.2 h | 1.8 h (ESTIMATE) | kept, because the user reads the public pages | none needed |
| Daily findings judge | tokens, UNMEASURED | 0 | retired | the same as the first retired timer |
| Weekly crystallize pass | tokens, UNMEASURED | unchanged | kept: the pass of December 28 landed at least nine commits from its own reading | none needed |
| Weekly follow-through reader | tokens, UNMEASURED | unchanged | kept: one reader a week; who acts on its page is UNMEASURED | none needed |
| `~/rm/roles` on Archmagi | 53 GB | 26 GB | Designer, DesignerCodex, the Operations-loop-reading tree and a leftover of December 11 removed; Conductor, Operations and artpiped are in use | `python3 src/RimMandrake/rimflow/role_clones.py ensure Designer`; unlanded commits: `git fetch <folder above>/Designer_backup_branches.bundle` |
| `~/rm/treecheck-kept` on Archmagi | 65 GB | 66 GB | kept: the landing checks used every tree within the last three days | none needed |
| Mutation-test clones on Guardian (`~/mutation`) | about 11 GB | 6 MB of results | removed; no program runs them | clone again |
| 152 bridge tools that no run called | reading time | unchanged | left alone, by the brief | none needed |
| Ledger lines as single commits | about half of all commits | unchanged | left alone: these commits no longer start tests | none needed |
| Dead stops in `./pipe show` | 18 | 1 temporary stop, 2 standing holds | 17 stops of retired targets lifted | `./pipe off <target> --why "..."` |
| Tickets about the retired parts | about 67 open | 0 | dropped with the reason | `rimflow` keeps each one's text |

---


## 8. What still plagues us

Ranked by cost.

1. **Your hours.** 25 walks of 16 mods in 11 days. Each walk is rich ("VERY productive") and each returns the mod with
   new work, so the queue grows: 40 mods with a build run have never been walked [n2]. You also answered 93 cards in one
   night and write 190 to 330 messages a day [n24]. The hours for one walk are UNMEASURED; the walk tool logs each
   begin, and nobody sums them.
2. **The new builds have not met.** 56 mods, each alone on a small list since the full list last ran on Dec 19 and 20. The joined game is where the 201 shared methods,
   the five winds and the sum of all tick costs will show, all in the same week, if we do not look sooner.
3. **The Conductor's load.** 1,245 entries in its record (822 KB) [n3]; 407 open items; 92 open lines by its own count; a
   window that you reset by hand ("Before you ask me more cards, please reset your window"); your words bound to the
   wrong run today. The Conductor is the one door for cards, walks, landings and four machines.
4. **Game seats.** Between 5% and 20% of all run time is waiting (section 4). Companion builds differ between games.
5. **The machinery's daily cost.** 55 processor-hours a day of timers on Archmagi, 18 on Guardian [n10]; about 890
   commits a day, 80% ledger lines [n3]; 28 hook entries that run before the tool calls of each agent in the repo.
6. **Disks.** Archmagi is fine: 369 GB free, though 117 GB is role clones and kept trees [n11]. **Guardian is the
   problem.** Its Linux side reads a load of 5 of 18, but the whole machine, with four games on the Windows side, read 71 to 91% busy
   at 6:43 PM. Its fast disk is nearly full: 13 GB free of
   79 on one work disk and 54 of 295 on the other. The 864 GB that looks free is the slow disk, where git is five times
   slower and work is forbidden for that reason. More work on Guardian needs a second fast disk, which is a purchase.
   HanSolo's own repository is 54 GB, 9.3 GB of it history, with one file over the 50 MB limit [n8].
7. **Four machines, three accounts, sync by git every ten minutes.** Clones read "ahead and behind"; one fix pass sat on
   a machine that allows no connection [n3].
8. **Oversized inherited pieces.** 1.3 million lines of Python; a 177 KB book of rulings; 85 hook files; 481 bridge tools.
9. **Missing pieces.** The full load. The walk rehearsal. A road from a wish to the bridge. A measure of your walk hours.

---

## 9. The path

### The next week, in order

1. **Day 1, one hour.** Retire the SAFE NOW rows. Ask you the one sentence about the pipeline.
2. **Day 1.** Load all our mods on one free game and dump the game's patch list. Give the pairs to the owners of the
   mods. The wind first: decide which mod owns it, and the other four ask it.
3. **Day 2 and 3.** The walk rehearsal check and the one walk stager, in the kit. The 30 guessed tool names answered.
4. **Day 3 and 4.** The look bench from the three simulators of today. From then on a build whose bars are about look
   starts with a look page that you answer on your phone.
5. **Day 4 and 5.** The biome tile sweep on the free headless games. The number table for the balance talk.
6. **Every day.** Two walks, the shortest first. The Conductor's proposal of one evening for five quick mods is right.
7. **End of the week.** Run the design-time experiment of section 5.

### Stop doing

- Starting a new build while 40 wait for their first walk, unless you choose breadth first. That is a fair choice; name it.
- A third review after all bars pass.
- A new harness program for a fault that has cost once.
- A fresh read for each fix of a mod.
- Keeping the stopped pipeline "in place".
- Building simulators of ourselves.

### Where you are wrong, and where we are

**You.** The rules did not hold the creativity back; the split did, and the creativity is mostly yours. The machinery
is not unrun. Guardian looked idle, but four stuck console programs and four games were filling its processor, and its fast disk is nearly full. Not all the simulators were useful: the ones about us
were not, by your own words in November.

**We (the Conductor and its workers).** We answer faults with programs: 271 harness commits in 11 days under a rule
that says to wait for the second cost. We let review loops reach 15. We left two accepted builds unlanded for three
days. We left the stopped pipeline's timers running for eight days until you asked about waste. We hold finished pages
as "ready to show, not shown" while you wait for cards. And we built 56 mods and have not loaded the new builds together.

---

## Notes on numbers

- **[n1]** `old-designs:design/specs/2026-12-20-pipeline-vs-solo-vs-wholegame/report.md` (a Fable report of Dec 20, checked by a fresh
  Opus judge). Its figures: pipeline about 1.26B charged to mod versions and about 2.8B to other work in 25 days; 13 passed
  versions of 8 mods in 24 days; the same five mods cost 44M to 331M in the pipeline and 13M to 77M solo, with confounds
  that all favour solo. Not measured again by me.
- **[n2]** `python3 ~/hansolo/harness/lean.py walks`, read 6:30 PM Dec 27: "25 walks: 2 where the review missed nothing".
  The 25 walks are of 16 mods; 56 game mods have a build run [n19].
- **[n3]** MEASURED in the clone at origin/main, about 6:40 PM Dec 27: `git log` since the stop (Dec 19, 9:37 AM PST): 7,431
  commits; 5,928 touch only `infrastructure/state/`; 893 machinery; 551 design; 303 mods; 24 bridge. Lines: `rimflow`
  523,358 and `Utils` 768,028 of Python; 2,011 `selftest*.py` files; 85 files in `.claude/hooks`, 28 hook entries before a
  tool call; 116,405 ledger events; 407 live and 3,891 closed item files. Record: `conductor_record.py list -n 1245`.
- **[n4]** `design/specs/2026-11-26-simulation-census/one_page.md` and `evidence.md`.
- **[n5]** MEASURED: the `DONE` line of each `*Review001-*` run folder, 41 lines that state passing and failing bars.
- **[n6]** MEASURED: the first model call of 29 HanSolo builder sessions (median 26,403 tokens) and of 90 RimMandrake
  detached helper sessions since about Dec 26 (median 51,551). ESTIMATE: 25,000 more tokens on each of 6,978 calls in 35
  hours, at the cache-read price, plus one cache write a run: about 8M in 35 hours.
- **[n7]** MEASURED: the model named in each session file, 762 sessions, both machines. First-review failing share by
  the builder's first model: Fable 30% (32 builds), Opus 5.6 25% (9 builds); median builder spend 21.8M against 11.5M.
  The Opus builds had build plans written by Fable, and are other mods. Blind test:
  `~/dev/MandrakeWorkflows/design/research/Pipeline_vs_Solo/RESULT_GraffitiBlindCompare.md`.
- **[n8]** `~/hansolo/concepts/BIOME_VERDICTS_2026-12-24.md` and `HEALTH_2026-12-24.md`; the Conductor's record of Dec 27, 6:10 AM.
- **[n9]** MEASURED: `~/hansolo/harness`: 103 scripts, 38,630 lines, 40 selftests; 271 commits since Dec 16.
  `lean.py meter`: harness 92.5M, mods 1,270.8M, 7 days to Dec 27. The model guard: `harness/run_model.py`, its head text.
- **[n10]** MEASURED: `journalctl --user`, 24 hours to 6:40 PM Dec 27, the "Consumed … CPU time" line of each service.
  Archmagi: 54.9 processor-hours by 165 services, 38.5 of them by pipeline-era services; 76 timers, 68 of them ours. Guardian: 18.1
  processor-hours, 17 timers. Archmagi has 14 processors, so 55 hours is about 16% of the machine.
- **[n11]** MEASURED: `du` on Archmagi, about 6:40 PM: `~/rm` 242 GB (kept check trees 65, roles 52, runs 42, mirror 14, store 13,
  dispatch 13, bench 12); `~/hansolo` 54 GB (runs 44, `.git` 9.3). `df`: 369 GB free of 1,007. Guardian `df`: `~/rm` 13 GB free
  of 79; `~/rmbig` 54 of 295; `/` 864 free (the slow disk: `skills/using-stevedesktop/SKILL.md`).
- **[n12]** MEASURED: every Bash command and every written file in the session records of 268 runs on both machines,
  searched for tool names; the 481 names from the `[Tool(` lines of the companion source. A name in a script that was
  written but never run counts as a call, so "called" is a ceiling and "never called" is firm. Lists committed:
  `design/RimMandrake/diagnosis_2026-12-27_data/`.
- **[n13]** The wish list of `AbyssReview001` and the Abyss verdict of Dec 23.
- **[n14]** `src/big_mods.json`, the `walk` field: 5 parts. `src/RimMandrake/Utils/mod_roadmap.json` holds each verdict.
- **[n15]** `python3 src/RimMandrake/rimflow/owner_rulings.py --grep simulat`: your words and cards with their dates.
- **[n16]** I ran `~/hansolo/concepts/Light/sim/selfcheck.py` at about 6:52 PM Dec 27: five pairs, game against simulation
  (0.310/0.310, 0.232/0.232, 0.188/0.197, 0.087/0.082, 0.109/0.106); with `--planted` it caught 5 planted faults.
- **[n17]** The `DONE` lines of `BalanceReview001` and of the Balance run.
- **[n18]** MEASURED: 727 list lines in 160 `outbox/wishlist.md` files, sorted by words in each line. A wish can fall in
  two themes; 132 fell in none. The theme "save, load, walk" matched 231 lines but its words are too common to trust, so
  it is left out of the table.
- **[n19]** MEASURED: `harness/now.py --json` for each run, on the machine that holds its session records. 4 runs have no
  token figure. Median for one mod over the 56 game mods.
- **[n20]** `~/hansolo/harness/long_wait.py`, its head text; `~/hansolo/state/locks.jsonl`.
- **[n21]** The trial: the scan at 6:42 PM and the live check from 6:47 to 6:50 PM Dec 27. The scan script and raw answers stay 30 days in
  `D:\ClaudeWork\scratch\diagnosis-2026-12-27\clashmap\`. The result rows are committed as
  `design/RimMandrake/diagnosis_2026-12-27_data/clash_shared_methods.json`. The live check asked only the types that
  the scan had named, so patches on other types are not counted: the true share found is 85% or less. One of the six
  loaded mods of ours has no patch. The game copies on ArchSmall may be older than the scanned source.
- **[n22]** MEASURED: files in each run's `tools/` that are not in the kit: 7,355 files, 421,075 lines, 2,220 different
  names. A review folder holds a copy of its builder's tools, so the count of files written is lower: UNMEASURED.
- **[n23]** MEASURED: for each tool call in the main thread of each session, the time from the call to its result, sorted
  by the command's words; 268 runs, 1,667 hours from first to last line of each session. Calls that ran side by side are
  each counted, so the shares can overlap a little.
- **[n24]** MEASURED: `infrastructure/state/said/said.jsonl`, lines by day: 41 to 88 a day on Dec 16 to 19; 192 to 333 a
  day on Dec 20 to 27. It counts each message that you typed to a window that captures them.
- **[n25]** ESTIMATE: 204 `outbox/findings.md` files cut into blocks and sorted by words; the cut is rough.

**Could not look.** Monolith and Nomad (not read). The hours of one walk. The token cost of the timer-started model
runs. The Buried check (no scipy on my Python). Codex spend. Whether a HanSolo landing still uses the test lane.

## Appendix: pointers to evidence, by section

| Section | Read this |
|---|---|
| 1 | `design/specs/2026-11-26-simulation-census/`; `~/hansolo/concepts/Light/sim/README.md`; `~/hansolo/concepts/Buried/sim/buried_sim.py`; `~/hansolo/concepts/Droidworks/patchwork/sim.py`; `design/RimMandrake/diagnosis_2026-12-27_data/clash_shared_methods.json`; `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchHarmonyInspect.cs` |
| 2 | `~/hansolo/field_guide/testing_ideas.md`, `reviewer_tools.md`, `tools.md`; `~/hansolo/runs/MovingDunes-20261219T094706Z/outbox/tool_dreams.md`; `~/hansolo/runs/Pyrelands-20261218T222406Z/outbox/tool_dreams.md`; `~/hansolo/runs/*/outbox/wishlist.md` |
| 3 | `design/RimMandrake/diagnosis_2026-12-27_data/bridge_tools_never_called.txt`, `bridge_names_guessed.txt` and `bridge_tools_called.txt`; `skills/rimbridge/SKILL.md` |
| 4 | `design/RimMandrake/diagnosis_2026-12-27_data/hansolo_per_mod.json`; `python3 ~/hansolo/harness/lean.py walks`; `python3 ~/hansolo/harness/fleet.py --text` |
| 5 | `old-designs:design/specs/2026-12-20-pipeline-vs-solo-vs-wholegame/report.md`; `~/dev/MandrakeWorkflows/design/research/Pipeline_vs_Solo/` |
| 6 | `CLAUDE.md`; `/home/mandrake/.claude-accounts/system/CLAUDE.md`; `~/hansolo/harness/run_CLAUDE.md`; `~/hansolo/harness/lean.py --help` |
| 7 | `design/RimMandrake/diagnosis_2026-12-27_data/timers_cpu_archmagi.txt`; `D:\ClaudeWork\rimmandrake\art\dumb-things-2026-12-27\list.md`; `./pipe show` |
| 8 | `skills/using-stevedesktop/SKILL.md`; `~/hansolo/concepts/HEALTH_2026-12-24.md`; `design/specs/2026-12-22-conductor-window-small/` |
