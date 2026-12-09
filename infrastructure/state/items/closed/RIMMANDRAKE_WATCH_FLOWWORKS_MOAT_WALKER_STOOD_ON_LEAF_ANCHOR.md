# RIMMANDRAKE_WATCH_FLOWWORKS_MOAT_WALKER_STOOD_ON_LEAF_ANCHOR

Evidence reading prepared for the user and Conductor (no mod code, scene code, or north-star bar changed, per the `2026-12-07T14:21:47Z` OWNER note *"read, do not fix ... Change no mod code and no bar for this hunt"* and the `2026-12-07T16:16:12Z` OWNER note *"Moat: I need to see the evidence more closely."*).

## Root cause (measured from committed visit-1 receipts + C# source)

**This is not vanilla RimWorld and not raised-drawbridge pathing.** It is an exact, deterministic interaction of three FlowWorks systems with `sc_moat_walkers`'s `3.0 m` fill depth:

1. **Zero-margin staging depth (`concept_scenes.py:1991, 2046`):**
   - `MOAT_DEEP = 8` notches (`4.0 m`), `MOAT_WATER_M = 3.0` (`60,000 dL`, where `RM_LevelSolve.U = RM_Volume.UnitsPerLevel = 10,000 dL` per `0.5 m` notch).
   - A normal humanlike's climb limit is `K = 2` notches (`1.0 m`, `band = 2`).
   - At `dl = 60,000` (`3.0000 m`), `RM_SwimMath.DugSwimCode(true, 8, 60000)` (`RM_SwimMath.cs:364-376`) computes `whole = (int)(60000 / 10000) = 6` -> `ClimbDepth = 8 - 6 = 2`, which is **on the exact knife-edge** of `StepAllowed(0, 2, K=2) == true`.
   - **Even 1 dL (`0.05 mm`) below `3.0000 m`** drops `whole` from `6` to `5` (`(int)(59999 / 10000) == 5`), snapping `ClimbDepth` from **`2` (`1.0 m`, passable)** to **`3` (`1.5 m`, blocked for `K = 2`)**.

2. **FlowWorks 0.2.0's canal film debits the moat below `60,000 dL` — except at `(68, 60)` beside the drawbridge anchor:**
   - `RM_SheetSettings.canalFilmEnabled = true` (0.2.0 default, `RM_SheetSettings.cs:37`; `retentionCm = 1f` -> `TargetDl = 199 dL` per soil cell, `RM_FilmMath.cs:55`).
   - On the calm site (saved at tick `2`; first `DoPulse` at tick `3` sets `nextPulseTick = 253`), `RM_MapComponent_Excavation.cs:2925, 3446` runs `sheet.EnginePulse()` -> `FilmPass()` `SheetPulseLeadTicks = 10` ticks early, at **`t = 243`**.
   - `FilmPass()` wets up to 2 dry soil cells off each moat bank cell (`2 * 199 = 398 dL`), dropping normal south-bank moat cells `(66, 60)`, `(67, 60)`, `(69, 60)` from `60,000 dL` (`3.00 m`) to **`59,602 dL` (`2.98 m`)**. Confirmed directly in `sc_moat_walkers_20261207T072854.json`: `(69, 60)` reads `water=3.00` at `t=214` (Poll 4) and `water=2.98` at `t=244` (Poll 5).
   - **Why the anchor column `(68, 60)` stayed open longer:** `(68, 59)` holds `RM_SuspensionAnchor_Timber` (`edifice != null`), so `RM_MapComponent_Sheet.ClassifyCell` (`RM_MapComponent_Sheet.cs:228-240`) marks `(68, 59)` as `Kind.Blocked` (`RM_FilmMath.Holds == false`, `RM_FilmMath.cs:73`). The other three cardinal neighbours of `(68, 60)` are excavated moat cells (`Kind.Receiver`, `!Holds`). So `RM_FilmMath.Reach` (`RM_FilmMath.cs:96-107`) assigns **0 film cells** to `(68, 60)` (and likewise to `(68, 63)` beside the north anchor `(68, 64)`). At `t = 243`, `(68, 60)` stays at **`60,000 dL` (`3.0000 m`)**.

