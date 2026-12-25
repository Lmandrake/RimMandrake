using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Text;
using RimMandrake.CreatureBehaviors;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.Stillsand
{
    /// <summary>Test probe: what a click on a point of the map finds and selects, and the felt shade of a block of cells.</summary>
    public static class RM_ShapeProbe
    {
        private static List<Thing> Under(string at)
        {
            float[] n = at.Split(',').Select(s => float.Parse(s.Trim(), CultureInfo.InvariantCulture)).ToArray();
            return GenUI.ThingsUnderMouse(new Vector3(n[0], 0f, n[1]), 1f, new TargetingParameters { mustBeSelectable = true,
                canTargetPawns = true, canTargetBuildings = true, canTargetItems = true, canTargetPlants = true, mapObjectTargetsMustBeAutoAttackable = false });
        }

        /// <summary>"x,z;x,z;...": the things a click at each world point finds, first to last (the game's own search).</summary>
        public static string Click(string arg)
        {
            try
            {
                return string.Join("\n", arg.Split(';').Select(p => { List<Thing> f = Under(p); return p + " -> " + (f.Count == 0 ? "nothing" : string.Join(", ", f.Select(t => t.ThingID))); }));
            }
            catch (Exception e) { return "ERR " + e; }
        }

        /// <summary>"x,z": selects what that click finds first; its label, inspect text, buttons, brackets and tabs.</summary>
        public static string Select(string arg)
        {
            try
            {
                Find.Selector.ClearSelection();
                List<Thing> f = Under(arg);
                if (f.Count == 0) return arg + " -> nothing";
                Find.Selector.Select(f[0], false, false);
                Thing t = Find.Selector.SingleSelectedThing;
                if (t == null) return arg + " -> " + f[0].ThingID + " NOT SELECTED";
                List<string> can = t.GetGizmos().OfType<Command>().Select(g => g.LabelCap.ToString()).ToList();
                foreach (Designator d in Find.ReverseDesignatorDatabase.AllDesignators) if (d.CanDesignateThing(t).Accepted) can.Add(d.LabelCapReverseDesignating(t));
                return t.ThingID + " label=" + t.LabelCap + " | inspect=" + t.GetInspectString().Replace("\n", " / ") + " | buttons=" + string.Join(", ", can.Distinct())
                    + " | rect=" + (t.CustomRectForSelector?.ToString() ?? "own cells");
            }
            catch (Exception e) { return "ERR " + e; }
        }

        /// <summary>"x,z,r": takes every plant, item, filth and chunk off a disc, so that a scene stands on bare ground.</summary>
        public static string Clear(string arg)
        {
            try
            {
                Map map = Find.CurrentMap;
                int[] n = arg.Split(',').Select(s => int.Parse(s.Trim())).ToArray();
                List<Thing> gone = map.listerThings.AllThings.Where(t => !(t is Pawn) && t.def.destroyable && t.Position.DistanceTo(new IntVec3(n[0], 0, n[1])) <= n[2]).ToList();
                foreach (Thing t in gone) if (!t.Destroyed) t.Destroy();
                return "cleared " + gone.Count;
            }
            catch (Exception e) { return "ERR " + e; }
        }

        /// <summary>"def,x,z,growth": plants one at that growth (0 to 1).</summary>
        public static string Sow(string arg)
        {
            try
            {
                string[] a = arg.Split(',');
                Plant p = (Plant)ThingMaker.MakeThing(DefDatabase<ThingDef>.GetNamed(a[0].Trim()));
                p.Growth = float.Parse(a[3], CultureInfo.InvariantCulture);
                GenSpawn.Spawn(p, new IntVec3(int.Parse(a[1]), 0, int.Parse(a[2])), Find.CurrentMap);
                return p.ThingID;
            }
            catch (Exception e) { return "ERR " + e; }
        }

        /// <summary>"x,z,w,h": the share of full shade felt on each cell in tenths (". " none, "0".."9", "#" full), north row first.</summary>
        public static string Rows(string arg)
        {
            try
            {
                Map map = Find.CurrentMap;
                int[] n = arg.Split(',').Select(s => int.Parse(s.Trim())).ToArray();
                RM_MapComponent_ShadeGrid g = RM_MapComponent_ShadeGrid.For(map);
                StringBuilder sb = new StringBuilder();
                for (int z = n[1] + n[3] - 1; z >= n[1]; z--)
                {
                    for (int x = n[0]; x < n[0] + n[2]; x++)
                    {
                        float s = 1f - g.ExposureAt(new IntVec3(x, 0, z));
                        sb.Append(s < 0.005f ? '.' : s >= 0.95f ? '#' : (char)('0' + (int)(s * 10f)));
                    }
                    sb.Append(" z=").Append(z).Append('\n');
                }
                return sb.ToString();
            }
            catch (Exception e) { return "ERR " + e; }
        }
    }
}
