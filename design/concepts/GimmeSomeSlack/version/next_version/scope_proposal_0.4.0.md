# Gimme Some Slack 0.4.0 scope proposal

**His answer (card, about 11:35 PM PST 2026-12-05, ledger `OWNER:1796542560437770675`):** to "How should these be split
into versions?" for the five things he asked for at his walk of 0.3.0, he picked **All five in one version** (*"Why: 'Cut
the power, George!' belongs with the shock design. One version holds everything. Costs: it cannot pass until FlowWorks
gives liquids a conductivity, so the wire fix also waits for FlowWorks' third version."*). The same card is stamped on this
item as `OWNER:1796542766556515062`. The Conductor's brief named `OWNER:1796542563365057517`; that event is the card's fourth
question (Pyrelands), so `VERSION.json` cites the third question's event.
**Opened 2026-12-06:** 0.4.0 (MINOR), with twelve bars locked and three bars that wait for your taste answers below
(`../VERSION.json`).

## Your decisions

Three taste choices in the zap design. The twelve other bars are locked and the build can start without these answers.
Each answer adds one bar.

- **Does a shock floor zap your own colonists too?** I recommend **yes**. Your colonists walk round a live floor
  when they can. To cross it, you flip a power switch. This is crude, and it uses the switches that you liked on the
  walk. The other answer (the floor never zaps a colonist) is the slick kind of invention that you said to avoid.
- **Can a zapped wild animal turn on people?** I recommend **yes, sometimes**. When a wild animal wakes from a zap, it
  can go manhunter. A tame animal only runs off in a panic for a short time. Then a shock floor can make things worse
  as well as better. A switch in Mod Settings turns this off.
- **What does a zap do to a mechanoid or a droid?** I recommend **stun only**. The machine stops for a short time, with
  the blue sparks of an EMP hit. It takes no damage. Repeated zaps stun it for less time, by vanilla's EMP adaptation.
  The other answer: stun and a small burn on the part that touched. With stun only, a shock floor slows mechs and does
  not grind them down.

