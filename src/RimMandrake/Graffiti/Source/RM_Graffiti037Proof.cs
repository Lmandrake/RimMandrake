using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using RimWorld;
using Verse;

namespace RimMandrake.Graffiti
{
    /// <summary>0.3.7 live probes (jawa/static_call; one string in, one line out) for review 036: the insult's sting easing in the Factions
    /// tab, a memory made by an older build, the one-message sweep and its words, and the designator's refusal. Never called by play.</summary>
    public static class RM_Graffiti037Proof
    {
        private static IntVec3 CellOf(string s)
        {
            string[] a = s.Trim().Split(',');
            return new IntVec3(int.Parse(a[0].Trim()), 0, int.Parse(a[1].Trim()));
        }

        private static Faction Friend()
        {
            return Find.FactionManager.AllFactions.Where(f => !f.IsPlayer && !f.Hidden && !f.defeated && f.def.humanlikeFaction && f.HasGoodwill && !f.def.permanentEnemy
                && !f.HostileTo(Faction.OfPlayer)).OrderBy(f => f.loadID).FirstOrDefault();
        }

        private static Faction Named(string name)
        {
            name = (name ?? "").Trim();
            return Find.FactionManager.AllFactions.FirstOrDefault(f => f.Name == name) ?? (GameComponent_GraffitiMemory.Get != null ? RememberedFirst() : null) ?? Friend();
        }

        private static Faction RememberedFirst()
        {
            GameComponent_GraffitiMemory comp = GameComponent_GraffitiMemory.Get;
            return Find.FactionManager.AllFactions.FirstOrDefault(f => comp.Of(f) != null);
        }

        private static string Line(Faction f)
        {
            GameComponent_GraffitiMemory comp = GameComponent_GraffitiMemory.Get;
            RM_InsultMemory mem = comp.Of(f);
            int now = Find.TickManager.TicksGame;
            return "faction " + f.Name + " | base " + Faction.OfPlayer.BaseGoodwillWith(f) + " | goodwill " + Faction.OfPlayer.GoodwillWith(f)
                + " | max " + Find.GoodwillSituationManager.GetMaxGoodwill(f) + " | drop " + comp.DropFor(f) + " | remembered " + (mem != null)
                + " | levelBefore " + (mem == null ? "-" : mem.levelBefore.ToString()) + " | noBaseCharge " + (mem == null ? "-" : mem.noBaseCharge.ToString())
                + " | goneFor " + (mem == null || mem.goneSince < 0 ? "-" : (now - mem.goneSince).ToString())
                + " | reasons " + Find.GoodwillSituationManager.GetExplanation(f).Replace("\n", "; ");
        }

        /// <summary>"faction|-": the memory line without a refresh. -> MEM ...</summary>
        public static string Mem(string args)
        {
            Faction f = Named(args);
            return f == null ? "REFUSED no faction" : "MEM " + Line(f);
        }

        /// <summary>"faction|-;ticks": the insult to this faction went `ticks` longer ago than it did (it must be gone already), then the
        /// memory's own refresh. -> AGED ...</summary>
        public static string MemAge(string args)
        {
            string[] a = args.Split(';');
            Faction f = Named(a[0]);
            GameComponent_GraffitiMemory comp = GameComponent_GraffitiMemory.Get;
            RM_InsultMemory mem = f == null ? null : comp.Of(f);
            if (mem == null) return "REFUSED nothing remembered";
            if (mem.goneSince < 0) return "REFUSED the insult still stands";
            if (mem.goneSince - int.Parse(a[1]) < 0) return "REFUSED the game is too young to date it back that far (gone since tick " + mem.goneSince + ")";
            mem.goneSince -= int.Parse(a[1]);
            comp.Refresh();
            return "AGED " + Line(f);
        }

        /// <summary>"faction|-": make this faction's memory look as 0.3.6 left it (its read charged to the base as well, the record not
        /// marked), then run the memory's refresh, which gives the charge back. -> OLD before ... || after ...</summary>
        public static string OldMemory(string args)
        {
            Faction f = Named(args);
            GameComponent_GraffitiMemory comp = GameComponent_GraffitiMemory.Get;
            RM_InsultMemory mem = f == null ? null : comp.Of(f);
            if (mem == null) return "REFUSED nothing remembered";
            int to = Faction.OfPlayer.BaseGoodwillWith(f) - RM_GraffitiKernel.MemoryColdDrop;
            f.RelationWith(Faction.OfPlayer).baseGoodwill = to;
            Faction.OfPlayer.RelationWith(f).baseGoodwill = to;
            mem.noBaseCharge = false;
            string before = Line(f);
            comp.Refresh();
            return "OLD before " + before + " || after " + Line(f);
        }

