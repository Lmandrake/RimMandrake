<!-- status: live -->
# SCENARIO_SPEC.md — how the campaign starts

> 🔴 **The world-creation click is BEHIND US — owner ruling 2026-09-18 (worldmap
> docs pass): `CANONICAL_ASHKARR_START_2026-09-12.rws` exists, start tile 17007.**
> Every "before the owner makes the world" sequencing line below is a record of
> that already-executed run, not a live pre-condition. Whether the shipped save
> matches this spec exactly (founders, ship, stock, leader titles) is verified
> against the save itself under `WORLDGEN_CLICK_RECONCILE_1`, not assumed either way.

DECIDE owns this file. Chain step 12. It had no document at all until now.

**Owner's ruling, 2026-08-14:** *"The pawns emerge upon the broken gravship after
having brought it to life. We may create a custom map with other broken ships in
v2, but for v1 it's just a ship on a map ready to go. Fixed pawns. Fixed ship.
Fixed map."*

## R25 · The scenario is a SAVED GAME — and, since 2026-08-19, a `ScenarioDef` TOO

⚠️ **AMENDED 2026-08-19. The heading used to read *"not a `ScenarioDef`"* and that half is
now wrong.** Everything below about PAWNS is unchanged and still correct — a `ScenarioDef`
cannot force named pawns with authored skills, and the save is what carries the six
founders. What changed is the OTHER half: R-S2 in `SCENARIO_SETTINGS_SPEC.md` was reversed
when the owner banned savegame writing (2026-08-18). **Only the engine may write our save
now, and starting a game FROM a scenario is the only way ongoing `ScenPart`s get embedded
in it.** ⇒ **we author a `ScenarioDef` as well, the owner starts his campaign from it, and
the engine writes both the parts and the pawns into one save.** The part list is
`queue/DECIDE.md` item `the-scenariodef-part-list-and-what-a-jawa-may-never-do-8d4c07`,
and it must exist BEFORE he starts.

`ScenPart_ConfigPage_ConfigureStartingPawns` sets a pawn **count**. It cannot
force named pawns with authored skills, traits and backstories — no `ScenarioDef`
part can. Forcing exact pawns needs either C# or a save.

The owner has already ruled the world is hand-made and shipped as a resource we
enable. ⇒ **The same save carries the map, the ship and the six founders.** One
artifact, no new code, and "fixed" means fixed.

**Who does what:**

| step | who |
|---|---|
| make the world, pick the tile, save it | **owner** |
| place the exported gravship on the landing map | BUILD, via the bridge |
| author the six founders | BUILD, via Character Editor |
| set starting gear and stock | BUILD |
| save, and that save IS v1's campaign start | **owner** |

🔴 **Every `FactionDef` and ideo block must be deployed BEFORE the owner makes
the world.** Both are read once at world creation.

## 🔴 The save goes IN THE REPO, or it does not exist

**Owner's ruling, 2026-08-15:** *"There is no map protection! There's no
protection of any asset not in the repo! Stop treating things as precious."*

⇒ **The campaign-start save is the one artifact v1 actually ships, so it is
committed.** Anything left only in
`C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Saves`
is disposable by definition and will be treated that way.

Measured 2026-08-15: saves run **~30 MB**. That clears the repo's ~50 MB per-file
rule and GitHub's 100 MB hard reject, so this is viable — but git stores each
binary revision whole. **Commit the finished start, not every iteration.** This
history was already re-initialised once to shed a 278 MB `.git`.

⛔ **Do not build a backup or preservation mechanism for anything outside the
repo, and do not infer that play has begun.** The owner will say when it has.

## The opening

The clan has just brought a dead gravship back to life. The campaign begins the
moment it sets down and the hatch opens — the ship is already the home base, and
it is already theirs. **What they have not got is the hardware to fly it again:**
thruster, fuel tank and pilot console are the v1 flight capability made into a
v2 goal, exactly as the flight ruling has it. The ship is a house that used to be
a vehicle, and getting it airborne again is the campaign.

## ✅ THE OPENING NARRATION — WRITTEN, DEPLOYED, AND RECORDED HERE

