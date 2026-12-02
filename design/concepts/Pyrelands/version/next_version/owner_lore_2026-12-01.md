# Fire rules out fixed footholds

Owner, 2026-12-01, OR-07.

The periodic Pyrelands fires destroy flammable structures and stored harvests, and fixed walled footholds cannot outlast the burn cycle on this ground — everyone who works here moves with the burns, including the Empire.

## His answer on stone and metal walls (2026-12-01, Ignition fork `HIS-5`)

His words, about 9:48 PM PST 2026-12-01:

> "5) If fierce fire is against a wall, the wall should begin to significantly heat up. So sitting on the other side exposes you to a very hot wall. If that wall becomes hot enough to ignite something... [I'm not sure how much of this vanilla already does, but I suspect it might!]"

Stone and metal walls do not burn and are not breached by fire. Instead, a fierce fire against a wall heats the wall significantly: a pawn or a thing on the other side is exposed to a very hot wall, and a wall hot enough can ignite what is against it. Combined with smoke and ember spotting over walls, fixed walled footholds still cannot hold through the burn cycle without breaking physical material law.

Vanilla 1.6 check (READ through RimSage on 2026-12-01, not measured in game): `SteadyEnvironmentEffects` auto-ignites cells over 240 C (`AutoIgnitionTemperatureRange` 240 to 1000, chance factor 0.7, times cell fire chance); `RoomTempTracker.WallEqualizationTempChangePerInterval` leaks heat through walls only for a whole room at a time; `GenTemperature.EqualizeTemperaturesThroughBuilding` is used by doors and vents only. Vanilla has no hot wall, and an outdoor fire against a wall heats the open air rather than the room behind the wall. His hot wall is new work for Ignition (`design/pre_design_concepts/ignition.md`, `design/specs/2026-12-01-ignition-absorb-census/one_page.md` `D030`).
