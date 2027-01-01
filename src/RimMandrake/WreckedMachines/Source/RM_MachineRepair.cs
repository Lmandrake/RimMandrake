// The repair on the machine (DESIGN.md "The repair on the machine"): one RM_RepairRecord per machine, the repair and cancel
// gizmos, the inspect text, the give-back of delivered materials (cancel, uninstall, destruction) and the swap to the next level.
// Every rule lives in the kernel (Kernel/RM_WreckedMachinesRepair.cs); this file only reads the game and calls it.
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.WreckedMachines
{
    /// <summary>The XML puts this on every Wrecked and Kludged level def, with no fields.</summary>
    public class CompProperties_WreckedMachine : CompProperties
    {
        public CompProperties_WreckedMachine()
        {
            compClass = typeof(CompWreckedMachine);
        }
    }

    [StaticConstructorOnStartup]
    internal static class RM_RepairTex
    {
        // Both paths are base-game textures (read in RimWorld.TexCommand and Building_GeneAssembler).
        public static readonly Texture2D Repair = ContentFinder<Texture2D>.Get("UI/Commands/Install");
        public static readonly Texture2D Cancel = ContentFinder<Texture2D>.Get("UI/Designators/Cancel");
    }

    /// <summary>The in-memory log of level changes since the game started, read by the proof type (SignalLog).</summary>
    public static class RM_LevelLog
    {
        public static readonly List<string> Lines = new List<string>();

        public static void Add(Thing t, int from, int to)
        {
            int tick = Find.TickManager != null ? Find.TickManager.TicksGame : 0;
            Lines.Add("SIGNAL " + t.ThingID + " | from " + RM_WreckedMachinesRepair.LevelName(from) + " | to "
                + RM_WreckedMachinesRepair.LevelName(to) + " | tick " + tick.ToString(CultureInfo.InvariantCulture));
            if (Lines.Count > 500) Lines.RemoveAt(0);
        }
    }

    public class CompWreckedMachine : ThingComp
    {
        public const string LevelChangedSignal = "RM_WM_LevelChanged";

        public RM_RepairRecord rec = new RM_RepairRecord();

        public RM_MachineLineDef Line => RM_MachineLines.LineOf(parent.def, out _);

        public int Level
        {
            get
            {
                RM_MachineLines.LineOf(parent.def, out int l);
                return l;
            }
        }

        public bool Active => RM_WreckedMachinesRepair.Active(rec);

        /// <summary>The player has ordered it uninstalled, deconstructed or moved: the repair makes way at once (WM-R5), and the
        /// despawn gives the materials back.</summary>
        public bool ToBeMoved => parent.Spawned && (parent.Map.designationManager.DesignationOn(parent, DesignationDefOf.Uninstall) != null
            || parent.Map.designationManager.DesignationOn(parent, DesignationDefOf.Deconstruct) != null
            || InstallBlueprintUtility.ExistingBlueprintFor(parent) != null);

        /// <summary>The def the open repair leads to (null with no repair under way).</summary>
        public ThingDef TargetDef => Active ? RM_MachineLines.DefAt(Line, rec.target) : null;

        public static bool GroundOk(Thing t, ThingDef next)
        {
            if (next == null || t == null || !t.Spawned) return false;
            return GenConstruct.CanBuildOnTerrain(next, t.Position, t.Map, t.Rotation, t);
        }

        /// <summary>The site of the open repair is ok: the line is on, the machine stands, and its ground is the next level's.</summary>
        public bool SiteOk()
        {
            return RM_MachineLines.IsOn(Line) && parent.Spawned && GroundOk(parent, TargetDef);
        }

        public static bool ProjectDone(ResearchProjectDef p)
        {
            return WreckedMachinesSettings.skipRestorationResearch || p == null || p.IsFinished;
        }

        /// <summary>The colony holds the scarce parts the step needs: enough Ancient Components lie on the map. A forbidden one
        /// counts: the order is taken and waits for it like any other material, and the machine and the alert say so (review_003
        /// WM3-1: refusing the order left the player nothing to see).</summary>
        public bool ComponentAtHand(int step)
        {
            if (!parent.Spawned) return false;
            int need = 0;
            ThingDef comp = null;
            foreach (ThingDefCountClass e in RM_MachineLines.StepCost(Line, step))
                if (e.thingDef.defName == RM_MachineLines.AncientComponent)
                {
                    need += e.count;
                    comp = e.thingDef;
                }
            if (comp == null) return true;
            int have = 0;
            foreach (Thing t in parent.Map.listerThings.ThingsOfDef(comp))
                if (!t.Fogged()) have += t.stackCount;      // one nobody has found yet is not at hand
            return have - PromisedElsewhere(parent, comp, null) >= need;    // review_004 WM4-5: a part is promised once
        }

        /// <summary>How many of `def` the other open repairs on this machine's map still wait for. With `before` set, only the
        /// orders of machines whose id is lower count (a tie-break for two orders that share one part, from saves before 0.2.4).</summary>
        public static int PromisedElsewhere(Thing self, ThingDef def, int? before)
        {
            if (self == null || !self.Spawned || def == null) return 0;
            int n = 0;
            foreach (Building b in self.Map.listerBuildings.allBuildingsColonist)
            {
                if (b == self) continue;
                if (before.HasValue && b.thingIDNumber >= before.Value) continue;
                CompWreckedMachine c = b.GetComp<CompWreckedMachine>();
                if (c == null || !c.Active || !RM_MachineLines.IsOn(c.Line)) continue;     // review_006 WM6-9: a line that is off waits for nothing
                n += RM_WreckedMachinesRepair.Missing(c.rec, def.defName);
            }
            return n;
        }

        public int Blocks(out ResearchProjectDef project, out ThingDef next)
        {
            RM_MachineLineDef line = Line;
            int level = Level;
            int step = level + 1;
            project = RM_MachineLines.ProjectFor(line, step);
            next = level >= RM_WreckedMachinesKernel.Wrecked && level < RM_WreckedMachinesKernel.Refurbished
                ? RM_MachineLines.DefAt(line, step) : null;
            bool needs = RM_MachineLines.NeedsComponent(line, step);
            return RM_WreckedMachinesRepair.OrderBlocks(level, RM_MachineLines.IsOn(line), parent.Spawned, rec, ProjectDone(project),
                GroundOk(parent, next), needs, needs && ComponentAtHand(step));
        }

        /// <summary>One sentence per block, in the words the validator reads ("research", "floor", "component").</summary>
        public static string Reasons(int blocks, ResearchProjectDef project, ThingDef next)
        {
            var s = new List<string>();
            if ((blocks & RM_WreckedMachinesRepair.Research) != 0)
                s.Add("Needs the research project " + (project != null ? project.LabelCap.ToString() : "?") + ".");
            if ((blocks & RM_WreckedMachinesRepair.Ground) != 0)
            {
                s.Add("The machine must stand on " + RM_GradeText.GroundName(next) + " under every cell.");
                string r = RM_GradeText.GroundResearch(next);
                if (r.Length > 0) s.Add("To lay the floor, research " + r + ".");
            }
            if ((blocks & RM_WreckedMachinesRepair.Component) != 0)
                s.Add("Needs an Ancient Component on the map that no other open repair is waiting for.");
            return string.Join(" ", s);
        }

        public bool GiveOrder()
        {
            int blocks = Blocks(out _, out _);
            int step = Level + 1;
            List<ThingDefCountClass> cost = RM_MachineLines.StepCost(Line, step);
            if (parent.Faction == null && blocks == 0) parent.SetFaction(Faction.OfPlayer);     // who repairs it, owns it
            return RM_WreckedMachinesRepair.Order(Level, blocks, rec, cost.Select(c => c.thingDef.defName).ToList(),
                cost.Select(c => c.count).ToList(), RM_MachineLines.StepWork(Line, step));
        }

        public void CancelOrder()
        {
            List<KeyValuePair<string, int>> back = RM_WreckedMachinesRepair.Cancel(rec);
            if (parent.Spawned) GiveBack(back, parent.Position, parent.Map);
        }

        public static void GiveBack(List<KeyValuePair<string, int>> back, IntVec3 at, Map map)
        {
            if (back == null || map == null) return;
            foreach (var kv in back)
            {
                ThingDef d = DefDatabase<ThingDef>.GetNamedSilentFail(kv.Key);
                if (d == null)
                {
                    Log.Warning("[WreckedMachines] cannot give back " + kv.Value + " of unknown def " + kv.Key);
                    continue;
                }
                int left = kv.Value;
                while (left > 0)
                {
                    int n = Mathf.Min(left, Mathf.Max(1, d.stackLimit));
                    Thing t = ThingMaker.MakeThing(d, d.MadeFromStuff ? GenStuff.DefaultStuffFor(d) : null);
                    t.stackCount = n;
                    GenPlace.TryPlaceThing(t, at, map, ThingPlaceMode.Near);
                    left -= n;
                }
            }
        }

        /// <summary>Put `count` of `def` into the repair; returns how many the record took.</summary>
        public int Deliver(ThingDef def, int count)
        {
            return RM_WreckedMachinesRepair.Deliver(rec, def.defName, count, SiteOk());
        }

        /// <summary>Add work. When the work completes the machine is swapped; the new thing is returned (else null).</summary>
        public Thing DoWork(float amount)
        {
            RM_LevelChange ch = RM_WreckedMachinesRepair.Work(Level, rec, amount, SiteOk());
            return ch.changed ? Swap(ch.from, ch.to) : null;
        }

        /// <summary>Swap this machine for the def of level `to`: same cells, facing, faction, health share and thing id number. The
        /// record is already empty (the kernel cleared it), so the despawn gives nothing back.</summary>
        public Thing Swap(int from, int to)
        {
            ThingDef next = RM_MachineLines.DefAt(Line, to);
            if (next == null || !parent.Spawned) return null;
            Map map = parent.Map;
            IntVec3 pos = parent.Position;
            Rot4 rot = parent.Rotation;
            Faction faction = parent.Faction;
            float hp = parent.def.useHitPoints && parent.MaxHitPoints > 0 ? (float)parent.HitPoints / parent.MaxHitPoints : 1f;
            int id = parent.thingIDNumber;
            ThingDef stuff = parent.Stuff;
            bool selected = Find.Selector != null && Find.Selector.IsSelected(parent);
            CompPower wire = parent.GetComp<CompPower>()?.connectParent;     // review_004 WM4-2: the line it hangs on
            rec = new RM_RepairRecord();
            RM_CarryOver keep = null;                   // review_006 WM6-5, WM6-6: jobs, load, field, switches
            try { keep = RM_CarryOver.Take(parent, next); }
            catch (System.Exception e) { Log.Error("[WreckedMachines] could not take the settings of " + parent.ThingID + " along: " + e); }
            parent.Destroy(DestroyMode.Vanish);

            Thing t = ThingMaker.MakeThing(next, next.MadeFromStuff ? (stuff ?? GenStuff.DefaultStuffFor(next)) : null);
            t.thingIDNumber = id;                       // before anything keys a dictionary on it (its hash is the id)
            if (faction != null) t.SetFaction(faction);
            try { keep?.Give(t); }
            catch (System.Exception e) { Log.Error("[WreckedMachines] could not give " + t.ThingID + " its old settings: " + e); }
            GenSpawn.Spawn(t, pos, map, rot, WipeMode.VanishOrMoveAside);   // moves items aside, wipes none
            KeepWire(t, wire);
            keep?.Settle(t);
            if (t.def.useHitPoints)
                t.HitPoints = Mathf.Clamp(Mathf.RoundToInt(hp * t.MaxHitPoints), 1, t.MaxHitPoints);
            if (selected) Find.Selector.Select(t, playSound: false, forceDesignatorDeselect: false);
            Find.SignalManager.SendSignal(new Signal(LevelChangedSignal, new NamedArgument(t, "SUBJECT"),
                new NamedArgument(RM_WreckedMachinesRepair.LevelName(from), "FROM"),
                new NamedArgument(RM_WreckedMachinesRepair.LevelName(to), "TO")));
            RM_LevelLog.Add(t, from, to);
            return t;
        }

        /// <summary>review_004 WM4-2: the repaired machine hangs on the same line at once. Vanilla's spawn looks for a carrier only
        /// within 6 cells of the machine's centre, while a carrier wires a machine from 6 cells of the carrier: a machine wired from the
        /// carrier's side stood off the grid after its repair until a reload. Try vanilla's own pick first, then the old wire.</summary>
        public static void KeepWire(Thing t, CompPower wire)
        {
            CompPower p = (t as ThingWithComps)?.GetComp<CompPower>();
            if (p == null || !t.Spawned || !t.def.ConnectToPower) return;
            if (p.connectParent == null) PowerConnectionMaker.TryConnectToAnyPowerNet(p);
            if (p.connectParent == null && wire != null && wire.parent.Spawned && !wire.parent.Destroyed && wire.TransmitsPowerNow
                && wire.parent.Map == t.Map)
                p.ConnectToTransmitter(wire);
        }

        public override void PostDeSpawn(Map map, DestroyMode mode = DestroyMode.Vanish)
        {
            base.PostDeSpawn(map, mode);
            // Uninstall (MakeMinified despawns), every destroy mode and any other despawn: delivered materials come back.
            // A gravship's flight despawns with WillReplace and lands the same machine again: its repair flies along.
            if (Active && (mode != DestroyMode.WillReplace || parent.Destroyed)) GiveBack(RM_WreckedMachinesRepair.Cancel(rec), parent.Position, map);
        }

        public override IEnumerable<Gizmo> CompGetGizmosExtra()
        {
            foreach (Gizmo g in base.CompGetGizmosExtra()) yield return g;
            if (parent.Faction != null && parent.Faction != Faction.OfPlayer) yield break;
            int blocks = Blocks(out ResearchProjectDef project, out ThingDef next);
            if (RM_WreckedMachinesRepair.OrderOffered(blocks))
            {
                string to = RM_WreckedMachinesRepair.LevelName(Level + 1);
                var c = new Command_Action
                {
                    defaultLabel = "Repair to " + to,
                    defaultDesc = "Order a repair of this machine to the " + to + " level. Colonists carry the materials in ("
                        + CostText(RM_MachineLines.StepCost(Line, Level + 1)) + ") and then work on it where it stands."
                        + (RM_MachineLines.Movable(Line, Level) && !RM_MachineLines.Movable(Line, Level + 1)
                            ? " A " + to + " one cannot be uninstalled and moved"
                                + (Level + 2 <= RM_WreckedMachinesKernel.Refurbished && RM_MachineLines.Movable(Line, Level + 2)
                                    ? "; a " + RM_WreckedMachinesRepair.LevelName(Level + 2) + " one can." : ".") : ""),
                    icon = RM_RepairTex.Repair,
                    action = () => GiveOrder()
                };
                if (!RM_WreckedMachinesRepair.OrderAvailable(blocks)) c.Disable(Reasons(blocks, project, next));
                yield return c;
            }
            if (Active)
                yield return new Command_Action
                {
                    defaultLabel = "Cancel repair",
                    defaultDesc = "Cancel the repair. Every delivered material comes back beside the machine; the work done is lost.",
                    icon = RM_RepairTex.Cancel,
                    action = CancelOrder
                };
        }

        private static string CostText(List<ThingDefCountClass> cost)
        {
            if (cost.Count == 0) return "none";
            return string.Join(", ", cost.Select(c => c.count + " " + Counted(c.thingDef, c.count)));
        }

        /// <summary>"steel", "component" or "components": steel and silver are counted by weight and have no plural.</summary>
        private static string Counted(ThingDef d, int n)
        {
            return n > 1 && (!d.IsStuff || d == ThingDefOf.ComponentIndustrial) ? Find.ActiveLanguageWorker.Pluralize(d.label, n) : d.label;
        }

        /// <summary>CompGradeSpeed says how a patched machine works, in place of the line on its condition.</summary>
        public bool SpeedSpeaks => !Active && RM_MachineLines.IsOn(Line) && Level == RM_WreckedMachinesKernel.Kludged && !FloorWrong;

        /// <summary>No repair is open, there is a next level, and the machine stands on ground that will not carry it.</summary>
        private bool FloorWrong
        {
            get
            {
                if (Active || !parent.Spawned || Level >= RM_WreckedMachinesKernel.Refurbished) return false;
                ThingDef next = RM_MachineLines.DefAt(Line, Level + 1);
                return next != null && !GroundOk(parent, next);
            }
        }

        /// <summary>The one thing a person standing there would notice. Every figure is on the card (SpecialDisplayStats).</summary>
        public override string CompInspectStringExtra()
        {
            if (!RM_MachineLines.IsOn(Line)) return "RM_WreckedMachines_Pane_LineOff".Translate();
            if (Active) return RepairText();
            if (FloorWrong) return "RM_WreckedMachines_Pane_Floor".Translate();
            if (Level == RM_WreckedMachinesKernel.Wrecked) return "RM_WreckedMachines_Pane_Wreck".Translate();
            if (SpeedSpeaks && parent.TryGetComp<CompGradeSpeed>() != null) return null;
            bool runs = parent.TryGetComp<CompPowerTrader>()?.PowerOn ?? true;
            if (Level == RM_WreckedMachinesKernel.Kludged)
                return (runs ? "RM_WreckedMachines_Pane_Kludged_Runs" : "RM_WreckedMachines_Pane_Kludged_Still").Translate();
            return (runs ? "RM_WreckedMachines_Pane_Refurbished_Runs" : "RM_WreckedMachines_Pane_Refurbished_Still").Translate();
        }

        private string RepairText()
        {
            bool allHere = rec.phase == RM_WreckedMachinesRepair.Working;
            switch (RM_RepairWait.Reason(this))
            {
                case RM_WaitReason.Ground: return "RM_WreckedMachines_Pane_Floor".Translate();
                case RM_WaitReason.TakenUp: return "RM_WreckedMachines_Pane_TakenUp".Translate();
                case RM_WaitReason.Forbidden: return "RM_WreckedMachines_Pane_Forbidden".Translate();
                case RM_WaitReason.NoHands:
                    return (allHere ? "RM_WreckedMachines_Pane_NoHands" : "RM_WreckedMachines_Pane_NoHandsNoParts").Translate();
            }
            if (!allHere) return "RM_WreckedMachines_Pane_Parts".Translate(PartsWanted());
            return (rec.workDone > 0f ? "RM_WreckedMachines_Pane_Begun" : "RM_WreckedMachines_Pane_Builder").Translate();
        }

        /// <summary>The first two things not yet carried to it, those that nobody here can bring first, with their numbers: "40 more steel, and 2 components".</summary>
        private string PartsWanted()
        {
            var args = new List<NamedArgument>();
            List<string> first = RM_RepairWait.Shorts(this).Select(x => x.def.defName).ToList();
            foreach (string name in first.Concat(rec.defs.Where(n => !first.Contains(n))))
            {
                int miss = RM_WreckedMachinesRepair.Missing(rec, name);
                if (miss <= 0) continue;
                if (args.Count == 4) return "RM_WreckedMachines_Parts_More".Translate(args.ToArray());
                ThingDef d = DefDatabase<ThingDef>.GetNamedSilentFail(name);
                args.Add(miss);
                args.Add(d == null ? name : Counted(d, miss));
            }
            return (args.Count > 2 ? "RM_WreckedMachines_Parts_Two" : "RM_WreckedMachines_Parts_One").Translate(args.ToArray());
        }

        public override IEnumerable<StatDrawEntry> SpecialDisplayStats()
        {
            string level = RM_WreckedMachinesRepair.LevelName(Level);
            string about = Level == RM_WreckedMachinesKernel.Wrecked ? "RM_WreckedMachines_Card_Condition_Wrecked"
                : Level == RM_WreckedMachinesKernel.Kludged ? "RM_WreckedMachines_Card_Condition_Kludged" : "RM_WreckedMachines_Card_Condition_Refurbished";
            yield return Row("RM_WreckedMachines_Card_Condition_Label".Translate(), level, about, 4010);
            if (!RM_MachineLines.IsOn(Line))
                yield return Row("RM_WreckedMachines_Card_Line_Label".Translate(), "RM_WreckedMachines_Card_Line_Value".Translate(), "RM_WreckedMachines_Card_Line_Desc", 4009);
            ThingDef next = Active ? TargetDef : Level < RM_WreckedMachinesKernel.Refurbished ? RM_MachineLines.DefAt(Line, Level + 1) : null;
            if (next != null && (RM_GradeText.NeedsFactoryFloor(next) || parent.Spawned && !GroundOk(parent, next)))
                yield return Row("RM_WreckedMachines_Card_Floor_Label".Translate(), RM_GradeText.GroundName(next), "RM_WreckedMachines_Card_Floor_Desc", 4008);
            if (!Active) yield break;
            yield return Row("RM_WreckedMachines_Card_Repair_Label".Translate(),
                "RM_WreckedMachines_Card_Repair_Value".Translate(RM_WreckedMachinesRepair.LevelName(rec.target)), "RM_WreckedMachines_Card_Repair_Desc", 4007);
            var parts = new List<string>();
            for (int i = 0; i < rec.defs.Length; i++)
                parts.Add("RM_WreckedMachines_Card_Delivered_Item".Translate(
                    DefDatabase<ThingDef>.GetNamedSilentFail(rec.defs[i])?.label ?? rec.defs[i], rec.delivered[i], rec.need[i]));
            yield return Row("RM_WreckedMachines_Card_Delivered_Label".Translate(),
                parts.Count > 0 ? string.Join(", ", parts) : "RM_WreckedMachines_Card_Delivered_None".Translate().ToString(), "RM_WreckedMachines_Card_Delivered_Desc", 4006);
            yield return Row("RM_WreckedMachines_Card_Work_Label".Translate(),
                "RM_WreckedMachines_Card_Work_Value".Translate(Mathf.FloorToInt(rec.workDone), Mathf.CeilToInt(rec.workTotal)), "RM_WreckedMachines_Card_Work_Desc", 4005);
            foreach (RM_Short x in RM_RepairWait.Shorts(this))
            {
                yield return Row("RM_WreckedMachines_Card_Short_Label".Translate(x.def.label), x.lacking.ToString(), "RM_WreckedMachines_Card_Short_Desc", 4004);
                var held = new List<string>();
                if (x.forbidden > 0) held.Add("RM_WreckedMachines_Card_Unusable_Forbidden".Translate(x.forbidden));
                if (x.far > 0) held.Add("RM_WreckedMachines_Card_Unusable_Far".Translate(x.far));
                if (held.Count > 0)
                    yield return Row("RM_WreckedMachines_Card_Unusable_Label".Translate(x.def.LabelCap), string.Join(", ", held), "RM_WreckedMachines_Card_Unusable_Desc", 4003);
                if (x.promised > 0)
                    yield return Row("RM_WreckedMachines_Card_Promised_Label".Translate(x.def.LabelCap), x.promised.ToString(), "RM_WreckedMachines_Card_Promised_Desc", 4002);
            }
        }

        private static StatDrawEntry Row(string label, string value, string aboutKey, int order) =>
            new StatDrawEntry(StatCategoryDefOf.Building, label, value, aboutKey.Translate(), order);

        public override void PostExposeData()
        {
            base.PostExposeData();
            string text = Scribe.mode == LoadSaveMode.Saving ? RM_WreckedMachinesRepair.Save(rec) : "";
            Scribe_Values.Look(ref text, "rmRepair", "");
            if (Scribe.mode == LoadSaveMode.LoadingVars)
            {
                rec = RM_WreckedMachinesRepair.Load(text, out bool ok) ?? new RM_RepairRecord();
                if (!ok) Log.Error("[WreckedMachines] the saved repair of " + parent.ThingID + " did not read back; the order is dropped: " + text);
            }
        }
    }
}
