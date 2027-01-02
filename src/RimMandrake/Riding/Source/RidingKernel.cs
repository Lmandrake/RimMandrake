using System;
using System.Collections.Generic;

namespace RimMandrake.Riding
{
    // Pure decision logic for RimMandrake Riding (no game types; compiled directly by Riding.SelfTest).
    public static class RidingKernel
    {
        private static readonly HashSet<string> TravelAndIdleJobs = new HashSet<string>
        {
            "Goto", "Follow", "FollowClose", "Flee", "FleeAndCower", "GotoSafeTemperature", "Dismount",
            "PrepareCaravan_CollectAnimals", "Wait", "Wait_MaintainPosture", "Wait_SafeTemperature",
            "Wait_Wander", "GotoWander", "Vomit", "ExtinguishSelf"
        };
        private static readonly HashSet<string> IdleJobs = new HashSet<string>
            { "Wait", "Wait_MaintainPosture", "Wait_SafeTemperature", "Wait_Wander", "GotoWander" };
        private static readonly HashSet<string> CombatJobs = new HashSet<string>
        {
            "AttackMelee", "AttackStatic", "Wait_Combat", "Hunt", "Ignite", "Arrest", "Capture", "Kidnap",
            "Steal", "UseArtifact", "UseVerbOnThing", "TMCastAbilityVerb", "TMCastAbilitySelf", "TMCastIdeoAbility", "VFEA_UseAbility"
        };

        public static bool IsJobAllowedMounted(string name) => !string.IsNullOrEmpty(name) && TravelAndIdleJobs.Contains(name);
        public static bool IsIdleJob(string name) => string.IsNullOrEmpty(name) || IdleJobs.Contains(name);
        public static bool IsCombatJob(string name) => !string.IsNullOrEmpty(name) && CombatJobs.Contains(name);
        public static bool IsHaulJob(string name) => !string.IsNullOrEmpty(name) && (name.StartsWith("Haul") || name.StartsWith("Unload"));
        public static bool ShouldDismountForCombat(bool drafted, bool attacking, bool enemyInRange) => drafted || attacking || enemyInRange;

        public static bool IsActiveTravel(string jobDefName, bool movingNow, bool inCaravanDuty)
            => inCaravanDuty || (!IsIdleJob(jobDefName) && (movingNow || IsJobAllowedMounted(jobDefName)));
        public static bool MustDismountForJob(string jobDefName, bool carryingThing, bool movingNow,
            float distToDest, int idleTicks, int maxIdleTicks, bool inCaravanDuty)
        {
            if (carryingThing) return true;
            if (!string.IsNullOrEmpty(jobDefName) && !TravelAndIdleJobs.Contains(jobDefName))
                return !movingNow || distToDest <= 3.5f;
            return !inCaravanDuty && IsIdleJob(jobDefName) && maxIdleTicks > 0 && idleTicks >= maxIdleTicks;
        }
        public static bool ShouldMountForTrip(float walkSpeed, float rideSpeed, float directDist,
            float distToAnimal, float distAnimalToTarget, float mountOverheadSeconds)
            => walkSpeed > 0f && rideSpeed > walkSpeed && directDist > 0f
               && distToAnimal / walkSpeed + mountOverheadSeconds + distAnimalToTarget / rideSpeed < directDist / walkSpeed;
        public static bool IsTooHeavy(float riderTotalKg, float availablePackKg) => availablePackKg <= 0f || riderTotalKg > availablePackKg;
        public static bool IsUnfitMount(bool dead, bool downed, bool mental, bool unspawnedOnMap,
            bool burning, float movingPct, float bleedRate, bool needsTend, float minMovingPct)
            => dead || downed || mental || unspawnedOnMap || burning || movingPct < minMovingPct || bleedRate > 0.1f || needsTend;

        // Wide mounts sit in WidePlace (<= 0.01995), below Along (-6..34 -> 0.0217..0.0749), so baseU=0 clears them.
        // Narrow mounts sit in Along (body u=0, overlay u=1), so baseU=6 puts rider layers -4..+28 at u=2..34.
        public static float RiderBaseU(bool mountIsWide) => mountIsWide ? 0f : 6f;

        // Top-down scan skips transparent belly/leg gaps that break GiddyUp's bottom-up GetBackHeight on wide quadrupeds.
        public static int FindBackHeight(int height, Func<int, float> alphaAt, float threshold = 0.8f)
        {
            for (int y = height - 1; y >= 0; y--) if (alphaAt(y) >= threshold) return y + 1;
            return 0;
        }

        public static void FilterAllowedJobs(Dictionary<string, bool> allowed, bool stripCombat, bool stripWork)
        {
            var drop = new List<string>();
            foreach (string name in allowed.Keys)
                if ((stripCombat && IsCombatJob(name)) || (stripWork && !IsJobAllowedMounted(name) && !IsCombatJob(name)))
                    drop.Add(name);
            foreach (string name in drop) allowed.Remove(name);
        }

        public static void RestoreAllowedJobs(Dictionary<string, bool> allowed, Dictionary<string, bool> snapshot)
        { allowed.Clear(); foreach (var kv in snapshot) allowed[kv.Key] = kv.Value; }
    }
}