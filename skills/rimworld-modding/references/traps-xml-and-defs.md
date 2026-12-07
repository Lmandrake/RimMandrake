# traps — XML patches and defs

The authoring surface itself — xpath, `PatchOperation*`, inheritance, `ParentName`, def shape and the fields the engine reads.

**Read this one before writing a patch.** These are the traps that cost a game load rather than a rerun, because a bad patch fails *silently* and you find out 25 minutes later.

What goes in, and what does not: `references/traps.md`.

---

### An animal registered into a biome from both directions crashes the biome's animal table
**Symptom:** `System.ArgumentException: An item with the same key has already been added. Key: Armadillo`, thrown from `BiomeDef.CommonalityOfAnimal`. Three unrelated mods broke at once and none was the cause: Choose Wild Animal Spawns died in its static constructor, Giddy-Up logged "error calling AllWildAnimals … Skipping", Biome Compatibility Project threw inside the post-long-event queue.
**Cause:** an animal reaches a biome two ways — the biome's `<wildAnimals>` list, or the animal's `<race><wildBiomes>` list — and both `Add()` into one dictionary keyed on PawnKindDef. Beasts of the Rim redefined vanilla `Armadillo` with `wildBiomes` entries Core already listed; separately the Titans mod listed `TropicalSwamp` **twice inside its own** `wildBiomes`.
**Fix:** remove the **animal side** (`<wildBiomes>`), never the biome side — the biome's list keeps the animal spawning at the biome's commonality, so nothing is lost. For a self-duplicate, `.../TropicalSwamp[2]` with the same predicate in the conditional test. An offline duplicate-scan of both directions across 1,168 animals takes seconds and found exactly three bad pairs.
**Recurs when:** any engine field that is a `Dictionary<Def, X>` populated from two directions — the exception names the *key*, never the mod, so the log gives no attribution.

---

---
- **A defect a PatchOperation CREATES is invisible to any reader of mod XML; ask the def dump capture, and treat its list as a floor.** Two mods' patches can each look fine on disk (one adds a biome to `race/wildBiomes`, ours adds the animal to the biome's `wildAnimals`) while the post-patch game collides. `DefDump/captures/<id>/defs/*.json` carries the post-patch fields; `src/RimMandrake/Utils/biome_animal_conflicts.py` is the worked example. The log undercounts structurally: `BiomeDef.CommonalityOfAnimal` throws at the first duplicate key per biome (the log named 12, the capture 27). The capture reports the engine's answer, not the field: `DefDumper.cs` serialises `CommonalityOfAnimal` inside a bare `catch { }`, the throw leaves a partial cache, and every animal never reached reads a plausible 0f (181 of 744 weights), so a computed zero can mean the computation died. The capture is also self-erasing: it is taken after every patch, so a defect a shipped patch already cured is invisible (56 found vs 61 shipped). Never ship a capture-derived list as the fix file; the shipped set stays the union of every pair ever found.
- **Check three defects at every biome review before scoring it.** Seen in 5 of 7 grandfathered biomes: ratified creatures never built (art already done in artpipe); invented-name content stranded in the campaign tier (it belongs in the free tier); campaign patches that wholesale-Replace an `RM_` list or gate on a donor/`RUT_` twin def.

### `Inherit="False"` makes a correct patch a silent no-op
**Symptom:** a rebalance patch aimed at an abstract base applied cleanly — zero errors in `Player.log` — yet only 7 of 15 lightsabers went to power 99 / AP 0, and 8 stayed at 26 / AP −1.
**Cause:** another mod injected a whole replacement list onto each concrete def: `<li Class="PatchOperationAdd"><xpath>Defs/ThingDef[defName="Force_Lightsaber_Curved"]</xpath><value><tools Inherit="False">…</tools></value></li>`. `Inherit="False"` discards the parent's list outright, so our operation edited a node nothing inherits from any more. The child's tool *labels* also changed (`point` → `tip`), so a re-aimed xpath built from the base's labels would have matched nothing either.
**Fix:** offline inheritance resolution cannot see this — the injection happens at *patch* time. Compare the **live** tool labels against the ones the declarer wrote; where they differ, aim at the concrete `defName` instead of the base.
**Recurs when:** partial success across a def family — that is the signature. Read the other mod's `Patches/` folder, including `AdditionalMods/` and `LoadFolders.xml`-gated directories, not just its `Defs/`.

---

---

### ParentName is LOAD-ORDER dependent, and failing it corrupts map generation
**Symptom:** `XML error: Could not find parent node named "OuterRimTestColonyPawnKind" for node "PawnKindDef"` ×12, then `Config error in Jawa_Spawn_Hutt: no race`, `Jawa_Spawn_Hutt has no combatPower.`, `NullReferenceException at Verse.PawnKindDef+<ConfigErrors>d__156.MoveNext ()`. Downstream: `NullReferenceException at Verse.RaceProperties.get_AnyPawnKind () / Verse.ThingDef.ResolveIcon ()`, and `Error in GenStep: NullReferenceException at RimWorld.ScenPart_StartingAnimal…<PossibleAnimals>b__0 / RimWorld.Scenario.GenerateIntoMap` and `at RimWorld.BiomeDef.CommonalityOfAnimal` — traces naming only vanilla classes.
**Cause:** our patch mod sat at load position 20 while the mod defining the abstract parent sat at 38. Inheritance is **not** resolved order-free after the combined document is built: a child whose parent's mod loads later does not inherit, and everything the parent supplied is simply absent. A race-less PawnKindDef is then a landmine for every vanilla routine that enumerates pawnkinds. A manager re-sort caused it after the same defs had worked for days.
**Fix:** restore the load order; nothing in the defs needed changing. Assert load order in code before every launch — pick a def your mod inherits from or patches, find its owning mod, assert your index is greater.
**Recurs when:** a `Config error … no <field>` on a def that should inherit it, or a vanilla-only stack trace — grep the log for `Could not find parent node` and `Config error in <YourPrefix>` before believing the trace.

---

---

### Retargeting a gene family is two files, and the old family must stay
**Symptom:** swapping the six `Eyes_<colour>_Feline` genes on `BTD_Hutt` for the `Eyes_<colour>_Reptile` ones looks like a six-line find-and-replace in `HuttEyes_Slitted.xml`.
**Cause:** two patches cooperate. `HuttEyes_RestoreRenderNodes.xml` puts back the `renderNodeProperties` that [LFS] Genes Expanded strips whenever Facial Animation is installed. The live dump shows them **present** on `Eyes_*_Feline` only because our own restore file put them there, and **stripped** on `Eyes_*_Reptile` — so retargeting the assigning file alone hands the xenotype six genes that draw nothing, i.e. Hutts with no eyes. Separately, editing a `XenotypeDef` never rewrites existing pawns: the save held 24 Feline eye genes on already-spawned Hutts plus one on an unrelated pawn, so deleting the old family blinds them on load.
**Fix:** restore **both** families and let the xenotype roll only the new one. Every op is guarded `[not(renderNodeProperties)]`, so the unused half costs nothing on a save with none of those pawns.
**Recurs when:** any xenotype, backstory or gene-roster change — search the `.rws` for the old defNames as a LITERAL, `MEASURE_ALLOW_SCAN=1 grep -c '<def>NAME</def>' <save>.rws` (the blind-scan hook refuses a bare `grep` of a save, and the bare defName matches the registry entry rather than an instance), and re-read the *unpatched* sibling def, because a repaired state is evidence about your patch, not about the mod.

---

---

