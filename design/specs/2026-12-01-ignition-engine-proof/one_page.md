# Ignition engine proof

This page records the original engine comparison. See [Ignition's embers](../2026-12-01-ignition-ember-extreme/one_page.md)
for the current ember design and measurements.

Five engine pairings run on the same 250 × 250 map model, scenario clock and smoke scale. The map has dry and green
grass, brush, wood and stone walls, water, wet lines, bare and burned ground, and one roofed barn. Wind strength and
bearing are sampled on the ten-game-tick clock. Kernel arrivals can occur between samples. A bearing of 0° blows east and 90° blows south. Vanilla
`WindManager` has a **0.04–2 base range** before weather and wind-source adjustments. The proof sweeps 0–24 on its
own scalar and uses 6 for strong and 22 for very hard wind. These strengths are labels for the experiment.

## Look at the choices

| Decision | Picture |
| --- | --- |
| Fire front in a 90° wind turn | `D:\ClaudeWork\rimmandrake\showings\ignition_engine_20261201\pick_a_fire_front.png` |
| Plume and its harmful edge under the same strong wind | `D:\ClaudeWork\rimmandrake\showings\ignition_engine_20261201\pick_b_plume.png` |
| Where the two spread rules let a crew hold | `D:\ClaudeWork\rimmandrake\showings\ignition_engine_20261201\pick_c_fightable_windows.png` |

The folder also holds 45 six-frame strips, one for each pairing in calm grass, strong wind, very hard oblique wind,
the turn, the same seven-cell break with and without spotting, a wet line with a back-burn, the open-door barn, and
twenty simultaneous fires. The strips use fixed framing within each scene. The twenty-fire test starts separate.
Large fires can grow past a strip's crop or merge during the run. The plume pick holds the source steady so fire
growth cannot change the comparison. The front pick uses the same visible-edge and hot-fuel colours for both rules.

## Engines

| Pairing | Fire | Smoke |
| --- | --- | --- |
| A. Vanilla Stretched | Wind-biased vanilla rule | One sparse scalar proxy for wind-shifted BlindSmoke |
| B. Field | Same fire as A | Fine local field with blocked walls, open doors and slower roofed losses |
| C. Plumes and Rooms | Same fire as A | Advected grouped emissions and three room layers |
| D. Kernel | Heat travels along an active moving edge | 5 × 5 open-air nodes with the same layered room rule |
| E. Kernel edge + Plumes | Same edge as D | Same plume and room rule as C |

The wind-biased baseline keeps the 1.6 size gate, 150-tick growth batches, size-dependent spread interval,
80/20 near/spark selection, actual radial offsets, target flammability and a sight line for sparks. New fires start
at size 0.1. Scenarios seed established flames at 1.35. Wind only weights the target lottery. The event schedule,
fuel lives and projectile arrival are approximations. The wind-ember experiment adds a separate shared 150-tick clock for burning cells in both rules. It starts at wind 3,
scales the chance with dryness and wind squared, and lengthens travel with wind to challenge the seven-cell
break. The smoke proxy uses vanilla's flat BlindSmoke loss as a reference and supplies the proposed wind shift and a common harm contour. Vanilla BlindSmoke has no lateral
diffusion in `GasGrid.TryDiffuseGases`. `FireWatcher` sums fire sizes plus 0.5 per fire every 426 ticks. Pyrelands
already replaces spread on governed natural ground with a wind carry and gap heal, and applies map-weather smoke
exposure outdoors. Those implementations remain in Pyrelands.

The edge has a low calm speed and adds a continuous wind-projection term on each fuel link. Preheated links retain
credit at a turn. A 6 cells/s cap gives the upper wind range a clear escape constraint. Flank spread also includes
oblique links. Material-specific fuel lives and smoke rates distinguish brief grass from a burning wall. The Field
trades with passable neighbours. Plumes advect in place after emission and use the same density query for drawing and
harm. Hard wind inserts intermediate emissions so a steady plume stays connected. Puffs merge by space and
age above 4,096 live records, preserving smoke mass and centroid while broadening the shape. Air in a roofed room starts at
the ceiling, mixes downward and exchanges through the door. The door is calibrated against one hearth. The graph's
5-cell nodes make a cheap but coarse outdoor comparison. Gas and Field stop at individual walls. The Field also
diffuses around corners. Graph nodes and puffs can carry outdoor smoke across obstacles.

Set Pieces would repeat the same fire rule with a scripted smoke shape. A live fire, a changing door and the crew's
actions drive this comparison. The fine indoor Field under an outdoor plume would require added coupling code with
no clear advantage over room layers for the barn decision. Gas species, ash, chimneys and weather events sit outside
this engine test. The proof uses no oxygen or back-draught.

## Wind × dryness and the fightable window

**MEASURED.** Each spread rule covers all 275 integer-wind and tenth-dryness bins. Dryness is an experimental fuel
input from 0 to 1. Open grass uses a single established ignition and spotting off, with three seeds for the
stochastic baseline. Speed is reach along the bearing divided by elapsed time, stopping at extinction, 48 cells of
head reach or 14,400 ticks. Flank is the mean of both lateral reaches. Dies means extinction by the stop. Creeps is
surviving below 0.65 cells/s, runs is 0.65 to below 4.6, and outruns means at least 4.6. The two thresholds are design
references for crew response and an unencumbered walking colonist.

- **Vanilla-biased fire, A–C.** 101 bins die and 174 creep. No bins run. At dryness 1 the head reaches about
  0.04 cells/s across strong and very hard winds.
- **Kernel edge, D–E.** 50 die, 103 creep, 101 run and 21 outrun. Dry grass starts running at wind 4 and outrunning
  at 16. At dryness .8 those boundaries move to 6 and 21. At .3 it first runs at 21 and never outruns in the sweep.
- **Defence test.** Three seeds per bin. A ten-cell starting front advances down an anchored 18-cell grass lane.
  The protected area starts 27 cells ahead. Six water crew sectors each start with two suppression pulses after
  420 ticks and regain one per 180 ticks. The back-burn lights at tick 300 just upwind of a three-cell wet strip.
  Water drains after 2,220 ticks, enough time for dry Kernel grass to burn out. A separate wet-only control leaves
  that fuel unlit. An undefended control has 48,000 ticks to reach the protected area. Defences get 7,200 ticks
  beyond that seed's control breach. A hold means every pressuring seed held. The back-burn can throw embers
  across its own line. The crew stays in position even in smoke, so the window can shrink in the live game.
- **Spotting on.** The Kernel has 22 reliable hold bins, all in creeping fire. At dryness 1 the back-burn holds at
  wind 0–2 and both lines fail at 3–24. At dryness .3 water holds at 3 and both hold at 4. At 5 both fail, at 6
  holds vary by seed, and at 7–24 both fail. The vanilla-biased baseline gets one reliable hold bin and 198
  both-fail bins. Its long embers can reach the line even where the open-grass test without spotting dies out.
- **Spotting off.** The Kernel holds with at least one defence in 208 bins, including all 101 running bins.
  The same wet strip without the back-burn fails in 92 of those 101 running bins. At dryness 1 the back-burn
  holds through wind 16, then both lines fail at 17–24. At .8 the failure begins at 22, and by .7 the back-burn
  holds through the highest wind. The vanilla-biased controls press the line in 48 bins, concentrated in the
  two driest rows, and both tested lines fail in those bins. The slow baseline eventually finds its way through
  after the short wet interval or among attempted water pulses.
- **Sensitivity.** A 10% change to Kernel pace in either direction changes 13 of 275 spread labels. Bearings of 27°
  and 45° change 20 and 7 labels from east. Eight-neighbour transport still leaves bearing-dependent boundaries.
  Shortening long-ember reach 10% changes 5 Kernel defence labels and 18 baseline labels. No Kernel running bin
  reliably holds with long spotting at either reach. A 10% faster refill changes the water results in one Kernel
  bin and two baseline bins. A 10% slower refill changes none. Spotting dominates crew cadence in this setup.

## Numbers and save state

**MEASURED** dry-grass head / flank / back, in cells per second. Strong plume reach is measured from the downwind
edge of a sustained 3 × 3 source at tick 3,600, with harm defined as relative head-height density ≥ .18.

| Pairing | Calm | Strong 6 | Very hard 22 | Harmful reach at 6 |
| --- | ---: | ---: | ---: | ---: |
| A. Vanilla Stretched | .03 / .04 / .03 | .04 / .03 / .01 | .04 / .03 / .00 | 34 cells |
| B. Field | .03 / .04 / .03 | .04 / .03 / .01 | .04 / .03 / .00 | 13 cells |
| C. Plumes and Rooms | .03 / .04 / .03 | .04 / .03 / .01 | .04 / .03 / .00 | 15 cells |
| D. Kernel | .19 / .19 / .19 | 1.11 / .34 / .09 | 6.00 / 2.13 / .00 | 1 cell |
| E. Kernel edge + Plumes | .19 / .19 / .19 | 1.11 / .34 / .09 | 6.00 / 2.13 / .00 | 15 cells |

**MEASURED** at tick 36,000 in calm, head-height density for open one-hearth / shut one-hearth / open two-hearth
barns. C and E give **.158 / .516 / .317**, and D gives **.113 / .516 / .229**. Roof, head and floor rise in that
order as the room fills. A and B have one layer and return area means of .002 and .010 in all three calm trials.
The means can hide local smoke at the source. Density is a relative exposure input. A safe door capacity here has no proven
time-to-injury meaning in game.

**MEASURED** average distinct cells touched / logical operations per game tick over 2,400 ticks at wind 6. Peak
operations are in parentheses. One large fire starts as a 15-cell-radius brush disk, and the twenty-fire map starts
with 20 separate brush ignitions. Both active cases include 24 hazard queries per 60 ticks. Blocks count once at
their centre for D. A puff advance or index insert adds operations without a cell touch. The counter uses weighted
logical operations and covers the simulator's model, apart from rendering.

| Pairing | Quiet | One large | Twenty fires | ESTIMATE C# average ms/tick, large / twenty |
| --- | ---: | ---: | ---: | ---: |
| A. Vanilla Stretched | 0 / 1 | 30.2 / 510 (25,538) | 13.7 / 174 (21,096) | .005–.051 / .002–.017 |
| B. Field | 0 / 1 | 36.1 / 978 (66,107) | 49.3 / 1,094 (128,448) | .010–.098 / .011–.109 |
| C. Plumes and Rooms | 0 / 1 | 22.8 / 1,079 (82,062) | 2.4 / 336 (43,337) | .011–.108 / .003–.034 |
| D. Kernel | 0 / 1 | 42.2 / 461 (88,212) | 169.8 / 2,078 (134,425) | .005–.046 / .021–.208 |
| E. Kernel edge + Plumes | 0 / 1 | 39.3 / 1,589 (161,260) | 152.0 / 3,645 (429,413) | .016–.159 / .036–.365 |

**MEASURED** average air operations per tick with the same 400 fixed emitters, at strong / very hard wind. Gas
uses **375 / 391**, Field **3,417 / 3,483**, Plumes **1,695 / 2,070**, and the coarse graph **189 / 233**. These
hold the source workload constant. The full-engine costs above include the much greater spread of D and E.

**ESTIMATE.** At 10–100 ns per logical operation, quiet is roughly .00001–.00010 ms/tick for each engine. E's
twenty-fire peak would be 4.3–43 ms if done in one tick. The estimate excludes live Fire, graphics, and job/pathing
work. If A uses vanilla's existing gas sweeps, the two configured passes add up to 2,931 scheduled visits per
active tick on this map. Those base-game visits are outside the sparse proxy counter. At the twenty-fire peak E
reached 15,484 active burn cells and at most 4,048 puffs in the cost case. The cap bounds retained puffs, and
rebuilding the index or merging them can still cause a spike.

Save the wind provider state, fuel changes, wet expiration and exposure/effect state where applicable. For A–C,
retain vanilla Fire records and persist the extra wind/spotting state. A keeps the moved gas with vanilla's gas
state. B keeps one density per cell and kind (62,500 bytes/kind at one byte **ESTIMATE**, before sparse encoding).
For C and E keep each live puff's mass, centre, variance and age plus the room stores and room identity. Rebuild the
puff index on load. D keeps its active outdoor node densities and room stores. D/E also keep each active fuel
cell's residence and each pending heat link's accumulated credit, and restore ember schedules and randomness.
Rebuild event queues and room topology from saved inputs and current map geometry. Live warnings and dose require
per-pawn state that this proof does not model.

## Recommendation

I recommend **E, the Kernel edge with Plumes and Rooms**. The edge makes the turn visible and makes a prepared
defence meaningful against a running fire. The plume stays legible around a smaller harmful core and the room
has a usable one-hearth vent rule. The fine Field is the choice for smoke that navigates individual walls. On the
matched workload it costs more than the plumes, and its single height gives up the roof-down cue. The coarse
graph is cheaper and reduces the harmful range to the edge of the source.

Use the spotting-off window as the starting point for a fightable first release. Long embers as tested here should
be reserved for conditions the player can see and prepare for. The C# design needs bounded puff storage and
staggered air updates, carrying the same density to drawing and hazard queries. Fire things on cells where pawns
fight the edge are the proposed integration point. Vanilla firefighting, `FireWatcher` and mods that look for Fire
need live checks when the hot interior becomes simulator state.

Gemini independently read the page and the simulator. Its findings led to a shared ember cadence, a full defence
follow-up window, corrected breach exchange and puff accounting, a matched air-workload comparison, and consistent
pick labels. Outdoor smoke crossing walls remains a known limitation of plumes and the coarse graph.

## Reproduce

Use commit `a2a3ff63c3` for the figures, scenarios and results on this page.

From the `sim` folder, run `python3 -m unittest -q`. The model and experiment use the standard library. Rendering
uses Pillow. With the showing directory in `OUTPUT`, run `python3 render.py "$OUTPUT"`,
`python3 experiments.py "$OUTPUT/sweep.json"`, `python3 metrics.py "$OUTPUT/metrics.json"` and
`python3 picks.py "$OUTPUT" --sweep "$OUTPUT/sweep.json"`.

## Live checks

The live game alone can show flame lean, glow, smoke height and exposure visibility at the camera zoom, sound, and
how pawns fight, warn, retreat and use masks. Check warning to escape time, indoor shelter against downwind smoke,
mod interoperability and measured tick spikes with rendering and multiple maps. Evaluate the owner's look there.
