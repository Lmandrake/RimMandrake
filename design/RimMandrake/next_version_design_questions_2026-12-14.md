# Next versions of three passed mods: your design questions

You asked to pick the next versions yourself. Here are the choices, one mod at a time. Each mod's next version is
0.2.0. Every new rule gets a test that fails first and passes after the change. Each test has a written reading for
pass and for fail. Each version also runs its old tests again on today's test machinery. A fresh judge read the
three proposals against the code before this page was written, and corrected them.

## Wrecked Machines

- **Today:** colonists find wrecked factory machines and repair them in steps: wreck, Kludged, Refurbished, original.
  Each step works better. The 19 machines have new cold pictures for every step and facing; they wait for your picks.
- **The proposal adds:** the new pictures in the game, fire inside a working smelter that shows its repair step, and
  repaired machines that do not make raids bigger.
- **How it is tested:** a program measures how far apart the pictures of two steps are. A fresh judge names the step
  of each machine from screenshots. A live scene reads the fire on powered and unpowered smelters. Another live scene
  reads the colony's wealth before and after a repair. Then your walk.

**1. Must you pick every new machine picture before the version is tested?**
- **A. Yes. You pick on the sheet, and refused pictures are redrawn first.** You see only pictures that you chose.
  Gain: the look test and your walk judge the pictures you want. Cost: the version waits for your sheet (19 machines,
  4 steps each); each refused picture adds a redraw and a judge round.
- **B. No. A fresh judge passes the pictures, and you judge them at your walk.** Gain: the version starts at once.
  Cost: a picture you refuse at the walk sends the version back.
- Recommended: **A**. The version's main promise is how the machines look, and only your eye decides that.

**2. Should a working smelter show fire inside it that tells its repair step?**
- **A. Yes, the smelter only.** A Kludged smelter's fire gutters, dies in places and leaks smoke. A Refurbished
  smelter holds a clean fire with a surge now and then. An original burns steady. An idle or unpowered smelter is cold
  and dark. Gain: the repair step reads at a glance while the machine works. Cost: medium code; no new art (your
  chosen "gutter and surge" layers exist); one new on/off setting; one live scene.
- **B. Not in this version.** The smelter stays cold art only. Gain: a smaller version. Cost: the version loses its
  second promise.
- Recommended: **A**. You asked for it and picked its style; the art is made.

**3. Should the other 19 machines also get fire or lights by step?**
- **A. Later, in the version after this one.** Gain: the smelter proves the method first. Cost: the other machines
  stay cold in this version (no false light shows).
- **B. Now.** Every working machine lights up by its step. Gain: the full look at once. Cost: about 219 new picture
  layers and a large judge round; the version takes weeks, not days.
- Recommended: **A**. One machine proves the method at low cost before the large art round.

**4. Should a repaired machine stay out of the colony wealth that sizes raids?**
- **A. Yes.** A wreck, a Kludged or a Refurbished machine adds nothing to raid wealth and still sells for its value. A
  machine restored to the original counts as normal. Gain: repairing is no hidden raid cost. Cost: small; one cheap
  live reading.
- **B. No.** Repaired machines count like any building. Gain: a smaller version. Cost: each repair makes the next raid
  bigger, and the player is not told why.
- Recommended: **A**. Small, cheap to test, and it was your ask for a later version.

**5. Should a quest lead the player to a wreck, or give a part for repairs?**
- **A. No. Wrecks are found on the map, as today.** Gain: nothing new to design. Cost: none.
- **B. Yes.** A quest points at a wreck or rewards a repair part. Gain: wrecks tie into the story. Cost: medium; it
  needs its own design first.
- Recommended: **A**. The proposal reads your "via plot" as the campaign's story, not this mod's.

**Decided by nobody yet, no answer needed now:** the exact rhythm of the smelter's fire (how often it gutters, how
strong a surge is). The build sets it, and your walk judges it.

## Graffiti

- **Today:** colonists paint marks on walls: tags, scrawls, throw-ups, sigils of their faith. A mark changes beauty,
  mood and opinion. Marks lead to grudges and fights. Raiders tag walls, and a standing raider mark brings raids sooner
  or larger.
- **The proposal adds:** four repairs. An "any mark" paint order no longer paints over its neighbour. An old scrawl
  stays uglier than an old tally. A grudge waits until the painter is free. Four marks that read as blobs at play zoom
  are clearer. It also adds four tests built from past bugs that only a live game found.
- **How it is tested:** first, all the old live tests run again on the unchanged mod. This is the proof that today's
  machinery still passes a mod that passed before. Then each repair gets a test that fails on today's build, the full
  live pass, and your walk with one new stop for each repair.