        /// <summary>" ": the orders component's own sweep, now. -> SWEEP withdrew n | messages N (this process) | last text</summary>
        public static string Sweep(string args)
        {
            MapComponent_GraffitiOrders comp = MapComponent_GraffitiOrders.For(Find.CurrentMap);
            int before = MapComponent_GraffitiOrders.WithdrawalMessages;
            int n = comp.Sweep();
            return "SWEEP withdrew " + n + " | messages now " + (MapComponent_GraffitiOrders.WithdrawalMessages - before) + " total " + MapComponent_GraffitiOrders.WithdrawalMessages
                + " | last " + MapComponent_GraffitiOrders.LastWithdrawal;
        }

        /// <summary>" ": withdrawal messages sent (this process) and the last one. -> WITHDRAWALS N | last text</summary>
        public static string Withdrawals(string args)
        {
            return "WITHDRAWALS " + MapComponent_GraffitiOrders.WithdrawalMessages + " | orders gone " + MapComponent_GraffitiOrders.FacelessWithdrawn + " | last " + MapComponent_GraffitiOrders.LastWithdrawal;
        }

        /// <summary>"x,z": what the paint designator says to an order on this cell. -> SAYS accepted | reason; stub B; onFace B</summary>
        public static string Says(string args)
        {
            Map map = Find.CurrentMap;
            IntVec3 c = CellOf(args);
            var des = new Designator_PaintGraffitiMark();
            AcceptanceReport rep = des.CanDesignateCell(c);
            return "SAYS " + (rep.Accepted ? "accepted" : rep.Reason) + " | stub " + GraffitiJobUtility.FaceTooShort(c, map) + " | onFace " + GraffitiJobUtility.OnFace(c, map)
                + " | run " + GraffitiJobUtility.FaceRun(c, map);
        }

        /// <summary>"x,z": take down the one wall cell here (as a deconstruct would). -> UNWALL1 what went</summary>
        public static string Unwall1(string args)
        {
            Map map = Find.CurrentMap;
            IntVec3 c = CellOf(args);
            Building b = c.GetEdifice(map);
            if (b == null) return "REFUSED no building at " + c;
            string what = b.def.defName;
            b.Destroy(DestroyMode.Deconstruct);
            return "UNWALL1 " + what + " @" + c.x + "," + c.z;
        }

        /// <summary>"x,z": place a blueprint of a granite wall here. -> BLUEPRINT placed</summary>
        public static string Blueprint(string args)
        {
            Map map = Find.CurrentMap;
            IntVec3 c = CellOf(args);
            GenConstruct.PlaceBlueprintForBuild(ThingDefOf.Wall, c, map, Rot4.North, Faction.OfPlayer, ThingDefOf.BlocksGranite);
            return "BLUEPRINT wall @" + c.x + "," + c.z + " | rebuild stands " + Filth_Mark.RebuildStands(c, map);
        }

        /// <summary>"n": the game's own archive (letters and messages the player can scroll back to), newest n. -> HISTORY lines</summary>
        public static string History(string args)
        {
            int n = int.TryParse(args, out int k) ? k : 15;
            var all = Find.Archive.ArchivablesListForReading;
            return "HISTORY " + all.Count + "\n" + string.Join("\n", all.Skip(Math.Max(0, all.Count - n)).Select(a => a.CreatedTicksGame + " " + a.ArchivedLabel));
        }

        /// <summary>" ": the mod's own trace, newest 60 lines. -> TRACE lines</summary>
        public static string Trace(string args)
        {
            var f = typeof(GraffitiSocial).GetField("trace", BindingFlags.Static | BindingFlags.NonPublic | BindingFlags.Public);
            var list = f?.GetValue(null) as System.Collections.IEnumerable;
            return "TRACE\n" + (list == null ? "-" : string.Join("\n", list.Cast<object>().Select(o => o.ToString())));
        }

        /// <summary>" ": the last "blood weathered away" message and the count. -> GONE n | text</summary>
        public static string Gone(string args)
        {
            return "GONE " + RaiderLure.Faded + " | " + RaiderLure.LastGone;
        }
    }
}
