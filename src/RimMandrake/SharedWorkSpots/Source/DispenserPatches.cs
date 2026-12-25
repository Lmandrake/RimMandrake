using System.Collections.Generic;
using System.Reflection;
using HarmonyLib;
using RimWorld;
using Verse;
using Verse.AI;

namespace SharedWorkSpots
{
    /// <summary>
    /// Bar 2 for nutrient paste dispensers whose spot is shared, with the switch on (findings F2, F4, F5, F6).
    /// Vanilla lets any number of colonists take paste at once and reserves nothing for it, so an eater would come
    /// and stand on the shared spot beside the colonist working the bench there. The rule: food comes first.
    /// - Taking paste is never refused. While the eater walks nothing is held and the bench keeps working (F7, F8).
    ///   When a paste job (eat, feed a patient or a baby, take food to a prisoner) is a few steps from the spot along
    ///   its path (F10: not through walls), it holds the dispenser until the meal is in hand, so nobody starts NEW
    ///   work at a bench on that spot meanwhile, and whoever works such a bench steps a couple of cells aside
    ///   (StepAside). Once the last eater holding it has the meal, they take the same bill back, with the work
    ///   already done on it kept. A player order on the bench meanwhile shows greyed with the reason (F9).
    /// - Only to spare that worker: when someone is working a bench on the spot, the food search first looks for
    ///   other food at least as good as paste; if there is none, paste it is.
    /// Anything else on the cell (a colonist asleep on the stool, a passer-by) is vanilla: the eater stands beside it.
    /// A dispenser whose spot is its own is untouched.
    /// </summary>
    public static class DispenserRule
    {
        public static bool IsSharedDispenser(Thing t, out Building_NutrientPasteDispenser d)
        {
            d = t as Building_NutrientPasteDispenser;
            if (d == null || !SharedWorkSpotsMod.Enabled || !d.Spawned) return false;
            return SpotRegistry.For(d.Map).PartnersOf(d) != null;
        }

        private static readonly List<ReservationManager.Reservation> tmp = new List<ReservationManager.Reservation>();

        /// <summary>Reservations by pawns other than asker on a building (not a dispenser) that shares this dispenser's spot.</summary>
        private static void WorkersAt(Building_NutrientPasteDispenser d, Pawn asker, List<ReservationManager.Reservation> into)
        {
            into.Clear();
            List<Building> partners = SpotRegistry.For(d.Map).PartnersOf(d);
            if (partners == null) return;
            ReservationManager rm = d.Map.reservationManager;
            List<ReservationManager.Reservation> all = rm.ReservationsReadOnly;
            for (int i = 0; i < all.Count; i++)
            {
                ReservationManager.Reservation r = all[i];
                if (r.Claimant == asker || r.Claimant == null || !r.Claimant.Spawned || r.Job == null) continue;
                if (!(r.Target.Thing is Building b) || b is Building_NutrientPasteDispenser || !partners.Contains(b)) continue;
                if (asker != null && rm.FirstRespectedReserver(b, asker) == null) continue;
                into.Add(r);
            }
        }

        /// <summary>True when someone other than asker holds a bench (or other building) on this dispenser's spot.</summary>
        public static bool SpotWorked(Building_NutrientPasteDispenser d, Pawn asker)
        {
            WorkersAt(d, asker, tmp);
            bool any = tmp.Count > 0;
            tmp.Clear();
            return any;
        }

        /// <summary>Who holds a building on this dispenser's spot (other than the eater), as a fresh list.</summary>
        public static List<ReservationManager.Reservation> Workers(Building_NutrientPasteDispenser d, Pawn eater)
        {
            WorkersAt(d, eater, tmp);
            var list = new List<ReservationManager.Reservation>(tmp);
            tmp.Clear();
            return list;
        }

        /// <summary>True when a pawn other than except holds this dispenser for a meal (another eater on the way).
        /// N4 (0.3.9): only paste jobs count; someone repairing the dispenser is not an eater.</summary>
        public static bool HeldByOther(Building_NutrientPasteDispenser d, Pawn except)
        {
            if (d.Map == null) return false;
            List<ReservationManager.Reservation> all = d.Map.reservationManager.ReservationsReadOnly;
            for (int i = 0; i < all.Count; i++)
            {
                ReservationManager.Reservation r = all[i];
                if (r.Target.Thing == d && r.Claimant != except && r.Claimant != null && r.Claimant.Spawned && IsEaterJob(r.Job)) return true;
            }
            return false;
        }