### A build-over tier ladder deadlocks if the rungs disagree on terrain affordance
**Symptom:** in a three-tier "build the next tier over the previous one" ladder, tier 1 places fine and tier 2 then refuses to place over it forever — no error, no log line, just a blueprint the game will not accept. XML is valid, every def resolves, textures load, `validate_patch.py` is happy.
**Cause:** RimWorld checks `terrainAffordanceNeeded` against the terrain *under* the cells, and **a floor cannot be built on a cell occupied by an edifice**. The moment tier 1 stands on terrain that does not satisfy tier 2, the terrain can never be upgraded, because the thing blocking the upgrade is the thing being upgraded.
**Fix:** decide before authoring, never after. Either every rung declares the same affordance, or the ladder relaxes to the lowest affordance any rung needs, which diverges the def from the donor it copies, or the lowest rung names no `terrainAffordanceNeeded`. WreckedMachines does the last: its wreck names none (rule `R_ground` in `src/RimMandrake/WreckedMachines/DESIGN.md`), and its working levels keep VFE's `FactoryFloor`. `GenConstruct.CanPlaceBlueprintOver` accepts a floor blueprint under a standing building only when the building names no ground need or the new floor holds that need (read from the 1.6 source 2026-11-27, not yet seen in play; lesson `20261127T105552Z-CONDUCTOR-mod-s-wreck-or-ruin-def.md`).
**Recurs when:** copying a donor def to make a derived tier — any field the game evaluates against the cells beneath a building is a ladder invariant, not a per-tier choice. Behaviour fields are free to copy; placement fields bind the whole chain.

---

---

### Building one thing over another is vanilla in 1.6 (`replaceTags`) — and Replace Stuff forbids our case
**Symptom:** the repair ladder's whole loop is "build the working machine over the wreck", and `DESIGN.md` named **Replace Stuff - Continued** (WS 3526354009, installed) as the compatibility target for it. Nobody had opened the mod.
**Cause:** two things. Its shipped `Source/` shows `NewThingFrame.cs:75` `CanReplace` returning false when `!oldDef.building?.deconstructible`, and `CanReplaceNewThingOverOldThing.cs:17` is a Harmony **postfix** on `GenConstruct.CanReplace` forcing `__result = false` when either side is a non-deconstructible attackable building — overriding cases vanilla would allow. Our wreck was `deconstructible=false` by design. Separately, **1.6 added `replaceTags`, a top-level `ThingDef` field** (sibling of `<building>`, not inside it): Core gives `Stool` `<replaceTags><li>Chair</li></replaceTags>` so it and `DiningChair` build over one another with no mod and no C#.
**Fix:** give every tier the same `replaceTags` entry and keep them deconstructible so the third-party postfix never fires.
**Recurs when:** adopting a dependency for a mechanic — grep `Data/Core/Defs` first, since 1.6 added fields that predate everyone's memory of "how you do this", and read the mod's shipped `Source/` rather than its store page, which describes the happy path and never the guards. This failure prints **no log line at all**, so it costs a full ~25-minute load to find.

---

---

### "It is placeable" and "it can be removed" are different claims — and the do-not-place twins are one word apart
**Symptom:** planning a salvageable ground-hulk from RimWorld's shipped ruins kit, the obvious picks were the thematically perfect ones — `AncientGravEngine`, `AncientGravReactor`, `AncientTerraformer`, the three 7×7 `Ancient*Vent`s, and BTD's four purpose-made *damaged gravship engines*. **Every one of them refuses deconstruction.** A colonist simply will not take the job; the only removal route is explosives. Eight of them were in my first draft of a "place these" list.
**Cause:** two abstract parents that look identical from a texture folder (`Data/Core/Defs/ThingDefs_Buildings/Buildings_Ancient_Outdoors.xml:4-28`). `AncientBuildingBase` sets `alwaysDeconstructible true`; `NonDeconstructibleAncientBuildingBase` sets `deconstructible false`. Across the active stack **73 defs** are on the second parent. The sharpest instance: **`AncientCryptosleepPod` cannot be deconstructed, while `AncientCryptosleepCasket` is the richest salvage in the whole kit (Steel 180 + Uranium 5).** Same art family, one word apart in the defName.
**Fix:** before designing any economy around shipped props, read `building.deconstructible` from the **live merged dump**, not the XML — mods patch it, and *Vanilla Vehicles Expanded* has already rewritten the entire Core vehicle-wreck set's `costList` in this install. Then apply the second test, which is the one that actually bites: **deconstructible ≠ yields anything.** Of 181 Core+DLC ruins defs, 167 deconstruct, but only **55 have a `costList`**; 33 have `killedLeavings` only, and **89 return nothing either way.** Actual yield is `costList × resourcesFractionWhenDeconstructed` (default 0.5), and `resourcesFractionWhenDeconstructed` is itself patchable — *Salvage Rubble* ships `0.00025` over a `Steel 1000` list to make a huge pile yield a trickle.
**Generalises to:** every "reuse the shipped assets" plan. Placement, removal, and yield are three independent properties and a def can pass any one while failing the others. Two companions found the same day: **a `TerrainDef` can never yield anything on removal** — terrain has no deconstruct-for-resources route at all, so a salvage economy cannot live in a floor no matter what its `costList` says; and for gravships, **`IsSubstructure` reads `HasTag("Substructure")`, NOT the affordance list** — `BTD_QuestSiteSubstructure` grants the `Substructure` *affordance* while omitting the *tag*, so things build on it but it does not connect or count toward capacity. Reading the affordance instead of the tag inverts the answer.

---

---

### A def that is not listed on its consumer's own list is loaded, valid, and never called
> 📎 **Historical example — we do not ship this any more.** The mod that produced this
> lesson (`JawaSeaShaper`, an in-game worldgen step) was deleted on 2026-08-19: the user
> ruled that nothing aimed at RimWorld's in-game worldgen survives, and Ash'karr's map now
> arrives through the live bridge. **Do not read anything below as a live instruction to
> author or register a worldgen step.** The registration trap itself is generic and is the
> reason the entry stays.

**Symptom:** a custom `WorldGenStep` is authored, the `WorldGenStepDef` parses, the C# class resolves, the DLL loads, `validate_patch.py` is clean — and world generation produces a completely unshaped planet. No error, no warning, no log line. It looks exactly like a step that ran and decided to do nothing.
**Cause:** `PlanetLayerDef.GenStepsInOrder` is `worldGenSteps.Where(...).OrderBy(...)` over the **layer def's own private `List<WorldGenStepDef> worldGenSteps`** — *not* over `DefDatabase<WorldGenStepDef>.AllDefs`. `Data/Core/Defs/PlanetLayerDefs/PlanetLayers.xml:14-26` lists the Surface layer's steps **by defName** (Terrain, Lakes, Rivers, Mutators, Landmarks, AncientSites, AncientRoads, Pollution, Factions, Roads, Features). Membership of that list is what makes a step run; defining the def only makes it exist.
**What the registration would have been** (recorded so the mechanism is legible, *not* as a step to take): a `PatchOperationAdd` of the defName into `/Defs/PlanetLayerDef[defName="Surface"]/worldGenSteps`. ⚠️ **Position in the list does not set execution order** — `GenStepsInOrder` sorts by the `WorldGenStepDef`'s own `<order>` field, so append and let `order` place it. ⚠️ The list is cached in `PlanetLayerDef.cachedGenSteps` on first read, so this must be a load-time patch and cannot be done at runtime.
**Recurs when:** any def type whose consumers hold their own curated list instead of querying the database — the def existing is not the same claim as the def being *reachable*. `PlanetLayerDef.worldGenSteps` and `PlanetLayerDef.worldDrawLayers` both work this way. The tell is a `List<SomeDef>` field on another def; when you see one, membership is the registration and the DefDatabase is irrelevant.

