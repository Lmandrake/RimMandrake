# Sacred Repair (`SacredRepair`): RimUtinni-tier Wrecked Machines specialization

**Status:** admitted to the Maturation Pipeline at Design Version 0.1.0 (2026-12-15, item `RIMMANDRAKE_DESIGN_UTINNI_HOLY_REPAIR_AFTER_GENERIC`), after generic `WreckedMachines` 0.1.0 locked (2026-11-27, commit `063eb68488`) and passed (2026-12-13). **Everything below "What already exists" is a design proposal for the formal Designer pass (Stages 0–5); nothing here locks bars or moves any bar of generic `WreckedMachines` 0.1.0.**

**Who reads this next:** a formal Designer run on `design/concepts/SacredRepair/` reads this page alongside the older fiction inputs (`old-designs:design/Jawa/worldbuilding/ship_deck_plan.md`, `old-designs:design/Jawa/wrecked_machines_resurrection.md`, `src/RimMandrake/WreckedMachines/V2.md`, `old-designs:design/Jawa/devotional_sacrifice_catalog.md`, `design/Jawa/first_contact_chains.md`, `old-designs:design/Jawa/salvation_engine_build_spec.md`) and verifies every source claim against disk.

---

## 1. Identity and naming (RimUtinni tier)

| Surface | Value | Rule / check |
|---|---|---|
| Concept folder | `design/concepts/SacredRepair/` | Maturation Pipeline (`maturation.py`, `designer_stage.py`) |
| Shipping folder | `src/RimUtinni/SacredRepair/` | `src/RimMandrake/Utils/naming_lint.py`, `design/NAMING_SCHEME_PLAN.md` §2 |
| `packageId` | `mandrake.rut.sacredrepair` | Matches `^mandrake\.(rm\|rsw\|rut)\.[a-z0-9]+$` in `naming_lint.py` (reconciles the ticket prose's `mandrake.utinni.*`, which `naming_lint.py` rejects) |
| Display name | `RimUtinni: Sacred Repair` | Matches `RimUtinni: Aftermath Rites`, `RimUtinni: Structure Injections`, and `design/NAMING_SCHEME_PLAN.md` §7 item 4 (`RimMandrake: Utinni — Sacred Repair` on storefront) |
| `defName` prefix | `RUT_` (sub-stem `RUT_SR_`) | `TIER_PREFIX["RimUtinni"] == "RUT_"` in `naming_lint.py` |
| C# namespace | `RimMandrake.Utinni.SacredRepair` | Nested under `RimMandrake.Utinni.` per `design/NAMING_SCHEME_PLAN.md` §2 and `naming_lint.py` |
| Dependencies (`About.xml`) | Hard: `Ludeon.RimWorld`, `brrainz.harmony`, `mandrake.rm.wreckedmachines`, `mandrake.rut.rites`. Load after all four plus `mandrake.rm.coldstorage` and `mandrake.rsw.cuisine`. | Cross-mod contract: generic `WreckedMachines` never names `SacredRepair`, any god, or the ship. |

Note on `rimflow namecheck`: `rimflow namecheck` validates ledger ticket IDs (`UPPER_SNAKE` `RIMMANDRAKE_<VERB>_<INTENTION>_<TWIST>`), not mod folder names or `packageId`s; future build items for this mod (for example `RIMMANDRAKE_BUILD_SACRED_REPAIR_HOLY_WRECK_REPAIR`) pass `rimflow namecheck`, while the mod identity above satisfies `naming_lint.py` and `design/NAMING_SCHEME_PLAN.md`.

---

## 2. Verbatim user words and rulings (inputs, never paraphrased as quotes)

- **2026-11-19 ~8:35 AM PST (`OWNER:1795106694655684530`, on `RIMMANDRAKE_ADMIT_WRECKED_MACHINES_FABLE_GENERIC_FIRST`):**
  > "Ok, Wrecked Machines it is. It has a generic possible implementation and then the Utinni-specific weaving it into the god-ship concept. First decision would be whether we even bother with the generic version. I suspect it's a good, strong concept save for the much larger lift in terms of art generation, but we're pretty good at that. Then the Utinni specialization would bring in the holy aspects of repairing the work. Could even be extended to ship components and things. Needs a LOT of work using our modern Design passes of course, we didn't have anything like that before."
- **2026-09-15 (`OWNER:1795749349214480499`):**
  > "the wrecked machines mod should be independent of the god favor... it should be its own stand-alone mod (RimMandrake level) and the Salvation Engine should require it."
- **2026-09-15 (`OWNER:1795749476635482102`):**
  > "introduce the concept that refurbishment requires Ancient Components, a truly scarce and valuable resource as well as the tech to do so (from the ship). At first manual refurbishing is all that's possible, but eventually the ship's auto-repair systems will turn back on that slowly repair ship structure and refurbish ever-larger machines onboard automatically."
- **2026-09-20 (`OWNER:1795749492693617246`):**
  > "There are no 'hull sockets,' they are just buildings that get installed on the gravship like any other."
- **2026-11-26 9:01 PM PST (`OWNER:1795755673273656447`):**
  > "Giving the \"smelter first\" is an Utinni-tier decision independent of this mod about machine availability."
- **2026-11-26 10:39 PM PST (`OWNER:1795761550785045693`, on Ancient Components):**
  > "Only found in ruins or via plot"
- **2026-08-06 (`old-designs:design/Jawa/worldbuilding/ship_deck_plan.md` §1 DECIDE A — SACRED SCRAP ruling, historical pre-Maturation doc):** destroyed/derelict factory machines on the ship are sacred scrap that cannot be cleared, deconstructed, or reprocessed for a material windfall until repaired; they must be restored in place.
- **2026-08-31 (`old-designs:design/Jawa/wrecked_machines_resurrection.md` — historical pre-Maturation doc):**
  > "Learning the tech from the ship not to just build but to repair existing broken machinery to its glory is MUCH easier than building from scratch, and about all the Jawa can do."
  Same doc §4: *"Sacred scrap returns as a CLAN rule, not an engine rule... wrecks are deconstruct-forbidden by policy for colonists (ideology precept / restriction), not by def — the engine stays simple, the reverence stays real, outsiders looting YOUR wrecks stays possible (they don't share the faith)."*
- **Conductor delegated calls (`CONDUCTOR:1795106957887418537`, `CONDUCTOR:1795106994878118341`, Evidence-for-Ask — not the user's words):** the Utinni specialization is a separate RimUtinni-tier mod designed after generic `WreckedMachines` 0.1.0 locks; it moves none of `WreckedMachines` 0.1.0's bars.

---

## 3. What already exists (measured from source on 2026-12-15)

1. **Generic `WreckedMachines` 0.1.0 (`src/RimMandrake/WreckedMachines/`, passed 2026-12-13):**
   - **No `replaceTags` and no build-over blueprint on its 20 lines** (`src/RimMandrake/WreckedMachines/DESIGN.md`, `Source/RM_MachineRepair.cs`, `Defs/ThingDefs_Buildings/Buildings_WreckedMachines_*.xml`). Every level def (`Wrecked`, `Kludged`, `Refurbished`) carries `<li Class="RimMandrake.WreckedMachines.WreckedMachineGrade"><grade>…</grade><line>…</line></li>` and `<deconstructible>true</deconstructible>`. `Wrecked` defs set `<leaveResourcesWhenKilled>false</leaveResourcesWhenKilled>`.
   - **In-place repair via `CompWreckedMachine` (`Source/RM_MachineRepair.cs`):** the player clicks the "Repair to Kludged/Refurbished" gizmo; colonists haul materials and work on the standing machine. On completion, `CompWreckedMachine.Swap(from, to)` destroys the old thing with `DestroyMode.Vanish`, spawns the next level def at the same cells/facing/faction/health share **preserving `thingIDNumber`**, and fires `Find.SignalManager.SendSignal(new Signal("RM_WM_LevelChanged", new NamedArgument(t, "SUBJECT"), new NamedArgument(fromName, "FROM"), new NamedArgument(toName, "TO")))`. Generic `WreckedMachines` registers no listener for `RM_WM_LevelChanged`.
   - **Study via `CompMachineStudy` (`Source/RM_MachineStudy.cs`):** subclasses base-game `CompAnalyzableUnlockResearch`, toggling standing research work (`OnAnalyzed(Pawn)`).
   - **Lift data hook (`Source/RM_Lift.cs`, `WreckedMachineGrade`):** `liftByAnyone`, `liftRaces`, `liftXenotypes`, `liftPawnKinds`. Shipped open (`liftByAnyone = true`); an upper layer can narrow who may carry a wreck by XML patch with no new C# in `WreckedMachines`.
   - **Placement weights (`RM_MachineLineDef.placementWeight`):** data-driven weights in `Defs/MachineLines/*.xml` allow an upper layer to bias availability without modifying `WreckedMachines` C#.
   - **Legacy build-over place worker (`Source/WreckedMachinesLadder.cs:77`):** `PlaceWorker_BuildOverLowerGrade` remains in the assembly solely for neighbour ladders (`ColdStorage` lockers and `Cuisine` stasis caskets/vaults) that still use vanilla `replaceTags` build-over.
   - **Setting cleanliness bar (`no_setting_named`):** generic `WreckedMachines` carries zero ship, god, or faction names and must remain completely franchise-free.

2. **Salvation Rites / Ninefold engine (`src/RimUtinni/Rites/`, `mandrake.rut.rites`):**
   - `GameComponent_Ninefold` (`Source/GameComponent_Ninefold.cs`): tracks `satiation` (`-100..+100`) and hidden `mood` for all nine gods (`God.Rekko`, `God.Ohm`, `God.Zizzik`, `God.Ozzik`, etc.), `ApplyDelta(God, float, string)`, `TryFirstContact(God)`, `GetBand(God)`, `GetFront()`, and `DeltaWatcher` proof seam.
   - `Patch_BuildingDeconstructed` (`Source/Patch_BuildingDeconstructed.cs`): Harmony postfix on `JobDriver_Deconstruct.FinishedRemoving`. For any player-faction pawn finishing deconstruction on a non-frame `Building`, applies `Rekko -EventMagnitude.Large`, `Zizzik +EventMagnitude.Small`, and `TryFirstContact(God.Rekko)`.
   - `Patch_BuildingRepaired` (`Source/Patch_BuildingRepaired.cs`): Harmony postfix on `ListerBuildingsRepairable.Notify_BuildingRepaired` (when `b.HitPoints == b.MaxHitPoints`). Applies `Rekko +EventMagnitude.Large` and (if `CompPowerTrader != null`) `Ohm +EventMagnitude.Small`. **Crucial gap:** `CompWreckedMachine.Swap` replaces the def at full/scaled HP via `GenSpawn.Spawn` and never invokes `ListerBuildingsRepairable.Notify_BuildingRepaired`, so repairing an ancient machine from `Wrecked -> Kludged` or `Kludged -> Refurbished` currently produces **zero** Ninefold satiation!
   - `MapComponent_NinefoldOfferings` (`Source/Offerings.cs`) and `NineFaults.cs`: track fresh finds and the Nine Faults burnout rite (`Rekko` loses what `Zizzik` gains). `OfferingUtility.IsMachine` checks `CompPowerTrader`/`CompPowerBattery`/`CompBreakdownable`, so `Wrecked` defs (which intentionally have no power comp per `R_wreck_inert`) are not classified as fresh-find machines until repaired.

3. **Other neighbours:**
   - `src/RimUtinni/Doctrine` (`mandrake.rut.doctrine`): campaign doctrine patches (no droid manufacture, found-not-forged oil/gas, megafauna yield). Owns general campaign bans, not WreckedMachines holy repair.
   - `src/RimUtinni/ResearchRetag` (`mandrake.rut.researchretag`): patches `RM_WM_AutomatedSmelterRestoration` into `RUT_Tree_Workshop` and techprint gating (`Patches/RUT_ResearchTabAssign.xml:1939`, `Patches/RUT_TechprintGating.xml:7190`). Research tab placement stays owned by `ResearchRetag`, not duplicated here.
   - `src/RimUtinni/SacredRepair`: **does not exist yet** (`impl: absent`). No code, defs, or art exist today.

---

## 4. Core design: how Sacred Scrap and the repair paths coexist

This section directly resolves the recorded trap from `src/RimMandrake/WreckedMachines/V2.md` §7 and §9 (`deconstructible=false` breaking vanilla `replaceTags` repair).

### 4.1 What changed in generic `WreckedMachines` 0.1.0, and what trap still remains

- **In `WreckedMachines` 0.1.0 itself**, the 20 ancient machine lines **no longer use `replaceTags` or build-over blueprints/frames**. Repair runs through `CompWreckedMachine` (gizmo -> haul/work jobs -> `Swap` calling `parent.Destroy(DestroyMode.Vanish)` + `GenSpawn.Spawn`). Therefore, generic `WreckedMachines`' own repair path does not read `deconstructible` or `replaceTags` at all.
- **However, setting `<deconstructible>false</deconstructible>` on defs is STILL broken and forbidden here for three reasons:**
  1. **Vanilla `replaceTags` and neighbour build-over ladders (`ColdStorage`, `Cuisine`, Replace Stuff):** `PlaceWorker_BuildOverLowerGrade` and vanilla `replaceTags` replacement require the underlying def to remain `deconstructible=true` so `GenConstruct.CanPlaceBlueprintOver` and blueprint replacement can clear the lower grade when the higher grade finishes. Flipping `deconstructible=false` globally on `WreckedMachineGrade` defs would break those neighbour ladders and any vanilla build-over compatibility.
  2. **The Mourning escape valve (`devotional_sacrifice_catalog.md` §⑤):** the Jawa faith allows unavoidable scrapping of a ruin when the clan holds the **Mourning** rite first (permitted grief instead of sacrilege). If the def itself is `deconstructible=false`, the engine blocks deconstruction even after the rite is completed.
  3. **Sacred Scrap is a clan faith/policy rule, not a physical property of metal (`wrecked_machines_resurrection.md` §4):** raiders, non-believers, or a player who toggles Sacred Scrap off in Mod Settings can still break down a wreck; the metal is not magically indestructible.

### 4.2 The coexistence architecture (Sacred Scrap without touching `deconstructible`)

1. **Def invariant:** `SacredRepair` **never patches `<deconstructible>` to `false`** on any `RM_WM_*` def or any neighbour `WreckedMachineGrade` def. Every ancient machine def keeps `<deconstructible>true</deconstructible>` as shipped by `WreckedMachines`.
2. **Player deconstruction guard (policy layer, not def layer):**
   - `SacredRepair` hooks `Designator_Deconstruct.CanDesignateThing(Thing t)` (Harmony postfix) and `WorkGiver_ConstructDeconstruct.HasJobOnThing(Pawn pawn, Thing t, bool forced)` (Harmony postfix).
   - A building is **sacred scrap** when ALL of the following physical/faith conditions hold:
     - `sacredScrapEnabled` is on in Mod Settings;
     - `t.GetInnerIfMinified()` carries `WreckedMachineGrade` with `grade` in `{Wrecked, Kludged}` (a `Refurbished` or `Original` machine is no longer a wreck, though `Patch_BuildingDeconstructed` in `Rites` still mourns scrapping any repairable building);
     - The machine's `thingIDNumber` is **not** marked as Mourning-cleared in `GameComponent_SacredRepair`;
     - The acting faction is the player colony (and, if an ideology/precept gate is active, the colony follows the Salvation faith; default on when `mandrake.rut.rites` is active and `sacredScrapEnabled` is on).
   - **Hard-block mode (shipped default: `sacredScrapHardBlockDeconstruct = true`):** `Designator_Deconstruct.CanDesignateThing` returns `AcceptanceReport("Sacred scrap: repair this machine or hold the Mourning rite before breaking it down.")`, and `WorkGiver_ConstructDeconstruct.HasJobOnThing` refuses any already-queued deconstruct designation (e.g., from an older save) with `JobFailReason.Is("Sacred scrap")`.
   - **Soft/sacrilege mode (`sacredScrapHardBlockDeconstruct = false`):** deconstruction is allowed, but completing `JobDriver_Deconstruct.FinishedRemoving` on an unmourned `WreckedMachineGrade` triggers an amplified sacrilege penalty (additional `↓Rekko`, `▲Zizzik`, and a colonist sacrilege mood thought) on top of `Rites`' base hook, and strips salvage leavings so scrapping never yields a material windfall.
3. **Why EVERY repair path stays 100% unobstructed:**
   - **Generic `WreckedMachines` in-place repair (`CompWreckedMachine`):** uses its own gizmo, `WorkGiver` (Construction), haul/work jobs, and `Swap` (`DestroyMode.Vanish`). It never calls `Designator_Deconstruct`, `WorkGiver_ConstructDeconstruct`, or `JobDriver_Deconstruct`. It works identically with Sacred Scrap on or off.
   - **Vanilla `replaceTags` / `PlaceWorker_BuildOverLowerGrade` build-over (`ColdStorage`, `Cuisine`, Replace Stuff):** checks `ThingDef.building.deconstructible` inside `GenConstruct` / `Frame.CompleteConstruction`, never `Designator_Deconstruct.CanDesignateThing` or `WorkGiver_ConstructDeconstruct`. Because `<deconstructible>true</deconstructible>` is preserved, placing and completing a higher-grade blueprint over a lower-grade wreck works without interference.
   - **Uninstalling and moving a wreck (`WorkGiver_Uninstall` / `RM_Lift`):** untouched by the deconstruct guard. Moving a sacred wreck onto the ship or onto a factory floor is reverence, not destruction.
4. **The Mourning escape valve (`devotional_sacrifice_catalog.md` §⑤):**
   - A player who truly must clear a wreck (for example, a duplicate wreck blocking a hull rebuild) orders the **Mourning** rite targeting that standing `Wrecked`/`Kludged` machine (a short solemn gathering at the wreck, using Ideology's ritual framework or a focused colonist rite job).
   - Completing the Mourning rite records `machine.thingIDNumber` in `GameComponent_SacredRepair.mournedIds` (Scribe'd `HashSet<int>`).
   - Once mourned:
     - `Designator_Deconstruct` and `WorkGiver_ConstructDeconstruct` allow deconstruction on that specific machine;
     - `Patch_BuildingDeconstructed`'s normal `↓Rekko` penalty is suppressed/offset for that machine (permitted grief instead of murder — net `Rekko` delta = 0, no sacrilege thought);
     - Salvage leavings remain suppressed (`leaveResourcesWhenKilled=false` and deconstruct yield stripped for `Wrecked` machines) so Mourning is an escape valve for space, never a steel-harvest loophole.
5. **Double-counting guard with `mandrake.rut.rites`:**
   - `Rites`' `Patch_BuildingDeconstructed` runs on every completed `JobDriver_Deconstruct.FinishedRemoving`. `SacredRepair` coordinates explicitly with it: on a Mourning-cleared machine, `SacredRepair` offsets/suppresses the `↓Rekko` hit; on an unmourned `WreckedMachineGrade` (in soft mode), `SacredRepair` adds only the incremental sacrilege delta and thought rather than replacing `Rites`' hook.

---

## 5. The holy aspect of repair on the Jawa god-ship

### 5.1 Sacrament of restoration (`RM_WM_LevelChanged` -> Ninefold)

`SacredRepair` subscribes to `Find.SignalManager` (via a lightweight `ISignalReceiver` on `GameComponent_SacredRepair`) for `CompWreckedMachine.LevelChangedSignal` (`"RM_WM_LevelChanged"`), reading `SUBJECT`, `FROM`, and `TO`:

| Transition (`FROM` -> `TO`) | Ninefold deltas (`GameComponent_Ninefold.ApplyDelta`) | Colonist & diegetic response |
|---|---|---|
| `Wrecked` -> `Kludged` | `Rekko +Medium` (waking dead metal; triggers `TryFirstContact(God.Rekko)` if veiled), `Ohm +Small` (machine voice returns) | Colony-wide brief thought `RUT_SR_WokeMachine` ("Woke a dead machine"); Narrator message line in Rekko's register (no numbers, obeying diegesis ruling F8). |
| `Kludged` -> `Refurbished` | `Rekko +Large` (highest restoration sacrament), `Ohm +Medium` (full vessel organ restored); optional `Ozzik +Small` open fork (§10.4) | Stronger thought `RUT_SR_RestoredMachine` ("Restored an ancient machine"); Narrator message/letter in Rekko's register + warm rust-red flash/sound sign on the restored machine. |

Because `CompWreckedMachine.Swap` preserves `thingIDNumber`, any per-machine holy state (such as clearing a stale Mourning mark if the player repairs a mourned machine instead of scrapping it — treating that as mercy!) tracks the machine cleanly across the swap.

### 5.2 Studying a wreck as listening to the ship

`WreckedMachines` 0.1.0 already owns the study comp (`CompMachineStudy : CompAnalyzableUnlockResearch`) and the two restoration projects per line. `SacredRepair` **does not build a second study job or duplicate `ResearchProjectDef`s** (`GUIDING_PRINCIPLES.md` entry 5). Instead, a Harmony postfix on `CompMachineStudy.OnAnalyzed(Pawn pawn)` (when `holyStudyDeltaEnabled` is on and `parent` has `WreckedMachineGrade`):
- Grants a small `Rekko +Small` (or fractional study-step) delta and a brief scholar thought (`RUT_SR_StudiedRelic`, "Listened to an ancient machine") to the researching pawn;
- Leaves all research unlocking, cooldowns, and project trees owned by `WreckedMachines` and `ResearchRetag`.

### 5.3 God-ship weaving: availability and campaign levers

- **"Smelter first" (`OWNER:1795755673273656447`):** generic `WreckedMachines` leaves machine availability in data (`RM_MachineLineDef.placementWeight`). `SacredRepair` (or ship-deck map authoring) sets Utinni campaign placement bias without touching generic `WreckedMachines` code or bars.
- **No hull sockets (`OWNER:1795749492693617246`):** ancient machines install on the gravship like any other building (requiring factory floor per `WreckedMachines` 0.1.0), never custom hull sockets.
- **No worldgen:** respects the standing ruling against programmatic worldgen.

---

## 6. First version (0.1.0) vs Later

Following `src/RimMandrake/rimflow/roles/designer.md` §What a first version may contain ("its first version contains the one promise in its root sentence, what that promise strictly needs, and nothing else"):

### Proposed 0.1.0 scope (one promise: sacred scrap & holy repair on `WreckedMachines`)

1. **Sacred Scrap deconstruction guard** on `Wrecked`/`Kludged` `WreckedMachineGrade` buildings (keeping `<deconstructible>true</deconstructible>`, zero interference with `CompWreckedMachine` in-place repair and vanilla `replaceTags`/`PlaceWorker_BuildOverLowerGrade` build-over, zero salvage windfall).
2. **Mourning rite escape valve** clearing one specific wreck for permitted deconstruction with zero `Rekko` penalty (and zero salvage windfall).
3. **Sacrament of restoration listener** on `RM_WM_LevelChanged` feeding `GameComponent_Ninefold` (`Rekko`, `Ohm`, `Ozzik`), colonist thoughts, and diegetic Narrator sign.
4. **Reverent study hook** on `CompMachineStudy.OnAnalyzed` (small `Rekko` delta + researcher thought, reusing `WreckedMachines`' study comp with zero duplicate UI/jobs).
5. **Superb Mod Settings** with plain on/off switches per feature, defaults matching shipped behaviour, and clean degradation to generic `WreckedMachines` when all switched off.

### Explicitly Later (next versions, out of 0.1.0)

- **Extending wreck repair to gravship components** (`RIMMANDRAKE_EXTEND_WRECK_REPAIR_TO_SHIP_PARTS_NEXT_VERSION`, `OWNER:1795106694655684530`).
- **Ship auto-repair systems refurbishing machines automatically** (`OWNER:1795749476635482102` — late-campaign progression after manual repair and Memory Core reveals).
- **Heavy hauler droid `RM_Lift` restriction** (`OWNER:1795760440829904733`, `wrecked_machines_resurrection.md` — patching `WreckedMachineGrade.liftByAnyone=false` + `liftPawnKinds` once Droidworks heavy-hauler chassis ships).
- **Plot/quest sources for Ancient Components** (`OWNER:1795761550785045693` — belongs to campaign quests / Memory Core).
- **The Woken Sleeper / Second Skin devotion matrix extras** beyond core restoration (`devotional_sacrifice_catalog.md` §⑤ — quality bump and apparel tatters belong to Ninefold's boon/devotion tier, not 0.1.0).
- **ResearchRetag cleanup** for `RM_WM_*` project names across all 20 lines (belongs to `ResearchRetag`).

---

## 7. Guiding Principles compliance (`GUIDING_PRINCIPLES.md` entries 1–5)

1. **Works by physical/faith conditions, not biome (Entry 1):** Sacred Scrap and holy repair trigger on any map wherever a `WreckedMachineGrade` building exists and the player colony's Sacred Scrap / Ninefold conditions hold. Zero biome checks, zero biome lists, no "Enable outside this biome" switch.
2. **No meaningless visible effects (Entry 2):** No decorative rings, glows, or fake overlays on wrecks. Every visual/UI signal (disabled deconstruct tooltip, Mourning rite status in inspect text, Narrator message/sign on completed restoration) corresponds to an active mechanical rule.
3. **In-world brakes (Entry 3):** Nothing spreads, grows, or accumulates passively. Every Ninefold delta fires once per completed real-world event (study session, repair swap, or sacrilegious deconstruct). Mourning clearance requires real colonist ritual time on the specific wreck.
4. **Effects that imply harm are true (Entry 4):** Any sacrilege warning or rust-red Rekko sign corresponds directly to real `GameComponent_Ninefold` satiation movement and colonist thoughts.
5. **Combined load justification (Entry 5):** **Zero per-tick map loop.** 100% event-driven: one `ISignalReceiver` registration on `Find.SignalManager`, four narrow Harmony postfixes (`Designator_Deconstruct.CanDesignateThing`, `WorkGiver_ConstructDeconstruct.HasJobOnThing`, `JobDriver_Deconstruct.FinishedRemoving`, `CompMachineStudy.OnAnalyzed`), and a tiny `HashSet<int>` of mourned `thingIDNumber`s in `GameComponent_SacredRepair`. Idle tick cost: 0.00 ms.

---

## 8. Offline simulation: yes, and why

**Answer: YES.**

- **Why:** Sacred Scrap coexistence and Ninefold delta routing form a multi-branch policy state machine with subtle interaction hazards (hard-block vs soft-block, Mourning clearance vs unmourned sacrilege, `Wrecked` vs `Kludged` vs `Refurbished` vs non-wreck buildings, `CompWreckedMachine` in-place repair vs `replaceTags` build-over, double-counting with `Rites`' `Patch_BuildingDeconstructed`, Mod Settings combinations, and `thingIDNumber` survival across `Swap`). Testing all combinations live in RimWorld is slow, while testing them in a Verse-free C# kernel takes milliseconds and catches regressions immediately.
- **Form:** A Verse-free kernel (`Source/Kernel/RM_SacredRepairKernel.cs`) compiled and exercised offline by a Python/dotnet fuzz and state-walk suite (`selftest_sacredrepair_kernel.py`), covering:
  - **States & inputs varied:** `grade` (`Wrecked`, `Kludged`, `Refurbished`, `Original`, `None`), `mourned` (`true`/`false`), `actorFaction` (`Player`, `Outsider`), `settings` (`sacredScrapEnabled`, `hardBlock`, `holyRepairNinefoldEnabled`, `holyStudyDeltaEnabled`, `mourningRiteEnabled`), and `action` (`DesignateDeconstruct`, `WorkDeconstruct`, `CompleteDeconstruct`, `InPlaceRepairSwap`, `ReplaceTagsBuildOver`, `Uninstall`, `StudySession`, `CompleteMourning`).
  - **What it proves offline:** (1) `InPlaceRepairSwap`, `ReplaceTagsBuildOver`, and `Uninstall` are NEVER blocked in any valid settings state; (2) `DesignateDeconstruct`/`WorkDeconstruct` is blocked iff sacred scrap applies and unmourned and hard-block is on; (3) Mourning clears deconstruction with net-zero `Rekko` delta and zero salvage windfall; (4) `Wrecked->Kludged` and `Kludged->Refurbished` emit monotonic positive `Rekko`/`Ohm` deltas; (5) all-off settings produce zero blocks and zero deltas.
  - **What it leaves out (verified live):** actual Harmony patch binding against RimWorld 1.6 `Designator_Deconstruct` / `WorkGiver_ConstructDeconstruct`, real `Find.SignalManager` delivery of `RM_WM_LevelChanged` from `CompWreckedMachine.Swap` into `GameComponent_Ninefold.DeltaWatcher`, real `PlaceWorker_BuildOverLowerGrade` placement on a neighbour ladder with `SacredRepair` loaded, and real Ideology ritual / Mourning job completion.

---

## 9. Mod Settings (standing ruling)

All plain on/off switches (default **ON**, matching shipped behaviour; all-off degrades cleanly to generic `WreckedMachines` with zero blocks and zero Ninefold deltas):

- `sacredScrapEnabled` (default `true`): master toggle for Sacred Scrap rules on `Wrecked`/`Kludged` ancient machines.
- `sacredScrapHardBlockDeconstruct` (default `true`): refuse player deconstruction of unmourned sacred scrap; when off, allows deconstruction as sacrilege (amplified `↓Rekko`, `▲Zizzik`, colonist thought, zero salvage yield).
- `mourningRiteEnabled` (default `true`): allow holding the Mourning rite on a wreck to clear it for permitted deconstruction.
- `holyRepairNinefoldEnabled` (default `true`): wire `RM_WM_LevelChanged` into `GameComponent_Ninefold` (`Rekko`, `Ohm`, `Ozzik`), colonist thoughts, and Narrator signs.
- `holyStudyDeltaEnabled` (default `true`): wire `CompMachineStudy.OnAnalyzed` study sessions into small `Rekko` satiation and scholar thought.

---

## 10. Open forks for the Designer pass (Stages 1–2)

The Designer pass should verify and settle these candidate forks (raising an ask to the user ONLY where concrete `evidence_against` the obvious answer exists):

1. **Sacred Scrap enforcement when an Ideology precept is present vs always-on for the player clan:** obvious default is always-on when `sacredScrapEnabled` is on (matching `Doctrine`'s `NoDroidManufacture` and `FoundNotForged`, which apply to the campaign colony directly without requiring a separate `.rid` regeneration). *Potential evidence against:* `wrecked_machines_resurrection.md` §4 mentions "ideology precept / restriction", and a non-Salvation test colony might want the precept gate.
2. **Mourning rite carrier:** Ideology ritual (requires adding a precept/ritual pattern to `The Salvation.rid` or dynamically granting it) vs a dedicated gizmo/job on `Wrecked`/`Kludged` machines (works immediately on any save without touching `.rid` world-freeze artifacts). Obvious default for 0.1.0: a self-contained gizmo + short solemn pawn job/gathering on the wreck, avoiding `.rid` migration risk while still honouring the Mourning fiction.
3. **Hard-block vs soft-sacrilege default:** `ship_deck_plan.md` §1 DECIDE A ("cannot be touched, cleared, deconstructed, or reprocessed until they are repaired") argues for `hardBlock = true` by default; `first_contact_chains.md` ① (Rekko's first contact triggers when a player scraps a repairable building) still fires on ordinary vanilla salvage buildings via `Rites`' `Patch_BuildingDeconstructed`, so hard-blocking `RM_WM_*` wrecks does NOT block Rekko's first-contact chain!
4. **Whether `Ozzik +Small` fires on `Kludged -> Refurbished`:** `research_tree_taxonomy.md` calls restoration rows Rekko-neutral and beyond-spec rows Ozzik-weighted, whereas `devotional_sacrifice_catalog.md` treats great finished works as pride-adjacent. Obvious default: `Rekko +Large` and `Ohm +Medium` only on restoration (keeping restoration purely Rekko + Ohm unless the Designer/user explicitly wants Ozzik pride on Refurbished).
