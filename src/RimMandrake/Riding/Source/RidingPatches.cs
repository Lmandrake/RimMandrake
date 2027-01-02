using System;
using System.Collections.Generic;
using System.Linq.Expressions;
using System.Reflection;
using GiddyUp;
using GiddyUp.Jobs;
using HarmonyLib;
using RimWorld;
using RimWorld.Planet;
using UnityEngine;
using Verse;
using Verse.AI;
using Gu = GiddyUp.ModSettings_GiddyUp;

namespace RimMandrake.Riding
{
    [StaticConstructorOnStartup]
    public static class RidingPatches
    {
        private const string HarmonyId = "mandrake.rm.riding", LogTag = "[RimMandrake Riding]";
        private const float PawnLayerAltitude = 23f * 0.36585367f, NodeUnit = 0.03658537f / 100f;
        private static readonly string[] GuFields = { "battleMountsEnabled", "saddleUpEnabled", "mechanoidsEnabled",
            "giveCaravanSpeed", "noMountedHunting", "disregardAnimalCarryingCapacity", "minAutoMountDistance", "enemyMountChance", "enemyMountChancePreInd" };
        private static readonly object[] origVals = new object[GuFields.Length];
        private static readonly Dictionary<JobDef, bool> origAllowedJobs = new Dictionary<JobDef, bool>();
        private static readonly Dictionary<string, float> origOffsets = new Dictionary<string, float>(), fixedOffsets = new Dictionary<string, float>();
        private static readonly Dictionary<int, int> lastActiveTick = new Dictionary<int, int>();
        private static readonly AccessTools.FieldRef<JobDriver_Mounted, bool> driverInterrupted = AccessTools.FieldRefAccess<JobDriver_Mounted, bool>("_interrupted");
        private static bool snapshotted, offsetsComputed;
        private static Dictionary<JobDef, bool> guAllowedJobs;
        private static Func<Pawn, int> sdfPushSubPawn;
        private static Action sdfPopSubPawn;
        private static Func<Pawn, float?> twPack;
        private static Func<PawnRenderNode, Pawn> nodeToRider;
        [ThreadStatic] private static Pawn bypassCompressionFor;

