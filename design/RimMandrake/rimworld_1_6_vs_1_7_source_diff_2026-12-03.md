# RimWorld 1.6 against 1.7: the game code that our mods patch, call and draw with (2026-12-03)

Item `RIMMANDRAKE_BUILD_OWN_SOURCE_INDEX_ONE_SIX_AND_ONE_SEVEN`. The builds: **1.6.4871 rev590** (a copy of
ArchSmall's install) and **1.7.5028 rev893** (ArchBig's Steam install). Inputs, tools and hashes:
`src/RimMandrake/Utils/source_index/PROVENANCE_1.6.4871.md` and `PROVENANCE_1.7.5028.md`.

## Short answer

**For the game code, 1.7 is close to "only a load". It is not even a rebuild. One real code break, two
diagnostic readouts and two debug tracers change. Drawing is the open question.**

- **Every game method that our Harmony patches target exists in 1.7, with the same signature.** That is 305 methods,
  patched from 36 of our DLLs. 289 have byte-identical IL. 10 differ only in IL that decompiles to the same C#. 6 differ
  in C# text only as compiler noise (`string.Format` became an interpolated string, a local was renamed; each one read
  side by side). [measured]
- **No method that one of our transpilers reads changed**, even in its short branch forms (`blt` against `blt.s`, the
  known cause of a silent transpiler miss on 1.7). [measured]
- **Harmony 3's stricter argument check finds nothing.** `__instance` types, `__result` types, `___field` injections
  and named arguments were checked in all 448 attribute patch classes on both builds: 0 problems. The checker was
  seen red on planted faults first. [measured]
- **Every game type, method and field that our code calls binds on 1.7** (6,341 distinct members). Every override of
  a game method (3,793) still has its base method, and no game base class or interface gained an abstract member.
  [measured]
- **One real break: FlowWorks.** `RM_Swim.Patch` (`src/RimMandrake/FlowWorks/Source/Swimming/RM_Swim.cs:1042-1044`)
  calls `new NativeArray<ushort>(NativeArray<ushort>, Allocator)`. 1.7's `UnityStubs.dll` has no such constructor.
  It has `(T[], Allocator)`, `(int, Allocator, NativeArrayOptions)` and a pointer form. [measured] So on 1.7 that code
  fails with a `MissingMethodException` when it is reached: at the call, or when the method is compiled.
  [guess ~85%: Ludeon's `LaxMemberSignatures` switch covers signature mismatches, not an absent overload.] The method runs when dug cells change the swim grid. A fix that builds and runs on
  both versions: allocate with `(n, Allocator.Persistent, NativeArrayOptions.UninitializedMemory)`, then `CopyFrom(src)`.
  Both members exist in 1.6 Unity and in the 1.7 stubs. Filed as an item.
- **Two diagnostic readouts read empty on 1.7.** `Shader.GetPropertyName` and `Shader.GetPropertyType` are pure stubs in
  1.7: each logs a stub warning and returns `""` or `Float`. Our callers are `RM_WorldLook.ShaderProps`
  (BiomesShell, a world-look readout) and `MovingDunesTintProof` (a proof). Neither changes play. [measured]
- **Two debug tracers lose their target.** NullTexTrace patches the 12-argument `GUI.DrawTexture`. 1.7 has none of
  the three long overloads that it names. LoadTracer brackets `GlobalTextureAtlasManager.BakeStaticAtlases`, the one
  patched game method whose body changed in substance (below). [measured]
- **What this reading cannot answer: drawing.** The game code above the Unity API is the same, but under it 1.7
  replaces Unity with Waylith. All 47 Unity types and 265 Unity members that our code uses exist in `UnityStubs.dll`,
  and each body does work. The two shader readouts above are the only exceptions. Whether a mesh, material or texture
  looks the same on 1.7 is a question for a look in game, not for this page. Gimme Some Slack is the first case
  (§Gimme Some Slack). [measured for presence; UNMEASURED for the picture]

What the move to 1.7 then asks of our code, by this reading: fix FlowWorks' one constructor. Then load each mod on
1.7, look at the drawing mods, and read the log for Harmony refusals that a static reading cannot predict, such as
inlining. A rebuild for `net10.0` is needed only to declare 1.7 in `About.xml` and to build for both versions. Ludeon
says that 1.6 DLLs load on 1.7 unchanged (`design/RimMandrake/rimworld_1_7_modder_research_2026-12-03.md` fact 4).

## The one game method with a real change

`Verse.GlobalTextureAtlasManager.BakeStaticAtlases()`, same signature. In 1.7 it sorts its build queue by texture
path, reserves an 8-pixel border per texture (`(width + 8) * (height + 8)`), adopts pages from an atlas cache, and
at the end evicts the source textures of the static atlases:

```
evictableSources = (from texture in staticTextureAtlases.SelectMany((StaticTextureAtlas atlas) => atlas.Members) ...
Waylith.Rendering.Texture2D.EndDeferredLoading(LeavesSourceEvicted);
...
EvictAtlasSourceTextures();
```

Only LoadTracer (a debug tracer) patches it. The eviction matters more widely: on 1.7, a texture that went into a
static atlas may no longer hold its pixels in memory. Three of our mods read pixels (`GetPixels`, `ReadPixels` or
`GetRawTextureData`): FlowWorks, Graffiti and RustChrome. Whether they read an atlased game texture is not measured
here.

Removed from `Assembly-CSharp` (types and signatures compared before bodies): Unity's image effects (1.6 kept them in
`Assembly-CSharp-firstpass.dll`), Burst call stubs, the runtime audio clip loader, five private texture-atlas
helpers, `SteamDeck.IsVR`, `ResolutionUtility.borderlessFullscreenCached`, and two fields of the mod content
loader. Added: `MaterialDef`, `ShaderDef`, `ShaderDefRegistry`, `ShaderWarmup`, the material property types,
`LudeonTK.GenTexture` and the frame profiler UI. Of the 9,759 named types of 1.6 (`Assembly-CSharp` and its firstpass), 9,615 keep exactly the same methods,
fields and base type. None of the removed members is one that our code calls.

## Method

