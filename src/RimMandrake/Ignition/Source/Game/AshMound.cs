// The visible ash mound (bar ash: "... sees a mound where supplies are buried ..."; plan.md §Ash: "Keep a visible mound
// over buried loose things"). Ash buries a cell's loose supplies in one Moving Dunes cache (RM_DunesAdapter.BuryAsh), and
// that cache draws nothing (its def: drawerType None, selectable false). So Ignition stands its own RM_AshMound on each
// cell where it buried supplies under ash: a pale heap drawn above the ash clumps, selectable, whose inspect text names
// the kinds of thing under it and whose information card counts them. It goes away on the first ash step after the cell's ash cache is gone (a sweep opens it at once:
// OnAshCleared; rain at the cache's own rare tick). selftest_ash_mound_visible.py guards the def, the art and the wiring.
using System.Collections.Generic;
using RimWorld;
using Verse;

namespace RimMandrake.Ignition
{
    public class Thing_RM_AshMound : ThingWithComps
    {
        public override string GetInspectString()
        {
            string baseText = base.GetInspectString();
            string line = BuriedPane();
            if (string.IsNullOrEmpty(baseText)) return line;
            return string.IsNullOrEmpty(line) ? baseText : baseText + "\n" + line;
        }

        // Kinds the pane names before it says "and more".
        private const int KindsNamed = 2;

        private ThingOwner Held()
        {
            if (!Spawned) return null;
            var holder = RM_DunesAdapter.AshCacheAt(Position, Map) as IThingHolder;
            return holder?.GetDirectlyHeldThings();
        }

        /// <summary>What a person sees of the heap: the kinds under it, without counts; "" when no cache lies here.</summary>
        private string BuriedPane()
        {
            List<string> kinds = KindsHeld();
            if (kinds.Count == 0) return "";
            string first = kinds[0].CapitalizeFirst();
            if (kinds.Count == 1) return "RM_Ignition_Pane_AshMound_OneKind".Translate(first).Resolve();
            if (kinds.Count > KindsNamed) return "RM_Ignition_Pane_AshMound_More".Translate(first, kinds[1]).Resolve();
            return "RM_Ignition_Pane_AshMound_TwoKinds".Translate(first, kinds[1]).Resolve();
        }

        private List<string> KindsHeld()
        {
            var kinds = new List<string>();
            ThingOwner held = Held();
            if (held == null) return kinds;
            for (int i = 0; i < held.Count; i++)
                if (!kinds.Contains(held[i].def.label)) kinds.Add(held[i].def.label);
            return kinds;
        }

        public override IEnumerable<StatDrawEntry> SpecialDisplayStats()
        {
            foreach (StatDrawEntry e in base.SpecialDisplayStats()) yield return e;
            ThingOwner held = Held();
            if (held == null || held.Count == 0) yield break;
            var each = new List<string>();
            for (int i = 0; i < held.Count; i++) each.Add(held[i].LabelCap);
            yield return RM_PaneText.Row(this, "RM_Ignition_AshMound_Buried_Label".Translate(), each.ToCommaList(),
                "RM_Ignition_AshMound_Buried_Report".Translate(), 0);
        }
    }

    public partial class RM_IgnitionMapComponent
    {
        public const string AshMoundDefName = "RM_AshMound";

        private static ThingDef ashMoundDef;
        private static bool ashMoundDefLooked;

        /// <summary>False until SyncAshMounds has run once on this map (FinalizeInit, or the first ash step if that failed):
        /// it stands a mound on every ash cache that has none (a save from before the mound).</summary>
        private bool ashMoundsSynced;

        private static ThingDef AshMoundDef
        {
            get
            {
                if (!ashMoundDefLooked)
                {
                    ashMoundDef = DefDatabase<ThingDef>.GetNamedSilentFail(AshMoundDefName);
                    ashMoundDefLooked = true;
                    if (ashMoundDef == null) Log.ErrorOnce("[Ignition] " + AshMoundDefName + " is not defined: buried supplies show no mound", 0x1A5A0D);
                }
                return ashMoundDef;
            }
        }

        /// <summary>Stand one mound on `c` when an ash cache lies there and no mound does.</summary>
        private void PlaceAshMound(IntVec3 c)
        {
            ThingDef def = AshMoundDef;
            if (def == null || !c.InBounds(map) || c.GetFirstThing(map, def) != null) return;
            if (RM_DunesAdapter.AshCacheAt(c, map) == null) return;
            GenSpawn.Spawn(ThingMaker.MakeThing(def), c, map);
        }

        /// <summary>Take away each mound whose cell holds no ash cache any more (the supplies came back).</summary>
        private void ClearGoneAshMounds()
        {
            ThingDef def = AshMoundDef;
            if (def == null) return;
            List<Thing> mounds = map.listerThings.ThingsOfDef(def);
            for (int k = mounds.Count - 1; k >= 0; k--)
            {
                Thing m = mounds[k];
                if (m.Spawned && RM_DunesAdapter.AshCacheAt(m.Position, map) == null) m.Destroy(DestroyMode.Vanish);
            }
        }

        /// <summary>Once per map (FinalizeInit): a mound on every ash cache in the ash's cells (a cache lies only where ash reached
        /// burial depth, and the ash stays at least that deep until the cache opens).</summary>
        private void SyncAshMounds()
        {
            if (ashMoundsSynced) return;
            ashMoundsSynced = true;
            if (!RM_DunesAdapter.AshAvailable || ash == null) return;
            foreach (int i in ash.AshCells)
                if (!RM_AshKernel.ShouldReveal(ashDepth[i])) PlaceAshMound(CellOf(i));
        }
    }
}
