using System;
using System.Collections.Generic;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI;

namespace RimMandrake.Stillsand
{
    // ════════════════════════════════════════════════════════════════════
    // The follower. A wild gaanok picks a party out walking (a humanlike, outdoors, more than shelterRadius cells
    // from any roofed cell or the player's home area), and trails it: it closes when farther than keepMax, backs
    // off when nearer than keepMin, and between the two it stands still facing them. It never starts a fight with
    // a standing, healthy pawn. It goes in only for the fallen: a downed pawn of the party's faction (vanilla
    // PredatorHunt, which finishes and eats) or a fresh corpse of it (vanilla Ingest). Once hurt, it keeps
    // keepMinHurt..keepMaxHurt cells for harmMemoryTicks (vanilla already makes it flee when shot: its
    // manhunterOnDamageChance is 0). Its own predation is cut to the fallen too, unless it is urgently hungry
    // (RM_GaanokPatches), and its hunger is slow (baseHungerRate 0.2): it lives on carrion and on the patient wait.
    // Switch: RM_ScopeAsk.GaanokFollows; off, the job giver gives nothing and the patch lets vanilla predation be.
    // ════════════════════════════════════════════════════════════════════
    public class RM_CompProperties_GaanokFollow : CompProperties
    {
        public float keepMin = 18f;
        public float keepMax = 28f;
        public float keepMinHurt = 40f;
        public float keepMaxHurt = 50f;
        public int harmMemoryTicks = 2500;
        public float shelterRadius = 15f;
        public float fallenRadius = 60f;
        public int partyMemoryTicks = 60000;
        public int jobExpiryTicks = 150;

        public RM_CompProperties_GaanokFollow() { compClass = typeof(RM_CompGaanokFollow); }
    }

    public class RM_CompGaanokFollow : ThingComp
    {
        public Pawn followed;
        public Faction partyFaction;
        public int partySeenTick = -999999;
        public string mode = "idle";
        public Thing fallenTarget;

        public RM_CompProperties_GaanokFollow Props => (RM_CompProperties_GaanokFollow)props;

        public void SetMode(string m) { mode = m; }

        public void Follow(Pawn p)
        {
            followed = p;
            if (p != null)
            {
                partyFaction = p.Faction;
                partySeenTick = Find.TickManager.TicksGame;
            }
        }

        public bool PartyRemembered => Find.TickManager.TicksGame - partySeenTick < Props.partyMemoryTicks;

        public override string CompInspectStringExtra()
        {
            if (!RM_ScopeAsk.GaanokFollows || followed == null || mode == "idle")
            {
                return null;
            }
            Pawn self = parent as Pawn;
            if (mode == "closing on the fallen")
            {
                return "It has stopped keeping its distance. It is walking in.";
            }
            if (self != null && followed.Spawned && followed.Map == self.Map)
            {
                return "It keeps " + followed.LabelShort + "'s pace, a long way back. It has not come closer.";
            }
            return null;
        }

        public override void PostExposeData()
        {
            base.PostExposeData();
            Scribe_References.Look(ref followed, "rmGaanokFollowed");
            Scribe_References.Look(ref partyFaction, "rmGaanokParty");
            Scribe_References.Look(ref fallenTarget, "rmGaanokFallen");
            Scribe_Values.Look(ref partySeenTick, "rmGaanokPartySeen", -999999);
            Scribe_Values.Look(ref mode, "rmGaanokMode", "idle");
        }
    }

    public static class RM_GaanokRules
    {
        public static bool NearShelter(Map map, IntVec3 cell, float radius)
        {
            Area home = map.areaManager?.Home;
            foreach (IntVec3 c in GenRadial.RadialCellsAround(cell, radius, true))
            {
                if (!c.InBounds(map))
                {
                    continue;
                }
                if (c.Roofed(map) || (home != null && home[c]))
                {
                    return true;
                }
            }
            return false;
        }

        /// <summary>A humanlike out walking: outdoors and away from shelter.</summary>
        public static bool IsParty(Pawn gaanok, Pawn p, float shelterRadius)
        {
            if (p == null || p == gaanok || !p.Spawned || p.Dead || p.Downed || p.Map != gaanok.Map || !p.RaceProps.Humanlike)
            {
                return false;
            }
            if (p.HostileTo(gaanok))
            {
                return false; // something already at war with it is not a party it can wait on
            }
            return !NearShelter(p.Map, p.Position, shelterRadius);
        }

        public static bool IsGaanok(Pawn p) => p?.TryGetComp<RM_CompGaanokFollow>() != null;
    }

