## spec
Found by FlowWorks in-game visit 14 (RIMMANDRAKE_DRIVE_FLOWWORKS_IN_GAME_ACCEPTANCE_VISIT_FOURTEEN), ArchBig, 2026-11-28 6:34 PM PST.
The FlowWorks check `sc_canal_fire` failed: a tar run burned out and left no ash. With the Mod Setting `pyrelandsEnabled` off,
the same scene left 6 ash and passed [measured by the visit's driver]. Record: `design/concepts/FlowWorks/version/in_game/visit_14/SUMMARY.md`.

Cause: Pyrelands' Harmony postfix `Patch_FilthMaker_NoAshOnAsh` (`src/RimMandrake/Pyrelands/Source/FireEcologyHook.cs`)
refuses `Filth_Ash` on every square that is not a floor, on every map whose biome rolls no sand weather (`PyrelandsAsh.IsAshMap`).
That is almost every map. The rule must follow `GUIDING_PRINCIPLES.md` entries 1 and 2: refuse vanilla ash only where the purpose
of the patch holds physically (ground that already is, or already lies under, the biome's own ash).

## criteria
a burned square of ordinary soil, with no ash on it, gets vanilla ash on any map; a burned square of Pyrelands ground (not a floor) still gets none while the Pyrelands mechanics are on

## verify
Acceptance test: the Pyrelands fuzz (`python3 src/RimMandrake/Utils/selftest_pyrelands_fuzz.py --fuzz-only eco`) case on
`RM_FireEcoKernel.VanillaAshRefused`: red on the present rule (soil, no ash depth, sandstorm-free map, gate on: refused), green on
the fix. Live: `sc_canal_fire` of FlowWorks, run again by the driver of visit 14.

## refs
file: src/RimMandrake/Pyrelands/Source/FireEcologyHook.cs
file: src/RimMandrake/Pyrelands/Source/Kernel/RM_FireEcoKernel.cs
def: ThingDef/Filth_Ash