**What the card cost said, and why it does not hold.** The card said that 0.4.0 "cannot pass until FlowWorks gives
liquids a conductivity". It can pass sooner. By the rule for a need that crosses two mods, Gimme Some Slack is the
acting mod (the zap is its code), so it owns a small conductivity contract with a default. The game already marks water
terrain as water and marks whether a terrain puts out fire. Vanilla fresh water, vanilla sea (declared strong by Gimme
Some Slack's own patch), and non-conducting spilled fuel (plus offline fixture terrains declaring none) decide every
liquid bar of 0.4.0 on the small list, with no FlowWorks. FlowWorks declares each of its liquids against the contract
at its own next version (after 0.2.0). Until then, a FlowWorks liquid terrain takes the default: water-tagged terrains
that extinguish fire conduct like water, and burnable oil or tar terrains (`extinguishesFire` false) conduct none. So
the wire fixes do not wait for FlowWorks. FlowWorks gets one entry
(`design/concepts/FlowWorks/version/next_version/README.md`, "Conductivity contract: what FlowWorks declares and where").

## The version in a few lines

You order a colonist to safely retract the broken wires of any pole, and every wire job takes a colonist and time.
You lay a crude shock floor of live cable ends that zaps what crosses it. A zap does what the body it hits makes
sense of. A live wire in water makes the water live as far as the water carries it, and you see the water crackle until
somebody cuts the power.

## Divergent changes

### Safely retract wires (his ask 1)

- **IN.** A pole with broken wire lying round it gets a **Safely retract wires** button. A colonist walks to the pole,
  works for a while, and reels every broken wire of that pole back to it. The wire is coiled, not dropped.
- The retract works when the far pole stands too far away to re-string, when the far pole is gone, and when the far pole
  flew away on a gravship (the two cases of his walk: station 43, and the poles after the landing).
- The colonist who retracts is not shocked by the wires that he is retracting. Any other live wire shocks him.
- Built already, as an instant act, after his walk: Unlink wire and Unlink all clear the broken wires of a pole whose
  partner is gone (commits `6fba205541f` and `5f050785db2`, 2026-12-01). 0.4.0 gives it its own button and makes it a
  colonist job.
- Medium. It needs a job, a work order on the pole and its exemption from shock. The re-string job is the model.
  No other mod is needed.
- His words, at his walk of 0.3.0: *"a power pole with broken wires should have the colonist right-click action to
  "safely retract wires" back to the pole (simply unlink). If you don't have this, and two poles are too far from each
  other to link, there's no way to fix the dangerous sparking wire."*

### Link, unlink and retract are colonist jobs that take time (his ask 2)

- **IN.** **Link wire** and **Auto-link selected** place a planned wire. The planned wire is drawn faintly between the two
  poles, like a blueprint. A constructor walks to a pole and strings the wire. The wire carries power only when he
  finishes.
- **Unlink wire** and **Unlink all** place an order. A constructor takes the wire down. The wire carries power until he
  finishes.
- The player can cancel a planned wire or an order before the work is done.
- The work takes about as long as it takes to lay conduit along the same length of wire. Construction skill makes it
  faster, as for any construction job.
- Decided for you (Evidence-for-Ask): a pole that links itself when it is built (the auto-link setting) is strung
  as part of its construction, with no second job. The re-string job does not change.
- With the new switch **Wire work is a colonist job** off, link, unlink and retract act at once, as in 0.3.0.
- Medium. Planned links must save and load, and must not carry power. No other mod is needed.
- His words: *"I also think we need to change the "link wires" to a job a colonist must achieve, just like the "safely
  retract" as well as unlink. Laying conduit takes time, so should changing pole wire."*

### A shock floor (his ask 3)

- **IN.** A new building, the **shock floor**: a mat of broken, frayed cable ends that you lay cell by cell, like a floor.
  Each cell carries power, as a conduit does, and joins the grid that it touches.
- While its grid has power, the floor sparks. A creature that steps on it is zapped by the zap rules below. A floor
  with no power (a switch open, the batteries empty, no generator) is dead and still, and zaps nothing.
- Each zap takes a little power from the grid. A floor that zaps often drains the batteries. Cut the power, and the
  floor is safe to cross.
- The floor wears the look of its run (Scrapper, Modern, Futuristic, Industrial), as every other Gimme Some Slack piece
  does. It is crude: scrap cable ends, never a neat electrified grille.
- A pawn knocked out on the floor is not zapped again while it lies there, as on a fallen wire today. The constructor who
  builds or repairs a cell is safe on that cell.
- Electricity research unlocks it. It costs a little more than conduit. No new research project.
- Big. It needs a new building in four looks, its zap, its power draw and its path cost. No other mod is needed.
- Live test: one hostile pawn or one wild animal that walks across the floor. No test stages a raid.
- His words: *"Shocking electrified defenses, essentially a "grid" of broken cable ends you can lay out like a floor to zap
  people passing over it."*

### What a zap does, and to whom (his ask 4: the design pass)

- **IN.** One zap rule for every live wire: a fallen wire, a sparking cord end, a dropped cord from another mod, the
  shock floor and live water. The body that it hits decides the result. The map, the biome and the faction do not
  change it.

| Body | What a zap does |
|---|---|
| A person | Sparks and a crack. The person is thrown back a cell or two off the wire, is knocked out for a short while, and wakes up with a small burn where the wire touched. A person with a weak or damaged heart dies, and the death reads as a heart attack. (Your ruling of 2026-10-08, kept: *"Death should be rare, instead it knocks people out and throws them back a little"*.) |
| An animal up to about the size of a person or a bit larger | The same as a person: thrown back, knocked out and a small burn. A weak heart gives out. |
| A very large animal (an elephant, a thrumbo) | It is not knocked out. It is staggered (stunned for a moment) and gets a small burn. |
| A wild animal, when it wakes or recovers | **Your decision 2.** Recommended: it sometimes goes manhunter. A tame animal runs off in a panic for a short time. |
| A mechanoid or another mechanical body (your colony mechs, hostile mechs, and any droid race that a later mod adds) | It is never knocked out and never has a heart attack. It is stunned like an EMP hit, with the blue sparks. **Your decision 3** says whether the zap also burns it. |
| A pawn already knocked out by a zap, or a corpse | Nothing (kept from today). |

- Today a mechanoid walks over a live wire unharmed, because only a flesh body is shocked. 0.4.0 changes that.
- Every zap shows a spark and plays a crack. A zap of your own pawn or animal sends a message that names who was zapped,
  by what, and what happened to them: knocked out, staggered, stunned, or the heart gave out.
- "Droids": no mod of ours has a droid race today. A later droid race takes the mechanical row through its own race
  flags, and needs no code here.
- Decided for you (Evidence-for-Ask): the burn, and the size limit for "very large", because both follow from your
  2026-10-08 ruling and from "crude". You can change either at the walk.
- Medium. One shared rule replaces the flesh-only shock in `RM_FallenWireShock.cs`. Vanilla stun, EMP and manhunter states
  carry the effects. No other mod is needed.
- His words: *"better determination of what "zapping" does to you. Who gets stunned? Hurt? Manhunter/psychotic/enraged?
  Animals, droids, mechanoids, humanoids. None of these should be slick, these are crude inventions as part of GSS. Do a
  design pass to expand this idea out to add more fun."*

### A live wire in a conductive liquid zaps at a distance (his ask 5)

- **IN.** A live wire end that lies in a liquid makes the liquid live: the cells of that liquid that are joined to the
  wire, out to a reach. A pawn that stands anywhere in the live liquid is zapped by the zap rules, but it never
  touched the wire.
- The reach comes from the liquid. Salt water carries a zap farther than fresh water. A liquid that does not conduct (a
  fuel or an oil) carries none. In that liquid, a live wire can still light it, as today.
- **You see it.** Live liquid crackles with small sparks and a faint blue flicker across its whole reach. Its cells
  say "Electrified: live wire at ..." when you look at them. The first time a pool goes live on your map, a message
  points at the wire. Your colonists walk round live liquid when they can.
- **Cut the power, George!** When the wire's power is cut (a switch open, the wire retracted, the grid dead), the
  crackle stops after a moment, and no pawn in that liquid is zapped any more.
- Any live wire end can do it: a fallen wire, a sparking floor-cord end, a dropped cord, a shock floor under liquid.
- The conductivity contract (Gimme Some Slack owns it; the rule for a need that crosses two mods):
  - A small declaration (`DefModExtension` on `TerrainDef`) that a terrain can carry: its conductivity, one of four
    classes: none, weak, like water, strong.
  - Default: a terrain that the game marks as water (`IsWater`) and that extinguishes fire conducts like water. Any
    other terrain, including a non-water terrain or a burnable liquid terrain (`extinguishesFire` false, such as
    FlowWorks oil or tar before FlowWorks declares), does not conduct.
  - Gimme Some Slack declares the vanilla sea terrains strong in its own patch. The defNames are read from the defs at
    build time.
  - FlowWorks declares each of its own liquids in its own defs, at its next version (after 0.2.0).
  - A census check that Gimme Some Slack owns, on a list with both mods, is red for a FlowWorks liquid terrain with no
    declaration, for a value outside the four classes, and for a terrain whose class differs from its liquid's own
    value. The census is the exit check of FlowWorks' version. It decides no bar of Gimme Some Slack 0.4.0.
- Big. A reach fill over liquid cells, refreshed with the existing contact sweep, a crackle that draws only the live
  cells in view, and a contract with a fixture. With FlowWorks absent, it runs on vanilla water. Nothing of FlowWorks
  0.2.0 changes.
- His words: *"connection with FlowWorks: make sure all flowworks fluids have Conductivity as a property alongside their
  color, viscosity, mass, opacity. Then ensure leaving a live wire sitting in conductive liquid can zap at a distance, and
  that this is displayed. Cut the power, George!"*

## The conversion: Ignition

The mod's own spark is a fire source, and its wire sway is a wind reader. Ignition 0.1.0 (passed) publishes both
contracts (`design/concepts/Ignition/contracts.md`). With Ignition absent, the mod behaves as in 0.3.0.

- **The spark goes through Ignition's ignition law. No new bar.** When Ignition is loaded, a live wire's attempt to light
  fuel is submitted to Ignition as a fire attempt with the wire as its source and the cause "live wire". The
  attempt uses a soft lookup by name, the same way that the mod finds FlowWorks' liquid fire today.
  - Fact: the vanilla fuel route already meets Ignition's brakes today. The reason is that Ignition patches vanilla's
    `FireUtility.TryStartFireIn`, which `RM_FallenWireShock.IgniteAt` calls.
  - What changes: the FlowWorks liquid route goes through Ignition as well, and a fire that a wire lit carries its cause.
  - The player sees the same thing as before: a live wire lights fuel. So the existing bar `live_wire_lights_fuel`
    keeps its words, and its check gains a case with a fixture of Ignition's entry point. Ignition's own census for
    the ignition law reads the declaration.
- **The sway reads Ignition's wind. One bar.** Today the Gust sway leans each wire to one fixed side, with the strength of
  vanilla's wind speed, because vanilla wind has no direction. Ignition's smoke and fire drift with a direction. Without
  this change, a wire that leans one way while the smoke drifts the other way is a visible fault, and Ignition's wind
  census rejects an independent heading. With Ignition loaded, each wire leans the way Ignition's wind blows at its
  span, by how much the wind crosses the span. It hangs still in calm.
- Ignition's own settings govern both. Gimme Some Slack adds no switch for them.
- The live check needs a list with both mods: `small_list.py check-joint GimmeSomeSlack Ignition`.

## Work that adds no bar

Read against the code of 2026-12-06. Each line below still holds; the stale 2026-11-24 fallen-wire polish line was
deleted from `polish.md` because bar `fallen_wire_curves_onto_ground` passed in 0.3.0.

- **The span ribbon on RimWorld 1.7** (polish, 2026-12-04): `RM_MapComponent_Aerial.cs` Ribbon and `AerialMaterials.cs`
  Tiled still run u past 1 under wrapMode Repeat. 1.7 clamps the texture, so a banded span picture would read flat. Cut the
  ribbon where u crosses a whole number, as the cords were cut (`5d1919f666d`). 0.4.0 changes `RM_MapComponent_Aerial.cs`.
- **The live cut end of a non-orange Modern cord** (polish, 2026-12-04): `CordMaterials.cs` ColourSlots still leaves
  FrayLive out, so a blue cord ends in an orange fray. The shock floor uses the same frayed ends, so 0.4.0 changes
  this file. Give each colour its live fray (a picture per colour, or the existing picture tinted).
- **The Industrial pole's painted cable stubs** (polish, 2026-12-04):
  `Textures/RimMandrake/GimmeSomeSlack/Aerial/Styles/Industrial/AerialMast.png` and its `AerialMastTop.png` crop still
  paint a cable off each outer insulator cap. Erase the stubs by `art install`, with a judge. No keep mark is on the
  pole pictures. Then rerun `wire_pole_art.py` and its check.
- **Two of the five close-out findings** (polish, fresh read of `8c13ce0390`, 2026-11-24), in files that 0.4.0 changes:
  - Poles that wait for their auto-link in one tick link as one chain, not in pairs (`RM_MapComponent_Aerial.cs` link
    queue).
  - The ship's stump of a snapped wire lies toward its partner after a ship lands turned (`CompAerialAnchor.cs`
    launchSnapped keeps an unturned map offset).
  - The other three findings name files that 0.4.0 does not change, and stay on the polish list.
