# Direct Sun 0.1.0: the plan

Written at stage 3 by run `rm-role-designer-1795885290` (2026-11-28). The bars are in `tree.json`, the scenes and the
showcase set in `scenes.json`, the floor in `floor.json`, the root in `root.md`. This page holds the structure, the
reuse, the order, the risks, the real choice of designs, and the answer on offline simulation. It holds no code.

## structure

Direct Sun has no mod folder of its own. It is one piece inside the composed `mandrake.rm.biomes`:

- the code in `src/RimMandrake/CreatureBehaviors/Source/` (`RM_SunHeatMath.cs`, `RM_SunHeatPatches.cs`,
  `RM_MapComponent_ShadeGrid.cs`, `RM_ShadeGear.cs`, `RM_TreeCrown*.cs`, `RM_ShadeOverlay.cs`, `RM_Gizmo_SunLoad.cs`,
  `RM_MovingShade*.cs`, `RM_ShadeHop.cs`, `RM_ShadePatchGraph.cs`, `RM_GlareBlind.cs`, `RM_AirHeat.cs`, the pinned-sun and
  tidal-glow files) and its rows in `RM_CreatureBehaviorsMod.cs`;
- the shade gear, the decoy tarp and the shade lessons in `src/RimMandrake/EnvironmentalHazards/Defs/`;
- the air-heat conditions in the Forge, Terminal Biomes and Greentide;
- the panel's sun-height factor in Solar Mirrors (`RM_InsolationPatch.cs`), which the light share multiplies.

Where it ships (merged into Baroque Biomes or stand-alone) is his open question (d_merge_or_standalone_open). This
version does no stand-alone work and removes no stand-alone option.

The new work of 0.1.0, as the bars name it:

1. **The mountain layer** (bars `mountain_long_shadow`, `mountain_band_drawn`; rules `R_height_by_depth`,
   `R_mined_mountain_stands`, `R_outcrop_is_rock`, `R_mountain_layer`, `R_drawn_band_one_layer`,
   `R_drawn_reads_grid_sun`). A distance field over the cells under natural mountain roof gives each cell its height;
   a sweep along the sun's direction casts the band into its own layer; the layer joins the cast shade by max and the
   rendered-shadow layer draws it. Built at load and on a roof change.
2. **The light share** (bar `shade_takes_light`; rules `R_light_share`, `R_glow_untouched`,
   `R_tree_never_shades_itself`, `R_mirror_light`). One patch where a plant reads its growth light and one where a
   panel reads its output. The glow grid is never written.
3. **The readouts of both** (bar `shade_readable`): the cause word 'mountain shade' and the inspect lines of a shaded
   plant and panel.
4. **Two rows and three tuning rows** (rule `R_new_rows`), and the two switch-off tickets below.
5. **The scenes' entry points**, in a new proof script `src/RimMandrake/CreatureBehaviors/live_direct_sun_scenes.py`
   (item `RIMMANDRAKE_SCRIPT_DIRECT_SUN_SCENES_EACH_WITH_ITS_FOIL`).

Everything else is built and keeps its code; its bars ask for proof that is missing today (the standing casters, the
moving shade and the shade paths have no proof row).

## the fate of each built part he had not ruled on

Classed by what the player experiences (the first-version rules in `roles/designer.md`). Direct Sun is not a biome, so
the test is the one promise of its root: the sun is felt by its height, and everything solid takes it away by one
geometry, warmth and light together.

- **Moving shade: kept, signature.** A large creature is solid; its lee moving with it is the same geometry. Deleting it
  would make "everything solid casts shade" false for creatures.
- **Sun pathing: kept, signature.** "Colonists ... live by it". Without it an undrafted colonist walks in the sun beside
  shade that it could have used.
- **Standing casters (mast, awning, skeletons): kept, signature.** Written as casters, not gear (`R_casters_not_gear`).
- **Shade lessons: kept, needed by cover.** They are the colony's only route to the parasol and the shade tent today;
  switching them off would leave no cover gear. A plain research route is on the sheet's `later` list.
