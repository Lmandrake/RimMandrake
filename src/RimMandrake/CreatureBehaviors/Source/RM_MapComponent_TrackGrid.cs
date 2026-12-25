using System;
using System.Collections.Generic;
using RimWorld;
using Verse;

namespace RimMandrake.CreatureBehaviors
{
    [DefOf]
    public static class RM_TrackDefOf
    {
        public static MapMeshFlagDef RM_TrackPrints;

        static RM_TrackDefOf()
        {
            DefOfHelper.EnsureInitializedInCtor(typeof(RM_TrackDefOf));
        }
    }

    // ════════════════════════════════════════════════════════════════════
    // FOOTPRINT_TRACK_GRID_1 — one footprint grid for the planet.
    //
    // Owns the RM_TrackPool for its map (allocated on the first print, so a
    // map with no track surface costs nothing), the style table (which
    // sprite and draw size each record uses), the save, the erase API every
    // biome's eraser calls, and the mesh dirtying for
    // RM_SectionLayer_TrackPrints. Written to by RM_TrackGridPatches.
    //
    // Erase API (each biome brings its own eraser, nothing here decides WHEN):
    //   ClearCell(c) / ClearRect(rect)          a dune moved, a floor was laid
    //   BeginDownwindSweep(deg) + SweepStep(n)  the wind returns: n cells per
    //                                           call from the upwind edge on,
    //                                           every map cell visited once,
    //                                           onCell lets the caller wipe its
    //                                           own film in the same pass
    // ════════════════════════════════════════════════════════════════════
    public partial class RM_MapComponent_TrackGrid : MapComponent
    {
        private RM_TrackPool pool;
        private List<string> styleKeys = new List<string>();
        private Dictionary<string, ushort> styleIndex = new Dictionary<string, ushort>();

        private bool sweepActive;
        private float sweepAngle;
        private int sweepPos;
        private int[] sweepOrder;

        public RM_MapComponent_TrackGrid(Map map) : base(map)
        {
        }

        public static RM_MapComponent_TrackGrid For(Map map) => map?.GetComponent<RM_MapComponent_TrackGrid>();

        public RM_TrackPool Pool => pool;
        public int Count => (pool?.Count ?? 0) + (rolls?.Count ?? 0);
        public bool Sweeping => sweepActive;

        // ── reads ────────────────────────────────────────────────────────

        public bool TryGetPrint(IntVec3 c, out RM_TrackRecord rec)
        {
            rec = default(RM_TrackRecord);
            if (!c.InBounds(map)) return false;
            int index = map.cellIndices.CellToIndex(c);
            return pool != null && pool.TryGet(index, out rec) || TryGetRollAsPrint(index, out rec);
        }

        /// <summary>Style key is "texPath|drawSize"; null for an unknown index.</summary>
        public bool TryGetStyle(ushort style, out string texPath, out float drawSize)
        {
            texPath = null;
            drawSize = 0f;
            int idx = style & RM_TrackPool.StyleMask;   // the invisible flag is not part of the index
            if (idx >= styleKeys.Count) return false;
            string key = styleKeys[idx];
            int bar = key.LastIndexOf('|');
            if (bar <= 0) return false;
            texPath = key.Substring(0, bar);
            return float.TryParse(key.Substring(bar + 1), System.Globalization.NumberStyles.Float,
                System.Globalization.CultureInfo.InvariantCulture, out drawSize);
        }

        // ── the writer (called by the Harmony postfix) ───────────────────

        public void RecordStep(Pawn pawn, RM_TrackSurfaceExtension surface)
        {
            if (RM_Gait.Rolls(pawn, surface, out RM_GaitSpec spec))
            {
                if (pawn.BodySize >= surface.minBodySize) RecordRoll(pawn, spec);
                return;
            }
            RecordPrint(pawn.Position, pawn, surface);
        }