    /// <summary>Inserted at Animal_PreMain (Defs/ThinkTreeDefs/RM_GaanokFollow.xml). Returns nothing for any
    /// animal without RM_CompGaanokFollow.</summary>
    public class RM_JobGiver_GaanokFollow : ThinkNode_JobGiver
    {
        protected override Job TryGiveJob(Pawn pawn)
        {
            RM_CompGaanokFollow comp = pawn.TryGetComp<RM_CompGaanokFollow>();
            if (comp == null)
            {
                return null;
            }
            if (!RM_ScopeAsk.GaanokFollows || pawn.Faction != null || pawn.Downed || pawn.InMentalState || pawn.Map == null)
            {
                comp.SetMode("idle");
                return null;
            }
            RM_CompProperties_GaanokFollow pr = comp.Props;

            // 1. The fallen of the party it followed.
            Need_Food food = pawn.needs?.food;
            if (comp.PartyRemembered && (food == null || food.CurLevelPercentage < 0.95f))
            {
                Thing fallen = FindFallen(pawn, comp);
                if (fallen != null)
                {
                    comp.fallenTarget = fallen;
                    comp.SetMode("closing on the fallen");
                    if (fallen is Pawn downed)
                    {
                        Job hunt = JobMaker.MakeJob(JobDefOf.PredatorHunt, downed);
                        hunt.killIncappedTarget = true;
                        return hunt;
                    }
                    Job eat = JobMaker.MakeJob(JobDefOf.Ingest, fallen);
                    eat.count = 1;
                    return eat;
                }
            }
            comp.fallenTarget = null;

            // 2. Its own needs come before the party.
            if (food != null && food.CurCategory >= HungerCategory.UrgentlyHungry)
            {
                comp.SetMode("feeding itself");
                return null;
            }
            Need_Rest rest = pawn.needs?.rest;
            if (rest != null && rest.CurCategory >= RestCategory.VeryTired)
            {
                comp.SetMode("resting");
                return null;
            }

            // 3. The party.
            Pawn target = comp.followed;
            if (!RM_GaanokRules.IsParty(pawn, target, pr.shelterRadius))
            {
                target = FindParty(pawn, pr.shelterRadius);
                comp.Follow(target);
            }
            else
            {
                comp.partySeenTick = Find.TickManager.TicksGame;
            }
            if (target == null)
            {
                comp.SetMode("idle");
                return null;
            }
            bool hurt = Find.TickManager.TicksGame - pawn.mindState.lastHarmTick < pr.harmMemoryTicks && pawn.mindState.lastHarmTick > 0;
            float min = hurt ? pr.keepMinHurt : pr.keepMin;
            float max = hurt ? pr.keepMaxHurt : pr.keepMax;
            float mid = (min + max) / 2f;
            float d = target.Position.DistanceTo(pawn.Position);
            if (d < min)
            {
                IntVec3 c = CellOnLine(pawn, target, mid);
                if (c.IsValid)
                {
                    comp.SetMode("backing off");
                    Job back = JobMaker.MakeJob(JobDefOf.Goto, c);
                    back.locomotionUrgency = LocomotionUrgency.Jog;
                    back.expiryInterval = pr.jobExpiryTicks;
                    back.checkOverrideOnExpire = true;
                    return back;
                }
            }
            else if (d > max)
            {
                IntVec3 c = CellOnLine(pawn, target, mid);
                if (c.IsValid)
                {
                    comp.SetMode("trailing");
                    Job go = JobMaker.MakeJob(JobDefOf.Goto, c);
                    go.locomotionUrgency = LocomotionUrgency.Walk;
                    go.expiryInterval = pr.jobExpiryTicks;
                    go.checkOverrideOnExpire = true;
                    return go;
                }
            }
            comp.SetMode("holding");
            Job wait = JobMaker.MakeJob(JobDefOf.Wait);
            wait.expiryInterval = 90;
            wait.checkOverrideOnExpire = true;
            IntVec3 delta = target.Position - pawn.Position;
            wait.overrideFacing = delta == IntVec3.Zero ? Rot4.South : Rot4.FromAngleFlat(delta.AngleFlat);
            return wait;
        }

        /// <summary>A standable, reachable cell at about `dist` from the target, on the target-to-gaanok line.</summary>
        private static IntVec3 CellOnLine(Pawn pawn, Pawn target, float dist)
        {
            Map map = pawn.Map;
            Vector3 dir = (pawn.Position - target.Position).ToVector3();
            if (dir.sqrMagnitude < 0.01f)
            {
                dir = new Vector3(1f, 0f, 0f);
            }
            dir.Normalize();
            for (float k = dist; k > 6f; k -= 4f)
            {
                IntVec3 ideal = (target.Position.ToVector3Shifted() + dir * k).ToIntVec3();
                ideal = new IntVec3(Mathf.Clamp(ideal.x, 1, map.Size.x - 2), 0, Mathf.Clamp(ideal.z, 1, map.Size.z - 2));
                if (CellFinder.TryFindRandomCellNear(ideal, map, 4,
                        c => c.Standable(map) && pawn.CanReach(c, PathEndMode.OnCell, Danger.Some), out IntVec3 found))
                {
                    return found;
                }
            }
            return IntVec3.Invalid;
        }

