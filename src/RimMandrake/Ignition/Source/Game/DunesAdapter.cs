// The one adapter to Moving Dunes' burial service (plan.md: "Call Moving Dunes' burial/recovery path through one adapter
// with the actual ash depth and a stable payload identity"; "Extend that service with a saved material or depth-provider
// identity so an ash cache reads Ignition's depth and never forces the sand grid"). Moving Dunes is composed into
// mandrake.rm.biomes; Ignition holds no compile-time reference to it, so its public entries are found by name once:
//   DuneBurialUtility.BuryThingsAt(IntVec3, Map, IEnumerable<Thing>, float [, string depthProvider])
//   DuneBurialUtility.RegisterDepthProvider(string, Func<Map, IntVec3, float>, float)
//   DuneBurialUtility.IsBurialCandidate(Thing, Map, float)      (the existing sand eligibility rules, kept for ash: plan.md)
//   DuneBurialUtility.CacheAt(IntVec3, Map, string)             (the cache of one covering on a cell)
// Absent (the mod not loaded): nothing is buried and the first call says so once.
using System;
using System.Collections.Generic;
using System.Reflection;
using UnityEngine;
using Verse;

namespace RimMandrake.Ignition
{
    public static class RM_DunesAdapter
    {
        /// <summary>Ignition's ash as a Moving Dunes depth provider: the id each ash cache saves.</summary>
        public const string AshProvider = "mandrake.rm.ignition/ash";

        private static MethodInfo bury, buryUnder, register, candidate, cacheAt;
        private static bool looked, registered;

        public static bool Available
        {
            get
            {
                if (!looked)
                {
                    looked = true;
                    Type t = GenTypes.GetTypeInAnyAssembly("RimMandrake.MovingDunes.DuneBurialUtility");
                    if (t != null)
                    {
                        const BindingFlags F = BindingFlags.Public | BindingFlags.Static;
                        bury = t.GetMethod("BuryThingsAt", F, null, new[] { typeof(IntVec3), typeof(Map), typeof(IEnumerable<Thing>), typeof(float) }, null);
                        buryUnder = t.GetMethod("BuryThingsAt", F, null, new[] { typeof(IntVec3), typeof(Map), typeof(IEnumerable<Thing>), typeof(float), typeof(string) }, null);
                        register = t.GetMethod("RegisterDepthProvider", F);
                        candidate = t.GetMethod("IsBurialCandidate", F, null, new[] { typeof(Thing), typeof(Map), typeof(float) }, null);
                        cacheAt = t.GetMethod("CacheAt", F, null, new[] { typeof(IntVec3), typeof(Map), typeof(string) }, null);
                    }
                    if (bury == null) Log.Warning("[Ignition] Moving Dunes' burial service is not loaded: sand caches are not made");
                    if (buryUnder == null || register == null || candidate == null || cacheAt == null)
                        Log.Warning("[Ignition] Moving Dunes has no depth-provider burial: ash buries nothing");
                }
                return bury != null;
            }
        }

        public static bool AshAvailable => Available && buryUnder != null && register != null && candidate != null && cacheAt != null;

        /// <summary>Bury `things` at `cell` in one Moving Dunes SAND cache with `depth` of sand forced on the cell.</summary>
        public static bool Bury(IntVec3 cell, Map map, List<Thing> things, float depth)
        {
            if (!Available || things == null || things.Count == 0) return false;
            return bury.Invoke(null, new object[] { cell, map, things, depth }) != null;
        }

        /// <summary>Register Ignition's ash depth with Moving Dunes (once per game start): an ash cache reveals when the ash
        /// over it is at or below RM_AshKernel.RevealDepth.</summary>
        public static void RegisterAsh()
        {
            if (registered || !AshAvailable) return;
            registered = true;
            Func<Map, IntVec3, float> depth = (m, c) => RM_IgnitionMapComponent.Of(m)?.AshDepthAt(c) ?? 0f;
            register.Invoke(null, new object[] { AshProvider, depth, (float)RM_AshKernel.RevealDepth });
        }

        private static bool powderLooked;

