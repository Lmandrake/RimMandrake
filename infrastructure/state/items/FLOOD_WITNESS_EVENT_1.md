# FLOOD_WITNESS_EVENT_1 — the player sees the flood, once, on purpose

Owner, at the Cracked Lands enrichment sitting (verbatim on the filing event): the
flood mostly won't happen while the player is in the canyons, so the plot organizes
an event where they witness it at least once.

Spec source: `biomes/the_cracked_lands.md` — §3/§4b (the flood event chain: the
Contagion's storm on the peaks → smell of wet clay → the flats tick as the Sealed
wake → the water chimes ring up through the stone → the wall of red-brown water),
§10b (the explosive growth the flood triggers — this event is
`EXPLOSIVE_PLANT_GROWTH_1`'s guaranteed showcase), §11 (refuge ledges; NEVER build
the bottom).

Design constraints: the player must survive witnessing it (refuge ledges exist for
this), and it should sell both faces at once — disaster and fertilizer; death, then
soil, then the bloom. Timing rides the plot, not weather RNG. Quest/plot machinery
per `rimworld-quests` skill when it reaches authoring.

## The design
`design/truestore/biome_cracked_lands.md` holds what is true of the flood: water in the canyons can kill, by impact or by
drowning; most people caught in it are badly hurt and few die. The witness route is the declinable INVITATION of the
Moisture Farmers, offered again by a scheduler, not a forced interception. The quest is
`design/Jawa/quests/flood_witness_invitation_quest.md`. The vanilla Odyssey `Flood.cs` machinery is confirmed against the
1.6 source.

## Restructured 2026-09-12 (owner): mechanism moves to a standalone mod
Owner's word (verbatim on FLOOD_CANYON_BIOME_1's filing event): the flood
mechanism becomes its own RimMandrake-tier biome mod — periodically flooded
canyons, chime mechanic included, not Star Wars specific. Filed as
FLOOD_CANYON_BIOME_1 (FOUNDRY). THIS item keeps the campaign plot beat per
the design above,
consuming that mod as a dependency.

## Quest spec authored 2026-09-12 (night belt, Fable agent)
`design/Jawa/quests/flood_witness_invitation_quest.md` — invitation offer with
re-offer scheduler per the ruled design; phases arrival/chimes/wall/growth/
aftermath; diegetic rewards only + RUT_FloodWitnessed history event; the
alert-unlock stays FLAGGED UNRULED. Dependency contract named: the flood mod
must expose one production arm-the-flood verb (today it has only a debug
action). Build rides FLOOD_CANYON_BIOME_1 + quest authoring.
