// JawaBenchZoneTools.cs - Group H: zones/bills/jobs/anomaly/royalty/stuff, the
// six MEDIUM rows from BRIDGE_TOOLS_MEDIUM_REMAINING.md Group H that were NOT
// already covered by an existing tool.
//
// THREE ROWS SKIPPED - already built, verified against source before writing
// a line here:
//   - "create-stockpile / growing zone"  -> jawa/map_zones action=createZone
//        (Zone_Stockpile/Zone_Growing + ZoneManager.RegisterZone, already does
//        the bulk-AddCell-then-CheckContiguous dance this row asks for).
//   - "add/remove zone cells"            -> jawa/map_zones action=paintZone
//        (Zone.AddCell/RemoveCell per cell, refusals reported, CheckContiguous
//        run after - exactly this row's api and its own listed pitfall).
//   - "force-job"                        -> jawa/ordered_job
//        (JobMaker.MakeJob + Pawn_JobTracker.TryTakeOrderedJob for ANY JobDef;
//        the roster's "order_pawn is Goto-only" caveat predates ordered_job).
//
// THE SIX BUILT HERE:
//   jawa/storage_settings   - StorageSettings.Priority + ThingFilter.SetAllow/
//                             SetDisallowAll on a zone OR a storage building.
//   jawa/bill_add           - RecipeDef.MakeNewBill() + BillStack.AddBill,
//                             the "does not ADD a bill" gap jawa/configure_bill
//                             names explicitly in its own Description.
//   jawa/prioritized_work   - Pawn_JobTracker.TryTakeOrderedJobPrioritizedWork,
//                             DIFFERENT from ordered_job's TryTakeOrderedJob -
//                             it also stamps mindState.priorityWork so the
//                             pawn keeps coming back to that cell.
//   jawa/anomaly_knowledge  - ResearchManager.ApplyKnowledge, Anomaly-gated.
//   jawa/royal_title        - Pawn_RoyaltyTracker.SetTitle/SetFavor/GainFavor,
//                             Royalty-gated.
//   jawa/set_stuff          - Thing.SetStuffDirect + the MaxHitPoints cache
//                             clear + hit-point-ratio fix the game's own
//                             CompAbilityEffect_Transmute performs alongside
//                             it (read from source, not guessed).
//
// ⚠ jawa/storage_settings' "Notify_SettingsChanged() is a required post-step"
// warning in the roster is WRONG for the direct API used here, and this file
// says so rather than silently repeating it: ThingFilter's settingsChanged
// callback (Verse/ThingFilter.cs) already calls owner.Notify_SettingsChanged()
// from inside SetAllow/SetDisallowAll, and StorageSettings.Priority's setter
// does its own haul-recalc inline. Calling it a second time would be
// redundant, not wrong, but this file does not - the automatic call is real
// and was confirmed by reading ThingFilter.cs and StorageSettings.cs, not
// assumed from the roster's phrasing.
//
// THREAD AFFINITY: same rule as every sibling file. Everything that touches
// game state is inside ctx.MainThread.InvokeAsync and nothing else is.

using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using RimBridgeServer.Sdk;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI;

namespace JawaBench.BridgeTools
{
    public sealed partial class JawaBenchTerrainTools
    {
        // ---- local helper (this file only) ----------------------------------
        // A zone-or-building resolver for StorageSettings, distinct from
        // JawaBenchJobTools.ResolveSlotGroup (which returns an ISlotGroup for
        // Bill_Production.SetStoreMode). Both a Zone_Stockpile and a
        // Building_Storage implement IStoreSettingsParent directly.
        private static IStoreSettingsParent ResolveStoreSettingsParent(Map map, string spec, out string err)
        {
            err = null;
            var s = (spec ?? "").Trim();
            if (s.Length == 0)
            {
                err = "Give 'target': a storage building's ThingID, or a stockpile zone's label.";
                return null;
            }
            var thing = map.listerThings.AllThings.FirstOrDefault(
                t => string.Equals(t.ThingID, s, StringComparison.OrdinalIgnoreCase));
            if (thing is IStoreSettingsParent sspThing) return sspThing;

            var zone = map.zoneManager.AllZones.FirstOrDefault(
                z => string.Equals(z.label, s, StringComparison.OrdinalIgnoreCase));
            if (zone is IStoreSettingsParent sspZone) return sspZone;

            if (thing != null)
            {
                err = $"'{s}' is a {thing.GetType().Name}, which is not a storage-settings owner (IStoreSettingsParent).";
                return null;
            }
            err = $"No storage building or stockpile zone matching '{s}' (checked spawned ThingIDs and zone labels).";
            return null;
        }

