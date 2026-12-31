using System;
using System.Collections.Generic;
using System.Reflection;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.CreatureBehaviors
{
    // Where a biome has its own sound (RM_BiomeSoundExtension), three things of the base game give way:
    // - the calls of an animal inside the picture (Pawn_CallTracker): RM_MapComponent_BiomeSound calls instead, near and far;
    // - the wind loops of the weather (WeatherManager): the biome has its own voices of the wind;
    // - the wind itself, in a biome with still air (WindManager).
    // Each one comes back when its switch in Mod Settings is off.
    [StaticConstructorOnStartup]
    public static class RM_BiomeSoundPatches
    {
        public static readonly List<string> missing = new List<string>();

        static RM_BiomeSoundPatches()
        {
            Harmony h = new Harmony("mandrake.rm.creaturebehaviors.biomesound");
            Patch(h, typeof(Pawn_CallTracker), "TryDoCall", nameof(Prefix_TryDoCall), null);
            Patch(h, typeof(WeatherManager), "VolumeOfAmbientSound", null, nameof(Postfix_VolumeOfAmbientSound));
            Patch(h, typeof(WindManager), "WindManagerTick", nameof(Prefix_WindManagerTick), null);
        }

        private static void Patch(Harmony h, Type type, string method, string prefix, string postfix)
        {
            try
            {
                MethodInfo target = AccessTools.Method(type, method);
                if (target == null) throw new MissingMethodException(type.Name, method);
                h.Patch(target, prefix == null ? null : new HarmonyMethod(typeof(RM_BiomeSoundPatches), prefix), postfix == null ? null : new HarmonyMethod(typeof(RM_BiomeSoundPatches), postfix));
            }
            catch (Exception e)
            {
                missing.Add(type.Name + "." + method);
                Log.Warning("[RimMandrake.CreatureBehaviors] the sound of a biome: " + type.Name + "." + method + " could not be patched, so the base game's own sound plays beside ours there: " + e.Message);
            }
        }

        public static bool Prefix_TryDoCall(Pawn ___pawn) =>
            !(___pawn.Spawned && ___pawn.RaceProps.Animal && RM_MapComponent_BiomeSound.CallsAreOurs(___pawn.Map));

        public static void Postfix_VolumeOfAmbientSound(SoundDef soundDef, Map ___map, ref float __result)
        {
            if (__result > 0f && RM_MapComponent_BiomeSound.Mutes(___map, soundDef)) __result = 0f;
        }

        public static bool Prefix_WindManagerTick(Map ___map, ref float ___cachedWindSpeed)
        {
            if (!RM_CreatureBehaviorsSettings.stillAirEnabled || RM_BiomeSoundExtension.Of(___map)?.stillAir != true) return true;
            float wind = 0f;
            List<Thing> makers = ___map.listerThings.ThingsInGroup(ThingRequestGroup.WindSource);
            for (int i = 0; i < makers.Count; i++) wind = Mathf.Max(wind, makers[i].TryGetComp<CompWindSource>()?.wind ?? 0f);
            ___cachedWindSpeed = wind;
            return false;
        }
    }
}
