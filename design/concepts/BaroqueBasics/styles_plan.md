# Baroque Basics: which art carries the four styles

A proposal of 2026-12-31, written by a detached helper on the Conductor's order. Nothing here is ruled except the
user's words below and the next section. Nothing is built, no picture is ordered and no mod is changed by this page.

The user, 2026-12-31, 1:01 AM PST: "Sure two parts. We do want to carry the four styles through all the art where
that makes sense. Name will be Baroque Basics and will likely include more than just graphics but some improvements
too. This could make a good home for shared workspace too."

The four styles are the looks of our wiring: **Scrapper, Industrial, Modern, Futuristic**.

The picture sheet: `D:\ClaudeWork\art\baroque-basics-styles-2026-12-31\rooms_in_four_styles.png` (open it with
`python3 src/RimMandrake/Utils/open_front.py 'D:\ClaudeWork\art\baroque-basics-styles-2026-12-31\rooms_in_four_styles.png'`).
The sheet shows one room in each look, made only from art that exists. The battery, the lamps, the switch, the tank, the
barrel, the bucket and the bottle differ in each room. The bed, the tables, the dresser, the chair and the bench are
the same in all four rooms. That difference is the work of this plan.

## What he ruled on the picture sheet, 2026-12-31, 7:56 AM PST

"Ok, so I see what you did in the four art styles. I LOVE the sandstone/patina look of that workbench for industrial. The scrapper version should be nastier, the modern one should look like you can see it in a modern day factory, and the futuristic one should look sleek and cyberpunk. The furniture is SO much better than basegame, and it all feels like moisture farmers to me, to be honest. But each of these looks should have their own furniture too. The modern one should look like things you could find in a living room. Walls and floor are already player configurable so we don't need different art styles for that."

What each look is, for the painter, thing by thing: `design/concepts/BaroqueBasics/looks.md`.

| look | machines and benches | furniture |
|---|---|---|
| Industrial | the workbench of the repaint as it is: sandstone and patina | its own; not drawn yet |
| Scrapper | nastier: rust, grease, bad welds, parts that do not match | its own, as nasty |
| Modern | what stands in a factory of today | what stands in a living room of today |
| Futuristic | sleek, cyberpunk | its own, sleek, cyberpunk |

