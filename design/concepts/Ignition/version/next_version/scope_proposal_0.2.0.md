# Ignition 0.2.0 scope

**Your answer (card, about 11:35 PM PST 2026-12-05, ledger `OWNER:1796542554096423798`).** Question: "How much should
Ignition 0.2.0 hold?" You picked **Move-in, storm and hot walls**. Its description, word for word:

> Why: take everything you already ruled for Ignition in one version. Adds, beyond the ash storm, stone walls that heat
> up behind a fierce fire and a map mark for where a fire started. Buys one big walk. Costs: the largest version, and
> the highest risk that Ignition sticks and holds the other mods.

The option below it, which your pick includes:

> Adds deep ash over paths and loose supplies, sweeping to uncover them, and ash that buries very small plants.

The base of every option:

> Holds only what moves in: soot, blast smoke, foam, the Burn arriving from upwind, one ash, one lung harm.

This page is the scope that your answer opens. Ignition 0.2.0 is open and its bars are locked on this answer
([VERSION.json](../VERSION.json)).

## Your decisions

Nothing on this page waits for you. Read the next section: one sentence of the card was wrong, and it changes what you
will see as new.

## One correction to the card

The card said that 0.2.0 "adds" hot stone walls, deep ash over paths and supplies, sweeping, and ash that buries very
small plants. Ignition 0.1.0 already has all four, and you passed them at your walk: the bars **Hot wall** and **Ash and
recovery** in [0.1.0 bars](../previous/0.1.0/bars.md). In 0.1.0 each one ran from a test source: a staged fierce fire for the wall, and an
ash fall that only a test fixture can start. No weather that a player meets makes ash fall into Ignition's ash, and no
real wildfire ran against a wall.

So part two of 0.2.0 is smaller than the card said. It adds three things that 0.1.0 does not have:

- the ash storm as a weather that a player meets, with its own look;
- the hot wall behind a real wind-driven grass front, shown at the joint walk (no new wall mechanic);
- the map mark for where a fire started.

The risk that you accepted on the card ("the highest risk that Ignition sticks") is lower for this reason.

## What I decided for you (each is logged; say so if one is wrong)

