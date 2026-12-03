// Harmony patches. Each one hands one vanilla path to Ignition only while its switch is on; off restores vanilla.
using HarmonyLib;
using RimWorld;
using Verse;

namespace RimMandrake.Ignition
{
    /// <summary>The moving edge owns ground spread: a free (unattached) vanilla Fire does not spread on its own while moving
    /// fire is on. Heat, damage, attachments and firefighting stay vanilla.</summary>
    [HarmonyPatch(typeof(Fire), "TrySpread")]
    public static class Patch_Fire_TrySpread
    {
        public static bool Prefix(Fire __instance)
        {
            if (!RM_IgnitionSettings.movingFireEnabled || __instance.parent != null) return true;
            return RM_IgnitionMapComponent.Of(__instance.Map) == null;
        }
    }
}
