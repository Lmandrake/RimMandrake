# Ignition's embers

Every fire sheds glowing embers. In calm air they rise and come down in the same cell or a neighbour. Wind puts
more embers in the air and bends their paths. A hotter fire throws more embers, lofts them higher and keeps them
airborne longer. The player reads the fire itself. There is no ember threshold, warning letter or alert.

## How fire travels

The moving edge pushes heat through adjoining fuel. Wind accelerates the head and leaves the flanks and back
slower. That rule stays as it was in the engine proof. Embers carry heat through the air. The same ember that the
player sees can fall on grass across a break and start a second head.

The [kept simulator](../2026-12-01-ignition-engine-proof/sim) gives every burning cell a positive ember rate.
The heat of its fuel, growth of the fire and cooling as it burns out change that rate and the time aloft. Each
ember rises, falls and drifts with the wind it actually flies through. Scatter makes nearby landings possible
even in calm air. At touchdown, the ember's remaining heat and the fuel and dryness in that cell give the chance
of ignition. Stone, bare soil, water and a wet strip cannot light. An ember can keep flying after its source
goes out. A firebreak stops the moving edge. Once the air carries embers across it, keeping the far bank wet or
clear of fuel can still stop those landings from starting a fire.

## What the simulator showed

**MEASURED setup.** `ember_trials.py` uses the engine proof's map, clock, and east-wind grid of 275 bins with
three seeds each. Wind strengths and grass dryness are simulator inputs. Keep the original edge-only spread
classes to compare the same 101 running bins that the proof held. For each defence, keep the proof's readiness
times, crew capacity and two-minute follow-up after that seed's undefended breach. A hold means the same defence
held in every seed that reached the far grass without a defence.

- **Calm grass.** At dryness .7, the corrected vanilla reference reached **.029 / .040 / .033 cells per
  second** east, across the two flanks on average, and west. The edge alone reached **.088 / .088 / .088**, and the edge with
  embers reached **.088 / .090 / .092**. These are median directional reaches divided by elapsed time, from a
  single established ignition on open grass over four simulated minutes. All spread outward on all sides. The
  kept edge already runs much faster than vanilla in calm. Tuning embers cannot slow it. The ember-only
  comparison, with vanilla's fuel residence and the edge removed, reached **.029 / .027 / .029** on the same
  grass. Local embers could take over the calm spread rule. This version of them is rounder and sometimes
  narrower than the vanilla reference. At dryness .6 its head was **.017** against vanilla's **.029**.
- **A crew can hold an ordinary running fire.** At wind 6 and dryness .8 through 1, the wet strip with a
  back-burn held in every seed. Across the original running window it held **36 of 101** bins, compared with
  **101 of 101** with the edge alone. Water crews held none of those same bins across all seeds. Both defences
  failed in every seed in **52** bins, and holds varied by seed in **13**. Holds were concentrated on the
  slow-wind side of each running row. Fully dry grass held at winds **4–9** and **13** with mixed results at
  **10–12**. Both defences always lost in the whole .3 running row at winds **21–24**. In the other running
  rows, those losses started at wind **18** for dryness .4, **17** for .5, **14** for .6, **15** for .7, and
  **14** for .8–1, and continued to the end of each running row.
  Late embers can relight a strip after it drains. Faster fire can also catch grass past a line before the crew
  is ready. Leaving the same strip wet for **15 s** longer raised the count to **46 of 101**. Wetting **five
  cells** instead of three for that longer spell raised it to **67 of 101**.
- **Dry gale.** In the six bins at wind **22–24** and dryness **.9–1**, both scheduled defences lost all
  **18** seeds, and every undefended breach was sampled by **4 s**. Timing alone can defeat a scheduled line.
  In the separate fixture with a permanent **seven-cell** bare break already in place, a real ember lit the
  far grass in all **18** runs at **11.67–22.83 s**. These trials crossed bare strips wider than the wet line
  and the water crew's working strip. The widest crossing in each seed was **9–14 cells**, depending on wind
  and dryness. This shows what can defeat the crews and widths tested here.
- **Break width between calm and gale.** The map reports the narrowest bare strip that held in all three
  trials. Each trial burns its near bank, follows the flights until the fire and embers are gone or the
  **800 s** clock ends, and applies the same landing roll to grass at the far bank. Up to the first spot, a
  flight and the source fire are identical for every positive break width. An installed break confirms both a
  crossing at the measured limit and a hold one cell wider in the dry top-wind example. A one-cell break held
  throughout the calm column. On fully dry grass the holding width was **2, 4, 7, 10 and 15 cells** at winds
  **11, 15, 18, 21 and 24**. Across **514** adjacent pairs, **482** differed by at most one cell and **506** by
  at most two. The largest steps were four cells across dryness **.3 to .4** at winds **22 and 23**, where
  success depended on a few cooler landings. The underlying rates and transport change continuously. The map
  shows the actual whole-cell results, including the uneven steps where spots are rare.