- **Mirage: not Direct Sun's.** It starts only where a biome's `RM_SunHeatExtension` names a mirage condition, which is
  Stillsand's content (held). No switch-off ticket is written on a held mod's content. Its move to conditions
  (GUIDING_PRINCIPLES entry 1) is Stillsand's next version.
- **Decoy shade tarp: extra, next version, switched off.** Ticket `RIMMANDRAKE_SWITCH_OFF_DECOY_TARP_UNTIL_NEXT_VERSION`.
- **Shade haze: extra, recommended for retiring.** While the Long Shade's smoke runs, `RM_MapComponent_ShadeGrid.Recompute` multiplies the
  shadow length per height by `RM_ShadeHaze.ShadowLengthFactor`: every shadow grows longer by a condition, which
  breaks "a pure function of geometry". Retiring is his or the Conductor's act; until then ticket
  `RIMMANDRAKE_SWITCH_OFF_SMOKE_HAZE_SHADOWS_STAY_GEOMETRY` ships it off. (Stage 0 described it as a visual haze at the
  shade's edge; the record is corrected.)

## three designs for the mountain's height

The only real choice of this version. The bars do not fix it; rule `R_height_by_depth` picks the first.

1. **Depth into the mass (picked).** A cell's height grows with its distance from the nearest cell that is not under
   mountain roof, up to a peak. A massif's core stands taller than a ridge's, so its cast reaches over the edge farther:
   the bulk he asked for comes from the shape alone. The input is the saved roof grid, so the band rebuilds the same
   after a reload. Mining under the roof changes nothing (the roof stays). Cost: one distance transform per roof change.
2. **The roof bands.** Thin rock roof is one height and thick roof a taller one (vanilla writes thick roof above
   elevation 0.798 and thin above 0.728). Cheapest, but a ridge and a massif of the same band cast alike, and a massif
   edged by thin roof casts like a ridge; it misses "longer behind a great massif".
3. **The generator's elevation.** Vanilla's elevation noise would give a true height, but it is not saved: a loaded map
   would need the generator re-run on the map's seed, and a mod that changes generation would change the height. The
   band would not be a pure function of what the player sees on the map.

Design 1 keeps the roof bands as a cross-check (a thick-roof cell should lie deep), not as a second input.

## reuse

- The shade grid and its layers (`RM_MapComponent_ShadeGrid.cs`): the mountain layer joins by max like the crowns.
- The rendered-shadow layer of the greatbole trial (`renderedCrownShadows`): the band is drawn by it.
- The cause word path of the cell readout and the overlay.
- `RM_SunHeatMath.ShadeWithLight`, so Solar Mirrors' light lifts the share (`R_mirror_light`).
- The live tools of `live_direct_sun_angle.py` (`shadegrid_read`, `SunOffsetFor`, `stage_and_read`'s staging), of
  `live_tree_crowns.py` and of `live_shade_spread.py`.
- The C# SelfTest harness of Creature Behaviors (`selftest_sun_heat.py`) and its mutation runner
  (`mutate_creaturebehaviors_fuzz.py`), for the offline checks.

## order

The instruments that `sees` names come first, then the parts, then the whole:

1. Offline: the fake-map cases for the mountain layer (`C_mountain_fake_map`, `C_band_rebuild_equal`) and the
   light-share cases (`C_light_share`), each seen red on a planted fault before the code that passes them.
2. The mountain layer and its readout; then the drawing.
3. The light share and its inspect lines.
4. The two new rows and the two switch-offs; `C_settings_defaults`, `C_no_condition_lengthens`.
5. The scenes, in the order of the showcase set: the mountain scenes, the crops and panels, the interaction scene;
   then the cover and caster scenes; then the readouts, the dash, the paths, the glare; then the settings pass and the
   whole camp.
6. The small list `design/concepts/DirectSun/version/small_list.json` (floor line `test_isolation`) before the first
   in-game visit.

A missing bridge function found while the scenes are built (a read of the rendered-shadow layer, a camera read) is
built in the bridge's C#, test first, with no scene of this mod in C#.

## risks

- **The band floods the map near the terminator.** At a few degrees of sun one unit of height casts about eleven
  cells, and a massif's core is many units tall. He made this his planning case, not a fault
  (d_mountain_reach_geometry). The exploration scene `sc_low_sun_flood` measures the share of open ground in the band,
  to inform the peak and the diffuse-share tuning; it decides no bar.
- **The drawn band and a pinned sky disagree.** The Long Shade pins its drawn sky to a clamp of 2 to 30 degrees while
  the grid uses the planet's E; vanilla's own drawn rock shadow follows the pinned sky. `R_drawn_reads_grid_sun` keeps
  the band on the grid's E; on a tile above the clamp, vanilla's short drawn rock shadow and the band may point at
  different lengths. The capture of `sc_mountain_band_drawn` shows it to the art judge.
- **A wall beside every field.** The light share acts in every lee on every sunlit map, vanilla maps included. A
  player's old fields beside walls grow slower after the update. That is his ruling (d_shade_takes_light); the inspect
  line names the cause so the loss is readable.
- **One version spans member mods** (contradiction `c_pipeline_spans_members`, UNMEASURED). The test table and the
  readiness list must name components in Creature Behaviors, Environmental Hazards, Long Shade, Solar Mirrors and the
  three air-heat biomes. A readiness question for the build stages.
- **Held content.** Stillsand's skeletons and sun-powered tables, and its mirage, are held: no scene stages them;
  the skeleton is read from its def only.
- **The greatbole trial is open.** The band commits to the drawing before he has judged it for trees. He picked the
  band knowing this (d_mountain_drawn_band); his trial's ruling for trees changes nothing here.

## offline simulation

**Yes, for the shade geometry and the light share; no for the rest.**

- **What it covers.** The shipped C# of the shade grid's casts, the new mountain layer and the light-share function,
  run in the Creature Behaviors SelfTest harness against a fake map: a hand-made roof grid (a ridge, a massif, a cliff
  edge, an outcrop under the natural-roof limit, a mined massif, a strip with its roof removed), hand-placed casters
  (wall, rock, mast, tree of each crown factor) and plants with their light needs. The inputs varied: E from 1 to 89
  degrees, the sun's bearing at each octant, the slope and peak of the height model, the diffuse share, lamp glow, a
  mirror's light, each row on and off. The outputs read: band and lee lengths per cell, the cause of each cell, the
  light share of each plant and panel, a rebuild after a save and a reload compared cell by cell.
- **Its form.** The real code against a fake game, not a copy of the logic: the harness compiles the shipped files,
  as it does today for the sun math and the moving-shade bookkeeping. So no live reading is owed to check a copy.
- **Why it pays.** The geometry is physics with many cases (every sun height and bearing against every shape of
  mountain), and a live map gives one shape and one E per load. The fake map reaches the corners: a band at the map
  edge, a mined core, a roof removed mid-band.
- **What it leaves out.** Rendering (the drawn band and the overlay: one capture decides them), the pawn and animal AI
  (the dash and the shade paths: live only), vanilla's plant growth and power code on real things (one live read
  each), and real generated terrain (the live mountain scene).

## the showcase set

1. `mountain_over_the_camp`, the flagship by a delegated pick (CONDUCTOR:1795885910202288514): the new mountain band,
   shade taking light, the felt sun, the fixed sun, the readouts, the walls' lee, the crowns and the dash, together.
2. `cover_and_casters_high_sun`: cover, the standing casters, the moving shade, the shade paths and the glare, under a
   high sun on sand. Five new capabilities; it shares only the felt sun.

No third candidate adds three new capabilities. The rest is covered by ordinary scenes and bars (`coverage_rest` in
`scenes.json`): air heat, settings, the strip of old fields, the sky's light, the greatbole trial, the mirage, the
smoke haze, the decoy and the shade lessons.

Early look: 0.1.0 (heavy in visuals or UI: the drawn shadow band, the sun overlay and the readouts are things he sees; a picture fault found at his walk costs a whole pass; marked by CONDUCTOR, 2026-12-06)