        /// <summary>Let Moving Dunes drift Ignition's ash with the wind (once per game start). Its DunePowderRegistry takes
        /// (a) the ash as a powder field: read AshDepthAt, write SetAshDepth, the mass AshTotalDepth, at most 1.5 deep on a
        /// cell; and (b) Ignition's weather wind, so the drift goes the way the smoke and embers go: x, z the way it blows
        /// toward, y its strength on vanilla's WindSpeed scale (Ignition's unforced strength is vanilla's x 4). Wind off in
        /// Ignition's settings, or calm: zero (Moving Dunes then uses its own wind). An older Moving Dunes without the
        /// registry: said once, nothing drifts.</summary>
        public static void RegisterAshField()
        {
            if (powderLooked) return;
            powderLooked = true;
            Type t = GenTypes.GetTypeInAnyAssembly("RimMandrake.MovingDunes.DunePowderRegistry");
            const BindingFlags F = BindingFlags.Public | BindingFlags.Static;
            MethodInfo field = t?.GetMethod("RegisterPowderField", F, null, new[] { typeof(string), typeof(Func<Map, IntVec3, float>),
                typeof(Action<Map, IntVec3, float>), typeof(Func<Map, float>), typeof(float) }, null);
            MethodInfo wind = t?.GetMethod("RegisterWind", F, null, new[] { typeof(string), typeof(Func<Map, Vector3>) }, null);
            if (field == null || wind == null)
            {
                Log.Message("[Ignition] Moving Dunes has no powder registry (not loaded, or an older build): ash does not drift with the wind");
                return;
            }
            Func<Map, IntVec3, float> get = (m, c) => RM_IgnitionMapComponent.Of(m)?.AshDepthAt(c) ?? 0f;
            Action<Map, IntVec3, float> set = (m, c, d) => RM_IgnitionMapComponent.Of(m)?.SetAshDepth(c, d);
            Func<Map, float> total = m => RM_IgnitionMapComponent.Of(m)?.AshTotalDepth() ?? 0f;
            field.Invoke(null, new object[] { AshProvider, get, set, total, RM_AshKernel.DriftDepthMost });
            Func<Map, Vector3> read = m =>
            {
                RM_IgnitionMapComponent comp = RM_IgnitionMapComponent.Of(m);
                if (comp == null || comp.S == null || !comp.S.WindEnabled) return Vector3.zero;
                WindSample w = comp.WeatherWind;
                if (w.IsCalm) return Vector3.zero;
                return new Vector3((float)w.Vx, (float)(w.Strength / 4.0), (float)w.Vy);
            };
            wind.Invoke(null, new object[] { AshProvider, read });
        }

        /// <summary>Moving Dunes' eligibility, kept for ash (plan.md §Scope: "Keep the existing sand eligibility rules"): a
        /// loose, wild, unclaimed item: not stored, not in the home area, not forbidden or reserved by the player.</summary>
        public static bool IsCandidate(Thing t, Map map) =>
            AshAvailable && (bool)candidate.Invoke(null, new object[] { t, map, 0f });

        /// <summary>Bury `things` under ash at `cell`: an ash cache (merging with one already there), the sand grid untouched.</summary>
        public static bool BuryAsh(IntVec3 cell, Map map, List<Thing> things)
        {
            if (!AshAvailable || things == null || things.Count == 0) return false;
            RegisterAsh();
            return buryUnder.Invoke(null, new object[] { cell, map, things, -1f, AshProvider }) != null;
        }

        /// <summary>Open the ash cache on a cell now (its things drop back as themselves): a sweep cleared the ash.</summary>
        public static void RevealAshAt(IntVec3 cell, Map map)
        {
            Thing cache = AshCacheAt(cell, map);
            if (cache == null) return;
            if (reveal == null) reveal = cache.GetType().GetMethod("Reveal", BindingFlags.Public | BindingFlags.Instance, null, Type.EmptyTypes, null);
            reveal?.Invoke(cache, null);
        }

        private static MethodInfo reveal;

        /// <summary>The ash cache on a cell, or null.</summary>
        public static Thing AshCacheAt(IntVec3 cell, Map map) =>
            AshAvailable ? cacheAt.Invoke(null, new object[] { cell, map, AshProvider }) as Thing : null;
    }
}
