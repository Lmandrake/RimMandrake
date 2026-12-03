# Ignition 0.1.0 polish

The version starts with an empty polish list.

- `src/RimMandrake/Ignition/Source/Game/Air.cs` risk: after a wall closes a roofed alcove that was an open pocket, SpaceIdAt keeps the old pocket for up to 250 ticks, so a shelter there samples the pocket's smoke for that time (fresh read of 9f5cb473; self-heals at the next pocket rebuild).
- `src/RimMandrake/Ignition/Source/Game/Breathing.cs` record: the fresh read of 9f5cb473 asked that a sleeping pawn not leave smoky air on its own; kept as is: harmful smoke wakes a sleeper and the pawn leaves it (plan.md: pawns seek a safer destination out of a severe plume).
- `src/RimMandrake/Ignition/Source/Kernel/RM_IgnitionContractsKernel.cs` record: the fresh read of 24a25f5b found RM_BreathingKernel.StepPawn can warn and pass collapse in one step at density 4; only the kernel suite calls StepPawn (the game samples through RM_BreathingRule.Step, whose step is small), so no player reaches it.
- `src/RimMandrake/Ignition/Source/Game/Comps.cs` record: the fresh read of 24a25f5b noted no offline check sees the ember glow; the glow is a look, decided by the embers scenario's pictures in the live plan.
