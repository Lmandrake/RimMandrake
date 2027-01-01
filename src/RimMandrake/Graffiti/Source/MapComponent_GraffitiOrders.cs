using RimWorld;
using System.Collections.Generic;
using Verse;

namespace RimMandrake.Graffiti
{
    // GRAFFITI_DESIGNATOR_MARK_CHOICE_1 (fork F6, ruled 2026-10-09: "full
    // designator + bill - choose mark, choose wall"). A vanilla Designation
    // carries no payload, so the mark the player chose for a designated cell
    // lives here, keyed by cell. A missing entry means "painter's pick" (the
    // designator pool). An entry whose designation no longer exists (the
    // player cancelled it) is stale and is ignored and dropped on read and on
    // save, so a later designation of the same cell never inherits it.
    public class MapComponent_GraffitiOrders : MapComponent
    {
        private Dictionary<IntVec3, ThingDef> orders = new Dictionary<IntVec3, ThingDef>();
        private List<IntVec3> tmpCells;
        private List<ThingDef> tmpDefs;
        // Who or which faction an ordered mark is about (the designator's second menu).
        private Dictionary<IntVec3, Pawn> subjects = new Dictionary<IntVec3, Pawn>();
        private Dictionary<IntVec3, Faction> factions = new Dictionary<IntVec3, Faction>();
        private List<IntVec3> tmpSubjectCells, tmpFactionCells;
        private List<Pawn> tmpSubjects;
        // Run 2: the cells ordered in luminous pigment (Designator_PaintLuminousMark).
        private HashSet<IntVec3> luminous = new HashSet<IntVec3>();

        /// <summary>Is the order still standing at this cell a luminous one?</summary>
        public bool LuminousAt(IntVec3 cell)
        {
            if (!luminous.Contains(cell)) return false;
            if (map.designationManager.DesignationAt(cell, RMGraffitiDefOf.RM_PaintGraffitiHere) == null)
            {
                luminous.Remove(cell);
                return false;
            }
            return true;
        }
        private List<Faction> tmpFactions;

        public MapComponent_GraffitiOrders(Map map) : base(map)
        {
        }

        public static MapComponent_GraffitiOrders For(Map map)
        {
            return map?.GetComponent<MapComponent_GraffitiOrders>();
        }

        public Pawn SubjectAt(IntVec3 cell) { return subjects.TryGetValue(cell, out Pawn p) ? p : null; }

        public Faction FactionAt(IntVec3 cell) { return factions.TryGetValue(cell, out Faction f) ? f : null; }

        public void SetOrder(IntVec3 cell, ThingDef markDef, Pawn subject = null, Faction faction = null, bool inLuminous = false)
        {
            if (inLuminous) luminous.Add(cell); else luminous.Remove(cell);
            subjects.Remove(cell);
            factions.Remove(cell);
            if (subject != null) subjects[cell] = subject;
            if (faction != null) factions[cell] = faction;
            if (markDef == null)
            {
                orders.Remove(cell);
            }
            else
            {
                orders[cell] = markDef;
            }
        }

        // The ordered mark for a cell that is still designated, else null.
        public ThingDef OrderAt(IntVec3 cell)
        {
            if (!orders.TryGetValue(cell, out ThingDef def))
            {
                return null;
            }
            if (def == null || map.designationManager.DesignationAt(cell, RMGraffitiDefOf.RM_PaintGraffitiHere) == null)
            {
                orders.Remove(cell);
                return null;
            }
            return def;
        }

        /// <summary>Proof read-out: orders withdrawn because their wall face went (this process).</summary>
        public static int FacelessWithdrawn;

        /// <summary>0.3.6 (RIMMANDRAKE_REFUSE_HIDDEN_FACE_PAINT_ORDER_OUTLIVED_ITS_WALL): an order whose wall has gone since it was placed
        /// (taken down, breached, or cut to a stub) faces nothing a painter could paint: at best the hidden far side of the wall south of
        /// it. The designator refuses such a cell; an order that outlived its wall is withdrawn here and the player told. Before, a
        /// colonist walked there first and the brush dropped the order without a word.</summary>
        public bool WithdrawIfFaceless(IntVec3 cell) { return WithdrawIfFaceless(cell, true); }

        /// <summary>Proof read-out: the last withdrawal message, and how many were sent (this process).</summary>
        public static string LastWithdrawal = "-";
        public static int WithdrawalMessages;

