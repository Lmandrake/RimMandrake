using System;
using System.Collections.Generic;
using System.Reflection;
using HarmonyLib;
using RimWorld;
using Verse;
using Verse.AI;

namespace RimMandrake.Stillsand
{
    // ST-2 (review_001): a trap clutch is for someone who goes for the eggs. On a Stillsand map the proximity egg's scan
    // (ProximityHatch's CompProximityHatch.RunScan, prefixed from RM_StillsandScopePatches.HatchPrefix) is replaced by
    // this one: a wild or hostile pawn in range sets it off as before; anyone else (colonists, their animals, visitors)
    // only when the job they are doing goes for the clutch: a target (A/B/C or queued) that is an egg of the clutch or a
    // cell within 3 of this egg, or an egg of the clutch in their hands. Idle wanderers and passers-by do not. When a
    // clutch hatches with a colonist within 8 cells, a "Clutch hatched" letter points at the hatchling and the colonist.
    // Idle wandering also keeps 3 cells clear of a live trap egg (postfix on RCellFinder.CanWanderToCell).
    // ProximityHatch itself is unchanged: other biomes keep its plain proximity trigger. Everything of it is reached by
    // name, so the Stillsand still loads without it.
    public static class RM_TrapClutch
    {
        public const float JobReach = 3f;
        public const float LetterRadius = 8f;
        public const float WanderClear = 3f;

        private static readonly Type compType = AccessTools.TypeByName("RimMandrake.ProximityHatch.CompProximityHatch");
        private static readonly Type propsType = AccessTools.TypeByName("RimMandrake.ProximityHatch.CompProperties_ProximityHatch");
        private static readonly Type settingsType = AccessTools.TypeByName("RimMandrake.ProximityHatch.RM_ProximityHatchSettings");
        private static readonly FieldInfo hatchFiredF = compType == null ? null : AccessTools.Field(compType, "hatchFired");
        private static readonly MethodInfo triggerM = compType == null ? null : AccessTools.Method(compType, "Trigger");
        private static readonly FieldInfo radiusF = propsType == null ? null : AccessTools.Field(propsType, "triggerRadius");
        private static readonly FieldInfo enabledF = settingsType == null ? null : AccessTools.Field(settingsType, "enabled");
        private static readonly FieldInfo radiusMulF = settingsType == null ? null : AccessTools.Field(settingsType, "radiusMultiplier");

        // counters for the probe
        public static int scans, passersSpared, triggers, letters, wanderRejects;
        public static string lastTrigger = "", lastSpared = "", lastLetter = "";

        private static int lastLetterTick = -99999;
        private static IntVec3 lastLetterAt = IntVec3.Invalid;

        public static bool Ready => compType != null && hatchFiredF != null && triggerM != null && radiusF != null;

        private static List<ThingDef> trapDefs;
        /// <summary>Every ThingDef that carries a proximity-hatch comp (the trap eggs).</summary>
        public static List<ThingDef> TrapDefs
        {
            get
            {
                if (trapDefs == null)
                {
                    trapDefs = new List<ThingDef>();
                    if (propsType != null)
                        foreach (ThingDef d in DefDatabase<ThingDef>.AllDefsListForReading)
                            if (d.comps != null && d.comps.Any(cp => cp != null && propsType.IsInstanceOfType(cp))) trapDefs.Add(d);
                }
                return trapDefs;
            }
        }

        /// <summary>The prefix's body for a Stillsand map. Returns false (skip ProximityHatch's own scan) when it has
        /// handled the scan; true to let the original run (not a Stillsand map, or ProximityHatch's shape not found).</summary>
        public static bool Scan(ThingComp comp)
        {
            Thing egg = comp?.parent;
            Map map = egg?.Map;
            if (!Ready || map == null || !RM_StillsandScope.Master || !RM_StillsandScope.IsStillsand(map)) return true;
            if ((bool)hatchFiredF.GetValue(comp) || !egg.Spawned) return false;
            CompHatcher hatcher = egg.TryGetComp<CompHatcher>();
            if (hatcher == null) return false;
            if (enabledF != null && !(bool)enabledF.GetValue(null)) return false;
            scans++;
            float mul = radiusMulF == null ? 1f : (float)radiusMulF.GetValue(null);
            float radius = Math.Max(0.1f, (float)radiusF.GetValue(comp.props) * mul);

            Pawn best = null;
            int bestD = int.MaxValue;
            foreach (Thing t in GenRadial.RadialDistinctThingsAround(egg.Position, map, radius, true))
            {
                if (!(t is Pawn p) || !p.Spawned || p.Dead || !p.RaceProps.IsFlesh) continue;
                string why = SetsOff(p, egg);
                if (why == null)
                {
                    passersSpared++;
                    lastSpared = p.LabelShort + " job=" + (p.CurJobDef?.defName ?? "none") + " @" + egg.Position + " t=" + Find.TickManager.TicksGame;
                    continue;
                }
                int d = (p.Position - egg.Position).LengthHorizontalSquared;
                if (d < bestD) { bestD = d; best = p; }
            }
            if (best == null) return false;

            ThingDef eggDef = egg.def;
            IntVec3 at = egg.Position;
            PawnKindDef kind = hatcher.Props.hatcherPawn;
            HashSet<Pawn> before = new HashSet<Pawn>();
            foreach (Thing t in GenRadial.RadialDistinctThingsAround(at, map, 3.9f, true))
                if (t is Pawn bp) before.Add(bp);

            triggers++;
            lastTrigger = best.LabelShort + " (" + SetsOff(best, egg) + ") at " + eggDef.defName + "@" + at + " t=" + Find.TickManager.TicksGame;
            triggerM.Invoke(comp, new object[] { hatcher, best });

            Pawn hatchling = null;
            foreach (Thing t in GenRadial.RadialDistinctThingsAround(at, map, 3.9f, true))
                if (t is Pawn np && np.kindDef == kind && !before.Contains(np)) { hatchling = np; break; }
            if (hatchling != null) MaybeLetter(map, at, hatchling, best);
            return false;
        }

