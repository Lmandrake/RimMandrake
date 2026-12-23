using System;
using System.Collections.Generic;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI.Group;

namespace RimMandrake.Utinni.PyrelandsMechanics
{
    /// <summary>
    /// The fruit defence drives a colonist off; it never kills one (review 021, N6: a spike blow stabbed a colonist to
    /// death 700 ticks into a drive). Every blow a party member lands on the colonist it is driving off becomes a blunt
    /// blow of at most MaxBlow on an arm or a leg, never enough to destroy the part, and no blow lands at all once the
    /// colonist carries MaxInjuryTotal of injuries. The drive still ends as before: the colonist leaves the fruit
    /// alone, leaves the scar, or goes down from pain.
    /// </summary>
    [StaticConstructorOnStartup]
    internal static class FruitDriveGuard
    {
        public const float MaxBlow = 6f;
        public const float MaxInjuryTotal = 45f;

        internal static int softened;
        internal static int withheld;

        private static readonly List<BodyPartRecord> tmpParts = new List<BodyPartRecord>();

        static FruitDriveGuard()
        {
            try
            {
                new Harmony("mandrake.rut.pyrelandsmechanics").Patch(
                    AccessTools.Method(typeof(Pawn), nameof(Pawn.PreApplyDamage)),
                    prefix: new HarmonyMethod(typeof(FruitDriveGuard), nameof(Prefix)));
            }
            catch (Exception e)
            {
                Log.Error("[Deep Desert Tribes] the fruit defence's non-lethal guard could not be set: " + e);
            }
        }

        internal static bool Prefix(Pawn __instance, ref DamageInfo dinfo, ref bool absorbed)
        {
            Pawn by = dinfo.Instigator as Pawn;
            if (by == null || by == __instance || dinfo.Def == null || !dinfo.Def.harmsHealth) return true;
            if (__instance.Faction != Faction.OfPlayer || by.Faction == Faction.OfPlayer) return true;
            LordJob_RUT_FireRite job = by.GetLord()?.LordJob as LordJob_RUT_FireRite;
            if (job == null || !job.IsDrivingOrJustStopped(__instance)) return true;

            BodyPartRecord part = InjuryTotal(__instance) >= MaxInjuryTotal ? null : LimbFor(__instance);
            float amount = part == null ? 0f : Mathf.Min(Mathf.Min(dinfo.Amount, MaxBlow), __instance.health.hediffSet.GetPartHealth(part) - 2f);
            if (amount < 1f)
            {
                withheld++;
                // Beaten enough (the injury cap, or no limb left that can take a blow): the drive ends. A blow too
                // feeble to land by itself is only a shove and spares nobody.
                if (dinfo.Amount >= 1f && job.IsDriving(__instance)) job.NoteBlowWithheld(__instance);
                absorbed = true;   // a shove: nothing lands
                return false;
            }
            softened++;
            dinfo.Def = DamageDefOf.Blunt;
            dinfo.SetAmount(amount);
            dinfo.SetHitPart(part);
            dinfo.SetAllowDamagePropagation(false);
            return true;
        }

        private static float InjuryTotal(Pawn p)
        {
            float sum = 0f;
            List<Hediff> hediffs = p.health.hediffSet.hediffs;
            for (int i = 0; i < hediffs.Count; i++)
            {
                if (hediffs[i] is Hediff_Injury) sum += hediffs[i].Severity;
            }
            return sum;
        }

        /// <summary>An outer part of an arm or a leg with health to spare: never the torso, the neck, the head or
        /// anything on the head.</summary>
        private static BodyPartRecord LimbFor(Pawn p)
        {
            tmpParts.Clear();
            foreach (BodyPartRecord r in p.health.hediffSet.GetNotMissingParts(BodyPartHeight.Undefined, BodyPartDepth.Outside))
            {
                if (r.parent == null || r.coverageAbs <= 0f || OnHeadOrNeck(r)) continue;
                if (p.health.hediffSet.GetPartHealth(r) < 3f) continue;
                tmpParts.Add(r);
            }
            if (tmpParts.Count == 0) return null;
            BodyPartRecord pick = tmpParts.RandomElementByWeight(r => r.coverageAbs);
            tmpParts.Clear();
            return pick;
        }

        private static bool OnHeadOrNeck(BodyPartRecord r)
        {
            for (BodyPartRecord c = r; c != null; c = c.parent)
            {
                if (c.def == BodyPartDefOf.Head || c.def.defName == "Neck") return true;
            }
            return false;
        }

        /// <summary>A blunt melee verb of this pawn: its weapon's if it has one (the club head), else its own (the fist).</summary>
        internal static Verb BluntVerb(Pawn p)
        {
            List<VerbEntry> list = p?.meleeVerbs?.GetUpdatedAvailableVerbsList(false);
            if (list == null) return null;
            Verb own = null;
            for (int i = 0; i < list.Count; i++)
            {
                Verb v = list[i].verb;
                if (v == null || !v.IsMeleeAttack || !v.IsStillUsableBy(p) || v.GetDamageDef() != DamageDefOf.Blunt) continue;
                if (v.EquipmentSource != null) return v;
                if (own == null) own = v;
            }
            return own;
        }
    }
}
