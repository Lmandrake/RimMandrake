## spec
Build the Jawa food canon in game, on Archmagi, from the design page HanSolo `concepts/Cuisine/JAWA_FOOD_CANON.md` (HanSolo 805e04aeb6, design
version 1.0.0; every number and every PICK is there, with its source and its law). The prework ran on Monolith on 2026-12-29:
the lore is written, the census is done, the numbers are set by ECONOMY's and LIVING_WORLD's laws.

The user's words, 2026-12-29 ~9:50 AM PST, Monolith session: "ok, most of this we will now make canon. Ask me question cards
to filter through what goes in, and then we commission it in game right now. You will do the prework, then file the ticket
for Conductor to finish on Archmagi. Go ahead. And apparently I need to rethink "Jawa don't farm." Apparently they DO grow a
few simple things." By card: prized mudhorn eggs, squill meat, hubba gourd as the staple, Jawa beer and ganno cactus juice,
"Gotta add Jawa Juice too"; farming "A few hardy crops"; names "If they're playing Utinni, they're in Star Wars, hence Canon
names as-is".

The lore lines (on origin/main; read them with `./lore jawa food` before the work):
- `design/truestore/jawa_clan.md:25`, `nine_gods.md:59`, `the_game.md:72`: Jawa farm a little (the jawa-farm worker,
  3ebfa46d8d).
- `design/truestore/trade_fuel_and_water.md:84-90` (dbbd845fe9a): hubba gourd staple, mudhorn egg, squill meat, Jawa Juice,
  ganno juice, canon names, and the PROPOSED tough crops (ganno cactus; vaporator mushroom later, with Gardens).

The defs, by mod (big mods from `src/big_mods.json`):