- **The derived exercise lists** (polish): `version/exercises.json` entries that list every C# file reached by type names.
  0.4.0 adds rows there, so it replaces the derived lists with hand-read lists.

## Mod Settings

- Every 0.3.0 switch stays, with its default.
- **Wire work is a colonist job**, under Overhead lines. On by default. Off: link, unlink and retract act at once, as
  in 0.3.0.
- **Shock floors**, under Live wires can shock. On by default. Off: the shock floor leaves the build menu, and a floor
  that is already built carries power like a conduit, is drawn dead and zaps nothing.
- **Live wires electrify liquid**, under Live wires can shock. On by default. Off: a liquid carries no zap and shows no
  crackle. A wire in fuel can still light it, under its own switch.
- **Zapped wild animals can turn on you**, under Live wires can shock, if you answer yes to decision 2. On by default.
- **Live wires can shock** off still means that no zap of any kind happens: no zap from a fallen wire, a cord end, a
  floor or a liquid.
- Every switch acts on the current map at once. No switch needs a new map, and no switch names a biome. With every
  switch off, a colony loads and uses vanilla power (the existing bar `every_switch_off_vanilla_power`; its check
  takes in the new switches).
- Each mechanic acts by its conditions: power, a body, a liquid, the wind. None asks for a biome. The conversion list
  has no entry for Gimme Some Slack.

