// Who may lift a machine of this mod (row plan_lift_as_data, rule R_lift). The rule is data on the machine's def (WreckedMachineGrade:
// liftByAnyone, liftRaces, liftXenotypes, liftPawnKinds) and one decision in the kernel (RM_WreckedMachinesKernel.LiftAllows, read offline
// by the fuzz family "lift"). As shipped every pawn may lift every machine, and these patches change nothing.
// A pawn that the data excludes takes the machine up by no order: the base game's three ways to take a building or its carried form up
// are refused at the work giver, so the pawn is never sent and the player reads why (JobFailReason), and the carry itself is refused at
// Pawn_CarryTracker.TryStartCarry. Inventory pickup also has a separate transfer toil (Toils_Haul.TakeToInventory). Read through
// RimSage, 2026-12-05: WorkGiver_Uninstall.HasJobOnThing; WorkGiver_ConstructDeliverResourcesToBlueprints.HasJobOnThing, which gives the
// install job of a Blueprint_Install, the reinstall of a standing machine included (Toils_Construct.UninstallIfMinifiable);
// HaulAIUtility.PawnCanAutomaticallyHaulFast; Pawn_CarryTracker.TryStartCarry, both overloads. A pawn that the data allows is never
// refused here, whatever its order.
using RimWorld;
using Verse;
using Verse.AI;

namespace RimMandrake.WreckedMachines
{
    public static class RM_Lift
    {
        /// <summary>The machine a thing stands for: itself, the machine inside a carried form, or the machine an install blueprint
        /// places.</summary>
        public static Thing Machine(Thing t)
        {
            if (t is Blueprint_Install b) t = b.MiniToInstallOrBuildingToReinstall;
            return t?.GetInnerIfMinified();
        }

        /// <summary>May this pawn lift this thing. True for anything that is not a machine of this mod, and for a null pawn.</summary>
        public static bool Allows(Pawn p, Thing t)
        {
            if (p == null || t == null) return true;
            WreckedMachineGrade ext = Machine(t)?.def?.GetModExtension<WreckedMachineGrade>();
            if (ext == null || ext.liftByAnyone) return true;
            return RM_WreckedMachinesKernel.LiftAllows(ext.liftByAnyone, Names(ext.liftRaces), Names(ext.liftXenotypes),
                Names(ext.liftPawnKinds), p.def?.defName, p.genes?.Xenotype?.defName, p.kindDef?.defName);
        }

        private static System.Collections.Generic.List<string> Names<T>(System.Collections.Generic.List<T> defs) where T : Def
        {
            var l = new System.Collections.Generic.List<string>();
            if (defs != null)
                foreach (T d in defs)
                    if (d != null) l.Add(d.defName);
            return l;
        }

        public const string Refusal = "this machine's data does not let this pawn lift it";
    }

    [HarmonyLib.HarmonyPatch(typeof(WorkGiver_Uninstall), nameof(WorkGiver_Uninstall.HasJobOnThing))]
    [RimMandrake.Shared.PatchFeature("A pawn that a machine's lift data excludes is not sent to uninstall it")]
    public static class Patch_LiftUninstall
    {
        public static void Postfix(Pawn pawn, Thing t, ref bool __result)
        {
            if (__result && !RM_Lift.Allows(pawn, t))
            {
                __result = false;
                JobFailReason.Is(RM_Lift.Refusal);
            }
        }
    }

    [HarmonyLib.HarmonyPatch(typeof(WorkGiver_ConstructDeliverResourcesToBlueprints), nameof(WorkGiver_ConstructDeliverResourcesToBlueprints.HasJobOnThing))]
    [RimMandrake.Shared.PatchFeature("A pawn that a machine's lift data excludes is not sent to install or move it")]
    public static class Patch_LiftInstall
    {
        public static void Postfix(Pawn pawn, Thing t, ref bool __result)
        {
            if (__result && t is Blueprint_Install && !RM_Lift.Allows(pawn, t))
            {
                __result = false;
                JobFailReason.Is(RM_Lift.Refusal);
            }
        }
    }

    [HarmonyLib.HarmonyPatch(typeof(HaulAIUtility), nameof(HaulAIUtility.PawnCanAutomaticallyHaulFast))]
    [RimMandrake.Shared.PatchFeature("A pawn that a machine's lift data excludes does not haul its carried form")]
    public static class Patch_LiftHaul
    {
        public static void Postfix(Pawn p, Thing t, ref bool __result)
        {
            if (__result && !RM_Lift.Allows(p, t))
            {
                __result = false;
                JobFailReason.Is(RM_Lift.Refusal);
            }
        }
    }

    [HarmonyLib.HarmonyPatch(typeof(Pawn_CarryTracker), nameof(Pawn_CarryTracker.TryStartCarry), new[] { typeof(Thing), typeof(int), typeof(bool) })]
    [RimMandrake.Shared.PatchFeature("A pawn that a machine's lift data excludes cannot pick it up by any order")]
    public static class Patch_LiftCarryCount
    {
        public static bool Prefix(Pawn_CarryTracker __instance, Thing item, ref int __result)
        {
            if (RM_Lift.Allows(__instance.pawn, item)) return true;
            __result = 0;
            return false;
        }
    }

    [HarmonyLib.HarmonyPatch(typeof(Pawn_CarryTracker), nameof(Pawn_CarryTracker.TryStartCarry), new[] { typeof(Thing) })]
    [RimMandrake.Shared.PatchFeature("A pawn that a machine's lift data excludes cannot pick it up by any order")]
    public static class Patch_LiftCarry
    {
        public static bool Prefix(Pawn_CarryTracker __instance, Thing item, ref bool __result)
        {
            if (RM_Lift.Allows(__instance.pawn, item)) return true;
            __result = false;
            return false;
        }
    }

    [HarmonyLib.HarmonyPatch(typeof(Toils_Haul), nameof(Toils_Haul.TakeToInventory),
        new[] { typeof(TargetIndex), typeof(int?), typeof(System.Func<int>), typeof(System.Func<Thing, int>) })]
    [RimMandrake.Shared.PatchFeature("Inventory pickup obeys the machine's lift data")]
    public static class Patch_LiftTakeToInventory
    {
        public static void Postfix(TargetIndex ind, Toil __result)
        {
            __result.AddFailCondition(() => !RM_Lift.Allows(__result.actor, __result.actor.CurJob.GetTarget(ind).Thing));
        }
    }

    [HarmonyLib.HarmonyPatch]
    [RimMandrake.Shared.PatchFeature("A pawn excluded by lift data sees why an inventory pickup order is unavailable")]
    public static class Patch_LiftPickupOrder
    {
        public static System.Collections.Generic.IEnumerable<System.Reflection.MethodBase> TargetMethods()
        {
            yield return HarmonyLib.AccessTools.DeclaredMethod(typeof(FloatMenuOptionProvider_PickUpItem),
                nameof(FloatMenuOptionProvider_PickUpItem.GetOptionsFor));
            yield return HarmonyLib.AccessTools.DeclaredMethod(typeof(FloatMenuOptionProvider_LoadCaravan),
                nameof(FloatMenuOptionProvider_LoadCaravan.GetOptionsFor));
        }

        public static void Postfix(Thing clickedThing, FloatMenuContext context,
            ref System.Collections.Generic.IEnumerable<FloatMenuOption> __result)
        {
            if (!RM_Lift.Allows(context.FirstSelectedPawn, clickedThing) && System.Linq.Enumerable.Any(__result))
                __result = new[] { new FloatMenuOption(RM_Lift.Refusal, null) };
        }
    }
}
