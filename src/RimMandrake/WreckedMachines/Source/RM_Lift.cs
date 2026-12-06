// Who may lift a machine of this mod (row plan_lift_as_data, rule R_lift). The rule is data on the machine's def (WreckedMachineGrade:
// liftByAnyone, liftRaces, liftXenotypes, liftPawnKinds) and one decision in the kernel (RM_WreckedMachinesKernel.LiftAllows, read offline
// by the fuzz family "lift"). As shipped every pawn may lift every machine, and these patches change nothing.
// A pawn that the data excludes takes the machine up by no order: the base game's three ways to take a building or its carried form up
// are refused at the work giver, so the pawn is never sent and the player reads why (JobFailReason), and the carry itself is refused at
// Pawn_CarryTracker.TryStartCarry, the one door every hauling, install, caravan and other mod's carry passes through (read through
// RimSage, 2026-12-05: WorkGiver_Uninstall.HasJobOnThing; WorkGiver_ConstructDeliverResourcesToBlueprints.HasJobOnThing, which gives the
// install job of a Blueprint_Install, the reinstall of a standing machine included (Toils_Construct.UninstallIfMinifiable);
// HaulAIUtility.PawnCanAutomaticallyHaulFast; Pawn_CarryTracker.TryStartCarry, both overloads). A pawn that the data allows is never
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
}
