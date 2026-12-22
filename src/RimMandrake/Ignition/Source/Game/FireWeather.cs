// Local fire weather (bar fire_weather): each burning area's column, its loft over the burning cells and its inflow,
// computed by RM_FireWeatherRule from the front's live heat; the inflow is a FireInflow local wind source, so every
// reader of the local vector (plumes, readers, the edge) sees it. Off (fireWeatherEnabled): no column, no inflow.
using System.Collections.Generic;
using RimWorld;
using Verse;
using Verse.Sound;

namespace RimMandrake.Ignition
{
    public partial class RM_IgnitionMapComponent
    {
        public const int FireWeatherStepTicks = 60;
        /// <summary>The roar share (0..1) of the strongest burning area's sound (RM_FireWeatherRule.RoarOf); 0 with no
        /// column or with fire weather off. A state read for the live plan; the sustainer plays it.</summary>
        public float fireRoar;
        private Sustainer roarSustainer;
        private IntVec3 roarAt = IntVec3.Invalid;
        private static SoundDef roarDef;
        /// <summary>The roar follows its column: a centre that moved this far starts the sound again at the new centre.</summary>
        private const int RoarFollowCells = 8;
        private readonly List<int> loftCells = new List<int>();
        private readonly HashSet<string> inflowIds = new HashSet<string>();
        // per-step scratch (TickFireWeather is not re-entrant; none of it escapes the step)
        private readonly HashSet<string> fwKeep = new HashSet<string>();
        private readonly List<FireWeatherCell> fwCells = new List<FireWeatherCell>();
        private readonly Dictionary<Cell2, FireWeatherCell> fwHeatAt = new Dictionary<Cell2, FireWeatherCell>();
        private readonly RM_FireWeatherRule.ColumnsScratch fwColumns = new RM_FireWeatherRule.ColumnsScratch();
        /// <summary>The inflow source ids by column index ("fireweather/" + k), built once each.</summary>
        private readonly List<string> fwIds = new List<string>();

        private string FireWeatherId(int k)
        {
            while (fwIds.Count <= k) fwIds.Add("fireweather/" + fwIds.Count);
            return fwIds[k];
        }

        private void TickFireWeather(int t)
        {
            if (t % FireWeatherStepTicks != 0) return;
            for (int k = 0; k < loftCells.Count; k++) loft[loftCells[k]] = 0f;
            loftCells.Clear();
            columnStrength = 0f;
            HashSet<string> keep = fwKeep;
            keep.Clear();
            // the column reads the moving front's live records: with moving fire off the front is frozen, so no column,
            // no inflow and no roar (the inflow sources are removed below)
            if (S.FireWeatherEnabled && S.MovingFireEnabled && fireEdge != null && fireEdge.Fires.Count > 0)
            {
                List<FireWeatherCell> cells = fwCells;
                cells.Clear();
                foreach (KeyValuePair<Cell2, BurnRecord> kv in fireEdge.Fires)
                {
                    double heat = RM_EmberKernel.SourceHeat(kv.Value, gameMap.DrynessAt(kv.Key), t);
                    cells.Add(new FireWeatherCell(kv.Key, heat, IV(kv.Key).Roofed(map)));
                }
                Dictionary<Cell2, FireWeatherCell> heatAt = fwHeatAt;
                heatAt.Clear();
                for (int k = 0; k < cells.Count; k++) heatAt[cells[k].Cell] = cells[k];
                List<FireWeatherColumn> cols = RM_FireWeatherRule.Columns(cells, fwColumns);
                FireWeatherColumn best = default(FireWeatherColumn);
                for (int k = 0; k < cols.Count; k++)
                {
                    FireWeatherColumn col = cols[k];
                    for (int ci = 0; ci < col.Cells.Count; ci++)
                    {
                        Cell2 c = col.Cells[ci];
                        FireWeatherCell fc = heatAt[c];
                        int i = Idx(c.X, c.Y);
                        loft[i] = (float)RM_FireWeatherRule.LoftOf(fc.Heat, fc.Roofed, col);
                        loftCells.Add(i);
                    }
                    if (col.Strength > best.Strength) best = col;
                    string id = FireWeatherId(k);
                    keep.Add(id);
                    RegisterLocalWindSource(RM_FireWeatherRule.InflowSource(id, col));
                    if (Find.CurrentMap == map && col.Strength > 1.0)
                        RM_IgnitionDraw.Column(map, col.CentreX, col.CentreY, col.Strength);
                }
                columnStrength = (float)best.Strength;
                if (best.Strength > 0) { columnX = (float)best.CentreX; columnZ = (float)best.CentreY; }
            }
            fireRoar = columnStrength > 0f ? (float)RM_FireWeatherRule.RoarOf(columnStrength, windStrength) : 0f;
            foreach (string id in inflowIds) if (!keep.Contains(id)) RemoveLocalWindSource(id);
            inflowIds.Clear();
            foreach (string id in keep) inflowIds.Add(id);
            keep.Clear();
            fwCells.Clear();
            fwHeatAt.Clear();
        }

        /// <summary>One sound per map for the strongest burning area (plan.md: decouple sound from individual flecks; a
        /// nearby crackle mixes up to a sustained roar with the same heat and wind). Vanilla's per-fire FireBurning crackle
        /// stays; this adds the area's mix (RM_IgnitionFireRoar, external parameter IgnitionRoar). Called every frame on
        /// the current map.</summary>
        private void UpdateFireSound()
        {
            if (fireRoar <= 0.01f || !S.FireWeatherEnabled)
            {
                EndFireSound();
                return;
            }
            if (roarDef == null) roarDef = DefDatabase<SoundDef>.GetNamedSilentFail("RM_IgnitionFireRoar");
            if (roarDef == null) return;
            var at = new IntVec3((int)columnX, 0, (int)columnZ);
            if (!at.InBounds(map)) return;
            if (roarSustainer != null && (roarSustainer.Ended || !roarAt.IsValid || roarAt.DistanceTo(at) > RoarFollowCells)) EndFireSound();
            if (roarSustainer == null)
            {
                roarSustainer = roarDef.TrySpawnSustainer(SoundInfo.InMap(new TargetInfo(at, map), MaintenanceType.PerFrame));
                roarAt = at;
            }
            if (roarSustainer == null) return;
            roarSustainer.externalParams["IgnitionRoar"] = fireRoar;
            roarSustainer.Maintain();
        }

        private void EndFireSound()
        {
            if (roarSustainer != null && !roarSustainer.Ended) roarSustainer.End();
            roarSustainer = null;
            roarAt = IntVec3.Invalid;
        }
    }
}
