using System.Collections.Generic;
using RimWorld;
using RimWorld.Planet;
using UnityEngine;
using Verse;

namespace RimMandrake.EnvironmentalHazards
{
    // MIASMA_MECHANICS_1 M1 spike + M2 build (miasma_kit_spec.md). The
    // fresh->brine axis: a per-map scalar field, 0f fresh .. 1f brine, that
    // M2's surge shoves and M3/M4/M6 read.
    //
    // M1 SPIKE SCOPE proved the storage + API shape only — SalinityAt,
    // SetSalinityAt, SaltLineCells, and ShiftAxis's entry point signature.
    // M2 (this pass) adds the part that spike explicitly deferred: the
    // actual per-tick walk (TickShift/ApplyDeltaToAllCells below) and the
    // MTB-driven surge trigger (TickSurgeRoll). Both live HERE, on the
    // MapComponent, rather than on RM_GameCondition_GradientSurge, for one
    // load-bearing reason: a MapComponent ticks for as long as the map
    // exists; a GameCondition is destroyed the moment it Ends. The recede
    // (miasma_kit_spec.md M2: "the shove back... over days") is explicitly
    // started at the condition's End() but must keep moving for 2-4
    // INVENTED days AFTER that condition object is gone — only something
    // that outlives the condition can carry it, so it has to be here.
    // Owed, not silently skipped:
    //   - the "coarse grid" downsample the spec mentions (perf tuning, not
    //     an engine fact, deferred to the full build).
    // CLOSED 2026-09-26 (MIASMA_MECHANICS_1 continuation): Scribe save/load
    // of the grid itself. The per-cell `salinity[]` absolute values now
    // survive a save/load via ExposeData's MapExposeUtility.ExposeUshort
    // call below — previously EnsureGrid() would silently reallocate an
    // all-zero grid on every load, so the salt line's real position and
    // every surge's accumulated shove/recede were being discarded on every
    // save, even though the shift-in-progress bookkeeping (shiftInProgress/
    // shiftDeltaRemaining/shiftTicksRemaining/shiftIsRecede) was already
    // scribed and resumed correctly on its own.
    public class RM_MapComponent_GradientAxis : MapComponent
    {
        private float[] salinity;
        // Per cell: forward shove that survived the clamp; surgeRequested: total forward shove asked for.
        private float[] surgeApplied;
        private float surgeRequested;

        // M2's shift-in-progress state. Scribed so a save mid-surge
        // doesn't silently forget it.
        private bool shiftInProgress;
        private float shiftDeltaRemaining;
        private int shiftTicksRemaining;

        // Distinguishes a forward shove from a recede-back shift, so
        // TickShift knows whether completion should fire the M3 handoff
        // signal below (M3 only cares about a RECEDE finishing, not a
        // forward shove — "recede is what arms M3", miasma_kit_spec.md M2).
        private bool shiftIsRecede;

        // M3's own handoff signal (this item's M2 assignment: "expose
        // whatever signal/state M3 will need to read later"). -1 = no
        // recede has ever completed on this map. M3 (a separate, later
        // build) reads this and compares against its own last-seen tick to
        // detect a NEW recede finishing, without needing an event/callback
        // that wouldn't survive a save/load.
        private int lastRecedeCompletedTick = -1;

        // Throttle for both TickShift's grid walk and TickSurgeRoll's MTB
        // check — GenTicks.TickRareInterval (250 ticks, ~4.2 real seconds),
        // the same "rare tick" cadence vanilla itself uses for exactly this
        // kind of "too expensive/unnecessary to run every tick" per-map
        // work. Jittered at construction so every Miasma map on a multi-map
        // save doesn't all land on the same global tick.
        private const int UpdateIntervalTicks = GenTicks.TickRareInterval;
        private int updateCooldown;