        /// <summary>
        /// Lay <paramref name="pawn"/>'s print on cell <paramref name="c"/> using
        /// <paramref name="surface"/>'s sprites. The cell-entry postfix calls this for the pawn's
        /// own cell; a comp may call it for another cell (a swimmer's wake). Returns false if the
        /// walker is under the surface's minBodySize or the cell is off the map. Invisible walkers
        /// are recorded and flagged (RM_TrackRecord.Invisible), never skipped.
        /// </summary>
        public bool RecordPrint(IntVec3 c, Pawn pawn, RM_TrackSurfaceExtension surface)
        {
            if (pawn == null || surface == null || !c.InBounds(map)) return false;
            float bs = pawn.BodySize;
            if (bs < surface.minBodySize) return false;
            RaceProperties race = pawn.RaceProps;
            byte bits = RM_TrackPool.Classify(race.Humanlike, race.IsMechanoid, race.Animal, bs, pawn.Crawling,
                pawn.pather?.lastMoveDirection ?? pawn.Rotation.AsAngle);
            bool invisible = pawn.IsPsychologicallyInvisible();
            var rec = new RM_TrackRecord { bits = bits };
            string tex = surface.TexPathFor(pawn.def, rec.Size, rec.Source, rec.Drag, invisible);
            float drawn = surface.DrawSizeFor(rec.Size);
            RM_TrackRaceOverride own = surface.OverrideFor(pawn.def);
            if (own != null)
            {
                if (own.drawSize > 0f) drawn = own.drawSize;
                if (own.stride > 0f)
                {
                    bool known = lastStep.TryGetValue(pawn.thingIDNumber, out Step step);
                    float gone = known ? (c - step.at).LengthHorizontal : 0f;
                    if (known && gone < own.stride) return false;
                    bool left = known && !step.left;
                    lastStep[pawn.thingIDNumber] = new Step { at = c, left = left };
                    if (left && !own.otherFootTexPath.NullOrEmpty()) tex = own.otherFootTexPath;
                }
            }
            ushort style = RM_TrackPool.PackStyle(StyleFor(tex, drawn), invisible);
            EnsurePool();
            int evicted = pool.Write(map.cellIndices.CellToIndex(c), Find.TickManager.TicksGame, bits, style);
            Dirty(c);
            // the print he just left bends toward this one, and it may lie in the next section
            IntVec3 from = c - new IntVec3(RM_TrackLay.StepX(rec.Direction), 0, RM_TrackLay.StepZ(rec.Direction));
            if (from.InBounds(map)) Dirty(from);
            if (evicted >= 0) Dirty(map.cellIndices.IndexToCell(evicted));
            RM_TrackGridDiag.Noted(this, pawn, c, invisible, tex);
            return true;
        }

        // The last print of each walker that has a stride. Not saved: after a load a giant's next foot falls where it stands.
        private struct Step { public IntVec3 at; public bool left; }
        private readonly Dictionary<int, Step> lastStep = new Dictionary<int, Step>();

        // ── erase API ────────────────────────────────────────────────────

        public bool ClearCell(IntVec3 c)
        {
            if (!c.InBounds(map)) return false;
            int index = map.cellIndices.CellToIndex(c);
            if (!((pool != null && pool.Clear(index)) | ClearRoll(index))) return false;
            Dirty(c);
            RM_TrackGridDiag.cleared++;
            return true;
        }

        public int ClearRect(CellRect rect)
        {
            if (pool == null && rolls == null) return 0;
            int n = pool?.ClearRect(rect.minX, rect.minZ, rect.maxX, rect.maxZ, DirtyIndex) ?? 0;
            n += rolls?.ClearRect(rect.minX, rect.minZ, rect.maxX, rect.maxZ, LostSoon) ?? 0;
            RM_TrackGridDiag.cleared += n;
            return n;
        }

        public void ClearAll()
        {
            if (pool == null && rolls == null) return;
            pool?.ClearAll();
            rolls?.ClearAll();
            map.mapDrawer.WholeMapChanged(RM_TrackDefOf.RM_TrackPrints);
        }

        /// <summary>Start a wipe from the upwind edge. <paramref name="windTowardDegrees"/>: 0 = north, 90 = east.</summary>
        public void BeginDownwindSweep(float windTowardDegrees)
        {
            sweepActive = true;
            sweepAngle = windTowardDegrees;
            sweepPos = 0;
            sweepOrder = null;
        }

        /// <summary>
        /// Advance the sweep by up to <paramref name="maxCells"/> map cells, clearing any print
        /// on them and calling <paramref name="onCell"/> for every visited cell (so the caller can
        /// wipe its own film and drop a dust fleck per batch). Returns cells left; 0 = done.
        /// </summary>
        public int SweepStep(int maxCells, Action<IntVec3> onCell = null)
        {
            if (!sweepActive) return 0;
            if (sweepOrder == null) sweepOrder = RM_TrackPool.SweepOrder(map.Size.x, map.Size.z, sweepAngle);
            int end = Math.Min(sweepOrder.Length, sweepPos + Math.Max(1, maxCells));
            for (; sweepPos < end; sweepPos++)
            {
                int idx = sweepOrder[sweepPos];
                IntVec3 c = map.cellIndices.IndexToCell(idx);
                if ((pool != null && pool.Clear(idx)) | ClearRoll(idx)) Dirty(c);
                onCell?.Invoke(c);
            }
            int left = sweepOrder.Length - sweepPos;
            if (left <= 0)
            {
                sweepActive = false;
                sweepOrder = null;
                sweepPos = 0;
            }
            return left;
        }