- **Two parts, and the tenant mods wait only for part one.** Part one is the move-in. Part two is the storm, the wall
  behind the Burn and the fire-start mark. Explosive Knockback 0.3.0 and Pyrelands 0.3.0 start to build when part one
  has green offline tests on main. They do not wait for part two or for your walk of Ignition. The three versions then
  go to one joint walk. (The Conductor's design decision.)
- **The ash storm is a rule of Ignition, not a new weather of Pyrelands.** An ash fall in a hard wind is the storm. The
  Ash fall weather that Pyrelands already has declares its ash to Ignition at the handoff, so the storm happens on a
  Pyrelands map with no new Pyrelands content. Your card for Pyrelands said "Nothing, handoff only".
- **Ash lies on Ignition's own ash layer.** Your HIS-3 answer left open which grid ash lies on. Ignition 0.1.0 built its
  own saved ash layer beside sand, water and snow, and it passed. That is the one ash store. Ash already on a Pyrelands
  map moves into it once, at load.
- **Pyrelands will require Ignition**, as Baroque Biomes requires Direct Sun. With one fire and one ash, a Pyrelands
  without Ignition would have no Burn that spreads and no ash. Explosive Knockback does not require Ignition (your HIS-2
  ruling: it has no soot without it).
- **A "Fire pace" control moves to Ignition's Mod Settings.** Pyrelands has that slider today, and beside Ignition it
  does nothing (measured). The handoff must not take a control away from the player.
- **The soot and foam things keep working under Ignition's names.** Whether a moved def keeps its old name is the
  builder's call under the naming scheme. No player save exists; keep an old defName only where another mod's def or a
  canonical save still names it (such as `RM_FE_Charred` on Pyrelands ruins).

## Part one: the move-in

Everything in this part exists today in another mod, or is a doubled effect measured on 2026-12-05
([doubled_effects.md](../../../../specs/2026-12-05-ignition-handoffs/doubled_effects.md)). Part one makes Ignition the
one home.

| Block | What the player sees | Size | Stands on | Handed over by |
| --- | --- | --- | --- | --- |
| **Blast smoke that reads as smoke** | After a hot blast, smoke that is dark at the root, rolls up, thins to grey, leans with the wind and clears. The player sees one smoke for each blast. Today the player sees two. | Small. Ignition already lays blast smoke. The look quality that Explosive Knockback passed comes with its bar and test. | The blast notice and the smoke paint of 0.1.0. | Explosive Knockback (`blast_show_smoke`). |
| **Soot on walls, floors and things** | A blast leaves black soot on what stands near it, strongest at the centre. A colonist can remove it, and the thing takes back the paint it had. One soot, not two. | Medium. Ignition has soot on the ground only. Soot on built things is new in Ignition. The test must read soot on a wall: the measurement of 2026-12-05 could not. | Ignition's soot depth; the charred paint that Pyrelands ruins wear. | Explosive Knockback (`blast_show_soot_on_things`); the charred paint def from Pyrelands. |
| **Soot on people and animals** | A person or animal caught near a blast is visibly blackened. The soot wears off, and washes off sooner in rain or water. A look only. | Medium. Ignition has no store for soot on a pawn: 0.2.0 builds one. | The blast's air reach. | Explosive Knockback (`blast_show_soot_on_pawns`). |
| **The firefoam sprayer and the foam path** | A colonist with the sprayer foams a way through a live fire for an ordered job and comes back unburned. Three fixes come with it: an automatic shot stops in its aim when the player switches automatic foam off; a sleeping colonist does not fire it; its description says that a shield belt blocks it. | Medium. The code and the picture move; the three fixes are small. | Ignition's firefoam brake on the fire edge. | Pyrelands (`firefoam_sprayer_reaches_the_fruit`, `inv_firefoam_sprayer`). |
| **Fire sense** | A person steps off ground that the fire has reached or is about to reach. A starving colonist eats before fire duty. On any map, not only the Pyrelands. | Small. Two small rules move. | Ignition's fire and smoke reads. | Pyrelands (part of `inv_burn_line_fire_clock`). |
| **The Burn arrives from upwind** | A mod announces an incoming fire. The fire comes in from the upwind edge through fuel, and the warning points at the fire that took. With no safe upwind edge, the fire waits. In calm air any fuelled edge may serve. | Small in Ignition. The safe-ignition query exists and passed on a fixture. New: a real caller, and the prevailing bearing that a biome declares. | The Wind contract and the moving edge. | Pyrelands declares its fire clock and its prevailing bearing. The Burn's letter and schedule stay in Pyrelands. |
| **One fire** | A grass fire on Pyrelands grass runs on Ignition's edge alone. This is already true beside Ignition (measured: about four times faster than Pyrelands alone). The Pyrelands spread code goes, and the "Fire pace" control comes to Ignition. | Small in Ignition. | The moving edge. | Pyrelands removes its wind-driven burn kernel and its private wind. |
| **One ash** | Ash that falls, ash that a fire leaves and ash that buries are the same ash, drawn once. Today a burned strip holds two ash stores with two looks. | Medium. Ignition takes ash that a weather or a map generator declares, and takes over ash already on a map at load. | Ignition's ash layer. | Pyrelands declares its Ash fall, its ambient ash and the ash in its ruins. |
| **One lung harm, and smoke weather you can see** | During a smoke weather, visible smoke banks cross the map. A colonist in the smoke carries one lung condition, whatever made the smoke. A closed clean room shelters, and a gas mask helps. | Medium. Ignition draws declared weather banks today on a fixture. New: a real weather declares, and the banks read at play zoom over a whole map. | Smoke source, rooms and breathing of 0.1.0. | Pyrelands declares its Choking smoke weather; its own choke condition goes. |
| **One order to light a fire, one smoke over a big fire** | The player finds one "light a fire" order, Ignition's. A large fire shows Ignition's column only. | Small. Two removals in other mods. | Ignition's fire orders and fire weather of 0.1.0. | Mandrake Patches removes "Set fire to". Environmental Hazards removes its decorative smoke column. |

## Part two: the storm, the wall behind the Burn, the fire-start mark

| Block | What the player sees | Size | Stands on | Handed over by |
| --- | --- | --- | --- | --- |
| **The ash storm** | Wind drives thick sheets of ash across the map. Ash builds deep on open paths and buries loose supplies outdoors under a mound. Roofed ground stays clear. After the storm, colonists sweep the paths and uncover the supplies. Ordinary ash leaves grass in view; very deep ash hides low plants, and plants stay alive under it. | Medium. Depth, burial, sweeping and plant cover passed in 0.1.0. New: the storm as a rule (an ash fall in a hard wind), its sheets and flecks, and a storm that a real weather starts. | Ash layer, wind, Moving Dunes burial. | Pyrelands' Ash fall weather is the first real source. Your words: "Next version I'd also like to watch an ash storm bury everything like snow." |
| **The hot wall behind the Burn** | The Burn runs against a colony's stone wall. The wall holds. Its inner face heats; a colonist beside it is in danger and fuel against it can catch. The player moves people and fuel away. | Small. No new mechanic: one new scenario and one walk station with a real wind-driven front. | The Hot wall bar of 0.1.0. | Nobody. Your HIS-5 ruling, already built. |
| **The fire-start mark** | After a large fire, a mark on the map shows where it started. The player selects it and reads what lit it: lightning, a blast, an order, a named creature or device, or unknown. The mark fades with the scar. | Small. The record of cause and place exists and survives a reload. New: the mark and its text. | The burn record of 0.1.0. | Nobody. It was on the 0.1.0 menu and left outside the lock. |

## The bars proposed

Nine new bars. The eighteen bars of 0.1.0 all stay, with their words unchanged.

Part one:

- **Blast smoke** (`blast_show_smoke`, from Explosive Knockback). After a hot blast the player sees smoke that reads as
  smoke: dark at the root, rolling upward, thinning to grey, leaning with the wind outdoors and gone in a while. It does
  not spin, and it does not hide the pawns and goods in flight.
- **Soot on things** (`blast_show_soot_on_things`, from Explosive Knockback). A blast leaves black soot on what stands
  near it: walls, doors, furniture and built floors turn charred black, strongest at the centre. The soot stays until a
  colonist removes it or repaints, and the thing takes back the paint it had.
- **Soot on pawns** (`blast_show_soot_on_pawns`, from Explosive Knockback). A person or animal caught near a blast is
  visibly blackened with soot. The soot wears off in time and washes off sooner in rain or water. It harms nobody.
- **Each effect once** (`each_effect_once`). With Ignition beside Explosive Knockback and Pyrelands, the player sees
  each blast's smoke and soot once, one ash on burned ground, one lung condition on a colonist in smoke, one order to
  light a fire and one smoke column over a large fire.
- **Foam path** (`foam_path_through_fire`, from Pyrelands). A colonist who carries the firefoam sprayer into a live fire
  on an ordered job foams a way through, does the job and comes back unburned. The player can switch the automatic foam
  off and still aim the sprayer by hand.
- **Fire sense** (`fire_sense`, from Pyrelands). A person steps off ground that the fire has reached or is about to
  reach instead of standing in it, and a starving colonist eats before taking fire duty.
- **Incoming fire** (`incoming_fire_from_upwind`). When a mod announces an incoming fire, the player sees it come in
  from the upwind edge, and the warning points at the fire that took. With no safe upwind edge the fire waits.

Part two:

- **Ash storm** (`ash_storm`). During an ash storm the player watches wind-driven ash cross the map and bury open paths
  and loose supplies while roofed ground stays clear, and sweeps the paths and the supplies clear after it.
- **Fire-start mark** (`fire_start_mark`). After a large fire the player finds a mark on the map where the fire started
  and reads what lit it.

Touched, words unchanged: **Hot wall** gains the scenario behind a real front, and **Mod Settings** gains the new
switches. A judge looks at both again.

| Bar | Its red-first check (named here, built by the builder) |
| --- | --- |
| `blast_show_smoke` | Offline: the blast-smoke cases of Explosive Knockback's `T_BLAST_SHOW_OFFLINE`, moved onto Ignition's kernel suite (red today: Ignition's suite has no look case). Live: `sc_blast_show`'s smoke captures in still air and in wind, in Ignition's `sc_blast`; the art judge reads the look. |
| `blast_show_soot_on_things` | Offline: a soot kernel case for a wall, a door, a table and a floor cell, with the paint restored after removal (red today: no soot on built things in Ignition). Live: the paint reads of `sc_blast_show` in `sc_blast`, with a wall read that is seen to fail on a planted no-soot fault (the reading that was COULD NOT LOOK on 2026-12-05). |
| `blast_show_soot_on_pawns` | Offline: a pawn-soot case, laid, worn off, washed by rain (red today: no store). Live: the colonist and animal reads of `sc_blast_show` in `sc_blast`, inside and outside the blast, then after rain. |
| `each_effect_once` | The two measurement scripts of 2026-12-05 made into one census scene on the joint list, `sc_each_effect_once` (red today: blast smoke, floor soot, ash and lung conditions each read doubled). Offline: a census check that each tenant mod declares and that no second producer is registered. |
| `foam_path_through_fire` | Pyrelands' `sc_firefoam_sprayer`, moved, with the job set by a test order and no Pyrelands item (red today: Ignition has no sprayer). Offline: the foam-gate predicate with the switch off in mid-aim and a sleeping carrier (red on today's code, both). |
| `fire_sense` | Pyrelands' `T_SCENARIO_FIRE_NO_FLEE` and `T_SCENARIO_FIRE_DUTY`, moved (red today: Ignition has no such rule). Live: `sc_fire_sense`, moved, on ordinary soil grass. |
| `incoming_fire_from_upwind` | Offline: the edge chooser over every wind angle, a blocked upwind edge and calm (the query exists; red today for a declared prevailing bearing and a real caller). Live: the `RM_IgnitionFixture_BurnQuery` scene of 0.1.0 with the wind turned. |
| `ash_storm` | Offline: the storm rule in the ash kernel (an ash fall in calm and in a hard wind; a roofed control; a reload with buried supplies) (red today: no storm rule). Live: `sc_ash_storm` on an open pad with supplies and a roofed control, started by a real weather. Captures for the look. |
| `fire_start_mark` | Offline: the mark's place and cause from the burn record, through spread, reload and extinction (red today: no mark). Live: `sc_fire_start_mark`, three causes, a capture of the mark and a read of its text. |

Each live scene is kind A. The live plan folds these scenes into the dense scenarios of 0.1.0; it adds no scenario
where an old one can stage the same place.

## Mod Settings

Every switch of 0.1.0 stays. New, each a plain on/off, default on, with no biome in it:

- **Soot** (on things and on pawns). Off: no new soot; soot already laid can still be cleaned.
- **Firefoam path** (automatic foam). Off: the sprayer still works by hand.
- **Fire sense** and **Meal before fire duty** (two switches, as Pyrelands has today).
- **Incoming fires** (off: a declared incoming fire does not start; the declaring mod is told, so it sends no warning).
- **Ash storm** (off: ash still falls as ordinary ash; sweeping still works).
- **Fire-start mark**.

New tuning: **Fire pace**, one slider, default the pace that passed in 0.1.0. With every switch off, vanilla fire, gas
and explosions still play. Blast smoke keeps the **Blast aftermath** switch of 0.1.0.

## Offline simulation: yes or no, and why

**Yes**, in the form that 0.1.0 uses: the shipped kernels against a fake map and clock. The new logic is rules with
many cases and slow live tests: the edge chooser for an incoming fire (wind angle, fuel, blocked edges, calm), the storm
rule (wind strength, roof, depth, reload), soot (laid, worn, washed, restored paint) and the foam gate. Each tenant
mod's declarations run as fixtures against the same kernel code, so a Pyrelands or Explosive Knockback bar about fire is
first checked against Ignition's fire offline.

**No**, for three things: the looks (storm sheets, smoke banks, soot, the mark), which a capture and the art judge
decide; the doubled-effect census, which reads what two loaded mods do to one vanilla method; and the hot wall behind a
real front, which one staged scene decides.

## The pictures to draw

- Storm sheets: windblown ash in long streaks at play zoom, with falling flecks, distinct from Cinderfall and from smoke.
- Smoke banks of a smoke weather: soft banks with thin edges and dense centres, over a whole map.
- Soot on a pawn: one overlay that reads on people and on animals of different sizes.
- Soot on built things and floors: start from the charred paint and the soot tiles that passed in Explosive Knockback;
  the art judge noted that the tiles stop short of their edges and that one tile is grey.
- The fire-start mark: a small scorched marker that reads on ash, soil and floor.
- The firefoam sprayer and its foam keep their approved pictures.

Search for existing regenerated art first. A judge agent that did not make the art reads each picture.

Early look: 0.2.0 (the ash storm burying a yard, smoke banks during a smoke weather, soot on walls and on a colonist,
the fire-start mark, and the Burn against a stone wall)

## Not in this version

- A field burned on purpose. Your words on the card: "we are NOT going to be burning a field intentionally for farming
  at this time. That is not part of this build."
- The air wave of Explosive Knockback. It is Explosive Knockback 0.4.0.
- Anything of FlowWorks: liquid fuel, tar smoke, the tossed flame. FlowWorks takes Ignition in its third version.
- Faction work, and the held biome mods.
- Every other entry of the [next-version list](README.md). None was picked.
