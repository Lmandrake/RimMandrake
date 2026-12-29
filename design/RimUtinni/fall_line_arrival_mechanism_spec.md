# Fall Line arrivals: remaining delivery contract

Open item: `FALL_LINE_FERAL_SURVIVOR_PAWNKIND_1`. Current droid states and capture rules are in `design/truestore/droids.md`; current desert fauna are in the biome pages and rosters.
The Fall Line is a region, not a biome. Wreck-borne creatures arrive with wreckage and events, not as an ambient wildAnimals row across three desert biomes. There is no world generator.

## 4. Ship-vermin delivery

A wreck is the visible source of an arrival. Use a weighted, data-defined pool of the current creature kinds. Verify every kind against today's defs, and do not restore the old donor names or the retired vanilla-animal pool. The old measured pool is at `old-designs:design/RimUtinni/fall_line_arrival_mechanism_spec.md`.

## 5. Feral droid survivors

A survivor breaks from a wreck as a colonist approaches, or drifts in from the edge as its own event. The wreck is cover that it runs toward. One event brings one droid chosen from a flat weighted pool; raid points must not turn the old keep-out sentinel into its weight.
The intended pool is MSE, Salvage Assist, DUM, GNK, R-series, FX-7, Muckraker and Destroyer kinds. Verify their live PawnKindDefs before wiring them; a race name is not a kind.

### 5.2 Behaviour

- Persist a feral-state flag across save/load, with a gated think-tree insert.
- Flee a nearby colonist or colony animal; prefer a reachable destination near wreckage. The old proposal uses an 18-cell threat range, a 24-cell flee goal and a 6-cell wreck preference, all tuning rather than lore.
- Without a threat, lurk near wreckage. No behaviour waits for night on a tidally locked world.
- Fight only when cornered. A cornered Destroyer makes this dangerous without making every survivor a raider.
- Keep faction null and prove the claimed absence of faction goodwill consequences. Do not call that proved from a code guess.
- Capture and wiping follow the current droid rules. Clear the feral behaviour flag when brought into the player faction; do not erase the droid's accumulated leanings and oddities.

### 5.4 The other crash route

The attacking wild-droid crash and the fleeing survivor are distinct events. Keep the attacking route intact. Their letters, behaviour and placement must make the distinction visible.

## Acceptance

Prove the actual selected kind, both arrival routes, approach trigger, flee toward cover, cornered defence, capture and flag clearing. Reload each state. Verify no ambient wildAnimals row was added, and expose tunable pool weights and mechanic on/off settings.
