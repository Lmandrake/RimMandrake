using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using RimMandrake.FlowWorks.LiquidTypes;
using RimMandrake.FlowWorks.Machinery;
using RimMandrake.FlowWorks.Sprinklers;
using Verse;

namespace RimMandrake.FlowWorks
{
	/// <summary>
	/// Bridge reads for sc_every_switch_off (FlowWorks 0.2.0 feature_switches_plain_by_conditions). Readings only: the scene flips each
	/// switch through the bridge's own settings call, lets the staged map run, and decides in Python whether any FlowWorks work went on.
	/// </summary>
	public static class RM_ConversionProof
	{
		private static List<Type> AllSettingsTypes()
		{
			var list = new List<Type>();
			foreach (Type t in typeof(RM_ConversionProof).Assembly.GetTypes())
			{
				if (t == null || !t.IsClass) continue;
				if (!t.Name.EndsWith("Settings", StringComparison.Ordinal)) continue;
				if (t.Namespace == null || !t.Namespace.StartsWith("RimMandrake.FlowWorks", StringComparison.Ordinal)) continue;
				list.Add(t);
			}
			return list.OrderBy(t => t.FullName, StringComparer.Ordinal).ToList();
		}

		/// <summary>The FlowWorks feature switches as the game holds them now: every public static bool field of a FlowWorks settings
		/// class that is a major 0.2.0 switch or is named "...Enabled". -> "SWITCHES count=N|Full.Type.Name: field=1,field=0,..." one segment per class.</summary>
		public static string ProofSwitchList(string arg)
		{
			var segments = new List<string>();
			int count = 0;
			foreach (Type t in AllSettingsTypes())
			{
				var fields = new List<string>();
				foreach (FieldInfo f in t.GetFields(BindingFlags.Public | BindingFlags.Static))
				{
					if (f.IsLiteral || f.IsInitOnly || f.FieldType != typeof(bool)) continue;
					if (!f.Name.EndsWith("Enabled", StringComparison.Ordinal) && Array.IndexOf(RM_SwitchConversionMath.Major020Switches, f.Name) < 0) continue;
					fields.Add(f.Name + "=" + ((bool)f.GetValue(null) ? 1 : 0));
					count++;
				}
				if (fields.Count > 0) segments.Add(t.FullName + ": " + string.Join(",", fields));
			}
			return "SWITCHES count=" + count + (segments.Count > 0 ? "|" + string.Join("|", segments) : "");
		}

		/// <summary>The work the staged rig does, read off the map: "tx,tz;fx,fz" = the tank that feeds the fountain and the fountain.
		/// -> "SWITCHWORK tankUnits=N tankLiquid=.. supply=.. mode=.. vfeRule=0|1". Work going on shows as the tank spent and the fountain fed.</summary>
		public static string ProofSwitchWork(string arg)
		{
			Map map = Find.CurrentMap;
			string[] cells = (arg ?? "").Split(';');
			if (map == null || cells.Length != 2 || !Cell(cells[0], out IntVec3 tc) || !Cell(cells[1], out IntVec3 fc))
			{
				return "REFUSED: expected tx,tz;fx,fz on the current map";
			}
			Building_LiquidTank tank = tc.GetFirstThing<Building_LiquidTank>(map);
			Building_RM_Fountain fountain = fc.GetFirstThing<Building_RM_Fountain>(map);
			if (tank == null || fountain == null)
			{
				return "REFUSED: no " + (tank == null ? "tank" : "fountain") + " at the cell";
			}
			FountainRenderMode mode = fountain.DrawnMode(out _);
			return "SWITCHWORK tankUnits=" + tank.storedUnits + " tankLiquid=" + (tank.storedLiquid?.defName ?? "-")
				+ " supply=" + fountain.lastSupplyRatio.ToString("0.###", System.Globalization.CultureInfo.InvariantCulture)
				+ " mode=" + mode + " vfeRule=" + (RM_SprinklerVFE.WaterRuleApplies(map) ? 1 : 0);
		}

		private static bool Cell(string s, out IntVec3 c)
		{
			c = IntVec3.Invalid;
			string[] xz = s.Split(',');
			if (xz.Length != 2 || !int.TryParse(xz[0], out int x) || !int.TryParse(xz[1], out int z)) return false;
			c = new IntVec3(x, 0, z);
			return c.InBounds(Find.CurrentMap);
		}
	}
}
