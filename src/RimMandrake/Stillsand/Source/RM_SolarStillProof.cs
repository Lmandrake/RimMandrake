using Verse;

namespace RimMandrake.Stillsand
{
    /// <summary>
    /// A static_call surface for validation.py's water chain ("wringing_still_makes_water"): it runs ONE still cycle outright,
    /// exactly what a fired CompTickRare does (FindFeed + Consume), so the row does not wait 6,000 sunlit ticks.
    /// </summary>
    public static class RM_SolarStillProof
    {
        /// <summary>Every still on the current map: sun, rate, feed, progress, water made.</summary>
        public static string State(string unused)
        {
            Map map = Find.CurrentMap;
            if (map == null) return "no map";
            System.Text.StringBuilder sb = new System.Text.StringBuilder("switch=" + RM_StillsandScope.SolarStill + " sun=" + RM_SunPower.Intensity(map).ToString("0.00"));
            foreach (Building b in map.listerBuildings.allBuildingsColonist)
            {
                RM_CompSolarStill st = b.TryGetComp<RM_CompSolarStill>();
                if (st == null) continue;
                RM_CompSunPowered sun = b.TryGetComp<RM_CompSunPowered>();
                bool feed = st.FindFeed(out Thing stock, out int units, out int litres);
                sb.Append(" | ").Append(b.def.defName).Append('@').Append(b.Position.x).Append(',').Append(b.Position.z)
                  .Append(" on=").Append(st.EnabledInSettings)
                  .Append(" sunFactor=").Append(sun == null ? "?" : sun.SunFactor.ToString("0.00")).Append(" canWork=").Append(sun?.CanWork)
                  .Append(" rate=").Append(st.RateFactor().ToString("0.00"))
                  .Append(" feed=").Append(feed ? stock.def.defName + "x" + units + "->" + litres + "L" : "none")
                  .Append(" progress=").Append(st.Progress.ToString("0.00")).Append(" cycles=").Append(st.cycles).Append(" made=").Append(st.made);
            }
            return sb.ToString();
        }

        /// <summary>"x,z" (a cell of a solar or wringing still on the current map) -&gt; one cycle run now:
        /// "CYCLE ran=bool feed=defName units=n litres=n water=defName".</summary>
        public static string ProofStillCycle(string arg)
        {
            Map map = Find.CurrentMap;
            string[] a = (arg ?? "").Split(',');
            if (map == null || a.Length != 2 || !int.TryParse(a[0], out int x) || !int.TryParse(a[1], out int z))
            {
                return "REFUSED: arg must be x,z on a current map";
            }
            IntVec3 c = new IntVec3(x, 0, z);
            if (!c.InBounds(map))
            {
                return "REFUSED: out of bounds";
            }
            foreach (Thing t in c.GetThingList(map))
            {
                RM_CompSolarStill still = t.TryGetComp<RM_CompSolarStill>();
                if (still == null)
                {
                    continue;
                }
                if (!still.FindFeed(out Thing stock, out int units, out int litres))
                {
                    return "CYCLE ran=False feed=none still=" + t.ThingID;
                }
                string feed = stock.def.defName;
                still.Consume(stock, units, litres);
                return "CYCLE ran=True feed=" + feed + " units=" + units + " litres=" + litres
                    + " water=" + (RM_CompSolarStill.WaterDef()?.defName ?? "none") + " still=" + t.ThingID;
            }
            return "NONE: no still at " + x + "," + z;
        }
    }
}
