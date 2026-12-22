using System;
using System.Collections.Generic;
using System.Linq;
using RimWorld;
using Verse;
using Verse.AI;

namespace RimMandrake.EnvironmentalHazards
{
    /// <summary>static_call probe for the shade lessons (driven by
    /// EnvironmentalHazards/prove_shade_lessons.py): on Find.CurrentMap, a colonist studies dewfringe. Each method returns ONE line of key=value pairs.
    ///   Toggle("true|false")  sets RM_EnvironmentalHazardsSettings.shadeLessonsEnabled: "TOGGLE was=B now=B"
    ///   Stage("")             resets (Cleanup), then: a studier colonist on an open cell near the map centre, sent to study
    ///                         the nearest RM_Dewfringe (one is spawned grown when none is within 40 cells).
    ///                         Records the colony points of the idea first.
    ///                         "STAGED plant=x,z spawnedPlant=B wg=B studier=x,z dew0=F"
    ///                         (wg = the vanilla study WorkGiver would take the plant unforced)
    ///   Read("")              "READ dew0=F dew=F lastStudied=N interactions=N gate=B"
    ///   Cleanup("")           despawns what Stage spawned.
    /// Nothing here changes the mechanism; it stages the scene and reads it.</summary>
    public static class RM_ShadeLessonsProof
    {
        private static readonly List<Thing> spawned = new List<Thing>();
        private static Thing plant;
        private static float dew0;

        private static string Xz(IntVec3 c) => c.x + "," + c.z;

        private static ResearchProjectDef Def(string name) => DefDatabase<ResearchProjectDef>.GetNamedSilentFail(name);

        private static float Points(string name)
        {
            RM_FoundTechKnowledge k = RM_FoundTechKnowledge.Get();
            ResearchProjectDef d = Def(name);
            return k == null || d == null ? -1f : k.Points(d);
        }

        public static string Toggle(string arg)
        {
            string v = (arg ?? "").Trim().ToLowerInvariant();
            if (v != "true" && v != "false") return "REFUSED: want true|false";
            bool was = RM_EnvironmentalHazardsSettings.shadeLessonsEnabled;
            // restore-check: ok a setter tool: prove_shade_lessons.py reads `was` from this call and its finally Toggles it back
            RM_EnvironmentalHazardsSettings.shadeLessonsEnabled = v == "true";
            return "TOGGLE was=" + was + " now=" + RM_EnvironmentalHazardsSettings.shadeLessonsEnabled;
        }

        private static bool Open(IntVec3 c, Map map)
        {
            return c.InBounds(map) && c.Standable(map) && !c.Roofed(map) && c.GetFirstPawn(map) == null && !c.Fogged(map);
        }

        private static bool CapableStudier(Pawn p)
        {
            return p != null && !p.Dead && !p.Downed
                && !p.WorkTagIsDisabled(WorkTags.Intellectual)
                && p.health.capacities.CapableOf(PawnCapacityDefOf.Moving)
                && p.GetStatValue(StatDefOf.ResearchSpeed) > 0f;
        }

        private static Pawn Colonist(IntVec3 at, Map map)
        {
            Pawn p = PawnGenerator.GeneratePawn(new PawnGenerationRequest(
                PawnKindDefOf.Colonist, Faction.OfPlayer,
                allowDead: false, allowDowned: false,
                validatorPostGear: CapableStudier));
            if (!CapableStudier(p))
            {
                p?.Destroy(DestroyMode.Vanish);
                return null;
            }
            GenSpawn.Spawn(p, at, map);
            spawned.Add(p);
            return p;
        }

        private static bool ValidWildPlant(Thing t, IntVec3 from, Map map)
        {
            if (!(t is Plant p) || !p.Spawned || p.Position.Fogged(map)) return false;
            RM_CompFoundTechStudy comp = p.TryGetComp<RM_CompFoundTechStudy>();
            if (comp == null || p.Growth < comp.Props.minGrowth) return false;
            if (comp.Props.frequencyTicks > 0 && comp.TicksTilNextStudy > 0) return false;
            return map.reachability.CanReach(from, p, PathEndMode.Touch, TraverseParms.For(TraverseMode.PassDoors));
        }

        public static string Stage(string _)
        {
            Cleanup("");
            Map map = Find.CurrentMap;
            if (map == null) return "REFUSED: no current map";
            ResearchProjectDef dew = Def("RM_ShadeIdea_DewOff");
            ThingDef dewfringe = DefDatabase<ThingDef>.GetNamedSilentFail("RM_Dewfringe");
            if (dew == null || dewfringe == null) return "REFUSED: shade lesson defs missing";
            if (RM_FoundTechKnowledge.Get() == null) return "REFUSED: no RM_FoundTechKnowledge component";
            IntVec3 centre = map.Center;
            IntVec3 s = CellFinder.RandomClosewalkCellNear(centre, map, 8, c => Open(c, map));
            if (!Open(s, map)) return "REFUSED: no open cell near the centre";

            plant = GenClosest.ClosestThing_Global(s, map.listerThings.ThingsOfDef(dewfringe), 40f, t => ValidWildPlant(t, s, map));
            bool spawnedPlant = false;
            if (plant == null)
            {
                IntVec3 pc = CellFinder.RandomClosewalkCellNear(s, map, 6, c => Open(c, map) && c.GetPlant(map) == null && c != s);
                if (!Open(pc, map) || pc.GetPlant(map) != null || pc == s) return "REFUSED: no open cell for dewfringe";
                Plant fresh = (Plant)ThingMaker.MakeThing(dewfringe);
                fresh.Growth = 1f;
                GenSpawn.Spawn(fresh, pc, map);
                spawned.Add(fresh);
                plant = fresh;
                spawnedPlant = true;
            }

            dew0 = Points("RM_ShadeIdea_DewOff");

            Pawn studier = Colonist(s, map);
            if (studier == null) return "REFUSED: could not generate a capable studier colonist";
            bool wg = false;
            foreach (WorkGiverDef w in DefDatabase<WorkGiverDef>.AllDefsListForReading)
            {
                if (w.giverClass == typeof(WorkGiver_StudyInteract) && w.Worker is WorkGiver_Scanner sc)
                {
                    wg |= sc.HasJobOnThing(studier, plant, false);
                }
            }
            studier.jobs.StartJob(JobMaker.MakeJob(JobDefOf.StudyInteract, plant), JobCondition.InterruptForced);
            return "STAGED plant=" + Xz(plant.Position) + " spawnedPlant=" + spawnedPlant + " wg=" + wg
                + " studier=" + Xz(studier.Position) + " dew0=" + dew0.ToString("0.###");
        }

        public static string Read(string _)
        {
            RM_CompFoundTechStudy comp = plant?.TryGetComp<RM_CompFoundTechStudy>();
            int last = comp != null ? comp.lastStudiedTick : -2;
            int inJob = comp != null ? comp.studyInteractions : -1;
            return "READ dew0=" + dew0.ToString("0.###") + " dew=" + Points("RM_ShadeIdea_DewOff").ToString("0.###")
                + " lastStudied=" + last + " interactions=" + inJob
                + " gate=" + RM_MechanicGates.Enabled(RM_ShadeLessons.GateKey);
        }

        public static string Cleanup(string _)
        {
            int n = 0;
            foreach (Thing t in spawned.ToList())
            {
                if (t != null && t.Spawned)
                {
                    t.Destroy(DestroyMode.Vanish);
                    n++;
                }
            }
            spawned.Clear();
            plant = null;
            return "CLEANED n=" + n;
        }
    }
}
