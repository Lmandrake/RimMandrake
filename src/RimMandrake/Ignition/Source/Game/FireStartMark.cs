// Fire-start map mark (bar fire_start_mark, Ignition 0.2.0).
// After a large fire, places a selectable RM_FireStartMark at the start cell whose inspect string says what a person sees
// of how it began; its information card says what lit it and how far it spread.
// Survives spread, extinction and reload; fades with the burn scar.
using System.Collections.Generic;
using System.Text.RegularExpressions;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.Ignition
{
    public class Thing_RM_FireStartMark : ThingWithComps
    {
        public string cause = "unknown";
        public string actor = "unknown";
        public int litTick = -1;
        public int placedTick = -1;
        public int burnedCells;
        /// <summary>The record of the fire in one plain line, saved with the mark for the proof to read. The pane and the card are
        /// made from cause, actor and burnedCells, so a mark from an older save shows the present words.</summary>
        public string inspectText = "";

        public void Initialize(string cause, string actor, int litTick, int placedTick, int burnedCells)
        {
            this.cause = RM_BurnRecordKernel.NormalizeCause(cause);
            this.actor = RM_BurnRecordKernel.NormalizeActor(actor);
            this.litTick = litTick;
            this.placedTick = placedTick;
            this.burnedCells = burnedCells;
            this.inspectText = RM_BurnRecordKernel.FormatInspect(this.cause, this.actor, this.burnedCells);
        }

        // ONE_CLICK_KEYS: RM_Ignition_Pane_FireMark_*
        public override string GetInspectString()
        {
            string baseText = base.GetInspectString();
            string line = PaneLine();
            return string.IsNullOrEmpty(baseText) ? line : baseText + "\n" + line;
        }

        private string PaneLine()
        {
            string words = RM_BurnRecordKernel.CauseWords(cause, actor, out string name);
            if (words == "Declared") return ("RM_Ignition_Pane_FireMark_" + words).Translate(name).Resolve();
            if (name == null) return ("RM_Ignition_Pane_FireMark_" + words).Translate().Resolve();
            // A device is always a kind of thing; its label comes with a capital first letter (ActorLabel).
            string called = WithArticle(words == "DeviceNamed" ? name.UncapitalizeFirst() : name);
            if (words == "CreatureNamed") called = called.CapitalizeFirst();
            return ("RM_Ignition_Pane_FireMark_" + words).Translate(called).Resolve();
        }

        /// <summary>"a fire-hawk" for a kind of thing; a proper name (capital first letter) stays as it is.</summary>
        private static string WithArticle(string name)
        {
            return char.IsUpper(name[0]) ? name : Find.ActiveLanguageWorker.WithIndefiniteArticle(name);
        }

        public override IEnumerable<StatDrawEntry> SpecialDisplayStats()
        {
            foreach (StatDrawEntry e in base.SpecialDisplayStats()) yield return e;
            string words = RM_BurnRecordKernel.CauseWords(cause, actor, out string name);
            string litBy = name == null ? ("RM_Ignition_FireMark_By_" + words).Translate() : ("RM_Ignition_FireMark_By_" + words).Translate(name);
            yield return RM_PaneText.Row(this, "RM_Ignition_FireMark_LitBy_Label".Translate(), litBy,
                "RM_Ignition_FireMark_LitBy_Report".Translate(), 0);
            if (burnedCells <= 0) yield break;
            yield return RM_PaneText.Row(this, "RM_Ignition_FireMark_Spread_Label".Translate(),
                "RM_Ignition_FireMark_Spread_Value".Translate(burnedCells), "RM_Ignition_FireMark_Spread_Report".Translate(), 1);
        }

        /// <summary>The short cause a person reads on the ground beside the mark ("Lit by lightning"), the first sentence of the
        /// inspect text without its full stop.</summary>
        public string LabelText => RM_BurnRecordKernel.FormatCauseLabel(cause, actor);

        /// <summary>Draws <see cref="LabelText"/> under the mark (called by the map component at play zoom, so a person who
        /// has never heard of the mark finds it and reads the cause without selecting it).</summary>
        public void DrawCauseLabel()
        {
            GenMapUI.DrawThingLabel(this, LabelText, new Color(1f, 0.82f, 0.55f));
        }

        public override void TickRare()
        {
            base.TickRare();
            if (!Spawned || Map == null) return;
            RM_IgnitionMapComponent comp = RM_IgnitionMapComponent.Of(Map);
            bool regrown = comp != null && Position.InBounds(Map) && comp.FuelRegrown(comp.Idx(Position));
            if (RM_BurnRecordKernel.ShouldFadeMark(placedTick, Find.TickManager.TicksGame, regrown))
                Destroy(DestroyMode.Vanish);
        }

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Values.Look(ref cause, "cause", "unknown");
            Scribe_Values.Look(ref actor, "actor", "unknown");
            Scribe_Values.Look(ref litTick, "litTick", -1);
            Scribe_Values.Look(ref placedTick, "placedTick", -1);
            Scribe_Values.Look(ref burnedCells, "burnedCells", 0);
            Scribe_Values.Look(ref inspectText, "inspectText", "");
        }
    }

    public partial class RM_IgnitionMapComponent
    {
        public const string FireStartMarkDefName = "RM_FireStartMark";

        private static ThingDef fireStartMarkDef;
        private static bool fireStartMarkDefLooked;
        internal RM_BurnRecordKernel burnRecord;

        private static ThingDef FireStartMarkDef
        {
            get
            {
                if (!fireStartMarkDefLooked)
                {
                    fireStartMarkDef = DefDatabase<ThingDef>.GetNamedSilentFail(FireStartMarkDefName);
                    fireStartMarkDefLooked = true;
                }
                return fireStartMarkDef;
            }
        }

        private void InitBurnRecord()
        {
            if (burnRecord == null) burnRecord = new RM_BurnRecordKernel();
        }

        internal void RecordFireOrigin(Cell2 origin, int tick, string cause, string actor)
        {
            InitBurnRecord();
            burnRecord.NoteOrigin(origin, tick, cause, actor);
        }

        internal void RecordFireSpread(Cell2 source, Cell2 target, int tick, string cause, string actor)
        {
            InitBurnRecord();
            burnRecord.NoteSpread(source, target, tick, cause, actor);
        }

        /// <summary>A scorched fire-start mark visually burns down the standing flammable non-tree plant on its origin
        /// cell so live grass blades never draw over the scorch ring while the fire burns; plants that regrow after the
        /// burn draw normally over the fading mark.</summary>
        public bool FireStartMarkHidesPlantAt(Plant p)
        {
            if (p == null || !p.Spawned || p.def.BaseFlammability <= 0f || p.def.plant == null || p.def.plant.IsTree) return false;
            ThingDef def = FireStartMarkDef;
            if (def == null || map.listerThings.ThingsOfDef(def).Count == 0) return false;
            IntVec3 pos = p.Position;
            if (!pos.InBounds(map)) return false;
            int idx = Idx(pos);
            bool burning = fireEdge != null && fireEdge.Fires.ContainsKey(C2(pos));
            if (!burning && FuelRegrown(idx)) return false;
            return pos.GetFirstThing(map, def) != null;
        }

        /// <summary>Draws each spawned mark's cause beside it while the camera is at Middle zoom or closer (the labels would
        /// crowd a far view). The mark's picture is a ring; the words are what tell a person it is the fire's start.</summary>
        public override void MapComponentOnGUI()
        {
            base.MapComponentOnGUI();
            if (!initialized || Find.CurrentMap != map || Event.current.type != EventType.Repaint) return;
            if (Find.CameraDriver.CurrentZoom > CameraZoomRange.Middle) return;
            ThingDef def = FireStartMarkDef;
            if (def == null) return;
            List<Thing> marks = map.listerThings.ThingsOfDef(def);
            if (marks.Count == 0) return;
            CellRect view = Find.CameraDriver.CurrentViewRect;
            for (int i = 0; i < marks.Count; i++)
            {
                if (marks[i] is Thing_RM_FireStartMark m && m.Spawned && view.Contains(m.Position) && !m.Position.Fogged(map))
                    m.DrawCauseLabel();
            }
        }

        /// <summary>The name a person knows for the thing that lit a fire: a pawn's short name, a thing's label, else the
        /// recorded id with its serial number cut off (the incident keeps the raw ThingID; a destroyed igniter has no thing).</summary>
        internal string ActorLabel(string actorId)
        {
            if (string.IsNullOrEmpty(actorId) || actorId == "unknown") return actorId;
            List<Thing> all = map.listerThings.AllThings;
            for (int i = 0; i < all.Count; i++)
            {
                if (all[i].ThingID != actorId) continue;
                return all[i] is Pawn p ? p.LabelShort : all[i].LabelShortCap;
            }
            string cut = Regex.Replace(actorId, @"\d+$", "");
            return cut.Length > 0 ? cut : actorId;
        }

        private void TickFireStartMarks(int t)
        {
            if (t % FireStepTicks != 0 || burnRecord == null || FireStartMarkDef == null) return;
            List<RM_FireIncident> due = burnRecord.CollectMarksToPlace(S.FireStartMarkEnabled, t);
            for (int i = 0; i < due.Count; i++)
            {
                RM_FireIncident inc = due[i];
                IntVec3 cell = IV(inc.Origin);
                if (!cell.InBounds(map)) continue;
                string actor = ActorLabel(inc.Actor);
                if (cell.GetFirstThing(map, FireStartMarkDef) is Thing_RM_FireStartMark existing)
                {
                    existing.Initialize(inc.Cause, actor, inc.StartTick, t, inc.BurnedCells);
                    continue;
                }
                var mark = (Thing_RM_FireStartMark)ThingMaker.MakeThing(FireStartMarkDef);
                mark.Initialize(inc.Cause, actor, inc.StartTick, t, inc.BurnedCells);
                GenSpawn.Spawn(mark, cell, map);
                fireStartMarksPlaced++;
            }
            if (t % 2500 == 0) burnRecord.Prune(t, fireEdge?.Fires.Keys);
        }

        private void ExposeBurnRecord()
        {
            InitBurnRecord();
            int nextId = 1;
            List<string> incLines = null;
            List<string> cellLines = null;
            if (Scribe.mode == LoadSaveMode.Saving)
            {
                BurnRecordSnapshot snap = burnRecord.SaveState();
                nextId = snap.NextId;
                incLines = new List<string>(snap.Incidents.Count);
                for (int i = 0; i < snap.Incidents.Count; i++)
                {
                    RM_FireIncident inc = snap.Incidents[i];
                    incLines.Add(string.Join(";",
                        inc.Id, inc.Origin.X, inc.Origin.Y,
                        RM_IgnitionSave.EscPublic(inc.Cause), RM_IgnitionSave.EscPublic(inc.Actor),
                        inc.StartTick, inc.LastActiveTick, inc.BurnedCells,
                        inc.MarkPlaced ? 1 : 0, inc.MarkPlacedTick, inc.MarkFaded ? 1 : 0));
                }
                cellLines = new List<string>(snap.CellToIncident.Count);
                for (int i = 0; i < snap.CellToIncident.Count; i++)
                {
                    var kv = snap.CellToIncident[i];
                    cellLines.Add(kv.Key.X + ";" + kv.Key.Y + ";" + kv.Value);
                }
            }
            Scribe_Values.Look(ref nextId, "burnRecordNextId", 1);
            Scribe_Collections.Look(ref incLines, "burnRecordIncidents", LookMode.Value);
            Scribe_Collections.Look(ref cellLines, "burnRecordCells", LookMode.Value);
            if (Scribe.mode == LoadSaveMode.LoadingVars && incLines != null)
            {
                var snap = new BurnRecordSnapshot
                {
                    NextId = nextId,
                    Incidents = new List<RM_FireIncident>(),
                    CellToIncident = new List<KeyValuePair<Cell2, int>>(),
                };
                for (int i = 0; i < incLines.Count; i++)
                {
                    string[] p = incLines[i].Split(';');
                    if (p.Length < 11) continue;
                    snap.Incidents.Add(new RM_FireIncident
                    {
                        Id = int.Parse(p[0]),
                        Origin = new Cell2(int.Parse(p[1]), int.Parse(p[2])),
                        Cause = RM_IgnitionSave.UnPublic(p[3]),
                        Actor = RM_IgnitionSave.UnPublic(p[4]),
                        StartTick = int.Parse(p[5]),
                        LastActiveTick = int.Parse(p[6]),
                        BurnedCells = int.Parse(p[7]),
                        MarkPlaced = p[8] == "1",
                        MarkPlacedTick = int.Parse(p[9]),
                        MarkFaded = p[10] == "1",
                    });
                }
                if (cellLines != null)
                {
                    for (int i = 0; i < cellLines.Count; i++)
                    {
                        string[] p = cellLines[i].Split(';');
                        if (p.Length < 3) continue;
                        snap.CellToIncident.Add(new KeyValuePair<Cell2, int>(
                            new Cell2(int.Parse(p[0]), int.Parse(p[1])), int.Parse(p[2])));
                    }
                }
                burnRecord.LoadState(snap);
            }
        }
    }
}
