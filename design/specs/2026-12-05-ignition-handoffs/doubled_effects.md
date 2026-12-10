# Ignition beside Pyrelands and beside Explosive Knockback: which effects are doubled

Measured on 2026-12-05 for the item `RIMMANDRAKE_MEASURE_IGNITION_BESIDE_PYRELANDS_AND_KNOCKBACK_DOUBLED_EFFECTS`, for the
handoff order in [plan.md](plan.md). It is a find-out measurement. No mod was changed.

- Game: ArchSmall. Each pair ran on its own joint small list (`small_list.py check-joint`): Ignition + Pyrelands, 21
  mods; Ignition + Explosive Knockback, 27 mods. Each list has all five expansions. The build was origin/main as deployed
  at 22:36 PST.
- Scripts: [measure_pyrelands.py](measure_pyrelands.py) and [measure_knockback.py](measure_knockback.py), on the scene
  library. Each pair ran three settings overlays on the same staged scene: both mods on; Ignition alone (the other mod's
  switches off); the other mod alone (Ignition's switch for that effect off). The raw calls stamp every run EXPLORED, so
  no run counts for a bar.
- Runs (on the Archmagi D: drive): `D:\ClaudeWork\rimmandrake\scratch\scene_runs\20261205T2240*` to `...T2253*`
  (Pyrelands pair) and `...T2311*` to `...T2314*` (Knockback pair; the earlier `...T2302*` to `...T2309*` runs fed the
  repairs below). Each run folder holds `measure.json`, the receipts and the traces.
- Each run is kind A. The five Pyrelands-pair runs and the six Knockback-pair runs from 23:05 on are SUCCESS: the
  readings came back from the staged opportunity. The first Knockback run (23:02) is an APPARATUS FAULT for its smoke
  reading (the camera was not on the blast), and the 23:09 Knockback-alone run is an APPARATUS FAULT for the colonist's
  throw (the staged bomb killed the colonist). The verdict of each effect comes from the rules that the docstring of
  each script wrote before the run.

## Step 1: what the code says (offline)

| Vanilla method | Ignition | Other mod | Does one mod stand down for the other? |
|---|---|---|---|
| `Fire.TrySpread` | prefix: a free fire does not spread while moving fire is on | Pyrelands prefix: no even spread where its wind carries | Both refuse vanilla's spread. Neither one spreads through this method. |
| `Fire.TickInterval` | prefix and finalizer mark the fire that is ticking | Pyrelands postfixes: wind carry (`WindCarriedFire.Carry` calls `FireUtility.TryStartFireIn`), ash and scorch-fruit, black rain | Yes, by design. See the next row. |
| `FireUtility.TryStartFireIn` | prefix refuses any ignition made inside a free fire's own tick ("vanilla's or any mod's carry") | (called by Pyrelands' carry) | Yes: Ignition's edge is the only ground spread. Pyrelands has no code that knows Ignition. |
| `Plant.Print` | prefix hides a plant under deep ash | Pyrelands transpiler draws ash dust | Not measured. A prefix that returns false also skips the transpiled body. |
| `RCellFinder.CanWanderToCell` | postfix avoids smoke | Pyrelands postfix avoids fire | Two filters. Not measured. |
| `Explosion.StartExplosion` | postfix: a Bomb or Flame blast is a hot blast notice | Explosive Knockback prefix and postfix: the blast show (smoke puffs, soot, scars) | No. Neither mod reads the other. |
| `GasGrid`, weather | Ignition reads native gas; patches `SkyManager.CurrentSkyTarget` | Pyrelands patches `WeatherDecider.ChooseNextWeather`; its smoke weather gives `RM_FE_SmokeChoke` | No shared method. Ignition registers no weather as a smoke source. |

**Pyrelands is inside `mandrake.rm.biomes`** (`Biomes.compose.json`: wave 2, compose wave 2). Ignition's own small list
holds `mandrake.rm.biomes`. So Ignition 0.1.0's live scenes and its walk ran with all of Pyrelands' fire code loaded and
on. Pyrelands' fire rules act on their conditions on any map, and Soil is scorchable ground. Consequence, now measured:
Ignition's spread passes were the passes of Ignition's edge alone, because Pyrelands' carry lights nothing beside
Ignition (below). These passes stand. But Pyrelands' sand-grid ash lay beside Ignition's ash on every staged fire of
that walk, and nobody read it as a second store.

## Step 2: the measured table

