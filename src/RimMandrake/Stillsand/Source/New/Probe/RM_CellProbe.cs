using System;
using System.Linq;
using System.Text;
using RimWorld;
using Verse;

namespace RimMandrake.Stillsand
{
    /// <summary>Read-only test probe: what stands on a cell or a rect (terrain, roof, things, snow, fog).</summary>
    public static class RM_CellProbe
    {
        /// <summary>"x,z" one cell in full; "x,z,w,h" a terrain map (one letter per terrain def, legend below).</summary>
        public static string At(string arg)
        {
            try
            {
                Map map = Find.CurrentMap;
                int[] n = arg.Split(',').Select(s => int.Parse(s.Trim())).ToArray();
                if (n.Length == 2)
                {
                    IntVec3 c = new IntVec3(n[0], 0, n[1]);
                    StringBuilder sb = new StringBuilder();
                    sb.Append("terrain=").Append(map.terrainGrid.TerrainAt(c)?.defName)
                      .Append(" under=").Append(map.terrainGrid.UnderTerrainAt(c)?.defName)
                      .Append(" roof=").Append(c.GetRoof(map)?.defName ?? "none")
                      .Append(" fogged=").Append(c.Fogged(map))
                      .Append(" snow=").Append(map.snowGrid.GetDepth(c).ToString("0.00"))
                      .Append(" sand=").Append((map.sandGrid?.GetDepth(c) ?? 0f).ToString("0.00"))
                      .Append(" glow=").Append(map.glowGrid.GroundGlowAt(c).ToString("0.00"))
                      .Append(" temp=").Append(GenTemperature.GetTemperatureForCell(c, map).ToString("0.0"))
                      .Append(" walkable=").Append(c.Walkable(map))
                      .Append(" things=[").Append(string.Join(", ", c.GetThingList(map).Select(t => t.ThingID))).Append("]");
                    return sb.ToString();
                }
                StringBuilder g = new StringBuilder();
                var legend = new System.Collections.Generic.Dictionary<string, char>();
                for (int z = n[1] + n[3] - 1; z >= n[1]; z--)
                {
                    for (int x = n[0]; x < n[0] + n[2]; x++)
                    {
                        IntVec3 c = new IntVec3(x, 0, z);
                        if (!c.InBounds(map)) { g.Append(' '); continue; }
                        string d = map.terrainGrid.TerrainAt(c).defName;
                        if (!legend.TryGetValue(d, out char ch)) { ch = (char)('a' + legend.Count); legend[d] = ch; }
                        g.Append(ch);
                    }
                    g.Append('\n');
                }
                g.Append(string.Join(" ", legend.Select(k => k.Value + "=" + k.Key)));
                return g.ToString();
            }
            catch (Exception e) { return "ERR " + e; }
        }
    }
}