## The bars proposed

Locked now (twelve):

- `retract_broken_wires_job`: The player orders a colonist to safely retract the broken wires of a pole. The colonist
  walks there, works a while, and reels every broken wire of that pole back to it. This works when the far pole is out
  of reach, gone, or flown away. The colonist is not shocked by those wires, and none of them is left on the ground.
- `link_is_colonist_job`: When the player links two poles, a planned wire shows between them. It carries no power until
  a colonist has worked to string it. The player can cancel it before then.
- `unlink_is_colonist_job`: When the player orders a wire down, the wire stays up and carries power until a colonist
  has worked to take it down. The player can cancel the order before then.
- `shock_floor_laid_like_floor`: The player can lay a crude shock floor of broken cable ends cell by cell on a powered
  grid, in the look of its run. It sparks while its grid has power, and lies dead when the power is cut.
- `shock_floor_zaps_crossers`: A hostile or an animal that walks onto a live shock floor is zapped. One that walks onto
  a dead floor is not.
- `zap_reads_the_body`: A zap knocks out a person or an animal of about a person's size and throws it back. A very large
  animal is only staggered. A mechanoid is stunned like an EMP hit and is never knocked out. Only a weak heart dies, as
  a heart attack. The map and the faction never change the result.
- `zap_tells_the_player`: Every zap shows a spark and plays a crack. A zap of the player's own pawn or animal sends a
  message that names who was zapped, by what, and what it did.
