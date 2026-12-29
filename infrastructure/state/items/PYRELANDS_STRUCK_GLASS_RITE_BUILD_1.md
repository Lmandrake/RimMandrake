# PYRELANDS_STRUCK_GLASS_RITE_BUILD_1

Spec: `old-designs:design/Jawa/worldbuilding/biomes/pyrelands_bedazzle_review_2026-10-01.md` §6 R1; register `old-designs:design/Jawa/salvation_rites_2026-10-01.md` B9; machinery §(d) there. Campaign tier, `mandrake.rut.rites`. Owner, typed: *"Struck Glass. Make a ~ring of the lightning glass, and then during any lightning storm step on them violently to break them. Triggers a REALLY powerful lightning blast somewhere randomly on the map (maybe even the ship) and utter delight within the god."*

1. Found: a stamped ring of scattered glass sand on bare ash (inscription, `CompStudiable`), placed on Pyrelands maps; learned via the found-rites row.
2. Ritual: the ring's input is now glass sand, `RM_GlassSand` (the Stillsand item), consumed (owner by card, 2026-10-15: "The Struck Glass rite used fulgurite as its ingredient; what now? → Glass sand from the Stillsand"; the old input `RM_FE_Fulgurite` was removed). Pieces are scattered, not broken, by stamping; nothing is built yet. Otherwise as written: performable during ANY lightning storm on any map (dry or ordinary thunderstorm). Participants stamp the pieces to break them.
3. On completion: a really powerful lightning strike (well beyond vanilla: a real blast radius, fire) at a random cell on the map, the ship included. A world event and a risk, never aimed.
4. Outcomes: cohesion only (shared memories by quality). Zizzik's delight is voiced by the Narrator and shows only through events and odds: no hediff, no stat, no power.
5. Readable signs: the shattered ring, the strike and its crater, a letter naming where it fell and what it hit.
6. Mod Settings: on/off; blast strength; whether the blast may target buildings/ship.

Zizzik's cap is waived (owner: *"Just leave them all for now"*). Art: the glass ring job `RM_StruckGlassRing` was removed from the art list with the fulgurite; re-file it now that the rite is re-specced (the ring is now sand, so the art is a sand ring, not glass shards).

🔴 **North-star re-measure:** `PYRELANDS_NORTHSTAR_TRIAL_1` must re-measure after row 0 (the animal move) lands: it changes the cast the trial's census reads. Sequence with `PYRELANDS_SHIP_READINESS_1`.

## verify
- The rite cannot start outside a lightning storm (reason line shown); a completed rite produces exactly one powerful strike at a random cell with its letter; no hediff or stat appears on anyone.

## built (FOUNDRY, 2026-10-21)
- Engine `src/RimMandrake/Pyrelands/Source/RM_StruckGlass.cs`; ring `Defs/ThingDefs_Buildings/RM_StruckGlassRing.xml` (3x3, CompRefuelable holding 25 `RM_GlassSand`, no burn-down; buildable from the Ideology tab); `GenStep_StruckGlassRing` (order 970, Pyrelands `extraGenSteps`) lays one old empty ring on bare ash per new map, player-owned on a home map.
- Rite `src/RimUtinni/Rites/Defs/RUT_StruckGlass.xml`: precept, pattern, behaviour, outcome, two memories. Start gate: a full ring AND current weather has a lightning event maker (thunderstorm, dry thunderstorm, Cinderfall); the gizmo reason line names whichever is missing. Completion: the ring is emptied, one bolt plus a Bomb explosion (radius 7.9, fire 60%, falloff) lands on a random cell (under built roofs too, never overhead rock); the outcome letter names the cell, its distance from the ring and what stood in the blast.
- Settings (Pyrelands): rite on/off, blast radius, "may fall on buildings and the ship", the ring on new maps (map-generation-affecting). All numbers PROVISIONAL.
- Assumed: the stamping is the vanilla Spectate duty for now; no discovery wiring (the found-rites row and `RUT_ResearchMod_GrantRite` are unbuilt for every found rite), and the precept is not in The Salvation's `.rid`, same as the Joining Water. Art: placeholder is vanilla `Things/Building/Misc/RitualSpot`, tinted; sand-ring art job is still to file.
