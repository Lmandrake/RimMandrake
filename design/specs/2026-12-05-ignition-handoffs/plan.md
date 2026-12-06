# Bringing Ignition 0.1.0 into the mods that waited for it

Design Version of this plan: 0.2.0. Written by the Conductor with the owner, 2026-12-05, and updated on his scope card
of 2026-12-05 (`OWNER:1796542554096423798` Ignition, `OWNER:1796542557322476758` Explosive Knockback,
`OWNER:1796542563365057517` Pyrelands; `RIMMANDRAKE_RECORD_ON_THE_LEDGER_HIS_WORDS_OF_2026_12`).

## What stands

- Ignition 0.1.0 passed and rests. Its 18 bars are in `design/concepts/Ignition/version/previous/0.1.0/bars.md` (and
  carried forward in 0.2.0). They already include hot walls, deep ash, buried supplies, sweeping and small-plant cover on
  fixtures.
- The list of every mod that touches fire, smoke, gas, wind or ash is the absorb census:
  `design/specs/2026-12-01-ignition-absorb-census/one_page.md` and `census.tsv` (count the rows with `census.py`).
  Each row is ABSORB (Ignition owns it), DECLARE (the mod keeps it and declares to Ignition), READS (the mod only reads
  Ignition) or STAYS.
- The seven contracts are in `design/concepts/Ignition/contracts.md`. Their public entry points exist in
  `src/RimMandrake/Ignition/Source/Game/` (wind, smoke source, gas source, blast and flash, burn reads, heat source, ash).
- Until these three versions ship, only Ignition's own fixtures use the contracts.
- His rulings of 2026-11-30, 2026-12-01 and 2026-12-05 stand: nothing leaves a shipping mod until Ignition is a sound
  home; each mod hands off at its own next version with its bars and tests; foam goes to Ignition and the fresh-burn
  soil bonus stays in Pyrelands; FlowWorks takes Ignition in its third version; no field is burned intentionally for
  farming in this build.

## The three classes of work

1. **Free on load.** A mod that emits vanilla gas (BlindSmoke, ToxGas, RotStink, DeadlifeDust) gets Ignition's wind
   drift, fan and breathing rules through Ignition's native adapter, with no change in that mod. Gear that uses the
   native stats works the same way. Owed: one joint in-game check for each contract, with the real mod beside Ignition.
   This reading comes from the contract text. It is not yet measured in a game.
2. **Small reads.** A mod that keeps a private wind reads Ignition's wind when Ignition is loaded. A geyser or a
   burning statue declares a gas or smoke source. Batch this work by contract, not by mod. A change on a passed version
   is a patch version of that mod. (Pyrelands' private wind leaves directly in Pyrelands 0.3.0 rather than in a separate
   patch before it.)