        private static Pawn FindParty(Pawn pawn, float shelterRadius)
        {
            Pawn best = null;
            float bestD = float.MaxValue;
            IReadOnlyList<Pawn> pawns = pawn.Map.mapPawns.AllPawnsSpawned;
            for (int i = 0; i < pawns.Count; i++)
            {
                Pawn p = pawns[i];
                if (!p.RaceProps.Humanlike)
                {
                    continue;
                }
                float d = (p.Position - pawn.Position).LengthHorizontalSquared;
                if (d >= bestD || !RM_GaanokRules.IsParty(pawn, p, shelterRadius) || !pawn.CanReach(p, PathEndMode.Touch, Danger.Deadly))
                {
                    continue;
                }
                bestD = d;
                best = p;
            }
            return best;
        }

        private static Thing FindFallen(Pawn pawn, RM_CompGaanokFollow comp)
        {
            Map map = pawn.Map;
            float r2 = comp.Props.fallenRadius * comp.Props.fallenRadius;
            Thing best = null;
            float bestD = float.MaxValue;
            IReadOnlyList<Pawn> pawns = map.mapPawns.AllPawnsSpawned;
            for (int i = 0; i < pawns.Count; i++)
            {
                Pawn p = pawns[i];
                if (!p.Downed || p.Dead || !p.RaceProps.Humanlike || !OfParty(p, comp))
                {
                    continue;
                }
                float d = (p.Position - pawn.Position).LengthHorizontalSquared;
                if (d > r2 || d >= bestD || !pawn.CanReach(p, PathEndMode.Touch, Danger.Deadly))
                {
                    continue;
                }
                bestD = d;
                best = p;
            }
            List<Thing> corpses = map.listerThings.ThingsInGroup(ThingRequestGroup.Corpse);
            for (int i = 0; i < corpses.Count; i++)
            {
                if (!(corpses[i] is Corpse c) || !c.Spawned || c.InnerPawn == null || !c.InnerPawn.RaceProps.Humanlike)
                {
                    continue;
                }
                if (c.GetRotStage() != RotStage.Fresh || !OfParty(c.InnerPawn, comp) || !pawn.RaceProps.CanEverEat(c))
                {
                    continue;
                }
                float d = (c.Position - pawn.Position).LengthHorizontalSquared;
                if (d > r2 || d >= bestD || !pawn.CanReach(c, PathEndMode.Touch, Danger.Deadly) || !pawn.CanReserve(c))
                {
                    continue;
                }
                bestD = d;
                best = c;
            }
            return best;
        }

        private static bool OfParty(Pawn p, RM_CompGaanokFollow comp)
        {
            return p == comp.followed || (comp.partyFaction != null && p.Faction == comp.partyFaction);
        }
    }

    /// <summary>The gaanok is a scavenger of the fallen: while the switch is on it takes as prey only the downed,
    /// unless it is itself urgently hungry or starving.</summary>
    [StaticConstructorOnStartup]
    public static class RM_GaanokPatches
    {
        static RM_GaanokPatches()
        {
            try
            {
                var target = AccessTools.Method(typeof(FoodUtility), nameof(FoodUtility.IsAcceptablePreyFor), new[] { typeof(Pawn), typeof(Pawn) });
                if (target == null)
                {
                    Log.Warning("[RM Stillsand] gaanok: FoodUtility.IsAcceptablePreyFor not found; its predation stays vanilla.");
                    return;
                }
                new Harmony("mandrake.rm.stillsand.gaanok").Patch(target,
                    postfix: new HarmonyMethod(typeof(RM_GaanokPatches), nameof(PreyPostfix)));
            }
            catch (Exception e)
            {
                Log.Error("[RM Stillsand] gaanok: patch failed: " + e);
            }
        }

        public static void PreyPostfix(Pawn predator, Pawn prey, ref bool __result)
        {
            if (!__result || prey == null || prey.Downed || !RM_GaanokRules.IsGaanok(predator) || !RM_ScopeAsk.GaanokFollows)
            {
                return;
            }
            Need_Food food = predator.needs?.food;
            if (food != null && food.CurCategory >= HungerCategory.UrgentlyHungry)
            {
                return;
            }
            __result = false;
        }
    }
}