        static RidingPatches()
        {
            BindDelegates();
            for (int i = 0; i < GuFields.Length; i++) origVals[i] = AccessTools.Field(typeof(Gu), GuFields[i])?.GetValue(null);
            if (guAllowedJobs != null) foreach (var kv in guAllowedJobs) origAllowedJobs[kv.Key] = kv.Value;
            snapshotted = true;
            InstallHarmony();
            ApplyToGiddyUp();
            Log.Message($"{LogTag} active (SDF={sdfPushSubPawn != null}, TrueWeight={twPack != null}, fixedOffsets={fixedOffsets.Count}).");
        }
        private static void BindDelegates()
        {
            var band = AccessTools.TypeByName("RimMandrake.SouthDrawsFront.Band");
            if (band != null && AccessTools.Method(band, "PushSubPawn", new[] { typeof(Pawn) }) is MethodInfo pm
                && AccessTools.Method(band, "PopSubPawn", Type.EmptyTypes) is MethodInfo pop)
            { sdfPushSubPawn = (Func<Pawn, int>)Delegate.CreateDelegate(typeof(Func<Pawn, int>), pm); sdfPopSubPawn = (Action)Delegate.CreateDelegate(typeof(Action), pop); }
            var bodies = AccessTools.TypeByName("RimMandrake.TrueWeight.RM_Bodies");
            if (bodies != null && AccessTools.Method(bodies, "Pack", new[] { typeof(Pawn) }) is MethodInfo pk)
                twPack = (Func<Pawn, float?>)Delegate.CreateDelegate(typeof(Func<Pawn, float?>), pk);
            var nodeType = AccessTools.TypeByName("GiddyUpCore.Core.MountedRiderRenderNode");
            if (nodeType != null)
            {
                var n = Expression.Parameter(typeof(PawnRenderNode), "n");
                var cast = Expression.TypeAs(n, nodeType);
                nodeToRider = Expression.Lambda<Func<PawnRenderNode, Pawn>>(Expression.Condition(
                    Expression.Equal(cast, Expression.Constant(null, nodeType)), Expression.Constant(null, typeof(Pawn)),
                    Expression.Property(Expression.Property(cast, "AnimalData"), nameof(ExtendedPawnData.Rider))), n).Compile();
            }
            guAllowedJobs = AccessTools.Field(typeof(JobDriver_Mounted), "AllowedJobs")?.GetValue(null) as Dictionary<JobDef, bool>;
        }
        public static void ApplyToGiddyUp()
        {
            if (!snapshotted) return;
            for (int i = 0; i < GuFields.Length; i++) AccessTools.Field(typeof(Gu), GuFields[i])?.SetValue(null, origVals[i]);
            if (guAllowedJobs != null) { guAllowedJobs.Clear(); foreach (var kv in origAllowedJobs) guAllowedJobs[kv.Key] = kv.Value; }
            if (Gu.offsetCache != null) foreach (var kv in origOffsets) Gu.offsetCache[kv.Key] = kv.Value;
            if (!RidingSettings.enabled) return;
            Gu.giveCaravanSpeed = false;
            if (RidingSettings.noCombatMounts)
            { Gu.battleMountsEnabled = Gu.saddleUpEnabled = Gu.mechanoidsEnabled = false; Gu.noMountedHunting = true; Gu.enemyMountChance = Gu.enemyMountChancePreInd = 0; }
            if (RidingSettings.fasterTripsOnly) Gu.minAutoMountDistance = RidingSettings.minTripDistance;
            if (RidingSettings.enforceTrueWeight) Gu.disregardAnimalCarryingCapacity = false;
            if (guAllowedJobs != null && (RidingSettings.noCombatMounts || RidingSettings.noWorkFromSaddle))
            {
                var names = new Dictionary<string, bool>(); var byName = new Dictionary<string, JobDef>();
                foreach (var kv in guAllowedJobs) { names[kv.Key.defName] = kv.Value; byName[kv.Key.defName] = kv.Key; }
                RidingKernel.FilterAllowedJobs(names, RidingSettings.noCombatMounts, RidingSettings.noWorkFromSaddle);
                guAllowedJobs.Clear();
                foreach (var kv in names) guAllowedJobs[byName[kv.Key]] = kv.Value;
            }
            if (RidingSettings.fixRiderLayers && Gu.offsetCache != null) RefreshBrokenOffsets();
        }
        private static void RefreshBrokenOffsets()
        {
            if (!offsetsComputed)
            {
                offsetsComputed = true;
                foreach (PawnKindDef pk in DefDatabase<PawnKindDef>.AllDefsListForReading)
                {
                    if (pk.race == null || pk.lifeStages == null) continue;
                    for (int i = 0; i < pk.lifeStages.Count; i++)
                    {
                        string key = TextureUtility.FormatKey(pk, i);
                        if (!Gu.offsetCache.TryGetValue(key, out float cur) || cur >= 0f) continue;
                        float? upd = TextureUtility.SetDrawOffset(pk.lifeStages[i]);
                        if (upd.HasValue && upd.Value > cur) { origOffsets[key] = cur; fixedOffsets[key] = upd.Value; }
                    }
                }
            }
            foreach (var kv in fixedOffsets) Gu.offsetCache[kv.Key] = kv.Value;
        }
        private static void InstallHarmony()
        {
            var h = new Harmony(HarmonyId);
            void P(MethodBase m, string pre = null, string post = null, string fin = null)
            {
                if (m == null) { Log.Warning(LogTag + " missing target for " + (pre ?? post ?? fin)); return; }
                h.Patch(m, pre != null ? new HarmonyMethod(typeof(RidingPatches), pre) : null,
                    post != null ? new HarmonyMethod(typeof(RidingPatches), post) : null,
                    finalizer: fin != null ? new HarmonyMethod(typeof(RidingPatches), fin) : null);
            }
            void M(Type t, string n, string pre = null, string post = null, string fin = null) => P(t != null ? AccessTools.Method(t, n) : null, pre, post, fin);
            M(typeof(MountUtility), nameof(MountUtility.GenerateMounts), pre: nameof(GenerateMountsPrefix));
            M(typeof(JobDriver_Mounted), "TryAttackEnemy", pre: nameof(TryAttackEnemyPrefix));
            M(typeof(MountUtility), nameof(MountUtility.GoMount), pre: nameof(GoMountPrefix));
            M(typeof(MountUtility), nameof(MountUtility.Dismount), pre: nameof(DismountPrefix));
            M(typeof(MountUtility), nameof(MountUtility.TryAutoMount), pre: nameof(TryAutoMountPrefix));
            M(typeof(MountUtility), "GetBestAnimal", post: nameof(GetBestAnimalPostfix));
            M(typeof(JobDriver_Mounted), "RiderShouldDismount", pre: nameof(RiderShouldDismountPrefix));
            P(AccessTools.PropertySetter(typeof(Pawn_DraftController), nameof(Pawn_DraftController.Drafted)), post: nameof(DraftedPostfix));
            M(typeof(Pawn), nameof(Pawn.PostApplyDamage), post: nameof(PostApplyDamagePostfix));
            M(typeof(IsMountableUtility), nameof(IsMountableUtility.IsTooHeavy), pre: nameof(IsTooHeavyPrefix));
            M(typeof(IsMountableUtility), nameof(IsMountableUtility.IsInPoorCondition), post: nameof(IsInPoorConditionPostfix));
            M(typeof(AnimalPenUtility), nameof(AnimalPenUtility.GetPenAnimalShouldBeTakenTo), pre: nameof(GetPenPrefix));
            M(typeof(TextureUtility), "GetBackHeight", pre: nameof(GetBackHeightPrefix));
            M(AccessTools.TypeByName("GiddyUpCore.Core.MountedRiderRenderNodeWorker"), "PostDraw", pre: nameof(RiderPostDrawPrefix), fin: nameof(RiderPostDrawFinalizer));
            M(AccessTools.TypeByName("GiddyUpCore.Core.MountedRiderRenderLayerCompression"), "TryGetCompressedAltitude", pre: nameof(TryGetCompressedAltitudePrefix));
        }
        private static void ForceDismount(Pawn rider)
        {
            if (rider == null || !rider.IsMounted()) return;
            lastActiveTick.Remove(rider.thingIDNumber); ExtendedPawnData data = rider.GetExtendedPawnData();
            if (data.Mount != null) rider.InvoluntaryDismount(data.Mount, data);
        }
        private static bool GenerateMountsPrefix(IncidentParms parms, ref bool __result)
        {
            if (!RidingSettings.enabled || !RidingSettings.noCombatMounts || parms?.faction == null || !parms.faction.HostileTo(Faction.OfPlayer)) return true;
            __result = false; return false;
        }
        private static bool TryAttackEnemyPrefix() => !(RidingSettings.enabled && RidingSettings.noCombatMounts);
        private static bool GoMountPrefix(Pawn rider, Pawn animal, ThinkResult? thinkResult, ref ThinkResult? __result)
        {
            if (!RidingSettings.enabled || rider == null) return true;
            Pawn target = animal ?? rider.GetExtendedPawnData().ReservedMount;
            bool blocked = (RidingSettings.noCombatMounts && (rider.Drafted || rider.Dead || rider.Downed || (rider.Faction != null && rider.Faction.HostileTo(Faction.OfPlayer))))
                || (target != null && ((RidingSettings.enforceFitness && target.IsInPoorCondition()) || (RidingSettings.enforceTrueWeight && rider.IsTooHeavy(target))));
            if (!blocked) return true;
            __result = thinkResult; return false;
        }
        private static void DismountPrefix(Pawn rider, ref bool ropeIfNeeded) { if (rider != null) lastActiveTick.Remove(rider.thingIDNumber); if (RidingSettings.enabled) ropeIfNeeded = false; }
        private static void DraftedPostfix(Pawn_DraftController __instance) { if (RidingSettings.enabled && RidingSettings.noCombatMounts && __instance.Drafted) ForceDismount(__instance.pawn); }
        private static void PostApplyDamagePostfix(Pawn __instance, DamageInfo dinfo, float totalDamageDealt)
        {
            if (!RidingSettings.enabled || !RidingSettings.noCombatMounts || __instance == null || (totalDamageDealt <= 0f && dinfo.Instigator == null)) return;
            if (__instance.IsMounted()) ForceDismount(__instance);
            else if (__instance.RaceProps?.Animal == true && __instance.GetExtendedPawnData().Rider is Pawn r) ForceDismount(r);
        }
        private static bool TryAutoMountPrefix(Pawn pawn, ref ThinkResult thinkResult)
        {
            if (!RidingSettings.enabled || thinkResult.Job?.def == null) return true;
            string name = thinkResult.Job.def.defName;
            return !(RidingSettings.noCombatMounts && RidingKernel.IsCombatJob(name))
                && !(RidingSettings.noWorkFromSaddle && RidingKernel.IsHaulJob(name) && thinkResult.Job.targetA.IsValid && pawn.Position.DistanceTo(thinkResult.Job.targetA.Cell) <= RidingSettings.minTripDistance);
        }
        private static void GetBestAnimalPostfix(Pawn pawn, ref Pawn bestAnimal, IntVec3 firstTarget, float pawnTargetDistance, ref bool __result)
        {
            if (!__result || bestAnimal == null || !RidingSettings.enabled || !RidingSettings.fasterTripsOnly) return;
            float ride = StatPart_Riding.GetRidingSpeed(bestAnimal.GetStatValue(StatDefOf.MoveSpeed), bestAnimal, pawn.skills);
            if (!RidingKernel.ShouldMountForTrip(pawn.GetStatValue(StatDefOf.MoveSpeed), ride, pawnTargetDistance,
                pawn.Position.DistanceTo(bestAnimal.Position), bestAnimal.Position.DistanceTo(firstTarget), RidingSettings.mountOverheadSeconds))
            { bestAnimal = null; __result = false; }
        }
        private static void RiderShouldDismountPrefix(JobDriver_Mounted __instance)
        {
            if (!RidingSettings.enabled || __instance?.Rider == null || __instance.pawn == null || !__instance.Rider.Spawned) return;
            Pawn rider = __instance.Rider, mount = __instance.pawn;
            string jobName = rider.CurJobDef?.defName;
            if (RidingSettings.noWorkFromSaddle && rider.carryTracker?.CarriedThing != null) { driverInterrupted(__instance) = true; return; }
            if (RidingSettings.noCombatMounts && RidingKernel.ShouldDismountForCombat(rider.Drafted,
                RidingKernel.IsCombatJob(jobName) || (rider.TargetCurrentlyAimingAt.IsValid && rider.TargetCurrentlyAimingAt.Thing?.HostileTo(rider) == true), false))
            { driverInterrupted(__instance) = true; return; }
            int now = Find.TickManager.TicksGame;
            if (now % 15 != 0) return;
            if ((RidingSettings.enforceFitness && IsUnfitNow(mount)) || (RidingSettings.noCombatMounts && HasHostileInRange(rider, RidingSettings.enemyDismountRange)))
            { driverInterrupted(__instance) = true; return; }
            DutyDef duty = rider.mindState?.duty?.def;
            bool inCaravan = rider.IsFormingCaravan() || duty == DutyDefOf.TravelOrWait || duty == DutyDefOf.TravelOrLeave
                || duty == DutyDefOf.PrepareCaravan_GatherAnimals || duty == DutyDefOf.PrepareCaravan_GatherDownedPawns
                || (rider.Map != null && rider.Position.CloseToEdge(rider.Map, 12));
            bool moving = rider.pather?.MovingNow == true;
            if (!lastActiveTick.TryGetValue(rider.thingIDNumber, out int active) || active > now || RidingKernel.IsActiveTravel(jobName, moving, inCaravan))
                lastActiveTick[rider.thingIDNumber] = active = now;
            float dist = rider.pather != null && rider.pather.Destination.IsValid ? rider.Position.DistanceTo(rider.pather.Destination.Cell) : 0f;
            if (RidingKernel.MustDismountForJob(jobName, false, moving, dist, RidingSettings.fasterTripsOnly ? now - active : 0, RidingSettings.dismountIdleSeconds * 60, inCaravan)
                && ((RidingSettings.noWorkFromSaddle && !RidingKernel.IsCombatJob(jobName)) || RidingKernel.IsIdleJob(jobName)))
                driverInterrupted(__instance) = true;
        }
        private static bool HasHostileInRange(Pawn rider, int range)
        {
            if (rider.Map == null || rider.Faction != Faction.OfPlayer) return false;
            var hostiles = rider.Map.attackTargetsCache.TargetsHostileToColony;
            if (hostiles.Count == 0) return false;
            int r2 = range * range;
            foreach (IAttackTarget t in hostiles)
                if (!t.ThreatDisabled(rider) && t.Thing is Thing th && th.Spawned && th.Position.DistanceToSquared(rider.Position) <= r2) return true;
            return false;
        }
        private static bool IsTooHeavyPrefix(Pawn rider, Pawn animal, ref bool __result)
        {
            if (!RidingSettings.enabled || !RidingSettings.enforceTrueWeight || rider == null || animal == null) return true;
            float available = (twPack?.Invoke(animal) ?? MassUtility.Capacity(animal)) - MassUtility.GearAndInventoryMass(animal);
            __result = RidingKernel.IsTooHeavy(rider.GetStatValue(StatDefOf.Mass) + MassUtility.GearAndInventoryMass(rider), available);
            return false;
        }
        private static void IsInPoorConditionPostfix(Pawn animal, ref bool __result) { if (!__result && RidingSettings.enabled && RidingSettings.enforceFitness && IsUnfitNow(animal)) __result = true; }
        private static bool IsUnfitNow(Pawn a) => a == null || RidingKernel.IsUnfitMount(
            a.Dead, a.Downed, a.InMentalState, a.Map != null && !a.Spawned, a.HasAttachment(ThingDefOf.Fire),
            a.health?.capacities?.GetLevel(PawnCapacityDefOf.Moving) ?? 1f, a.health?.hediffSet?.BleedRateTotal ?? 0f,
            a.health?.HasHediffsNeedingTend() ?? false, RidingSettings.minMountMovingPct);
        private static bool GetPenPrefix(Pawn roper, Pawn animal, ref string jobFailReason, bool forced, ref CompAnimalPenMarker __result)
        {
            if (!RidingSettings.enabled || animal == null) return true;
            bool protect = (animal.jobs?.curDriver is JobDriver_Mounted m && !m.IsParking && (!forced || roper != m.Rider))
                || animal.CurJobDef == ResourceBank.JobDefOf.WaitForRider || (animal.GetExtendedPawnData().ReservedBy is Pawn res && res.IsFormingCaravan());
            if (!protect) return true;
            jobFailReason = null; __result = null; return false;
        }
        private static bool GetBackHeightPrefix(Texture2D t, ref int __result)
        {
            if (!RidingSettings.enabled || !RidingSettings.fixRiderLayers || t == null) return true;
            int mid = t.width / 2;
            __result = RidingKernel.FindBackHeight(t.height, y => t.GetPixel(mid, y).a);
            return false;
        }
        private static void RiderPostDrawPrefix(PawnRenderNode node, ref Matrix4x4 matrix, out bool __state)
        {
            __state = false;
            if (!RidingSettings.enabled || !RidingSettings.fixRiderLayers || sdfPushSubPawn == null || nodeToRider == null) return;
            Pawn rider = nodeToRider(node);
            int mode = rider != null ? sdfPushSubPawn(rider) : 0;
            if (mode == 0) return;
            __state = true; bypassCompressionFor = rider;
            matrix.m13 = PawnLayerAltitude + RidingKernel.RiderBaseU(mode == 2) * NodeUnit;
        }
        private static void RiderPostDrawFinalizer(bool __state) { if (!__state) return; bypassCompressionFor = null; sdfPopSubPawn(); }
        private static bool TryGetCompressedAltitudePrefix(Pawn pawn, ref float altitude, ref bool __result)
        {
            if (bypassCompressionFor == null || bypassCompressionFor != pawn) return true;
            altitude = 0f; __result = false; return false;
        }
    }
}