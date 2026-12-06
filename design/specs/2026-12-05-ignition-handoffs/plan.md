# Bringing Ignition 0.1.0 into the mods that waited for it

Design Version of this plan: 0.1.0. Written by the Conductor with the owner, 2026-12-05. The owner's order, his card
answers and their event ids are on the ledger under `RIMMANDRAKE_RECORD_ON_THE_LEDGER_HIS_WORDS_OF_2026_12`.

## What stands

- Ignition 0.1.0 passed and rests. Its 18 bars are in `design/concepts/Ignition/version/bars.md`.
- The list of every mod that touches fire, smoke, gas, wind or ash is the absorb census:
  `design/specs/2026-12-01-ignition-absorb-census/one_page.md` and `census.tsv` (count the rows with `census.py`).
  Each row is ABSORB (Ignition owns it), DECLARE (the mod keeps it and declares to Ignition), READS (the mod only reads
  Ignition) or STAYS.
- The seven contracts are in `design/concepts/Ignition/contracts.md`. Their public entry points exist in
  `src/RimMandrake/Ignition/Source/Game/` (wind, smoke source, gas source, blast and flash, burn reads, heat source, ash).
- Until this plan, only Ignition's own fixtures used the contracts. No shipped mod declares to Ignition.
- His rulings of 2026-11-30 and 2026-12-01 stand: nothing leaves a shipping mod until Ignition is a sound home, and each
  mod hands off at its own next version, with its bars and tests.

## The three classes of work

1. **Free on load.** A mod that emits vanilla gas (BlindSmoke, ToxGas, RotStink, DeadlifeDust) gets Ignition's wind
   drift, fan and breathing rules through Ignition's native adapter, with no change in that mod. Gear that uses the
   native stats works the same way. Owed: one joint in-game check for each contract, with the real mod beside Ignition.
   This reading comes from the contract text. It is not yet measured in a game.
2. **Small reads.** A mod that keeps a private wind reads Ignition's wind when Ignition is loaded. A geyser or a
   burning statue declares a gas or smoke source. Batch this work by contract, not by mod. A change on a passed version
   is a patch version of that mod.
3. **Handoffs.** One version of the mod, with its scope page for the owner:
   - Explosive Knockback 0.3.0, first. Soot and blast smoke go to Ignition with the bars `blast_show_soot_on_things`
     and `blast_show_soot_on_pawns`. Explosive Knockback tells Ignition that a blast happened and reads Ignition's flash
     event; its reach into Cauldron by name is removed.
   - In the same pass: the "Set fire to" order of Mandrake Patches and the decorative smoke column of Environmental
     Hazards are removed, because Ignition owns both.
   - Ignition 0.2.0, before Pyrelands: the firefoam sprayer and the path that foam lays move to Ignition (his card,
     2026-12-05: "Foam to Ignition, soil stays").
   - Pyrelands 0.3.0: its wind-driven burn kernel, ash, smoke harm and fire sense go. Pyrelands keeps its biome data
     and declares it. The soil bonus on freshly burned ground stays in Pyrelands.
   - FlowWorks 0.3.0, last (his card, 2026-12-05: "In its third version"). Liquids declare as fuel, tar declares its
     smoke, the tossed flame moves to Ignition, the fountain reads wind. FlowWorks 0.2.0 stays as locked.

## Before any handoff: the measurement of doubled effects

Pyrelands and Ignition each change how a vanilla fire spreads. Explosive Knockback draws its own blast smoke, and
Ignition hears every explosion. The item `RIMMANDRAKE_MEASURE_IGNITION_BESIDE_PYRELANDS_AND_KNOCKBACK_DOUBLED_EFFECTS`
measured each pair in a game. The result is [doubled_effects.md](doubled_effects.md): blast smoke, blast soot and ash
are doubled; fire spread has one producer (Ignition); Pyrelands' private wind conflicts with Ignition's wind; no effect
needs Ignition to stand down before its handoff.

## What waits

- The held biome mods (Cauldron, Leaning Scrub, Fever Wood, Stillsand, Gelatinous Slime) convert when each returns.
- Propane Lake Mechanics is compiled and off. It converts when it is switched on.
- Faction work (Deep Desert Tribes fire raids) sleeps.

## Offline simulation: yes or no, and why

Yes, for the handoffs. Ignition's kernels already run offline against a fake map and clock
(`src/RimMandrake/Ignition/Source/Kernel/`, `SelfTest/`). Each handoff adds the mod's declarations to that same real
kernel code as fixtures, so a Pyrelands bar about fire is first checked against Ignition's fire offline. No, for the
doubled-effects measurement: it reads what two loaded mods do to the same vanilla method, which only the game shows.