        // Salt-line presentation while ANY shift runs (miasma_kit_spec.md
        // M2: "the salt line drawn as a subtle ground fleck line while the
        // condition runs" — read generously as "while the terrain is
        // actually moving", which spans the recede too, since the recede
        // continues after the GameCondition itself has ended and stopped
        // drawing anything). INVENTED-BUILD tuning, not the spec's own
        // numbers: a sparse per-cell roll during the grid walk keeps this
        // cheap (no second full-map pass just to find SaltLineCells()).
        private const float SaltLineFleckBand = 0.03f;
        private const float SaltLineFleckChance = 0.01f;
        private const float SaltLineFleckScale = 1.2f;
        private static readonly Color SaltLineFleckColor = new Color(0.9f, 0.92f, 0.85f);

        public RM_MapComponent_GradientAxis(Map map)
            : base(map)
        {
            updateCooldown = Rand.RangeInclusive(1, UpdateIntervalTicks);
        }

        private void EnsureGrid()
        {
            int n = map.cellIndices.NumGridCells;
            if (salinity == null || salinity.Length != n)
            {
                salinity = new float[n];
            }
            if (surgeApplied == null || surgeApplied.Length != n)
            {
                surgeApplied = new float[n];
            }
        }

        // The least salinity that the water of this map shows: ext.seepWaterMin where the river of its tile is a seep, else 0.
        // Read from the planet once for each map and load; a river does not change while its map stands.
        private float waterFloor = -1f;

        public float WaterFloor(RM_GradientAxisExtension ext)
        {
            if (ext == null || ext.seepWaterMin <= 0f) return 0f;
            if (waterFloor < 0f) waterFloor = OnSeep(ext.seepSourceMaxElevation) ? ext.seepWaterMin : 0f;
            return waterFloor;
        }

        private bool OnSeep(float maxSource)
        {
            PlanetTile here = map.Tile;
            if (!here.Valid || !(here.Tile is SurfaceTile own) || own.Rivers.NullOrEmpty()) return false;
            PlanetLayer layer = here.Layer;
            return RM_AxisKernel.RiverIsSeep(here.tileId,
                t =>
                {
                    var up = new List<int>();
                    if (layer[t] is SurfaceTile s && s.potentialRivers != null)
                        foreach (SurfaceTile.RiverLink link in s.potentialRivers)
                            if (layer[link.neighbor.tileId] is SurfaceTile n && n.riverDist > s.riverDist) up.Add(link.neighbor.tileId);
                    return up;
                },
                t => layer[t].WaterCovered, t => layer[t].elevation, maxSource);
        }

        public float SalinityAt(IntVec3 c)
        {
            EnsureGrid();
            if (!c.InBounds(map))
            {
                return 0f;
            }
            return salinity[map.cellIndices.CellToIndex(c)];
        }

        private float SurgeAppliedAt(IntVec3 c)
        {
            EnsureGrid();
            return c.InBounds(map) ? surgeApplied[map.cellIndices.CellToIndex(c)] : 0f;
        }

        private void SetSurgeAppliedAt(IntVec3 c, float v)
        {
            EnsureGrid();
            if (c.InBounds(map))
            {
                surgeApplied[map.cellIndices.CellToIndex(c)] = RM_AxisKernel.Clamp01(v);
            }
        }

        public void SetSalinityAt(IntVec3 c, float value)
        {
            EnsureGrid();
            if (!c.InBounds(map))
            {
                return;
            }
            salinity[map.cellIndices.CellToIndex(c)] = RM_AxisKernel.Clamp01(value);
        }

        // M2's entry point (RM_GameCondition_GradientSurge calls this on
        // the surge's ramp-in/recede). Records the requested shift; TickShift
        // (below, called from MapComponentTick) is what actually walks it
        // cell-by-cell. Kept as the original 2-arg spike signature — nothing
        // outside this pass called it yet, but changing it in place would
        // widen this pass's diff for no reason; the recede needs a third
        // parameter, added as a new overload instead.
        public void ShiftAxis(float delta, int durationTicks)
        {
            ShiftAxis(delta, durationTicks, isRecede: false);
        }

        public void ShiftAxis(float delta, int durationTicks, bool isRecede)
        {
            shiftInProgress = true;
            shiftDeltaRemaining = delta;
            shiftTicksRemaining = RM_AxisKernel.ClampDuration(durationTicks);
            shiftIsRecede = isRecede;
        }

