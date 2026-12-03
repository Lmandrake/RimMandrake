// Local fire weather (bar fire_weather): each burning area's column, its loft over the burning cells and its inflow,
// computed by RM_FireWeatherRule from the front's live heat; the inflow is a FireInflow local wind source, so every
// reader of the local vector (plumes, readers, the edge) sees it. Off (fireWeatherEnabled): no column, no inflow.
using System.Collections.Generic;
using RimWorld;
using Verse;

namespace RimMandrake.Ignition
{
    public partial class RM_IgnitionMapComponent
    {
        public const int FireWeatherStepTicks = 60;
        private readonly List<int> loftCells = new List<int>();
        private readonly HashSet<string> inflowIds = new HashSet<string>();

        private void TickFireWeather(int t)
        {
            if (t % FireWeatherStepTicks != 0) return;
            for (int k = 0; k < loftCells.Count; k++) loft[loftCells[k]] = 0f;
            loftCells.Clear();
            columnStrength = 0f;
            var keep = new HashSet<string>();
            if (S.FireWeatherEnabled && fireEdge != null && fireEdge.Fires.Count > 0)
            {
                var cells = new List<FireWeatherCell>(fireEdge.Fires.Count);
                foreach (KeyValuePair<Cell2, BurnRecord> kv in fireEdge.Fires)
                {
                    double heat = RM_EmberKernel.SourceHeat(kv.Value, gameMap.DrynessAt(kv.Key), t);
                    cells.Add(new FireWeatherCell(kv.Key, heat, IV(kv.Key).Roofed(map)));
                }
                var heatAt = new Dictionary<Cell2, FireWeatherCell>();
                foreach (FireWeatherCell c in cells) heatAt[c.Cell] = c;
                List<FireWeatherColumn> cols = RM_FireWeatherRule.Columns(cells);
                FireWeatherColumn best = default(FireWeatherColumn);
                for (int k = 0; k < cols.Count; k++)
                {
                    FireWeatherColumn col = cols[k];
                    foreach (Cell2 c in col.Cells)
                    {
                        FireWeatherCell fc = heatAt[c];
                        int i = Idx(c.X, c.Y);
                        loft[i] = (float)RM_FireWeatherRule.LoftOf(fc.Heat, fc.Roofed, col);
                        loftCells.Add(i);
                    }
                    if (col.Strength > best.Strength) best = col;
                    string id = "fireweather/" + k;
                    keep.Add(id);
                    RegisterLocalWindSource(RM_FireWeatherRule.InflowSource(id, col));
                    if (Find.CurrentMap == map && col.Strength > 1.0)
                        RM_IgnitionDraw.Column(map, col.CentreX, col.CentreY, col.Strength);
                }
                columnStrength = (float)best.Strength;
                if (best.Strength > 0) { columnX = (float)best.CentreX; columnZ = (float)best.CentreY; }
            }
            foreach (string id in inflowIds) if (!keep.Contains(id)) RemoveLocalWindSource(id);
            inflowIds.Clear();
            foreach (string id in keep) inflowIds.Add(id);
        }
    }
}
