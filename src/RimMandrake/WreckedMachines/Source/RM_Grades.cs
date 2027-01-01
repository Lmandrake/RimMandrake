// What a grade tells the player (review 001: WM-R2, WM-R6, WM-R8, WM-R9).
//   its speed     one plain inspect line, and the figures on the information card, on every Kludged and Refurbished machine that works by speed, and the same number
//                 in its description; read from the same ratio that the machine runs by, so a moved slider moves the words
//   its ground    a wreck whose next level needs factory floor says so from the start, and a refused order names the research
//   its line off  with the line switched off in Mod Settings the study sentence leaves the description
//   its wait      why an ordered repair does not go on (RM_RepairWait), on the machine and as an alert
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using PipeSystem;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI;

namespace RimMandrake.WreckedMachines
{
    /// <summary>Added in code (RM_GradeText.AddSpeedComps) to each Kludged and Refurbished def that works by speed.</summary>
    public class CompProperties_GradeSpeed : CompProperties
    {
        public CompProperties_GradeSpeed() { compClass = typeof(CompGradeSpeed); }
    }

    public class CompGradeSpeed : ThingComp
    {
        public override string CompInspectStringExtra()
        {
            // An open repair and a line that is off have the pane to themselves: CompWreckedMachine speaks.
            CompWreckedMachine c = parent.TryGetComp<CompWreckedMachine>();
            if (c != null && !c.SpeedSpeaks) return null;
            if (HereFactor() >= 0f) return "RM_WreckedMachines_Pane_Speed_Room".Translate();
            float ratio = RM_ProcessLists.RatioOf(parent.def);
            if (ratio < AboutHalfFrom) return "RM_WreckedMachines_Pane_Speed_Fraction".Translate();
            return (ratio < MostFrom ? "RM_WreckedMachines_Pane_Speed_Half" : "RM_WreckedMachines_Pane_Speed_Most").Translate();
        }

        /// <summary>The words for the pace of a patched machine: from this share on "about half", from the next on "a little slower".
        /// The level's slider runs from 0.05 to 0.6 and starts at 0.2.</summary>
        private const float AboutHalfFrom = 0.4f, MostFrom = 0.6f;

        /// <summary>The whole work speed here when the machine stands outside its proper room, else -1.</summary>
        private float HereFactor()
        {
            CompAdvancedResourceProcessor p = parent.TryGetComp<CompAdvancedResourceProcessor>();
            if (p == null || !parent.Spawned) return -1f;
            float all = p.GetNotInRoomRoleFactor(parent);      // patched: the room's factor times the ratio
            return all < RM_ProcessLists.RatioOf(parent.def) - 0.001f ? all : -1f;
        }

        public override IEnumerable<StatDrawEntry> SpecialDisplayStats()
        {
            yield return new StatDrawEntry(StatCategoryDefOf.Building, "RM_WreckedMachines_Card_Speed_Label".Translate(),
                RM_ProcessLists.RatioOf(parent.def).ToStringPercent(), "RM_WreckedMachines_Card_Speed_Desc".Translate(), 4000);
            float here = HereFactor();
            if (here >= 0f)
                yield return new StatDrawEntry(StatCategoryDefOf.Building, "RM_WreckedMachines_Card_Room_Label".Translate(), here.ToStringPercent(),
                    "RM_WreckedMachines_Card_Room_Desc".Translate(), 3999);
        }
    }

    public static class RM_GradeText
    {
        private const string FactoryFloor = "FactoryFloor", ConverterProps = "CompProperties_LiquidConverter";
        private static readonly Dictionary<ThingDef, string> Shipped = new Dictionary<ThingDef, string>();
        private static readonly FieldInfo DetailedCache = HarmonyLib.AccessTools.Field(typeof(ThingDef), "descriptionDetailedCached");

        /// <summary>FlowWorks' converter (the distillation module), by name: this mod does not compile against FlowWorks.</summary>
        private static CompProperties Converter(ThingDef d) => d?.comps?.FirstOrDefault(c => c.GetType().Name == ConverterProps);

        private static bool WorksBySpeed(ThingDef d)
        {
            return d != null && (d.HasComp(typeof(CompAdvancedResourceProcessor)) || Converter(d) != null
                || typeof(VanillaFurnitureExpandedFactory.Building_Autofarmer).IsAssignableFrom(d.thingClass));
        }

        /// <summary>Once, at startup, before any map is loaded.</summary>
        public static void AddSpeedComps()
        {
            foreach (RM_MachineLineDef l in RM_MachineLines.All)
                foreach (ThingDef d in new[] { l.kludged, l.refurbished })
                    if (WorksBySpeed(d) && !d.HasComp(typeof(CompGradeSpeed))) d.comps.Add(new CompProperties_GradeSpeed());
        }