        public bool ShiftInProgress => shiftInProgress;

        // M3's handoff signal (see field header above). -1 = never.
        public int LastRecedeCompletedTick => lastRecedeCompletedTick;

        public override void MapComponentTick()
        {
            base.MapComponentTick();

            if (--updateCooldown > 0)
            {
                return;
            }
            updateCooldown = UpdateIntervalTicks;

            if (shiftInProgress)
            {
                TickShift();
            }
            else
            {
                TickSurgeRoll();
            }
        }

        // Advances the in-progress shift by this throttled step's share of
        // whatever delta/time remain. Each step consumes a PROPORTIONAL
        // slice of the remaining budget over the remaining time
        // (deltaThisStep = shiftDeltaRemaining * step/shiftTicksRemaining),
        // so the steps telescope to exactly the original total with no
        // rounding drift, and a shift's length only ever needs the two
        // scribed "remaining" counters — no separate start-of-shift
        // snapshot of the whole grid.
        private void TickShift()
        {
            EnsureGrid();
            int step = RM_AxisKernel.StepTicks(UpdateIntervalTicks, shiftTicksRemaining);
            float deltaThisStep = RM_AxisKernel.StepDelta(shiftDeltaRemaining, step, shiftTicksRemaining);

            if (!shiftIsRecede && deltaThisStep > 0f)
            {
                surgeRequested += deltaThisStep;
            }
            ApplyDeltaToAllCells(deltaThisStep);

            shiftDeltaRemaining -= deltaThisStep;
            shiftTicksRemaining -= step;

            if (RM_AxisKernel.ShiftFinished(shiftTicksRemaining))
            {
                shiftInProgress = false;
                shiftDeltaRemaining = 0f;
                if (shiftIsRecede)
                {
                    surgeRequested = 0f;
                    System.Array.Clear(surgeApplied, 0, surgeApplied.Length);
                    lastRecedeCompletedTick = Find.TickManager.TicksGame;
                }
            }
        }

        // The repaint (miasma_kit_spec.md M2's own "hard part") and the
        // salt-line presentation both ride this one pass over every cell,
        // rather than a second full-map scan for each — see
        // RM_GradientAxisRepaint's header for the floor-exclusion fix this
        // applies on every SetTerrain-equivalent write.
        private void ApplyDeltaToAllCells(float delta)
        {
            if (delta == 0f)
            {
                return;
            }

            EnsureGrid();
            RM_GradientAxisExtension ext = map.Biome != null ? map.Biome.GetModExtension<RM_GradientAxisExtension>() : null;
            float waterFloor = WaterFloor(ext);

            foreach (IntVec3 c in map.AllCells)
            {
                int idx = map.cellIndices.CellToIndex(c);
                float oldSalinity = salinity[idx];
                float cellDelta = delta;
                if (shiftIsRecede && delta < 0f)
                {
                    cellDelta = delta * RM_AxisKernel.AppliedFraction(surgeApplied[idx], surgeRequested);
                }
                float newSalinity = RM_AxisKernel.Apply(oldSalinity, cellDelta);
                if (!shiftIsRecede && delta > 0f)
                {
                    surgeApplied[idx] += newSalinity - oldSalinity;
                }
                salinity[idx] = newSalinity;

                if (ext != null)
                {
                    RM_GradientAxisRepaint.RepaintCell(map, c, newSalinity, ext, waterFloor);
                }

                if (RM_AxisKernel.InFleckBand(newSalinity, SaltLineFleckBand) && Rand.Chance(SaltLineFleckChance))
                {
                    FleckMaker.ThrowDustPuffThick(c.ToVector3Shifted(), map, SaltLineFleckScale, SaltLineFleckColor);
                }
            }
        }