        public void CancelSweep()
        {
            sweepActive = false;
            sweepOrder = null;
            sweepPos = 0;
        }

        // ── ageing ───────────────────────────────────────────────────────

        /// <summary>Once an in-game hour: redraw only the prints that just grew one step older.</summary>
        private const int AgeCheckTicks = 2500;
        private Action<int> redrawAged;

        public override void MapComponentTick()
        {
            base.MapComponentTick();
            DrawRolls();
            if (Count == 0) return;
            int now = Find.TickManager.TicksGame;
            if ((now + map.uniqueID * 97) % AgeCheckTicks != 0) return;
            if (redrawAged == null) redrawAged = idx => Dirty(map.cellIndices.IndexToCell(idx));
            pool?.AgedBetween(now - AgeCheckTicks, now, redrawAged);
            rolls?.AgedBetween(now - AgeCheckTicks, now, RM_TrackLay.AgeStep, redrawAged);
        }

        // ── settings ─────────────────────────────────────────────────────

        public void ApplyCapacitySetting()
        {
            int cap = RM_CreatureBehaviorsSettings.trackPoolCap;
            if ((pool != null && cap != pool.Capacity) || (rolls != null && cap != rolls.Capacity))
            {
                pool?.Resize(cap);
                rolls?.Resize(cap);
                map.mapDrawer.WholeMapChanged(RM_TrackDefOf.RM_TrackPrints);
            }
        }

        // ── save ─────────────────────────────────────────────────────────

        public override void ExposeData()
        {
            base.ExposeData();
            byte[] data = null;
            if (Scribe.mode == LoadSaveMode.Saving && pool != null && pool.Count > 0)
            {
                data = pool.ToBytes();
            }
            DataExposeUtility.LookByteArray(ref data, "trackRecords");
            Scribe_Collections.Look(ref styleKeys, "trackStyles", LookMode.Value);
            Scribe_Values.Look(ref sweepActive, "trackSweepActive", false);
            Scribe_Values.Look(ref sweepAngle, "trackSweepAngle", 0f);
            Scribe_Values.Look(ref sweepPos, "trackSweepPos", 0);
            ExposeRolls();

            if (Scribe.mode == LoadSaveMode.LoadingVars)
            {
                if (styleKeys == null) styleKeys = new List<string>();
                styleIndex.Clear();
                for (int i = 0; i < styleKeys.Count; i++) styleIndex[styleKeys[i]] = (ushort)i;
                pool = null;
                if (data != null)
                {
                    pool = RM_TrackPool.FromBytes(data, map.Size.x, map.Size.z,
                        RM_CreatureBehaviorsSettings.trackPoolCap, out string error);
                    if (pool == null)
                    {
                        Log.Warning("[RM CreatureBehaviors] track grid not restored (" + error + "); starting empty.");
                    }
                }
            }
        }

        // ── internals ────────────────────────────────────────────────────

        private void EnsurePool()
        {
            if (pool == null)
            {
                pool = new RM_TrackPool(map.Size.x, map.Size.z, RM_CreatureBehaviorsSettings.trackPoolCap);
            }
        }

        private ushort StyleFor(string texPath, float drawSize)
        {
            string key = texPath + "|" + drawSize.ToString("0.###", System.Globalization.CultureInfo.InvariantCulture);
            if (styleIndex.TryGetValue(key, out ushort idx)) return idx;
            if (styleKeys.Count > RM_TrackPool.StyleMask) return 0;   // the top bit is the invisible flag
            idx = (ushort)styleKeys.Count;
            styleKeys.Add(key);
            styleIndex[key] = idx;
            return idx;
        }

        /// <summary>
        /// MapMeshDirty returns early only when the whole section array is null; while
        /// MapDrawer.RegenerateEverythingNow is still creating sections (map load / FinalizeInit) a
        /// slot can be null and SectionAt(..).dirtyFlags throws (MessyConduit, measured live
        /// 2026-10-02). An eraser called during load hits exactly that window, so skip a section that
        /// does not exist yet: it regenerates in that same loop anyway.
        /// </summary>
        private void Dirty(IntVec3 c)
        {
            MapDrawer drawer = map.mapDrawer;
            if (drawer == null) return;
            Section sec;
            try { sec = drawer.SectionAt(c); }
            catch (NullReferenceException) { return; }
            if (sec == null) return;
            drawer.MapMeshDirty(c, RM_TrackDefOf.RM_TrackPrints);
        }
    }
}