3. **Handoffs.** Opened on his card of 2026-12-05, in this order:
   - **Ignition 0.2.0, first, in two parts** (`OWNER:1796542554096423798`, "Move-in, storm and hot walls";
     `design/concepts/Ignition/version/next_version/scope_proposal_0.2.0.md`):
     - **Part one (the move-in):** blast smoke (`blast_show_smoke`), soot on built things and floors
       (`blast_show_soot_on_things`, with a real wall-soot reading), a new store for soot on pawns
       (`blast_show_soot_on_pawns`), the firefoam sprayer and foam path (`foam_path_through_fire`, with the three
       sprayer fixes from Pyrelands), fire sense and meal before fire duty (`fire_sense`), incoming fire from upwind
       (`incoming_fire_from_upwind`) with prevailing-bearing declaration, one ash store (taking over saved Pyrelands ash
       once at load), one lung harm with visible smoke-weather banks, a Fire pace slider, and `each_effect_once`. In the
       same pass: Mandrake Patches removes "Set fire to" and Environmental Hazards removes its decorative smoke column.
     - **Part two:** the ash storm as a real weather rule (an ash fall in a hard wind, fed by Pyrelands' Ash fall
       weather; bar `ash_storm`), the hot wall shown behind a real wind-driven Burn (no new wall mechanic: hot walls and
       deep ash/burial/sweeping already passed on fixtures in 0.1.0), and the fire-start mark (`fire_start_mark`).
   - **Explosive Knockback 0.3.0 and Pyrelands 0.3.0 build as soon as Ignition 0.2.0 part one has green offline tests on
     main.** Neither waits for part two or for his walk of Ignition. All three versions then go to **one joint walk**.
   - **Explosive Knockback 0.3.0** (`OWNER:1796542557322476758`, "Handoff now, wave next";
     `design/concepts/ExplosiveKnockback/version/next_version/scope_proposal_0.3.0.md`): removes its blast smoke and
     soot (`blast_show_smoke`, `blast_show_soot_on_things`, `blast_show_soot_on_pawns` and their tests move to Ignition);
     adds `landing_impact_survives_reload` and `blast_smoke_and_soot_are_ignitions`, shared test hooks, settings/rebound
     checks, walk-sign text fix and the disappearing-goods hunt. Explosive Knockback does **not** require Ignition (no
     soot or smoke without it, HIS-2). Its reach into the Cauldron by name (`RM_KnockbackCompat.cs`) **stays until
     0.4.0**, because the Cauldron is held and cannot yet send its gas flash through Ignition. The air wave and the read
     of Ignition's flash signal wait for **Explosive Knockback 0.4.0**.
   - **Pyrelands 0.3.0** (`OWNER:1796542563365057517`, "Nothing, handoff only";
     `design/concepts/Pyrelands/version/next_version/scope_proposal_0.3.0.md`): requires Ignition from 0.3.0; removes its
     wind-driven burn kernel, private burn-line wind, loose sand-grid ash, smoke choke condition, fire sense, firefoam
     sprayer and Fire pace slider; declares its prevailing bearing, fire clock, Ash fall/ambient/ruin ash, Choking smoke
     weather, grass heights and animal fire sources; keeps its grass, animals, terrain, weather odds, watered fertility
     and the fresh-burn soil bonus. Adds `burn_comes_from_upwind` and `one_ash_one_smoke_harm` plus the kept small fixes.
     Moves `fire_walks_with_wind`, `firefoam_sprayer_reaches_the_fruit` and `inv_firefoam_sprayer` to Ignition; restates
     nine bars; retires the never-a-flood clause and Pyrelands' Fire pace slider. No field burned on purpose.
   - **FlowWorks 0.3.0, last** (his card, 2026-12-05: "In its third version"). Liquids declare as fuel, tar declares its
     smoke, the tossed flame moves to Ignition, the fountain reads wind, and fuel flashes publish through Ignition's
     AirWave signal (feeding Explosive Knockback 0.4.0's air wave). FlowWorks 0.2.0 stays as locked.

## Before any handoff: the measurement of doubled effects

Pyrelands and Ignition each change how a vanilla fire spreads. Explosive Knockback draws its own blast smoke, and
Ignition hears every explosion. The item `RIMMANDRAKE_MEASURE_IGNITION_BESIDE_PYRELANDS_AND_KNOCKBACK_DOUBLED_EFFECTS`
measured each pair in a game. The result is [doubled_effects.md](doubled_effects.md): blast smoke, floor soot, ash and
lung conditions (plume + smoke sky) are doubled; pawn soot has one producer (Explosive Knockback) and wall soot could not
be read; fire spread has one producer (Ignition, about four times faster than Pyrelands alone); Pyrelands' private wind
conflicts with Ignition's wind; no effect needs Ignition to stand down before its handoff.

## What waits

- Explosive Knockback 0.4.0 (the air wave, reading Ignition's flash signal, removing the Cauldron reach by name).
- FlowWorks 0.3.0 (fuel, tar smoke, tossed flame, flash cells).
- The held biome mods (Cauldron, Leaning Scrub, Fever Wood, Stillsand, Gelatinous Slime) convert when each returns.
- Propane Lake Mechanics is compiled and off. It converts when it is switched on.
- Faction work (Deep Desert Tribes fire raids) sleeps.

## Offline simulation: yes or no, and why

Yes, for the handoffs. Ignition's kernels already run offline against a fake map and clock
(`src/RimMandrake/Ignition/Source/Kernel/`, `SelfTest/`). Each handoff adds the mod's declarations to that same real
kernel code as fixtures, so a Pyrelands or Explosive Knockback bar about fire, ash, soot or smoke is first checked
against Ignition's kernels offline. No, for the doubled-effects measurement and looks: they read what two loaded mods do
to the same vanilla method and what the game draws, which only the game shows.
