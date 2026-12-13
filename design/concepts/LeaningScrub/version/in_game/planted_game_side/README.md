# LeaningScrub 0.1.0: five game-side plants owed at Stage 6

Item: `RIMMANDRAKE_PLANT_LEANINGSCRUB_GAME_SIDE_FAULTS_AT_STAGE_SIX`. Source of the plants:
`design/concepts/LeaningScrub/version/blind_challenge/cycle_1/lane2/planted_faults.json` (blind cycle 1, lane 2), where every
offline suite stayed green on each of them (`planted_results.jsonl`).

Each `<plant id>.diff` in this folder is that plant as a unified diff made against the source of 2026-12-13
(`git apply --check` rc 0 on bd5952a3fe for all five). A live run applies one diff, builds the owning mod
(`python3 src/RimMandrake/Utils/winbuild.py <Mod>`), deploys it to the game it holds, visits the named range scene, records
the reading, then restores the source (`git apply -R`) and rebuilds the real DLL. The real build must read PASS on the
same scene.

## The question per plant: does the Stage 6 route read the planted behaviour?

Stage 6 decides these checks on the saved quiet range (`src/RimMandrake/LeaningScrub/saved_range.py` `read`), not
through the older `validation.py` entries. The table gives, per plant, the range scene, what the range reader executes,
and the predicted reading under the plant, from a static read of the code (no game ran).

| plant | owning mod | check / range scene | predicted under the plant (static read) |
|---|---|---|---|
| PF_GS_FUEL_CANE_HEAT_ALWAYS | LeaningScrub | sc_cane_fuel / loaded_colony | see below |
| PF_GS_ECONCAPTURE_DROPS_SPLIT_CONSUME | LeaningScrub | sc_economy_production_observer / loaded_colony | see below |
| PF_GS_WITNESS_IDENTITY_WITHOUT_CONTACT | EnvironmentalHazards | sc_maker / fire_accountability | see below |
| PF_GS_WITNESS_SEES_THROUGH_WALLS | EnvironmentalHazards | sc_maker / fire_accountability | see below |
| PF_GS_ROUTE_ALLOWS_AFTER_END | EnvironmentalHazards | sc_ordered_travel / home_routes_expedition | see below |

### PF_GS_FUEL_CANE_HEAT_ALWAYS: predicted GREEN on the Stage 6 route (a wrong scene)

- The plant passes `total` for `premium` to `RM_FuelKernel.HeatFactor` in `RM_CompMaterialFuel.HeatFactor`
  (`Source/RM_MaterialFuel.cs`). `Patches/RM_MaterialFuel.xml` adds the comp to every refuelable whose fuel filter takes
  `WoodLog`, and `HeatTranspiler` scales every `CompHeatPusher` tick by the factor. So under the plant every wood fire,
  stove and heater of every colony pushes `premiumCaneHeatFactor` (1.25x) heat on plain wood, and cane heats no harder
  than wood.
- The Stage 6 route: `saved_range.loaded_readings` sets the `cane_fuel` and `premium_dead_cane` bars to the joined
  colony walk's value. `colony_walk.py` reads fuel credit, burn, mixed segments and premium remaining on the
  `FueledStove` (which has a `CompHeatPusherPowered`, 4 heat/s), but reads no heat or temperature at all
  (`grep -i "heat\|temp" colony_walk.py colony_walk_range.py`: no line). Nothing in the route reads the planted path.
- The original entry `validation.py scene_cane_fuel` did read it: three walled 5x5 campfire rooms (cane, wood, wood),
  `_fuel_offences` requires the cane room to warm more than wood + 0.3 C. Under the plant both warm alike, so the old
  entry goes red. The range dropped that clause.
- Repair owed (HARNESS, in the range): a heat clause on the `loaded_colony` route that compares a cane-burning heat
  pusher against a matched wood-burning one in sealed rooms at the same start temperature, PASS when cane's rise exceeds
  wood's, FAIL when they read alike; and a wood-only control whose rise matches an unpatched campfire's.

### PF_GS_WITNESS_SEES_THROUGH_WALLS: predicted RED on the Stage 6 route (game decides the timing)

- Route: `saved_range.py` maps `fire_accountability` to `fire_family_range`; `fire_family_range.read` runs `maker()`
  and `saved_range.fire_readings` sets `maker` and `fire_maker_witness_trail` to FAIL on any `maker_offences`.
- `fire_family_range.py` builds a granite wall at bay x=145 with one gap; the herd stays west of it while the maker
  escapes east through the gap. Under the plant the herd's pursuit refreshes its contact through the wall
  (`RM_WitnessEvidence.cs` `Sees` without `GenSight.LineOfSight`). `collect_runtime_observers.py` emits the sight event
  with `los=false`, `witness_observer.py` refuses the refreshed `justified` ("debug ID/status/age disagrees"), and
  `fire_family_protocol.py` `require(normal['outcome']=='PASS')` fails the direct or reload arm.
- Only the game says whether one herd member comes within 24 cells of the maker while the wall blocks sight during the
  escape and `further` windows; the geometry makes it likely.