3. **`RefreshDugSwim`'s 60-tick cadence (`tick % 60 == 11`, `RM_MapComponent_Excavation.cs:2880`) catches the 10-tick unleveled window:**
   - **`t = 251` (`251 % 60 == 11`, 2 ticks before `DoPulse` at `t = 253`):** `RefreshDugSwim()` publishes **`ClimbDepth = 3`** on `(66, 60)`, `(67, 60)`, `(69, 60)` (`dl <= 59,602`), while **`(68, 60)` and `(68, 63)` remain published at `ClimbDepth = 2` (`dl = 60,000`) for 60 ticks (`t = 251..310`)**.
   - **`t = 253` (`DoPulse`):** `RM_FlowKernel` equalizes the moat ring to **`59,852–59,856 dL` (`2.9926–2.9928 m`, `0.72 cm` below `3.00 m`)**. Confirmed in `072854.json` at `t=274` (`water=2.99`) and in `exp_moat_path_hunt_1/2/3.json` (`(67,60)=59852`, `(68,60)=59856`, `(69,60)=59852`).
   - **`t = 311` (`311 % 60 == 11`):** `RefreshDugSwim()` runs again; `(68, 60)` and `(68, 63)` now have `dl = 59,856 < 60,000` (`whole = 5`), so they flip to **`ClimbDepth = 3`** too. Every cell of the moat ring is now a `1.5 m` cliff (`ClimbDepth = 3 > K = 2`).

## How this explains every observed visit-1 run

| Run / evidence | Pawn speed & start | What happened |
|---|---|---|
| `sc_moat_walkers_20261207T013124.json` | `costX=1.10`, start `(66,54)` | Reached `(66,59)` at `t=184`; step into `(66,60)` landed after `t=251` (`ClimbDepth=3`). `RM_Patch_PathFollower_SuperdeepFloor` (`RM_SuperdeepTrap.cs:1020`) called `ResetToCurrentPosition()`. Between `t=251` and `t=310`, `(68,60)` was the **only** south-bank cell still published at `ClimbDepth=2`, so A* routed him east `66,59 (t=244) -> 67,59 (t=274) -> 68,59 (t=304)` onto the drawbridge anchor. At `t=311`, `(68,60)` also flipped to `ClimbDepth=3` -> `PatherFailed`, `job=Wait` by `t=394` on `(68,59)`. |
| `exp_moat_path_hunt_1.json`, `exp_moat_path_hunt_2.json` | starts `(66,55)` / `(64,53)` | Same repath to `(68,59)` in `t=251..310`; `exp_moat_path.py` first reads at elapsed `300` (`t=394 > 311`), finding him already at `(68,59)` in `job=Wait` with `dl(68,60)=59856` and `dl(67,60)=59852`. |
| `sc_moat_walkers_20261207T054613.json`, `sc_moat_walkers_20261207T072614.json` | slow pawns (`costX=1.84`, `1.66`), start `(66,55)` | Reached `(66,59)` at `t=214`; their slow step timer into `(66,60)` finished **after `t=311`**, when `(68,60)` was already `ClimbDepth=3` too. No open cell existed anywhere on the bank, so `Goto` failed directly at `(66,59)` (`job=Wait` at `t=364` / `t=334`). |
| `sc_moat_walkers_20261207T031352.json`, `072730.json`, `072854.json`, `exp_moat_path_hunt_3.json`, `moat_path_exp2/3/4`, `moat_path_leafcol` | fast pawns (`costX=1.03..1.13`) or closer start `(69,58)` | Stepped into `z=60` **before `t=251`** while `ClimbDepth=2`; swam across `z=60..63` (all `ClimbDepth=3`, step diff 0), then could not step out onto `z=64` (`|0 - 3| = 3 > K=2`), switching to `job=Wait` at `z=63` (`t~600–634`, `arrived=False`) and tiring in place. |

## What this means for the user and Conductor's call

1. **Whether vanilla alone would do the same:** **No.** This is 100% FlowWorks (`FilmPass` + `SheetPulseLeadTicks` + `RM_SwimMath.DugSwimCode` integer-notch floor + `RefreshDugSwim`).
2. **Real gameplay scope (beyond `sc_moat_walkers`):** Under FlowWorks 0.2.0's default `canalFilmEnabled = true`, any dug body filled to an exact half-metre notch loses ~`144 dL` (`0.72 cm`) to bank wetting on its first pulse:
   - A `4.0 m` moat filled to `3.00 m` (`ClimbDepth = 2`, enterable) drops to `2.9928 m` and snaps to `ClimbDepth = 3` (impassable cliff for `K = 2`).
   - A `3.0 m` pit filled to `2.00 m` drops to `1.9928 m < SwimMinWaterMetres` (`2.0 m`), dropping out of `IsDugSwimCell`.
   - A `1.5 m` brim-full pit (`3` notches, `1.50 m`, `WATERED_PIT_FIX_NO_WAY_IN`) drops to `1.4928 m < WadeLiftMinWaterMetres` (`1.5 m`), snapping from `ClimbDepth = 0` to `ClimbDepth = 3` ("no way in").
