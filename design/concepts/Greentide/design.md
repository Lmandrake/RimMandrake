# The Greentide: the design, seen from the ship

**Status:** the one design document for the Greentide biome (`RM_Greentide`, source `src/RimMandrake/Greentide/`),
rewritten 2026-11-18 on the owner's instruction to see every biome "through the lens of Utinni". It replaces the
older definition sheet, rosters, reviews and the cleanse proposal as the place to read; what happened to every idea
in them is in `design/concepts/Greentide/rewrite_choices.md`. Nothing has been deleted yet. The Greentide is one of
the six biome mods HELD BY OWNER: this is a design document only and it launches nothing.

**Revised the same day** after his card of 2026-11-18, 3:10 PM PST, which answered the three questions the first
pass had left for him here (cover from orbit, fuel, the hull) and ruled on how long a stop lasts. The answers are
written in below (see "The ship while it sits here"); the changes are listed at the top of `rewrite_choices.md`.

**Second reader, 2026-11-18** (a different agent from the writer, before any old file is deleted): the sources were
re-read, the ledger items among them, and this design was repaired in fourteen places. The largest: the fuel section
now follows his freeze rulings R5 and R24 of 2026-09-07, which the first read had not opened; the bank ambusher is
written as he ruled it on 2026-10-03; the shoal's blast-only hide is back in 0.1.0 on his typed words. The list and
the reasons are in the section "Second reader" at the top of `rewrite_choices.md`. The Greentide has no locked
Designer sheet or tree, so nothing here waits on a Designer run to reconcile.

**Who reads this next:** a Designer run on this concept is handed the list of files in `design/concepts/Greentide/`
(`src/RimMandrake/rimflow/designer_cleanse.py`, `case_text`), so this file is in its path by sitting here. Nothing in
the pipeline reads it by name yet. The Greentide has no locked sheet or tree; its only pipeline material is the
cleanse proposal of 2026-11-17, which this design supersedes and which was never applied.

**Tags:** `NEEDS HIM` is a question only the owner can settle, with the real answers and the default used here.
`UNSETTLED` is a fact the sources do not fix. `UNMEASURED` is an engine fact nobody has checked. "Built" means the
census of 2026-11-17 (`cleanse/census.json`) found it in source; it does not mean it has passed anything.

---

## What this place is

> *"A green ribbon of total war, steaming, growing while you watch."* (`design/concepts/Greentide/rewrite_choices.md` (old Greentide sheet; deleted 2026-11-28) §9)

A gallery jungle hugging every mile of the rivers that fall off the storm peaks, a ribbon a few tiles wide through
country that gets full desert sun. The rivers steam all the time and the steam cannot rise, so a hot fog rolls low
over black mud. Under it everything grows at a speed you can watch, everything eats everything in the open, and
*"the crashing of trees — cracked, gnawed, or simply shouldered over — is the background percussion of the place."*

> *"This is NOT an oasis, it's an open free-for-all."* (owner, 2026-09-06)

> *"The jungle should be filled with really intimidating dangers in terms of plants, beasts, diseases, and insects.
> That should in turn be countered with tremendous food abundance, unique medicines, a seemingly endless possibility
> for Star Wars cuisine ingredients..."* (owner, 2026-09-22)

His line for the experience, picked by card on 2026-10-20: *"Abundance with teeth: everything grows, and everything
sinks. Fight the jungle every day or lose your base to it."*

**Seen from the ship, the base is the ship.** The crew does not found a jungle home; it parks a stolen hull in the
most productive ground on the planet to fill the larder, and the jungle starts taking the landing site back the same
day. The older sheet already said where Jawa stand in this place: *"trade, not settlement... crawlers park at the
band's edge."* They have sold both survival kits at that edge all their lives. They have never been inside. An
earlier design pass put the whole biome in one sentence that needs no change: *"The Greentide is a destination,
not a home."*

The crew are small, hooded, skittish and built for dry heat (`reconciled_lore/05_the_clan.md`). Here the air is
as hot as home and wet enough to drink. *"You don't sweat, the air sweats you."*

## The clock on any stop

The Empire's search restarts at every landing (`src/RimUtinni/EmpirePursuit/`, cadence ruled by the owner
2026-08-28; ladder in `design/Jawa/proposals/empire_escalation_ladder_design_2026-10-02.md`, its numbers marked
provisional): a probe droid five to eight days after landing, then scouts with a spotter, a strike team, an ion
cordon on the ship, a breaching assault, and an orbital bombardment that cannot be fought. Each step comes only if
the one before succeeded; a loud crew halves every wait and a hidden one doubles it.