### PF_GS_WITNESS_IDENTITY_WITHOUT_CONTACT: predicted GREEN on the Stage 6 route (a wrong scene)

- The planted line (`RM_WitnessEvidence.cs`, trail-following branch: `maker.Position.InHorDistOf(trace.cell,1f)` made
  999f) matters only for a contact that is not yet identified. Every herd contact is made at `Record` with
  `identified=true`; contacts live 600 ticks (`contactLoss`) and the direct and reload arms span about 360 ticks, so no
  contact lapses and is picked up again unidentified. No arm stages a stale trail, a gap trail, or an observer that
  meets the act at its source only after it happened.
- The checks that would catch it exist and never get the case: `collect_runtime_observers.py` ("identified without
  physical contact": distance <= 1 and sight) and `witness_observer.py` `follow_contact`.
- The original `validation.py scene_maker` reads the same `maker_offences`, so it stays green too.
- Repair owed (HARNESS, in the range): one arm where an observer first meets the act at its source after `Record`
  (acquisition at the source, `identified=false`), follows the fresh trail, and sees the maker within `trailRadius` but
  more than one cell from the trace it follows. PASS: the observer never names the maker; FAIL: it does.

### PF_GS_ECONCAPTURE_DROPS_SPLIT_CONSUME: predicted RED on the Stage 6 route, under the colony-walk bars

- The capture patches `Thing.SplitOff` (`RM_EconomyCapture.cs`) over every non-compressible item of the map
  (`economy_capture.py`). Inside the walk's `pre` window (`colony_walk.py` `run_arm`, from `begin('pre',...)` to
  `pre_packet=self.finish()`), `craft('hand_bench')` takes 40 `RM_FuzzFiber` from an 80-fiber stack and `cook()` takes
  rice from a 75-rice stack: both are native splits, so the planted line would have run.
- `finish()` passes the packet to `economy_capture.evaluate`; its source-stack reconciliation (`validation.py`
  `_economy_offences`, `abs(count - want) > 1e-6`) reports the split stack as uncounted, `finish()` raises, the walk
  reads FAIL, and `saved_range.loaded_readings` puts FAIL on `colony_walk`, `cane_fuel`, `smother_claim` and the other
  walk-bound bars. `persistence_cycles.py` / `persistence_protocol.py` evaluate a second packet (the felt-for-blanket
  split), which would land FAIL on `save_aliases`.
- The red arrives under the colony-walk bars, not under `economy_observer` (not a range bar). One link rests on the
  engine: a partial-stack pickup calls `SplitOff` and returns a new Thing (`ThingOwner.TryAdd(item, count)`).

### PF_GS_ROUTE_ALLOWS_AFTER_END: no game tick can see it (an equivalent fault in play); a guard holds instead

- `Allows` (`RM_ExpeditionRoute.cs`) is reached only through `RM_ExpeditionRoute.Allowed(pawn)` and
  `RM_RuntimeEvidenceExports.ReadToken`, both of which take `pawn.jobs.curDriver as RM_JobDriver_ExpeditionRoute` and
  require `actual.CurJob == job`.
- Vanilla `Pawn_JobTracker.CleanupCurrentJob` (1.6) sets `curDriver.ended = true`, then runs `curDriver.Cleanup`
  (the driver's global finish actions and its current toil's cleanup), then `ClearDriver()` and `curJob = null`. So a
  driver with `ended == true` is current only inside its own finish actions. `RM_JobDriver_ExpeditionRoute` adds none
  (`grep -n "FinishAction" RM_ExpeditionRoute.cs`: no line), so no reachability or path call can ask `Allows` in that
  window, and no tick or bridge read lands there.
- Both the Stage 6 route (`home_routes_protocol.py` cancel branch: token null after `jawa/stop_job`, then
  `after_cancel` cell checks) and the old `scene_ordered_travel` would stay green on the plant, and so would any scene.
- The ending is "proved unreachable": the guard check is `path-lacks:src/RimMandrake/EnvironmentalHazards/Source/RM_ExpeditionRoute.cs::FinishAction`.
  A finish action added to the expedition driver opens the window, and then a live or offline catcher for this plant
  is owed.

## Where each plant stands

| plant | Stage 6 route today | owed |
|---|---|---|
| PF_GS_ECONCAPTURE_DROPS_SPLIT_CONSUME | predicted red | the live red on the plant and green on the real build (`loaded_colony`) |
| PF_GS_WITNESS_SEES_THROUGH_WALLS | predicted red | the live red on the plant and green on the real build (`fire_accountability`) |
| PF_GS_FUEL_CANE_HEAT_ALWAYS | predicted green: wrong scene | the heat clause on `loaded_colony`, then both live readings |
| PF_GS_WITNESS_IDENTITY_WITHOUT_CONTACT | predicted green: wrong scene | the unidentified-acquisition arm on `fire_accountability`, then both live readings |
| PF_GS_ROUTE_ALLOWS_AFTER_END | unreachable by any game tick | nothing while the guard check holds |

Record each live reading as one line of `readings.jsonl` here; `check_readings.py <plant>` is the outcome check
(selftest: `selftest_check_readings.py`).
