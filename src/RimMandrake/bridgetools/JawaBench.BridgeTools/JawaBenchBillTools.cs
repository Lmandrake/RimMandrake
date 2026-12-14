// JawaBenchBillTools.cs - the production loop, previously ZERO bridge coverage.
//
// design/Jawa/bridge/dll_capability_roster.html measured this as one of ten domains with
// no tool at all: "Bills & production - cannot put a recipe on a workbench - the whole
// production loop (BillStack returned zero hits)." Owner, 2026-08-29: "Build all of those."
//
// THE CANONICAL CONSTRUCTION PATH - do not hand-build a Bill_Production
// =======================================================================
// RimWorld/BillUtility.cs's RecipeDef.MakeNewBill() extension is what the game's own UI
// (ITab_Bills.cs) and its own test harness (Autotests_ColonyMaker.cs) call to create a bill -
// it initializes ingredientFilter and everything else the UI would. Constructing
// Bill_Production directly and setting fields from scratch risks missing whatever MakeNewBill
// does that a field-by-field build would not reproduce.
//
// suspended vs paused - read, not guessed
// =========================================
// Bill_Production.ShouldDoNow() (RimWorld/Bill_Production.cs:207-243), read in full: `suspended`
// (declared on the base Bill class) is checked FIRST and unconditionally blocks the bill
// regardless of repeat mode - the universal pause switch. `paused` is a SEPARATE, internal,
// self-managing field relevant only under BillRepeatModeDefOf.TargetCount (auto-set true when
// pauseWhenSatisfied and the target is met, auto-cleared otherwise) - not something a caller
// should set directly. jawa/bill_add (JawaBenchZoneTools.cs) adds a bill; this file lists and removes
// them (jawa/bill_add_legacy, a second adder, was deleted 2026-12-13: no caller).
//
// Thread affinity, same rule as every other file here: everything touching game state is
// inside ctx.MainThread.InvokeAsync and nothing else is.

using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using RimBridgeServer.Sdk;
using RimWorld;
using Verse;

namespace JawaBench.BridgeTools
{
    public sealed partial class JawaBenchTerrainTools
    {
        [Tool(
            "jawa/bill_list",
            Description =
                "Lists every Bill on a workbench/billable thing's BillStack, in order (index " +
                "matches jawa/bill_remove's billIndex). Adds, removes and changes nothing. " +
                "Reports ShouldDoNow() live, so a caller can tell 'suspended' from 'active but " +
                "target already met' from 'active and will actually run next' without " +
                "re-deriving the logic. ⚠️ Not strictly side-effect-free: Bill_Production." +
                "ShouldDoNow() re-evaluates the bill's own self-managed `paused` flag as it " +
                "runs (sets it under TargetCount+pauseWhenSatisfied, clears it otherwise) - " +
                "the same write the game performs every time a pawn looks for work.",
            ResultDescription =
                "success, thingId, thingDefName, billCount, bills[] of {index, recipeDefName, " +
                "label, suspended, repeatMode, repeatCount, targetCount, shouldDoNow}.")]
        public static async Task<object> BillList(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "Id of the workbench/billable thing.")]
            string thingId)
        {
            cancellationToken.ThrowIfCancellationRequested();
            if (string.IsNullOrWhiteSpace(thingId)) return Fail("thingId is required.");

            return await ctx.OnMain(() =>
            {
                var thing = FindLiveThingById(thingId, out var findErr);
                if (thing == null) return Fail(findErr ?? "No thing '" + thingId + "'.");

                if (!(thing is IBillGiver billGiver))
                    return Fail("Thing '" + thingId + "' (" + thing.def.defName + ") is not an " +
                                "IBillGiver - it has no BillStack.");

                var bills = billGiver.BillStack.Bills;
                var rows = new List<object>();
                for (int i = 0; i < bills.Count; i++)
                {
                    var b = bills[i];
                    bool shouldDoNow;
                    try { shouldDoNow = b.ShouldDoNow(); }
                    catch { shouldDoNow = false; }
                    rows.Add(new
                    {
                        index = i,
                        recipeDefName = b.recipe?.defName,
                        label = b.Label,
                        suspended = b.suspended,
                        repeatMode = (b as Bill_Production)?.repeatMode?.defName,
                        repeatCount = (b as Bill_Production)?.repeatCount,
                        targetCount = (b as Bill_Production)?.targetCount,
                        shouldDoNow
                    });
                }

                return (object)new
                {
                    success = true,
                    thingId,
                    thingDefName = thing.def.defName,
                    billCount = bills.Count,
                    bills = rows,
                    ticksGame = TicksGameSafe()
                };
            }, cancellationToken).ConfigureAwait(false);
        }

        [Tool(
            "jawa/bill_remove",
            Description =
                "Removes one Bill from a workbench/billable thing's BillStack, by index (see " +
                "jawa/bill_list). Uses BillStack.Delete(bill), which also calls the billGiver's " +
                "own Notify_BillDeleted - not manual list removal.",
            ResultDescription = "success, thingId, removedRecipeDefName, billCountAfter.")]
        public static async Task<object> BillRemove(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "Id of the workbench/billable thing.")]
            string thingId,
            [ToolParameter(Description = "Position in the BillStack, from jawa/bill_list's index.")]
            int billIndex,
            [ToolParameter(Description = "Must be true. Confirms the removal, which cannot be undone.")]
            bool confirmRemove = false)
        {
            cancellationToken.ThrowIfCancellationRequested();
            if (string.IsNullOrWhiteSpace(thingId)) return Fail("thingId is required.");
            if (!confirmRemove) return Fail("confirmRemove must be true - this removal cannot be undone.");

            return await ctx.OnMain(() =>
            {
                var thing = FindLiveThingById(thingId, out var findErr);
                if (thing == null) return Fail(findErr ?? "No thing '" + thingId + "'.");

                if (!(thing is IBillGiver billGiver))
                    return Fail("Thing '" + thingId + "' (" + thing.def.defName + ") is not an " +
                                "IBillGiver - it has no BillStack.");

                var bills = billGiver.BillStack.Bills;
                if (billIndex < 0 || billIndex >= bills.Count)
                    return Fail("billIndex " + billIndex + " out of range - this thing has " +
                                bills.Count + " bill(s) (0.." + (bills.Count - 1) + ").");

                var bill = bills[billIndex];
                var removedRecipe = bill.recipe?.defName;
                billGiver.BillStack.Delete(bill);

                return (object)new
                {
                    success = true,
                    thingId,
                    removedRecipeDefName = removedRecipe,
                    billCountAfter = billGiver.BillStack.Count,
                    ticksGame = TicksGameSafe()
                };
            }, cancellationToken).ConfigureAwait(false);
        }
    }
}