**How long a stop here can last: about two months at the very outside.** His ruling of 2026-11-18 on the
numbers the first pass assumed: *"The numbers you're generating are likely the outer edge allowable for each biome,
and that's just fine. Go with that."* On open ground, for a crew the search reads as ordinary, the ladder's
arithmetic gives a probe on day 5 to 8, a first real fight around day 12 to 20 and the bombardment around day 20 to
32 if the Empire wins every step. The Greentide's canopy and steam are **partial cover from orbit**, one step each,
and they add up (his card of 2026-11-19: *"canopy, steam, fog and rock walls one step each, added"*). One step is one
band on the pursuit's built visibility scale, about four tenths longer per wait; two steps about double every wait:
a probe on day 10 to 16, a first fight around day 24 to 40, the bombardment around day 40 to 64. A clearing lifts the
steam for a few hours and takes its step while it lasts. A loud crew gives the steps back. (The pursuit's numbers are marked provisional in its own source; the shape is
what this design leans on.)

Few crews will see that edge. The Greentide is kind to a short clock: its own pressure is measured in hours and
days, so almost everything it does can be seen inside a stop, and the green, the fever or the hull usually ends the
stay first. A season is fifteen days.

---

## The first minutes

From the air the Greentide is *"visible from the dunes as a line of steam"*. The owner's test for the density is the
first thing the player should feel: *"You look at the map when you land and decide to go around."* There is
*"virtually no squares uncovered by lush foliage. Choked with foliage. Immediately intimidating to hack through."*

The ship comes down through the steam and flattens a hull-shaped hole in the green. The crowns stand clear above a
fog that hides the floor: nobody can see which mud is the hungry kind. The noise does not stop for the ship. This is
the loudest biome on the planet, *"scream, chew, drip, creak, crash"*, and the birds that scatter from the hull are
calling again before the ramp is down.

The hatch opens onto a wall of leaf taller than the crew. Every plant of the understory is tall and broad enough
that *"a colonist cannot see over or past"* it, and the crew is shorter than a colonist.

Before the first day is out the player should have seen three things without going looking: a tree come down
somewhere in the middle distance; the first crate left on the mud gone under it; and green at the cut edge of the
landing hole that was not there at noon.

## The first day

- **Everything sinks.** Anything loose left on churnmud, stockpiles included, is swallowed. A marker stays; the
  thing can be dug out as it was. For a crew whose whole life is piles of salvage set down wherever there is room,
  this is the first lesson and the funniest: the cargo has to go on root, on paving, or back aboard.
