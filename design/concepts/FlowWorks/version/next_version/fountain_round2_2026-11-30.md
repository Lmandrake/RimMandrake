# FlowWorks fountain previews, round two (2026-11-30)

## Brief and checks

| Owner’s note | What I will make | How I will check it |
| --- | --- | --- |
| The frozen fountain should look like the winter reference | Ice hanging from stone lips, thick snow on upper surfaces and glazed pools, layered over the three existing sculptures | Check that every winter icicle starts on a stone lip and tapers down, that each design has caps, and that the frozen frame is stationary. Compare the three silhouettes, ice cores and pools with the reference in `sheet_frozen.png`. |
| Chemfuel is lighter and less viscous than water | A thinner stream with earlier breakup, finer drops and greater wind carry | Measure the initial ribbon width, break height along the same arc, typical drop size and wind acceleration. Compare the shapes without color cues in `sheet_chemfuel_water.png`. |
| Improve the flames and keep the combined top flicker | Connected tongues on the arcs and overlapping flames at the crown, with a pale interior, orange body, red tips and reflected light. Preserve tar’s ropes and gobs | Check arc coverage, independent crown flicker, the rendered flame profile and light on nearby stone. Compare both fires against round one in `sheet_fire.png`. |
| Make a tapering V at the front notch | A broad sheet with its shoulders on the notch, narrowing to a falling point for every design and liquid | Check the painted cross-sections at the mouth, midway down and at the end for all twelve combinations in `sheet_outlet.png`. |
| Show draw from a trickle to a huge pump, with a player-set maximum head | A supply ladder and a paired huge-pump case with its vertical head capped. Give the cairn a relief jet at high supply | Measure the height response on all three designs and enforce the chosen cap on the launched jet and its spray. Compare all three rows in `sheet_supply.png`. |
| Keep the top of tar and all other effects inside the picture | A stable camera per loop that includes the tallest and widest visible effects | Check bounds throughout the tall, wide and smoky loops, and compare with an independently padded render. Inspect the fire, supply and wind sheets for room at their edges. |
| Repair gaps and spray that disappears at the top | A ribbon that reaches the breakup point, with spray inheriting its motion and becoming lighter on the way down | Check positions and velocities across breakup and measure visible descending spray. Inspect the handoff at the crest and the tail on `sheet_wind.png`. |
| Make wind a readable gauge well into storms | Six eastward wind levels from calm to a storm that carries spray several cells and takes both arcs off their targets | Measure downwind displacement and off-basin trajectories at the storm end, and compare every adjacent level in `sheet_wind.png`. |

The close look remains 256 px/cell. The true-scale panels use 64 px/cell with a vanilla human. The original stone art and the painterly treatment of water, mucus and tar carry through.

## What changed

- **Winter.** Each sculpture has its own snow caps and gravity-hung icicles fitted to the stone. The icicles range from short teeth to longer glassy clusters. The pools turn into flat, frosted plates with fine cracks. Freezing retires the moving liquid, including the jets. The reference photo is next to design A for the closest architectural comparison.
- **Chemfuel.** In the preview model, viscosity is 0.012 versus water’s 0.05, relative density is 0.58 versus 1.0, and the full-flow side streams are about one-third thinner. The shorter ribbons shear into finer drops. The monochrome comparison shows that shape difference, and the shared gale shows the extra reach.
- **Fire.** Curled red tips rise out of orange tongues with pale cores. The tongues follow the arcs and cast warm light back onto the nearby surfaces. Each crown tongue flickers on its own phase and the flames overlap at the crown. Chemfuel burns brighter and faster. Burning tar keeps its dark ropes and gobs below the flames and makes a heavier plume.
- **Outlet.** The sheet starts across the notch shoulders and draws into a point as it falls. Water, mucus, tar and chemfuel share the profile and keep their own sheens and splash sizes.
- **Supply.** A and B throw higher as the flow increases. C wells and cascades at normal supply, then opens a relief jet above 1×. `Case.max_head` takes a height in cells above the vertical spout. At 4.5×, the 0.14-cell setting limits the jet while the pump continues to feed the side flows and the outlet. The unbounded 4.5× throw is about 1.03 cells on A, 0.58 on B and 0.46 on C.
- **Framing and wind.** Each preview uses one camera for the whole loop, sized to the union of liquid, flame and smoke bounds. The water’s spray leaves its ribbon with inherited motion and gets extra drag only after breakup. Thin layers of mist carry the eye through the descending tail. At the top wind setting both side arcs miss the basin, and the upper jet’s spray reaches about four cells downwind at the sheet moment.