**MEASURED sight and escape.** The rising-wind picture starts at wind 4 and reaches 24 after 5 s, on dry grass
with the seven-cell break. At 1 s there were **14 embers** in the air and the longest track had travelled
**0.5 cells**. At **3, 2 and 1 s** before the first spot there were **347, 368 and 463** airborne, and the
longest tracks had already travelled **16.2, 15.1 and 15.8 cells** along the ground. The last frame before
ignition, one simulator step earlier, showed **530** embers and a **16.5-cell** track. The spot lit at **12.50 s**.
Its own ember flew from the near lip to the far lip. The longest tracks above count all embers still airborne,
including those over the burning bank. Calm scatter stays within the source or its neighbouring cells.

For the walking check, start when a sampled frame first shows at least three airborne tracks that have already
travelled two cells. This is a measurement of the image, never a rule in the simulation. In the pictured run
that frame shows **61** airborne and a **2.5-cell** longest track at **3.17 s**. At the proof's walker speed
of **4.6 cells/s**, the walker covers **nine cells** across the wind and clears the grass at **5.13 s**. All
**18** steady gales and **three** rising gales gave time to clear before the first far-bank ignition. The least
spare time was **9.03 s** in steady wind and **7.37 s** in rising wind. This is a straight walk onto bare ground.
The clock covers fire arrival and walking distance. Smoke dose, reactions and route choice need the live game.

The calmer look and the gale both work with the same ember model. Getting vanilla-like calm spread with the
kept edge is incompatible with changing embers alone. Two changes are worth trying after a live look:

- Retune how much heat the edge carries in calm, smoothly with the wind. Local embers could then supply more of
  that spread. This changes the engine's calm behaviour and needs the fire shape and crew window checked again.
- Let a crew maintain the wet line until the coals fall and cool, or widen it where there is time. The measured
  longer and wider cases show why this helps. It asks more water and work and can still lose to a gale.

Keep this tuning as the offline starting point. The heat, fuel on the far side, size of the fire and crew preparation all affect whether a line holds.

## What the player sees and hears

- **Embers and the crown of sparks.** Draw every airborne ember from its flight state. The low, sparse crown
  becomes fuller as the fire sheds more. Longer glowing arcs show the same wind carrying real embers. A cold
  landing fades and a successful one joins the fire. **ESTIMATE medium build cost** for pooled draw records,
  trajectories, landing effects and saving active flights and their randomness.
- **Smoke and ash.** The plume leans with the same wind and thickens with its source. Airborne ash follows that
  flow and falls out as the air slows. Ash is the visible residue of spent fuel. **ESTIMATE low incremental
  cost** to read wind in the kept plume, and **medium** for a readable ash effect over different terrain and
  light. The strip pictures show simulator smoke. They leave ash for the game.
- **Sound.** A small crackle broadens into a roar and the wind carries it. Mix the sound from burning fuel and
  local wind, in step with what can be seen. **ESTIMATE medium build cost** for loops, spatial mixing and
  checking them indoors and out.

Only the live game can show whether the sparks stay readable at normal zoom, in smoke and daylight, and whether
a player can read them with the fire at the edge of the screen. Watch actual crews, pawn orders, smoke on a
crosswind route, gusts and lulls, and a reload with embers in flight. Confirm the looks and sound agree with
ignitions, and measure the draw and tick cost when several fires burn. The lab already saw up to **862**
embers airborne in a single sampled frame before a far-bank spot across the gale runs.

## Look and reproduce

- `D:\ClaudeWork\rimmandrake\showings\ignition_embers_always_on_20261201\pick_a_four_winds.png`
- `D:\ClaudeWork\rimmandrake\showings\ignition_embers_always_on_20261201\pick_b_break_width.png`
- `D:\ClaudeWork\rimmandrake\showings\ignition_embers_always_on_20261201\pick_c_gale_night.png`

From the simulator folder, run `python3 -m unittest -q`, then
`python3 ember_trials.py /tmp/ignition-embers.json` and
`python3 ember_picks.py "$OUTPUT" /tmp/ignition-embers.json` with the showing directory in `OUTPUT`. The new
checks first failed on the old simulator. They cover seen flights in calm and in a turn, heat and landing fuel,
and a real crossing at the break sweep's predicted limit. Two simulator defects also had failing checks
before their fixes. The calm vanilla reference had dropped the short Spark whenever Ignition spotting was
disabled. It now uses its near-cell and short Spark routes, including the sight line and target flammability,
with projectile arrival still approximated. The lane also used to end on the last extinguished flame, even
when one of its embers could still land and light fuel.

A blind read checked the page, flight and landing code, and all three images. It independently checked the crew
hold counts.
