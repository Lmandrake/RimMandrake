# Changelog

Version here must match `<modVersion>` in `About/About.xml`. Never deployed (`.md` is skipped by deploy_custom_mods.py).

## 1.0.5 — 2026-12-20 (the build that Mandrake walked and passed; landed 2026-12-23 with Deep Desert Tribes 0.2.3)

- Cinderfall is twice as common (weight 8, was 4).
- What this landing holds that the walked build did not: scorch-fruit at half the rate (1 in 40 burned cells, map cap 20: his order
  after the walk); the tough chitin comes from Creature Behaviors; the Fire clock switch off also stops the Tribes' visits, as its text says.
- Later and not here: 1.0.6 (banks of ash on Moving Dunes' wind). Mandrake did not walk it.

## 1.0.4 — 2026-12-20

- The Burn no longer lights in its own young scar.

## 1.0.3 — 2026-12-19 (after review 022; with Ignition 0.1.2 and Deep Desert Tribes 0.2.3)
- The backstop front (two days without fire) pushes the fire clock's own front at least a day off, so two "The grass
  has gone up" letters no longer come hours apart.
- Deep Desert Tribes 0.2.3: both hide windbreaks go up at a harvest camp; the camp is pitched near where the party lit
  (it waits for that ground to stop burning); when the fire-callers have beaten a colonist as much as they will, they
  say so, stop striking and leave that colonist alone; the cairn warning promises a walker only when one comes.

## 1.0.2 — 2026-12-19 (after review 021; with Ignition 0.1.2 and Deep Desert Tribes 0.2.2)

- The "keep the Burn alive" backstop (two days with no fire) now starts at the upwind edge with the letter "The grass has
  gone up", as a scheduled front does (the owner's ruling: "Edge fire with letter"). It no longer lights a silent smoulder
  mid-map, and it waits while it rains.
- The barbslinger's hunger is 0.35 (was 1.0, four times a warg's).
- Ignition 0.1.2: with a large burn in view the game holds 3x (paced mesh rebuilds of burning sections, thinner heat
  shimmer, thinned crowded embers, the smoke sum off the main thread, quick removal of destroyed things from the map lists).
- Deep Desert Tribes 0.2.2: the fruit defence never kills; the hour at the hearth starts when the last laden harvester
  has walked in; a warning and a harvester walking over when a colonist breaks a cairn.

## 1.0.1 — 2026-12-19 (after review 020)

- The barbslinger no longer hunts people (largest prey 0.9 of a human).
- The vanilla dry thunderstorm is out of the biome's weather: lightning comes with cinderfall only.
- A fire-cracked scorch-fruit pod always gives its fruit (harvest cannot fail).
- A harvest party that comes to a cold burn finds its pods opened in that scar (`BearRiteFruitNow`).

## 1.0.0 — 2026-10-15 (release candidate, not published)

- First packaged release: player-facing description, `About/Preview.png` (built by
  `src/RimMandrake/Utils/build_mod_previews.py`), modVersion, and Harmony plus all five expansions declared as requirements.