### Review and what is still weak

All eight new check groups failed on the round-one tools. They pass alongside the existing checks for repeatability, the loop, dry flow, translucent paint, pool paint and still ice. The planted stateful particle pool still trips the repeatability check. The calm tar ribbons above the outlet match round one in position and width at all 720 design ticks. I reviewed every sheet at two moments about a second apart after the paint changes. Those last two reviews left the art as shown.

The finest calm chemfuel drops and the end of the storm tail are faint at 64 px/cell. Calm and breeze are easiest to tell apart in motion, by the tilt of the crown jet and the right arc reaching the rim. In the strongest winds the upwind arc can cross the face of B’s pillar. The offline trajectories have no collision with the sculpture. The ice has more evenly spaced teeth than the reference’s very heavy curtains of ice. At 4×, the arc flames still form a regular chain in places.

## Frame cost

`previews.py bench` measured 240 geometry ticks per case and painted every tenth tick. Quad counts estimate the draw load of a game port and exclude the separate pool pass. The timings are medians for Python geometry and Pillow rasterization. Game frame time is unmeasured.

| Case | Quads, mean / max | Geometry ms | Raster ms |
| --- | ---: | ---: | ---: |
| A, normal water | 236.9 / 255 | 2.04 | 37.73 |
| B, normal water | 142.3 / 153 | 1.52 | 26.56 |
| C, normal water | 139.3 / 151 | 1.07 | 22.79 |
| B, calm chemfuel | 159.1 / 170 | 1.53 | 25.40 |
| B, chemfuel gale | 230.3 / 240 | 1.97 | 86.99 |
| B, calm tar | 82.3 / 91 | 1.41 | 19.20 |
| B, burning chemfuel | 238.6 / 250 | 2.22 | 50.47 |
| B, burning tar | 183.9 / 193 | 2.02 | 45.57 |
| A, frozen | 60.0 / 60 | 0.57 | 34.78 |
| B, frozen | 60.0 / 60 | 0.57 | 32.14 |
| C, frozen | 77.0 / 77 | 0.64 | 37.34 |
| B, strong wind | 203.4 / 213 | 2.18 | 37.09 |
| B, gale | 210.6 / 223 | 2.12 | 54.31 |
| B, storm | 246.7 / 256 | 2.08 | 234.70 |
| A, huge pump | 260.1 / 278 | 2.22 | 37.47 |
| A, huge pump with head limit | 231.0 / 250 | 2.62 | 44.98 |
| B, huge pump | 166.3 / 178 | 1.79 | 41.53 |
| B, huge pump with head limit | 148.7 / 159 | 1.61 | 34.73 |
| C, huge pump | 186.1 / 198 | 1.54 | 26.11 |
| C, huge pump with head limit | 172.3 / 185 | 1.61 | 26.61 |

