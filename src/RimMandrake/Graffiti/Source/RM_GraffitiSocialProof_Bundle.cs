using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using HarmonyLib;
using RimWorld;
using Verse;
using Verse.AI;

namespace RimMandrake.Graffiti
{
    // Probes of the Graffiti 0.1.0 bundle (bundle_0_1_0.md steps 3 and 4): each reads the mod's own decision where a scene used to wait
    // days of play or could not see it.
    public static partial class RM_GraffitiSocialProof
    {
        /// <summary>"Nick": the cleaning break's own gate (MentalBreakWorker_GraffitiCleaning.BreakCanOccur), which a forced break skips.
        /// The break cooldown is read as due for this one read (and put back), so the answer is the gate's, not the last break's.</summary>
        public static string BreakCanOccur(string args)
        {
            Pawn p = Named(args);
            if (p == null) return "error=no such pawn";
            MentalBreakDef def = DefDatabase<MentalBreakDef>.GetNamedSilentFail("RM_GraffitiCompulsiveCleaningBreak");
            if (def?.Worker == null) return "error=no cleaning break def";
            GameComponent_Graffiti game = GameComponent_Graffiti.Get;
            int had = game?.lastBreak ?? 0;
            if (game != null) game.lastBreak = -999999;
            try
            {
                return "BREAK " + args + " can " + def.Worker.BreakCanOccur(p) + " neat " + GraffitiTemperament.Of(p).neat
                    + " cleaning " + !p.WorkTypeIsDisabled(WorkTypeDefOf.Cleaning) + " mark " + (JobGiver_GraffitiCompulsiveClean.NearestMark(p) != null);
            }
            finally
            {
                if (game != null) game.lastBreak = had;
            }
        }

        /// <summary>"Nick/x,z": the spree pool's own pick for that hand at that floor cell (GraffitiPool.WeightedPick, before the fallback a
        /// spree uses), with whether the cell is a face in view. "none" is the pool refusing the cell.</summary>
        public static string PoolPick(string args)
        {
            string[] w = (args ?? "").Split('/');
            Pawn p = Named(w[0]);
            if (p == null || w.Length < 2) return "error=no such pawn or no cell";
            string[] xz = w[1].Split(',');
            var c = new IntVec3(int.Parse(xz[0]), 0, int.Parse(xz[1]));
            MethodInfo pick = AccessTools.Method(typeof(GraffitiPool), "WeightedPick");
            MethodInfo spree = AccessTools.Method(typeof(GraffitiPool), "SpreeEligible");
            if (pick == null || spree == null) return "error=GraffitiPool.WeightedPick or SpreeEligible not found";
            object filter = System.Delegate.CreateDelegate(pick.GetParameters()[0].ParameterType, spree);
            var got = (ThingDef)pick.Invoke(null, new object[] { filter, p, float.MaxValue, (IntVec3?)c });
            return "POOL " + c + " pick " + (got?.defName ?? "none") + " onFace " + GraffitiJobUtility.OnFace(c, p.Map ?? Find.CurrentMap);
        }

        /// <summary>"Nick/def/x,z/n": sc_spree_variety's recolour set, a calibration for the judge of the lanes: n marks of one def by Nick
        /// on the wall run north of cells (x + 2i, z), all of its first texture (variant 0), each in its own pigment that reads on its wall.
        /// A test probe only: the pool never paints this set.</summary>
        public static string RecolourSet(string args)
        {
            string[] w = (args ?? "").Split('/');
            Map map = Find.CurrentMap;
            Pawn p = w.Length > 0 ? Named(w[0]) : null;
            ThingDef def = w.Length > 1 ? DefDatabase<ThingDef>.GetNamedSilentFail(w[1]) : null;
            if (map == null || p == null || def == null || w.Length < 4) return "error=no map, no such pawn or def, or no cell and count";
            string[] xz = w[2].Split(',');
            int x = int.Parse(xz[0]), z = int.Parse(xz[1]), n = int.Parse(w[3]);
            var used = new List<int>();
            for (int i = 0; i < n; i++)
            {
                var c = new IntVec3(x + 2 * i, 0, z);
                Filth_Mark m = Filth_Mark.MakeMark(c, map, def, p);
                if (m == null) return "error=MakeMark placed nothing at " + c;
                UnityEngine.Color wc = WallPlane.FaceColor(c + new Rot4(m.wallSide).FacingCell, map);
                int pick = -1;
                for (int k = 0; k < RM_GraffitiKernel.PigmentCount && pick < 0; k++)
                {
                    int q = (i + k) % RM_GraffitiKernel.PigmentCount;
                    if (!used.Contains(q) && RM_GraffitiKernel.PigmentReads(q, wc.r, wc.g, wc.b)) pick = q;
                }
                m.variant = 0;
                if (pick >= 0) m.pigment = pick;
                used.Add(m.pigment);
                map.mapDrawer.MapMeshDirty(c, MapMeshFlagDefOf.Things);
            }
            return "RECOLOUR def " + def.defName + " n " + n + " variant 0 pigments " + string.Join(",", used);
        }

        /// <summary>The paint designations standing on the current map (sc_spree_corridor's start: no paint designation anywhere).</summary>
        public static string Designations(string args)
        {
            Map map = Find.CurrentMap;
            if (map == null) return "error=no current map";
            return "DESIG paint " + map.designationManager.SpawnedDesignationsOfDef(RMGraffitiDefOf.RM_PaintGraffitiHere).Count()
                + " scrub " + map.designationManager.SpawnedDesignationsOfDef(RMGraffitiDefOf.RM_ScrubGraffiti).Count();
        }