- `live_wire_electrifies_liquid`: A live wire end lying in water makes the water joined to it live. A pawn that stands
  in that water some cells from the wire is zapped, though it never touched the wire.
- `electrified_liquid_shown_and_cut`: The player sees live water crackle over its whole reach and can read which wire
  makes it live. When the wire's power is cut, the crackle stops and nobody in that water is zapped any more.
- `liquid_conducts_by_its_nature`: Salt water carries a zap farther than fresh water. A liquid that does not conduct
  carries none.
- `wires_lean_with_ignition_wind`: With Ignition loaded, overhead wires lean the way its wind blows smoke and fire, and
  hang still in calm. Without Ignition they keep their own sway.
- `new_switches_plain_default_on`: Mod Settings has plain on/off switches, on by default, for wire work as colonist jobs,
  shock floors and electrified liquid. Each switch turned off returns its part to instant wire work, or off, on the
  current map.

Waiting for your taste answers (each one is added by your answer, with `maturation.py lock-bars --add --source
OWNER:<your answer>`):

- `shock_floor_zaps_colonists_too` (decision 1, recommended): The shock floor zaps the player's own colonists too, and
  colonists walk round a live floor when another way exists.
- `zapped_wild_animal_may_turn` (decision 2, recommended): A zapped wild animal sometimes turns manhunter when it
  recovers. A tame one only runs off in a panic, and a switch turns the rage off.
