using System;
using System.Collections.Generic;
using System.Linq;
using HarmonyLib;
using RimWorld;
using Verse;
using Verse.AI;

namespace RimMandrake.Graffiti
{
    /// <summary>Fix pass 0.2.2 probe (review C-F1): "Any mark" orders nobody forces, with an idle mark beside them that leaves one no room.
    /// Uses only members both 0.2.1 and 0.2.2 have (new ones by reflection), so it runs red on 0.2.1 and green on 0.2.2.
    /// Setup, then the caller steps ~6000 ticks, then Check. Wall at x 140..159, z 160 (paint row z 159).</summary>
    public static class RM_GraffitiFix022Proof
    {
        private static Map Map => Find.CurrentMap;
        private static string Line(string id, bool pass, string detail) => id + " " + (pass ? "PASS" : "FAIL") + " " + detail;
        private static Filth_Mark At(IntVec3 c) => c.GetThingList(Map).OfType<Filth_Mark>().FirstOrDefault();
        private static bool Waiting(IntVec3 c) => Map.designationManager.DesignationAt(c, RMGraffitiDefOf.RM_PaintGraffitiHere) != null;

        private static readonly IntVec3 A = new IntVec3(142, 0, 159), B = new IntVec3(145, 0, 159);
        private static readonly Dictionary<IntVec3, int> starts = new Dictionary<IntVec3, int>();
        private static int maxStartsOneTick, tickSeen, startsThisTick;
        private static bool patched;
        private static string calmRead = "";

        /// <summary>Counts every paint job started, per cell, and the most started in any one game tick (the loop C saw: 10 in one tick).</summary>
        public static void StartJobPostfix(Pawn_JobTracker __instance, Job newJob)
        {
            if (newJob?.def != RMGraffitiDefOf.RM_PaintGraffitiJob) return;
            IntVec3 c = newJob.targetA.Cell;
            starts[c] = (starts.TryGetValue(c, out int n) ? n : 0) + 1;
            int t = Find.TickManager.TicksGame;
            if (t != tickSeen) { tickSeen = t; startsThisTick = 0; }
            maxStartsOneTick = Math.Max(maxStartsOneTick, ++startsThisTick);
        }

        public static string Setup(string args)
        {
            var o = new List<string>();
            if (!patched)
            {
                new Harmony("rm.graffiti.fix022proof").Patch(AccessTools.Method(typeof(Pawn_JobTracker), nameof(Pawn_JobTracker.StartJob)),
                    postfix: new HarmonyMethod(typeof(RM_GraffitiFix022Proof), nameof(StartJobPostfix)));
                patched = true;
            }
            starts.Clear(); maxStartsOneTick = 0;
            o.Add(RM_GraffitiV020Proof.Wall("140,160,20"));
            o.Add(RM_GraffitiV020Proof.Orders(A.x + "," + A.z + ";2;any;plain;3"));
            // 0.2.2's manners: what room a calm painter has one cell short of the order at B (0.2.1 had no such rule: only the bare wall)
            IntVec3 beside = B + new IntVec3(-1, 0, 0);
            var calm = AccessTools.Method(typeof(GraffitiJobUtility), "CalmRoom");
            float bare = GraffitiJobUtility.BareRoom(beside, Map);
            float calmRoom = calm != null ? (float)calm.Invoke(null, new object[] { beside, Map, float.MaxValue }) : bare;
            calmRead = Line("C-F1b", calmRoom < GraffitiPool.WidthOf(RMGraffitiDefOf.RM_Graffiti_Vandal),
                "a calm painter at " + beside.x + ", one cell from a waiting order, has room " + (calmRoom > 99 ? "unlimited" : calmRoom.ToString("0.0"))
                + " (bare wall " + (bare > 99 ? "unlimited" : bare.ToString("0.0")) + "), a Vandal is " + GraffitiPool.WidthOf(RMGraffitiDefOf.RM_Graffiti_Vandal) + " wide"
                + (calm == null ? " (no CalmRoom in this build)" : ""));
            // the idle Vandal C saw: painted by a colonist across the cell before B, as 0.2.1's idle tag did
            Pawn painter = Map.mapPawns.FreeColonistsSpawned.First();
            Filth_Mark v = Filth_Mark.MakeMark(beside, Map, RMGraffitiDefOf.RM_Graffiti_Vandal, painter);
            o.Add("idle Vandal by " + painter.LabelShort + " at " + beside.x + ": " + (v != null) + "; bare room at B now " + GraffitiJobUtility.BareRoom(B, Map).ToString("0.0")
                + ", order room at B " + GraffitiJobUtility.OrderRoom(B, Map).ToString("0.0"));
            // as a player who wants the wall painted sets it: Art first for whoever can do it; nobody is handed the job
            WorkTypeDef art = DefDatabase<WorkTypeDef>.GetNamed("Art");
            Find.PlaySettings.useWorkPriorities = true;     // 0.2.2: without manual priorities Art 1 reads 3 and waits behind the hauling
            foreach (Pawn p in Map.mapPawns.FreeColonistsSpawned) if (!p.WorkTypeIsDisabled(art)) { p.workSettings.EnableAndInitialize(); p.workSettings.SetPriority(art, 1); }
            o.Add("waiting A " + Waiting(A) + ", B " + Waiting(B));
            return string.Join("\n", o);
        }