---

---
- **A hand-ported donor creature can keep `VEF.AnimalBehaviours.*` class comps with no `MayRequire`** while the `aa_port.py` ports guard them; our biome mods do not declare VEF, so an unguarded VEF `Class` errors at load without it. Scan for `Class="VEF.*` without `MayRequire` after any port.

### Vanilla's river step sources its mouths from the BIOME, but paths on ELEVATION
**Symptom:** a worldgen step raises or lowers tile elevation before the river step and the rivers come out wrong — either starting inland at nothing, or ignoring a new coastline entirely.
**Cause:** the two halves read different fields. `WorldGenStep_Rivers.GetCoastalWaterTiles` selects river MOUTHS by `PrimaryBiome == BiomeDefOf.Ocean` with a non-Ocean neighbour. The pathing then uses `GetImpliedElevation(tile)` = `elevation + {Hilliness 2→15, 3→250, 4→500, 5→1000}` and terminates on `WaterCovered`, i.e. `elevation <= 0`. So a tile raised out of the sea without a biome change keeps its stale `Ocean` label and stays a river mouth on dry land; and a tile lowered without an `Ocean` label is water that no river will ever aim at.
**Fix:** write `elevation` and `PrimaryBiome` **together, both directions**, in any step that moves the coastline. Nothing re-runs biome selection after `WorldGenStep_Tiles` at order 5.
**Recurs when:** editing tiles between order 5 and order 200. Also note `hilliness` contributes up to **+1000** to implied elevation — far more than a typical elevation delta — so adjusting elevation alone can be swamped, and `AccumulateFlow` reads only `rainfall` and `temperature`, so flow volume does not follow a coastline change unless those move too.

---

---