🔑 **This section exists because the doc that ASKED for the narration had no copy of it.**
Written and deployed 2026-08-22 (`d7fee660`), it lived only in
`src/Jawa/Jawa_Patches/Defs/ScenarioDefs/Scenario_Utinni.xml`. A design doc that specifies
player-facing text and does not carry it sends every later reader to the mod XML to find out
what the campaign sounds like — and nobody reads backwards.

⭐ **It satisfies §NAMES:** *"The Sundered" should appear in player-facing text at least
once.* It does, in the penultimate paragraph, where it lands as a threat rather than a gloss.

> Nothing is ever truly lost. Only owed, only mislaid, only waiting for a better master.

> The Hutts keep a mountain of the galaxy's discards out here, and this was the oldest thing in it: a hull with no maker's name, too dead to be worth cutting up, squatting in the sand since before the Cartel had a name for the sand. The strange little creatures went in through a seam no Gamorrean could ever fit through. They took nothing. They measured.

> Then they put a mind in it.

> The core was ancient and it was empty, and the pattern they pressed into it was Jawa - so that it would listen to Jawa, so that it would want what Jawa want. It woke naming itself nothing: not a god, not the ship, only the old mind of the hull turned to Jawa purpose. The nine are audible through it; it claims to be none of them. It answers to Kolyska. It has not once answered to the name they painted on its flank.

> It is also, at this moment, running its pre-flight sequence out loud, in a language this world has not heard since ages past. Engines thought long dead are turning. Every floodlight in the yard has swung toward the noise.

> The Gamorreans can already be heard running.

> Ash'karr - the Sundered - is a bad world to be caught on and a worse one to be sold on. The hatch is open. The hull is the clan's, because the clan woke it, and a thing that could still be made to work was never scrap; it was a sleeping hand, owed its waking.

> Now they have only to get it off the ground.

⚠️ **The XML is the source of truth for the exact string** — line breaks there are literal
`\n`, and the apostrophe in `Ash'karr` is the character §NAMES warns is most likely to be
silently stripped. Edit it there and mirror it here, never the reverse.

🔑 **One thing it deliberately does NOT do: give a number.** Earlier drafts carried "three
days" and "twenty thousand years", and neither is in any founding doc. An invented number in
the opening narration is exactly the kind of thing that gets quoted back as canon a month
later, so where the fiction needed a span it uses a comparison instead — *"squatting in the
sand since before the Cartel had a name for the sand."*

## ⛔ `ScenPart_DisableIncident` — CONSIDERED AND DECLINED ON THE FICTION, NOT FORGOTTEN

The part list once wanted a second `ScenPart` to stop the storyteller drawing the
free-colonist events — `WandererJoin`, `RefugeePodCrash`, `WildManWandersIn`. BUILD
recommended banning at least `WandererJoin`, on the anti-exponential pillar and on
*"every colonist is a Jawa"*.

🔴 **The owner overruled that, 2026-08-22, and the reason is better than the recommendation:**

> *"keep them in, it allows the Jawa to show that even in those situations, they will be
> compelled to enslave the individual. If it's a Jawa after all, then there can be the
> dynamic of whether anyone falls in love with them or not to consider tribal acceptance."*

⇒ **A stranger arriving is not a free colonist in this campaign. It is a SITUATION.** The
clan's own doctrine says what to do with an outsider, and doing it in front of the player is
characterisation the storyteller hands us for nothing. And when the stranger IS a Jawa, the
question stops being mechanical and becomes social — whether the colony takes them in turns
on whether anyone forms a bond, which is the tribe deciding its own membership.

⛔ **So the `ScenarioDef` is COMPLETE at one `ScenPart`, and that is the finished answer, not
a gap. Do not add `ScenPart_DisableIncident` later "to finish the def".**

## Fixtures

| | |
|---|---|
| **map** | the tile the owner picks, on the world he saves. Desert / ExtremeDesert / AridShrubland |
| **ship** | `design/Jawa/worldbuilding/ship_build/exported/Gravship_v1.xml` — 4,057 substructure cells, 1,053 things, already boardable |
| **pawns** | the six founders below. No random colonists, no random gear |
| ⚠️ floors | **terrain does NOT come with a mid-game spawn.** Replay the layout's `terrainDef` cells through `jawa/set_terrain_batch` after placing the ship, or the deck lands bare |