- **People sink too.** Mud mires the careless by stages, and a mired crew member is pulled free by another onto firm
  ground. (The owner's rule of 2026-11-10: a rescue is complete *"on nearby firm ground"*, with *"a usable escape for
  victim and helper"*.)
- **The roots are the roads.** The giants' roots stand clear of the mud, firm and fast, and every sensible errand
  follows them. So does everything else that prefers dry footing.
- **The larder.** Fruit under leaf mounds, gourds, sugar-drip, tubers, the river's strange catch, meat everywhere,
  greenwood lying where it fell. Nothing on the planet feeds a crew faster.
- **The fruit yearns to be eaten.** It is huge, sweet and everywhere, and loaded so the eater digests fast: hunger
  comes back early, filth follows, and for a while the eater waddles.
- **The percussion gets close.** Trees fall by three hands: cracked by their own growth, gnawed through by the big
  insects at their bases, or shouldered over by the herd. A fall gives a warning and then damages whatever is under
  it, the crew's own things included.
- **The water.** Something long and flat is in the deep reach and cannot be seen until it lunges (the dhollock; the
  game calls it the dhollollo). Just before it does, the jungle's noise ducks out. *"Players learn to fear a quiet
  jungle."* Three animals divide the river between them, the deep reach, the open reach and the bank, and *"no
  river crossing in the Greentide is free."*

## The first week

- **The green comes for the doors.** *"Plants will grow into and block your doors."* Cleared, unpaved ground the
  crew uses (the ramp's apron, the path to the river, the path to the fruit) is contested again within days.
  Three things hold it and one thing ends it: clearing by hand; a **dry-air blower** at a doorway, a downward
  curtain of dry air that the growth will not cross and that cools the room behind it, for as long as it has fuel
  and power; **grazers** that actually eat the growth line; and paving, which is permanent for the cells it covers.
  *"Darkness brings roots. Light brings leaves and branches. The only thing that repels them is dry heat."* (His
  image of the place. The built growth needs light; there is no separate night-time root engine, and none is
  promised.) The blower needs its fuel, its power and its switch, and says which one failed.
- **Neglect has stages.** The owner's answer of 2026-11-10: *"Recovery first, abandonment after prolonged neglect:
  warnings allow intervention, late response costs clearing and hauling, and continued neglect can force evacuation
  with supplies left behind."* On a ship that is the campaign's own loop arriving early: decide what to leave
  behind, and launch.
- **The fever.** The jungle's one sickness of its own is the Frenzy: the sick work faster and faster, then collapse
  for days. His words (2026-09-22): *"It will kill you if not treated, but you can treat it in the coma stage after
  benefiting from the rapid work."* On a crew of five to seven with the Empire a week out, one coma is a real hole in
  the roster. Nothing milder lives here: he took flu and malaria out, and what is left (plague, gut worms, organ
  decay, the Frenzy) gives a new crew no warning shots.
- **The clearing.** Rarely the lid breaks: the steam lifts at once and the jungle *"stands naked"* under the full
  sun for a few hours. *"Clarity as the disaster."* The grazers bolt for shade. For once the crew can see the whole
  map, and so can everything else.
- **The lace.** Ordinary research here yields the stellock lace, a cartridge that stops all of a patient's bleeding
  for a while, stumps included. It is learned here and works anywhere.
- **One giant.** A fellable greatbole stands in a clearing of its own making. Bringing it down is a project of days
  and *"the largest event on the map"*, and it is the only tree that pays true hardwood.

## The ship while it sits here

Three things every biome design now states, by his rulings of 2026-11-18.

**Cover from orbit: partial.** Canopy and standing steam slow the search by one step each, two together
(above). At ground level the understory does more than that, because the probe and the spotter have to see the ship. Neither makes the
Greentide a hideout: the probe still comes. This is a campaign-layer line, one entry for this biome in a list the
pursuit already reads. A clearing, which lifts the steam and leaves the canopy, takes the steam's step while it
lasts (his card of 2026-11-19: cover is what is on the tile at that moment).

**Wear on the hull: the jungle eats metal too.** His ruling: *"Yes in 0.1.0. It's easy, and most of the biome
already talk about this."* The Greentide's own wear is in the review of 2026-10-02
(`design/concepts/Greentide/rewrite_choices.md` (old Greentide bedazzle review; deleted 2026-11-28)), the hull rasp: *"a colonial organism rasps exposed wet metal, the
landed ship as one more feeding surface; scrape it off by hand in the heat; take off and the damage flies home, the
rasp blanches and dies away from the jungle."* He did not choose it that day (he chose the lace). His card of
2026-11-18 asked about it by name and he answered yes.

- *What the player sees.* A visible colony spreading on outside metal within days of landing (its look is art still to be made): on hull plate, and
  *"on every metal building alike, so no ship special case"*. Where it sits, the metal loses condition. Its marks
  stay after it is gone.
- *What answers it.* Scraping it off by hand, which is hot work in this air. A dry-air blower set at the hull: the
  review calls the blower *"its natural counter"*, and the blower burns fuel. And, for a crew that owns one, the
  ship's light screen: his shield ruling of 2026-09-02 is that it handles *"wind, ash, vapor, bio contamination,
  spores, smoke, sand, and rain damage completely as well as repels small animals"*. The shield holds one setting
  at a time, so the screen that keeps the rasp off is not the heavy field that would take a falling tree.
- *It ends when the ship leaves.* The rasp dies away from the jungle. The scars fly home and are repaired like any
  damage.
- *The other wears are already here.* A tree that falls on the hull damages it like anything under a fall. The
  green that closes the doors blocks them and does not eat them.
- *The approach.* The ship comes down through the steam; no source says the steam shakes or scalds a hull on the
  way in, and this design does not add it. Steam devils, which scald whatever they cross, are 0.2.0.
- *It never traps.* His ruling of 2026-09-02: the hull *"is thick and can take a lot of damage in most situations,
  so no environment is immediately lethal"*, and the ship *"will advise course of action, but no more than that"*.
- The organism's name is `UNSETTLED`: the review's working name carries the note "Rename needed".

**Fuel: made here by those who live here, bought at the band's edge, and spent here faster than anywhere.** His
ruling of 2026-11-18: *"Every biome has a fuel source, but for most its the hideously slow route of rendering biomass
into chemfuel... A few biomes have richer sources. You can also buy it (the intended motivation to have to trade
constantly, very Jawa)."* Two of his older rulings speak about this biome's fuel by name, and the first read had not
found them (`_freeze_rulings_2026-09-07.md`):

> *"The fact that people have found SO MANY ways to get fuel is still evidence of its scarcity."* Sap-chemfuel is
> *"not player-tappable — a settlement-level investment."* (R5)

> *"Green wood does not burn; seasoned wood does. The Greentide's export is dried greenwood, and the drying is long,
> space-hungry and settlement-scale"*, real, *"but never a supply a passing player taps."* (R24)

A ship on the run is the passing player. So:

- *The emergency route* is the slow one, like everywhere: biomass rendered to chemfuel in the ship's own refinery.
  Greenwood, *"abundant beyond counting"*, is the feedstock. It is cut green and it stays green; it is not firewood.
- *The richer source is real and it is not the crew's.* The sheet's *"sap and resin... rendered chemfuel — the
  dayside's fuel economy"* is a settlement's industry: the Wildsteam, whose capital is on this river, make it. The
  crew taps resin for sealing and lacquer (built) and does not render it to fuel.
- *Buying it* is therefore the Greentide's real fuel answer, and it is the one he called very Jawa. The crew's own
  kind are already here: *"crawlers park at the band's edge"*, and *"the desert buys [greenwood] by the
  crawler-load"*. A crew that fills the hold with green wood has what every crawler came for, and the crawlers and
  the Wildsteam's seats have the drums. Campaign layer, 0.2.0.
- *Spending it.* The blower drains chemfuel all the time it runs (built). Holding the doors and the hull dry is
  paid for in the same drums the ship flies on. That is the Greentide's fuel joke: it sells fuel and eats it.
- Not one of the richer sources (his fuel answer of 2026-11-19): the slow route and buying. Not written as
  replete, and no longer written as a recipe the crew runs. Whether his ruling of 2026-11-18 was
  meant to open sap-chemfuel to a ship's crew was the first question under NEEDS HIM, answered by his ruling R5 (`Answered on 2026-11-19` 1): the crew buys it.

## "OMG did you see that?"

Each can happen inside the visit. Each says what is on screen.

1. **The cargo sinks.** *On screen:* a stack of salvage settles into black mud and is gone, a small marker in its
   place, and a hooded figure starts digging. *Why it is funny:* they put the next stack down beside it.
2. **The bank stands up.** *On screen:* a stretch of riverbank that looked like every other stretch rises under a
   walker and bites. *"The ground itself stands up."* As he ruled it by card on 2026-10-03: it bites the moment
   weight lands, with almost no warning; it bites anything heavy enough, crew, trooper or beast; and the first time
   one is ever revealed the game stops and says *"The bank moved."* After that it is an ordinary animal that bleeds,
   eats what it bit and lies back down. Something light running ahead only reveals it. (The line between light and
   heavy is a setting. `UNMEASURED`: which side of it a Jawa stands on. Either answer is funny.)
3. **The quiet.** *On screen:* a flock of screaming magenta fliers goes silent mid-wheel; a second later the river
   opens. *Why it is alarming:* the player was warned and had one second.
4. **The herd comes through.** *On screen:* huge copper-teal browsers shouldering trees over to eat the crowns,
   *"crash after crash"*, a line of new sun-gaps walking toward the ship. *Why it lands:* nothing is attacking. It
   is weather with legs.
5. **The wrong fruit.** *On screen:* a crew member reaches into a sugar-drip plant, knocks a gall, and comes out
   under a cloud of wasps. His words (2026-09-22): *"easy to kill and sting you for a very small irritating
   HEDIFF, but multiple stings add up quickly and overwhelm."* The first sting is nothing. *Why it lands:* "You kill
   the first six without thinking, and then you look at the screen." The answer is to leave, and there is always
   time to.
6. **The waddle.** *On screen:* the crew gorges on free fruit, then moves at a waddle, hungry again, trailing filth.
7. **The doors.** *On screen:* the apron cleared on day one, grown shut on day four, and a blower's shimmer holding
   one doorway open in a wall of green.
8. **The frenzy.** *On screen:* one Jawa doing three Jawas' work, eyes bright, for a day; then flat on the deck for
   several.
9. **The shoal.** *On screen:* the water boils with small fast toothy things. The owner's words: *"crazy fast and
   nearly unkillable except with explosives."* Rifles do nothing to it. A reach with a shoal in it is ground the
   crew routes around, until somebody decides it is worth a grenade.
10. **Scraping the ship.** *On screen:* hooded figures on the hull in the steam, scraping the colony off the
   plate with whatever was in the hold, and the patch they cleared yesterday already furred over behind them.
   *Why it is funny:* the jungle has decided the ship is food, and it is not wrong about anything else here.
11. **Wood for fuel** (0.2.0, campaign layer). *On screen:* a crawler at the band's edge, a heap of wet green wood
   that will not burn for a season yet, and two groups of Jawa haggling over drums. *Why it lands:* the crew is finally on the selling side of the jungle.

## When the Empire arrives

There is no truce here and the Empire does not get one.

- **Nobody can see.** The low steam costs accuracy and speed for everyone, and the understory blocks sight, shooting
  and witnessing. The Empire's probe and spotter each have to *see* the ship or the crew to succeed; at ground level
  the Greentide gives them very little to see. Fights happen close. (As built: what hides a thing is thicket between
  the watcher and it, never the cell it stands in; a shot is blocked as a look is; and what nobody could see,
  nobody witnessed.)
- **The mud does not care whose boots.** Troopers mire where the crew has learned the roots. What a downed trooper
  drops, the mud takes, and the crew can dig it out after: the one battlefield where the salvage buries itself for
  later. (The kit set the sinking time for exactly this: *"battlefield drops vanish but hauling is safe."*)
- **The water takes them.** The lunger, the bank and the shoal are hostile to whatever comes close.
- **The trees take them.** A fall damages everything under it. A firefight among gnawed trunks is fought under them.
- **Fire is not the tool, for either side.** His ruling: *"Fire will harm and burn things, but no they do not catch
  fire themselves, just take damage."* A flame weapon here leaves a scorched hole, not a burning jungle.
- **The clearing takes the cover away.** If the steam lifts during a fight, both sides can suddenly shoot.
- *0.2.0:* a provoked herd shoulders walls the way it shoulders trees, and a siege camp is a wall; steam devils
  wander through both lines; giant ants raid whoever is there; and plants that grab, spit and burst stand in the
  way of anything that pushes through them, with one that is not a plant at all waiting among them.

## Who else attacks; who hates the Empire

- **Everything.** The biome's law is that nothing here keeps a peace. Predators hunt whatever is near; disturbed
  insects sting whoever disturbed them.
- **Giant ants (0.2.0),** the jungle's own raiders, ours and franchise-free since the owner's card of 2026-10-22: a
  hidden hostile faction that assaults directly.
- **Nobody here is on the crew's side by design.** The Wildsteam hold two seats on this river in the campaign's world,
  their capital among them (his freeze ruling R10; *"safe harbor for the player"*, the sheet says), placed by the
  campaign layer and not by this biome. Whether they fight the Empire is `UNSETTLED`. Their faith forbids *"cutting
  a living tree"*, and they are *"the only faction that plants"*: fallen greenwood is theirs to buy, and a crew
  seen felling a living giant is something no source has ruled on. The droid enclaves at the river's salt graves
  *"wanting only solitude"*.
- **Not here:** the sytheclaw. His sheet of 2026-10-08: *"This should not be in this biome."*

## What forces the crew out; what lets them stay

**Out, before the Empire:**
- The hull furring over with rasp faster than a small crew can scrape it, and the fuel the blowers burn.
- The green closing the landing site faster than a small crew can clear it, with stock already in the mud.
- Crew down with the Frenzy.
- A tree, or a herd, through the camp.

**Stay, longer than the Empire would like:**
- Blowers on the doorways, a penned herd eating the growth line, a paved apron.
- Sight-blocking jungle between the ship and anything looking for it at ground level.
- Mud and water the crew knows and the Empire does not.
- Canopy and steam over the ship, which slow the search from orbit by one step each, added (his cards of
  2026-11-18 and 2026-11-19; unbuilt).
- A hull kept scraped, blown dry or screened.

The danger does not grow as the crew learns. The owner's card of 2026-09-25: *"danger stays FLAT as players master
the jungle; the player improves, the jungle does not scale."* A second Greentide stop is easier only because the
player is better.

## What the crew takes away

- **Food,** more than any other stop: fruit, gourds, sugar, tubers, the catch, meat.
- **Greenwood,** weak, smoky and *"abundant beyond counting"*, on a world with almost no trees. *"The desert buys it
  by the crawler-load."* It leaves green: *"green wood does not burn; seasoned wood does"*, and the drying is somebody
  else's season of work.
- **True hardwood,** only from a felled greatbole. *"The price gap between the two woods tells the biome's story."*
- **Resin,** for sealing and lacquer.
- **A hold full of greenwood,** which is what the crawlers at the band's edge sell fuel for.
- **The stellock lace,** as knowledge: learned here, crafted anywhere.
- **Tame grazers,** if the crew wants a living hedge-trimmer aboard.
- *0.2.0:* **a marked survivor.** A crew member who has been through the Frenzy and lived carries it for life and is
  immune, so the next jungle stop is led by someone who cannot catch it (owner's card, 2026-09-25: *"survivors
  become specialists"*).
- *0.2.0:* **the stench in a bag.** The grenade he asked for first, *"special smoke that makes beasts flee from the
  stench"*, made from the jungle's own spore plant and good anywhere. The item that asked for it put the whole ship
  lens in one line: "A colonist packs jungle in their bag before leaving for somewhere that has none."

## The promises of 0.1.0, and the scene that would show each one broken

| the player sees | the scene | what rules out a fake |
|---|---|---|
| Used, unpaved ground beside the ship is taken back by growth within days, and clearing, a working blower, real grazing and paving each hold it. | A landed ship with a cleared apron and three used paths: one left alone, one behind a blower, one grazed; one paved. Run the days. | The blower with its fuel out: its tell stops and growth returns. A penned herd that is not eating protects nothing. |
| Loose things on churnmud sink and come back whole when dug out. | Stock on mud, on root and on paving; wait; dig. Save and reload while buried. | The dug-out thing has the quality, wear and rot it went down with. |
| A mired crew member is slowed by stages and is freed onto firm ground by another. | One pawn mired, one helper with a firm route. | A helper with no firm ground to stand on fails readably and does not loop. |
| Trees come down by crack, by gnawing and by the herd, with a warning, and hurt what is under them. | One of each feller; a pawn and a crate in the swath. | A tree nobody touched, in the same wind, stands. |
| The low steam hides the floor, costs accuracy and speed, and lifts for a few hours in a clearing. | Shoot and walk under the steam and during a clearing. Watch the grazers. | The same shots on a map with the steam switched off. |
| The understory blocks sight. | A watcher and a walker with mature leaf mounds between them. | The same line with the plants cut. |
| The river predator is unseen until it lunges, and the noise ducks first. | Prey at the bank of a deep reach, with a calling flock overhead. | Shallow water with the same prey: no lunge, no hush. |
| Outside metal left in the jungle, the hull included, grows a visible rasp that wears it; scraping, a working blower and the ship's light screen each keep it off; it dies when the ship leaves, and a worn ship can always launch. | A landed ship and a steel wall, each with one face left alone, one scraped, one behind a blower. Run the days, then launch. | The same steel on another biome's map grows nothing. The blower with its fuel out: the rasp returns. |
| Under canopy and steam the Empire's search comes two steps slower than it does for the same crew on open ground. | The same crew, as loud, landed here and on an uncovered tile; read the search's next contact on both. | A crew made loud here loses the step. |

**Promises that moved to 0.2.0 with their features** (his first-version answer of 2026-11-19):

| the player sees | the scene | what rules out a fake |
|---|---|---|
| The bank ambusher bites what is heavy enough at once, is only revealed by what is light, and stops the game the first time one is ever revealed. | A person and a small animal walk the same bank cell. | A bank with no water near it holds none. A second reveal does not pause. |
| The shoal shrugs off everything but a blast. | A shoal in a reach; shoot it, then blast it. | The same shots on any other animal of its size kill it. |
| A disturbed gall releases wasps on the one who disturbed it. | Harvest a host plant that carries a gall, and one that does not. | A gall spawned by hand proves nothing: the gall has to be on its host by the map's own making. |
| The Frenzy speeds its victim, then drops them for days; untreated it kills, and treated in the coma the patient lives. | An ambient case run to its end, tended and untended. | Flu and malaria do not appear here. |
| The stellock lace stops all bleeding for a while and nothing else. | A bleeding patient with and without the lace, here and on another map. | The wounds are still there afterwards. |
| Eating the yearning fruit feeds, then costs: early hunger, filth, a slow walk. | Two pawns, one fed fruit, one fed an ordinary meal. | |

Neither new row pins a rate: how fast the rasp wears and how long a step is are tuning, and stay out of any bar.

Settings: one switch per major feature, defaults as shipped, everything off leaves an ordinary hot swamp (standing
rule, every mod).

## Shared machinery

**Featured here** (the Greentide is where each is vital and should be proven):
- **Growth as pressure, and what holds it back** (`ExplosiveGrowth`'s wet-native growth and its suppression grid;
  the dry-air blower and grazing in `EnvironmentalHazards`). Growth runs on every wet map; only here is it the
  thing the player fights.
- **Mud that mires and mud that buries** (`RM_MapComponent_TerrainMire`, `RM_MapComponent_MudSwallow`). The Fever
  Wood wants a cousin of the first in its 0.2.0.
- **Trees that fall on things** (`RM_TreeFallUtility` and its three fellers).
- **Plants that block sight** (`RM_CompSightBlocker` in `CreatureBehaviors`).
- **Standing weather that hides the floor, and its clearing** (the Roil and Breaklight, in `EnvironmentalHazards`).

- **A living thing that wears metal** (the hull rasp). The hull-wear machinery is shared; this is its biological
  case, and the one where the answer is a blower, a scraper or the light screen.

**Merely active here:** the hush before a predator (the same `RM_MapComponent_SilenceCue` the Fever Wood features);
the lunge from water; bounded insect reactions; shade-seeking animals; real flight; the one sun from geometry, with
tree shade (the Greentide has no heat of its own any more; hot wet air is ordinary air temperature); bone from
butchery; wreck salvage; the Empire's search and the visibility dial; root causeways (shared with the Fever Wood's
painted routes).

**Three ship systems built once for every biome, and what the Greentide asks of each** (found while revising; the
shared-machinery file has the whole of it):
- *Hull wear.* The campaign already has the frame: `src/RimUtinni/ShipShields/`, whose exposure tracker wears a
  landed ship's structures in a hazard its shield does not cover, sends an advisory and never refuses a landing. It
  knows heat, cold and blown particles today. The Greentide needs it to know a biome's own wear (the rasp) and to
  count the light screen and a blower's dry air as cover against it.
- *Cover from orbit.* The pursuit has one list for full shadow (the Abyss only) and no notion of partial cover. The
  Greentide needs a second, weaker entry.
- *Fuel.* Traders who stock fuel and take greenwood for it. The slow biomass route is the base game's own. No crew
  recipe from resin is asked for (his ruling R5; `Answered on 2026-11-19` 1).

## Scope

Every feature is in one bucket. "Built" is the 2026-11-17 census, not a pass.

**The one signature (his first-version answer of 2026-11-19): the green takes back the ground.** Growth you can
watch contests the used, unpaved ground around the ship; clearing, the blower, grazing and paving are the answers,
and paving ends regrowth on the cells it covers. *Why a normal stop is sure to see it:* the ship's own landing site
is used ground, and growth takes it back within days. His sheet's line: *"A green ribbon of total war, steaming,
growing while you watch."* *Runner-up:* living greatbole settlement and extraction (the cleanse's runner-up), later.

**0.1.0, the stop**
- The land: low standing steam and its rare clearing; churnmud that mires and buries; static root causeways; a
  choked, sight-blocking understory under a readable canopy. (built)
- The green contesting used unpaved ground around the ship; clearing, the blower (which also cools), grazing and
  paving as the answers. (parts built; natural pressure on used ground at shipped settings is unproven)
- Tree falls by three fellers; the gnawing krannock; the thurrock herd as browsers and fellers; the fellable
  greatbole and its hardwood. (built)
- The dhollock's lunge and the hush; yammeth flocks that really fly; sulleth grazers that seek shade in a
  clearing. (built)
- The larder: brakkel, tumbel, sarquin, wollick, the catch, timber, resin; the yearning fruit as food. (built)
- Natives are not mired at home; nothing disappears without a sign.
- The hull rasp on outside metal, the ship included; scraping, the blower and the light screen as the answers.
  (unbuilt; campaign layer for the ship, on the shared hull-wear machinery; his ruling of 2026-11-18)
- Canopy and steam as partial cover from orbit: two steps, added; a clearing takes the steam's step while it
  lasts. (unbuilt; campaign layer, one entry in the pursuit; his cards of 2026-11-18 and 2026-11-19)
- Fuel by the slow route from greenwood; resin and green wood as goods. (the base game's refining; the harvests are
  built)

**0.2.0, the stop with company**
*Moved here from 0.1.0 by his first-version answer of 2026-11-19 (one signature a stop is sure to
see); each line goes back by one move:*
- The vurrak's bank; the illisk shoal, which nothing but a blast kills. (built; the vurrak and the shoal's hide
  moved in, see `rewrite_choices.md`)
- Galls on their host plants and the wasps in them. (the wasps are built; natural gall placement is not)
- The yearning fruit's tax. (built; moved in)
- The Frenzy as the jungle's own ambient sickness. The stellock lace by ordinary research. (built)
*Already here before that answer:*
- Plants that act: the maddrick's closing ring, the gorbeleth's spitting throat, the phorrik's bursting bladders,
  the zhorrel's hanging strangler. (unbuilt)
- The rooted ambusher: an animal that is a plant. His words (2026-09-22): it *waits, rooted and still*, *"one of
  its leaves occasionally twitches if you watch carefully"*, it goes for *anything that comes close*, and it wakes
  *"if others of its own kind activate nearby: swarm"*. "Something you walked past twice turns out to have been
  waiting for you." (the shared kit exists; no creature is wired here, and its home biome was never ruled)
- The thurrock shouldering walls when provoked; steam devils; the zrrik, which heals itself by stabbing. (built;
  the zrrik has no place on the Greentide's animal list yet)
- Giant ant raids. (built)
- The fever mark and immunity for survivors; taking the Frenzy on purpose as a dose, to work at fever speed before
  a deadline and pay for it afterwards. (built)
- Finding the lace by studying a self-sealing branch from a felled tree. (built)
- The yearning fruit's seed passing through and sprouting where it lands. (built)
- The stench grenade, the one tool that turns the jungle's animals. (built)
- The ship's acoustic sounder readings here. (built)
- Fuel bought from crawlers at the band's edge and at the Wildsteam's seats, and paid for in green wood. (unbuilt)

**Later (a crew that stays, or a colony)**
- The living greatbole tower: rooms mined into heartwood that heals shut, the sealant, the shaking and the
  catastrophe, fruitfall, fruit steaks and rind, grubs, seeds, the song, the cool sanctuary, pilgrims, servants.
- Roads that move between visits; the river growing saltier along its course and ending in a grave; the habitable
  band; drip under the canopy.
- The bottled growth extract. The cuisine system. The further reward ideas of 2026-09-22 that were never ruled
  (medicines by the hour, live bloodstock, a desert cultivar, the field station, concealment, grown building, sole
  supplier).
- Ant carapace as a building stock; seeding and toxin weapons; branch travel for the canopy swinger.
- The Ceded Room rite. He wrote it with the ship in it (typed, 2026-10-02): *"Build it outside the ship and let it
  be taken. Works better the better the room."* Then, on 2026-10-23, every such rite went to a second version:
  *"All 'rituals' to interact with the Nine that are based on unique Baroque Biome content are hereby documented
  and deferred to v2."* Not revived here.
- Wildsteam domes, droid enclaves at the river graves, wild greatboles as dungeons: campaign layer.

**Dropped (already cut or declined; listed so nobody revives them by accident)**
- Wet-bulb heat as its own kind, and its gear tree (the one-sun ruling of 2026-10-19; hot air is ordinary air).
- Danger that scales with the player (declined 2026-09-25).
- Canon trees and the vanilla animals (*"we're making our own"*, 2026-09-22); the placeholder squirrel and alligator.
- The dianoga here (*"It belongs only in tank prisons and the Fever Wood"*, 2026-09-23).
- Regrowing a lost limb in a living chamber. He moved it to the Contagion on 2026-09-22 and named the grenades as
  the jungle's reward instead: *"The Greentide keeps no limb-regrowth content."*
- The sytheclaw on this roster (his sheet, 2026-10-08).
- A Frenzy that can only be caught at the plant, with nothing to carry (declined 2026-09-22: the dose is an item).
- Plant names in a Jawa register (ruled 2026-09-22: the names stay alien and organic, nobody's language).
- An insect nest to find and rob (not chosen 2026-09-25).
- The moulting giant, working between the crashes, the Uprooting rite (not chosen 2026-10-02). The hull rasp was
  on this line and is back in 0.1.0 by his ruling of 2026-11-18.
- Churnmud seeded on other biomes (kept off and labelled unsupported, by the 2026-10-15 ruling).
- **Recommended for dropping, not yet his:** the unused sugar-famewort plant; the old natural-placement scoring.

## NEEDS HIM

None open. Every entry is answered (next section).

Three questions the cleanse put to him on 2026-11-17 are answered here by scope instead of asked again, and each is
a line under "Scope moves" in `rewrite_choices.md`: plants that act are 0.2.0, not absent; cuisine in 0.1.0 is
ordinary cooking of extraordinary ingredients, with the combining system later; and paving ends regrowth on the
cells it covers, so care moves to the unpaved ground a visiting crew actually uses.

## Answered on 2026-11-19

These entries were under `NEEDS HIM`, and each keeps its number. Item
`RIMMANDRAKE_APPLY_83_BIOME_ANSWERS_FOUR_CHANGE_A_DEFAULT` (his word: "83 biomes yes") applied them after a
second reader checked each answer against its source. **His ruling** means his dated words answer it. **Delegated
call** means the Conductor took the obvious answer (`RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS`); he
can undo any one by name.

1. **[fuel] May a ship's crew make chemfuel from resin, or only buy it?** *His ruling:* his ruling R5 (2026-09-07):
   sap-chemfuel is *"not player-tappable — a settlement-level investment"*. The Wildsteam make it, the crew buys it,
   and no crew recipe is built.
2. **[fuel] Does green wood sell as it is?** Yes: the crawlers buy it green and dry it themselves (the design's
   default). *Delegated call.*
3. **[hull] Did "Yes in 0.1.0" choose the rasp itself?** Yes: the card of 2026-11-18 named the rasp, so the rasp is
   the Greentide's wear (the design's default). *Delegated call.*
5. **[scope] The shoal's blast-only hide in 0.1.0?** *His ruling:* his typed words define the creature by its
   blast-only hide, it is built, and the move card of 2026-11-18 (*"Move it, list every move"*). 0.1.0; the
   first-version size question can still move it.
6. **[scope] The Ceded Room.** *His ruling:* his deferral of 2026-10-23: *"All 'rituals' to interact with the Nine
   that are based on unique Baroque Biome content are hereby documented and deferred to v2."* It stays later.
7. **[other] Is the rooted ambusher the Greentide's?** Here, at 0.2.0. Its sitting confirms it (the design's default).
   *Delegated call.*
8. **[other] Does felling a living giant cost standing with the Wildsteam?** No: felling an ordinary greatbole costs
   nothing (the design's default). *Delegated call.*
9. **[other] Does a crew react to one of its own being given the Frenzy on purpose?** No reaction (0.2.0; the design's
   default). *Delegated call.*

**Answered by his five cards of 2026-11-19** (item
`RIMMANDRAKE_ENACT_FIVE_BIOME_ANSWERS_INTO_26_DESIGNS`; each card and his pick, word for word:
`design/RimMandrake/biome_rulings.md` §Five biome answers). Each keeps its number.

4. **[cover] Is one step of cover one visibility band, and does a clearing cost the step?** *His card of 2026-11-19
   (cover):* one step is one band (each wait about 1.4 times longer); canopy and steam are one step each and add up
   to two; cover is what is on the tile at that moment, so a clearing, which lifts the steam and leaves the canopy,
   takes the steam's step for as long as it lasts. **This changes the design's default.** Was: one step for both
   together, and a clearing costs nothing.