### `xenotypeChances` is a def-keyed dictionary — the xenotype is the ELEMENT NAME, not a value
**Symptom:** a patch re-pointing a pawn kind at a different xenotype matches nothing. The xpath looks right, the def exists, `validate_patch.py` is clean, and nothing errors — the kind just keeps generating the old xenotype.
**Cause:** the block is
```xml
<xenotypeSet><xenotypeChances><OuterRim_Jawa>999</OuterRim_Jawa></xenotypeChances></xenotypeSet>
```
`<OuterRim_Jawa>999</OuterRim_Jawa>` means *this xenotype, this weight*. **There is no `<li>` and no text node naming the xenotype**, so every instinctive xpath — at a `<li>`, at a value, at a `defName` attribute — targets something that does not exist.
**Fix:** replace the whole `xenotypeChances` node. Guard with `PatchOperationConditional` testing the child element (`.../xenotypeChances/OuterRim_Jawa`) and `PatchOperationReplace` the parent; the inner/outer xpath mismatch is intentional and the validator's warning about it is expected here.
**Recurs when:** any def field whose entries have a `LoadDataFromXmlCustom` that reads the node name as a def (not a true C# `Dictionary`, which takes `<li><key/><value/></li>`) — the def becomes a tag name. `xenotypeChances` is the one that bites, but the shape is general: **if a block's children are named after defs rather than being `<li>`, the key is the tag and you must replace the container.** ⚠️ `OuterRim_Jawa` exists as BOTH a `XenotypeDef` and a `PawnKindDef` in the same file — the `xenotypeSet` lives on the pawn kind, so patching the xenotype changes nothing.
**Timing:** `xenotypeSet` is read at PAWN GENERATION, so a patch that lands after a world exists never fixes that world's colonists. It is a pre-worldgen gate, not a tuning patch, and it fails by producing quietly wrong pawns rather than an error.

---

### A `<Baseliner>` entry in `xenotypeChances` is a silent NO-OP — you cannot force pure Baseliner this way against a faction's own xenotype set
**Symptom:** a `PawnKindDef.xenotypeSet` written with the correct shape from the entry above (`<xenotypeChances><Baseliner>1</Baseliner></xenotypeChances>`, verified against `XenotypeChance.LoadDataFromXmlCustom`) still produces a non-Baseliner xenotype at spawn when the pawn is generated for a real faction with an ideoligion. Works fine — always Baseliner — when spawned into a faction with no meme-driven xenotype preference (e.g. the player's own colony).
**Cause:** `PawnGenerator.XenotypesAvailableFor`'s local `AddOrAdjust` helper explicitly skips Baseliner: `if (xenotypeChance.xenotype != XenotypeDefOf.Baseliner) { ...add to the weighted pool... }`. Baseliner is never an assignable weight — it is computed afterward as `1f - sum(everything else)` and added only if positive. So a kind's own `<Baseliner>1</Baseliner>` entry contributes literally nothing; the pool is built ONLY from `factionDef.xenotypeSet` (gated on `kind.useFactionXenotypes`) and, unconditionally, `faction.ideos.PrimaryIdeo.memes[*].xenotypeSet`. A faction whose primary ideology carries a meme with its own `xenotypeSet` will out-weight your "forced" Baseliner every time, regardless of `useFactionXenotypes`.
**Fix:** there is no `PawnKindDef`-level lever that forces Baseliner against a meme. The engine-level equivalent (`PawnGenerationRequest.ForceBaselinerChance = 1`, checked in `GetXenotypeForGeneratedPawn` BEFORE the whole faction/meme pool is even built) is a generation-request field, not something settable from static XML — reaching it needs a Harmony patch on the generation request, or accepting the faction-meme exception as a real, low-priority gap.
**Recurs when:** authoring any race/kind meant to always generate as Baseliner (a droid, a construct, a "no exotic genes" design intent) and testing only against the player's own faction — the gap only shows up once a real hostile/neutral faction with an exotic meme is in the generation path. Live-tested 2026-08-30 (`DROIDWORKS_FLESHTYPE_NEEDS_GAP_1`): `faction: PlayerColony` spawns were always Baseliner; `faction: None` (resolved to a random real faction) intermittently produced the faction's own meme-driven xenotype instead.

---

### `isOrganic:false` on a Humanlike-intelligence race NREs pawn generation for any faction with an ideoligion
**Symptom:** `jawa/spawn_pawn`/any world-pawn or raid spawn of a race whose `FleshTypeDef.isOrganic` is `false` fails intermittently-to-consistently (0-100% depending on the resolved faction) with `Error while generating pawn. Rethrowing. Exception: System.NullReferenceException`, stack rooted in `Verse.PawnGenerator.GenerateTraits`/`GeneratePawnRelations` (often surfacing through a Harmony patch on those methods, e.g. `AlienRace.HarmonyPatches.GenerationChanceGenderless` or `LovePartnerRelationUtility.HasAnyLovePartnerOfTheOppositeGender`). Spawning the SAME race into the player's own faction never fails.
**Cause:** `Verse.PawnComponentsUtility.AddAndRemoveDynamicComponents` only allocates `pawn.relations` `if (pawn.RaceProps.IsFlesh)`, and `RaceProperties.IsFlesh` is exactly `FleshType.isOrganic`. Vanilla's own mechanoids are safe from this because they are also non-Humanlike intelligence (`ToolUser`/`Animal`), which skips full relation generation entirely — but a race that is BOTH `isOrganic:false` (wanted: no organic tending/rot, EMP/ion eligibility) AND `intelligence: Humanlike` (wanted: real traits/backstory/social) goes through the FULL relation-generation pipeline regardless, which unconditionally touches `pawn.relations`. NRE on the null tracker.
**Fix:** none shipped yet — the safe fix is a Harmony postfix on `PawnComponentsUtility.AddAndRemoveDynamicComponents` (or the private method it delegates to) that also allocates `pawn.relations` for Humanlike-intelligence pawns regardless of `IsFlesh`. Does not require deciding whether the race should ever actually GET relations populated (spawn/family chances can be tuned to zero separately) — it only needs to exist so the generator doesn't null-deref reading it.
**Recurs when:** any droid/construct/undead-style race wants BOTH "not organic" (via `isOrganic:false`, whether on a custom `FleshTypeDef` or a shared one like `Mechanoid`/`Asimov_Automaton`) AND `Humanlike` intelligence — a combination several real mods reach for on purpose (droid packs, robot companions) and vanilla was never built to support together. **Confirmed NOT limited to new content**: the already-shipped `OuterRim_BattleDroid` (`Asimov_Automaton` fleshtype, patched to `isOrganic:false` by a project doctrine patch) reproduces the identical crash 10/10 in a batch test — this is a live risk for any mod list carrying that combination the moment a raid or wild encounter tries to generate one of those pawns, not something that only bites during authoring.
**Diagnosis tip:** rule out the newer/more obviously-suspect change first with a git-stash A/B test on a live quicktest — reverting the actual content edit and reproducing the identical crash is what proves it's an engine interaction rather than the new XML.

---
- **A `FactionDef` with no `fixedName` and no `factionNameMaker` NREs inside `NameGenerator`** when a lure or incident lazily creates the faction, so its raids can never arrive (`RM_FactionDef_KurrethSwarm`, `RSW_Shokk_FeraliskBrood`). `jawa/static_call` returns six stack frames for a throwing proof; use it, since a bare NullReferenceException hid this for two loads.

### `isJunk` on a scatterer lets a world-tile mutator silently multiply its count to ZERO
**Symptom:** a `GenStep_ScatterThings` with `countPer10kCellsRange 12~20` that should place 75–125 things on a 250×250 map, placing far fewer or none, with no warning — a count of 0 never enters the placement loop, so it cannot emit `could not find cell to generate at`.
**Cause:** `GenStep_Scatterer::CalculateFinalCount` is `CountFromPer10kCells(...) × GetPlacementFactor(map)`, and when `isJunk` is true `GetPlacementFactor` returns the PRODUCT of `TileMutatorDef::junkDensityFactor` over every mutator on the map's world tile. Of 337 mutators, five are **0** — `Dunes`, `Iceberg`, `VEE_DetachedIceberg`, `VEE_IceAndFire`, `VEE_QuicksandDunes` — and `Junkyard` is 15. The product is therefore 0, 1, or a power of 15; there is no gentle fraction.
**Fix:** predict the count as `range × area/10000 × junkDensityFactor product`, not the first two terms. Drop `isJunk` if the content must appear on dune or ice tiles, knowing it also stops keeping junk off the player start.
**Recurs when:** any `GenStep_Scatterer` subclass with `isJunk` — including `GenStep_ScatterGroupPrefabs`, whose `Generate` is a bare `base.Generate` call and inherits the factor unchanged.

---

### Copying defs out of a mod: `Name=` is a SECOND global namespace, and the check has to be against the mod set that SURVIVES
**Symptom:** a standalone mod built by copying another mod's defs validates clean, loads clean and renders perfectly — right up until the donor is switched off, which was the entire point of building it. Then heads, eyes and icons vanish with no error naming the copy.
**Cause:** three separate leaks, and a clean `validate_patch.py` cannot see any of them, because it resolves against the CURRENT load set where the donor is still installed and every stale reference still works.
1. **`ParentName` resolves a `Name=` attribute, never a defName**, and `Name=` is global across all mods. Leave a copied abstract with the donor's `Name` and it collides while the donor is present and disappears with it. A concrete def can carry BOTH `defName` and `Name=`, so a rename pass keyed only on `defName` misses it.
2. **A def can be reached only through an inherited one.** A closure that walks defs, then resolves abstracts in a second pass, will mark the abstract's references seen without expanding them — and the defs THOSE reach never enter the set. One queue, defs and abstracts together, or the set is quietly short.
3. **A grep for the donor's prefix only works if the rename STRIPS it.** `guy762_X` -> `RimMandrake_guy762_X` keeps the substring and the grep can never come back clean.
**Fix:** build the check the validator cannot: take the def dump, drop every def whose only the user is a departing packageId, and assert no reference in the new mod lands in that set. Do the same for texture paths against the files actually copied. Both must be zero.
**Recurs when:** any "own it outright so the donor can be removed" job — xenotype packs, retexture rescues, fork-a-mod. ⚠️ Also check `Class=` on modExtensions: a cosmetic extension can be compiled into the departing mod's own assembly (`EyeOffsetSouth.dll` ships inside Star Wars Xenotypes), and that is a C# dependency no XML grep will show you.

---

### An add-if-missing `<nomatch>` aimed at a container the def only INHERITS kills the whole sequence
**Symptom:** `[Jawa Doctrine Patches] Patch operation Verse.PatchOperationFindMod(Dark Ages : Beasts and Monsters) failed` — one line, naming a mod that is installed and active, on a generated patch file that had been believed to work for days. The named mod is a red herring twice over.
**Cause:** the standard add-if-missing idiom is `<Conditional xpath=".../statBases/MeatAmount">` with `<match>Replace</match>` and `<nomatch><PatchOperationAdd xpath=".../statBases">`. That `<nomatch>` silently assumes the **container** exists. `DA_Taraal` is `ParentName="DA_BaseTaraal"` and declares no `<statBases>` of its own — **patches run against RAW XML, before inheritance is resolved**, so the container genuinely is not there. The Add matched nothing, returned false, and `PatchOperationSequence` **stops at the first failure**, so every operation after it in the same block never ran. Here that was one neighbour; in a longer block it is everything downstream.
**The generator's blind spot, which is the reusable half:** the emitter decided "this def has `statBases`" by reading a **resolved** def dump, where a block inherited from a parent is indistinguishable from one the def owns. Any tool that reasons about patch targets from resolved defs will emit this bug. Gate on the def's **own** node — in `def_inventory.py` terms, `r.own.find("statBases")`, never the merged view.
**Fix:** either skip the def (safe, costs one def its patch), or make the `<nomatch>` a second `Conditional` that adds the whole `<statBases>` container to the ThingDef when it is absent. ⚠️ The second route needs certainty about whether a child's container **merges** with the parent's or **replaces** it — do not guess that with a live animal's `MoveSpeed` riding on the answer.
**Recurs when:** any `PatchOperationFindMod(...) failed` on a mod you can prove is active — see the inversion below — and any generated patch whose source of truth is a def dump rather than the XML on disk. `validate_patch.py` already WARNs on this exact shape ("inner xpath differs from the conditional test") but cannot separate the safe case from the fatal one, and on a large generated file it fires over a thousand times.

---

### 🔴 The inversion: a `FindMod` that FAILS proves the mod is PRESENT
**Symptom:** a queue item reads a `PatchOperationFindMod(<Mod>) failed` line as evidence that `<Mod>` is missing from the load list, and schedules work to retire the patch or reinstall the mod. Two seats acted on it.
**Cause:** `PatchOperationFindMod` returns **true** when none of its listed mods are active — an absent mod logs **nothing at all**. So the failure cannot mean absence. It means the mod IS active, its `<match>` ran, and something **inside** returned false. `ToString()` prints the outer wrapper while the return value comes from the inner op, which is why the error names the guard and not the defect.
**Fix:** read the inner operations. Confirm the mod's activity independently — `<name>` in its `About.xml` is what `FindMod` matches on, and the `packageId` is what `<activeMods>` lists, so check the right one for the question you are asking.
**Recurs when:** any patch error naming a wrapper — `FindMod`, `Sequence`, `Conditional`. **The op named in a patch error is the wrapper, not the failure.** `SKILL.md` carries this rule already; it was still misread, so the corollary is worth stating in the positive: *the failure is proof of presence.*

### 🔴 A regex over RimWorld XML must allow for ATTRIBUTES and SELF-CLOSING tags

Four wrong conclusions in one session, all the same bug, all reported to the user as
findings before they were caught:

* `<pawnGroupMakers>` did not match `<pawnGroupMakers Inherit="False">`, so a faction that
  fields droids correctly was reported as **broken and fielding humans**.
* `<xenotypeSet[^>]*>(.*?)</xenotypeSet>` did not match `<xenotypeSet Inherit="False" />`,
  so a faction with a deliberately EMPTY set was reported as **inheriting vanilla Hussars**.
* The same self-closing form made a write silently do nothing while
  `"<xenotypeSet" in text` was still true — the "success" was a no-op.
* `<(\w+)>([\d.]+)</\1>` missed `<RimMandrakeNikto MayRequire="…">0.300</…>`, so eight
  well-wired factions were reported as declaring **no xenotypes at all**.

⇒ Write `<tag(\s[^>]*)?>` and handle `<tag ... />` as a separate case, or use a real XML
parser. And when a def "has nothing", **print the raw block before believing it** — the
def was fine every single time; the pattern was not.

---
- **A `Plant` ThingDef cannot block line of sight at any `fillPercent`.** `GenSight`/`CanBeSeenOver` consult only the Building-only edifice grid, so a ruling that a plant 'cannot be seen over or past' has no def-only answer; it needs a Harmony hook or a comp.

## A `PatchOperationSequence` aborts at the first failure, taking the rest with it

`PatchOperationReplace` **throws** when its xpath matches nothing — it does not quietly
skip. Inside a `PatchOperationSequence` that ends the sequence, so **every operation after
the failure never runs**, and the log names only the one that threw:

```
PatchOperationReplace(xpath=".../comps/li[woolAmount][2]/woolAmount"): Failed to find a node
PatchOperationSequence: Error in the operation at position=47
PatchOperationFindMod(Mythic Ages: Megafauna Bestiary): Error in <match>
```

Read that outside-in and it looks like the FindMod guard missed the mod. It did not — the
mod resolved, the sequence ran, and op 47 killed it. **The visible symptom is at the
outside; the cause is `position=N`.** One dead op in a 300-op sequence silently discards
everything downstream of it, which is why this presented as "the whole patch file did
nothing".

🪤 **The op that rots is a POSITIONAL PREDICATE in a GENERATED patch.** This one was
emitted when the target mod gave the animal two comps carrying `woolAmount`, so the
generator wrote `li[woolAmount][1]` and `li[woolAmount][2]`. The mod later dropped one.
`[1]` still matched, `[2]` matched nothing, and a file that had been correct for months
began discarding half its own operations the day the donor updated.

⇒ **Name a list entry by a value it carries, never by its index** —
`li[woolDef="MA_HarpeagleFeather"]` cannot drift. This is the same rule that applies to
`pawnGroupMakers/li[kindDef="Combat"][commonality="100"]`, and it matters most in files a
script wrote, because nobody re-reads 14,000 generated lines.

✅ **Cheap standing check:** `grep -oE '<xpath>[^<]*\]\[[0-9]+\]'` over your patch folder.
Every hit is a time bomb waiting for the next mod update.

---

## `weaponMoney` is a CEILING, and a ceiling under the pool arms nobody

A `PawnKindDef` asks for weapons by tag, and the generator then keeps only those whose
market value is **at or below `weaponMoney`**. A kind whose tags resolve to a rich pool and
whose money sits under the cheapest member gets **nothing** — and it is as silent as having
no tags at all, because the tags are valid and the pool is non-empty.

Measured here: a scavenger kind asked for ion weapons that start at 800 on a budget of 120;
a hunter asked for a 1,250 bowcaster on 200; leaders on 2,200 pointed at a legendary tier
that starts at **12,000**. Five kinds, all of them looking perfectly correct in the XML.

⇒ **Validate money against the CHEAPEST member of the kind's own pool**, not against
intuition or against a neighbouring faction's numbers. The check is mechanical:

```
pool = {w for t in kind.weaponTags for w in weapons_with_tag(t) if w not in cut}
if not any(marketValue(w) <= kind.weaponMoney.min for w in pool): BROKEN
```

🪤 And the fix is often **vocabulary, not money**. A poor faction wanting an expensive
weapon class usually has a cheap member of that class somewhere in the stack under a
different tag — reaching it keeps both the poverty and the flavour, where raising the
budget destroys the first to get the second.

---

## A child `<tools>` list REPLACES the parent's; it does not merge

Same shape as `xenotypeSet` and `pawnGroupMakers`, and it bites harder because tools carry
`armorPenetration`, which is invisible in most inspection.

An abstract weapon base declaring `point`/`edge` at `armorPenetration 1` gives that to
nobody once a child def declares its own `<tools>` block — the child's list is the whole
list, and any field it does not restate is simply gone. A family of weapons can therefore
ship with the parent's penetration nowhere in sight while the parent's XML looks correct.

⇒ When a stat looks wrong on a def that inherits, **check whether the child re-declares the
container** before concluding the parent is broken. And when patching such a family, the
abstract is usually the wrong target: patch the concrete defs, or nothing changes for the
ones that opted out by redeclaring.

---
- **A list `<li>` inherited from a ParentName cannot be removed by xpath.** Inheritance resolves after PatchOperations run and list fields append the parent's items, so the `<li>` seen in the dump may exist in no file a patch can reach. A `PatchOperationRemove` matches nothing, and inside a `PatchOperationConditional` (true on no match) the log stays clean while the patch does nothing. Sever the append instead: `PatchOperationAttributeSet` putting `Inherit="False"` on the child's list node (preferred over replacing the node, so other mods' appended items survive). Check first by reading the def's own XML, not the dump.

## Invalid `RaceProperties` fields don't just get dropped — they can crash the whole mod load

**Symptom:** `<wildness>` and `<leatherLabel>` written INSIDE `<race>` — plausible
1.4-era fields, neither valid on 1.6 `RaceProperties` (`wildness` is
`StatDefOf.Wildness` in `<statBases>`; `leatherLabel` doesn't exist at all).
They parse-fail as ordinary `XML error: <field> doesn't correspond to any field`
warnings, the kind `SKILL.md` §1 calls harmless version-drift. Here they were not:
the whole mod load crashed and RimWorld auto-reset `ModsConfig.xml` to
Core-only, logging `"Resetting mods config and trying again."`
**Cause:** the malformed field leaves `RaceProperties` in a state that NREs
`ThingDefGenerator_Corpses.CalculateMarketValue` during corpse-gen `PreResolve`
— a step that runs for every race, unconditionally, while defs are still
loading. `validate_patch.py`/offline validation cannot see it: nothing about the
XML is malformed by its own rules, and the crash is two steps removed, inside
implied-def generation. Only a live load surfaces it. Also found in the same
pass: `CalculateMarketValue`'s only *unguarded* null path is
`butcherProducts[i].thingDef` — a butcher-product def that itself fails to
parse (e.g. a bad `HelixTellurox` shell def) NREs the identical way.
**Fix:** validate every `<race>` field against the live `RaceProperties` field
list before shipping, not against memory of an older version. When a load
recovers with only Core+expansions active and no crash you caused, check the
log for `"Resetting mods config"` first — that is the auto-recovery firing, not
your own config write silently failing (§ traps-mods-and-managers.md has the
matching entry for reading that state correctly). After a reset, the intended
mod list must be rewritten before the next launch; the reset persists to disk.
**Recurs when:** authoring or copying any `<race>` block from an older guide or
an unresolved-version mod — a rapid minimal-list load catches this in one
launch where the full 589-mod stack buries it in noise.

---
- **A wrong enum literal or a misplaced field can discard a whole ThingDef at parse, and "present in source, deployed, mod active" does not prove a def loaded.** `<purpose>None</purpose>` (`PlantPurpose` has only Food/Health/Beauty/Misc) silently dropped 15 plants. `<butcherProducts>` nested inside `<race>` is a `ThingDef` field, not a `RaceProperties` one, so it is silently ignored. After a "missing at load" mystery, grep with a comment-aware search (`grep -rn "<butcherProducts>" src --include=*.xml`) for race-nested occurrences and check enum values against the real enum.

## Every humanlike `PawnKindDef` owes `initialResistanceRange` and `initialWillRange`

Omit them and the game logs, per kind, per load:

```
Config error in <kind>: initial resistance range is undefined for humanlike pawn kind.
Config error in <kind>: initial will range is undefined for humanlike pawn kind.
```

Two lines each — 48 new kinds produced **108 red lines** in one load. Not fatal, and easy
to dismiss as noise, but they are also the numbers that decide what recruiting or enslaving
a captured pawn costs. A kind without them is not just noisy; it is meaningless to capture.

---

## `maxGenerationAge`/`minGenerationAge` are integer YEARS — they cannot express "always juvenile"

`PawnKindDef.maxGenerationAge`/`minGenerationAge` are `int` (years), so a
sub-1-year `AnimalAdult` threshold on a short-lived creature is not
representable. Forcing `maxGenerationAge=0` looks like the fix and instead
makes `PawnGenerator`'s age-roll loop exhaust its 300 tries and spam
`Log.Error` on every spawn.

⇒ For a permanently-juvenile creature, drop the `AnimalAdult` entry from
`race.lifeStageAges` entirely — `LifeStageUtility.GetLifeStageAgeForYears` caps
at the last remaining stage forever, regardless of rolled age. (2026-09-08)

---

## Deleting a def is not the whole cut — grep the repo for the dead defName as a final step

Removing `guy762_KotORWorkbench` left 86 dangling `recipeUsers`/
`descriptionHyperlinks` references and 50 dead JunkPile loot-table rows across
18 other files, invisible until the boot log's own cross-reference errors named
them. ⇒ A full-cut item needs an explicit repo-wide grep for the deleted
defName as its own final step — deleting the def's own file is not the whole
job. (2026-09-14)

---
Also grep the OWNING MOD'S DLL strings for the defName before cutting a def: a Cherry Picker removal of a def that C# looks up with `DefDatabase.GetNamed` turns into an NRE in that mod on every new/loaded game (`RimFridge_PowerFactorSetting` broke `RimFridgeComponent.StartedOrLoadedGame`). Read the FIRST error (the GetNamed miss), not the NRE under it. After a label rename, grep the old words across the whole def file and its Keyed strings too: comp letter labels/texts and death messages keep the old name.
- **Sunless plants need BOTH `growMinGlow 0` AND `growOptimalGlow 0`** (vanilla Glowstool). The light factor is `InverseLerp(growMinGlow, growOptimalGlow, glow)`, 0 at glow 0 while `growOptimalGlow` stays 1.0, so a plant with only `growMinGlow 0` is unlit and dies at 7.5 days. The selftest refuses the half-set.
- **A FlowWorks Mod Settings section can drive a building class no def uses** (`RM_SluiceGateSettings` -> `Building_RM_SluiceGate`; the player's sluice is `RM_Sluice`, a door). Before reviewing a setting's wording, grep Defs for a `thingClass` that uses the class it gates.

## `wildPlants`/`wildAnimals` use the `<DefName>commonality</DefName>` shorthand — not `<li>`

Same dictionary-keyed shape as `xenotypeChances` above, and it bites the same
way: a parser (or a person) expecting `<li><plant>…</plant></li>` children
reads every row as empty and reports the biome's roster as `None`. It produced
two flatly contradictory measurements of the same file in one session, until
the raw block was read directly. Same class as the northstar dict-vs-attr
trap: **when two of your own reads of one file disagree, the parser is wrong,
not the file.**

A patched-in `<wildAnimals>`/`<wildPlants>` entry also cannot be attributed by
hunting for a nearby `<xpath>` element — resolve the target from the
`PatchOperation`'s OWN xpath and read the species from its `<value>`. The lazy
version silently placed one creature in the wrong biome and missed another
entirely, understating a roster 2-vs-4. An `RM_` twin's `BiomeDef` often carries
only generic vanilla filler; its real campaign roster is patch-added, so
reading the `BiomeDef` alone sees the wrong half of a twin.
(`BIOME_SPECIFIC_FAUNA_LAW_1`, 2026-09-22)

---
- **A list field read by `LoadDataFromXmlCustom` takes `<Name>value</Name>`; the `<li>` form throws and RimWorld discards the WHOLE containing def, silently.** The loader takes the node NAME as the key and the node TEXT as the value (`ParseHelper.FromString<float>(xmlRoot.FirstChild.Value)`), so `<li><animal>X</animal><commonality>1.0</commonality></li>` makes `FirstChild` an element whose `.Value` is null, an `ArgumentNullException`, and the def is gone. The patch layer reports success; the only evidence is `Exception loading def from file <X>.xml` plus later `Failed to find <Type> named <Y>. There are N defs of this type loaded.` Confirmed for `BiomeAnimalRecord` (`wildAnimals`) and `WeatherCommonalityRecord`, while `biomeConfigs`/`FactionDef` fields ARE `<li>`: the shape is per record class, so before writing ANY generator that emits into a list field, read that class for `LoadDataFromXmlCustom`. One generator emitting `<li><animal>` destroyed 26 BiomeDefs (94.8% of the painted planet, 3,037 cross-reference errors, an 84 MB log). Also check what the field RESOLVES to: `wildAnimals` wants a PawnKindDef and several defNames exist as both a ThingDef and a PawnKindDef.

## `<ingestible />` (self-closed) is NOT "no ingestible" — it CONSTRUCTS a bare properties object

An empty `<ingestible />` element still builds an `IngestibleProperties`
instance; it does not suppress the field the way omitting the tag would.
Reparenting a plant that carried one, from `PlantBase` to `PlantBaseNonEdible`,
turned one Config error into two (`undefined preferability` + `no foodType`) —
there was suddenly no parent left to merge the missing fields in from.

⇒ Override the one field that is actually wrong and inherit the rest; do not
reparent away from a base that was silently supplying fields. And re-verify a
def fix on a second load — this one read as fixed offline. (2026-09-21)

---

## A patch file placed under a mod's `Defs/` folder parses as a Def, and every operation in it is INERT

It logs `Type PatchOperationX is not a Def type` once, then is silent forever
— every operation inside never runs. ⇒ Scope any patch-content search by
`root.tag == "Patch"`, never by folder name or by grepping for `PatchOperation`
mentions: a string search over `Defs/` files returned ~20 hits that merely
*mention* PatchOperation; the real count of misplaced, inert patch files was 2.
(`PATCH_FILES_UNDER_DEFS_INERT_1`, 2026-09-21)

---

## A duplicate-defName scan over-reports badly unless keyed on def TYPE, not on the bare name

32 raw "duplicate defName" hits became 1 real collision once typed: 6 were
`ThingDef`/`PawnKindDef` pairs legitimately sharing a name (a `PawnKindDef`
carries a `<race>` element, which fools an "is it an animal" filter into
treating the pair as one def counted twice), and 30 were a dead def tree under
`Source/` that RimWorld never loads. ⇒ Key any duplicate scan on
`(defType, defName)`, and exclude anything under a `Source/` (or otherwise
never-loaded) tree before counting. (2026-09-22)

---

## A `--` inside `<!-- -->` doesn't just fail quietly — it can wedge the owner's live game behind a stack of popups

`SKILL.md` §4 already states the rule (no double hyphen inside an XML
comment). What is easy to under-rate: RimWorld auto-opens an error-log popup
**per malformed file**, so a house style of using `--` as an em-dash in prose
comments ("fails silently -- nothing logs it") produced ~8 stuck popups behind
one another on `Armoury/About.xml` before anyone found it
(`ARMOURY_LOADAFTER_STALE_1`, 2026-09-08). ⇒ Brief any subagent writing a long
prose comment into an XML file not to use `--` inside `<!-- -->`, and have it
run `xml.etree.ElementTree.parse()` on the file afterward — ElementTree
correctly rejects this; it is not a lenient parser here.

---

## Full paragraphs behind `SKILL.md` §4's rules

Each heading below matches one rule in `SKILL.md` §4. The text here is the full paragraph with its incident.

### Mis-cased enum value discards the whole target def

**A mis-CASED enum value discards the whole target def, exactly like the `<li>`
mistake above.** `Verse.ParseHelper.FromString` calls `Enum.Parse`
case-SENSITIVELY, so `<viscosityClass>water</viscosityClass>` (lowercase) where
the enum member is `Water` deletes the ENTIRE target def — not just the
field. (1.6 logs one line, `Exception loading def from file …`, which names the file and not the def.) One generated compat patch wrote a lowercase value onto nine vanilla/DLC
TerrainDefs and thereby deleted them outright, so every biome's water-terrain
reference read null and NO map generated visible water. A generator that emits
enum values must normalise them and REFUSE an unknown/wrongly-cased member
rather than write it.

### `Graphic_Random` texPath names a folder, not a file stem

**`Graphic_Random`'s `texPath` names a FOLDER, not a file stem.** The path is
`Things/.../ScrapNest` with `ScrapNest_a/b/c.png` inside it — never
`.../ScrapNest/ScrapNest`. `validate_patch.py` catches the stem form as a hard
ERROR, but it can also over-escalate: a CORRECT vanilla `texPath` gets flagged
as ERROR too once the mod ships its own `Textures/Things/` root, because the
validator then treats `things/` (lowercase, vanilla's own convention) as
colliding with the mod's own namespace. Read the actual FAIL reason before
trusting the ERROR label on this one.

### XML comments cannot contain a double hyphen

**XML comments cannot contain a double hyphen.** `--` anywhere inside `<!-- -->`
is a hard parse error, and it takes the whole file with it, not just the
comment. Separator lines made of dashes and arrows written as `->` are the usual
culprits. Use `===` for rules and `→` or `to` for arrows. Never do a
find-and-replace of `->` across the file either: it corrupts every `-->`
terminator into `-=>`.

### Migrate by NODE, never by string

**Migrate by NODE, never by string.** defNames are unique within a def *type*, not
across types: `OuterRim_Geonosian` is both a `XenotypeDef` and a `PawnKindDef`, and
a file-wide rename of the xenotype also rewrote three `pawnGroupMakers` entries —
an unresolvable `kind` there is **discarded at load with nothing in the log.** Name
the xpath or parent element you are changing, then count references before and
after: a xenotype swap touches one or two nodes, not eleven.

### Blind find-and-replace also hits `<texPath>` values

The same blind find-and-replace also hits `<texPath>` values that happen to equal
the old defName — a string match cannot tell "this is the identifier" from "this is
a coincidentally-identical path." A defName rename turned `Thermal_Detonator_Thowable`
and `ECD_Grenade_Thowable` into `RSW_*` in their own `texPath`, while the PNGs on disk
kept the old names; both are `Graphic_Single`, so both would have rendered magenta.
The def-level checks all passed — `texPath` is a free-text field, not a
cross-reference, so nothing resolves it at patch time. **After any bulk rename,
resolve every `texPath` against the files actually on disk**, not just against the
renamed defs.

### SKILL.md §1 — the grep-for-ground-truth example

```bash
# where the defs live
RW="C:/Program Files (x86)/Steam/steamapps/common/RimWorld"
WS="C:/Program Files (x86)/Steam/steamapps/workshop/content/294100"

grep -rl 'defName>Armadillo<' "$RW/Data" "$WS" --include=*.xml
```

### SKILL.md §1 — the wildness/leatherLabel version-drift caveat, verbatim

  ⚠️ That "loads anyway" is not universal: `<wildness>`/`<leatherLabel>` inside
  `<race>` parse-fail as warnings but leave the `RaceProperties` malformed enough
  to NRE downstream during corpse-gen `PreResolve` — which crashes the **whole
  mod load**, not just that one def. `references/traps-xml-and-defs.md` has the
  mechanism.

## Defs that load but never act
- **A `BiomeDef` with `implemented=true`, `generatesNaturally=true` and a null `workerClass` crashes ALL worldgen** (`WorldGenStep_Terrain.BiomeFrom` throws per tile; it was the likely long-standing full-list quicktest crash). Set `generatesNaturally=false` or give a real worker; check every new BiomeDef for a worker before it enters a mod list.
- **A whole `PatchOperationAdd` of a `<modExtensions>` block CLOBBERS an earlier mod's extension (a Desert dune binding was lost).** Use `PatchOperationAddModExtension`, which appends.
- **A `WorkGiverDef` whose `WorkGiver_Scanner` yields `PotentialWorkCellsGlobal` needs `<scanCells>true</scanCells>`** (and usually `<scanThings>false</scanThings>`): the def defaults to scanning things only, so `JobGiver_Work` never asks the cells and the order sits forever while a direct `HasJobOnCell` proof reads True. Only an idle-colonist pickup row can see it.
- **Never write CLI flags or free text into an XML comment, and sanitise generator output.** `--` inside `<!-- -->` makes the whole file unparseable and RimWorld drops all its operations (a generator that wrote its own `--write-deep` flag into a comment did this; a comment reading `(--live and --defs)` did the same to a patch). Collapse `-{2,}` in generated comment text, ET-parse every generated XML in its selftest, and run `validate_patch.py` on a new patch file before calling it done (it reports the error near the first comment line, not the real column).
- **An empty `<li Class="CompProperties_Glower"/>` is not 'no glow' or 'faint glow'.** It loads silently with engine defaults: `glowRadius` 14 and colour (369,369,369,0), brighter than a standing lamp. Always state `glowRadius` and `glowColor`; `src/RimMandrake/TheRot/Tools/selftest_rot_glowers.py` scans TheRot for it.
- **A race with `LeatherAmount` > 0 and no `race.leatherDef` (or `useLeatherFrom`) butchers to NO leather, silently.** `Pawn.ButcherProducts` reads only `RaceProps.leatherDef`, nothing defaults it, and `AnimalThingBase` carries none. Grep any new race for `LeatherAmount` without `leatherDef`.
- **A `GenStep_Scatterer` subclass (including `GenStep_ScatterGroup`) with no `<count>` and no `<countPer10kCellsRange>` scatters ZERO times and logs nothing.** `countPer10kCellsRange` is per 10k cells of the map it runs on: a 66x66 pocket map (4356 cells) turns 1 per 10k into 0, so a genstep tuned for a 250 surface map can place nothing underground. `GenStep_ScatterGroup` covers `(int)(validCellsInClusterRect/10 * coveredCellsPer10Cells)` cells per cluster and reports success with a 0 min even when that is 0: a radius 1~2 rect is only 9-25 cells, so a `coveredCellsPer10Cells` max below 10/cells (0.4 at r2) places nothing. Compute cells/10 x min >= 1 before picking a density; for exactly one centred building use `<count>1</count>` + `<spawnAtCenter>`. `selftest_genstep_scatter_count` evaluates each genstep at the smallest `pocketMapSize` that lists it.
- **A GenStep that lays a long line of Impassable, undeconstructible things can cut a small pocket map in two.** A rounded diagonal is a staircase; regions are 4-connected and pathing will not cut a blocked corner, so even a 'thin' diagonal line is a wall (two 22-cell trunks plus a horseshoe sealed a wedge off in half of all 50x50 maps). Leave at least 2 consecutive line steps open, matched by cell, and flood-fill offline over many random sites before shipping.
- **Patches guarding defs we own an absorbed copy of must key on the defs** (`PatchOperationConditional` on the xpath), never `PatchOperationFindMod`/`MayRequire` on the donor: when the donor leaves the list the gate goes false and nothing logs (7 such gates on retired donors were silently dead). `absorbed_gate_lint.py` goes red on a new one. A patch revived by rewiring such a gate is UNREVIEWED content: review each op as new.
- **A `PatchOperationConditional` must gate on every def its value NAMES, not just the def it edits.** One xpath does both: `/Defs[StatDef[defName="X"]]/DamageDef[defName="Y"]`.
- **`IngredientValueGetter_Nutrition` values a non-food ingredient (resin, salt, bitumen) at 0**, so a bill mixing food with a sealing agent never gathers the agent and never starts. ColdStorage ships `IngredientValueGetter_NutritionOrCount` (food by nutrition, everything else by count); use it for any food+agent recipe.
- **A fuelled crafting station with `CompHeatPusherPowered` heats 24/7** (it heats whenever it holds fuel, and `consumeFuelOnlyWhenUsed` keeps it fuelled). To heat only while worked use `thingClass` `Building_WorkTable_HeatPush` with `building/heatPerTickWhileWorking` (vanilla FueledStove 0.10); it pushes from `UsedThisTick`.
- **A comp declared on an abstract base AND again on each child is not overridden.** `Verse.XmlInheritance` appends `<li>` items, so every child gets two (24 foods had two `CompIngredients`: two save nodes, the line twice, the base's `noIngredientsFoodKind` winning on fruit/veg). Put a comp on the base OR the children, never both; `selftest_coldstorage` `duplicate_comp_checks` resolves ParentName chains to pin it.
- **Scaling an `additionalHediffs` severity (`victimSeverityScaling`, `victimSeverityScalingByInvBodySize`) changes nothing unless the hediff READS severity** (severity-keyed stages or a severity-driven end). PsychicShock has `severityFixed` 10, one stage at minSeverity 0 and `HediffComp_Disappears` 7500, so a scaler on it is inert. Read the hediff's stages and comps before writing a severity scaler.

## Vanilla has no XML lever for this
- **`GasType` is a fixed 4-value C# enum** (BlindSmoke/ToxGas/RotStink/DeadlifeDust): no new gas cloud type is buildable from XML; pick one of the four by its actual gameplay effect rather than inventing a fifth (only decompiling and patching Core would add one).
- **`Recipe_InstallNaturalBodyPart` (Kidney/Liver/Lung/Heart) is generic to any `BodyPartRecord`**, not organ-specific: a 'grown limb' surgery needs only new ThingDefs/RecipeDefs pointed at Leg/Arm through that same recipe worker.
- **`TraderKindDef.PriceTypeFor` never applies a premium on the player-SELL side:** there is no XML lever for 'this trader pays more/less for tag X'. A pure-XML buy-premium/bounty-discount design is dead; it needs a Harmony postfix.

## Sweeping scale requests: ceiling fields break when doubled
- **"Scale everything" cannot mean every field.** Armour ratings are fractions: `ArmorRating_Sharp` 0.60 doubled is 1.20, and at 1.00 or more the armour roll deflects every sharp hit, so the creature is unkillable. `Wildness` near 1, `Flammability` 0 and `baseHungerRate` (food need already scales with `bodySize` in the engine, so doubling counts it twice) break the same way. `bodySize` does NOT scale melee damage; tool `power` is a flat per-tool number, so deliver heavier hits by patching the tool `power` operations. Scale mass and power fields, cap fractions below 1.0 and state the number, leave fields another patch owns, and list the untouched fields in the patch file.

## A modExtension `Class=` naming an unloaded type discards the WHOLE def
- **A `<li Class="SomeMod.ModExtension_Foo">` inside `<modExtensions>` does not degrade when that mod is absent.** RimWorld throws while parsing (`System.ArgumentException: Could not find type named ...`) and drops the entire def. A donor def carrying a missing comp type is discarded the same way, and on a trimmed mod list a surviving `recipeMaker`/`costList` def can then NRE vanilla `RecipeDefGenerator.SetIngredients` and trigger the corrupted-mods recovery reset (which persists to disk); bisect by removal. Fix with `MayRequire="<packageId>"` on the `<li>`, but only if you can READ that packageId from an installed About.xml; if the providing mod is not installed, comment the block out (keep the data and the restore note) rather than guess an id. Any `Class=` attribute is a promise that an assembly provides that type: confirm the mod and its real packageId before shipping one, and run `harvest_log.py --show defdiscard` after any load.

## A donor port copies the donor's XML, not our patches to it
- **A donor port (plain-XML copy of a donor def, e.g. AB_* -> RM_*) copies the donor's XML, NOT what our patches did to it.** RM_AlienGrass/RM_HardyGrass/RM_ToxiGrass silently lost the FloorEmplacement layer a RUT patch gave their AB_ donors. When porting, grep src/**/Patches for the donor defName and fold every patch into the port; re-run the census that motivated the patch (plant_draw_layers.py).

## A mod being active does not mean its defs exist
- **A mod being active does not mean its defs exist.** Alpha Memes defines its `AM_*` thoughts only through LoadFolders keyed on other mods (VFE Pirates etc.), so a `FindMod` gate passes and a bare-def Add fails the whole sequence on a lean list. Guard patch writes on the def xpath itself. Likewise a save carries planet layers: a fixture's world may need its layer mod (`broms.deeporbit`, PlanetLayerDef Orbit2) or `World.ExposeData` NREs into an error storm.

## A hediff with comps and no hediffClass never runs its comps
- **A hediff with `<comps>` and no `hediffClass` is a plain `Hediff`: its comps never run** (the engine logs a config error). Set `HediffWithComps`. `selftest_config_errors_five` walks every src HediffDef for this.