        /// <summary>"Nick": what the answer job giver (JobGiver_AnswerMark) gives this pawn now: the job, its target and the mark.</summary>
        public static string Give(string args)
        {
            Pawn p = Named(args);
            if (p == null) return "error=no such pawn";
            Job j = new JobGiver_AnswerMark().TryIssueJobPackage(p, default(JobIssueParams)).Job;
            return "GIVE " + args + " job " + (j?.def.defName ?? "none") + " target " + (j == null ? "-" : j.targetA.Thing?.LabelShort ?? j.targetA.Cell.ToString())
                + " mark " + (j?.targetB.Thing?.def.defName ?? "-") + " drafted " + p.Drafted + " area " + (p.playerSettings?.AreaRestrictionInPawnCurrentMap?.Label ?? "-");
        }

        /// <summary>"skip" or "on": the answer giver's allowed-area read off (sc_fight_giver's control) or on, a test probe only.</summary>
        public static string AreaRead(string args)
        {
            JobGiver_AnswerMark.ProbeSkipAreaRead = args == "skip";
            return "AREAREAD skip " + JobGiver_AnswerMark.ProbeSkipAreaRead;
        }

        /// <summary>"Nick/x,z/ticks": the mark at that cell remembers this viewer's last read that many ticks earlier, as a day passing
        /// would leave it. Reads the remembered tick back.</summary>
        public static string AgeRead(string args)
        {
            string[] w = (args ?? "").Split('/');
            Pawn p = Named(w[0]);
            if (p == null || w.Length < 3) return "error=no such pawn or args";
            string[] xz = w[1].Split(',');
            var c = new IntVec3(int.Parse(xz[0]), 0, int.Parse(xz[1]));
            Filth_Mark m = (p.Map ?? Find.CurrentMap).thingGrid.ThingsListAt(c).OfType<Filth_Mark>().FirstOrDefault();
            if (m == null) return "error=no mark at " + c;
            var readBy = (Dictionary<int, int>)AccessTools.Field(typeof(Filth_Mark), "readBy").GetValue(m);
            if (!readBy.TryGetValue(p.thingIDNumber, out int last)) return "AGED " + args + " never read";
            readBy[p.thingIDNumber] = last - int.Parse(w[2]);
            return "AGED " + args + " was " + last + " now " + readBy[p.thingIDNumber] + " at " + Find.TickManager.TicksGame;
        }

        /// <summary>"Nick/ticks": every memory thought off the walls this pawn holds grows that many ticks older (as time passing would
        /// age it); "Nick" alone reads. One line: MOOD the summed mood offset of the pawn's Graffiti thoughts and how many it holds.</summary>
        public static string AgeThoughts(string args)
        {
            string[] w = (args ?? "").Split('/');
            Pawn p = Named(w[0]);
            if (p?.needs?.mood == null) return "error=no such pawn or no mood";
            int aged = 0;
            if (w.Length > 1 && int.TryParse(w[1], out int ticks))
            {
                foreach (Thought_Memory m in p.needs.mood.thoughts.memories.Memories.Where(IsOurs).ToList())
                {
                    m.age += ticks;
                    aged++;
                }
                p.needs.mood.thoughts.memories.MemoryThoughtInterval();
            }
            var all = new List<Thought>();
            p.needs.mood.thoughts.GetAllMoodThoughts(all);
            List<Thought> ours = all.Where(IsOurs).ToList();
            return "MOOD " + w[0] + " sum " + ours.Sum(t => t.MoodOffset()).ToString("0.##") + " thoughts " + ours.Count + " aged " + aged
                + " defs " + string.Join(",", ours.Select(t => t.def.defName).Distinct());
        }

        private static bool IsOurs(Thought t) => t?.def?.defName != null && t.def.defName.StartsWith("RM_Graffiti_");

        /// <summary>"Nick": the ideoligion this pawn holds leaves the game, as when its last believer is gone: every pawn and faction that
        /// held it takes another ideoligion, then the ideoligion manager removes it. Marks painted under it keep their reference.</summary>
        public static string RemoveIdeo(string args)
        {
            Pawn p = Named(args);
            Ideo lost = p?.Ideo;
            if (lost == null) return "REFUSED no such pawn or it holds no ideoligion";
            Ideo other = Find.IdeoManager.IdeosListForReading.FirstOrDefault(i => i != lost);
            if (other == null) return "REFUSED no other ideoligion in this game";
            foreach (Pawn q in PawnsFinder.AllMapsWorldAndTemporary_AliveOrDead)
            {
                if (q.ideo != null && q.Ideo == lost) q.ideo.SetIdeo(other);
            }
            foreach (Faction f in Find.FactionManager.AllFactions)
            {
                if (f.ideos == null) continue;
                if (f.ideos.PrimaryIdeo == lost) f.ideos.SetPrimary(other);
                f.ideos.IdeosMinorListForReading.Remove(lost);
            }
            int marks = Find.CurrentMap.listerThings.ThingsInGroup(ThingRequestGroup.Filth).OfType<Filth_Mark>().Count(m => m.makerIdeo == lost);
            bool removed = Find.IdeoManager.Remove(lost);
            return "IDEOLOST " + lost.name + " removed " + removed + " marksHolding " + marks + " listed " + Find.IdeoManager.IdeosListForReading.Contains(lost);
        }

        /// <summary>"skip" or "on": the save guard of Filth_Mark.ExposeData off (H1_IDEO_RELOAD's control save) or on, a test probe only.</summary>
        public static string IdeoGuard(string args)
        {
            Filth_Mark.ProbeSkipIdeoGuard = args == "skip";
            return "IDEOGUARD skip " + Filth_Mark.ProbeSkipIdeoGuard;
        }
    }
}
