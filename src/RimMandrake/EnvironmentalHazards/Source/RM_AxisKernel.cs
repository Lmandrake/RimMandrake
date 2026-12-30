using System;
using System.Collections.Generic;

namespace RimMandrake.EnvironmentalHazards
{
    // Verse-free arithmetic of the fresh->brine salinity axis (RM_MapComponent_GradientAxis) and the surge that drives
    // it (RM_GameCondition_GradientSurge). Pulled out so the offline fuzz in SelfTest/ can run the PRODUCTION
    // expressions with no game: every method is the exact expression the component used to carry inline (same float
    // operation order, same types). No `using Verse;` / UnityEngine here - the selftest project compiles this file
    // alone, so one landing in it breaks that build, which is the guard rail.
    public static class RM_AxisKernel
    {
        public const float ShortScale = 65535f;

        // Mathf.Clamp01 semantics, NaN included (NaN passes through).
        public static float Clamp01(float value)
        {
            if (value < 0f) return 0f;
            if (value > 1f) return 1f;
            return value;
        }

        // A river that oozes out of low ground (a seep) and does not come down from the mountains: every place where it begins, up the
        // river from this tile, is land no higher than maxSource. upstream(tile) names the tiles whose water flows into it.
        public static bool RiverIsSeep(int tile, Func<int, IEnumerable<int>> upstream, Func<int, bool> isSea, Func<int, float> height, float maxSource)
        {
            var seen = new HashSet<int> { tile };
            var open = new Stack<int>();
            open.Push(tile);
            while (open.Count > 0)
            {
                int at = open.Pop();
                bool begins = true;
                foreach (int up in upstream(at))
                {
                    begins = false;
                    if (seen.Add(up)) open.Push(up);
                }
                if (begins && (isSea(at) || height(at) > maxSource)) return false;
            }
            return true;
        }

        // The salinity that the WATER of a cell shows. The ground keeps the axis; a floor above it is the salt a seep brings along.
        public static float WaterSalinity(float salinity, float waterFloor)
        {
            return salinity > waterFloor ? salinity : waterFloor;
        }

        // ShiftAxis: a shift is never shorter than one tick.
        public static int ClampDuration(int durationTicks)
        {
            return durationTicks < 1 ? 1 : durationTicks;
        }

        // TickShift step 1: how many ticks of the remaining shift this throttled update consumes.
        public static int StepTicks(int updateInterval, int ticksRemaining)
        {
            return Math.Min(updateInterval, ticksRemaining);
        }

        // TickShift step 2: this update's proportional slice of the remaining delta (telescopes to the total).
        public static float StepDelta(float deltaRemaining, int step, int ticksRemaining)
        {
            return ticksRemaining > 0
                ? deltaRemaining * step / ticksRemaining
                : deltaRemaining;
        }

        public static bool ShiftFinished(int ticksRemaining)
        {
            return ticksRemaining <= 0;
        }

        // ApplyDeltaToAllCells: one cell.
        public static float Apply(float salinity, float delta)
        {
            return Clamp01(salinity + delta);
        }

        // AXIS_SURGE_CLAMP_DRIFT_1: the share of a cell's forward shove that the clamp actually let through.
        // A recede step is scaled by it, so a cell that saturated recedes only what it really gained.
        // requested <= 0 (no forward on record, e.g. an old save) keeps the unscaled recede.
        public static float AppliedFraction(float applied, float requested)
        {
            if (requested <= 1e-9f) return 1f;
            float f = applied / requested;
            return f < 0f ? 0f : (f > 1f ? 1f : f);
        }

        // The salt-line fleck band test (strict).
        public static bool InFleckBand(float salinity, float band)
        {
            return Math.Abs(salinity - 0.5f) < band;
        }

        // SaltLineCells membership (strict on both sides).
        public static bool InSaltLine(float salinity, float band)
        {
            return salinity > 0.5f - band && salinity < 0.5f + band;
        }

        // Scribe: the grid is saved as ushort and read back through SetSalinityAt's clamp.
        public static ushort Quantize(float salinity)
        {
            return (ushort)(int)Math.Round(salinity * ShortScale);
        }

        public static float Dequantize(ushort stored)
        {
            return stored / ShortScale;
        }

        // GradientSurge.Init: the forward shove, as a fraction of the half-extent the front crawls.
        public static float TotalDelta(int frontCells, int sizeX, int sizeZ)
        {
            float halfExtent = Math.Max(sizeX, sizeZ) * 0.5f;
            return halfExtent > 0f ? frontCells / (2f * halfExtent) : 0f;
        }

        // GradientSurge.End: the recede reverses most, never all, of the forward delta.
        public static float RecedeDelta(float totalDelta, float residualFraction)
        {
            return -totalDelta * (1f - residualFraction);
        }
    }
}