        /// <summary>At startup and whenever settings close.</summary>
        public static void Apply()
        {
            foreach (RM_MachineLineDef l in RM_MachineLines.All)
                foreach (ThingDef d in new[] { l.wrecked, l.kludged, l.refurbished })
                {
                    if (d == null) continue;
                    if (!Shipped.TryGetValue(d, out string text)) Shipped[d] = text = d.description ?? "";
                    CompProperties conv = d == l.wrecked ? null : Converter(d);
                    if (conv != null) conv.GetType().GetField("tierRate")?.SetValue(conv, RM_ProcessLists.RatioOf(d));
                    d.description = Text(l, d, text);
                    DetailedCache?.SetValue(d, null);
                }
        }

        private static string Text(RM_MachineLineDef l, ThingDef d, string text)
        {
            if (!RM_MachineLines.IsOn(l))
            {
                // the paragraph about study and repair goes; whether the machine can be carried stays true
                List<string> keep = text.Split(new[] { "\n\n" }, System.StringSplitOptions.None).ToList();
                for (int i = 0; i < keep.Count; i++)
                    if (keep[i].StartsWith("A researcher can study")) keep[i] = keep[i].Contains("It can be carried.") ? "It can be carried." : "";
                text = string.Join("\n\n", keep.Where(p => p.Length > 0));
            }
            else if (d == l.wrecked && NeedsFactoryFloor(l.kludged))
                text += "\n\nThe repair needs " + GroundName(l.kludged) + " under the whole machine.";
            if (d != l.wrecked && WorksBySpeed(d))
            {
                string pct = RM_ProcessLists.RatioOf(d).ToStringPercent();
                const string all = "It does everything the original did.";
                text = text.Contains(all) ? text.Replace(all, "It does everything the original did, at " + pct + " of its speed.")
                    : text + "\n\nIt works at " + pct + " of the original's speed.";
            }
            return text;
        }

        public static bool NeedsFactoryFloor(ThingDef next) => next?.terrainAffordanceNeeded?.defName == FactoryFloor;

        /// <summary>The ground a level needs, in words: "factory floor or a ship's deck" where the deck carries it too.</summary>
        public static string GroundName(ThingDef next)
        {
            TerrainAffordanceDef a = next?.terrainAffordanceNeeded;
            string g = a == null || a.label.NullOrEmpty() ? "factory floor" : a.label;
            if (!NeedsFactoryFloor(next)) return "ground rated " + g;
            TerrainDef deck = DefDatabase<TerrainDef>.GetNamedSilentFail("Substructure");
            return deck?.affordances != null && deck.affordances.Contains(a) ? g + " or substructure" : g;
        }

        /// <summary>The unfinished research that stands before the player can lay that ground, first to do first; "" when none does.</summary>
        public static string GroundResearch(ThingDef next)
        {
            TerrainAffordanceDef a = next?.terrainAffordanceNeeded;
            if (a == null || !NeedsFactoryFloor(next)) return "";
            List<ResearchProjectDef> best = null;
            foreach (TerrainDef t in DefDatabase<TerrainDef>.AllDefsListForReading)
            {
                if (t.designationCategory == null || t.isFoundation || t.affordances == null || !t.affordances.Contains(a)) continue;
                var todo = new List<ResearchProjectDef>();
                foreach (ResearchProjectDef p in t.researchPrerequisites ?? new List<ResearchProjectDef>()) Collect(p, todo);
                if (best == null || todo.Count < best.Count) best = todo;
            }
            return best == null || best.Count == 0 ? "" : string.Join(", then ", best.Select(p => p.LabelCap.ToString()));
        }

        private static void Collect(ResearchProjectDef p, List<ResearchProjectDef> todo)
        {
            if (p == null || p.IsFinished || todo.Contains(p)) return;
            if (p.prerequisites != null) foreach (ResearchProjectDef q in p.prerequisites) Collect(q, todo);
            if (!todo.Contains(p)) todo.Add(p);
        }
    }

    /// <summary>What holds an ordered repair up, in the order it is asked.</summary>
    public enum RM_WaitReason { None, LineOff, Ground, TakenUp, Forbidden, NoHands, Parts }

    /// <summary>One material that a repair waits for and nobody can bring now.</summary>
    public struct RM_Short
    {
        public ThingDef def;
        public int lacking, forbidden, far, promised;
    }

    /// <summary>Why an ordered repair does not go on.</summary>
    public static class RM_RepairWait
    {
        /// <summary>One line for the alert, with every figure, or null while nothing holds the repair up.</summary>
        public static string Why(CompWreckedMachine c)
        {
            switch (Reason(c))
            {
                case RM_WaitReason.LineOff: return "The repair waits because this machine is turned off in Wrecked Machines Mod Settings. Turn it back on under Ancient machines to continue, or cancel the repair to recover its delivered materials.";
                case RM_WaitReason.Ground: return "The repair waits: the ground is wrong for the next level.";
                case RM_WaitReason.TakenUp: return "The repair has stopped: this machine is ordered to be taken up. Its materials come back then.";
                case RM_WaitReason.Forbidden: return "The repair waits: this machine is forbidden.";
                case RM_WaitReason.NoHands: return "The repair waits: no colonist here is set to Construction work.";
                case RM_WaitReason.Parts: return "The repair waits for " + string.Join(", ", Shorts(c).Select(InWords)) + ".";
                default: return null;
            }
        }