        /// <summary>Why this pawn sets the clutch off, or null when it does not.</summary>
        public static string SetsOff(Pawn p, Thing egg)
        {
            if (p.Faction == null) return "wild";
            if (p.HostileTo(Faction.OfPlayer)) return "hostile";
            Thing carried = p.carryTracker?.CarriedThing;
            if (carried != null && TrapDefs.Contains(carried.def)) return "carries an egg";
            Job j = p.CurJob;
            if (j == null) return null;
            // review_002 SR-3: walking is not reaching. A plain move order (drafted or not), standing, waiting or
            // wandering beside the clutch disturbs nothing; only a job that works on the eggs or on something beside them does.
            if (j.def == JobDefOf.Goto || j.def == JobDefOf.GotoWander || j.def == JobDefOf.Wait || j.def == JobDefOf.Wait_Combat
                || j.def == JobDefOf.Wait_Wander || j.def == JobDefOf.Wait_MaintainPosture) return null;
            if (Near(j.targetA, egg) || Near(j.targetB, egg) || Near(j.targetC, egg)) return "job " + j.def.defName;
            if (j.targetQueueA != null) foreach (LocalTargetInfo t in j.targetQueueA) if (Near(t, egg)) return "job " + j.def.defName;
            if (j.targetQueueB != null) foreach (LocalTargetInfo t in j.targetQueueB) if (Near(t, egg)) return "job " + j.def.defName;
            return null;
        }

        private static bool Near(LocalTargetInfo t, Thing egg)
        {
            if (!t.IsValid) return false;
            if (t.HasThing)
            {
                // the egg itself, another egg of the clutch, or anything (an animal hunted, a thing hauled) beside it
                Thing th = t.Thing;
                if (th == egg) return true;
                return th.MapHeld == egg.Map && (th.PositionHeld - egg.Position).LengthHorizontalSquared <= JobReach * JobReach;
            }
            return (t.Cell - egg.Position).LengthHorizontalSquared <= JobReach * JobReach;
        }

        private static void MaybeLetter(Map map, IntVec3 at, Pawn hatchling, Pawn trigger)
        {
            Pawn colonist = null;
            if (trigger.Faction == Faction.OfPlayer && trigger.RaceProps.Humanlike) colonist = trigger;
            else
            {
                float bd = LetterRadius * LetterRadius + 0.01f;
                foreach (Pawn p in map.mapPawns.SpawnedPawnsInFaction(Faction.OfPlayer))
                {
                    if (!p.RaceProps.Humanlike || p.Dead) continue;
                    float d = (p.Position - at).LengthHorizontalSquared;
                    if (d < bd) { bd = d; colonist = p; }
                }
            }
            if (colonist == null) return;
            if ((colonist.Position - at).LengthHorizontalSquared > LetterRadius * LetterRadius) return;
            int now = Find.TickManager.TicksGame;
            // one letter for one clutch going off (its eggs hatch on successive scans)
            if (now - lastLetterTick < 2500 && lastLetterAt.IsValid && (lastLetterAt - at).LengthHorizontalSquared <= 64) return;
            lastLetterTick = now;
            lastLetterAt = at;
            letters++;
            lastLetter = "Clutch hatched: " + hatchling.LabelShort + " at " + colonist.LabelShort + " @" + at + " t=" + now;
            string text = "A " + hatchling.KindLabel + " has hatched from the eggs at " + colonist.LabelShort
                + " and is attacking. The clutch was alive: eggs that are still warm hatch when someone goes for them.";
            Find.LetterStack.ReceiveLetter("Clutch hatched", text, LetterDefOf.ThreatSmall,
                new LookTargets(new Thing[] { hatchling, colonist }));
        }

        /// <summary>Postfix on RCellFinder.CanWanderToCell: on a Stillsand map a non-hostile pawn with a faction does not
        /// pick a wander cell within 3 of a live trap egg.</summary>
        public static void WanderPostfix(IntVec3 c, Pawn pawn, ref bool __result)
        {
            if (!__result || pawn == null || pawn.Faction == null) return;
            Map map = pawn.Map;
            if (map == null || !RM_StillsandScope.Master || !RM_StillsandScope.IsStillsand(map)) return;
            if (pawn.HostileTo(Faction.OfPlayer)) return;
            List<ThingDef> defs = TrapDefs;
            for (int i = 0; i < defs.Count; i++)
            {
                List<Thing> eggs = map.listerThings.ThingsOfDef(defs[i]);
                for (int k = 0; k < eggs.Count; k++)
                {
                    if ((eggs[k].Position - c).LengthHorizontalSquared <= WanderClear * WanderClear)
                    {
                        __result = false;
                        wanderRejects++;
                        return;
                    }
                }
            }
        }
    }
}
