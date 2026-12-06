// Fire-start map mark (bar fire_start_mark, Ignition 0.2.0).
// After a large fire, places a selectable RM_FireStartMark at the start cell whose inspect string reads what lit it.
// Survives spread, extinction and reload; fades with the burn scar.
using System.Collections.Generic;
using RimWorld;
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

        public override string GetInspectString()
        {
            string baseText = base.GetInspectString();
            string line = string.IsNullOrEmpty(inspectText)
                ? RM_BurnRecordKernel.FormatInspect(cause, actor, burnedCells)
                : inspectText;
            return string.IsNullOrEmpty(baseText) ? line : baseText + "\n" + line;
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

        private void TickFireStartMarks(int t)
        {
            if (t % FireStepTicks != 0 || burnRecord == null || FireStartMarkDef == null) return;
            List<RM_FireIncident> due = burnRecord.CollectMarksToPlace(S.FireStartMarkEnabled, t);
            for (int i = 0; i < due.Count; i++)
            {
                RM_FireIncident inc = due[i];
                IntVec3 cell = IV(inc.Origin);
                if (!cell.InBounds(map)) continue;
                if (cell.GetFirstThing(map, FireStartMarkDef) != null) continue;
                var mark = (Thing_RM_FireStartMark)ThingMaker.MakeThing(FireStartMarkDef);
                mark.Initialize(inc.Cause, inc.Actor, inc.StartTick, t, inc.BurnedCells);
                GenSpawn.Spawn(mark, cell, map);
                fireStartMarksPlaced++;
            }
            if (t % 2500 == 0) burnRecord.Prune(t);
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