## The six founders

All six: xenotype **`MandrakeJawa`**, apparel locked to the Jawa robe and hood
(`apparelRequired`), gender male (the clan is all-male by lore). **Skill spreads,
traits, passions, ages, work disables and gear are decided here;** the backstory
prose and voice of each founder follow in §The founders' backstories and voices.

### Nekko Vok — "Captain of the Opened Hull" · age 47

The living clock on the succession arc: oldest founder, deliberately near the
aging threshold, so the clan's harsh covenant will eventually be tested on the
pawn the player likes most.

```
Social 9 (Major passion) · Intellectual 5 (Minor) · Crafting 1 · Shooting 1
traits         Iron-Willed · Fast Walker
workDisables   Mining
gear           Jawa robe + hood · ion sidearm · "The Founding Ion Blaster" (relic)
```
⚖️ **Disable Mining, not Violence.** The lore offers either. With so few pawns, a
leader who cannot pick up a rifle in an emergency is a colony-ending liability;
one who will not dig is merely characterful.

### Tobb Nkik — "Keeper of the Articles" · age 38

```
Intellectual 9 (Major) · Social 6 (Minor) · Medicine 1
traits         Ascetic · Slow Learner
workDisables   Violent
gear           Jawa robe + hood · no weapon
```
Kept pure to his written role. The food gap he would otherwise have had to fill
is Sekki's — see the sixth founder below.

### Griz Utinn — "The Hands" · age 34

```
Crafting 8 (Major) · Construction 6 (Major) · Mining 6 (Minor)
traits         Industrious · Greedy
workDisables   Social
gear           Jawa robe + hood · ion sidearm · toolbelt
```
The industrial spine and the protagonist of the droid-theft arc. `Greedy` ties
haggling-as-devotion to a real mood need and will cost the player a good bedroom.

### Yeku — "First-Hatched" · age 19

```
Shooting 8 (Major) · Animals 5 (Minor) · Melee 1
traits         Trigger-Happy · Volatile
workDisables   Intellectual
gear           Jawa robe + hood · the crew's one real rifle · pack animal
```
Just-turned-adult, so the fast-growth engine is visible on screen from minute
one. The only violence-capable pawn, and `Volatile` means he will pick fights
with the Captain — which is the succession arc warming up.

### Sekki Vosh — "The Long Pot" · age 29 · THE SIXTH FOUNDER

Added on the owner's ruling, 2026-08-15. The five as written carry **zero**
Cooking and **zero** Plants between them, which on a desert world is a starvation
start rather than a difficulty choice. The owner chose a sixth founder over
diluting Tobb's concept.

```
Cooking 7 (Major) · Plants 5 (Minor) · Construction 2 · Social 2
traits         Gourmand · Neurotic
workDisables   Intellectual
gear           Jawa robe + hood · knife · no gun
```

He runs the still and the kitchen, and he is the clan's hauler — the one who
knows where everything is.

⭐ **`Gourmand` is deliberate, and it fits the faith rather than fighting it.**
The approved ideoligion ships **`NutrientPasteEating_Disgusting`**: Jawas prize
delicacies and merely *tolerate* paste because of the world they live on. So the
cook is not a servant of an austerity — he is the reason the clan does not have
to eat the thing it despises, and the one member whose appetites most openly
express what everyone else quietly wants. When food quality drops, Sekki is the
first to say so.

⚖️ **He can hold a gun but is not a soldier** — no Shooting skill, `Violent` NOT
disabled. This keeps Yeku the only real gun while adding a body for a crisis, so
the crew is easier to *feed* without becoming easier to *defend*.

### Wim Ateeka — "The Twice-Kin" · age 31

```
Medicine 9 (Major) · Intellectual 5 (Minor) · Social 3
traits         Kind · Wimp
workDisables   Violent
gear           Jawa robe + hood · medicine ×15
```
Born to another clan, taken as a slave, made kin through the love-gate — the
living precedent that the mechanic exists before the player ever meets it.

### Why this six plays well