3. **Options for the decision (lifts `--kind owner` block):**
   - **Mod fix + keep scene:** Give `RM_SwimMath.DugSwimCode` (and/or `SwimMinWaterMetres` / `WadeLiftMinWaterMetres`) a small film-margin hysteresis/tolerance (e.g., matching `RM_LevelSolve.LookStickyMargin` or a few cm), OR prevent `FilmPass` from debiting a dug body across a `0.5 m` climb/swim boundary. Note: `SwimChecks.cs:372` currently asserts *"a part notch never lifts the surface"* (`2.45 m -> 4 notches`), so any tolerance rule is a deliberate physics change.
   - **Keep strict floor physics + repair scene (`SITE`/`HARNESS`):** Keep `RM_SwimMath` strict as tested, class the `05:47` and `07:27` `sc_moat_walkers` runs as `APPARATUS FAULT` / `SITE` (staged `0 dL` above the `1.0 m` cliff under 0.2.0's canal film), and in `concept_scenes.py` either hold `canalFilmEnabled = False` during `_moat_walkers` (as `sc_walk_switch`, `sc_pool_intake_lift`, and `LIVE_SLUICE` already do) or fill above `3.0 m` (`MOAT_WATER_M = 3.5` gives a `0.5 m` wall with `10,000 dL` margin — note that if swimmers can climb out onto `z = 64`, verify whether 4 swim squares still record `tired > 0` before arrival).

## refs
- `src/RimMandrake/FlowWorks/Source/RM_SwimMath.cs:299-376` (`DugSwimCode`, `DugSwimClimbDepth`, `DugWadeLiftDepth`)
- `src/RimMandrake/FlowWorks/Source/RM_FilmMath.cs:55, 73, 96-107, 126-161` (`TargetDl`, `Holds`, `Reach`, `Wet`)
- `src/RimMandrake/FlowWorks/Source/Sheet/RM_MapComponent_Sheet.cs:177-240, 806-873` (`ClassifyCell`, `FilmPass`)
- `src/RimMandrake/FlowWorks/Source/RM_MapComponent_Excavation.cs:2880, 2925, 3446` (`RefreshDugSwim`, `SheetPulseLeadTicks`)
- `src/RimMandrake/FlowWorks/Source/Superdeep/RM_SuperdeepTrap.cs:985-1064` (`RM_Patch_PathFollower_SuperdeepFloor`)
- `src/RimMandrake/FlowWorks/northstar/concept_scenes.py:1991, 2027-2065, 2415-2489` (`_moat_stage`, `_mw_cross`, `_moat_walkers`)
- `design/concepts/FlowWorks/version/in_game/visit_1/evidence/sc_moat_walkers_20261207T{013124,031352,054613,072614,072730,072854}.json`
- `design/concepts/FlowWorks/version/in_game/visit_1/evidence/exp_moat_path_hunt_{1,2,3}.json`

## What the card said

<!-- answered 2026-12-09T09:06:17Z; recorded by `note` (OWNER); written by rimflow, never by hand -->

**Question:** In the FlowWorks moat test, a colonist ordered into the moat stood still for 3,600 ticks and never entered. The cause is measured, and it needs your ruling. A moat is dug 4.0 m deep and filled to exactly 3.0 m. A swimmer can climb at most 1.0 m (2 half-metre steps) between bank and water. At exactly 3.0 m the gap is 1.0 m, so the moat is passable. The 0.2.0 canal film (a thin layer of water that soaks into the dry soil beside a canal) takes 0.72 cm off the moat. The swim code counts whole half-metre steps and rounds down, so 2.9928 m counts as 2.5 m deep. The gap becomes 1.5 m and every moat cell turns into a cliff. A drawbridge anchor cell kept 3.0 m for about 60 ticks, which is why it looked like anchor pathing. Real players who dig exactly to 3.0 m could hit the same wall. (Hard to read? Type STE, Binding or Both for a rewrite.) What should we do about the moat?
**Picked:** Add a small tolerance to the swim code
**Its description:** Why: a 0.72 cm debit should not create a 0.5 m cliff. Buys: moats dug and filled by hand stay passable, and the test scene passes as staged. Costs: a code change in FlowWorks 0.2.0 that needs offline tests and a fresh read, and it loosens the strict whole-step rule. (Recommended: the cliff is an artifact of rounding, not physics.)
**Other options:** Keep the strict rule; stage the test deeper · Keep the strict rule; warn the player

**Owed by this card** (the close names where each was done or filed): needs offline tests