- Decompiler: `ilspycmd` 11.2.0.10050. Our old `ilspycmd` 8.2 throws on the 1.7 assembly. The C# projects are under
  `D:\ClaudeWork\build\rimworld-source\<version>\` and stay there: they are Ludeon's code.
- Comparison: a new tool, `src/RimMandrake/Utils/source_index/gameversiondiff/` (Mono.Cecil 0.11.6 and
  ICSharpCode.Decompiler 9.1). It reads our 77 committed mod DLLs, not our source text. A target written as a
  string, or reached through `nameof`, is read exactly as the compiler stored it. For each DLL it resolves, on both
  builds:
  - each `[HarmonyPatch]` target (class and method attributes merged, `MethodType` and argument types applied);
  - each target named by an `AccessTools.*` call or by `typeof(T).GetMethod/GetField/GetProperty("name")` in IL;
  - each type, method and field reference into `Assembly-CSharp`, `UnityEngine.*` and `Unity.*`;
  - each class of ours that subclasses a game type: its base type, the base method of each override, and the
    abstract members of the 1.7 base chain.
- Bodies are compared in three steps: IL with short forms expanded, then raw IL, then (only when the IL differs) the
  decompiled C# of both builds with compiler-made names masked. A difference that survives all three is written to
  a file and read by eye. `src/RimMandrake/Utils/source_index/body_readings.json` holds each reading.
- Harmony 3 argument check: for each attribute patch, `__instance` must be the target type or a base of it,
  `__result` the target's return type, `___name` a field of the target type, and any other argument a parameter name
  of the target. A pass-through postfix is allowed. Seen red on a planted DLL with a wrong `__instance`, a wrong
  `__result`, an unknown argument and an unknown field; green on a correct patch of the same target.
- Unity stubs: each 1.7 `UnityStubs` member that our code calls is classed by its own IL as `implemented`, `throws`,
  `empty`, `stub-logs-returns-default` or `implemented-with-stub-warning`. A call that a stub forwards into
  Waylith is not followed.
- Reproduce: `src/RimMandrake/Utils/source_index/README.md`.
- Why not pardeike's DecompilerServer: its README (read on 2026-12-03, https://github.com/pardeike/DecompilerServer)
  describes an MCP server that lets an agent browse and compare assemblies one question at a time. This page needed a
  census of every target in 77 DLLs against two builds, with a body comparison for each target. A batch tool gives
  that in one run of about 10 seconds, and its `report.json` stays as the evidence. DecompilerServer was not
  installed. It can still serve an agent that ports one mod.

### What the tool could not read, and why that does not hide a game target

- 367 `AccessTools` or reflection sites take their type or name from a variable. Nearly all of them are bridges to
  other mods: FlowWorks, Ninefold, Quarry, Large Pawns, VFE PipeSystem, and the fog settings of another mod (`CaiFogOff`). A game target among them was read
  by hand from source: `RM_Swim`, `RM_SubmergeDraw`, `RM_PitRooms`, `Patch_ChillFireBan`, `RM_PitPrisonCare`,
  `HugePlantCutting` and the transpilers applied by hand. `extra_targets.txt` lists those game types for the tool:
  87 methods, all with the same IL, or compiler noise in two.
- 14 attribute patches use `TargetMethod()`. Their `AccessTools` calls are in the tables, or are in `extra_targets.txt`.
- 14 attribute patches target our own types or other mods' types (`PipeSystem.*`, `RimWorldRealFoW.*`). They are not
  game code.

## Gimme Some Slack

Gimme Some Slack makes the power conduit invisible and draws its own cords. Its drawing is mostly a
`SectionLayer` (`SectionLayer_RM_MessyCords`, `SectionLayer_RM_AerialGround`), a `Graphic_Multi` subclass
(`Graphic_WallLampLook`), GenDraw lines and rings, `Printer_Plane`, `MaterialPool.MatFrom`, `MeshPool.plane10`,
`Graphics.DrawMesh` and `LayerSubMesh` vertex lists. On 1.7:

- **All 1,031 of its references into the game and Unity bind**, the drawing ones included: `Graphic`,
  `GraphicData`, `GraphicDatabase.Get<T>`, `Graphic_Linked.SubGraphic`, `Graphic_Multi.Mat*`, `MaterialPool`,
  `MaterialRequest`, `MeshPool`, `Printer_Plane.PrintPlane`, `Section`, `SectionLayer`, `LayerSubMesh`,
  `ShaderDatabase.Transparent`/`MoteGlow`, `ShaderTypeDefOf.Cutout`, `GenDraw`, `Altitudes`, `PowerNetGraphics`,
  `SectionLayer_ThingsPowerGrid`. [measured]
- **Its 31 Harmony patches of game methods** (the wire piece printer `PowerNetGraphics.PrintWirePieceConnecting`,
  `MapDrawer.MapMeshDirty`, `Thing.Graphic`, `Building_PowerSwitch.Graphic`, `Designator_Build` hooks, the power net
  makers, `PathGrid.CalculatedCostAt` and the rest) all target methods with byte-identical IL. [measured]
- **Each of its overrides** (`SectionLayer.Regenerate`, `DrawLayer`, `Visible`, `GetBoundaryRect`; `Graphic_Multi`'s
  `MatNorth/East/South/West`, `EastFlipped`, `WestFlipped`, `GetColoredVersion`; the comps, map components, work giver
  and job driver) overrides a base method with byte-identical IL. [measured]
- **The Unity calls it makes all exist and do work in 1.7's stubs**: `Mesh` (`SetVertices`, `SetUVs`, `SetTriangles`,
  `MarkDynamic`, `RecalculateBounds`, `indexFormat`), `Material(Material)`, `renderQueue`, `mainTexture`,
  `Graphics.DrawMesh(Mesh, Matrix4x4, Material, int)`, `Texture2D(int, int, TextureFormat, bool)`,
  `LoadRawTextureData`, `Apply`, `GUI.DrawTexture(Rect, Texture, ScaleMode)`. [measured]
- **What it meets that this page cannot judge**:
  - The engine under those calls is Waylith on Vulkan, not Unity.
  - `SwitchLightDraw` builds the switch lamp from raw RGBA32 bytes with row 0 at the bottom ("Unity's
    LoadRawTextureData order", `Core/SwitchLampArt.cs:37`). 1.7's `LoadRawTextureData` decodes the bytes through
    `AssetBundleTextures.ConvertUnityLevels`, a decoder for Unity's layout, so the lamp should draw the right way up.
    [guess ~75%]
  - Its cords and lamp use only vanilla shaders, through `ShaderDatabase` and `ShaderTypeDef`, so the GLSL rules for
    a mod's own shaders do not apply.
  - A look at the cords, the lamp and the aerial lines on ArchBig (1.7) settles all three. That look is UNMEASURED.

## Patched game methods (Harmony attributes)

Each row is one game method that a `[HarmonyPatch]` attribute of ours targets. "Same" in the 1.7 column means that
the type exists and a method with the same name, parameter types and return type exists. The body column compares
1.6.4871 with 1.7.5028.
| game method | patch | our mod(s) | type and signature in 1.7 | body 1.6 -> 1.7 |
|---|---|---|---|---|
| `RimWorld.BeautyUtility.CellBeauty` | Postfix | LuminousPigment | same | same IL |
| `RimWorld.Bill.IsFixedOrAllowedIngredient` (Verse.Thing) | Postfix | LuminousPigment | same | same IL |
| `RimWorld.Bill.PawnAllowedToStartAnew` | Postfix | RustCathedral.Hum | same | same IL |
| `RimWorld.Bill_Production.Notify_IterationCompleted` | Postfix | FlowWorks | same | same IL |
| `RimWorld.Bill_Production.ShouldDoNow` | Postfix | ColdStorage, FlowWorks | same | same IL |
| `RimWorld.BiomeWorker_Scarlands.GetScore` | Postfix | Warscar | same | same IL |
| `RimWorld.BuildCopyCommandUtility.BuildCopyCommand` | Prefix | FlowWorks, GimmeSomeSlack | same | same IL |
| `RimWorld.Building_Door.GetInspectString` | Postfix | TerminalBiomes | same | same IL |
| `RimWorld.Building_Door.PawnCanOpen` | Postfix | TerminalBiomes | same | same IL |
| `RimWorld.Building_GravEngine.CanLaunch` | Postfix | KeelHoist, TerminalBiomes | same | same IL |
| `RimWorld.Building_Heater.TickRare` | Prefix | LanternDeeps | same | same IL |
| `RimWorld.Building_PowerSwitch.Graphic` (getter) | Postfix | GimmeSomeSlack | same | same IL |
| `RimWorld.Building_SteamGeyser.SpawnSetup` | Postfix | FlowWorks | same | same IL |
| `RimWorld.Building_Trap.KnowsOfTrap` | Postfix | KineticArms | same | same IL |
| `RimWorld.Building_WorkTable.CurrentlyUsableForBills` | Postfix | DivingInteraction | same | same IL |
| `RimWorld.Building_WorkTable.UsableForBillsAfterFueling` | Postfix | ColdStorage, DivingInteraction, SolarMirrors | same | same IL |
| `RimWorld.CompAbilityEffect_Teleport.Apply` | Postfix | FlowWorks | same | same IL |
| `RimWorld.CompDeepScanner.CanUseNow` (getter) | Postfix | DeepDrill | same | same IL |
| `RimWorld.CompDeepScanner.ChooseLumpThingDef` | Postfix | DeepDrill, LanternDeeps, RustCathedral.Walls | same | same IL |
| `RimWorld.CompDeepScanner.DoFind` | Finalizer, Prefix | DeepDrill | same | same IL |
| `RimWorld.CompExplosive.Detonate` | Prefix | DivingInteraction | same | same IL |
| `RimWorld.CompFireOverlay.PostDraw` | Prefix | DivingInteraction | same | same IL |
| `RimWorld.CompLowPowerInSpace.CompInspectStringExtra` | Postfix | DivingInteraction | same | C# differs: compiler noise (string.Format became an interpolated string) |
| `RimWorld.CompPower.ConnectToTransmitter` | Prefix | GimmeSomeSlack | same | same IL |
| `RimWorld.CompPowerPlantSolar.DesiredPowerOutput` (getter) | Postfix | SolarMirrors | same | same IL |
| `RimWorld.CompRefuelable.CompInspectStringExtra` | Postfix | DivingInteraction | same | C# differs: compiler noise (a local renamed (arg to value)) |
| `RimWorld.CompRefuelable.ConsumeFuel` | Prefix | DivingInteraction | same | same IL |
| `RimWorld.CompRefuelable.ShouldBeLitNow` | Postfix | DivingInteraction, LuminousPigment | same | same IL |
| `RimWorld.CompRottable.CompInspectStringExtra` | Postfix | ColdStorage | same | C# differs: compiler noise (string.Format became an interpolated string) |
| `RimWorld.CompRottable.TickInterval` (Int32) | Prefix | ColdStorage | same | same IL |
| `RimWorld.CompRottable.TicksUntilRotAtCurrentTemp` (getter) | Postfix | ColdStorage | same | same IL |
| `RimWorld.CompShield.PostPreApplyDamage` | Postfix | ExplosiveKnockback | same | same IL |
| `RimWorld.CompSpawner.TryDoSpawn` | Prefix | RustCathedral.Hum | same | same IL |
| `RimWorld.Designator_AreaBuildRoof.CanDesignateCell` | Postfix | GimmeSomeSlack | same | same IL |
| `RimWorld.Designator_Build.CanDesignateCell` | Prefix | FlowWorks | same | same IL |
| `RimWorld.Designator_Build.DesignateSingleCell` | Prefix | FlowWorks | same | same IL |
| `RimWorld.Designator_Build.DrawMouseAttachments` | Postfix | GimmeSomeSlack | same | same IL |
| `RimWorld.Designator_Build.ProcessInput` | Postfix | FlowWorks, GimmeSomeSlack | same | same IL |
| `RimWorld.Designator_Build.ThingStyleDefNonPreceptSource` (getter) | Postfix | FlowWorks, GimmeSomeSlack | same | same IL |
| `RimWorld.Designator_Build.Visible` (getter) | Postfix | ColdStorage | same | same IL |
| `RimWorld.Designator_Place.SelectedUpdate` | Prefix | FlowWorks | same | same IL |
| `RimWorld.Dialog_BillConfig.DoWindowContents` | Postfix | FlowWorks | same | same IL |
| `RimWorld.Dialog_EnterPortal.AddPawnsToTransferables` | Postfix | KeelHoist | same | same IL |
| `RimWorld.Dialog_StylingStation.ApplyApparelColors` | Postfix | LuminousPigment | same | same IL |
| `RimWorld.Dialog_StylingStation.DrawApparelColor` | Postfix | LuminousPigment | same | same IL |
| `RimWorld.DigUtility.PassBlockerJob` | Prefix | FlowWorks | same | same IL |
| `RimWorld.DoorUtility.DoorRotationAt` | Postfix | FlowWorks | same | same IL |
| `RimWorld.DropCellFinder.IsGoodDropSpot` | Postfix | FlowWorks | same | same IL |
| `RimWorld.Filth.DeSpawn` | Prefix | ExplosiveKnockback | same | same IL |
| `RimWorld.Fire.DeSpawn` | Postfix | DivingInteraction | same | same IL |
| `RimWorld.Fire.SpawnSetup` | Postfix | DivingInteraction, FlowWorks | same | same IL |
| `RimWorld.Fire.TickInterval` | Finalizer, Prefix | DivingInteraction, Ignition | same | same IL |
| `RimWorld.Fire.TrySpread` | Prefix | Ignition | same | same IL |
| `RimWorld.FireUtility.ChanceToStartFireIn` | Postfix | FlowWorks | same | same IL |
| `RimWorld.FireUtility.TryAttachFire` | Finalizer, Prefix | DivingInteraction | same | same IL |
| `RimWorld.FireUtility.TryStartFireIn` | Finalizer, Prefix | DivingInteraction, Ignition | same | same IL |
| `RimWorld.FishingUtility.GetCatchesFor` | Transpiler | SeaShores | same | same IL |
| `RimWorld.FleckMaker.ThrowAirPuffUp` | Prefix | FlowWorks | same | same IL |
| `RimWorld.FleeUtility.FleeLargeFireJob` | Postfix | Ignition | same | same IL |
| `RimWorld.FloatMenuOptionProvider_DraftedMove.GetSingleOption` | Finalizer, Prefix | FlowWorks | same | same IL |
| `RimWorld.FloatMenuUtility.GetMeleeAttackAction` | Postfix | FlowWorks | same | same IL |
| `RimWorld.FoodUtility.GetPreyScoreFor` | Postfix | TheForge | same | same IL |
| `RimWorld.Frame.CompleteConstruction` | Postfix, Prefix | FlowWorks, GimmeSomeSlack | same | same IL |
| `RimWorld.GameCondition_ToxicFallout.DoCellSteadyEffects` | Prefix | Warscar | same | same IL |
| `RimWorld.GenConstruct.CanBuildOnTerrain` | Postfix | FlowWorks | same | same IL |
| `RimWorld.GenConstruct.CanConstruct` (Verse.Thing, Verse.Pawn, Boolean, Boolean, Verse.JobDef) | Postfix | FlowWorks | same | same IL |
| `RimWorld.GenConstruct.CanPlaceBlueprintAt_NewTemp` | Postfix | FlowWorks | same | same IL |
| `RimWorld.GenConstruct.PlaceBlueprintForBuild` | Prefix | FlowWorks | same | same IL |
| `RimWorld.GenGuest.PrisonerRelease` | Postfix | RaidRedesigner | same | same IL |
| `RimWorld.GenStep_GravshipMarker.Generate` | Postfix | GravshipLanding | same | same IL |
| `RimWorld.GenStep_RocksFromGrid.Generate` | Finalizer, Postfix, Prefix | Minerals | same | same IL |
| `RimWorld.GenStep_ScatterLumpsMineable.CalculateFinalCount` | Postfix | Minerals | same | same IL |
| `RimWorld.GravshipPlacementUtility.ClearArea` | Prefix | RM_HugeThings | same | same IL |
| `RimWorld.GravshipUtility.GenerateGravship` | Prefix | FlowWorks, RustCathedral.Hum | same | same IL |
| `RimWorld.GravshipUtility.PreLaunchConfirmation` | Postfix, Prefix | GimmeSomeSlack | same | same IL |
| `RimWorld.GravshipUtility.TryGetPathFuelCost` | Postfix | DivingInteraction | same | same IL |
| `RimWorld.GuestUtility.Notify_PrisonerEscaped` | Postfix | RaidRedesigner | same | same IL |
| `RimWorld.Ideo.MembersCanBuild` | Postfix | FlowWorks | same | same IL |
| `RimWorld.IncidentWorker.ChanceFactorNow` | Postfix | TileFeatures | same | same IL |
| `RimWorld.IncidentWorker.TryExecute` | Postfix | Aftermath | same | same IL |
| `RimWorld.IncidentWorker_DeepDrillInfestation.CanFireNowSub` | Postfix | RustCathedral.Hum | same | same IL |
| `RimWorld.IncidentWorker_Raid.PostProcessSpawnedPawns` | Postfix | FlowWorks | same | same IL |
| `RimWorld.IncidentWorker_Raid.TryGenerateRaidInfo` | Postfix | Aftermath | same | same IL |
| `RimWorld.IntermittentSteamSprayer.SteamSprayerTick` | Finalizer, Prefix | FlowWorks | same | same IL |
| `RimWorld.JobDriver_Deconstruct.FinishedRemoving` | Finalizer, Prefix | Wreckage | same | same IL |
| `RimWorld.JobGiver_AIBreaching.TryGiveJob` | Postfix | FlowWorks | same | same IL |
| `RimWorld.JobGiver_AIGotoNearestHostile.TryGiveJob` | Postfix | FlowWorks | same | same IL |
| `RimWorld.JobGiver_PrisonerEscape.TryGiveJob` | Prefix | FlowWorks | same | same IL |
| `RimWorld.JoyGiver_GoSwimming.TryGiveJob` | Postfix | FlowWorks | same | same IL |
| `RimWorld.KidnappedPawnsTracker.Kidnap` | Postfix | RaidRedesigner | same | same IL |
| `RimWorld.MainTabWindow_Research.VisibleResearchProjects` (getter) | Postfix | WreckedMachines | same | same IL |
| `RimWorld.Mineable.DestroyMined` | Postfix, Prefix | CrackedLands, Warscar | same | same IL |
| `RimWorld.Mineable.TrySpawnYield` (Verse.Map, Boolean, Verse.Pawn) | Postfix, Prefix | FlowWorks | same | same IL |
| `RimWorld.MultiPawnGotoController.Draw` | Prefix | FlowWorks | same | same IL |
| `RimWorld.MultiPawnGotoController.RecomputeDestinations` | Postfix | FlowWorks | same | same IL |
| `RimWorld.NoxiousHazeUtility.IsExposedToNoxiousHaze` (Verse.Thing, Verse.IntVec3, Verse.Map) | Prefix | Warscar | same | same IL |
| `RimWorld.OverlayDrawer.DrawOverlay` | Prefix | FlowWorks | same | same IL |
| `RimWorld.Page_CreateWorldParams.Reset` | Postfix | PlanetPresetPrime | same | same IL |
| `RimWorld.PawnFlyer.CheckDestination` | Prefix | ExplosiveKnockback | same | same IL |
| `RimWorld.PawnFlyer.RespawnPawn` | Finalizer, Postfix, Prefix | ExplosiveKnockback, FlowWorks | same | same IL |
| `RimWorld.PawnOverlayDrawer.DoDrawCall` | Transpiler | FlowWorks | same | same IL |
| `RimWorld.PawnWeaponGenerator.TryGenerateWeaponFor` | Postfix | KineticArms | same | same IL |
| `RimWorld.Pawn_GuestTracker.CapturedBy` | Postfix | RaidRedesigner | same | same IL |
| `RimWorld.Pawn_MeleeVerbs.TryMeleeAttack` | Prefix | FlowWorks | same | same IL |
| `RimWorld.Pawn_NeedsTracker.ShouldHaveNeed` | Postfix | FlowWorks | same | same IL |
| `RimWorld.Planet.World.CoastDirectionAt` | Postfix | SeaShores | same | same IL |
| `RimWorld.Planet.WorldDrawLayer.Visible` (getter) | Postfix | DivingInteraction | same | same IL |
| `RimWorld.Planet.WorldDrawLayer_Paths.GeneratePaths` | Prefix | FlowWorks | same | same IL |
| `RimWorld.Planet.WorldPawns.GetSituation` | Postfix | FlowWorks | same | same IL |
| `RimWorld.Planet.WorldRenderer.ShouldRegenerateDirtyLayersInLongEvent` (getter) | Postfix | DivingInteraction | same | same IL |
| `RimWorld.Plant.DyingBecauseOfTerrainTags` (getter) | Postfix | FlowWorks, TerminalBiomes | same | same IL |
| `RimWorld.Plant.GetInspectString` | Postfix | ExplosiveGrowth | same | same IL |
| `RimWorld.Plant.Graphic` (getter) | Postfix | ExplosiveGrowth, TerminalBiomes | same | same IL |
| `RimWorld.Plant.GrowthRate` (getter) | Postfix | ExplosiveGrowth, LuminousPigment | same | same IL |
| `RimWorld.Plant.GrowthRateFactor_Temperature` (getter) | Postfix | TerminalBiomes | same | same IL |
| `RimWorld.Plant.PlantCollected` | Postfix, Prefix | DivingInteraction, ExplosiveGrowth, RM_HugeThings, TileFeatures | same | same IL |
| `RimWorld.Plant.Print` | Finalizer, Prefix | ExplosiveGrowth, Ignition | same | same IL |
| `RimWorld.Plant.Resting` (getter) | Postfix | ExplosiveGrowth | same | same IL |
| `RimWorld.Plant.TickLong` | Postfix, Prefix | ExplosiveGrowth, RM_HugeThings | same | same IL |
| `RimWorld.Plant.YieldNow` | Postfix | ExplosiveGrowth, FeverWood | same | same IL |
| `RimWorld.PlantUtility.CanEverPlantAt` (Verse.ThingDef, Verse.IntVec3, Verse.Map, Verse.Thing&, Boolean, Boolean, Boolean) | Postfix, Prefix | CrackedLands, TerminalBiomes | same | same IL |
| `RimWorld.PlantUtility.GrowthSeasonNow` (Verse.IntVec3, Verse.Map, Verse.ThingDef) | Postfix | TerminalBiomes | same | same IL |
| `RimWorld.PowerConnectionMaker.TryConnectToAnyPowerNet` | Prefix | GimmeSomeSlack | same | same IL |
| `RimWorld.PowerNet.CurrentEnergyGainRate` | Postfix | GimmeSomeSlack | same | same IL |
| `RimWorld.PowerNetGraphics.PrintWirePieceConnecting` | Prefix | GimmeSomeSlack | same | same IL |
| `RimWorld.PowerNetMaker.NewPowerNetStartingFrom` | Finalizer, Prefix | GimmeSomeSlack | same | same IL |
| `RimWorld.PowerNetManager.UpdatePowerNetsAndConnections_First` | Finalizer, Prefix | GimmeSomeSlack | same | same IL |
| `RimWorld.QuestGen.QuestGen_Pawns.GeneratePawn` (RimWorld.Quest, Verse.PawnGenerationRequest, Boolean) | Prefix | Inhabited | same | same IL |
| `RimWorld.RCellFinder.CanWanderToCell` | Postfix | Ignition | same | same IL |
| `RimWorld.RaidStrategyWorker.MakeLords` | Postfix | FlowWorks | same | same IL |
| `RimWorld.ResurrectionUtility.TryResurrect` | Postfix | Warcasket | same | same IL |
| `RimWorld.RoomStatWorker_Beauty.GetScore` | Postfix | LuminousPigment | same | same IL |
| `RimWorld.SocialProperness.IsSociallyProper` (Verse.Thing, Verse.Pawn, Boolean, Boolean) | Postfix | ColdStorage | same | same IL |
| `RimWorld.Spark.Impact` | Finalizer, Prefix | DivingInteraction | same | same IL |
| `RimWorld.SteadyEnvironmentEffects.FinalDeteriorationRate` (Verse.Thing, Boolean, Boolean, Verse.TerrainDef, Collections.Generic.List<T><String>) | Postfix | ColdStorage | same | same IL |
| `RimWorld.ThingSetMaker_Meteorite.FindRandomMineableDef` | Prefix | Minerals | same | same IL |
| `RimWorld.ThingSetMaker_Meteorite.Reset` | Postfix | Minerals | same | same IL |
| `RimWorld.TradeDeal.TryExecute` | Postfix, Prefix | LuminousPigment | same | same IL |
| `RimWorld.Tradeable.GetPriceFor` (RimWorld.TradeAction) | Postfix | Warscar | same | same IL |
| `RimWorld.Tradeable.ResolveTrade` | Prefix | RustCathedral.Hum | same | same IL |
| `RimWorld.Verb_MeleeAttack.TryCastShot` | Postfix | Warscar | same | same IL |
| `RimWorld.WardenFeedUtility.ShouldBeFed` | Postfix | FlowWorks | same | same IL |
| `RimWorld.WaterBodyTracker.Notify_Fished` | Postfix | RustCathedral.Hum | same | same IL |
| `RimWorld.WaterBodyTracker.Notify_TerrainChanged` | Postfix, Prefix | FlowWorks | same | same IL |
| `RimWorld.WealthWatcher.WealthItemsFilter` | Postfix | ColdStorage | same | same IL |
| `RimWorld.WeatherEvent_LightningStrike.DoStrike` | Postfix, Prefix | FeverWood | same | same IL |
| `RimWorld.WildAnimalSpawner.CommonalityOfAnimalNow` | Postfix | Warscar | same | same IL |
| `RimWorld.WorkGiver_ConstructDeliverResources.ResourceDeliverJobFor` | Postfix | FlowWorks | same | same IL |
| `RimWorld.WorkGiver_Scanner.AllowUnreachable` (getter) | Postfix | FlowWorks | same | same IL |
| `RimWorld.WorkGiver_Tend.GoodLayingStatusForTend` | Postfix | FlowWorks | same | same IL |
| `RimWorld.WorkGiver_Warden_DeliverFood.JobOnThing` | Postfix | FlowWorks | same | same IL |
| `RimWorld.WorkGiver_Warden_TakeToBed.TryMakeJob` | Prefix | FlowWorks | same | same IL |
| `Verse.AI.AttackTargetFinder.BestAttackTarget` | Postfix, Prefix | FlowWorks, Ignition | same | same IL |
| `Verse.AI.CastPositionFinder.CastPositionPreference` | Finalizer, Prefix | FlowWorks | same | same IL |
| `Verse.AI.CastPositionFinder.TryFindCastPosition` | Finalizer, Prefix | FlowWorks | same | same IL |
| `Verse.AI.Group.LordMaker.MakeNewLord` | Postfix | Aftermath | same | same IL |
| `Verse.AI.Group.LordManager.RemoveLord` | Postfix | Aftermath | same | same IL |
| `Verse.AI.JobDriver_DoBill.MakeNewToils` | Postfix | FlowWorks | same | same IL |
| `Verse.AI.MentalStateHandler.TryStartMentalState` | Postfix | Aftermath | same | same IL |
| `Verse.AI.PathGrid.CalculatedCostAt` | Postfix, Prefix | FlowWorks, GimmeSomeSlack, Ignition | same | same IL |
| `Verse.AI.Pawn_JobTracker.CheckForJobOverride` | Prefix | ExplosiveKnockback | same | same IL |
| `Verse.AI.Pawn_JobTracker.StartJob` | Postfix, Prefix | Ignition, TerminalBiomes | same | C# differs: compiler noise (a string concatenation became an interpolated string; a local renamed) |
| `Verse.AI.Pawn_JobTracker.TryTakeOrderedJob` | Prefix | Ignition | same | IL differs, same C# (compiler noise) |
| `Verse.AI.Pawn_MindState.CheckStartMentalStateBecauseRecruitAttempted` | Postfix | FeverWood | same | same IL |
| `Verse.AI.Pawn_PathFollower.CostToMoveIntoCell` (Verse.Pawn, Verse.IntVec3) | Finalizer, Postfix, Prefix | FlowWorks, RM_HugeThings | same | same IL |
| `Verse.AI.Pawn_PathFollower.GenerateNewPathRequest` | Prefix | FlowWorks | same | IL differs, same C# (compiler noise) |
| `Verse.AI.Pawn_PathFollower.PatherFailed` | Prefix | FlowWorks | same | IL differs, same C# (compiler noise) |
| `Verse.AI.Pawn_PathFollower.PatherTick` | Prefix | FlowWorks | same | IL differs, same C# (compiler noise) |
| `Verse.AI.Pawn_PathFollower.SetupMoveIntoNextCell` | Postfix | FlowWorks | same | IL differs, same C# (compiler noise) |
| `Verse.AI.Pawn_PathFollower.StartPath` | Finalizer, Postfix, Prefix | FlowWorks, RM_HugeThings | same | IL differs, same C# (compiler noise) |
| `Verse.AI.Pawn_PathFollower.TryEnterNextPathCell` | Postfix, Prefix | FlowWorks | same | same IL |
| `Verse.AI.Toils_Haul.CheckForGetOpportunityDuplicate` | Postfix, Prefix | FlowWorks | same | same IL |
| `Verse.Area.Set` | Prefix | GimmeSomeSlack | same | same IL |
| `Verse.BackCompatibility.BackCompatibleDefName` | Postfix | ExplosiveKnockback | same | same IL |
| `Verse.Building.DeSpawn` | Postfix, Prefix | FlowWorks, RM_HugeThings | same | same IL |
| `Verse.Building.GetGizmos` | Postfix | GimmeSomeSlack, TerminalBiomes | same | same IL |
| `Verse.Building.SpawnSetup` | Postfix | FlowWorks, GimmeSomeSlack | same | same IL |
| `Verse.CellFinder.GetAdjacentCardinalCellsForBestStandCell` | Postfix | FlowWorks | same | same IL |
| `Verse.CellFinder.TryFindBestPawnStandCell` | Postfix, Prefix | FlowWorks | same | same IL |
| `Verse.CompColorable.DesiredColor` (setter) | Prefix | Warscar | same | same IL |
| `Verse.ConnectivitySource.None` (constructor) (Verse.Map) | Postfix | FlowWorks | same | same IL |
| `Verse.ConnectivitySource.ComputeAll` | Postfix | FlowWorks | same | same IL |
| `Verse.ConnectivitySource.UpdateIncrementally` | Postfix | FlowWorks | same | same IL |
| `Verse.Corpse.ButcherProducts` | Prefix | RustCathedral.Hum | same | same IL |
| `Verse.Corpse.SpawnSetup` | Postfix | RM_HugeThings | same | same IL |
| `Verse.CoverUtility.CalculateOverallBlockChance` | Postfix | FlowWorks | same | same IL |
| `Verse.DamageWorker.ExplosionAffectCell` | Postfix | FlowWorks | same | same IL |
| `Verse.DamageWorker.ExplosionDamageThing` | Finalizer, Postfix, Prefix | ExplosiveKnockback, RM_HugeThings | same | same IL |
| `Verse.DamageWorker_Extinguish.Apply` | Prefix | Ignition | same | same IL |
| `Verse.DeepResourceGrid.SetAt` | Prefix | DeepDrill | same | same IL |
| `Verse.DesignationManager.RemoveDesignation` | Postfix | FlowWorks | same | IL differs, same C# (compiler noise) |
| `Verse.Explosion.StartExplosion` | Postfix, Prefix | ExplosiveKnockback, Ignition | same | same IL |
| `Verse.FleckManager.CreateFleck` | Prefix | FlowWorks | same | same IL |
| `Verse.FreezeManager.CanFreeze` | Postfix | FlowWorks | same | same IL |
| `Verse.FreezeManager.DoWaterFreezing` | Prefix | FlowWorks | same | same IL |
| `Verse.Game.DeinitAndRemoveMap` | Prefix | Inhabited | same | same IL |
| `Verse.Game.ExposeSmallComponents` | Prefix | GimmeSomeSlack | same | same IL |
| `Verse.Game.FinalizeInit` | Postfix | DivingInteraction, FlowWorks, Minerals | same | same IL |
| `Verse.GameDataSaveLoader.SaveGame` (String) | Prefix | FlowWorks, GimmeSomeSlack | same | same IL |
| `Verse.GasUtility.AnyGas` | Postfix | Ignition | same | same IL |
| `Verse.GenAdj.CellsAdjacentCardinal` (Verse.Thing) | Postfix | GimmeSomeSlack | same | same IL |
| `Verse.GenDraw.DrawMeshNowOrLater` (Mesh, Matrix4x4, Material, Boolean, MaterialPropertyBlock) | Prefix | FlowWorks | same | same IL |
| `Verse.GenExplosion.DoExplosion` | Postfix, Prefix | GimmeSomeSlack, Warscar | same | same IL |
| `Verse.GenMapUI.DrawThingLabel` (Verse.Thing, String, Color) | Prefix | FlowWorks | same | same IL |
| `Verse.GenRecipe.MakeRecipeProducts` | Postfix | ColdStorage, LuminousPigment | same | same IL |
| `Verse.GenSpawn.CanSpawnAt` | Postfix | FlowWorks | same | same IL |
| `Verse.GenStep_ScatterThings.TryFindScatterCell` | Finalizer, Postfix, Prefix | TerminalBiomes | same | same IL |
| `Verse.GenTypes.GetTypeInAnyAssembly` | Prefix | GimmeSomeSlack | same | same IL |
| `Verse.GenUI.ThingsUnderMouse` | Postfix | RM_HugeThings | same | same IL |
| `Verse.GlowGrid.GroundGlowAt` | Postfix | SolarMirrors, WeatherSuiteHook | same | same IL |
| `Verse.Graphic.DrawMeshInt` | Prefix | FlowWorks | same | same IL |
| `Verse.Graphic_Flicker.DrawWorker` | Prefix | FlowWorks | same | C# differs: compiler noise (a local renamed; a Vector3 joined to a string without an explicit ToString()) |
| `Verse.Graphic_Linked.Print` | Prefix | FlowWorks | same | same IL |
| `Verse.Graphic_Linked.ShouldLinkWith` | Postfix | FlowWorks | same | same IL |
| `Verse.GridsUtility.GetAffordances` | Postfix | FlowWorks | same | same IL |
| `Verse.Listing_Standard.ButtonTextLabeled` | Prefix | FlowWorks | same | same IL |
| `Verse.Listing_Standard.CheckboxLabeled` (String, Boolean&, String, Single, Single) | Prefix | FlowWorks | same | same IL |
| `Verse.Listing_Standard.CheckboxLabeled` (String, Boolean&, Single) | Prefix | FlowWorks | same | same IL |
| `Verse.Listing_Standard.Label` (String, Single, Nullable<T><Verse.TipSignal>) | Prefix | FlowWorks | same | same IL |
| `Verse.Listing_Standard.SliderLabeled` | Prefix | FlowWorks | same | same IL |
| `Verse.Map.Dispose` | Postfix | FlowWorks | same | same IL |
| `Verse.Map.ExposeComponents` | Finalizer, Prefix | GimmeSomeSlack | same | same IL |
| `Verse.MapDrawer.MapMeshDirty` (Verse.IntVec3, UInt64, Boolean, Boolean) | Prefix | GimmeSomeSlack | same | same IL |
| `Verse.MapPlantGrowthRateCalculator.BuildFor` (Verse.Map) | Finalizer, Prefix | DivingInteraction, LanternDeeps | same | same IL |
| `Verse.MouseoverReadout.MouseoverReadoutOnGUI` | Prefix | FlowWorks | same | same IL |
| `Verse.PathFinder.ParameterizePathJob` | Prefix | FlowWorks | same | same IL |
| `Verse.PathFinderMapData.Dispose` | Postfix | FlowWorks | same | same IL |
| `Verse.PathFinderMapData.ParameterizePathJob` | Postfix | FlowWorks | same | same IL |
| `Verse.PathGridDoorsBlockedJob.Execute` | Postfix | RM_HugeThings | same | same IL |
| `Verse.Pawn.BodySize` (getter) | Postfix | TheForge | same | same IL |
| `Verse.Pawn.ButcherProducts` | Postfix, Prefix | Bones, RM_HugeThings | same | same IL |
| `Verse.Pawn.ExitMap` | Postfix, Prefix | FlowWorks, RaidRedesigner | same | same IL |
| `Verse.Pawn.GetGizmos` | Postfix | FlowWorks | same | same IL |
| `Verse.Pawn.GetInspectString` | Postfix | FlowWorks, Warscar | same | C# differs: compiler noise (string.Format became an interpolated string) |
| `Verse.Pawn.HealthScale` (getter) | Postfix | TheForge | same | same IL |
| `Verse.Pawn.Kill` | Finalizer, Postfix, Prefix | Aftermath, DivingInteraction, Ignition, RustCathedral.Hum | same | IL differs, same C# (compiler noise) |
| `Verse.Pawn.Notify_Teleported` | Postfix | FlowWorks | same | same IL |
| `Verse.Pawn.Swimming` (getter) | Postfix | FlowWorks | same | same IL |
| `Verse.Pawn.WaterCellCost` (getter) | Finalizer, Prefix | FlowWorks | same | same IL |
| `Verse.PawnGenerator.GenerateGearFor` | Postfix | FlowWorks | same | same IL |
| `Verse.PawnRenderNodeWorker_Apparel_Body.CanDrawNow` | Postfix | FlowWorks | same | same IL |
| `Verse.PawnRenderNodeWorker_Apparel_Head.HeadgearVisible` | Postfix | FlowWorks | same | same IL |
| `Verse.PawnRenderTree.Draw` | Finalizer, Prefix | FlowWorks | same | IL differs, same C# (compiler noise) |
| `Verse.PawnRenderer.DrawShadowInternal` | Prefix | FlowWorks | same | same IL |
| `Verse.PawnRenderer.ParallelGetPreRenderResults` | Prefix | FlowWorks | same | same IL |
| `Verse.PawnRenderer.RenderPawnAt` | Prefix | FlowWorks | same | IL differs, same C# (compiler noise) |
| `Verse.Pawn_CallTracker.TryDoCall` | Prefix | CrackedLands | same | same IL |
| `Verse.Pawn_CarryTracker.TryDropCarriedThing` (Verse.IntVec3, Verse.ThingPlaceMode, Verse.Thing&, Action<T1,T2><Verse.Thing,Int32>) | Postfix | FlowWorks | same | same IL |
| `Verse.Pawn_CarryTracker.TryDropCarriedThing` (Verse.IntVec3, Int32, Verse.ThingPlaceMode, Verse.Thing&, Action<T1,T2><Verse.Thing,Int32>) | Postfix | FlowWorks | same | same IL |
| `Verse.Pawn_CarryTracker.TryStartCarry` (Verse.Thing) | Postfix | RustCathedral.Hum | same | same IL |
| `Verse.Pawn_CarryTracker.TryStartCarry` (Verse.Thing, Int32, Boolean) | Postfix | RustCathedral.Hum | same | same IL |
| `Verse.Pawn_DrawTracker.DrawPos` (getter) | Postfix | FlowWorks | same | same IL |
| `Verse.Pawn_StanceTracker.StaggerFor` | Postfix | FlowWorks | same | same IL |
| `Verse.Printer_Plane.PrintPlane` | Prefix | FlowWorks | same | same IL |
| `Verse.Printer_Shadow.PrintShadow` (Verse.SectionLayer, Vector3, Vector3, Verse.Rot4) | Prefix | FlowWorks | same | same IL |
| `Verse.Projectile.Impact` | Prefix | FeverWood | same | same IL |
| `Verse.Projectile.Launch` (Verse.Thing, Vector3, Verse.LocalTargetInfo, Verse.LocalTargetInfo, Verse.ProjectileHitFlags, Boolean, Verse.Thing, Verse.ThingDef) | Postfix | FeverWood | same | same IL |
| `Verse.Projectile_Explosive.Impact` | Prefix | FeverWood | same | same IL |
| `Verse.Reachability.CanReach` (Verse.IntVec3, Verse.LocalTargetInfo, Verse.AI.PathEndMode, Verse.TraverseParms) | Postfix, Prefix | ColdStorage, FlowWorks | same | same IL |
| `Verse.Reachability.CanReachMapEdge` (Verse.IntVec3, Verse.TraverseParms) | Postfix | FlowWorks | same | same IL |
| `Verse.ReachabilityImmediate.CanReachImmediate` (Verse.IntVec3, Verse.LocalTargetInfo, Verse.Map, Verse.AI.PathEndMode, Verse.Pawn) | Postfix | FlowWorks | same | same IL |
| `Verse.ReachabilityWithinRegion.ThingFromRegionListerReachable` | Prefix | ColdStorage | same | same IL |
| `Verse.RecipeDef.AvailableNow` (getter) | Postfix | ColdStorage | same | same IL |
| `Verse.Region.NeighborsOfSameType` (getter) | Postfix | FlowWorks | same | same IL |
| `Verse.RegionAndRoomUpdater.ShouldBeInTheSameRoom` | Postfix | FlowWorks | same | same IL |
| `Verse.RegionDirtyer.Notify_ThingAffectingRegionsDespawned` | Postfix | FlowWorks | same | same IL |
| `Verse.RegionDirtyer.Notify_ThingAffectingRegionsSpawned` | Postfix | FlowWorks | same | same IL |
| `Verse.RegionDirtyer.Notify_WalkabilityChanged` | Postfix | FlowWorks | same | same IL |
| `Verse.RegionMaker.FloodFillAndAddCells` | Postfix, Prefix | FlowWorks | same | same IL |
| `Verse.RegionMaker.SweepInTwoDirectionsAndTryToCreateLink` | Prefix, Transpiler | FlowWorks | same | same IL |
| `Verse.RegionTraverser.FloodAndSetDistricts` | Prefix | FlowWorks | same | same IL |
| `Verse.RegionTraverser.FloodAndSetNewRegionIndex` | Prefix | FlowWorks | same | same IL |
| `Verse.ResearchProjectDef.CanStartNow` (getter) | Postfix | LuminousPigment | same | same IL |
| `Verse.ResearchProjectDef.GetTip` | Postfix | LuminousPigment, Warscar | same | same IL |
| `Verse.RoofCollapseBufferResolver.CollapseRoofsMarkedToCollapse` | Prefix | LanternDeeps | same | same IL |
| `Verse.RoofCollapseCellsFinder.ProcessRoofHolderDespawned` | Finalizer, Prefix | LanternDeeps | same | same IL |
| `Verse.Room.IsPrisonCell` (getter) | Postfix | FlowWorks | same | same IL |
| `Verse.RoomTempTracker.NoRoofEqualizationTempChangePerInterval` | Postfix | FlowWorks | same | same IL |
| `Verse.SectionLayer_ThingsGeneral.TakePrintFrom` | Finalizer, Prefix | FlowWorks | same | same IL |
| `Verse.ShotReport.GetTextReadout` | Postfix, Prefix | FlowWorks, LuminousPigment | same | same IL |
| `Verse.ShotReport.HitReportFor` | Postfix | FlowWorks, Ignition, LuminousPigment | same | same IL |
| `Verse.SkyManager.CurrentSkyTarget` | Postfix | Ignition, WeatherSuiteHook | same | same IL |
| `Verse.SkyManager.SkyManagerUpdate` | Postfix | DivingInteraction | same | same IL |
| `Verse.Sound.Sample.Update` | Postfix | Abyss | same | same IL |
| `Verse.TerrainGrid.DoTerrainChangedEffects` | Postfix, Prefix, Transpiler | FlowWorks, LuminousPigment | same | same IL |
| `Verse.TerrainGrid.RemoveTempTerrain` | Postfix, Prefix | FlowWorks | same | same IL |
| `Verse.TerrainGrid.SetTerrainColor` | Postfix | LuminousPigment | same | same IL |
| `Verse.Thing.AmbientTemperature` (getter) | Postfix, Prefix | ColdStorage, SolarMirrors, TheForge | same | same IL |
| `Verse.Thing.CustomRectForSelector` (getter) | Postfix | RM_HugeThings | same | same IL |
| `Verse.Thing.Destroy` | Prefix | Warscar | same | same IL |
| `Verse.Thing.DynamicDrawPhase` | Finalizer, Prefix | FlowWorks | same | same IL |
| `Verse.Thing.Graphic` (getter) | Postfix | GimmeSomeSlack | same | same IL |
| `Verse.Thing.Position` (setter) | Postfix, Prefix | RM_HugeThings | same | same IL |
| `Verse.Thing.PostApplyDamage` | Postfix | DivingInteraction | same | same IL |
| `Verse.Thing.SetFaction` | Postfix | FlowWorks | same | same IL |
| `Verse.Thing.StyleDef` (getter) | Postfix | FlowWorks, GimmeSomeSlack | same | same IL |
| `Verse.Thing.TakeDamage` | Prefix | Cauldron, ExplosiveKnockback | same | same IL |
| `Verse.ThingWithComps.GetInspectString` | Postfix | RM_HugeThings, TerminalBiomes | same | same IL |
| `Verse.TickManager.DoSingleTick` | Postfix, Prefix | FlowWorks, RM_HugeThings | same | same IL |
| `Verse.ToxicUtility.DoAirbornePawnToxicDamage` | Prefix | Warscar | same | same IL |
| `Verse.ToxicUtility.DoPawnToxicDamage` | Prefix | Warscar | same | same IL |
| `Verse.Verb.CanHitTargetFrom` | Postfix, Prefix | FlowWorks | same | same IL |
| `Verse.Verb.TryCastNextBurstShot` | Finalizer, Prefix | FlowWorks | same | same IL |
| `Verse.WaterBody.SetFishTypes` | Postfix | SeaShores | same | same IL |
| `Verse.ZoneManager.Notify_NoZoneOverlapThingSpawned` | Prefix | RM_HugeThings | same | same IL |

305 game methods.


### The transpilers

A transpiler rewrites a method's IL, so a body change matters most to it. Our transpiler targets are
`JobGiver_OptimizeApparel.ApparelScoreRaw` (EnvironmentalHazards), `TerrainGrid.DoTerrainChangedEffects` (FlowWorks),
`RegionMaker.SweepInTwoDirectionsAndTryToCreateLink` and the `RegionMaker` flood lambda (FlowWorks), `PawnOverlayDrawer.DoDrawCall`,
`SectionLayer_SunShadows.Regenerate`, every method of `OverlayDrawer` and `DrawBatch` (FlowWorks submerge drawing),
the `JobDriver_PlantWork.MakeNewToils` iterator (HugeThings), `Plant.Print` (LeaningScrub, Pyrelands),
`Pawn_DrawTracker.DrawPos` and `CompBandNode.PostDraw` (MandrakePatches), `FishingUtility.GetCatchesFor`
(SeaShores), and the sand label methods `MouseoverReadout.MouseoverReadoutOnGUI` and
`CellInspectorDrawer.DrawMapInspector` (Pyrelands). Each one has the same raw IL in 1.7, short branch forms
included. The two exceptions are compiler noise in `DrawBatch.BatchKey`'s constructor and in the iterator's
`Dispose`, and no transpiler reads either. Each call or field that a transpiler searches for (`StatExtension.GetStatValue`,
`Rand.Bool`, `Pawn_DrawTracker.SeededYOffset`, `Altitudes.AltitudeFor`, `GridsUtility.GetSnowDepth`,
`Plant.SnowOverlayGraphic`, `Map.Biome`, `Toils_Goto.GotoThing`, `Graphics.DrawMesh`) exists in 1.7 with the same
signature. Harmony 3 installs patches through the game's own method-body replacement (Harmony 3.0.2.0 release notes). This page does not model that step.
A transpiler that matches nothing logs nothing. So a look at the log is not proof; the behaviour of each mod is.

## Other game members that our code reaches by name

`AccessTools.Method/Field/Property/FieldRefAccess/...` and `typeof(T).GetMethod/GetField/GetProperty("name")` with a
game type and a literal name. These include the targets of the patches that we apply by hand with `harmony.Patch`.

| kind | game member | how we reach it | our mod(s) | in 1.7 | body 1.6 -> 1.7 |
|---|---|---|---|---|---|
| declared-method | `RimWorld.WorkGiver_ClearSnowOrSand.HasJobOnCell` | AccessTools.DeclaredMethod | MovingDunes | same | same IL |
| declared-method | `RimWorld.WorkGiver_ClearSnowOrSand.JobOnCell` | AccessTools.DeclaredMethod | MovingDunes | same | same IL |
| field | `RimWorld.BiomeDef.cachedAnimalCommonalities` | AccessTools.Field | Warscar | same | - |
| field | `RimWorld.BiomeDef.wildAnimals` | AccessTools.Field | Warscar | same | - |
| field | `RimWorld.Building_Door.holdOpenInt` | AccessTools.Field, AccessTools.FieldRefAccess | FlowWorks, Webwork | same | - |
| field | `RimWorld.Building_SteamGeyser.steamSprayer` | AccessTools.FieldRefAccess | FlowWorks | same | - |
| field | `RimWorld.CompExplosive.instigator` | AccessTools.FieldRefAccess | DivingInteraction | same | - |
| field | `RimWorld.CompHasGatherableBodyResource.fullness` | AccessTools.FieldRefAccess | LeaningScrub | same | - |
| field | `RimWorld.CompProperties_Power.basePowerConsumption` | AccessTools.FieldRefAccess | KineticArms, SolarMirrors | same | - |
| field | `RimWorld.CompShield.energy` | AccessTools.FieldRefAccess | ExplosiveKnockback | same | - |
| field | `RimWorld.CompSpawnerHives.nextHiveSpawnTick` | AccessTools.FieldRefAccess | Stillsand | same | - |
| field | `RimWorld.Designator_Place.placingRot` | AccessTools.FieldRefAccess | FlowWorks | same | - |
| field | `RimWorld.Dialog_BillConfig.bill` | AccessTools.FieldRefAccess | FlowWorks | same | - |
| field | `RimWorld.Dialog_StylingStation.apparelColorScrollPosition` | AccessTools.FieldRefAccess | LuminousPigment | same | - |
| field | `RimWorld.Dialog_StylingStation.apparelColors` | AccessTools.FieldRefAccess | LuminousPigment | same | - |
| field | `RimWorld.Dialog_StylingStation.pawn` | AccessTools.FieldRefAccess | LuminousPigment | same | - |
| field | `RimWorld.Dialog_StylingStation.stylingStation` | AccessTools.FieldRefAccess | LuminousPigment | same | - |
| field | `RimWorld.Filth.disappearAfterTicks` | AccessTools.FieldRefAccess | ExplosiveKnockback | same | - |
| field | `RimWorld.FloatMenuContext.cachedClickedCell` | AccessTools.FieldRefAccess | FlowWorks | same | - |
| field | `RimWorld.GenStep_RocksFromGrid.ignoreMaxIfGravship` | AccessTools.FieldRefAccess | Minerals | same | - |
| field | `RimWorld.GenStep_RocksFromGrid.maxMineableValue` | AccessTools.FieldRefAccess | Minerals | same | - |
| field | `RimWorld.GenStep_RocksFromGrid.overrideBlotchesPer10kCells` | AccessTools.FieldRefAccess | Minerals | same | - |
| field | `RimWorld.IntermittentSteamSprayer.parent` | AccessTools.FieldRefAccess | FlowWorks | same | - |
| field | `RimWorld.IntermittentSteamSprayer.sprayTicksLeft` | AccessTools.FieldRefAccess | FlowWorks | same | - |
| field | `RimWorld.JobDriver_AffectFloor.workLeft` | AccessTools.FieldRefAccess | FlowWorks | same | - |
| field | `RimWorld.JobDriver_PlantWork.workDone` | AccessTools.Field | RM_HugeThings | same | - |
| field | `RimWorld.MultiPawnGotoController.dests` | AccessTools.FieldRefAccess | FlowWorks | same | - |
| field | `RimWorld.MultiPawnGotoController.end` | AccessTools.FieldRefAccess | FlowWorks | same | - |
| field | `RimWorld.MultiPawnGotoController.pawns` | AccessTools.FieldRefAccess | FlowWorks | same | - |
| field | `RimWorld.MultiPawnGotoController.start` | AccessTools.FieldRefAccess | FlowWorks | same | - |
| field | `RimWorld.Page_CreateWorldParams.planetCoverage` | AccessTools.Field | PlanetPresetPrime | same | - |
| field | `RimWorld.PawnFlyer.destCell` | AccessTools.FieldRefAccess | ExplosiveKnockback | same | - |
| field | `RimWorld.PawnFlyer.jobQueue` | AccessTools.FieldRefAccess | ExplosiveKnockback | same | - |
| field | `RimWorld.PawnFlyer.startVec` | AccessTools.FieldRefAccess | ExplosiveKnockback | same | - |
| field | `RimWorld.Pawn_FlightTracker.pawn` | AccessTools.FieldRefAccess | LeaningScrub | same | - |
| field | `RimWorld.Planet.WorldDrawLayerBase.subMeshes` | AccessTools.Field | Biomes | same | - |
| field | `RimWorld.Plant.ageInt` | AccessTools.FieldRefAccess | ExplosiveGrowth | same | - |
| field | `RimWorld.StatDefOf.ArmorRating_Blunt` | AccessTools.Field | EnvironmentalHazards | same | - |
| field | `RimWorld.TileMutatorDef.mutatorWorker` | AccessTools.Field | TileFeatures | same | - |
| field | `RimWorld.TileMutatorDef.workerClass` | AccessTools.Field | TileFeatures | same | - |
| field | `RimWorld.WaterBodyTracker.anyBodyContainsFish` | AccessTools.FieldRefAccess | FlowWorks | same | - |
| field | `RimWorld.WaterBodyTracker.bodies` | AccessTools.FieldRefAccess | FlowWorks | same | - |
| field | `RimWorld.WaterBodyTracker.bodiesByCell` | AccessTools.FieldRefAccess | FlowWorks | same | - |
| field | `RimWorld.WaterBodyTracker.map` | AccessTools.FieldRefAccess | FlowWorks | same | - |
| field | `RimWorld.Zone_Fishing.allowed` | AccessTools.FieldRefAccess | FlowWorks | same | - |
| field | `Verse.AI.Pawn_PathFollower.peMode` | AccessTools.FieldRefAccess | FlowWorks | same | - |
| field | `Verse.DesignationDragger.startDragCell` | AccessTools.FieldRefAccess | FlowWorks | same | - |
| field | `Verse.Explosion.cellsToAffect` | AccessTools.FieldRefAccess | ExplosiveKnockback | same | - |
| field | `Verse.GenStep_ScatterThings.clusterCenter` | AccessTools.FieldRefAccess | TerminalBiomes | same | - |
| field | `Verse.GenStep_ScatterThings.leftInCluster` | AccessTools.FieldRefAccess | TerminalBiomes | same | - |
| field | `Verse.Graphic_Single.mat` | AccessTools.Field | FlowWorks | same | - |
| field | `Verse.MapDrawLayer.map` | AccessTools.FieldRefAccess | MovingDunes | same | - |
| field | `Verse.MapDrawer.map` | AccessTools.FieldRefAccess | GimmeSomeSlack | same | - |
| field | `Verse.MapDrawer.sections` | AccessTools.Field | MovingDunes | same | - |
| field | `Verse.MouseoverReadout.cachedPolluted` | AccessTools.FieldRefAccess | FireEcologyHook, FlowWorks | same | - |
| field | `Verse.MouseoverReadout.cachedTerrain` | AccessTools.FieldRefAccess | FireEcologyHook, FlowWorks | same | - |
| field | `Verse.MouseoverReadout.cachedTerrainString` | AccessTools.FieldRefAccess | FireEcologyHook, FlowWorks | same | - |
| field | `Verse.PawnRenderTree.drawRequests` | AccessTools.FieldRefAccess | FlowWorks | same | - |
| field | `Verse.PawnRenderer.pawn` | AccessTools.FieldRefAccess | FlowWorks | same | - |
| field | `Verse.Pawn_AgeTracker.cachedLifeStageIndex` | AccessTools.Field | RM_HugeThings | same | - |
| field | `Verse.Pawn_DrawTracker.pawn` | AccessTools.Field, AccessTools.FieldRefAccess | FlowWorks, Patches | same | - |
| field | `Verse.PerceptualSource.costUndrafted` | AccessTools.Field, AccessTools.FieldRefAccess | FlowWorks | same | - |
| field | `Verse.PerceptualSource.map` | AccessTools.Field, AccessTools.FieldRefAccess | FlowWorks | same | - |
| field | `Verse.RoomTempTracker.room` | AccessTools.FieldRefAccess | FlowWorks | same | - |
| field | `Verse.SandGrid.map` | AccessTools.FieldRefAccess | CreatureBehaviors, MovingDunes, Stillsand | same | - |
| field | `Verse.Section.layers` | AccessTools.Field | MovingDunes | same | - |
| field | `Verse.SectionLayer.section` | AccessTools.FieldRefAccess | FireEcologyHook | same | - |
| field | `Verse.SkyManager.curSky` | AccessTools.Field | DivingInteraction | same | - |
| field | `Verse.SkyManager.curSkyGlowInt` | AccessTools.Field | DivingInteraction | same | - |
| field | `Verse.SkyManager.map` | AccessTools.Field, AccessTools.FieldRefAccess | DivingInteraction, Ignition | same | - |
| field | `Verse.Sound.Sustainer.worldRootObject` | AccessTools.FieldRefAccess | RustCathedral.Hum | same | - |
| field | `Verse.TerrainGrid.map` | AccessTools.FieldRefAccess | FlowWorks | same | - |
| field | `Verse.TerrainGrid.terrainMatCache` | AccessTools.Field | FlowWorks | same | - |
| field | `Verse.Thing.styleGraphicInt` | AccessTools.FieldRefAccess | GimmeSomeSlack | same | - |
| field | `Verse.WaterBody.commonFish` | AccessTools.FieldRefAccess | FlowWorks | same | - |
| field | `Verse.WaterBody.shouldHaveFish` | AccessTools.FieldRefAccess | FlowWorks | same | - |
| field | `Verse.WaterBody.uncommonFish` | AccessTools.FieldRefAccess | FlowWorks | same | - |
| method | `RimWorld.AggressiveAnimalIncidentUtility.TryFindAggressiveAnimalKind` | AccessTools.Method | FireEcologyHook | same | same IL |
| method | `RimWorld.AggressiveAnimalIncidentUtility.TryFindAggressiveAnimalKind` | AccessTools.Method | FireEcologyHook | same | same IL |
| method | `RimWorld.BeautyUtility.CellBeauty` | AccessTools.Method | CreatureBehaviors | same | same IL |
| method | `RimWorld.Bill.PawnAllowedToStartAnew` | AccessTools.Method | Miasma | same | same IL |
| method | `RimWorld.Building_Door.FreePassage` (getter) | AccessTools.PropertyGetter | Webwork | same | same IL |
| method | `RimWorld.Building_Door.PawnCanOpen` | AccessTools.Method | Webwork | same | same IL |
| method | `RimWorld.Building_GravEngine.CanLaunch` | AccessTools.Method | Wastes | same | same IL |
| method | `RimWorld.Building_GravEngine.GetGizmos` | AccessTools.Method | Visibility | same | same IL |
| method | `RimWorld.Building_WorkTable.UsableForBillsAfterFueling` | AccessTools.Method | Stillsand | same | same IL |
| method | `RimWorld.CompBandNode.PostDraw` | AccessTools.Method | Patches | same | same IL |
| method | `RimWorld.CompPowerPlant.UpdateDesiredPowerOutput` | AccessTools.Method | DivingInteraction | same | same IL |
| method | `RimWorld.CompPowerPlantWind.DesiredPowerOutput` (getter) | AccessTools.PropertyGetter | LeaningScrub | same | same IL |
| method | `RimWorld.CompRefuelable.CompTick` | AccessTools.Method | DivingInteraction | same | same IL |
| method | `RimWorld.CompShearable.Active` (getter) | AccessTools.PropertyGetter | LeaningScrub | same | same IL |
| method | `RimWorld.CompShield.Break` | AccessTools.Method | ExplosiveKnockback | same | same IL |
| method | `RimWorld.CompTemperatureRuinable.CompTick` | AccessTools.Method | EnvironmentalHazards | same | same IL |
| method | `RimWorld.DoorUtility.AlignQualityAgainst` | AccessTools.Method | FlowWorks | same | same IL |
| method | `RimWorld.DrugPolicy.ExposeData` | AccessTools.Method | Patches | same | same IL |
| method | `RimWorld.FertilityGrid.CalculateFertilityAt` | AccessTools.Method | FireEcologyHook | same | same IL |
| method | `RimWorld.FilthMaker.CanMakeFilth` | AccessTools.Method | FireEcologyHook | same | same IL |
| method | `RimWorld.Fire.TickInterval` | AccessTools.Method | FireEcologyHook | same | same IL |
| method | `RimWorld.Fire.TrySpread` | AccessTools.Method | FireEcologyHook, LeaningScrub | same | same IL |
| method | `RimWorld.FishingUtility.GetCatchesFor` | AccessTools.Method | SeaShores | same | same IL |
| method | `RimWorld.FleeUtility.ShouldFleeFrom` | AccessTools.Method | CreatureBehaviors | same | same IL |
| method | `RimWorld.FloatMenuMakerMap.Init` | AccessTools.Method | LoadTracer | same | same IL |
| method | `RimWorld.Flood.CanFloodPotentiallySpreadInto` | AccessTools.Method | FlowWorks | same | same IL |
| method | `RimWorld.Flood.CanFloodSpreadInto` | AccessTools.Method | FlowWorks | same | same IL |
| method | `RimWorld.FoodUtility.IsAcceptablePreyFor` | AccessTools.Method | EnvironmentalHazards | same | same IL |
| method | `RimWorld.GameConditionManager.AggregateTemperatureOffset` | AccessTools.Method | FlowWorks | same | same IL |
| method | `RimWorld.GenCelestial.CelestialSunGlow` | AccessTools.Method | CreatureBehaviors | same | same IL |
| method | `RimWorld.GenCelestial.CurCelestialSunGlow` | AccessTools.Method | EnvironmentalHazards | same | same IL |
| method | `RimWorld.GenCelestial.CurSunPositionInWorldSpace` | AccessTools.Method | CreatureBehaviors | same | same IL |
| method | `RimWorld.GenStep_GravshipMarker.Generate` | AccessTools.Method | EnvironmentalHazards | same | same IL |
| method | `RimWorld.GenStep_RocksFromGrid.Generate` | AccessTools.Method | Minerals | same | same IL |
| method | `RimWorld.GenStep_ScatterLumpsMineable.CalculateFinalCount` | AccessTools.Method | Minerals | same | same IL |
| method | `RimWorld.GravshipPlacementUtility.PostSwapMap` | Type.GetMethod | ColdStorage | same | same IL |
| method | `RimWorld.GravshipUtility.ArriveExistingMap` | AccessTools.Method | Visibility | same | IL differs, same C# (compiler noise) |
| method | `RimWorld.GravshipUtility.ArriveNewMap` | AccessTools.Method | Visibility | same | same IL |
| method | `RimWorld.GravshipUtility.GenerateGravship` | AccessTools.Method | Visibility | same | same IL |
| method | `RimWorld.GravshipUtility.PreLaunchConfirmation` | AccessTools.Method | EnvironmentalHazards | same | same IL |
| method | `RimWorld.IncidentWorker.ChanceFactorNow` | AccessTools.Method | EnvironmentalHazards, LeaningScrub | same | same IL |
| method | `RimWorld.IncidentWorker.TryExecute` | AccessTools.Method | Stillsand, Visibility | same | same IL |
| method | `RimWorld.IncidentWorker_HerdMigration.TryFindAnimalKind` | AccessTools.Method | FireEcologyHook | same | same IL |
| method | `RimWorld.IncidentWorker_Raid.AdjustedRaidPoints` | AccessTools.Method | Graffiti | same | same IL |
| method | `RimWorld.IncidentWorker_Raid.ResolveRaidPoints` | AccessTools.Method | Stillsand | same | same IL |
| method | `RimWorld.IncidentWorker_Raid.TryResolveRaidFaction` | AccessTools.Method | Stillsand | same | same IL |
| method | `RimWorld.JobDriver_ClearSnowAndSand.MakeNewToils` | AccessTools.Method | MovingDunes | same | same IL |
| method | `RimWorld.JobDriver_PlantWork.MakeNewToils` | AccessTools.Method | RM_HugeThings | same | same IL |
| method | `RimWorld.JobDriver_PredatorHunt.MakeNewToils` | AccessTools.Method | EnvironmentalHazards | same | same IL |
| method | `RimWorld.JobGiver_AnimalFlee.TryGiveJob` | AccessTools.Method | FireEcologyHook, LeaningScrub | same | same IL |
| method | `RimWorld.JobGiver_GetFood.TryGiveJob` | AccessTools.Method | CreatureBehaviors | same | same IL |
| method | `RimWorld.JobGiver_OptimizeApparel.ApparelScoreRaw` | AccessTools.Method | EnvironmentalHazards | same | same IL |
| method | `RimWorld.JoyGiver_GoForWalk.TryGiveJob` | AccessTools.Method | FireEcologyHook | same | same IL |
| method | `RimWorld.PawnObserver.PossibleToObserve` | AccessTools.Method | CreatureBehaviors | same | same IL |
| method | `RimWorld.Pawn_FilthTracker.Notify_EnteredNewCell` | AccessTools.Method | CreatureBehaviors | same | same IL |
| method | `RimWorld.Pawn_FlightTracker.CanFlyNow` (getter) | AccessTools.PropertyGetter | LeaningScrub | same | same IL |
| method | `RimWorld.Pawn_FlightTracker.Notify_JobStarted` | AccessTools.Method | CreatureBehaviors | same | same IL |
| method | `RimWorld.Pawn_TrainingTracker.CanAssignToTrain` | AccessTools.Method | Miasma | same | same IL |
| method | `RimWorld.Pawn_TrainingTracker.HasLearned` | AccessTools.Method | Miasma | same | same IL |
| method | `RimWorld.Planet.GlobalDrawLayer_Stars.Rotation` (getter) | AccessTools.PropertyGetter | CreatureBehaviors | same | same IL |
| method | `RimWorld.Planet.World.ExposeData` | AccessTools.Method | CreatureBehaviors | same | same IL |
| method | `RimWorld.Planet.World.NaturalRockTypesIn` | AccessTools.Method | EnvironmentalHazards | same | same IL |
| method | `RimWorld.Planet.WorldDrawLayerBase.Alpha` (getter) | AccessTools.PropertyGetter | Biomes | same | same IL |
| method | `RimWorld.Planet.WorldDrawLayerBase.GetSubMesh` | AccessTools.Method | Biomes | same | same IL |
| method | `RimWorld.Planet.WorldDrawLayerBase.GetSubMesh` | AccessTools.Method | Biomes | same | same IL |
| method | `RimWorld.Planet.WorldDrawLayer_Hills.Regenerate` | AccessTools.Method | Biomes | same | same IL |
| method | `RimWorld.Planet.WorldDrawLayer_Landmarks.Regenerate` | AccessTools.Method | Biomes | same | same IL |
| method | `RimWorld.Planet.WorldDrawLayer_Paths.GeneratePaths` | AccessTools.Method | Biomes | same | same IL |
| method | `RimWorld.Planet.WorldDrawLayer_Rivers.Regenerate` | AccessTools.Method | Biomes | same | same IL |
| method | `RimWorld.Planet.WorldDrawLayer_Terrain.Regenerate` | AccessTools.Method | Biomes | same | same IL |
| method | `RimWorld.Planet.WorldGenStep_Mutators.TryAddMutator` | AccessTools.Method | SeaShores | same | same IL |
| method | `RimWorld.Plant.DeSpawn` | AccessTools.Method | CreatureBehaviors | same | same IL |
| method | `RimWorld.Plant.GetInspectString` | AccessTools.Method | FireEcologyHook | same | same IL |
| method | `RimWorld.Plant.Graphic` (getter) | AccessTools.PropertyGetter | Biomes, Cauldron | same | same IL |
| method | `RimWorld.Plant.GrowthRateFactor_Temperature` (getter) | AccessTools.PropertyGetter | FireEcologyHook | same | same IL |
| method | `RimWorld.Plant.IngestedCalculateAmounts` | AccessTools.Method | EnvironmentalHazards | same | same IL |
| method | `RimWorld.Plant.Print` | AccessTools.Method | Cauldron, FireEcologyHook, LeaningScrub | same | same IL |
| method | `RimWorld.Plant.SnowOverlayGraphic` (getter) | AccessTools.PropertyGetter | FireEcologyHook | same | same IL |
| method | `RimWorld.PlantUtility.GrowthSeasonNow` | AccessTools.Method | FireEcologyHook | same | same IL |
| method | `RimWorld.PlaySettings.DoPlaySettingsGlobalControls` | AccessTools.Method | CreatureBehaviors | same | same IL |
| method | `RimWorld.RCellFinder.CanWanderToCell` | AccessTools.Method | FireEcologyHook | same | same IL |
| method | `RimWorld.RCellFinder.TryFindRandomPawnEntryCell` | AccessTools.Method | Stillsand | same | same IL |
| method | `RimWorld.ReadingPolicyDatabase.GenerateStartingPolicies` | AccessTools.Method | Patches | same | same IL |
| method | `RimWorld.StatExtension.GetStatValue` | AccessTools.Method | EnvironmentalHazards | same | same IL |
| method | `RimWorld.SteadyEnvironmentEffects.DoCellSteadyEffects` | AccessTools.Method | FireEcologyHook | same | same IL |
| method | `RimWorld.Storyteller.TryFire` | AccessTools.Method | Stillsand | same | same IL |
| method | `RimWorld.ThingSetMaker_Meteorite.FindRandomMineableDef` | AccessTools.Method | Minerals | same | same IL |
| method | `RimWorld.ThingSetMaker_Meteorite.Reset` | AccessTools.Method | Minerals | same | same IL |
| method | `RimWorld.Thought.Description` (getter) | AccessTools.PropertyGetter | Graffiti | same | same IL |
| method | `RimWorld.ThoughtUtility.Witnessed` | AccessTools.Method | CreatureBehaviors | same | same IL |
| method | `RimWorld.TradeDeal.TryExecute` | AccessTools.Method | EnvironmentalHazards, LuminousPigment | same | same IL |
| method | `RimWorld.Tradeable.GetPriceFor` | AccessTools.Method | Bazaar | same | same IL |
| method | `RimWorld.Tradeable.TraderWillTrade` (getter) | AccessTools.PropertyGetter | Miasma | same | same IL |
| method | `RimWorld.WeatherDecider.ChooseNextWeather` | AccessTools.Method | FireEcologyHook | same | same IL |
| method | `RimWorld.WeatherManager.SandRate` (getter) | AccessTools.PropertyGetter | FireEcologyHook | same | same IL |
| method | `RimWorld.WildPlantSpawner.CalculatePlantsWhichCanGrowAt` | AccessTools.Method | EnvironmentalHazards, FireEcologyHook, LongShade | same | same IL |
| method | `RimWorld.WildPlantSpawner.SaturatedAt` | AccessTools.Method | FireEcologyHook | same | same IL |
| method | `RimWorld.WorkGiver_CleanFilth.HasJobOnThing` | AccessTools.Method | Graffiti | same | same IL |
| method | `RimWorld.WorkGiver_Warden_DeliverFood.JobOnThing` | AccessTools.Method | FlowWorks | same | same IL |
| method | `RimWorld.WorkGiver_Warden_Feed.JobOnThing` | AccessTools.Method | FlowWorks | same | same IL |
| method | `UnityEngine.GUI.DrawTexture` | AccessTools.Method | NullTexTrace | same | OVERLOAD GONE in 1.7; Unity API: the engine below is new (body not comparable) |
| method | `UnityEngine.Graphics.DrawMesh` | AccessTools.Method | FlowWorks | same | Unity API: the engine below is new (body not comparable) |
| method | `Verse.AI.AttackTargetFinder.CanSee` | AccessTools.Method | CreatureBehaviors | same | same IL |
| method | `Verse.AI.BreachingGrid.FindBuildingToBreach` | AccessTools.Method | Graffiti | same | same IL |
| method | `Verse.AI.Group.Lord.GotoToil` | AccessTools.Method | Graffiti | same | same IL |
| method | `Verse.AI.JobGiver_Wander.TryGiveJob` | AccessTools.Method | LeaningScrub | same | same IL |
| method | `Verse.AI.PawnLocalAwareness.AnimalAwareOf` | AccessTools.Method | CreatureBehaviors | same | same IL |
| method | `Verse.AI.Pawn_JobTracker.EndCurrentJob` | AccessTools.Method | CreatureBehaviors | same | same IL |
| method | `Verse.AI.Pawn_PathFollower.CostToMoveIntoCell` | AccessTools.Method | RM_HugeThings | same | same IL |
| method | `Verse.AI.Pawn_PathFollower.GenerateNewPathRequest` | AccessTools.Method | CreatureBehaviors | same | IL differs, same C# (compiler noise) |
| method | `Verse.AI.Pawn_PathFollower.GetPawnCellBaseCostOverride` | AccessTools.Method | EnvironmentalHazards | same | same IL |
| method | `Verse.AI.Toils_Goto.GotoThing` | AccessTools.Method | RM_HugeThings | same | same IL |
| method | `Verse.Altitudes.AltitudeFor` | AccessTools.Method | Patches | same | same IL |
| method | `Verse.BackCompatibility.BackCompatibleDefName` | AccessTools.Method | EnvironmentalHazards, FlowWorks | same | same IL |
| method | `Verse.BackCompatibility.BackCompatibleTerrainWithShortHash` | AccessTools.Method | EnvironmentalHazards | same | same IL |
| method | `Verse.BackCompatibility.GetBackCompatibleType` | AccessTools.Method | EnvironmentalHazards | same | same IL |
| method | `Verse.Building.DeSpawn` | AccessTools.Method | Graffiti | same | same IL |
| method | `Verse.CellInspectorDrawer.DrawMapInspector` | AccessTools.Method | FireEcologyHook | same | same IL |
| method | `Verse.CompHeatPusher.ShouldPushHeatNow` (getter) | AccessTools.PropertyGetter | DivingInteraction, FireEcologyHook | same | same IL |
| method | `Verse.ConditionalStatAffecter_InSunlight.Applies` | AccessTools.Method | EnvironmentalHazards | same | same IL |
| method | `Verse.DesignationCategoryDef.ResolveDesignators` | AccessTools.Method, Type.GetMethod | LuminousPigment, WreckedMachines | same | same IL |
| method | `Verse.GenSight.LineOfSight` | AccessTools.Method | CreatureBehaviors | same | same IL |
| method | `Verse.GenSight.LineOfSight` | AccessTools.Method | CreatureBehaviors | same | same IL |
| method | `Verse.GenTemperature.SeasonalShiftAmplitudeAt` | AccessTools.Method | CreatureBehaviors | same | same IL |
| method | `Verse.GenTypes.GetTypeInAnyAssembly` | AccessTools.Method | FlowWorks | same | same IL |
| method | `Verse.GlobalTextureAtlasManager.BakeStaticAtlases` | AccessTools.Method | LoadTracer | same | C# differs: REAL CHANGE (1.7 sorts the build queue, pads each texture by 8 pixels, loads atlases from a cache, and then evicts the source textures of the static atlases (EvictAtlasSourceTextures, Waylith.Rendering.Texture2D.EndDeferredLoading)) |
| method | `Verse.GridsUtility.GetSnowDepth` | AccessTools.Method | FireEcologyHook | same | same IL |
| method | `Verse.Map.Biome` (getter) | AccessTools.PropertyGetter | SeaShores | same | same IL |
| method | `Verse.Map.ExposeComponents` | AccessTools.Method | FlowWorks | same | same IL |
| method | `Verse.Messages.Message` | AccessTools.Method | LongShade | same | same IL |
| method | `Verse.MouseoverReadout.MouseoverReadoutOnGUI` | AccessTools.Method | CreatureBehaviors, FireEcologyHook | same | same IL |
| method | `Verse.MouseoverUtility.GetGlowLabelByValue` | AccessTools.Method | CreatureBehaviors | same | same IL |
| method | `Verse.PathFinder.CreateRequest` | AccessTools.Method | EnvironmentalHazards | same | same IL |
| method | `Verse.PathFinderMapData.Notify_MapDirtied` | AccessTools.Method | FlowWorks | same | same IL |
| method | `Verse.Pawn..ctor` (constructor) | AccessTools.Constructor | RM_HugeThings | same | same IL |
| method | `Verse.Pawn.BodySize` (getter) | AccessTools.PropertyGetter | RM_HugeThings | same | same IL |
| method | `Verse.Pawn.ButcherProducts` | AccessTools.Method | FireEcologyHook, SleepingIce | same | same IL |
| method | `Verse.Pawn.Dead` (getter) | AccessTools.PropertyGetter | RM_HugeThings | same | same IL |
| method | `Verse.Pawn.DrawExtraSelectionOverlays` | AccessTools.Method | CreatureBehaviors | same | same IL |
| method | `Verse.Pawn.DrawNonHumanlikeSwimmingGraphic` (getter) | AccessTools.PropertyGetter | CreatureBehaviors | same | same IL |
| method | `Verse.Pawn.DynamicDrawPhaseAt` | AccessTools.Method | FlowWorks | same | same IL |
| method | `Verse.Pawn.ExitMap` | AccessTools.Method | CreatureBehaviors | same | same IL |
| method | `Verse.Pawn.GetGizmos` | AccessTools.Method | CreatureBehaviors | same | same IL |
| method | `Verse.Pawn.GetInspectString` | AccessTools.Method | FireEcologyHook | same | C# differs: compiler noise (string.Format became an interpolated string) |
| method | `Verse.Pawn.PostApplyDamage` | AccessTools.Method | FireEcologyHook | same | same IL |
| method | `Verse.Pawn.PreApplyDamage` | AccessTools.Method | FireEcologyHook | same | same IL |
| method | `Verse.Pawn.PreTraded` | AccessTools.Method | Miasma | same | same IL |
| method | `Verse.PawnRenderNode_AnimalPart.GraphicFor` | AccessTools.Method | FireEcologyHook | same | same IL |
| method | `Verse.Pawn_AgeTracker.CurLifeStage` (getter) | AccessTools.PropertyGetter | RM_HugeThings | same | same IL |
| method | `Verse.Pawn_DrawTracker.DrawPos` (getter) | AccessTools.PropertyGetter | Patches | same | same IL |
| method | `Verse.Pawn_DrawTracker.SeededYOffset` (getter) | AccessTools.PropertyGetter | Patches | same | same IL |
| method | `Verse.Pawn_HealthTracker.CheckForStateChange` | AccessTools.Method | EnvironmentalHazards | same | same IL |
| method | `Verse.Pawn_HealthTracker.PostApplyDamage` | AccessTools.Method | EnvironmentalHazards | same | same IL |
| method | `Verse.PerceptualSource.ComputeAll` | AccessTools.Method | FlowWorks | same | same IL |
| method | `Verse.PerceptualSource.UpdateIncrementally` | AccessTools.Method | FlowWorks | same | same IL |
| method | `Verse.PollutionGrid.SetPolluted` | AccessTools.Method | Warscar | same | same IL |
| method | `Verse.Printer_Plane.PrintPlane` | AccessTools.Method | Patches | same | same IL |
| method | `Verse.Rand.Bool` (getter) | AccessTools.PropertyGetter | LeaningScrub | same | same IL |
| method | `Verse.RecipeDef.AvailableNow` (getter) | AccessTools.PropertyGetter | Stillsand | same | same IL |
| method | `Verse.RegionDirtyer.Notify_WalkabilityChanged` | AccessTools.Method | FlowWorks, TerminalBiomes | same | same IL |
| method | `Verse.RegionTypeUtility.GetExpectedRegionType` | AccessTools.Method | FlowWorks | same | same IL |
| method | `Verse.ResearchProjectDef.IsHidden` (getter) | AccessTools.PropertyGetter | EnvironmentalHazards | same | same IL |
| method | `Verse.SandGrid.AddDepth` | AccessTools.Method | MovingDunes | same | same IL |
| method | `Verse.SandGrid.AddDepth` | AccessTools.Method | FireEcologyHook | same | same IL |
| method | `Verse.SandGrid.CanHaveSand` | AccessTools.Method | MovingDunes | same | same IL |
| method | `Verse.SavedGameLoaderNow.LoadGameFromSaveFileNow` | AccessTools.Method | CreatureBehaviors | same | same IL |
| method | `Verse.SectionLayer_Sand.Regenerate` | AccessTools.Method | FireEcologyHook, MovingDunes | same | same IL |
| method | `Verse.SectionLayer_ThingsGeneral.TakePrintFrom` | AccessTools.Method | Patches | same | same IL |
| method | `Verse.ShootLeanUtility.CellCanSeeCell` | AccessTools.Method | CreatureBehaviors | same | same IL |
| method | `Verse.SkyManager.SkyManagerUpdate` | AccessTools.Method | CreatureBehaviors | same | same IL |
| method | `Verse.StaticConstructorOnStartupUtility.CallAll` | AccessTools.Method | LoadTracer | same | same IL |
| method | `Verse.Thing.AmbientTemperature` (getter) | AccessTools.PropertyGetter | CreatureBehaviors, FireEcologyHook | same | same IL |
| method | `Verse.Thing.Destroy` | AccessTools.Method | Stillsand | same | same IL |
| method | `Verse.Thing.DrawPos` (getter) | AccessTools.PropertyGetter | Patches | same | same IL |
| method | `Verse.Thing.DynamicDrawPhase` | AccessTools.Method | Patches | same | same IL |
| method | `Verse.Thing.IngestibleNow` (getter) | AccessTools.PropertyGetter | LeaningScrub | same | same IL |
| method | `Verse.Thing.PostApplyDamage` | AccessTools.Method | EnvironmentalHazards | same | same IL |
| method | `Verse.ThingWithComps.GetInspectString` | AccessTools.Method | Graffiti | same | same IL |
| method | `Verse.Verb.CanHitCellFromCellIgnoringRange` | AccessTools.Method | CreatureBehaviors | same | same IL |
| property-or-field | `RimWorld.BiomeDef.cachedAnimalCommonalities` | Type.GetField | GelatinousSlime, Greentide | same | - |
| property-or-field | `RimWorld.BiomeDef.cachedMat` | Type.GetField | Biomes | same | - |
| property-or-field | `RimWorld.BiomeDef.wildAnimals` | Type.GetField | GelatinousSlime, Greentide, RimDefDump, TheRot, TheSump | same | - |
| property-or-field | `RimWorld.Building_SteamGeyser.spraySustainer` | Type.GetField | TerminalBiomes | same | - |
| property-or-field | `RimWorld.CompDissolution.dissolveTicks` | Type.GetField | Warcasket | same | - |
| property-or-field | `RimWorld.CompPowerTrader.overlayNeedsPower` | Type.GetField | GimmeSomeSlack | same | - |
| property-or-field | `RimWorld.CompProperties_Power.basePowerConsumption` | Type.GetField | LuminousPigment, WreckedMachines | same | - |
| property-or-field | `RimWorld.CompTargetable.caster` | Type.GetField | GelatinousSlime | same | - |
| property-or-field | `RimWorld.CompTargetable.selectedTarget` | Type.GetField | GelatinousSlime | same | - |
| property-or-field | `RimWorld.IncidentWorker.lastCheckCanRunTick` | Type.GetField | RM_HugeThings, Webwork | same | - |
| property-or-field | `RimWorld.Planet.PlanetLayer.subdivisions` | Type.GetField | DivingInteraction | same | - |
| property-or-field | `RimWorld.ResearchManager.progress` | Type.GetField | CreatureBehaviors | same | - |
| property-or-field | `Verse.CompGlower.glowColorOverride` | Type.GetField | AtmosphericBase | same | - |
| property-or-field | `Verse.Corpse.vanishAfterTimestamp` | Type.GetField | Stillsand | same | - |
| property-or-field | `Verse.GlowGrid.litGlowers` | Type.GetField | LanternDeeps | same | - |
| property-or-field | `Verse.HediffDef.descriptionCached` | Type.GetField | LoreStages | same | - |
| property-or-field | `Verse.Pawn_DrawTracker.jitterer` | Type.GetField | LeaningScrub | same | - |
| property-or-field | `Verse.ProjectileProperties.damageAmountBase` | Type.GetField | Warscar | same | - |
| property-or-field | `Verse.Rand.StateCompressed` | AccessTools.Property | RM_HugeThings | same | - |
| property-or-field | `Verse.ThingDef.allRecipesCached` | Type.GetField | GelatinousSlime, Miasma, MineShaft | same | - |
| property-or-field | `Verse.ThingDef.descriptionDetailedCached` | Type.GetField | LoreStages | same | - |
| type | `RimWorld.WeatherOverlay_SnowHard..ctor` | AccessTools.TypeByName | FireEcologyHook | same | - |
| type | `RimWorld.WorkGiver_StudyInteract..ctor` | AccessTools.TypeByName | FireEcologyHook | same | - |
| type | `Verse.SectionLayer_SunShadows..ctor` | AccessTools.TypeByName | FlowWorks | same | - |

280 game members.


## Game drawing code that our mods call or subclass

Each game type below is one that a mod of ours calls a drawing member of, or subclasses. "All bind" means that every
member that our DLLs use resolves on 1.7 with the same signature, and that each override of ours has its base method.
The overrides column counts our overrides by the 1.7 base body. An empty `()` means that our subclass of this type
overrides only members that the type does not declare itself.


## Unity types and members that our source uses, and the 1.7 stubs

In 1.7, `UnityStubs.dll` holds Unity's API, and the runtime redirects `UnityEngine.*` assembly names to it. "All
held, all implemented" means that every member that we use exists in `UnityStubs.dll` with the same signature, and
that its body neither throws, nor is empty, nor only logs a stub warning. A call that a stub forwards into Waylith is
not followed.

| Unity type | members we use | in 1.7 `UnityStubs` | our mods |
|---|---|---|---|
| `Unity.Collections.Allocator` | (type only) | all held, all implemented | CreatureBehaviors, EnvironmentalHazards, FlowWorks |
| `Unity.Collections.NativeArrayOptions` | (type only) | all held, all implemented | CreatureBehaviors, EnvironmentalHazards, FlowWorks |
| `Unity.Collections.NativeArray<T>` | get_Item, get_IsCreated, get_Length, .ctor, .ctor, Dispose, set_Item, AsReadOnly | Void .ctor(Unity.Collections.NativeArray<T><!0>,Unity.Collections.Allocator): signature-differs | CreatureBehaviors, EnvironmentalHazards, FlowWorks, RM_HugeThings |
| `Unity.Collections.NativeArray<T>/ReadOnly` | get_Item | all held, all implemented | FlowWorks |
| `UnityEngine.AudioLowPassFilter` | set_cutoffFrequency | all held, all implemented | Abyss |
| `UnityEngine.AudioSource` | (type only) | all held, all implemented | Abyss |
| `UnityEngine.Bounds` | Intersects, .ctor, get_size | all held, all implemented | Biomes, ExplosiveKnockback, FlowWorks, GimmeSomeSlack |
| `UnityEngine.Camera` | (type only) | all held, all implemented | Contagion, CreatureBehaviors, ExplosiveKnockback, FlowWorks |
| `UnityEngine.Color` | op_Inequality, get_grayscale, .ctor, .ctor, RGBToHSV, HSVToRGB, Lerp, get_black, get_clear, get_cyan, get_gray, get_red, get_white, get_yellow, op_Addition, op_Multiply, op_Multiply, a:Single, b:Single, g:Single, r:Single | all held, all implemented | 63 mods |
| `UnityEngine.Color32` | .ctor, op_Implicit, Lerp, op_Implicit, a:Byte, b:Byte, g:Byte, r:Byte | all held, all implemented | 9 mods |
| `UnityEngine.Component` | GetComponent<T>, get_gameObject, get_transform | all held, all implemented | Abyss, CreatureBehaviors, ExplosiveKnockback |
| `UnityEngine.Debug` | Log | all held, all implemented | LoadTracer, NullTexTrace |
| `UnityEngine.Event` | get_current, get_type | all held, all implemented | Cauldron, FlowWorks, Graffiti, NullTexTrace, RimDefDump |
| `UnityEngine.EventType` | (type only) | all held, all implemented | Cauldron, FlowWorks, NullTexTrace, RimDefDump |
| `UnityEngine.FilterMode` | (type only) | all held, all implemented | CreatureBehaviors, FlowWorks, GimmeSomeSlack, Graffiti, Stillsand, WeatherSuiteHook |
| `UnityEngine.GUI` | BeginGroup, DrawTexture, EndGroup, set_color, set_enabled, get_color | all held, all implemented | 7 mods |
| `UnityEngine.GameObject` | AddComponent<T>, get_transform | all held, all implemented | Abyss, RustCathedral.Hum |
| `UnityEngine.Graphics` | Blit, DrawMesh, DrawMesh, DrawMesh, DrawMeshInstanced | all held, all implemented | 14 mods |
| `UnityEngine.LayerMask` | NameToLayer | all held, all implemented | FireEcologyHook, WeatherSuiteHook |
| `UnityEngine.Material` | HasProperty, HasProperty, get_renderQueue, GetFloat, .ctor, .ctor, SetColor, SetFloat, SetTexture, SetTexture, SetTextureOffset, SetTextureScale, set_color, set_enableInstancing, set_mainTexture, set_mainTextureOffset, set_mainTextureScale, set_renderQueue, GetColor, GetColor, get_color, get_shader, GetTexture, GetTexture, get_mainTexture, GetTextureScale, GetVector | all held, all implemented | 28 mods |
| `UnityEngine.MaterialPropertyBlock` | HasColor, .ctor, Clear, SetColor, GetColor | all held, all implemented | Contagion, CreatureBehaviors, FlowWorks |
| `UnityEngine.Mathf` | Approximately, Abs, CeilToInt, Clamp, FloorToInt, Max, Max, Min, RoundToInt, Abs, Acos, Atan2, Clamp, Clamp01, Cos, DeltaAngle, Exp, InverseLerp, Lerp, Max, Max, Min, MoveTowards, MoveTowardsAngle, PerlinNoise, Pow, Repeat, Round, Sign, Sin, SmoothStep, Sqrt | all held, all implemented | 73 mods |
| `UnityEngine.Matrix4x4` | SetColumn, SetTRS, Scale, TRS, Translate, get_identity, op_Multiply, m20:Single, m21:Single, m22:Single, m23:Single | all held, all implemented | 12 mods |
| `UnityEngine.Mesh` | get_vertexCount, get_triangles, .ctor, Clear, MarkDynamic, RecalculateBounds, RecalculateNormals, SetColors, SetTriangles, SetTriangles, SetUVs, SetVertices, set_colors, set_indexFormat, set_triangles, set_uv, set_vertices, get_bounds, get_uv, get_vertices | all held, all implemented | 16 mods |
| `UnityEngine.Object` | op_Equality, op_Inequality, GetInstanceID, get_name, Destroy, set_name | all held, all implemented | 30 mods |
| `UnityEngine.Quaternion` | AngleAxis, Euler, LookRotation, get_identity, op_Multiply, op_Multiply | all held, all implemented | 17 mods |
| `UnityEngine.Random` | Range | all held, all implemented | GimmeSomeSlack |
| `UnityEngine.Rect` | get_height, get_width, get_x, get_xMax, get_y, get_yMax, .ctor, get_zero | all held, all implemented | 76 mods |
| `UnityEngine.RenderTexture` | ReleaseTemporary, set_active, GetTemporary, get_active | all held, all implemented | FlowWorks, Graffiti |
| `UnityEngine.RenderTextureFormat` | (type only) | all held, all implemented | FlowWorks, Graffiti |
| `UnityEngine.RenderTextureReadWrite` | (type only) | all held, all implemented | FlowWorks, Graffiti |
| `UnityEngine.Rendering.IndexFormat` | (type only) | all held, all implemented | FlowWorks, GimmeSomeSlack |
| `UnityEngine.Rendering.ShaderPropertyType` | (type only) | all held, all implemented | Biomes |
| `UnityEngine.ScaleMode` | (type only) | all held, all implemented | GimmeSomeSlack, NullTexTrace |
| `UnityEngine.Scripting.GarbageCollector` | get_isIncremental | all held, all implemented | GimmeSomeSlack |
| `UnityEngine.Shader` | get_isSupported, GetPropertyCount, PropertyToID, get_renderQueue, GetPropertyName, SetGlobalVector, GetPropertyType, GetGlobalVector | String GetPropertyName(Int32): stub-logs-returns-default; Rendering.ShaderPropertyType GetPropertyType(Int32): stub-logs-returns-default | 27 mods |
| `UnityEngine.SystemInfo` | get_supportsInstancing | all held, all implemented | Ignition |
| `UnityEngine.TextAnchor` | (type only) | all held, all implemented | 8 mods |
| `UnityEngine.Texture` | get_height, get_width, set_filterMode, set_wrapMode, get_wrapMode | all held, all implemented | 35 mods |
| `UnityEngine.Texture2D` | .ctor, Apply, Apply, Apply, LoadRawTextureData, ReadPixels, ReadPixels, SetPixel, SetPixels, SetPixels32, GetPixel, GetPixels32, get_blackTexture, get_whiteTexture | all held, all implemented | 39 mods |
| `UnityEngine.TextureFormat` | (type only) | all held, all implemented | CreatureBehaviors, FlowWorks, GimmeSomeSlack, Graffiti, Stillsand, WeatherSuiteHook |
| `UnityEngine.TextureWrapMode` | (type only) | all held, all implemented | 9 mods |
| `UnityEngine.Time` | get_frameCount, get_realtimeSinceStartup, get_unscaledDeltaTime | all held, all implemented | AtmosphericBase, Biomes, CreatureBehaviors, FlowWorks, GimmeSomeSlack, TheForge |
| `UnityEngine.Transform` | set_position, get_position | all held, all implemented | CreatureBehaviors, ExplosiveKnockback, RustCathedral.Hum |
| `UnityEngine.Vector2` | op_Inequality, Dot, get_magnitude, get_sqrMagnitude, ToString, .ctor, Normalize, Lerp, get_normalized, get_one, get_zero, op_Addition, op_Division, op_Multiply, op_Subtraction, op_UnaryNegation, x:Single, y:Single | all held, all implemented | 71 mods |
| `UnityEngine.Vector3` | op_Inequality, Angle, Distance, Dot, get_magnitude, get_sqrMagnitude, .ctor, Normalize, Cross, Lerp, get_forward, get_normalized, get_one, get_right, get_up, get_zero, op_Addition, op_Division, op_Multiply, op_Multiply, op_Subtraction, op_UnaryNegation, x:Single, y:Single, z:Single | all held, all implemented | 42 mods |
| `UnityEngine.Vector4` | .ctor, .ctor, w:Single, x:Single, y:Single, z:Single | all held, all implemented | Biomes, Cauldron, CreatureBehaviors, ExplosiveKnockback, FlowWorks, NullTexTrace |

47 Unity types, 265 members.

## What this page does not prove

- **Pictures.** The same game drawing code runs on a new engine. No static check says that a frame looks the same.
- **Harmony 3 at load.** Harmony installs patches through the runtime's method-body replacement, and .NET 10 can
  inline small methods, so a patch on a small method may not run every time. The wiki (fact 7 of the research page)
  warns about the zero-argument `PatchAll()` for this reason. The log of a 1.7 load names what Harmony refuses.
- **DLLs of other mods** (VEF, Quarry, Large Pawns and others) that our bridges call. Only our own DLLs were read.
- **Def changes.** This page compares code. The two RimSage servers (`rimsage16`, `rimsage17`) index each build's
  defs. A def comparison is another ticket.
- **Rebuilt DLLs.** The 77 DLLs read here are the committed `net472` builds. A `net10.0` build would reference
  `UnityStubs` directly and could resolve some overloads differently.
