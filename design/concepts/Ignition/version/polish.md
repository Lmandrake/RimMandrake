# Ignition 0.1.0 polish

The version starts with an empty polish list.

- `src/RimMandrake/Ignition/Source/Game/Air.cs` risk: after a wall closes a roofed alcove that was an open pocket, SpaceIdAt keeps the old pocket for up to 250 ticks, so a shelter there samples the pocket's smoke for that time (fresh read of 9f5cb473; self-heals at the next pocket rebuild).
- `src/RimMandrake/MovingDunes/Source/Thing_BuriedCache.cs` risk: Reveal drops with ThingPlaceMode.Near, which can absorb a revealed stack into a same-def stack beside the cache, so that payload's ThingID ends inside the other stack (the count is kept; fresh read of 9f5cb473).
- `src/RimMandrake/Ignition/Source/Game/Breathing.cs` record: the fresh read of 9f5cb473 asked that a sleeping pawn not leave smoky air on its own; kept as is: harmful smoke wakes a sleeper and the pawn leaves it (plan.md: pawns seek a safer destination out of a severe plume).
