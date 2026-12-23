# powerful coolers as common tech

- **Name:** powerful coolers as common tech
- **Kind:** capability for a mod that does not exist yet
- **Gets:** strong room and ship coolers that are easy to find across the planet, a native Jawa scrap-built one included, so that the hottest biomes are places a crew prepares for
- **Added:** 2026-12-22
- **From ticket:** none
- **Code:** none: no room cooler of ours exists (searched 2026-12-22)
- **Last offered:** never
- **His answer:** none yet

## What the owner said

2026-12-22, 6:39 PM PST, just after he answered a card on the Forge with "Bring cooling or die": *"It is clear that the utinni ship
will need powerful coolers as a fairly ubiquitous technology available in many places including native Jawa scrapper tech."*

The card's picked option: "Keep the full 15 C. The Forge is a place you must prepare for. Cost: an unprepared crew dies without ever seeing the cycle."

## Why it is needed

- The Forge's air is 15 C over the tile's own heat. On a tile of 38 C or more, its builder reports that plain heatstroke downs a
  crew inside its own hut within the first day when it has no cooler (run TheForge-20261222T175824Z, question 5).
- With no easy cooling, "bring cooling or die" would only mean "do not land".

## What exists (searched 2026-12-22)

- The base game's own cooler.
- `src/RimMandrake/Greentide/Defs/ThingDefs_Buildings/RM_DryAirBlower.xml`, with the room-cooling code
  `src/RimMandrake/EnvironmentalHazards/Source/RM_CompBlowerRoomCooler.cs` and `RM_RoomCoolerKernel.cs`: a base to build on.
- `src/RimStarWars/ColdStorage/Defs/RSW_CoolingUnits.xml`: food cooling units, not room coolers.
- `src/RimUtinni/ShipShields/Source/CompShieldThermalVeil.cs`: the shield's thermal veil, a second way to keep a ship cool.
- Machine Looks (held for a design pass with him) plans four looks for the base game's wall cooler: Scrapper, Industrial, Modern, Futuristic.

## The Conductor's sketch (not his words)

- A family in the same four looks. The Jawa scrap cooler is strong, cheap and made from salvage; it is noisy, hungry for power and
  breaks often. Better ones are quieter and steadier. Strength is not the reward for better tech, because he wants powerful cooling to be common.
- Found in many places: Jawa and town traders, wrecks, ruins, and buildable early with scrap.
- The Utinni starts with one aboard.
- Heat goes somewhere: a cooler dumps it outside, so the hot side is a hazard of its own, and on the Sleeping Ice it draws the hunters.

## Open for the design talk

- Which mod owns it.
- Does the ship start with working cooling, or with a broken cooler to repair?
