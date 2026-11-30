# Ignition: the GPT pass, word for word

Side file of `design/pre_design_concepts/ignition.md`, section 4. Item:
`RIMMANDRAKE_EXPLORE_IGNITION_FIRE_SMOKE_GAS_MOD_DIVERGENT_WITH_HIM`.

One pass, run on 2026-11-29 at about 8:01 PM PST with
`python3 src/RimMandrake/Utils/gpt_consult.py --prompt-file <the prompt below> -f design/specs/2026-11-29-smoke-entity/census.md --lockdown`
(no tools and no web; the tool's default model and effort). GPT did not see the ideas of the concept file. Nothing
below is edited. The text is GPT's, not the owner's and not a decision.

## The prompt

    You are an inventive game designer and an expert RimWorld 1.6 modder (C#, Harmony, defs). Answer from your own
    imagination and knowledge; do not search the repo and do not run tools. This is an idea pass, not a review.
    
    THE GAME. A RimWorld 1.6 mod suite (all five DLC assumed) on one hand-made, tidally locked desert planet: a scavenger
    clan, hot dayside, a permanent terminator, a frozen nightside. The suite already has (as separate mods): a liquids mod
    (FlowWorks: dug canals, pits, tar/oil/chemfuel/water that flow, burn on a travelling front, hoses, pumps, sprinklers,
    buckets that douse fire, a "toss a flame" order); a savanna biome that burns on a cycle (Pyrelands: ash laid on the
    Odyssey sand grid, ash fall weathers, black rain, a wind-carried grass fire line, a fire-hawk that carries burning twigs,
    scorch-fruit that opens only in fire, a firefoam sprayer, a "choking smoke" weather that gives a lung hediff but shows
    nothing on screen); an explosion mod (Explosive Knockback: blasts throw pawns and items and draw a dark smoke column that
    does nothing); a moving-sand engine (Moving Dunes: wind-driven drift that buries loose items and returns them); a planned
    Direct Sun heat model; a shared "unroofed pawns take a hediff while this sky lasts" exposure engine; natural gas vents
    and geysers (tox gas, rot stink, blind smoke); a gas-forest biome with flammable vent gas on its own grid.
    
    THE OWNER'S WORDS (2026-11-29), verbatim:
    "Ok. I suspect the right answer is a new mod called fire smoke and gas. It would take up all the ash work, footprints,
    flammable gasses, smoke plumes, global smoke conditions, health effects, gas plumes from the green geysers, custom fire
    behavior. I think it should be called Ignition. It can hold the "toss in flame" action currently held by FlowWorks for
    tar. Please look through all related concepts we've mentioned in our current plans plus mentioned needs already found by
    your scan and expand/improve them. Do a great Fable level expansion design pass to make a really spectacular mod, then
    consider deeply how it would interact with our other mods to make sure our boundaries are sensibly drawn. If some items
    should stay with existing mods that's ok. Let's do that trade space together. Come up with many different options to
    explore. Not yet a formal designer pass; this is an earlier co-creation divergent process. Be inventive and inspirational
    and exciting with me. Then we will neck things down and decide our next plans."
    
    Earlier he said: burning tar "should also make horrible smoke ... that should blow with the wind ... gas flows in the air
    with and without wind, sealed in rooms, and the effects they have"; "Terrain fires should as well, with smoke plumes you
    don't want to breathe. Ambient smoke enters the screen during events like Choking smoke"; "I'd also like to watch an ash
    storm bury everything like snow"; fire "should expand rather than contract on its own in the direction of the wind".
    
    HOUSE RULES. (1) A mechanic works by physical conditions (fire, wind, roof, water, heat), never by which biome it is in.
    (2) A visible effect that implies harm must really harm; decoration is free. (3) Every spreading mechanic needs an
    in-world brake the player can fight. (4) No programmatic world generation. (5) No faction work yet (mark an idea that
    needs factions "waits for faction work"). (6) No Star Wars IP names; invented names only. (7) Performance matters: maps
    up to 400 x 400, hundreds of fires at once.
    
    ENGINE FACTS, measured from the decompiled 1.6 source (the attached census file has more):
    - Verse.GasGrid: one uint per cell, four gases of one byte each (BlindSmoke, ToxGas, RotStink, DeadlifeDust); no free
      byte. BlindSmoke never diffuses, only dissipates. Walls and closed doors block gas. Nothing reads wind.
    - WindManager has a speed only (0.04 to 2); 1.6 has no wind direction.
    - Fire: fireSize 0.1 to 1.75; grows 0.00055 x flammability per tick; spreads when size > 1 (80% to one of 8 neighbours,
      else throws a Spark projectile 2-3 cells); throws a Smoke fleck only while the map has fewer than 15 fires; pushes
      heat 160 x size per 150 ticks; rain puts it out; burns a floor in 7500 ticks.
    - A GameCondition or WeatherDef can draw SkyOverlay layers over the whole map; Odyssey has a sand grid (0..1 depth per
      cell) that vanilla weather lays like snow, and ThingDef.hideAtSnowOrSandDepth.
    
    THE ASK. Give me your TWENTY most exciting ideas for Ignition, a mod of fire, smoke, gas, ash and wind. Range from modest
    to wild. Favour ideas that make stories a player would tell a friend, that create decisions, and that connect fire, smoke,
    gas, ash and wind to each other and to liquids, blasts, heat and burial. For each idea, in at most 6 lines: a name; what
    the player sees and does; why it is fun or meaningful; rough size (small / medium / large) with one line of basis; what
    it needs from the engine; its main risk. Then, in at most 25 lines total: (a) the engine architecture you would explore
    first for the air, the fire and the ash on a 400 x 400 map, and how it fails; (b) the three boundary cuts between
    Ignition and the liquids, savanna, explosion, dune and heat mods that you would worry about most. Plain text, no preamble.

## The answer

    1. THE BLACK RIVER
    See/do: Burning tar pours a black river of smoke through your workshop door; shut it, evacuate upwind, or extinguish the source.
    Meaning: Your defensive moat saves the gate and poisons the hospital. Choosing where to burn becomes as important as choosing what.
    Size: Medium — emission profiles, drifting concentrations, exposure and readable plume art.
    Engine: Liquid combustion reports consumed fuel; Ignition produces smoke, carries it through openings and applies one shared lung dose.
    Risk: Tall plume art can misrepresent breathing danger; ground-level thickness must clearly show where the harmful air actually is.
    
    2. THE WIND COMB
    See/do: Grass fires grow long teeth downwind, leaving ragged black ground behind; cut fuel strips, wet the leading edge or burn a counterfire.
    Meaning: Fire becomes a moving opponent with a flank, a head and an exhausted rear. A desperate counterburn can save an orchard.
    Size: Large — replaces the important spread decisions while preserving ordinary fire damage.
    Engine: Fuel, moisture, wind bearing and nearby heat bias spread; consumed fuel and wet ground stop it.
    Risk: Wind must bias expansion without guaranteeing it; otherwise every strong breeze becomes a scripted map wipe.
    
    3. THE GREEN FUSE
    See/do: A vent exhales a luminous, flammable cloud; ignite its edge deliberately, or cap the vent before a wandering flame reaches it.
    Meaning: “The forest caught fire” becomes “the air between the trees caught fire.” A controlled burn can spend tomorrow’s danger today.
    Size: Large — combustible mixtures, reaction fronts and vent integration.
    Engine: Fuel-gas concentration, ventilation and ignition thresholds; combustion consumes gas and can leave toxic products.
    Risk: Every concentration must not explode: lean mixtures fail, rich mixtures need dilution, and open-air flash fires differ from confined blasts.
    
    4. THE HUNGRY DOOR
    See/do: A sealed burning room goes quiet while smoke leaks around its door; opening it feeds a sudden flame surge. Vent remotely or cool it first.
    Meaning: The rescuer pauses with a hand on the latch. Familiar architecture becomes a dangerous, understandable machine.
    Size: Large — an optional room-combustion model with strong warnings.
    Engine: A coarse room oxygen budget, hot unburnt vapour and opening events; starvation suppresses flame until fresh air arrives.
    Risk: Surprise deaths and room-topology churn; this needs conspicuous warning signs and must remain a bounded approximation.
    
    5. A FLAME IN THE HAND
    See/do: Toss a burning scrap onto tar, dry grass or vent haze; the ember lands, gutters on wet ground, or starts something terrible.
    Meaning: One humble scavenger action becomes harvesting tool, emergency counterburn and spectacular mistake.
    Size: Small — one resource-consuming job, projectile and ignition query.
    Engine: Ignition owns the order and landing attempt; fuel providers declare whether the landing cell can catch.
    Risk: Free, perfectly accurate ignition would trivialize fuel weapons; give the throw a short range, material cost and interruptible preparation.
    
    6. CINDER ARCHIPELAGO
    See/do: A great burn launches glowing cinders over your firebreak; patrol downwind roofs, soak landing grounds and catch new spot fires early.
    Meaning: The colony wins the main firefight, then discovers three tiny fires behind it. A roof sprinkler suddenly feels heroic.
    Size: Medium — budgeted ember transport and landing checks.
    Engine: Shared wind, bounded ember lifetimes, roof/material rules and moisture; most embers cool without igniting anything.
    Risk: Random remote ignitions feel unfair unless players can see the cinder stream and understand its limited reach.
    
    7. THE HORIZON WALKS IN
    See/do: A brown smoke bank enters from the map edge, swallows landmarks and reaches open doorways; close the settlement and start filtered ventilation.
    Meaning: Choking Smoke becomes an approaching event you can prepare for, with sheltered pockets and dangerous errands.
    Size: Medium — weather-driven boundary supply, overlays and shelter behaviour.
    Engine: Weather feeds an outdoor air reservoir; local concentrations govern exposure and ingress, replacing the duplicate sky-only smoke dose.
    Risk: A screen overlay can imply smoke inside a clean room; presentation must distinguish the distant pall from local breathing conditions.
    
    8. THE TURN BELL
    See/do: Streamers, chimney lean and a crude vane show a coming wind shift; ring an alarm, recall workers and abandon the wrong side of a burn.
    Meaning: “We had it contained until the wind turned” becomes a story with a visible warning and a chance to act.
    Size: Small — shared bearing, indicators and alerts.
    Engine: Ignition supplies the missing wind direction, with gradual changes and readable gusts; other engines consume the same bearing.
    Risk: Exact forecasts remove uncertainty, while untelegraphed reversals punish planning; signal the trend without promising every gust.
    
    9. THE BLAST TAKES A BREATH
    See/do: A blast punches a temporary clear pocket through smoke, drives a dirty ring outward and tears open a wall into trapped gas.
    Meaning: The explosion saves one pawn’s lungs and exposes another. Demolition becomes an improvised ventilation tool.
    Size: Medium — bounded air impulses and blast-product declarations.
    Engine: Explosive Knockback supplies one blast event; Ignition redistributes existing air and adds only declared combustion products.
    Risk: A pressure effect must not delete gas or manufacture fuel; confinement and impulse strength need strict limits.
    
    10. THE WHITE WALL
    See/do: Water hits fiercely hot material and raises a rolling steam wall; stop the feed, retreat or open a safe escape route for the vapour.
    Meaning: Your bucket puts out the flame but makes the doorway scalding. On cold ground, the wall collapses into wet, cooling mist.
    Size: Large — temperature-bearing steam, condensation and liquid exchange.
    Engine: FlowWorks supplies evaporated water; Ignition transports vapour and requests heat exchange from the shared thermal model.
    Risk: Decorative river steam must remain visibly different from dangerous hot steam; whiteness alone cannot mean “scalding.”
    
    11. WRITE A FIREBREAK
    See/do: Hose a wet crescent through grass, lay foam across a doorway, or keep one narrow evacuation lane damp while the rest burns.
    Meaning: Firefighting becomes drawing temporary safe geography. You spend water buying minutes, then choose where those minutes matter.
    Size: Medium — persistent wetness and suppressant effects.
    Engine: FlowWorks delivers water or foam; Ignition reads moisture, cooling and suppressant coverage when evaluating combustion.
    Risk: One universal extinguisher would flatten the system; water, foam and dry barriers should suit different fuels, with clear limitations.
    
    12. BLACK RAIN
    See/do: Rain strips soot from the air, streaks walls and washes dirty runoff toward your cistern; divert the first flush or isolate clean storage.
    Meaning: The sky finally clears, and the colony’s water becomes the next emergency.
    Size: Large — airborne washout, deposited residue and optional water-quality integration.
    Engine: Only washable species settle into runoff; FlowWorks owns the resulting liquid and contaminant inventory.
    Risk: Invisible contamination becomes bookkeeping; show stained inflows, readable water condition and practical settling or filtration.
    
    13. THE ASH TIDE
    See/do: Ash piles against walls, swallows dropped tools and narrows paths; dig lanes, place windbreaks and excavate supplies before the next surge.
    Meaning: Your colony remains standing while its usable landscape disappears. Yesterday’s courtyard becomes tomorrow’s excavation.
    Size: Medium — ash material integration with the existing drift and burial engine.
    Engine: Ignition supplies ash and its properties; Moving Dunes transports deposits, buries loose things and returns them.
    Risk: “Buries everything” can become inaccessible clutter; reserve entombed buildings for a later option and keep buried supplies discoverable.
    
    14. THE ASH REMEMBERS
    See/do: Footprints cross fresh ash toward a missing pawn; wheel tracks expose a buried route, until wind softens them and another fall erases them.
    Meaning: Ash becomes evidence. You can reconstruct a failed rescue or follow an animal to shelter without a quest marker.
    Size: Small — transient surface marks with limited gameplay queries.
    Engine: Footfalls disturb the shared surface deposit; wind, deposition and traffic age the marks using a capped stamp cache.
    Risk: Tracking every step would bloat saves and rendering; retain recent, useful trails rather than permanent forensic history.
    
    15. SLEEPER FIRES
    See/do: An ash-covered fuel bed seems dead, then exhales thin smoke and heat; wet it deeply, uncover it cautiously or trench around it.
    Meaning: The colony celebrates too early. A careful pawn finds the warm patch that would have reignited beside the stockpile.
    Size: Medium — smouldering states and ash insulation.
    Engine: Residual fuel, limited air access, moisture and retained heat; complete oxygen exclusion extinguishes combustion rather than sustaining magic underground fire.
    Risk: Hidden hazards need discoverable smoke wisps, warmth and inspection tools; digging must not trigger arbitrary explosions.
    
    16. THE LAST CLEAN ROOM
    See/do: Build a refuge with sealed doors, replaceable filters and powered—or hand-cranked—air exchange; keep patients inside while rescuers rotate outside.
    Meaning: During a smoke siege, the most valuable room holds clean air. Filter shortages create hard, intimate choices.
    Size: Medium — filtration buildings, exposure protection and refuge-aware jobs.
    Engine: Filters remove specific pollutants from actual air; ventilation exchanges it, and any oxygen model treats oxygen supply separately.
    Risk: Masks and filters must not solve oxygen starvation or every gas; distinguish particle protection, chemical protection and fresh-air supply.
    
    17. THE SOOT ORCHARD
    See/do: Arrange sacrificial baffles and collectors downwind of a controlled burn; harvest useful soot, then clean the filters before they clog or ignite.
    Meaning: The clan makes industry from a hazard. A profitable smoke corridor demands space that could have housed people or crops.
    Size: Medium — capture devices, a residue resource and maintenance.
    Engine: Collectors remove real particulate mass; yield follows declared fuel products, with finite storage and cooling.
    Risk: Smoke farming could reward absurd pollution loops; useful residue must come from consumed material and pay for its handling.
    
    18. THE SHADOW YOU MADE
    See/do: A sustained plume dims direct sunlight over exposed work areas; move the burn to cool a hot yard, then watch crops and solar output suffer.
    Meaning: Your own fire briefly becomes shelter from the dayside sun, at the cost of fuel, dirty lungs and lost light.
    Size: Large — spatial smoke opacity connected to sunlight.
    Engine: Ignition exposes atmospheric attenuation; Direct Sun retains ownership of sun geometry and heat calculation.
    Risk: A smoke plume must not lengthen geometric shadows or cool every roofed room; the coupling needs location, height assumptions and strict bounds.
    
    19. THE EMPTY TANK
    See/do: A drained fuel store still breathes vapour; ventilate and test it before cutting, or watch a spark chase fumes into the adjoining workshop.
    Meaning: “Empty” stops meaning “safe.” Scavenging gains a tense preparation step with a visible payoff.
    Size: Medium — volatile-liquid emission profiles and trapped vapour.
    Engine: FlowWorks owns residual liquid and evaporation loss; Ignition owns vapour movement, concentration and ignition.
    Risk: Routine hauling must not become mandatory micromanagement; reserve serious vapour hazards for suitably volatile fuels and poorly ventilated spaces.
    
    20. THE BREATHING INFERNO
    See/do: A vast fire draws low smoke inward while its hot plume climbs, lifting cinders above the perimeter; split its fuel bed or drown its hottest core.
    Meaning: The wind stops being merely weather: the disaster begins making its own local circulation.
    Size: Large — the wild option, built only after ordinary fire and air behave convincingly.
    Engine: Aggregated heat sources create capped local inflow and uplift over the shared prevailing wind; fuel exhaustion breaks the circulation.
    Risk: Full fluid simulation would devour the budget and make behaviour unreadable; use a few bounded influence fields with visible limits.
    
    Air: First explore an Ignition MapComponent with chunk-allocated concentration arrays, active-cell frontiers and conservative neighbour flux; no gas Thing per cell.
    Air: Use diffusion in calm air, directional transport outdoors, and cached wall/door permeability. A roof blocks sky supply; it does not seal an open doorway.
    Air: Keep breathing-height concentration separate from a coarse lofted plume reservoir; buoyancy, fallout and venting exchange material under explicit rules.
    Wind: Read vanilla speed; supply one saved, deterministic bearing for the suite. Start with prevailing wind before adding local fire drafts.
    Vanilla gases: Preserve all four packed channels. Use explicit adapters with one transport authority per adopted species; retain vanilla effects and special DeadlifeDust behaviour.
    Weather: Feed ambient smoke through exposed outdoor cells and reservoirs; local air determines breathing dose. Keep unrelated environmental exposures in their existing engine.
    Rendering: Build dirty section meshes and aggregate rising plumes by source clusters; budget cosmetic detail independently from harmful concentration.
    Air failure: Chunk seams, stale doors, numeric diffusion and duplicate vanilla updates can leak or destroy gas. Test conservation and room breaches before adding species.
    Fire: Keep vanilla Fire as the damage/presentation anchor; explore narrow Harmony hooks for spread, emission and selected growth rules, with def-driven fuel profiles.
    Fire: Schedule spread and ember work across active fronts; consume finite fuel, respect moisture and emit from actual combustion. Avoid every-fire neighbourhood scans every tick.
    Fire failure: Liquid fronts and vanilla Fire can burn one fuel twice. Require one combustion owner per source and exactly one products report.
    Ash: Let Ignition own ash production, airborne fallout and ash properties; let Moving Dunes own surface transport, total cover depth and burial.
    Ash: Explore a shared material ledger beside the Odyssey depth grid so ash and sand coexist per cell; footprints and drawing read that ledger without biome switches.
    Ash failure: Two writers or two renderers create phantom depth and double burial. Mixed deposits and existing saves need an explicit migration strategy.
    Budget: On 400 x 400, profile dense-map worst cases as well as empty maps; amortize transport, reactions, pawn sampling and mesh rebuilds separately.
    Budget failure: Active regions can become the whole map. Reduce cosmetic detail first; never silently freeze hazardous air or let delayed reactions accumulate into a surprise burst.
    Boundary cut 1 — combustion versus fuel: Ignition owns ignition attempts, spread policy and combustion products; FlowWorks owns liquid inventory and flow; Pyrelands owns plants, fire-hawks, scorch-fruit and burn-cycle content.
    Concern: Existing liquid fire fronts and Pyrelands fire lines need delegation contracts, so one authority decides each spread and each unit of fuel is consumed once.
    Boundary cut 2 — air versus forcing: Ignition owns air, wind and exposure; Explosive Knockback owns blast impulses and thrown objects; Direct Sun owns solar geometry and thermal response.
    Concern: A blast supplies one impulse/product event, and smoke supplies attenuation. Neither gets a second smoke simulation, shadow adjustment or duplicate heat contribution.
    Boundary cut 3 — ash versus ground: Ignition owns ash identity and airborne behaviour; Moving Dunes owns drift, burial and excavation; Pyrelands owns its weather selection and ecological responses.
    Concern: Generalize ash mechanically without replacing Pyrelands’ identity or duplicating its layers; shallow ash can preserve visible grass while genuinely deep deposits support burial everywhere.