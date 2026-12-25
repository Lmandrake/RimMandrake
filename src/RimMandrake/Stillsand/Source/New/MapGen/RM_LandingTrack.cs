using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using HarmonyLib;
using RimMandrake.CreatureBehaviors;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.Stillsand
{
    // ════════════════════════════════════════════════════════════════════
    // STILLSAND_ONE_ISLAND_1 (E), bar 12: "A track across the flat, a trough in the sand that runs straight for a
    // hundred cells and then simply stops, at a patch of sand that is darker than the rest."
    //
    // The trough is a swimmer's wake, laid on CreatureBehaviors' shared track grid exactly as a live swimmer lays it
    // (RM_CompSandSwim.RecordWakeTrough): the wake sprite (the surface's invisibleTexPath, RM_SandWake) on the centre
    // line and one flank cell each side, classed as a LARGE animal print so the pool's eviction keeps it (tier 2:
    // humanlike and large prints go last). It runs on one of the eight compass lines (the print sprites turn in
    // 45-degree steps, so any other angle would read as a staircase) and, since review_002 SR-9, it WAVERS about that
    // line as a swimmer's course does (two slow swings, up to about two cells to either side), and where a dune's
    // body has drifted over it the trough is gone (crestDepth) and picks up again beyond. It passes 20-45 cells from the map centre
    // (seen from the landing), and ends at a cluster of RM_Filth_DisturbedSand (the take funnel, lasts 20-25 days)
    // with what the swimmer did not take: a torn pack's spilled goods.
    //
    // Persistence: the grid has no age fade; prints go only by eviction (pool cap, large prints last) or by an eraser.
    // Stillsand's eraser (RM_DuneTrackEraser) clears a print once sand moved over it adds up, and a gale wipes all.
    // So RM_MapComponent_LandingTrack keeps the trough and the funnel for keepDays (default 2.5 days): every
    // 250 ticks it re-lays any trough cell that lost its print and re-makes a lost funnel cell. After that the
    // dunes take it like any other track.
    // ════════════════════════════════════════════════════════════════════
    public class RM_GenStep_LandingTrack : GenStep
    {
        /// <summary>Track length in cells (each step one cell, straight or diagonal).</summary>
        public IntRange length = new IntRange(80, 120);
        /// <summary>The line's closest approach to the map centre.</summary>
        public FloatRange passDistance = new FloatRange(20f, 45f);
        /// <summary>Kept clear of the player start spot by at least this.</summary>
        public float startSpotClearance = 15f;
        /// <summary>Cells kept between the trough and any building (rock, skeleton, wreck).</summary>
        public int clearance = 3;
        public int edgeMargin = 6;
        /// <summary>Body size the trough is classed at (>= 1.5 is a large print, kept by the pool's eviction).</summary>
        public float swimmerBodySize = 2f;
        /// <summary>The race whose wake it is (its race override, if the surface has one, picks the sprite).</summary>
        public ThingDef swimmerRace;
        public ThingDef funnelFilth;
        /// <summary>Funnel cells around the end cell (radius in cells).</summary>
        public float funnelRadius = 1.5f;
        public float keepDays = 2.5f;
        public List<ThingDefCountRangeClass> remains = new List<ThingDefCountRangeClass>();
        public int attempts = 300;

        public override int SeedPart => 774102563;

        public override void Generate(Map map, GenStepParams parms)
        {
            if (!RM_StillsandScope.LandingScene || map == null || map.IsPocketMap || map.TileInfo == null || map.TileInfo.WaterCovered)
            {
                return;
            }
            RM_MapComponent_LandingTrack comp = map.GetComponent<RM_MapComponent_LandingTrack>();
            if (comp == null)
            {
                return;
            }
            ClearCaveMouth(map);
            float scale = Mathf.Clamp(Mathf.Min(map.Size.x, map.Size.z) / 250f, 0.3f, 1f);
            IntVec3 start = MapGenerator.PlayerStartSpotValid ? MapGenerator.PlayerStartSpot : IntVec3.Invalid;
            for (int a = 0; a < attempts; a++)
            {
                int len = Mathf.Max(20, Mathf.RoundToInt(length.RandomInRange * scale));
                int dirIdx = Rand.Range(0, 8);
                IntVec3 dir = Compass8(dirIdx, out float compassDeg);
                IntVec3 perp = new IntVec3(-dir.z, 0, dir.x);
                float pass = passDistance.RandomInRange * scale;
                // Closest point of the line to the centre: the centre moved `pass` along the perpendicular.
                float perpLen = Mathf.Sqrt(perp.x * perp.x + perp.z * perp.z);
                int steps = Mathf.RoundToInt(pass / perpLen);
                if (Rand.Bool)
                {
                    steps = -steps;
                }
                IntVec3 p0 = map.Center + new IntVec3(perp.x * steps, 0, perp.z * steps);
                int before = Rand.Range(10, len - 10); // the closest point lies inside the run, not at an end
                IntVec3 from = p0 - new IntVec3(dir.x * before, 0, dir.z * before);
                List<IntVec3> line = Meander(from, dir, perp, len);
                if (!LineFits(map, line, perp, start))
                {
                    continue;
                }
                IntVec3 end = line[line.Count - 1];
                Lay(map, comp, line, perp, compassDeg);
                Funnel(map, comp, end);
                Remains(map, end);
                comp.start = line[0];
                comp.end = end;
                comp.keepUntilTick = Find.TickManager.TicksGame + Mathf.RoundToInt(keepDays * GenDate.TicksPerDay);
                Log.Message("[Stillsand] landing track: " + line.Count + " cells from " + line[0] + " to " + end
                            + " heading " + compassDeg.ToString("0") + " deg, nearest the centre " + p0.DistanceTo(map.Center).ToString("0")
                            + " cells, funnel " + comp.funnelCells.Count + " cells (attempt " + (a + 1) + ").");
                return;
            }
            Log.Warning("[Stillsand] landing track: no straight run of open sand fitted after " + attempts + " tries.");
        }

        /// <summary>SR-9: the course of `len` steps along `dir` from `from`, swung to either side by two slow sines (the
        /// swing is zero at the start and grows over the first cells, so the run still leaves along its compass line).
        /// Sampled every half cell and rounded, so neighbours in the list are always adjacent cells.</summary>
        private static List<IntVec3> Meander(IntVec3 from, IntVec3 dir, IntVec3 perp, int len)
        {
            Vector2 d = new Vector2(dir.x, dir.z); float unit = d.magnitude; d /= unit;
            Vector2 pv = new Vector2(perp.x, perp.z).normalized;
            float total = len * unit;
            float a1 = Rand.Range(1.2f, 2.1f), w1 = Rand.Range(30f, 46f), p1 = Rand.Range(0f, 6.283f);
            float a2 = Rand.Range(0.35f, 0.8f), w2 = Rand.Range(9f, 15f), p2 = Rand.Range(0f, 6.283f);
            List<IntVec3> line = new List<IntVec3>();
            for (float t = 0f; t <= total; t += 0.5f)
            {
                float lat = (a1 * Mathf.Sin(t * 6.283f / w1 + p1) + a2 * Mathf.Sin(t * 6.283f / w2 + p2)) * Mathf.Clamp01(t / 8f);
                Vector2 q = new Vector2(from.x, from.z) + d * t + pv * lat;
                IntVec3 c = new IntVec3(Mathf.RoundToInt(q.x), 0, Mathf.RoundToInt(q.y));
                if (line.Count == 0 || line[line.Count - 1] != c) line.Add(c);
            }
            return line;
        }

        private static IntVec3 Compass8(int i, out float deg)
        {
            deg = i * 45f;
            switch (i)
            {
                case 0: return new IntVec3(0, 0, 1);
                case 1: return new IntVec3(1, 0, 1);
                case 2: return new IntVec3(1, 0, 0);
                case 3: return new IntVec3(1, 0, -1);
                case 4: return new IntVec3(0, 0, -1);
                case 5: return new IntVec3(-1, 0, -1);
                case 6: return new IntVec3(-1, 0, 0);
                default: return new IntVec3(-1, 0, 1);
            }
        }

        private bool LineFits(Map map, List<IntVec3> line, IntVec3 perp, IntVec3 start)
        {
            CellRect inner = CellRect.WholeMap(map).ContractedBy(edgeMargin);
            foreach (IntVec3 c in line)
            {
                if (!inner.Contains(c))
                {
                    return false;
                }
                if (start.IsValid && c.DistanceTo(start) < startSpotClearance)
                {
                    return false;
                }
                for (int k = -1; k <= 1; k++)
                {
                    IntVec3 t = c + new IntVec3(perp.x * k, 0, perp.z * k);
                    if (!t.InBounds(map) || !t.Standable(map) || SurfaceFor(t, map) == null)
                    {
                        return false;
                    }
                }
            }
            // Nothing built (rock, skeleton, skull, wreck) within `clearance` of the trough.
            HashSet<IntVec3> near = new HashSet<IntVec3>();
            foreach (IntVec3 c in line)
            {
                foreach (IntVec3 n in GenRadial.RadialCellsAround(c, clearance + 1.5f, true))
                {
                    near.Add(n);
                }
            }
            foreach (IntVec3 n in near)
            {
                if (!n.InBounds(map))
                {
                    continue;
                }
                List<Thing> list = n.GetThingList(map);
                for (int i = 0; i < list.Count; i++)
                {
                    if (list[i] is Building)
                    {
                        return false;
                    }
                }
            }
            return true;
        }

        public static RM_TrackSurfaceExtension SurfaceFor(IntVec3 c, Map map)
        {
            RM_TrackSurfaceExtension s = c.GetTerrain(map)?.GetModExtension<RM_TrackSurfaceExtension>();
            return s != null && s.AppliesTo(map) ? s : null;
        }

        private void Lay(Map map, RM_MapComponent_LandingTrack comp, List<IntVec3> line, IntVec3 perp, float compassDeg)
        {
            comp.cells.Clear();
            comp.bits = RM_TrackPool.Classify(false, false, true, swimmerBodySize, false, compassDeg);
            comp.swimmerRace = swimmerRace;
            comp.bodySize = swimmerBodySize;
            // SR-9: only the course itself is recorded (the flank prints drew nothing since ST-1, and on a wavering
            // course a flank cell can be another step's centre).
            comp.centreOnly = true;
            comp.cells.AddRange(line);
            comp.Relay(true);
        }

        private void Funnel(Map map, RM_MapComponent_LandingTrack comp, IntVec3 end)
        {
            comp.funnelFilth = funnelFilth;
            comp.funnelCells.Clear();
            if (funnelFilth == null)
            {
                return;
            }
            foreach (IntVec3 c in GenRadial.RadialCellsAround(end, funnelRadius, true))
            {
                if (c.InBounds(map) && c.Standable(map) && c.GetEdifice(map) == null)
                {
                    comp.funnelCells.Add(c);
                }
            }
            comp.RemakeFunnel();
        }

        private void Remains(Map map, IntVec3 end)
        {
            foreach (ThingDefCountRangeClass r in remains)
            {
                if (r?.thingDef == null)
                {
                    continue;
                }
                Thing t = ThingMaker.MakeThing(r.thingDef, GenStuff.DefaultStuffFor(r.thingDef));
                t.stackCount = Mathf.Clamp(r.countRange.RandomInRange, 1, Mathf.Max(1, r.thingDef.stackLimit));
                GenPlace.TryPlaceThing(t, end, map, ThingPlaceMode.Near);
            }
        }

        /// <summary>A wreck dropped (by the wreck field, which does not read UsedRects) onto the cave's mouth would
        /// block the only way in: move it out of the mouth's 5x5 by destroying it. Logged.</summary>
        private static void ClearCaveMouth(Map map)
        {
            RM_MapComponent_PreciousCave cave = RM_MapComponent_PreciousCave.For(map);
            if (cave == null || !cave.hasCave || !cave.mouthCellSaved.IsValid)
            {
                return;
            }
            CellRect r = CellRect.CenteredOn(cave.mouthCellSaved, 2).ClipInsideMap(map);
            HashSet<Thing> doomed = new HashSet<Thing>();
            foreach (IntVec3 c in r)
            {
                foreach (Thing t in c.GetThingList(map))
                {
                    if (t is Building b && !RM_RockIsland.IsNaturalRock(b) && t.def != cave.plugDef)
                    {
                        doomed.Add(t);
                    }
                }
            }
            foreach (Thing t in doomed)
            {
                Log.Message("[Stillsand] cave mouth kept clear: removed " + t.def.defName + " at " + t.Position);
                t.Destroy(DestroyMode.Vanish);
            }
        }
    }

    /// <summary>Holds the landing track for its first days (see RM_GenStep_LandingTrack) and answers the probe.</summary>
    public class RM_MapComponent_LandingTrack : MapComponent
    {
        public List<IntVec3> cells = new List<IntVec3>();
        public List<IntVec3> funnelCells = new List<IntVec3>();
        public IntVec3 start = IntVec3.Invalid;
        public IntVec3 end = IntVec3.Invalid;
        public byte bits;
        public float bodySize = 2f;
        public ThingDef swimmerRace;
        public ThingDef funnelFilth;
        public int keepUntilTick = -1;
        public int relaid;
        /// <summary>True for a track laid since 0.1.2: `cells` is the course alone. False (an older save): three cells a step.</summary>
        public bool centreOnly;
        /// <summary>SR-9: drifted sand at least this deep (MovingDunes draws its dune body from 0.10 to 0.15) has covered the trough.</summary>
        public const float CrestDepth = 0.17f;
        public int coveredNow;

        private static readonly MethodInfo styleFor = AccessTools.Method(typeof(RM_MapComponent_TrackGrid), "StyleFor");
        private static readonly MethodInfo ensurePool = AccessTools.Method(typeof(RM_MapComponent_TrackGrid), "EnsurePool");

        public RM_MapComponent_LandingTrack(Map map) : base(map)
        {
        }

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Collections.Look(ref cells, "landingTrackCells", LookMode.Value);
            Scribe_Collections.Look(ref funnelCells, "landingFunnelCells", LookMode.Value);
            Scribe_Values.Look(ref start, "landingTrackStart", IntVec3.Invalid);
            Scribe_Values.Look(ref end, "landingTrackEnd", IntVec3.Invalid);
            Scribe_Values.Look(ref bits, "landingTrackBits");
            Scribe_Values.Look(ref bodySize, "landingTrackBodySize", 2f);
            Scribe_Defs.Look(ref swimmerRace, "landingTrackRace");
            Scribe_Defs.Look(ref funnelFilth, "landingFunnelFilth");
            Scribe_Values.Look(ref keepUntilTick, "landingTrackKeepUntil", -1);
            Scribe_Values.Look(ref relaid, "landingTrackRelaid");
            Scribe_Values.Look(ref centreOnly, "landingTrackCentreOnly");
            if (Scribe.mode == LoadSaveMode.PostLoadInit)
            {
                cells = cells ?? new List<IntVec3>();
                funnelCells = funnelCells ?? new List<IntVec3>();
            }
        }

        public bool Keeping => cells.Count > 0 && Find.TickManager.TicksGame < keepUntilTick;

        public override void MapComponentTick()
        {
            if (cells.Count == 0 || Find.TickManager.TicksGame % 250 != 41 || !Keeping || !RM_StillsandScope.LandingScene)
            {
                return;
            }
            CoverCrests();
            relaid += Relay(false);
            RemakeFunnel();
        }

        private bool Covered(IntVec3 c)
        {
            SandGrid sand = map.sandGrid;
            return sand != null && sand.GetDepth(c) >= CrestDepth;
        }

        /// <summary>SR-9: where a dune's body lies over the course, the trough's own print is taken away (a walker's newer print stays).</summary>
        private void CoverCrests()
        {
            RM_MapComponent_TrackGrid grid = RM_MapComponent_TrackGrid.For(map);
            if (grid == null) return;
            coveredNow = 0;
            for (int ci = 0; ci < cells.Count; ci++)
            {
                IntVec3 c = cells[ci];
                if (!c.InBounds(map) || !Covered(c)) continue;
                coveredNow++;
                if (grid.TryGetPrint(c, out RM_TrackRecord rec) && rec.bits == bits) grid.ClearCell(c);
            }
        }

        /// <summary>Writes the wake print on every trough cell that has none (all of them at map generation).
        /// A cell some walker printed over is left alone: the newer print is on top, as in life. Returns cells written.</summary>
        public int Relay(bool atGen)
        {
            if (!RM_CreatureBehaviorsSettings.tracksEnabled)
            {
                return 0;
            }
            RM_MapComponent_TrackGrid grid = RM_MapComponent_TrackGrid.For(map);
            if (grid == null || styleFor == null)
            {
                return 0;
            }
            if (grid.Pool == null)
            {
                ensurePool?.Invoke(grid, null);
            }
            RM_TrackPool pool = grid.Pool;
            if (pool == null)
            {
                return 0;
            }
            int n = 0;
            RM_TrackRecord rec = new RM_TrackRecord { bits = bits };
            try
            {
            for (int ci = 0; ci < cells.Count; ci++)
            {
                IntVec3 c = cells[ci];
                if (!c.InBounds(map) || grid.TryGetPrint(c, out _) || c.GetEdifice(map) != null || (!atGen && Covered(c)))
                {
                    continue;
                }
                // An older save's Lay() added each line cell's three cells as (-1, 0, +1) across: index % 3 == 1 is the centre (ST-1).
                RM_StillsandScopePatches.flankPrint = !centreOnly && ci % 3 != 1;
                RM_TrackSurfaceExtension surface = RM_GenStep_LandingTrack.SurfaceFor(c, map);
                if (surface == null)
                {
                    continue;
                }
                string tex = surface.TexPathFor(swimmerRace, rec.Size, rec.Source, rec.Drag, true);
                ushort idx = (ushort)styleFor.Invoke(grid, new object[] { tex, surface.DrawSizeFor(rec.Size) });
                int evicted = pool.Write(map.cellIndices.CellToIndex(c), Find.TickManager.TicksGame, bits,
                    RM_TrackPool.PackStyle(idx, true));
                if (!atGen)
                {
                    Dirty(c);
                    if (evicted >= 0)
                    {
                        Dirty(map.cellIndices.IndexToCell(evicted));
                    }
                }
                n++;
            }
            }
            finally { RM_StillsandScopePatches.flankPrint = false; }
            return n;
        }

        private void Dirty(IntVec3 c)
        {
            try
            {
                map.mapDrawer?.MapMeshDirty(c, RM_TrackDefOf.RM_TrackPrints);
            }
            catch (NullReferenceException)
            {
                // sections not built yet (load); they regenerate anyway
            }
        }

        public void RemakeFunnel()
        {
            if (funnelFilth == null)
            {
                return;
            }
            foreach (IntVec3 c in funnelCells)
            {
                if (c.InBounds(map) && c.GetFirstThing(map, funnelFilth) == null && c.Standable(map))
                {
                    RM_SandMarks.Place(map, c, funnelFilth);
                }
            }
        }

        public int PrintedCount()
        {
            RM_MapComponent_TrackGrid grid = RM_MapComponent_TrackGrid.For(map);
            return grid == null ? 0 : cells.Count(c => grid.TryGetPrint(c, out _));
        }
    }
}
