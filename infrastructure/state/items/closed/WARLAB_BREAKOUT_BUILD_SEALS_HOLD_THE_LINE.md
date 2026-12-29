# WARLAB_BREAKOUT_BUILD_SEALS_HOLD_THE_LINE — build the war lab's specimen choice, breakout and reinfection

## spec
Build `design/Jawa/worldbuilding/dungeons_arc_spec.md` §2.10 (delegated design, PROVISIONAL
numbers): the core console with five picks, the hyperdrive bay and stasis clock, live
specimens (no PawnKindDef exists yet: confirm one, never guess), three bulkhead seals, the
latching recover/fail check held at game level so it resolves with the map unloaded, the
four lab end states, the refusal of a sample (the ship refuses it at a distance, his words of
2026-12-26, `design/truestore/the_road_to_the_war_lab.md`; no Specimen Casket comes aboard), reinfection nodes as world sites from one
authored list, the threat floor, and a Mod Settings spread-pace knob.

**Changed by his cards of 2026-12-26:** to lift the drive causes "the release on the world", so in every run in which the drive is lifted at least one original gets out, and the seals decide how many (the second half is an agent's reading). A bomb dropped after the drive only seems to end the enemy: "it will slowly be revealed that something has survived and escaped". Archon and the Empire then fight the enemy. A crew that leaves the drive can plant the bomb by hand and race out. Page for a builder: `/home/mandrake/hansolo/concepts/SpireAndWarLab/DESTROY_THE_WARLAB.md`, end two.

Depends on the gate order (`dungeons_arc_spec.md` §2.3) and the one painting (node tiles).
The node palette stays the Black Hive and VFEI2 rows: no Anomaly content outside the lab.
No tile or biome rewrite, no roll: every failure runs the same list.

## verify
- [ ] Each of the five picks reaches both recover and fail in the mod's functional script.
- [ ] A failure with the map unloaded opens the first node and the next two over two seasons.