        private bool WithdrawIfFaceless(IntVec3 cell, bool tell)
        {
            if (!cell.InBounds(map)) return false;
            // a wall being rebuilt in place (blueprint or frame north of the cell) keeps its order waiting, as it keeps its paint
            // 0.3.7 (review 036 R4): a face cut to a stub is not a wall that is gone; each has its own words. A stub whose neighbour
            // wall cell is being rebuilt waits too (code lead 4).
            bool stub = GraffitiJobUtility.FaceTooShort(cell, map);
            IntVec3 wall = cell + IntVec3.North;
            bool rebuilding = Filth_Mark.RebuildStands(wall, map) || (stub && (Filth_Mark.RebuildStands(wall + IntVec3.East, map) || Filth_Mark.RebuildStands(wall + IntVec3.West, map)));
            if (!RM_GraffitiKernel.WithdrawOrderNoFace(GraffitiJobUtility.OnFace(cell, map), rebuilding)) return false;
            if (map.designationManager.DesignationAt(cell, RMGraffitiDefOf.RM_PaintGraffitiHere) == null) return false;
            map.designationManager.TryRemoveDesignation(cell, RMGraffitiDefOf.RM_PaintGraffitiHere);
            Clear(cell);
            FacelessWithdrawn++;
            GraffitiSocial.Trace("paint order @" + cell + (stub ? " has too little wall face left" : " has no wall face in view any more") + ": order withdrawn");
            if (tell) TellWithdrawn(stub ? 0 : 1, stub ? 1 : 0, cell);
            return true;
        }

        /// <summary>0.3.7 (review 036 R3): one message for all the orders one sweep withdraws, in the words of why (R4).</summary>
        private void TellWithdrawn(int gone, int stub, IntVec3 first)
        {
            string text = RM_GraffitiKernel.WithdrawnOrdersText(gone, stub);
            if (text == null) return;
            LastWithdrawal = text;
            WithdrawalMessages++;
            GraffitiSocial.Tell(text, new LookTargets(first, map), MessageTypeDefOf.NeutralEvent, historical: false);
        }

        private readonly List<IntVec3> tmpSweep = new List<IntVec3>();

        public override void MapComponentTick()
        {
            if ((Find.TickManager.TicksGame + map.uniqueID * 37) % 250 != 61) return;
            if (!RM_GraffitiSettings.paintingEnabled) return;     // 0.3.7 (code lead 5): with painting off the orders rest as they are
            Sweep();
        }

        /// <summary>Withdraw every order that has lost its wall face; one message for the lot. Returns how many went.</summary>
        public int Sweep()
        {
            tmpSweep.Clear();
            foreach (Designation d in map.designationManager.SpawnedDesignationsOfDef(RMGraffitiDefOf.RM_PaintGraffitiHere)) tmpSweep.Add(d.target.Cell);
            int gone = 0, stub = 0;
            IntVec3 first = IntVec3.Invalid;
            foreach (IntVec3 c in tmpSweep)
            {
                bool wasStub = GraffitiJobUtility.FaceTooShort(c, map);
                if (!WithdrawIfFaceless(c, false)) continue;
                if (wasStub) stub++; else gone++;
                if (!first.IsValid) first = c;
            }
            if (gone + stub > 0) TellWithdrawn(gone, stub, first);
            return gone + stub;
        }

        public void Clear(IntVec3 cell)
        {
            orders.Remove(cell);
            subjects.Remove(cell);
            factions.Remove(cell);
            luminous.Remove(cell);
        }

        public override void ExposeData()
        {
            base.ExposeData();
            if (Scribe.mode == LoadSaveMode.Saving)
            {
                List<IntVec3> stale = new List<IntVec3>();
                foreach (KeyValuePair<IntVec3, ThingDef> kv in orders)
                {
                    if (kv.Value == null || map.designationManager.DesignationAt(kv.Key, RMGraffitiDefOf.RM_PaintGraffitiHere) == null)
                    {
                        stale.Add(kv.Key);
                    }
                }
                foreach (IntVec3 c in stale)
                {
                    Clear(c);
                }
            }
            Scribe_Collections.Look(ref orders, "rmGraffitiOrders", LookMode.Value, LookMode.Def, ref tmpCells, ref tmpDefs);
            // Fix pass A-F13: a memorial's subject is dead, a destroyed thing; kept as Filth_Mark keeps its own subject (it was saved as null).
            Scribe_Collections.Look(ref subjects, "rmGraffitiOrderSubjects", LookMode.Value, LookMode.Reference, ref tmpSubjectCells, ref tmpSubjects, true, false, true);
            Scribe_Collections.Look(ref factions, "rmGraffitiOrderFactions", LookMode.Value, LookMode.Reference, ref tmpFactionCells, ref tmpFactions);
            if (Scribe.mode == LoadSaveMode.Saving) luminous.RemoveWhere(c => map.designationManager.DesignationAt(c, RMGraffitiDefOf.RM_PaintGraffitiHere) == null);
            Scribe_Collections.Look(ref luminous, "rmGraffitiOrderLuminous", LookMode.Value);
            if (Scribe.mode == LoadSaveMode.PostLoadInit)
            {
                luminous = luminous ?? new HashSet<IntVec3>();
                orders = orders ?? new Dictionary<IntVec3, ThingDef>();
                subjects = subjects ?? new Dictionary<IntVec3, Pawn>();
                factions = factions ?? new Dictionary<IntVec3, Faction>();
            }
        }
    }
}