**1. What is this version for?**
- **A. A clean control: the four repairs and the four new tests, and nothing new to draw.** You see two orders side by
  side give two marks, old scrawls that stay ugly, fights that wait for a free painter, and four clearer marks. Gain:
  the smallest change to a mod that is known to pass, so a failure points at the machinery. Cost: small to medium;
  passes in days.
- **B. The control, and a redraw of the six vandal marks.** They lose the brown smudge that reads as overpaint at play
  size. Gain: better-looking vandal marks. Cost: six new pictures and a judge round; you passed them at your walk.
- **C. The control, and a second picture for 34 marks that have only one.** A big wall repeats less. Gain: more
  variety. Cost: 34 new pictures and their looks; large; weeks.
- Recommended: **A**. Graffiti's best use now is as the known-good control, and new art adds a judge round.

**2. Should the version build four tests from bugs that only a live game caught before?**
- **A. Yes.** The player sees nothing. Gain: four kinds of bug are caught in seconds without a game. Today's offline
  tests caught none of 11 faults planted in these parts of the code. Cost: medium. One of the four (old saves) may
  prove too hard offline; it then stays a live test, and the record says so.
- **B. No.** Gain: a smaller version. Cost: those four bugs are found only by a live run, as before.
- Recommended: **A**. These are the meaningful tests you asked for, and they add no rule for the player.

**3. When you place an "any mark" order beside another order, how wide may the painter's pick be?**
- **A. Only as wide as the free wall.** Both orders give a mark, and no mark is painted over. Gain: orders do what the
  player placed. Cost: small; the fix exists and was tested, then held out of the first version.
- **B. As today.** The painter may pick a wide mark that paints over the order beside it. Gain: none. Cost: the player
  loses a mark they ordered.
- Recommended: **A**. Today the player can lose a mark that they ordered.

**Decided by nobody yet, no answer needed now:** the stale checks of the release tool. They are mended when a release
is next made.

## Utility Creatures

- **Today:** two trained beasts work on command. The digger digs a pit or levels ground, and the feller clears a stand
  of trees. Left to their nature, they dig and fell a little on their own, and signs show what they did. Both still
  use the bear's picture.
- **The proposal adds:** a badly hurt beast leaves its command and rests, as a vanilla animal does. The give-up line
  names the real cause (hurt, hungry, exhausted, or commands switched off). A feller that shares its stand with a
  colonist or another feller finishes the job instead of giving up. The tests read what the rules say.
- **How it is tested:** first, the four old live scenarios run again on the unchanged mod. Each rule then gets a test
  that fails first, offline, in seconds. Two new live scenes stage a wound on one digger beside a healthy one, and a
  colonist cutting in the feller's stand. Then your walk. No new art and no sitting with you are needed.
- Already settled by your words at the last walk: the beast stops only for what stops a vanilla animal. That rule is
  not asked again here.

**1. What goes into this version?**
- **A. The two rule changes and the stronger tests.** You see a hurt beast rest, true give-up lines, and a shared
  stand cleared. Gain: your two walk asks, with tests that decide them. Cost: small to medium; days.
- **B. A, and offline tests for five more game files that this version does not change.** You see nothing more. Gain:
  more of the mod is covered offline. Cost: medium to large; it adds days.
- **C. The two rule changes only, without the test repairs.** Gain: the smallest version. Cost: a pass says less: two
  nature signs stay unread by a program, and three old live scenes keep known faults.
- Recommended: **A**. It is small, it changes code that the old tests read, and its pass can be believed.

**2. When do the two beasts get their own look, name and home?**
- **A. In their own version after this one.** One sitting with you for each beast, then new art. Gain: this version
  stays quick and shows soon whether the pipeline still works. Cost: the beasts keep the bear's picture for now.
- **B. In this version.** Gain: the beasts look like themselves sooner. Cost: two sittings and two art rounds; the
  version waits days to weeks.
- Recommended: **A**. You said at the walk that this is not yet the creature or art we will use.

**Decided by nobody yet, no answer needed now:** the further species, and the work animations, which wait for the
final art.

## Which one best tests whether the pipeline can still take a mod to a pass

**Utility Creatures.** Its version needs no new art and no sitting with you, so nothing outside the pipeline holds it.
Each of its three new rules goes through every stage: an offline test that fails first, the blind round, a live scene
and your walk. Its old scenes are already moved to today's test machinery, so the old-test rerun is quick. A stop on
this version is a pipeline fault. Graffiti is the best control for the old tests: it passed under the older pipeline,
and its first step reruns all 30 of its old live tests on the unchanged mod. Wrecked Machines is the weakest test,
because its main promise waits on your picture picks.