**Covered:** leadership, research, crafting/construction/mining, shooting,
medicine, food. **Deliberately absent:** any second fighter, any artist, any
second builder. Losing Griz or Yeku genuinely hurts, which is the point.

⚠️ **Two pawns have `Violent` disabled** (Tobb, Wim), Yeku is the only real gun
and Nekko is a poor one. **This is a hard start and the owner ruled 2026-08-15
that it STAYS hard** — a scavenger clan is not a war party. The sixth founder
feeds the crew without defending it, so adding him did not soften the opening.
If a live session proves it unsurvivable, the cheapest fix is giving Nekko
Shooting 4, **not** re-enabling anyone's violence.

### The founders' backstories and voices

Authored prose for the backstory fields and the voice layer. Skills and work
disables are in the blocks above, not here. The six exported from the starting
save (`founders/`) carry other backstories; this is the text to put in their place.
Sekki Vosh joined later and has no childhood or adulthood text yet: his block above
is all there is.

**Nekko Vok** holds the faith's Chief role and leads.
- *Childhood, "Crawler-Born Haggler":* Nekko was hatched in the belly of a wandering
  clan-crawler and cut his teeth on the trade-floor, not the sand. Before he could
  carry a fusioncutter he could talk a Toydarian down to half-price. He learned that a
  clan lives or dies by who speaks for it, and that the one who speaks must never be
  caught digging.
- *Adulthood, "Captain of the Opened Hull":* When the clan found the dead hull in the
  Hutts' yard, it was Nekko who went in first, and who named the clan's new covenant
  inside it. He leads now by voice and by memory of every debt owed and owned. His
  hands are too old for the grunt-work; his authority is the tool he still swings.
- *Voice:* ceremonial, over-formal pronouncements over trivial salvage; every haggle is
  a state occasion.

**Tobb Nkik** holds the faith's Keeper of the Articles role: he preaches and converts.
- *Childhood, "Litany-Keeper's Apprentice":* Tobb memorized the Articles before he could
  read a wiring diagram. Where other hatchlings hoarded scrap, he hoarded rules: which
  parts are sacred, which rites a broken droid is owed.
- *Adulthood, "Keeper of the Articles":* The clan's rememberer and conscience. Tobb
  preaches reverence for the machine, presides over the rite when a droid is destroyed,
  and leads the mourning when any Jawa dies, even an enemy. He is deep in the books and
  hopeless with a rifle.
- *Voice:* quotes the Articles as scripture; scandalized by wasted repairable scrap;
  delivers eulogies for broken machinery.

**Griz Utinn** makes and mends, and crawls the ruins; he does not talk to outsiders.
- *Childhood, "Scrap-Warren Whelp":* Griz grew up in the tunnel-warrens under a wrecked
  crawler, learning to strip a servo blind and re-seat a power cell by feel in the dark.
  He never learned to talk to outsiders; the machines were company enough.
- *Adulthood, "The Hands":* The industrial spine of the clan. Griz runs the salvage loop,
  the smithy, and (one day) the stolen droid-line. He talks to half-dead droids more
  easily than to people and is physically pained by scrapping something "still good."
- *Arc:* he leads the theft of the droid-building secret from the Geonosian Hive, and his
  own creed, repair and breed no new hands, is what that theft tests.
- *Voice:* loving repair monologues to half-dead droids.

**Yeku** hunts and skirmishes: Jawa fight by running and shooting.
- *Childhood, "Newly-Grown":* Yeku is the proof of the clan's fast growth: hatched and
  hurried to adulthood in what felt like a single season. He skipped the long
  apprenticeship the elders had: quick to the trigger, quick to anger, thin on patience
  and everything else.
- *Adulthood, "First-Hatched":* The clan's skirmisher, and Yeku runs fastest.
  Overconfident, impulsive, forever talking back to the Captain. His pack-beast likes him
  better than most of the crew does.
- *Arc:* he is the likeliest to fall in love with a captured Jawa of another clan, and so
  to open the love-gate himself.
- *Voice:* brash, impatient chatter; overconfident "Utinni!" battle-cries.