        /// <summary>Path steps left to the spot at which an eater claims the dispenser and the worker steps aside.</summary>
        public const int EaterNearNodes = 6;

        /// <summary>The eater is about to arrive: on the spot or next to it, or walking to it with few steps left.</summary>
        public static bool EaterNear(Pawn eater, IntVec3 spot)
        {
            IntVec3 pos = eater.Position;
            if (pos.DistanceToSquared(spot) <= 2) return true;
            Pawn_PathFollower pf = eater.pather;
            if (pf == null || !pf.Moving) return false;
            PawnPath path = pf.curPath;
            return path != null && path.Found && path.NodesLeftCount <= EaterNearNodes && path.LastNode == spot;
        }

        /// <summary>A job that takes paste from a dispenser (eat, feed a patient or a baby, take food to a prisoner).</summary>
        public static bool IsEaterJob(Job job)
        {
            System.Type t = job?.def?.driverClass;
            return t != null && (typeof(JobDriver_Ingest).IsAssignableFrom(t) || typeof(JobDriver_FoodFeedPatient).IsAssignableFrom(t)
                || typeof(JobDriver_FoodDeliver).IsAssignableFrom(t) || typeof(JobDriver_Feed).IsAssignableFrom(t));
        }

        /// <summary>The eater is at hand: hold the dispenser (never refused, F5/F6) and clear the spot for them.</summary>
        public static void Claim(Building_NutrientPasteDispenser d, Pawn eater, Job job)
        {
            if (d == null || !d.Spawned || eater == null || job == null) return;
            if (!d.Map.reservationManager.ReservedBy(d, eater, job)) eater.Reserve(d, job, 1, -1, null, false, true);
            StepAside.ClearFor(d, eater);
        }

        /// <summary>The first pawn other than asker that holds a paste dispenser sharing this building's spot.</summary>
        public static Pawn EaterHolding(Building b, Pawn asker)
        {
            if (b?.Map == null) return null;
            List<Building> partners = SpotRegistry.For(b.Map).PartnersOf(b);
            if (partners == null) return null;
            List<ReservationManager.Reservation> all = b.Map.reservationManager.ReservationsReadOnly;
            for (int i = 0; i < all.Count; i++)
            {
                ReservationManager.Reservation r = all[i];
                if (r.Claimant != asker && r.Claimant != null && r.Claimant.Spawned && IsEaterJob(r.Job)
                    && r.Target.Thing is Building_NutrientPasteDispenser d && partners.Contains(d))
                    return r.Claimant;
            }
            return null;
        }

        /// <summary>Releases this pawn's hold on a shared dispenser for its current job, if it has one.</summary>
        public static void ReleaseHold(Pawn pawn)
        {
            if (pawn?.Map == null || pawn.CurJob == null) return;
            ReservationManager rm = pawn.Map.reservationManager;
            List<ReservationManager.Reservation> all = rm.ReservationsReadOnly;
            for (int i = all.Count - 1; i >= 0; i--)
            {
                ReservationManager.Reservation r = all[i];
                if (r.Claimant == pawn && r.Job == pawn.CurJob && r.Target.Thing is Building_NutrientPasteDispenser d)
                {
                    rm.Release(d, pawn, pawn.CurJob);
                    StepAside.Resume(d, pawn);
                    return;
                }
            }
        }
    }

    [HarmonyPatch]
    public static class Patch_DispenserJobsHoldTheSpot
    {
        public static IEnumerable<MethodBase> TargetMethods()
        {
            yield return AccessTools.Method(typeof(JobDriver_Ingest), nameof(JobDriver.TryMakePreToilReservations));
            yield return AccessTools.Method(typeof(JobDriver_FoodFeedPatient), nameof(JobDriver.TryMakePreToilReservations));
            yield return AccessTools.Method(typeof(JobDriver_FoodDeliver), nameof(JobDriver.TryMakePreToilReservations));
            yield return AccessTools.Method(typeof(JobDriver_Feed), nameof(JobDriver.TryMakePreToilReservations));
        }