- Each look has furniture of its own. The furniture of the repaint reads as moisture farmers; it stays the picture of a thing with no look chosen (the Conductor's reading).
- Walls and floors get no looks. Question 1 below is answered: no.

## Furniture of the factions, beyond the four looks: a later part

The user, 2026-12-31, 7:58 AM PST: "We will almost certainly need custom furniture for the various factions too, beyond the four art styles."

PROPOSED by the Conductor, told to him, not answered yet:

- Each people gets a few signature pieces (a bed, a seat, a table, a light, one showpiece) and takes the rest from the look of the four that suits it, or from the plain repaint (moisture farmers).
- About five pieces for each of the thirteen factions: some 65 things, drawn after the four looks.
- The pieces ship in the mod of the faction, by the naming tiers: Baroque Basics names no faction. It owns the way in: a faction's row says which look its bases use and which pieces are its own; the makers of settlements read that row.
- Whoever trades with a people or takes its base can own the pieces; whether a colony can build them is open.

## The rule that sorts every thing

- **Four looks:** a thing that a colonist places in a room and that a player sees in every base.
- **Two looks (Scrapper and Industrial):** a thing that is the low-tech twin of a powered thing. A Modern or
  Futuristic base builds the powered twin.
- **One picture (the repaint):** a thing that nobody chooses a look for. Such a thing is found, is hidden, is a spot
  on the floor, burns, belongs to one culture, or has its material as its look.

The repaint is the picture that stands when no look is chosen. The repaint must sit well beside all four looks.

## The table by family

How the count is made: a picture is one texture file that the game draws for a thing, each direction counted. A mask
is the tint picture beside it, counted apart. The numbers come from the repaint census of 2026-12-31
(`D:\ClaudeWork\rimmandrake\vanilla_repaint\census.json`, 2,129 things of the base game and the five expansions).
The list of things in each family and each number is in `design/concepts/BaroqueBasics/styles_families.json`.

| family | looks | things | new pictures | new masks | reason |
|---|---|---|---|---|---|
| Furniture: beds, seats, tables, dresser, end table, plant pot, child and animal beds | 4 | 23 | 228 | 84 | A room is mostly its furniture. The mask stays, so wood, steel and cloth still tint it. |
| Storage: shelves, bookcases, outfit stands, tool cabinet, egg box, hopper | 4 | 9 | 96 | 0 | Shelves stand in every room of a base. |
| Doors: door, autodoor | 4 | 2 | 8 | 0 | Every room has one, and the cost is small. |
| Lights that burn power: sun lamp, flood light | 4 | 2 | 8 | 0 | The standing lamp and the wall lamp have their four looks already. |
| Benches: every electric bench, every hand bench, research benches, drug lab, brewery, paste dispenser, hydroponics, deep drill | 4 | 21 | 228 | 120 | The workshop and the kitchen are the second room that a player sees. |
| Benches that burn fuel: fueled stove, fueled smithy | 2 | 2 | 12 | 6 | The low-tech twin of the electric bench. |
| Power makers: wood, chemfuel, solar, wind, watermill, geothermal | 4 | 6 | 40 | 0 | They stand beside our wiring, which has the four looks. |
| Heat and cold: heater, cooler, vent | 4 | 3 | 24 | 0 | One in nearly every room. |
| Heat and cold with no power: passive cooler | 2 | 1 | 2 | 0 | The low-tech twin of the cooler. |
| Screens, consoles and scanners: three televisions, comms console, vitals monitor, two scanners, trade beacon, moisture pump, firefoam popper | 4 | 10 | 88 | 0 | Machines that a colony plugs in. |
| Game tables: billiards, chess, poker | 4 | 3 | 16 | 12 | The recreation room. |
| Turrets: mini, foam, autocannon, sniper, rocketswarm, mortar | 4 | 3 bases, 6 gun tops | 36 | 0 | They ring the base, so they show in every picture of it. The six gun tops are counted by hand. |
| Machines of the expansions that a colony plugs in (ten, the list of Machine Looks) | 4 | 10 | 112 | 0 | Made last. See question 5. |
| **All with looks** | | **95** | **898** | **222** | |

One look alone: Scrapper 228 pictures and 57 masks, Industrial the same, Modern 221 and 54, Futuristic 221 and 54.

Not in the count: a few small pictures for each look that are not things (the charge bar, the four warning signs, the
menu icon of each look).

What keeps one picture, and why:

| group | things | pictures with masks | of these painted and passed | reason |
|---|---|---|---|---|
| Buildable things with one picture: walls, fences, columns, sandbags, barricades, traps, spots, graves, torches and campfire, braziers, thrones, altars and all ritual things, gene, mech and deathrest machines, ship and gravship parts | 154 | 337 | 242 | A wall's look is its material. A trap is hidden. A fire is a fire. A throne, an altar and a gene machine belong to one culture. A ship is the subject of Shipworks. |
| Ideoligion style pictures (Animalist, Morbid, Rustic, Spikecore, Techist, Totemic) | 76 | 134 | 127 | Each is already a look of its own. |
| Ruins, ancient things and things nobody builds | 294 | 714 | 671 | They are found, never chosen. |
| Items, food, medicine, resources, weapons on the floor | 363 | 907 | 383 | Nobody chooses the look of a meal. Our own barrels, buckets and bottles have the four looks already. |
| Floors and ground | 47 | 47 | 45 | A floor's look is its material. |

Art that carries the four looks today (measured in `src/` on 2026-12-31): the battery, the standing lamp, the wall
lamp, the power switch, the conduits, the overhead poles and lines (Gimme Some Slack); tanks, pipes, barrels, buckets,
bottles, bridges and weirs (FlowWorks). The repaint has 3,306 files that passed its judge.

## How a player chooses

1. **The whole base.** One choice, "the look of this base", made once for each game and shown in Mod Settings. Every
   thing with looks that is built after that takes it. The wiring follows it unless the player sets the wiring apart.
2. **One room.** Select any thing with looks; the order "Restyle" offers three targets: this thing, every thing in
   this room, every thing of this kind on the map. The wiring has a "Restyle" order already (Gimme Some Slack); the order for a room is
   that order with a wider target.
3. **One thing.** The build button opens the look menu and remembers the last pick for that button. The look menu works today
   for the wiring and the lamps (`src/RimMandrake/_Shared/StylePicker/`); the same code serves every family.

Which look a thing gets, first that applies: the player's pick for that thing; a look that the ideoligion demanded
when the thing was built; the look of the base. A thing with no look stored draws the look of the base and is never
written, so an old savegame needs no repair.

**The ideoligion styles of the game.** The game stores a style on each thing in one field. Our looks use that same
field, so the two never fight: a thing has one style. Proposal: the four looks are also offered to an ideoligion as
styles. A faith that takes Scrapper makes Scrapper the look of its base, and its style demands count our pictures.
The six ideoligion styles of the game stay in the same menu, each with its one repainted picture; a Morbid bed has
no Scrapper form. [guess ~70%: that a style can be offered to every ideoligion without a meme is not yet read in the
game's code; if it cannot, a look comes with a small meme.]

Each family has one plain on/off switch in Mod Settings. A family that is off draws the repaint and keeps each
stored look for later.

## The order

A look enters the menu only when every family has it. A base is then whole in each look that the menu offers, and it
is never half done.

1. **Standing now:** the repaint for everything, and the four looks of wiring, battery, lamps, tanks and vessels.
2. **Scrapper, the whole base** (228 pictures, 57 masks), room by room: bedroom and dining room (furniture, doors);
   workshop and kitchen (benches, storage); power yard and climate (power makers, heat and cold, lights, charge bar
   and signs); recreation, hospital and comms (screens, consoles, game tables); the wall (turrets); the machines of
   the expansions. Scrapper is first because the game is about a scavenger clan.
3. **Industrial, the whole base** (228 and 57), in the same room order.
4. **Modern** (221 and 54), then **Futuristic** (221 and 54).

Inside one look, each room is judged as one sheet against the wiring pictures of that look before the next room
starts. The other order (all four looks of the bedroom, then all four of the workshop) is question 2.

Before step 2, one test room is drawn in all four looks: twelve things, 48 guide sheets, 128 pictures and 96 masks. The
orders wait in the art queue for the refill of Codex (`src/RimMandrake/Utils/repaint/looks.py state`). When the pictures have
their judge, a program makes the sheet of the four rooms for the user's look. What the user says of that sheet sets step 2.

## Improvements beside Shared Work Spots

Our mod Shared Work Spots (`src/RimMandrake/SharedWorkSpots/`, two benches that share the cell where the worker
stands; the user's "shared workspace") is built and passed its walk (build 0.3.9). Offered beside it, from our own mods and ideas:

1. **Charge bars and warning signs that read at a glance:** a battery shows its charge in a large gauge of its look,
   and "no power" and "broken" signs match the look (his words of 2026-12-15; designed in `design/concepts/MachineLooks/plan.md`).
2. **The thing in front is drawn in front:** where two big things overlap, the one further south covers the other
   (built: South Draws Front).
3. **A strong cooler in each look, a scrap-built one included:** the hottest places become places that a crew can
   prepare for (his words of 2026-12-22).
4. **Colonists furnish their own quarters:** a colonist takes a spare lamp, rug or pot to their room, so a room
   looks like the person in it (his words of 2026-12-24).
5. **Storage as sorted piles:** a pile shows what lies in it, so the player reads what the colony owns from the
   floor (his words of 2026-12-25).
6. **Different stones build differently:** a wall of each stone has its own masonry, so the material is the wall's
   look (his words of 2026-10-19).
7. **A repair shows:** a mended wall or machine carries a welded plate in the look of the base, and a broken door
   leaves a broken doorway (his words of 2026-10-03; the pictures are in our mod Traces, `src/RimMandrake/Traces/`).
8. **Indoor smoke needs a way out:** a fire in a closed room fills it with smoke, and an open door or a vent clears
   it (his words of 2026-11-30).

## Beds take paint properly, in every look

The new beds must have proper paintable parts, which the beds of today lack: a promise of the repaint and of each of the four looks.

How the game colours a bed (read in the 1.7 source, `Building_Bed.DrawColor` and `DrawColorTwo`, and in the tint masks of the repaint):

- Colour one, the red part of the mask, is the frame: the material, or the paint that the player puts on it.
- Colour two, the green part, is the blanket. The game sets it by the use of the bed (colonist, prisoner, slave, medical). The player cannot paint it.
- The black part takes no colour. In the beds of today it is the pillow and the turned-down sheet, so soot and paint leave both white.

What our beds do:

1. The mask follows the painted edges of the frame and the blanket. The masks of today are the game's own rough blocks, grown to fit.
2. The whole frame takes colour one: posts, rails, headboard and footboard, from all four sides.
3. The blanket is a second colour that the player can paint. The use of the bed still shows, by a mark or a trim in the colour of the game.
4. The pillow and the sheet take soot, and paint where the player asks for it.
5. A test paints each bed in each look and reads that every part changes, and that nothing else does.

Enforced by: `src/RimMandrake/Utils/repaint/selftest_looks.py` for points 1, 2 and 5 on the pictures of the four looks (the mask is read from
the painter's own marks). Enforcement: none yet for points 3 and 4, which are code of a mod that is not built.

## What this plan changes in older plans

- Machine Looks (`design/concepts/MachineLooks/plan.md`, 36 machines) is on hold "until the interactive design pass
  with him is done". This page is an offer for that pass. Its 36 machines are inside the table above (benches, power
  makers, heat and cold, screens, turrets, machines of the expansions). Its draw code (turret tops, gauges, signs,
  default look) is what Baroque Basics needs.
- The repaint (`design/specs/2026-12-30-vanilla-repaint/boundary.md`) says that no mod ships its pictures yet.
  Baroque Basics is that mod: part one is the repaint, part two is the four looks. This reading of "two parts" is the
  helper's; the brief did not carry the question that he answered.
- The repaint leaves out doors, walls and all that joins. Doors come into this plan with four looks. Walls wait for
  question 1.

## Questions that only the user can answer

1. **Do walls and floors get the four looks?** ANSWERED 2026-12-31: no.
2. **One whole look first, or one room in all four looks first?** Pick: one whole look first, Scrapper. A whole
   Scrapper base stands after about a quarter of the pictures. Room-first shows all four looks sooner, but every base
   is mixed with the repaint until the end.
3. **May an ideoligion take one of the four looks as its style?** Pick: yes. A faith of scavengers that demands
   Scrapper rooms is the game's own machinery doing our work.
4. **Does the planned mod Machine Looks (`design/concepts/MachineLooks/plan.md`) become the machine part of Baroque
   Basics?** Pick: yes, and its hold ends with this design
   pass. The wiring, the battery and the lamps stay in Gimme Some Slack.
5. **Do the machines of the expansions get four looks?** Pick: yes for the ten that a colony plugs in, made last.
   Every other gene, mech, deathrest, ritual and ship machine keeps one picture.
6. **Which of the eight improvements go in first?** Pick: 1, 2 and 3. Two are built or designed, and the cooler is
   needed by the hot biomes now.