        private static string InWords(RM_Short x)
        {
            var notes = new List<string>();
            if (x.forbidden > 0) notes.Add(x.forbidden + " on the map forbidden");
            if (x.far > 0) notes.Add(x.far + " on the map out of reach");
            if (x.promised > 0) notes.Add(x.promised + " more wanted by another repair");
            return x.def.label + " x" + x.lacking + (notes.Count > 0 ? " (" + string.Join("; ", notes) + ")" : "");
        }

        public static RM_WaitReason Reason(CompWreckedMachine c)
        {
            if (!c.Active || !c.parent.Spawned) return RM_WaitReason.None;
            if (!RM_MachineLines.IsOn(c.Line)) return RM_WaitReason.LineOff;
            if (!CompWreckedMachine.GroundOk(c.parent, c.TargetDef)) return RM_WaitReason.Ground;
            if (c.ToBeMoved) return RM_WaitReason.TakenUp;
            if (c.parent.IsForbidden(Faction.OfPlayer)) return RM_WaitReason.Forbidden;
            Map map = c.parent.Map;
            bool hands = false;
            foreach (Pawn p in map.mapPawns.FreeColonistsSpawned)
                if (p.workSettings != null && p.workSettings.EverWork && p.workSettings.WorkIsActive(WorkTypeDefOf.Construction)) { hands = true; break; }
            if (!hands) return RM_WaitReason.NoHands;
            return Shorts(c).Count > 0 ? RM_WaitReason.Parts : RM_WaitReason.None;
        }

        /// <summary>The materials the open repair truly lacks: what lies free on the map does not cover what is missing.</summary>
        public static List<RM_Short> Shorts(CompWreckedMachine c)
        {
            var waits = new List<RM_Short>();
            if (!c.Active || !c.parent.Spawned || c.rec.phase != RM_WreckedMachinesRepair.Ordered) return waits;
            Map map = c.parent.Map;
            foreach (string name in c.rec.defs)
            {
                int miss = RM_WreckedMachinesRepair.Missing(c.rec, name);
                ThingDef d = miss > 0 ? DefDatabase<ThingDef>.GetNamedSilentFail(name) : null;
                if (d == null) continue;
                int free = 0, forbidden = 0, far = 0;
                foreach (Thing t in map.listerThings.ThingsOfDef(d))
                {
                    if (t.Fogged()) continue;
                    if (t.IsForbidden(Faction.OfPlayer)) forbidden += t.stackCount;
                    else if (!map.reachability.CanReach(t.Position, c.parent, PathEndMode.Touch, TraverseParms.For(TraverseMode.PassDoors))) far += t.stackCount;
                    else free += t.stackCount;
                }
                foreach (Pawn p in map.mapPawns.FreeColonistsSpawned)       // already in somebody's hands
                    if (p.carryTracker?.CarriedThing?.def == d) free += p.carryTracker.CarriedThing.stackCount;
                // review_005 WM5-3: a repair waits only for what it truly lacks; parts lying free count as its own until its
                // Jawa takes them, and another repair's wants are named only beside a real shortage, never as the reason.
                if (free >= miss) continue;
                waits.Add(new RM_Short { def = d, lacking = miss - free, forbidden = forbidden, far = far,
                    promised = CompWreckedMachine.PromisedElsewhere(c.parent, d, null) });
            }
            return waits;
        }
    }

    /// <summary>The game makes one of every Alert class by itself.</summary>
    public class Alert_MachineRepairWaits : Alert
    {
        private readonly List<Thing> waiting = new List<Thing>();
        private string text = "";

        public Alert_MachineRepairWaits()
        {
            defaultLabel = "Machine repair waits";
            defaultPriority = AlertPriority.Medium;
        }

        public override AlertReport GetReport()
        {
            waiting.Clear();
            text = "";
            foreach (Map m in Find.Maps)
                foreach (RM_MachineLineDef l in RM_MachineLines.All)
                {
                    Look(m, l.wrecked);
                    Look(m, l.kludged);
                }
            return AlertReport.CulpritsAre(waiting);
        }

        private void Look(Map m, ThingDef d)
        {
            if (d == null) return;
            foreach (Thing t in m.listerThings.ThingsOfDef(d))
            {
                CompWreckedMachine c = t.TryGetComp<CompWreckedMachine>();
                if (c == null || !c.Active || c.ToBeMoved) continue;
                string why = RM_RepairWait.Why(c);
                if (why == null) continue;
                waiting.Add(t);
                text += "\n\n" + t.LabelCap + ": " + why;
            }
        }

        public override TaggedString GetExplanation() => "A repair you ordered on an ancient machine is not going on." + text;
    }
}