        public static void Postfix(JobDriver __instance, bool __result)
        {
            if (!__result) return;
            Job job = __instance.job;
            Pawn pawn = __instance.pawn;
            if (job == null || pawn == null || pawn.Faction == null) return;
            if (!DispenserRule.IsSharedDispenser(job.targetA.Thing, out Building_NutrientPasteDispenser d)) return;
            // 0.3.5 (F8, F10): nothing is held while the eater walks; the bench keeps working. When the eater is a few
            // steps from the spot along their own path (not through walls), they hold the dispenser and whoever works
            // the bench there steps aside. Checked every tick of the eater's job; cheap, and only until it fires.
            IntVec3 spot = d.InteractionCell;
            bool done = false;
            __instance.AddEndCondition(() =>
            {
                // L6 (0.3.8): with the switch turned off meanwhile, nothing is held and nobody is moved.
                if (!done && SharedWorkSpotsMod.Enabled && pawn.Spawned && job.targetA.Thing == d && DispenserRule.EaterNear(pawn, spot))
                {
                    done = true;
                    DispenserRule.Claim(d, pawn, job);
                }
                return JobCondition.Ongoing;
            });
            // The eater's job ended before the meal was taken (drafted, downed, food gone): give the bench back.
            __instance.AddFinishAction(c => StepAside.Resume(d, pawn));
        }
    }

    /// <summary>The meal is in hand: let go of the dispenser so the bench on its spot is free again.</summary>
    [HarmonyPatch(typeof(Toils_Ingest), nameof(Toils_Ingest.TakeMealFromDispenser))]
    public static class Patch_ReleaseDispenserWhenMealTaken
    {
        public static void Postfix(Toil __result)
        {
            if (__result == null) return;
            Toil toil = __result;
            // Fallback for an eater whose job was loaded from a save (the per-tick check above is not saved):
            // clear the spot as they arrive.
            toil.AddPreInitAction(() =>
            {
                Pawn a = toil.actor;
                if (a?.CurJob != null && DispenserRule.IsSharedDispenser(a.CurJob.targetA.Thing, out Building_NutrientPasteDispenser d))
                    DispenserRule.Claim(d, a, a.CurJob);
            });
            toil.AddFinishAction(() => DispenserRule.ReleaseHold(toil.actor));
        }
    }

    /// <summary>
    /// When someone is working a bench on a shared dispenser's spot, the food search looks once more without
    /// dispensers and takes that food only if it is at least as good as paste. Otherwise the dispenser stands, and
    /// the paste job will take the spot (see DispenserRule). So nobody ends up hungrier or on worse food than vanilla.
    /// </summary>
    [HarmonyPatch(typeof(FoodUtility), nameof(FoodUtility.BestFoodSourceOnMap))]
    public static class Patch_FoodSearchSparesTheWorker
    {
        private static bool again;

        public static void Postfix(ref Thing __result, ref ThingDef foodDef, Pawn getter, Pawn eater, bool desperate,
            FoodPreferability maxPref, bool allowPlant, bool allowDrug, bool allowCorpse, bool allowDispenserEmpty,
            bool allowForbidden, bool allowSociallyImproper, bool allowHarvest, bool forceScanWholeMap, bool ignoreReservations,
            bool calculateWantedStackCount, FoodPreferability minPrefOverride, float? minNutrition, bool allowVenerated)
        {
            if (again || __result == null || getter == null || !getter.Spawned) return;
            if (!DispenserRule.IsSharedDispenser(__result, out Building_NutrientPasteDispenser d)) return;
            if (!DispenserRule.SpotWorked(d, getter)) return;
            Thing other;
            ThingDef otherDef;
            again = true;
            try
            {
                other = FoodUtility.BestFoodSourceOnMap(getter, eater, desperate, out otherDef, maxPref, allowPlant, allowDrug, allowCorpse,
                    false, allowDispenserEmpty, allowForbidden, allowSociallyImproper, allowHarvest, forceScanWholeMap, ignoreReservations,
                    calculateWantedStackCount, minPrefOverride, minNutrition, allowVenerated);
            }
            finally
            {
                again = false;
            }
            // F4: raw food (often the dispenser's own hopper) is not "other food"; vanilla would have given paste.
            if (other != null && otherDef?.ingestible != null && otherDef.ingestible.preferability >= FoodPreferability.MealAwful)
            {
                __result = other;
                foodDef = otherDef;
            }
        }
    }
}