| def | make or change | mod folder (big mod) | numbers (design §3) |
|---|---|---|---|
| the sow ban `Patch_GrowerSow_ExtraRequirements`, its kernel call, its setting "Jawa may not sow" and its validation lines | **remove** (design §4: his words of 2026-08-21, "I'm afraid I'm going to disagree with the implementation of the no planting. We should simply add a line that Jawa genetics has a disability toward farming.") | `src/RimStarWars/JawaRules` (Peoples and Factions) | `JawaRules.cs:33`, `:241`; `RSW_JawaRulesSettings.cs:24`, `:38`, `:65`, `:152-156`; `validation.py:132`, `:141`, `:293` |
| `RSW_Plant_HubbaGourd_Wild` | keep | `src/RimStarWars/SWBestiary` (Star Wars Bestiary) | growDays 3 stays; it is already a dry native of ExplosiveGrowth |
| `RSW_Plant_GannoCactus`, `RSW_GannoFruit` | make | `src/RimStarWars/SWBestiary` | grow 8 d, yield 3, sow tags Ground and Hydroponic, fertilityMin 0.3; fruit 1.0 silver, nutrition 0.05, rots 20 d; ExplosiveGrowth row DryNative, top None (`src/RimUtinni/UtinniPatches/Defs/ExplosiveGrowth/RUT_ExplosiveGrowthRoster.xml`) |
| `RSW_Squill` (ThingDef race and PawnKindDef), `RSW_Squill_Meat`, thought `RSW_AteSquillMeat` | make | `src/RimStarWars/SWBestiary` | size 1.8, predator, stat MeatAmount 252 and LeatherAmount 40 (x size = 454 meat, 72 leather in play), food 0.495 a day, life 26 y, litter 1, wildness 0.95, price 315; meat 1.2, nutrition 0.05; thought +4 for a Jawa. Wild in our desert biomes of caves and rock (PICK of the builder by `design/RimMandrake/biome_rulings.md`; `RM_` rosters come from `UtinniPatches/Patches/WildAnimals_<Biome>.xml`) |
| `RSW_RoastHubbaGourd`, its recipe at the campfire, thought `RSW_AteRoastHubbaGourd` | make | `src/RimStarWars/Cuisine` (Star Wars Cuisine) | MealSimple, nutrition 0.9, 15 silver; 2 gourds, 300 work; +3 for a Jawa |
| `RSW_JawaJuice`, its recipe at the brewery, thought `RSW_DrankJawaJuice` | make | `src/RimStarWars/Cuisine` | Social drug, AlcoholHigh 0.15, joy 0.17, 10 silver, nutrition 0.08; 5 from 10 hubba gourds or 25 grain (RawHops, RawCorn, RawRice) and 1 leather, 1,500 work; +5 for a Jawa, −2 for others; label "Jawa Juice"; its text does not use the word "ardees" (the game's hops already carry it) |
| `RSW_GannoJuice`, its recipe, thought `RSW_DrankGannoJuice` | make | `src/RimStarWars/Cuisine` | 3.5 silver, nutrition 0.03, joy 0.08; 1 from 3 fruits, 200 work at a campfire or stove; +3 a Jawa, −3 others |
| `RSW_EggMudhornUnFertilized`, `RSW_Mudhorn`, `RSW_Bantha`, `AptitudeTerrible_Plants` in `RSW_MandrakeJawa` | keep as built | Bestiary; Star Wars Races | egg 100, +12 |

Art: before queuing any picture, run `artpipe_state.py find` for squill, ganno, juice and roast on Archmagi (Monolith could not
look: no art state there). Until art lands a def may borrow the game's look, named as borrowed in its comment.

## criteria
- A Jawa colonist sows hubba gourd and ganno cactus in a grow zone and a hydroponics basin, slowly and poorly (the aptitude
  of −8 stays); no setting or patch bars a Jawa from sowing any more.
- In game, read how much a few wet cells of hubba gourd feed on one of our desert maps (the engine's x10 on wet ground) and
  write the reading into the design page §4; the page sizes the garden at a tenth of the clan's food.
- A squill spawns wild, can be hunted, and butchers to squill meat; a Jawa who eats it gets the liked-meat thought.
- The campfire roasts hubba gourd; the brewery makes Jawa Juice; a Jawa drinks it and gets drunk and glad.
- Ganno juice is pressed from the cactus's fruit.
- Every def number matches the design page; Mod Settings show the new sow switch.

## verify
The def check of the acceptance test below, on a new capture. The live part is owed only for the one mechanism never seen
running: a Jawa sowing at all once the JawaRules ban is gone (the -8 aptitude has never been observed sowing). A squill, a
recipe, a drink and a thought are built like dozens already seen, so their check is offline.

## Acceptance test
`python3 -I <HanSolo>/concepts/Cuisine/tools/jawa_food_accept.py <a new def capture>/defs <this RimMandrake clone>`, on a def
capture taken after the build on the user's full list (RimDefDump). Exit 0 when all 20 checks PASS. Seen red on the base, the
capture of 2026-12-27T18-04-26Z on Monolith with this clone at filing: 3 of 20 PASS, exit 1 (the hubba plant is sowable, the
egg and its mood stand, the aptitude stays; every def to make is absent, and JawaRules.cs still patches WorkGiver_GrowerSow).
A missing capture file or clone prints COULD NOT LOOK and exits 2.
The live criteria (sowing, the hunt, the drink) are seen in game on a small list; the script reads defs only.

## Watch out
- The jawa-farm worker suspected the sow bar in two places; only the JawaRules postfix bars sowing. `RSW_Jawa_MiningDisabled`
  disables only the `Mining` work tag [measured in the capture]. Keep the aptitude: "We should simply add a line that Jawa
  genetics has a disability toward farming." (his words, 2026-08-21).
- ECONOMY 0.5 (HanSolo 426e44237) already counts the gardens as a tenth of the food (BUY_FOOD 0.4). Do not change it here.
- `RSW_RawHubbaGourd` goes 1.3 -> 4.0 in ECONOMY's own patch (L10b); the roast's price of 15 holds against it.

## What the card said

<!-- answered 2026-12-29T17:51:14Z; recorded by `file` (OWNER); written by rimflow, never by hand -->

**Question:** Your rule "Jawa do not farm" stands in the lore today, and the ECONOMY job built on it (the clan buys half its food). You now say Jawas DO grow a few simple things. What should the new rule be?
**Picked:** A few hardy crops (Recommended)
**Its description:** Why: matches what you said and keeps them scavengers first. Buys small gardens of hubba gourd and one or two tough crops, in the ship or a shaded patch. Costs: ECONOMY's food numbers must be redone.
**Other options:** Tend wild plants only · Grow in the ship only