        // ================================================================
        //  jawa/storage_settings
        // ================================================================
        [Tool(
            "jawa/storage_settings",
            Description =
                "Read or write the STORAGE SETTINGS of a stockpile zone or a storage building " +
                "(shelf, storage basket, ...): StoragePriority, and the ThingFilter that decides " +
                "what may be stored - via StorageSettings.Priority and ThingFilter.SetAllow / " +
                "SetDisallowAll. 'target' takes EITHER a stockpile zone label OR a spawned " +
                "building's ThingID (jawa/map_zones action=listZones / jawa/list_things names both). " +
                "Only the fields you pass are changed; give none to just READ the current settings. " +
                "🔑 The haul-list recalc this needs (Notify_SettingsChanged) is CONFIRMED AUTOMATIC by " +
                "reading Verse/ThingFilter.cs: SetAllow and SetDisallowAll already invoke it through " +
                "the filter's settingsChangedCallback, and the Priority setter does its own haul-recalc " +
                "inline - this tool does not call it a second time. " +
                "⚠ If 'target' is a Building_Storage in a StorageGroup, these settings are SHARED - " +
                "every building in the group changes together, which is reported as sharedGroup/" +
                "groupMemberCount so a one-building change is not mistaken for a whole-group one. " +
                "⚠ An unknown ThingDef in 'allow'/'disallow' is REFUSED by name with suggestions, " +
                "never silently skipped.",
            ResultDescription =
                "success, target, kind (Zone_Stockpile|Building_Storage), sharedGroup, " +
                "groupMemberCount, priorityBefore/priorityAfter, allowedCountBefore/After, " +
                "allowedSample[] (capped), changed[] naming what was applied, and refused[] " +
                "naming any ThingDef in allow/disallow that did not resolve.")]
        public static async Task<object> StorageSettingsTool(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "Stockpile zone label, or a storage building's ThingID.")]
            string target = null,
            [ToolParameter(Description = "New StoragePriority: Unstored|Low|Normal|Preferred|Important|Critical. Omit to leave unchanged.")]
            string priority = null,
            [ToolParameter(Description = "Comma-separated ThingDef defNames to ALLOW.")]
            string allow = null,
            [ToolParameter(Description = "Comma-separated ThingDef defNames to DISALLOW.")]
            string disallow = null,
            [ToolParameter(Description = "SetDisallowAll() first - clears every allowance before 'allow' is applied. Off by default.")]
            bool disallowAll = false,
            [ToolParameter(Description = "Cap on allowedSample rows. Default 40.")]
            int limit = 40)
        {
            return await ctx.OnMain<object>(() =>
            {
                cancellationToken.ThrowIfCancellationRequested();
                string err;
                var map = MapOrNull(out err);
                if (map == null) return Fail(err);

                var parent = ResolveStoreSettingsParent(map, target, out err);
                if (parent == null) return Fail(err);

                var settings = parent.GetStoreSettings();
                if (settings == null || settings.filter == null)
                    return Fail($"'{target}' has no StorageSettings to read (GetStoreSettings() returned null or filterless).");

                var priorityBefore = settings.Priority;
                var allowedBefore = settings.filter.AllowedDefCount;

                var changed = new List<string>();
                var refused = new List<object>();

                // Validated BEFORE any mutation below - previously this was checked
                // last, so a bad priority string returned Fail over a filter that
                // disallowAll/disallow/allow had already rewritten in place.
                StoragePriority? parsedPriority = null;
                if (priority != null)
                {
                    StoragePriority pr;
                    // Enum.TryParse accepts any integer literal ("99") without Enum.IsDefined,
                    // which would silently accept an out-of-range StoragePriority scribed into
                    // the savegame - the same trap already fixed for QualityCategory/JobTag/
                    // etc. elsewhere in this DLL.
                    if (!Enum.TryParse(priority.Trim(), true, out pr) || !Enum.IsDefined(typeof(StoragePriority), pr))
                        return Fail($"Unknown priority '{priority}'.", new { accepted = Enum.GetNames(typeof(StoragePriority)) });
                    parsedPriority = pr;
                }

                if (disallowAll)
                {
                    settings.filter.SetDisallowAll();
                    changed.Add("disallowAll");
                }

                if (!string.IsNullOrWhiteSpace(disallow))
                {
                    foreach (var raw in disallow.Split(new[] { ',', ';', '\n' }, StringSplitOptions.RemoveEmptyEntries))
                    {
                        var nm = raw.Trim();
                        if (nm.Length == 0) continue;
                        var pd = DefDatabase<ThingDef>.GetNamedSilentFail(nm);
                        if (pd == null) { refused.Add(new { thingDef = nm, action = "disallow", reason = "NoSuchThingDef", suggestions = DefSuggestions<ThingDef>(nm) }); continue; }
                        settings.filter.SetAllow(pd, false);
                        changed.Add("disallow:" + pd.defName);
                    }
                }

                if (!string.IsNullOrWhiteSpace(allow))
                {
                    foreach (var raw in allow.Split(new[] { ',', ';', '\n' }, StringSplitOptions.RemoveEmptyEntries))
                    {
                        var nm = raw.Trim();
                        if (nm.Length == 0) continue;
                        var pd = DefDatabase<ThingDef>.GetNamedSilentFail(nm);
                        if (pd == null) { refused.Add(new { thingDef = nm, action = "allow", reason = "NoSuchThingDef", suggestions = DefSuggestions<ThingDef>(nm) }); continue; }
                        settings.filter.SetAllow(pd, true);
                        changed.Add("allow:" + pd.defName);
                    }
                }

                if (parsedPriority.HasValue)
                {
                    settings.Priority = parsedPriority.Value;
                    changed.Add("priority:" + parsedPriority.Value);
                }

                // No priority/allow/disallow/disallowAll given: this IS the read (the
                // tool's own Description says so) - fall through to the same payload
                // a mutating call gets, rather than reporting Fail on a legitimate read.
                var buildingParent = parent as Building_Storage;
                var sharedGroup = buildingParent != null && buildingParent.storageGroup != null;

                return new
                {
                    // Derived (2026-09-09 hardening): every entry refused = not a success.
                    success = refused.Count == 0,
                    message = changed.Count + " change(s) applied" + (refused.Count > 0 ? ", " + refused.Count + " REFUSED" : "") + ".",
                    target,
                    kind = parent.GetType().Name,
                    sharedGroup,
                    groupMemberCount = sharedGroup ? buildingParent.storageGroup.MemberCount : (int?)null,
                    priorityBefore = priorityBefore.ToString(),
                    priorityAfter = settings.Priority.ToString(),
                    allowedCountBefore = allowedBefore,
                    allowedCountAfter = settings.filter.AllowedDefCount,
                    allowedSample = settings.filter.AllowedThingDefs.Take(limit).Select(d => d.defName).ToList(),
                    changed,
                    refused,
                    ticksGame = TicksGameSafe()
                };
            }, cancellationToken).ConfigureAwait(false);
        }

        // ================================================================
        //  jawa/bill_add
        // ================================================================
        [Tool(
            "jawa/bill_add",
            Description =
                "ADD a new production bill to a workbench's BillStack - RecipeDef.MakeNewBill() (Bill_ProductionWithUft for an unfinished-thing recipe) " +
                "+ BillStack.AddBill. This is the gap jawa/configure_bill names in its own Description " +
                "('This does not ADD a bill') - together the two cover the whole bill lifecycle. " +
                "'giverId' is a spawned IBillGiver's ThingID; 'recipe' must be in that workbench def's " +
                "AllRecipes or the call is REFUSED naming the valid ones - RimWorld's own AddBill float " +
                "menu is built from exactly that list, so a recipe outside it could never appear there " +
                "either. Optional repeatMode/repeatCount/targetCount/storeMode/storeTargetId/" +
                "qualityMin/qualityMax/suspended set the SAME fields jawa/configure_bill exposes, so a " +
                "bill can be fully configured in one call instead of add-then-configure. " +
                "⚠ BillStack.MaxCount is 15 - a full stack is REFUSED, not silently ignored.",
            ResultDescription =
                "success, giverId, recipe, billIndex (position on the stack after adding), and every " +
                "field read back off the new Bill_Production: suspended/repeatMode/repeatCount/" +
                "targetCount/storeMode/qualityMin/qualityMax.")]
        public static async Task<object> BillAdd(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "ThingID of the bill giver (a spawned workbench).")]
            string giverId = null,
            [ToolParameter(Description = "RecipeDef defName to add.")]
            string recipe = null,
            [ToolParameter(Description = "'repeatcount', 'targetcount' or 'forever'. Default is the engine default (repeatcount).")]
            string repeatMode = null,
            [ToolParameter(Description = "repeatCount, when repeatMode is repeatcount.")]
            int? repeatCount = null,
            [ToolParameter(Description = "targetCount, when repeatMode is targetcount.")]
            int? targetCount = null,
            [ToolParameter(Description = "'dropfloor', 'beststockpile' or 'specificstockpile'. specificstockpile needs storeTargetId.")]
            string storeMode = null,
            [ToolParameter(Description = "Storage building ThingID or stockpile zone label, for storeMode 'specificstockpile'.")]
            string storeTargetId = null,
            [ToolParameter(Description = "Lower bound: Awful/Poor/Normal/Good/Excellent/Masterwork/Legendary.")]
            string qualityMin = null,
            [ToolParameter(Description = "Upper bound, same names as qualityMin.")]
            string qualityMax = null,
            [ToolParameter(Description = "Create the bill suspended. Default false.")]
            bool suspended = false)
        {
            if (string.IsNullOrWhiteSpace(giverId)) return Fail("giverId is required: the ThingID of the workbench.");
            if (string.IsNullOrWhiteSpace(recipe)) return Fail("recipe is required: a RecipeDef defName.");

            return await ctx.OnMain<object>(() =>
            {
                cancellationToken.ThrowIfCancellationRequested();
                var map = Find.CurrentMap;
                if (map == null) return Fail("No current map. Load a game first.");

                var thing = map.listerThings.AllThings.FirstOrDefault(
                    t => string.Equals(t.ThingID, giverId.Trim(), StringComparison.OrdinalIgnoreCase));
                if (thing == null) return Fail($"No spawned thing with id '{giverId}'.");
                var giver = thing as IBillGiver;
                if (giver == null) return Fail($"'{giverId}' is a {thing.GetType().Name}, which is not an IBillGiver.");

                var rd = DefDatabase<RecipeDef>.GetNamedSilentFail(recipe.Trim());
                if (rd == null) return Fail($"No RecipeDef '{recipe}'.", new { suggestions = DefSuggestions<RecipeDef>(recipe) });

                var validRecipes = thing.def.AllRecipes;
                if (validRecipes == null || !validRecipes.Contains(rd))
                    return Fail(
                        $"'{rd.defName}' is not a recipe '{thing.def.defName}' can run.",
                        new { validRecipes = (validRecipes ?? new List<RecipeDef>()).Select(r => r.defName).ToList() });

                var stack = giver.BillStack;
                if (stack == null) return Fail($"'{giverId}' has a null BillStack.");
                if (stack.Count >= BillStack.MaxCount)
                    return Fail($"'{giverId}' already has {stack.Count}/{BillStack.MaxCount} bills - the stack is full.");

                // A SURGERY on a pawn must be a Bill_Medical, made the way the health tab makes it
                // (HealthCardUtility.CreateSurgeryBill). LIVE modcheck6 2026-10-16: a Bill_Production
                // for RM_ExtractGenomeSample was worked to the end by a doctor, but only
                // Bill_Medical.Notify_IterationCompleted calls RecipeWorker.ApplyOnPawn, so the
                // surgery never applied (no BloodLoss, no sample) and the bill stayed on the stack.
                if (thing is Pawn patient && rd.IsSurgery)
                {
                    if (repeatMode != null || repeatCount.HasValue || targetCount.HasValue || storeMode != null
                        || qualityMin != null || qualityMax != null)
                        return Fail($"'{rd.defName}' is a surgery: it makes a Bill_Medical, which has no " +
                                    "repeat/store/quality fields. Omit them and retry. Nothing changed.");
                    BodyPartRecord part = null;
                    if (rd.targetsBodyPart)
                    {
                        part = rd.Worker.GetPartsToApplyOn(patient, rd).FirstOrDefault();
                        if (part == null)
                            return Fail($"'{rd.defName}' targets a body part and '{giverId}' has none it applies to. Nothing changed.");
                    }
                    var med = HealthCardUtility.CreateSurgeryBill(patient, rd, part, null, false);
                    med.suspended = suspended;
                    return new
                    {
                        success = true,
                        message = $"Surgery bill (Bill_Medical) for '{rd.defName}' added to '{giverId}' at index {stack.IndexOf(med)}.",
                        giverId,
                        recipe = rd.defName,
                        billClass = med.GetType().Name,
                        part = part?.Label,
                        billIndex = stack.IndexOf(med),
                        billCount = stack.Count,
                        suspended = med.suspended
                    };
                }

                // The game's own constructor (BillUtility.MakeNewBill, what ITab_Bills calls): a recipe with an
                // unfinishedThingDef needs Bill_ProductionWithUft. A plain `new Bill_Production(rd)` made the
                // worker throw InvalidCastException in MakeUnfinishedThingIfNeeded and loop, and the ingredients
                // vanished (150 steel, HanSolo MovingDunesReview022; four runs met it separately).
                var bill = rd.MakeNewBill() as Bill_Production;
                if (bill == null)
                    return Fail($"'{rd.defName}' makes a bill that is not a production bill. Nothing changed.");
                bill.suspended = suspended;

                if (repeatMode != null)
                {
                    BillRepeatModeDef rmDef;
                    if (!TryParseRepeatMode(repeatMode, out rmDef))
                        return Fail($"Unknown repeatMode '{repeatMode}'.", new { accepted = new[] { "repeatcount", "targetcount", "forever" } });
                    bill.repeatMode = rmDef;
                }
                if (repeatCount.HasValue) bill.repeatCount = repeatCount.Value;
                if (targetCount.HasValue) bill.targetCount = targetCount.Value;

                if (storeMode != null)
                {
                    BillStoreModeDef smDef;
                    if (!TryParseStoreMode(storeMode, out smDef))
                        return Fail($"Unknown storeMode '{storeMode}'.", new { accepted = new[] { "dropfloor", "beststockpile", "specificstockpile" } });
                    ISlotGroup grp = null;
                    if (smDef == BillStoreModeDefOf.SpecificStockpile)
                    {
                        string sgErr;
                        grp = ResolveSlotGroup(map, storeTargetId, out sgErr);
                        if (grp == null) return Fail(sgErr);
                    }
                    bill.SetStoreMode(smDef, grp);
                }

                if (qualityMin != null || qualityMax != null)
                {
                    // Same guard configure_bill carries (JawaBenchJobTools.cs, 2026-09-09
                    // hardening): Enum.TryParse accepts any int literal ("99"), which then
                    // indexes QualityUtility arrays out of bounds; and an inverted min>max
                    // band matches no ingredient so the bill silently never runs.
                    var min = bill.qualityRange.min;
                    var max = bill.qualityRange.max;
                    if (qualityMin != null && (!Enum.TryParse(qualityMin.Trim(), true, out min)
                                               || !Enum.IsDefined(typeof(QualityCategory), min)))
                        return Fail($"Unknown qualityMin '{qualityMin}'.", new { accepted = Enum.GetNames(typeof(QualityCategory)) });
                    if (qualityMax != null && (!Enum.TryParse(qualityMax.Trim(), true, out max)
                                               || !Enum.IsDefined(typeof(QualityCategory), max)))
                        return Fail($"Unknown qualityMax '{qualityMax}'.", new { accepted = Enum.GetNames(typeof(QualityCategory)) });
                    if (min > max)
                        return Fail($"qualityMin ({min}) is above qualityMax ({max}) - an inverted band matches no ingredient and the bill would silently never run. Nothing changed.");
                    bill.qualityRange = new QualityRange(min, max);
                }

                stack.AddBill(bill);

                return new
                {
                    success = true,
                    message = $"Bill for '{rd.defName}' added to '{giverId}' at index {stack.IndexOf(bill)}.",
                    giverId,
                    recipe = rd.defName,
                    billClass = bill.GetType().Name,
                    billIndex = stack.IndexOf(bill),
                    billCount = stack.Count,
                    suspended = bill.suspended,
                    repeatMode = bill.repeatMode != null ? bill.repeatMode.defName : null,
                    repeatCount = bill.repeatCount,
                    targetCount = bill.targetCount,
                    storeMode = bill.GetStoreMode() != null ? bill.GetStoreMode().defName : null,
                    qualityMin = bill.qualityRange.min.ToString(),
                    qualityMax = bill.qualityRange.max.ToString(),
                    ticksGame = TicksGameSafe()
                };
            }, cancellationToken).ConfigureAwait(false);
        }

        // ================================================================
        //  jawa/prioritized_work
        // ================================================================
        [Tool(
            "jawa/prioritized_work",
            Description =
                "Issue the right-click 'Prioritize' order - Pawn_JobTracker." +
                "TryTakeOrderedJobPrioritizedWork(Job, WorkGiver, IntVec3) - which is DIFFERENT from " +
                "jawa/ordered_job's plain TryTakeOrderedJob: it also stamps " +
                "mindState.priorityWork.Set(cell, workGiverDef) when the WorkGiverDef has " +
                "prioritizeSustains, so the pawn keeps returning to that cell for that WorkGiver after " +
                "the job ends, the way a player's right-click prioritize does. " +
                "'workGiverDef' names the WorkGiverDef whose def.tagToGive is used and whose " +
                "def.giverClass is instantiated as the WorkGiver argument (WorkGiverDef.Worker - the " +
                "same cached instance the game itself uses, built via Activator.CreateInstance). " +
                "'cell' defaults to targetA's cell/position, then the pawn's own position, if not given " +
                "explicitly. Internally this ALWAYS calls TryTakeOrderedJob with requestQueueing=false " +
                "- there is no queueing option on the prioritized-work path in 1.6, so it always " +
                "interrupts. A TRUE return only means ENQUEUED; this waits waitTicks game ticks and " +
                "reads curJob back afterward, same discipline as jawa/ordered_job.",
            ResultDescription =
                "accepted (TryTakeOrderedJobPrioritizedWork's own bool), interruptibleBefore, " +
                "beforeJobDef/afterJobDef, nowRunningRequested, cellUsed, workGiverPrioritizeSustains " +
                "(whether priorityWork was actually stamped). success requires accepted AND " +
                "nowRunningRequested. waitEnded is 'ticks', 'timeout' or 'paused'.")]
        public static async Task<object> PrioritizedWork(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "ThingID, name or thingIDNumber of the pawn to order.")]
            string pawnId = null,
            [ToolParameter(Description = "JobDef defName, e.g. DoBill, HaulToCell.")]
            string jobDef = null,
            [ToolParameter(Description = "WorkGiverDef defName, e.g. DoBillsWorktable, Mine, GrowerSow.")]
            string workGiverDef = null,
            [ToolParameter(Description = "targetA: a ThingID. Overrides targetAX/targetAZ.")]
            string targetAId = null,
            [ToolParameter(Description = "targetA: cell X, if not targetAId.", DefaultValue = -1)]
            int targetAX = -1,
            [ToolParameter(Description = "targetA: cell Z, if not targetAId.", DefaultValue = -1)]
            int targetAZ = -1,
            [ToolParameter(Description = "targetB: a ThingID. Overrides targetBX/targetBZ.")]
            string targetBId = null,
            [ToolParameter(Description = "targetB: cell X, if not targetBId.", DefaultValue = -1)]
            int targetBX = -1,
            [ToolParameter(Description = "targetB: cell Z, if not targetBId.", DefaultValue = -1)]
            int targetBZ = -1,
            [ToolParameter(Description = "The priority-work cell. Defaults to targetA's cell, else the pawn's position.", DefaultValue = -1)]
            int cellX = -1,
            [ToolParameter(Description = "The priority-work cell Z.", DefaultValue = -1)]
            int cellZ = -1,
            [ToolParameter(Description = "Job.count, for jobs that carry a stack count.")]
            int? count = null,
            [ToolParameter(Description = "Game ticks to wait before reading curJob back.", DefaultValue = 60)]
            int waitTicks = 60,
            [ToolParameter(Description = "Wall-clock ceiling on the wait.", DefaultValue = 15)]
            int timeoutSeconds = 15)
        {
            if (string.IsNullOrWhiteSpace(jobDef)) return Fail("jobDef is required, e.g. 'DoBill' or 'HaulToCell'.");
            if (string.IsNullOrWhiteSpace(workGiverDef)) return Fail("workGiverDef is required, e.g. 'DoBillsWorktable'.");
            if (waitTicks < 0) return Fail($"waitTicks must be >= 0, got {waitTicks}.");
            if (timeoutSeconds < 1 || timeoutSeconds > 300) return Fail($"timeoutSeconds must be 1-300, got {timeoutSeconds}.");

            var startTicks = 0;
            var accepted = false;
            var interruptibleBefore = false;
            string beforeJobDef = null;
            string jdefName = null;
            IntVec3 cellUsed = IntVec3.Invalid;
            bool prioritizeSustains = false;

            var setup = await ctx.OnMain<object>(() =>
            {
                var map = Find.CurrentMap;
                if (map == null) return Fail("No current map. Load a game first.");

                string perr;
                var pawn = FindPawn(pawnId, out perr);
                if (pawn == null) return Fail(perr);
                if (pawn.jobs == null) return Fail($"'{pawnId}' has no Pawn_JobTracker.");

                var jd = DefDatabase<JobDef>.GetNamedSilentFail(jobDef.Trim());
                if (jd == null) return Fail($"Unknown JobDef '{jobDef}'.", new { suggestions = DefSuggestions<JobDef>(jobDef) });
                jdefName = jd.defName;

                var wgd = DefDatabase<WorkGiverDef>.GetNamedSilentFail(workGiverDef.Trim());
                if (wgd == null) return Fail($"Unknown WorkGiverDef '{workGiverDef}'.", new { suggestions = DefSuggestions<WorkGiverDef>(workGiverDef) });
                if (wgd.giverClass == null) return Fail($"WorkGiverDef '{wgd.defName}' has no giverClass.");

                WorkGiver giver;
                try { giver = wgd.Worker; }
                catch (Exception ex) { return Fail($"Could not build WorkGiver for '{wgd.defName}': {ex.GetType().Name}: {ex.Message}"); }
                prioritizeSustains = wgd.prioritizeSustains;

                string errA, errB;
                var a = ResolveTarget(map, targetAId, targetAX, targetAZ, out errA);
                if (a == null && errA != null) return Fail(errA);
                var b = ResolveTarget(map, targetBId, targetBX, targetBZ, out errB);
                if (b == null && errB != null) return Fail(errB);

                var job = a.HasValue
                    ? (b.HasValue ? JobMaker.MakeJob(jd, a.Value, b.Value) : JobMaker.MakeJob(jd, a.Value))
                    : JobMaker.MakeJob(jd);
                // A prioritized-work order IS a player order — same fix as jawa/ordered_job
                // (JawaBenchJobTools.cs, 2026-09-09). Without it, any driver carrying a
                // `!job.playerForced && <auto condition>` FailOn line (vanilla
                // JobDriver_Refuel.cs:34, etc.) kills the job on its first tick and the tool
                // reports accepted-then-Wait. The fix had landed on ordered_job but not here.
                job.playerForced = true;
                if (count.HasValue) job.count = count.Value;

                if (cellX >= 0 && cellZ >= 0)
                {
                    var c = new IntVec3(cellX, 0, cellZ);
                    if (!c.InBounds(map)) return Fail($"cell ({cellX},{cellZ}) is outside the map.");
                    cellUsed = c;
                }
                else if (a.HasValue) cellUsed = a.Value.Cell;
                else cellUsed = pawn.Position;

                interruptibleBefore = pawn.jobs.IsCurrentJobPlayerInterruptible();
                beforeJobDef = pawn.jobs.curJob != null && pawn.jobs.curJob.def != null ? pawn.jobs.curJob.def.defName : null;

                var tm = Find.TickManager;
                startTicks = tm != null ? tm.TicksGame : -1;

                accepted = pawn.jobs.TryTakeOrderedJobPrioritizedWork(job, giver, cellUsed);
                return null;
            }, cancellationToken).ConfigureAwait(false);
            if (setup != null) return setup;

            var (ticksNow, _, waitEnded, _, _) = await WaitForGameTicks(
                ctx, cancellationToken, startTicks, waitTicks, timeoutSeconds).ConfigureAwait(false);
            var ticksElapsed = ticksNow - startTicks;

            return await ctx.OnMain<object>(() =>
            {
                string perr;
                var pawn = FindPawn(pawnId, out perr);
                if (pawn == null)
                    return new { success = false, accepted, message = "Pawn no longer resolvable after the wait.", waitEnded };

                var afterJobDef = pawn.jobs != null && pawn.jobs.curJob != null && pawn.jobs.curJob.def != null ? pawn.jobs.curJob.def.defName : null;
                var nowRunningRequested = string.Equals(afterJobDef, jdefName, StringComparison.OrdinalIgnoreCase);

                string note = null;
                if (!accepted)
                    note = "TryTakeOrderedJobPrioritizedWork REFUSED: the inner TryTakeOrderedJob call " +
                           "returned false (current job non-interruptible, its driver refuses, or the " +
                           "pawn is on fire).";
                else if (!nowRunningRequested)
                    note = $"Job was accepted (enqueued) but curJob after {ticksElapsed} tick(s) is " +
                           $"'{afterJobDef ?? "(none)"}', not '{jdefName}' - it may have finished, " +
                           "failed immediately, or be queued rather than current.";

                return new
                {
                    success = accepted && nowRunningRequested,
                    accepted,
                    interruptibleBefore,
                    beforeJobDef,
                    requestedJobDef = jdefName,
                    afterJobDef,
                    nowRunningRequested,
                    cellUsed = new { x = cellUsed.x, z = cellUsed.z },
                    workGiverPrioritizeSustains = prioritizeSustains,
                    ticksElapsed,
                    waitEnded,
                    note,
                };
            }, cancellationToken).ConfigureAwait(false);
        }

        // ================================================================
        //  jawa/royal_title
        // ================================================================
        [Tool(
            "jawa/royal_title",
            Description =
                "Grant/revoke a royal title and set/adjust honor (favor) with a faction - " +
                "Pawn_RoyaltyTracker.SetTitle / SetFavor / GainFavor. " +
                "⚠ ⚠ REQUIRES ModsConfig.RoyaltyActive - every one of these calls is internally " +
                "gated by ModLister.CheckRoyalty and does NOTHING when it is off, so this tool refuses " +
                "by name up front. " +
                "action: 'setTitle' (needs 'title', a RoyalTitleDef defName; also resets favor to 0, " +
                "same as the game's own award path) | 'removeTitle' (SetTitle with a null title; " +
                "grantRewards is forced OFF for this action regardless of the parameter, since " +
                "ApplyRewardsForTitle is meant for gaining a title, not losing one) | 'setFavor' (needs " +
                "'favor', an absolute amount) | 'gainFavor' (needs 'favor', a signed DELTA - negative " +
                "favor can trigger TryUpdateTitle, i.e. a demotion). " +
                "'pawn' must have a non-null royalty tracker (humanlike; refused by name otherwise).",
            ResultDescription =
                "success, pawn, faction, action, titleBefore/titleAfter (RoyalTitleDef defName or " +
                "null), favorBefore/favorAfter.")]
        public static async Task<object> RoyalTitle(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "Pawn id, thingId or name, as returned by jawa/list_pawns.")]
            string pawn = null,
            [ToolParameter(Description = "Faction defName, or 'Player' for the player faction.")]
            string faction = null,
            [ToolParameter(Description = "'setTitle' | 'removeTitle' | 'setFavor' | 'gainFavor'.")]
            string action = null,
            [ToolParameter(Description = "RoyalTitleDef defName, for action=setTitle.")]
            string title = null,
            [ToolParameter(Description = "Apply the title's reward items/thoughts. Default true. Ignored (forced false) for removeTitle.")]
            bool grantRewards = true,
            [ToolParameter(Description = "Send the usual title-change letter. Default true.")]
            bool sendLetter = true,
            [ToolParameter(Description = "Absolute favor (setFavor) or signed delta (gainFavor).")]
            int? favor = null,
            [ToolParameter(Description =
                "For action=setTitle with grantRewards=true: when jumping straight to a mid-tier " +
                "title on a titleless (or lower-titled) pawn, SetTitle's own ApplyRewardsForTitle " +
                "normally grants the reward for EVERY intermediate title between the pawn's current " +
                "one and the new one, not just the new title - that IS Pawn_RoyaltyTracker.SetTitle's " +
                "own default (rewardsOnlyForNewestTitle=false), matched here. Pass true to restrict " +
                "rewards to just the newest title being granted. Ignored for removeTitle, which " +
                "already forces grantRewards off.")]
            bool rewardsOnlyForNewestTitle = false)
        {
            return await ctx.OnMain<object>(() =>
            {
                cancellationToken.ThrowIfCancellationRequested();
                if (Current.Game == null) return Fail("No game loaded.");
                if (!ModsConfig.RoyaltyActive)
                    return Fail("ModsConfig.RoyaltyActive is false. Pawn_RoyaltyTracker's title/favor calls are gated by ModLister.CheckRoyalty and would do nothing.");

                string perr;
                var p = FindPawn(pawn, out perr);
                if (p == null) return Fail(perr ?? "No pawn.");
                if (p.royalty == null) return Fail($"'{pawn}' has no Pawn_RoyaltyTracker (not humanlike, or created before Royalty was active).");

                if (string.IsNullOrWhiteSpace(faction)) return Fail("Give 'faction': a defName, or 'Player'.");
                var fac = ResolveFactionArg(faction);
                if (fac == null) return FactionNotFound(faction);

                var act = (action ?? "").Trim().ToLowerInvariant();
                var titleBefore = p.royalty.GetCurrentTitle(fac);
                var favorBefore = p.royalty.GetFavor(fac);

                switch (act)
                {
                    case "settitle":
                    {
                        if (string.IsNullOrWhiteSpace(title)) return Fail("action=setTitle needs 'title' (a RoyalTitleDef defName).");
                        var td = DefDatabase<RoyalTitleDef>.GetNamedSilentFail(title.Trim());
                        if (td == null) return Fail($"No RoyalTitleDef '{title}'.", new { suggestions = DefSuggestions<RoyalTitleDef>(title) });
                        p.royalty.SetTitle(fac, td, grantRewards, rewardsOnlyForNewestTitle, sendLetter);
                        break;
                    }
                    case "removetitle":
                        p.royalty.SetTitle(fac, null, false, false, sendLetter);
                        break;
                    case "setfavor":
                        if (!favor.HasValue) return Fail("action=setFavor needs 'favor' (absolute amount).");
                        p.royalty.SetFavor(fac, favor.Value);
                        break;
                    case "gainfavor":
                        if (!favor.HasValue) return Fail("action=gainFavor needs 'favor' (signed delta).");
                        p.royalty.GainFavor(fac, favor.Value);
                        break;
                    default:
                        return Fail($"Unknown action '{action}'.", new { accepted = new[] { "setTitle", "removeTitle", "setFavor", "gainFavor" } });
                }

                var titleAfter = p.royalty.GetCurrentTitle(fac);
                var favorAfter = p.royalty.GetFavor(fac);

                // Finding #23 (COMPANION_HARDENING_AUDIT_2026-09-09): success was
                // unconditional with no read-back of titleAfter/favorAfter against the
                // request. Require the outcome to match what was asked for.
                bool readBackOk;
                switch (act)
                {
                    case "settitle":
                        readBackOk = titleAfter != null && titleAfter.defName == title.Trim();
                        break;
                    case "removetitle":
                        readBackOk = titleAfter == null;
                        break;
                    case "setfavor":
                        readBackOk = favorAfter == favor.Value;
                        break;
                    case "gainfavor":
                        readBackOk = favorAfter == favorBefore + favor.Value;
                        break;
                    default:
                        readBackOk = true;
                        break;
                }
                if (!readBackOk)
                    return Fail($"'{action}' did not read back as requested - title {(titleAfter != null ? titleAfter.defName : "(none)")}, favor {favorAfter} " +
                                "(GetCurrentTitle/GetFavor after the call).",
                                new { titleBefore = titleBefore?.defName, titleAfter = titleAfter?.defName, favorBefore, favorAfter });

                return new
                {
                    success = true,
                    message = $"{p.LabelShortCap} / {fac.Name}: title {(titleBefore != null ? titleBefore.defName : "(none)")} -> " +
                              $"{(titleAfter != null ? titleAfter.defName : "(none)")}, favor {favorBefore} -> {favorAfter}.",
                    pawn = p.ThingID,
                    faction = fac.def != null ? fac.def.defName : fac.Name,
                    action = act,
                    titleBefore = titleBefore != null ? titleBefore.defName : null,
                    titleAfter = titleAfter != null ? titleAfter.defName : null,
                    favorBefore,
                    favorAfter,
                    ticksGame = TicksGameSafe()
                };
            }, cancellationToken).ConfigureAwait(false);
        }

    }
}