**Wim Ateeka** treats flesh and machine alike, and is the clan's conscience about kin.
- *Childhood, "Born to Another Crawler":* Wim was hatched to a *different* clan and raised
  on its dialect and its medicine, a tinkerer taught to work on bodies as well as bots. He
  never quite lost the accent, or the sense of being slightly apart.
- *Adulthood, "The Twice-Kin":* Taken as a slave in a raid, Wim earned full clan
  membership the rare way, through love. He is the living precedent that a Jawa is never
  sold. He heals the clan and is its quiet conscience about the kin it keeps.
- *Voice:* dry, slightly formal; now and then a loan-word from his birth-clan's dialect.

**The limits on the authoring tools.** Character Editor only makes a founder match this
page: it never improves skills, adds bionics or raises stats (the user, 2026-08-06). When
Vanilla Traits Expanded is in the list, its mod options set the commonality of its
stat-upgrade traits to 0.

## Starting stock

Salvage-flavoured and thin. Steel and components from stripping the ship, not
from a supply drop.

```
steel 300 · components 20 · packaged survival meals 30 · medicine 15
ion sidearm ×2 · one rifle · pack animal ×1
one ikee (AA_Eyeling), bonded to Yeku
NO advanced components, NO glitterworld medicine, NO prebuilt turrets
```

### 🔴 The ikee — the clan's eye. Owner's ruling 2026-08-15, designed 2026-08-19

**Owner, from the animal contact sheet:** *"AA_Eyeling MUST be made into a star-wars-style
pet for the starting Jawa clan to keep!"* ⇒ v1, in the starting save.

**The name is `ikee`.** From the canon Jawaese *"Ikee ikee!"* — the cry a Jawa gives on
spotting something worth taking. ⭐ It pairs with the ship: **the *Utinni* is named for the
find, the ikee for the looking.**

**The fiction, replacing Alpha Animals' text** (*"A grotesquely enlarged eye… Not very
useful at all. Created by infusing an animal with the strange energies from an
extradimensional corruption."* — the sprite stays, the identity changes):

> *A single great eye walking on soft tentacles, warm to the touch and blind to nothing.
> The clans keep them because an ikee sees the glint of buried metal long before a Jawa
> does — and because a people known across the desert by their own glowing eyes cannot
> help but read one as a good omen. It eats what the waste offers.*

**Why it is mechanically a Jawa animal already — read from `Races_Eyeling.xml`, not
invented:**

| shipped field | value | why it fits |
|---|---|---|
| `ComfyTemperatureMax` | **60 °C** | ⭐ already built for the dune sea. No adaptation needed |
| `foodType` | `OmnivoreRoughAnimal` | ⭐ eats rough forage — **needs no crops**, on a clan forbidden from sowing |
| `wildness` | 0.2 | easily tamed, so a lost ikee is replaceable |
| `trainability` | `Intermediate` | Obedience and Release only — **it can fight, it cannot haul or rescue** |
| `baseBodySize` · `MoveSpeed` | 0.4 · 3.0 | small and slow. It is a companion, not an asset |
| `lifeExpectancy` | 12 | it will plausibly outlive the campaign |

**Ruling on the three open questions:**
1. **Bonded to Yeku**, in addition to his pack animal — he is the `Animals 5` founder, and
   a bond puts real weight on the pet's death. A trigger-happy, volatile nineteen-year-old
   with a beloved animal is free characterisation.
2. **Starts trained to Obedience only.** It *can* be Released to fight and the player may
   train that; the clan does not use it as a weapon. It is a spotter that happens to bite.
3. **It appears in the wild** — see `fauna_placement.md`. ⛔ A clan pet the player can never
   find a second one of is a dead end, so findability is part of the ruling, not a nicety.

✅ `AA_Eyeling` is **not** in the Cherry Picker cut list — verified 2026-08-19 against both
the live config and `deployed/config/v1_freeze/Mod_3521312241_Mod_CherryPicker.xml`.

## Open, and deliberately not decided here

- **Egg-laying and the clan's growth engine** ride `Outland_EggLayer`. The
  founders exist and play regardless; the mechanic layers in when confirmed.
- **The xenotype-death mourning thought** has no off-the-shelf mod and stays
  hand-authored `[v2]`.