        // The MTB clock itself (miasma_kit_spec.md M2, ban #4: "never
        // scheduled... the def carries no period field"). Deliberately NOT
        // driven by RM_Surge.xml's own Storyteller category — see that
        // file's header for why its category is Misc — this mechanism owns
        // its entire schedule here, in code, gated per-biome by
        // RM_GradientSurgeExtension being present at all (same "extension
        // absent = mechanism does nothing" fail-safe M1's own gate uses).
        private void TickSurgeRoll()
        {
            if (!RM_EnvironmentalHazardsSettings.gradientSurgeEnabled)
            {
                return;
            }

            RM_GradientSurgeExtension ext = map.Biome != null ? map.Biome.GetModExtension<RM_GradientSurgeExtension>() : null;
            if (ext == null || ext.incidentDef == null)
            {
                return;
            }

            float mtbDays = ext.baseMtbDays;
            // "Storm weather active", resolved concretely — see
            // RM_GradientSurgeExtension's own header for why this reads
            // live wind gust strength rather than the map's current
            // WeatherDef (M4's RM_MiasmaWeatherLock makes every OTHER
            // weather provably unreachable here, so there is no on-map
            // "storm weather" state left to check).
            if (map.windManager != null && map.windManager.WindSpeed >= ext.stormWindSpeedThreshold)
            {
                mtbDays *= ext.stormMtbMultiplier;
            }

            if (!Rand.MTBEventOccurs(mtbDays, GenDate.TicksPerDay, UpdateIntervalTicks))
            {
                return;
            }

            IncidentParms parms = StorytellerUtility.DefaultParmsNow(ext.incidentDef.category, map);
            if (ext.incidentDef.Worker.CanFireNow(parms))
            {
                ext.incidentDef.Worker.TryExecute(parms);
            }
        }

        public IEnumerable<IntVec3> SaltLineCells(float band = 0.05f)
        {
            EnsureGrid();
            foreach (IntVec3 c in map.AllCells)
            {
                float s = salinity[map.cellIndices.CellToIndex(c)];
                if (RM_AxisKernel.InSaltLine(s, band))
                {
                    yield return c;
                }
            }
        }

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Values.Look(ref shiftInProgress, "shiftInProgress", false);
            Scribe_Values.Look(ref shiftDeltaRemaining, "shiftDeltaRemaining", 0f);
            Scribe_Values.Look(ref shiftTicksRemaining, "shiftTicksRemaining", 0);
            Scribe_Values.Look(ref shiftIsRecede, "shiftIsRecede", false);
            Scribe_Values.Look(ref lastRecedeCompletedTick, "lastRecedeCompletedTick", -1);
            Scribe_Values.Look(ref updateCooldown, "updateCooldown", 0);
            Scribe_Values.Look(ref surgeRequested, "surgeRequested", 0f);

            // The per-cell salinity grid itself — closed this pass
            // (MIASMA_MECHANICS_1 continuation, 2026-09-26). Every prior
            // pass in this class's own history flagged this as owed: with
            // no Scribe of `salinity`, EnsureGrid() silently reallocates an
            // all-zero ("all fresh") array on every load, discarding the
            // salt line's real position and every surge's accumulated
            // shove/recede. Cribbed from TerrainGrid.ExposeTerrainGrid's
            // own per-cell pattern (Verse/TerrainGrid.cs) but through
            // Verse/MapExposeUtility.ExposeUshort — confirmed real, the
            // same RLE+deflate-via-DataExposeUtility.LookByteArray route
            // vanilla's own snow/fertility/roof grids use — rather than
            // TerrainDef shortHash lookups, since salinity is a continuous
            // 0..1 scalar, not a def reference. Quantized to ushort
            // (0..65535, ~1.5e-5 precision) rather than a byte: far finer
            // than anything ApplyDeltaToAllCells/RepaintCell act on, and
            // ushort is the primitive MapExposeUtility actually offers.
            MapExposeUtility.ExposeUshort(
                map,
                c => RM_AxisKernel.Quantize(SalinityAt(c)),
                (c, val) => SetSalinityAt(c, RM_AxisKernel.Dequantize(val)),
                "salinity");
            MapExposeUtility.ExposeUshort(
                map,
                c => RM_AxisKernel.Quantize(SurgeAppliedAt(c)),
                (c, val) => SetSurgeAppliedAt(c, RM_AxisKernel.Dequantize(val)),
                "surgeApplied");
        }
    }
}