- **Winter.** A and B use 60 static shapes each and C uses 77. A game port can bake the snow, icicles and glazed pools into one overlay per design and draw it while frozen. The overlay can replace the moving quads for that state.
- **Chemfuel and outlets.** Calm chemfuel adds about 17 quads over calm water on B, mostly due to the earlier breakup and extra drops. It can share the same ribbon and droplet textures. The outlet uses 14 ribbon segments for every design and liquid at full draw, plus splash pieces at its foot. Its taper comes from width along the ribbon.
- **Fire.** Burning chemfuel averages 70 tongues and 9.5 puffs on B. Tar averages 64 tongues and 37.6 puffs. The crown flicker reuses those tongue instances. Reflected light is a second blend pass in the preview. A port could reuse each flame instance in a batch of soft light stamps. Fill and blending overlap will matter most around the crown and basin.
- **Supply and maximum head.** The cap is a limit on launch velocity and adds no draw pass. With the shown cap, the huge pump has shorter flights and averages 29, 18 and 14 fewer quads on A, B and C respectively. C adds a vertical ribbon only when the relief spout opens.
- **Wind and framing.** The two mist ribbons use 28 segments together. B’s average drops rise from about 71 in calm air to 156 in the storm. The storm viewport is 1,700 px wide at 4× versus 384 px for calm B. The preview computes framing once per loop and adds zero quads. A game port can use conservative effect bounds for culling. Long transparent tails are the main drawing cost to measure in play.

## Wind and supply settings

| Eastward wind | Preview force |
| --- | ---: |
| Calm | 0 |
| Breeze | 0.65 |
| Strong | 1.4 |
| Gale | 2.8 |
| Squall | 6 |
| Storm | 16 |

These wind forces are unitless preview values. The fire and air mod will set the real scale. The old strong preview used 1.0.

| Supply | Draw | Maximum head |
| --- | ---: | --- |
| Trickle | 0.15× | Open |
| Half draw | 0.5× | Open |
| Normal draw | 1× | Open |
| Huge pump | 4.5× | Open |
| Huge pump, limited | 4.5× | 0.14 cells, about 9 pixels at true scale |

## Output files

All pictures are generated locally. The sheets use a 4× close view and a 64 px/cell inset beside a vanilla human. Each GIF shows the two scales together. The warm loops run four seconds at 20 fps, and the three frozen GIFs hold their winter picture for four seconds.

| Review | File |
| --- | --- |
| Frozen sculptures and the owner’s reference | `sheet_frozen.png` |
| Burning chemfuel and tar, both rounds | `sheet_fire.png` |
| Every liquid at every outlet | `sheet_outlet.png` |
| Five supply and head settings per design | `sheet_supply.png` |
| Six eastward wind levels | `sheet_wind.png` |
| Water and chemfuel side by side | `sheet_chemfuel_water.png` |
| Timing and quad breakdowns | `bench.json` |

| Animation group | Files |
| --- | --- |
| A, full supply | `A_water_full.gif`, `A_mucus_full.gif`, `A_tar_full.gif`, `A_chemfuel_full.gif` |
| A, alternate supply | `A_water_supply_trickle.gif`, `A_water_supply_half.gif`, `A_water_supply_huge.gif`, `A_water_supply_huge_capped.gif` |
| B, full supply | `B_water_full.gif`, `B_mucus_full.gif`, `B_tar_full.gif`, `B_chemfuel_full.gif` |
| B, alternate supply | `B_water_supply_trickle.gif`, `B_water_supply_half.gif`, `B_water_supply_huge.gif`, `B_water_supply_huge_capped.gif` |
| C, full supply | `C_water_full.gif`, `C_mucus_full.gif`, `C_tar_full.gif`, `C_chemfuel_full.gif` |
| C, alternate supply | `C_water_supply_trickle.gif`, `C_water_supply_half.gif`, `C_water_supply_huge.gif`, `C_water_supply_huge_capped.gif` |
| Winter | `A_water_frozen.gif`, `B_water_frozen.gif`, `C_water_frozen.gif` |
| Fire | `B_chemfuel_lit.gif`, `B_tar_lit.gif` |
| Wind above calm | `B_water_wind_breeze.gif`, `B_water_wind_hard.gif`, `B_water_wind_gale.gif`, `B_water_wind_squall.gif`, `B_water_wind_storm.gif` |
| Chemfuel gale | `B_chemfuel_wind_gale.gif` |

Rebuild with `previews.py gifs --gifs-only`, `previews.py sheets` and `previews.py bench`. Each accepts `--out`. The fire sheet reads the original lossless fire stills for round one. Use `--round-one` if those stills live in a different output directory.