- ✅ **The sixth founder question is CLOSED** — the owner took the sixth founder
  over diluting Tobb. Sekki Vosh is specced above.

---

## 🔴 The ship is `The Utinni` — owner, 2026-08-15

The hull's original name was **`Kolyska`** ("Cradle"). The Jawa rename it **`The Utinni`** on taking it — the grandest find there could ever be. **The starting save must ship with the new name already applied**; it is not a later patch. `Kolyska` survives only inside the hull, in the Cradle nursery and in the Cradle-Mind, which never accepted the rename. Full ruling in `design/Jawa/worldbuilding/ship_distinctive_features.md`.

---

## 🔴 MANY PATHS TO FUEL, or the ship starves — owner, 2026-08-15

**A structural requirement of this campaign, recorded here because it constrains
the SCENARIO and not just the resource tables.**

This is a gravship arc: the design assumption is *keep moving, react to what the
galaxy throws at you*. That makes fuel the one resource whose absence does not
produce a setback — it produces **a dead save**. A colony that runs out of steel
rebuilds. A ship that runs out of fuel stops being a ship, and the campaign
stops with it.

⇒ **Fuel must have MANY independent paths**, and the redundancy is deliberate
insurance rather than untidy design. The planet currently offers three, ruled
separately and now confirmed as a set (`hydrology_and_fire_ecology.md`):

- **helixien gas pockets** — junker and wreck sites in the Poison Forest and the Rot
  (owner, 2026-09-12, `vapor_emitter_review_2026-09-12.md`: *"They are junker related and
  happen in the poison forest and rot."*); the price is holding a hazardous tile.
- **propane lakes** — deep night past the terminator; the price is surviving a
  cold expedition.
- **tar pits** — the Pyrelands margin; the price is working beside the fire.

**They differ in ACCESS COST, not in yield.** Three prices for the same
commodity, so the player chooses by circumstance — dug in, on the move, or
desperate — rather than by arithmetic.

⚠️ **Consequences for the scenario and the starting save:**

- **The starting stock must not assume a particular path.** The founders begin
  with fuel, not with a fuel *strategy*.
- **No quest, faction or event may gate the last remaining path.** Anything that
  can cut the player off from fuel must leave at least two others standing.
- 🔴 **Never balance one of the three into irrelevance.** Each is somebody's only
  option at some point in the campaign. A path that is merely bad has been
  deleted, whatever the numbers say.
- **The Pyrelands earn a second reason to exist**: they are the fuel source you
  can reach *without* leaving the good farmland, which is exactly the kind of
  bargain the high-risk/high-reward tile should be offering.

---

## 🔴 NAMES — ruled by the owner, 2026-08-15

| the thing | its name |
|---|---|
| **the planet** | **`Ash'karr`** — translated, **"The Sundered"** |
| **the scenario** | **`Flight of the Utinni`** |
| **the ship** | **`The Utinni`** (was `Kolyska`, "Cradle" — see `ship_distinctive_features.md`) |
| **the burning savanna** | **`The Pyrelands`** |
| **the one mega-structure** | **`The Rust Cathedral`** |

⭐ **`Flight of the Utinni` is the right title because it is a pun that is also a
thesis.** *Flight* is the gravship — and it is also fleeing, which is the campaign:
keep moving, react, never hold. And **`Utinni!` is the cry raised when salvage is
found**, so the scenario's name says *the discovery is the escape* — that a
scavenger clan's greatest find and its way out are the same object.

⚠️ **Build notes, because names are load-bearing in more places than people
expect:**

- **The scenario name is player-facing text** and appears in the scenario list,
  the save, and the game's own UI. Set it once, in the scenario, and do not let a
  quest or letter spell it differently.
- **The ship must already be named `The Utinni` in the STARTING SAVE**, not
  renamed later.
- **`Ash'karr` carries an apostrophe.** Check it survives every place a name is
  written — XML, translation keys, save data, and any filename derived from it.
  An apostrophe is the character most likely to be silently stripped or to break a
  string.
- **The translation "The Sundered" should appear in player-facing text at least
  once**, or the meaning never reaches the player. `GameStartDialog` is the
  obvious place — it is the opening narration and costs nothing.
