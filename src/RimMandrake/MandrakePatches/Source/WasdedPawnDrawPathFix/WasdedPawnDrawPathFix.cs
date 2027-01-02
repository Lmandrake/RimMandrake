using System;
using System.Reflection;
using HarmonyLib;
using Verse;
using Verse.AI;

namespace RimMandrake.Patches
{
    // RIMMANDRAKE_DROP_THE_21_OUTSIDE_MODS_HE_PICKED_ON_THE (2027-01-02): dropping zetrith.prepatcher
    // restored RimWorld 1.7's real Harmony 3.0 (previously shadowed by Prepatcher's stale 0Harmony 2.4.2).
    // Harmony 3 validates __instance parameter types strictly, exposing a latent bug in WASDed Pawn
    // (addvans.wasdedpawn, workshop 3471835151): its [StaticConstructorOnStartup] WASDHarmonyPatch patches
    // Verse.AI.PawnPath.DrawPath(Pawn) with Prefix_DrawPath(Pawn_PathFollower __instance), whose unused
    // __instance parameter names the wrong class. Harmony 3 throws ArgumentException and aborts
    // WASDHarmonyPatch's static constructor before Postfix_GetGizmos / Prefix_TipRegion / Postfix_FinalizeTravel run.
    //
    // Installed from RM_PatchesMod's constructor (CreateModClasses, before StaticConstructorOnStartupUtility.CallAll):
    // when addvans.wasdedpawn is active and Prefix_DrawPath still has that wrong Pawn_PathFollower parameter,
    // intercept Harmony.Patch for that single (PawnPath.DrawPath, WASDHarmonyPatch.Prefix_DrawPath) pair and
    // substitute a parameterless prefix forwarding to Prefix_DrawPath(null). If addvans.wasdedpawn is absent or
    // its author later fixes the signature, this is a silent no-op.
    public static class WasdedPawnDrawPathFix
    {
        public const string TargetModId = "addvans.wasdedpawn";
        public const string TargetTypeName = "wasdedPawn.WASDHarmonyPatch";
        public const string TargetPrefixName = "Prefix_DrawPath";
        public const string HarmonyId = "mandrake.rm.patches.wasdedpawndrawpathfix";
        public const string LogTag = "[RimMandrake Patches] WASDed Pawn DrawPath fix:";

        private static bool installed;
        private static bool redirected;
        private static MethodInfo drawPathMethod;
        private static MethodInfo badPrefixMethod;
        private static Func<Pawn_PathFollower, bool> badPrefixDelegate;

        public static void Install()
        {
            if (installed)
                return;
            installed = true;

            try
            {
                if (ModLister.GetActiveModWithIdentifier(TargetModId, true) == null)
                    return;

                var patchType = AccessTools.TypeByName(TargetTypeName);
                if (patchType == null)
                    return;

                MethodInfo prefix = null;
                foreach (var m in patchType.GetMethods(BindingFlags.Static | BindingFlags.NonPublic | BindingFlags.Public))
                {
                    if (m.Name != TargetPrefixName || m.ReturnType != typeof(bool))
                        continue;
                    var ps = m.GetParameters();
                    if (ps.Length == 1 && ps[0].ParameterType == typeof(Pawn_PathFollower))
                    {
                        prefix = m;
                        break;
                    }
                }
                if (prefix == null)
                    return;

                var drawPath = AccessTools.Method(typeof(PawnPath), nameof(PawnPath.DrawPath));
                if (drawPath == null)
                    return;

                var harmonyPatch = AccessTools.Method(
                    typeof(Harmony),
                    nameof(Harmony.Patch),
                    new[]
                    {
                        typeof(MethodBase),
                        typeof(HarmonyMethod),
                        typeof(HarmonyMethod),
                        typeof(HarmonyMethod),
                        typeof(HarmonyMethod),
                    });
                if (harmonyPatch == null)
                {
                    Log.Warning(LogTag + " could not find 5-argument Harmony.Patch overload; skipping.");
                    return;
                }

                drawPathMethod = drawPath;
                badPrefixMethod = prefix;

                var harmony = new Harmony(HarmonyId);
                var processor = harmony.CreateProcessor(harmonyPatch);
                processor.AddPrefix(new HarmonyMethod(typeof(WasdedPawnDrawPathFix), nameof(Prefix_HarmonyPatch)));
                processor.Patch();
            }
            catch (Exception ex)
            {
                Log.Warning(LogTag + " failed to install: " + ex);
            }
        }

        private static void Prefix_HarmonyPatch(MethodBase original, ref HarmonyMethod prefix)
        {
            if (redirected || original == null || prefix == null)
                return;
            if (original != drawPathMethod || prefix.method != badPrefixMethod)
                return;

            var replacement = new HarmonyMethod(typeof(WasdedPawnDrawPathFix), nameof(Prefix_DrawPath_Fixed));
            replacement.priority = prefix.priority;
            replacement.before = prefix.before;
            replacement.after = prefix.after;
            replacement.debug = prefix.debug;
            prefix = replacement;
            redirected = true;
            Log.Message(LogTag + " redirected wasdedPawn.WASDHarmonyPatch.Prefix_DrawPath to a Harmony 3-compatible wrapper.");
        }

        private static bool Prefix_DrawPath_Fixed()
        {
            var fn = badPrefixDelegate;
            if (fn == null && badPrefixMethod != null)
            {
                fn = (Func<Pawn_PathFollower, bool>)Delegate.CreateDelegate(
                    typeof(Func<Pawn_PathFollower, bool>), badPrefixMethod);
                badPrefixDelegate = fn;
            }
            return fn == null || fn(null);
        }
    }
}
