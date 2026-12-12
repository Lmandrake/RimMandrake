# Changelog

Version here must match `<modVersion>` in `About/About.xml`. Never deployed (`.md` is skipped by deploy_custom_mods.py).

## Unreleased

- 2026-12-12: a pit's black frame goes on under water, opaque liquid and tar: each line now runs to the face that shows above
  the liquid, so a drowned step keeps its outline. The damp band beside a brim-full cut lies only on the dry floor beyond
  it (it drew two dark lines down a step's north wall face). Where a shallower channel opens into a deeper pit, the step at
  each corner of the mouth starts below the channel's north wall face, with no wedge or overlap where they meet.
- 2026-12-12: water in a pit keeps its drifting white ripple light at every depth (it fell to nothing by 2 m, so deep blue water
  lay still; now every depth keeps half of the shallows' strength, deeper changes the colour only), and a pawn that moves in a
  pit's water at any depth throws its wake (at 1 m and at 2 m and deeper the terrain wore no look, so no wake was asked).
  Owner at the 0.2.0 walk: "All depths should maintain the rippling, it's beautiful."
- 2026-12-12: under clear water the lower corners of a raised block (the side strips of a plateau, a column base, a stair step)
  no longer end in a pointed tail below the riser's waterline: the drowned foot of each corner piece lies under the sheet.
- 2026-12-12: damp ground beside a cut draws as damp ground right after a load (it drew as a water film until the first flow
  pulse, so a paused game showed every full pit as overflowed); a cut whose water stands more than 0.5 m below the ground
  no longer wets the ground round it.
- 2026-12-10: a fountain's draw is charged to the rate of the pumps that feed it (one small pump no longer feeds any number of
  fountains; switch "Pump rate and lift" off keeps 1000 dL for each pump); an Outflow hose end can be set to one liquid
  (button on the end, or in the network panel) and lets no other liquid out; the network panel lists fountains and
  hose Outflow ends and changes their liquid.
- 2026-11-29: the liquid pump, the pumping stations and the three liquid works declare Gimme Some Slack's corner cord entry
  (guarded by MayRequire): a power cord comes in at a corner on a diagonal, never through a pipe port.
- 2026-11-23: melee across a pit's edge needs reach: a creature strikes up or down only where its own body could climb that
  step, so a large one reaches down to a small one that cannot reach back (setting "Melee across a pit's edge needs reach").
- 2026-10-16: River Colors merged in (was its own mod, `mandrake.rut.rivercolors`, `src/RimUtinni/RiverColors`):
  the planet-map river gradient now lives in `Source/RiverColors/`, its settings are the "River colours" section of
  this mod's settings (`riverColors_`-prefixed keys; old standalone values are not imported), and its check is
  `selftest_flowworks_river_colors.py`. Remove `Mods\RiverColors` and `mandrake.rut.rivercolors` from mod lists.

## 1.0.0 — 2026-10-15 (release candidate, not published; repackaged 2026-10-16)

Package DLL as repackaged 2026-10-16: `Assemblies/RimMandrakeFlowWorks.dll` sha256 `c3dbac22…fa83fc`, built at fead0c39b9cd (canal level-solve fix f11976b49; live-proved 2026-10-16: calm 61/0/0, river extensions 20/0/1). The DLL has been rebuilt many times since; the current one is the `# dll:` line of its `.srchash`, and the next repackage rewrites this line. Still not signed off
by the owner (review walk in progress).

- 2026-10-16 repackage: liquids measured in litres; water settles to one flat level (new setting "Water settles to one
  flat level", default on) instead of 1,0,1,0 stripes; slime slips and slides; sluice gates turn with the canal like
  doors; map source/sink controls; four tank and container styles; hose joints; spill filth lands on soil.

- First packaged release: player-facing description, `About/Preview.png` (built by
  `src/RimMandrake/Utils/build_mod_previews.py`), modVersion, and Harmony plus all five expansions declared as requirements.