- `zapped_machine_stun_only` or `zapped_machine_burnt` (decision 3): A zapped mechanoid is stunned and takes no damage
  (recommended), or it is stunned and takes a small burn.

Existing bars keep their words. Their checks are touched, and run again when 0.4.0 changes what they read:
`overhead_spans`, `launch_warning_forgets_unlinked_wire` and `rejoined_cut_wire_leaves_ground` (a link or unlink is now a
job), `fallen_wire_shock`, `fallen_wire_shocks_crossers`, `floor_end_shock` and `floor_end_shocks_crossers` (the shared zap
rule), `live_wire_lights_fuel` (the Ignition route), `wire_down_alert` (it clears on a retract too), and
`every_switch_off_vanilla_power`, `settings_switch_cleanly` and `mod_settings` (the new switches).

## Offline simulation

**Yes.** The rules here are tables of cases (bodies, liquids, wire states, job states) that a live scene can sample but
cannot sweep.

- Form: the shipped C# in the mod's SelfTest (`selftest_gimmesomeslack.py`) against a fake map, a fake clock and fake
  bodies.
  - The retract rule: which wires a retract takes, for each case of the far pole (standing, out of reach, gone, on
    another map).
  - The wire-order states: planned, working, done and cancelled. Power flows only on a wire that is up.
  - The zap rule over body class, size, heart and an earlier knock-out, with every faction. The faction must never
    change the result.
  - The shock floor's contacts and power draw on a fake net: live, dead and drained.
  - The liquid reach fill on fake terrain grids, with each conductivity class and mixed pools, each source kind, and the
    power cut.
  - The contract against fixture defs: declared, water with no declaration, other with no declaration, and malformed
    (a named diagnostic, only that declaration skipped).
  - The wire lean against a fake Ignition wind vector.
  - The settings sweep with the new switches.
- The census (`selftest_gss_conductivity_census.py`) reads both mods' defs offline. It is FlowWorks' check at its next
  version.
- Left out, and read live: real pawns on their jobs, the real stun and mental states, the drawn floor and crackle at play
  zoom, real pathing round live floor and water, and Ignition's real wind. Seven scenes read these. The shock-floor
  scene uses one hostile or one animal, never a raid.

## Pictures to draw

- The shock floor in the four looks (Scrapper, Modern, Futuristic, Industrial): a mat of frayed cable ends, crude.
  The dead state is the same picture with no sparks. Live sparks are flecks, not a second picture.
- A live fray picture for each Modern cord colour, or a tinted version of the existing one (work that adds no bar).
- The **Safely retract wires** button icon (a coil being wound back to a pole). Link and unlink keep their icons.
- No new art: the planned wire uses the span picture, faded like a blueprint. The crackle on live liquid uses vanilla
  flecks.
- The Industrial pole pictures without the painted stubs (work that adds no bar).
- Before the art pass: search for existing regenerated art first (`artpipe_state.py find`, the sheets' `.decisions.json`).
  A judge agent that did not make the art checks each picture against the kept pictures of each look.

**Early look: yes.** This version is heavy in visuals. The first in-game visit makes one keeper save with a grid key:
a shock floor patch in each look (live and dead), a planned wire beside a strung one, a pole with broken wires waiting to
be retracted, and a pond with a live wire in it, crackling.