| Pair | Effect | Reading | Verdict |
|---|---|---|---|
| Pyrelands + Ignition | Fire spread in a steady wind (both winds toward +x) | 10 lanes x 38 cells of grass. Both mods on: the front reached +5, +10 ... +35 cells at ticks 760, 1380, 2000, 2620, 3250, 3870, 4490 (median of the lanes). Ignition alone: the same ticks, tick for tick. Pyrelands alone: +5 cells at tick 3285, and no lane reached +10 by tick 6000. Both on: all 370 cells that spread were lit by Ignition's edge (`litTick == spreadLitTick`). 0 cells were lit by another producer, although Pyrelands' carry ran from all 380 cells. | ONE PRODUCER (Ignition) |
| Pyrelands + Ignition | Which wind drives the front (Pyrelands' burn-line wind set north, Ignition's wind east, one lane lit) | Pyrelands tried to carry north from 361 cells and lit 0 of them. The front ran east with Ignition's wind; it took about 295 ticks for each lane northward. Pyrelands' own wind (`MapComponent_BurnLine.WindBearing`), its fire-pace setting and its fire clock's wind are not used for spread when Ignition is loaded. | CONFLICT |
| Pyrelands + Ignition | Ash from a grass fire | Both on: Pyrelands' sand-grid ash on 122 of 380 strip cells (`ProbeAsh` depthSum 53.4) and Ignition's `ashDepth` on all 380 cells (mean 0.49). Ignition alone: Pyrelands' ash 0; Ignition's ash the same mean 0.49. Pyrelands alone: its ash on 46 cells (its slower fire). | DOUBLED |
| Pyrelands + Ignition | One breath of smoke charged twice | One colonist in a declared Ignition smoke bank (`RM_IgnitionFixture_SmokeField`, OrdinaryFire smoke 0.13 at head height, the stand-in for a fire's plume), one in clear air. Clear weather, then 6,000 ticks of `RM_FE_Weather_Smoke`. Ignition's dose rose only in the bank, at the same rate in clear and in smoke weather (about 0.031 each 1,000 ticks). Pyrelands' `RM_FE_SmokeChoke` rose only with the smoke weather, the same on both colonists (0.125 and 0.128 at the end). Ignition charges no dose for the weather. Pyrelands charges nothing for the bank. | ONE PRODUCER for each smoke |
| Pyrelands + Ignition | Lung conditions on a pawn in a plume under a smoke sky | That colonist carries Ignition's `RM_SmokeInhalation` and Pyrelands' `RM_FE_SmokeChoke` together. Both lower Breathing. | DOUBLED |
| Explosive Knockback + Ignition | Blast smoke | A Bomb beside dry grass, and a Bomb beside a wall with a colonist, each in the camera's view. Both on: Explosive Knockback drew 9 and 6 smoke puffs; Ignition laid Blast smoke (material 3) of 0.32 and 0.71 at the same blast cells. Each value equals the value with that mod alone. | DOUBLED |
| Explosive Knockback + Ignition | Soot on ground and floors | Both on: Explosive Knockback charred 9 cells of the concrete pad (29 at the bigger blast) and laid its crater or scorch mark; Ignition laid `sootDepth` (up to 0.56) and vanilla ash filth on 21 and 34 cells round the same blasts. Each value equals the value with that mod alone. | DOUBLED |
| Explosive Knockback + Ignition | Soot on walls | The wall's paint read null at +60 and +300 ticks in every configuration, with the wall 1 to 3 cells from the blast. Cause not found: the soot reach of Explosive Knockback, or its paint queue. | COULD NOT LOOK |
| Explosive Knockback + Ignition | Soot on pawns | Explosive Knockback put `RM_KnockbackSoot` on the colonist (the first, damage 50 runs). Ignition has no store for soot on pawns. | ONE PRODUCER (Explosive Knockback) |
| Explosive Knockback + Ignition | Fire after a hot blast | Both on, and Ignition alone: the grass round the bomb lit at the blast tick (`blastLitTick` 62); 30 fires at +300. Explosive Knockback alone: no fire. | ONE PRODUCER (Ignition) |
| Explosive Knockback + Ignition | Knockback | The steel stack landed on the same cell with both on and with Explosive Knockback alone, at damage 50 (map 25,13 to 28,18) and at damage 12 (25,13 to 26,14). With Explosive Knockback off it did not move. The colonist moved 1 cell with both on at damage 50; with Explosive Knockback alone it died at damage 50, so that comparison could not be read. At damage 12 the colonist was not thrown in any configuration. | ONE PRODUCER, unchanged (items measured; a thrown pawn not compared) |
| Both pairs | First exception in `Player.log` | After load of each list: none. After the scenes: none from Ignition, Pyrelands or Explosive Knockback. The only exceptions were vanilla `DrugPolicy.PostLoadInit` errors when the stage save loaded on the Pyrelands-pair list (the save was made on another list). | No CONFLICT |

## What each verdict means for the handoff order

- **Explosive Knockback 0.3.0 stays first, and it is the most urgent.** With both mods loaded, every hot blast in view
  draws two smokes (Explosive Knockback's puffs and Ignition's Blast plume) and lays two soots (the charred floor colour
  and Ignition's soot with ash filth). This is a visible doubling on every explosion. Nothing conflicts: the knockback,
  the throws and the blast scars are unchanged, and the fire after a hot blast is Ignition's alone. So Ignition does not
  have to stand down before the handoff; no player has either mod yet. The handoff removes Explosive Knockback's
  `DrawSmoke` and soot, as the plan says. The wall-soot reading is still owed; the handoff's own tests read it when the
  bars `blast_show_soot_on_things` and `blast_show_soot_on_pawns` move to Ignition.
- **Pyrelands' fire spread is not doubled today.** Ignition's `TryStartFireIn` guard already makes Ignition's edge the
  one spread producer, so Ignition does not need to stand down for spread. But Pyrelands' fire behaviour beside Ignition
  is Ignition's, not Pyrelands' own: on the staged strip the front ran about four times faster than Pyrelands alone,
  Pyrelands' fire-pace setting has no effect, and the front follows Ignition's wind.
- **Pyrelands' wind is the one CONFLICT.** Pyrelands still keeps its own burn-line wind for its fire clock and its front
  placement, while the fire runs on Ignition's wind. When the two winds differ, Pyrelands places and announces a front
  for one wind and the fire runs with another. This is the plan's class 2 work ("a mod that keeps a private wind reads
  Ignition's wind"). Recommendation: put Pyrelands' burn-line wind in the first Wind-contract batch of small reads, as a
  patch version, before Pyrelands 0.3.0.
- **Ash is doubled and waits for Pyrelands 0.3.0.** Two ash stores, two looks, on the same burned ground. The plan
  already moves Pyrelands' ash to Ignition at 0.3.0. Ignition 0.2.0 (foam) can stay between them. The deep ash
  ground is not a second ash: Pyrelands' scorchable grounds burn to the terrain `RM_FE_Ash_Deep` (vanilla `burnedDef`),
  and Pyrelands scope 0.3.0 keeps that terrain and its watered fertility in Pyrelands (`inv_ash_field`). Only the loose
  ash moves. The handoff census names this kept ground one def at a time (`KEPT_ASH_GROUND` in
  `src/RimMandrake/Ignition/selftest_handoff_census.py`); any other ground that burns to ash terrain counts as doubled.
- **Smoke harm is not double-counted.** Each smoke is charged by one mod. Pyrelands' smoke weather and Ignition's plume
  are different smokes, and a pawn in both carries two lung conditions. This is owed at Pyrelands 0.3.0: the smoke
  weather declares to Ignition as weather smoke, and `RM_FE_SmokeChoke` leaves.
- **Ignition's passed version stands.** Its walk ran with Pyrelands' code loaded. Its spread passes were Ignition's
  edge alone. The second ash store on that walk is a Pyrelands handoff item, not a fault of Ignition 0.1.0.

## Repairs made in this run (scene only, no mod)

- The first Explosive Knockback runs read its smoke as 0: its show draws smoke only for a blast in the camera's view
  (`RM_KnockbackShow`, `inView`). The script now jumps the camera to each blast first.
- The colonist died in the first Explosive-Knockback-alone run, so the wall blast now uses damage 12. The wall was moved
  to 1 cell from the colonist, and the Ignition-alone overlay now also turns off Explosive Knockback's show switches.
- Not repaired, below test 1: the scene library's `s.stage` writes one "Tried to SetFactionDirect on Plant_Grass" error
  for each staged plant (`JawaBenchMapTools.cs` `jawa/build_batch`, `SetFactionDirect` without `CanHaveFaction`). It is
  noise only: RimWorld 1.6 `Log.Error` has no message cap, so it hides no other error.