        /// <summary>"name;Skill;level": set a colonist's skill (bar 8 needs a trained hand: Artistic 6). -> SKILL name def level.</summary>
        public static string Skill(string args)
        {
            string[] a = args.Split(';');
            Pawn p = Map.mapPawns.FreeColonistsSpawned.FirstOrDefault(x => x.LabelShort == a[0].Trim());
            SkillRecord r = p?.skills?.GetSkill(DefDatabase<SkillDef>.GetNamed(a[1].Trim()));
            if (r == null) return "REFUSED no pawn or skill";
            r.Level = int.Parse(a[2]);
            return "SKILL " + p.LabelShort + " " + a[1] + " " + r.Level + (r.TotallyDisabled ? " (disabled)" : "");
        }

        /// <summary>"x,z": for each colonist, would the order giver hand them the order here, unforced, and why not. -> WHY ...</summary>
        public static string Why(string args)
        {
            string[] a = args.Split(',');
            IntVec3 c = new IntVec3(int.Parse(a[0]), 0, int.Parse(a[1]));
            var wg = (WorkGiver_Scanner)DefDatabase<WorkGiverDef>.GetNamed("RM_PaintGraffitiDesignated").Worker;
            WorkTypeDef art = DefDatabase<WorkTypeDef>.GetNamed("Art");
            var o = new List<string>();
            foreach (Pawn p in Map.mapPawns.FreeColonistsSpawned)
            {
                JobFailReason.Clear();
                bool has = wg.HasJobOnCell(p, c, false);
                o.Add(p.LabelShort + ": art " + (p.WorkTypeIsDisabled(art) ? "off" : p.workSettings.GetPriority(art).ToString()) + " skill " + (p.skills?.GetSkill(SkillDefOf.Artistic)?.Level ?? -1)
                    + " job " + has + (JobFailReason.HaveReason ? " (" + JobFailReason.Reason + ")" : "") + " now " + (p.CurJobDef?.defName ?? "none"));
            }
            return "WHY " + c + " waiting " + Waiting(c) + " | " + string.Join(" | ", o);
        }

        /// <summary>" ": a quiet colony for a walk save: the storyteller's threats off (as the Peaceful difficulty), every hostile pawn on the map
        /// taken away, downed colonists stood up. The 0.2.2 walk scene's first build was overrun by mechanoids before it was saved. -> CALM ...</summary>
        public static string Calm(string args)
        {
            Difficulty d = Find.Storyteller.difficulty;
            d.threatScale = 0f; d.allowBigThreats = false; d.allowIntroThreats = false; d.allowViolentQuests = false;
            int gone = 0;
            foreach (Pawn p in Map.mapPawns.AllPawnsSpawned.ToList())
                if (p.HostileTo(Faction.OfPlayer) && !p.IsPrisonerOfColony) { p.Destroy(); gone++; }
            int healed = 0;
            foreach (Pawn p in Map.mapPawns.FreeColonistsSpawned)
                if (p.Downed) { foreach (var h in p.health.hediffSet.hediffs.Where(h => h is Hediff_Injury || h.def.makesSickThought || h.def.lethalSeverity > 0).ToList()) p.health.RemoveHediff(h); healed++; }
            return "CALM threats " + d.threatScale + " big " + d.allowBigThreats + " | hostiles taken " + gone + " | downed healed " + healed
                + " | colonists " + string.Join(" ", Map.mapPawns.FreeColonistsSpawned.Select(p => p.LabelShort + (p.Downed ? "(downed)" : "")));
        }

        public static string Check(string args)
        {
            var o = new List<string>();
            int atB = starts.TryGetValue(B, out int n) ? n : 0;
            bool told = GraffitiSocial.messagesKept.Any(m => m.Contains("No room left"));
            if (At(A) == null && atB == 0)
                o.Add("C-F1 SITE nobody took a paint order in the window (A unpainted, no job at B): unmeasured");
            else o.Add(Line("C-F1", At(A) != null && !Waiting(B) && atB <= 2 && maxStartsOneTick < 3,
                "A painted " + (At(A) != null) + ", B still waiting " + Waiting(B) + ", paint jobs started at B " + atB + ", most paint jobs in one tick " + maxStartsOneTick
                + ", player told " + told));
            o.Add(calmRead);
            // who could have taken the order at A, unforced, and why not (a quiet run is then a site reading, not a verdict)
            var wg = (WorkGiver_Scanner)DefDatabase<WorkGiverDef>.GetNamed("RM_PaintGraffitiDesignated").Worker;
            WorkTypeDef art = DefDatabase<WorkTypeDef>.GetNamed("Art");
            foreach (Pawn p in Map.mapPawns.FreeColonistsSpawned)
            {
                JobFailReason.Clear();
                bool has = Waiting(A) && wg.HasJobOnCell(p, A, false);
                o.Add("  " + p.LabelShort + ": art " + (p.WorkTypeIsDisabled(art) ? "off" : p.workSettings.GetPriority(art).ToString()) + ", reach A "
                    + p.CanReach(A, PathEndMode.Touch, Danger.Deadly) + ", job at A " + has + (JobFailReason.HaveReason ? " (" + JobFailReason.Reason + ")" : "")
                    + ", now " + (p.CurJobDef?.defName ?? "none") + (p.Downed ? ", downed" : ""));
            }
            return string.Join("\n", o);
        }
    }
}
