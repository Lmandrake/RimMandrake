using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text;
using RimWorld;
using Verse;

namespace RimMandrake.UtilityCreatures
{
	/// <summary>
	/// Thin live-game proof surface read by src/RimMandrake/UtilityCreatures/validation.py through RimBridge.
	/// Holds NO test logic or verdicts: only reads live state and calls the shipped TryIssueCommand / TryEvaluateNature
	/// / settings accessors.
	/// </summary>
	public static class RM_UtilityCreaturesProof
	{
		/// <summary>
		/// Read current Mod Settings or set key=value pairs (e.g. "commandsEnabled=false,diggerNatureEnabled=false" or "reset").
		/// </summary>
		public static string ProofSettings(string arg)
		{
			if (!string.IsNullOrWhiteSpace(arg))
			{
				string trimmed = arg.Trim();
				if (string.Equals(trimmed, "reset", StringComparison.OrdinalIgnoreCase))
				{
					UtilityCreaturesSettings.ResetToDefaults();
				}
				else
				{
					string[] pairs = trimmed.Split(',');
					for (int i = 0; i < pairs.Length; i++)
					{
						string[] kv = pairs[i].Split('=');
						if (kv.Length != 2) continue;
						string k = kv[0].Trim();
						string v = kv[1].Trim();
						switch (k)
						{
							// restore-check: ok settings setter helper; callers in validation.py restore in try/finally
							case "commandsEnabled":
								if (bool.TryParse(v, out bool b1)) UtilityCreaturesSettings.commandsEnabled = b1; // restore-check: ok
								break;
							case "diggerNatureEnabled":
								if (bool.TryParse(v, out bool b2)) UtilityCreaturesSettings.diggerNatureEnabled = b2; // restore-check: ok
								break;
							case "fellerNatureEnabled":
								if (bool.TryParse(v, out bool b3)) UtilityCreaturesSettings.fellerNatureEnabled = b3; // restore-check: ok
								break;
							case "diggerNatureFrequency":
								if (float.TryParse(v, NumberStyles.Float, CultureInfo.InvariantCulture, out float f1))
									UtilityCreaturesSettings.diggerNatureFrequency = RM_UtilitySettingsSnapshot.ClampFrequency(f1); // restore-check: ok
								break;
							case "fellerNatureFrequency":
								if (float.TryParse(v, NumberStyles.Float, CultureInfo.InvariantCulture, out float f2))
									UtilityCreaturesSettings.fellerNatureFrequency = RM_UtilitySettingsSnapshot.ClampFrequency(f2); // restore-check: ok
								break;
							case "commandWorkSpeedMultiplier":
								if (float.TryParse(v, NumberStyles.Float, CultureInfo.InvariantCulture, out float f3))
									UtilityCreaturesSettings.commandWorkSpeedMultiplier = RM_UtilitySettingsSnapshot.ClampWorkSpeed(f3); // restore-check: ok
								break;
						}
					}
				}
			}

			RM_UtilitySettingsSnapshot s = UtilityCreaturesSettings.Snapshot();
			return string.Format(
				CultureInfo.InvariantCulture,
				"commandsEnabled={0} diggerNatureEnabled={1} fellerNatureEnabled={2} diggerNatureFrequency={3:0.##} fellerNatureFrequency={4:0.##} commandWorkSpeedMultiplier={5:0.##}",
				s.CommandsEnabled,
				s.DiggerNatureEnabled,
				s.FellerNatureEnabled,
				s.DiggerNatureFrequency,
				s.FellerNatureFrequency,
				s.CommandWorkSpeedMultiplier);
		}

		/// <summary>
		/// Invokes the shipped CompUtilityCreature.TryIssueCommand on a rectangle:
		/// arg = "pawnThingId,minX,minZ,maxX,maxZ"
		/// </summary>
		public static string ProofTriggerDrag(string arg)
		{
			Map map = Find.CurrentMap;
			if (map == null || string.IsNullOrWhiteSpace(arg))
			{
				return "REFUSED: need current map and pawnId,minX,minZ,maxX,maxZ";
			}
			string[] p = arg.Split(',');
			if (p.Length < 5
				|| !int.TryParse(p[0].Trim(), out int pawnId)
				|| !int.TryParse(p[1].Trim(), out int minX)
				|| !int.TryParse(p[2].Trim(), out int minZ)
				|| !int.TryParse(p[3].Trim(), out int maxX)
				|| !int.TryParse(p[4].Trim(), out int maxZ))
			{
				return "REFUSED: bad arg format";
			}
			Pawn pawn = FindPawnById(map, pawnId);
			CompUtilityCreature comp = pawn?.TryGetComp<CompUtilityCreature>();
			if (comp == null)
			{
				return "REFUSED: utility pawn not found id=" + pawnId;
			}
			var cells = new List<IntVec3>();
			for (int x = Math.Min(minX, maxX); x <= Math.Max(minX, maxX); x++)
			{
				for (int z = Math.Min(minZ, maxZ); z <= Math.Max(minZ, maxZ); z++)
				{
					cells.Add(new IntVec3(x, 0, z));
				}
			}
			RM_OrderValidationResult res = comp.TryIssueCommand(cells);
			return "accepted=" + res.Accepted
				+ " kind=" + res.Kind
				+ " reason=" + res.Reason
				+ " cells=" + res.AcceptedCells.Count
				+ " targetDepth=" + res.TargetDepth
				+ " msg=" + (res.Message ?? "none");
		}

		/// <summary>
		/// Returns live status of one utility pawn (arg = "pawnThingId") or all utility pawns on the map.
		/// </summary>
		public static string ProofPawnState(string arg)
		{
			Map map = Find.CurrentMap;
			if (map == null) return "REFUSED: no map";

			var sb = new StringBuilder();
			int filterId = -1;
			if (!string.IsNullOrWhiteSpace(arg))
			{
				int.TryParse(arg.Trim(), out filterId);
			}
			foreach (Pawn p in map.mapPawns.AllPawnsSpawned)
			{
				if (filterId >= 0 && p.thingIDNumber != filterId) continue;
				CompUtilityCreature comp = p.TryGetComp<CompUtilityCreature>();
				if (comp == null && filterId < 0) continue;

				if (sb.Length > 0) sb.Append(" || ");
				RM_GizmoDecision giz = comp != null ? comp.EvaluateGizmo() : default;
				CompAnimalPenMarker pen = AnimalPenUtility.GetCurrentPenOf(p, false);
				sb.Append("id=").Append(p.thingIDNumber)
					.Append(" def=").Append(p.def.defName)
					.Append(" pos=").Append(p.Position.x).Append(",").Append(p.Position.z)
					.Append(" fac=").Append(p.Faction == Faction.OfPlayer ? "player" : "other")
					.Append(" pen=").Append(pen != null ? pen.parent.thingIDNumber.ToString() : "none")
					.Append(" job=").Append(p.CurJobDef != null ? p.CurJobDef.defName : "none")
					.Append(" gizmo=").Append(giz.ShowCommandGizmo)
					.Append(" activeCmd=").Append(comp != null && comp.HasActiveCommand)
					.Append(" remCells=").Append(comp != null ? comp.CommandRecord.RemainingCells.Count : 0)
					.Append(" giveUp=").Append(comp != null ? comp.CommandRecord.LastGiveUpReason.ToString() : "None")
					.Append(" natureActs=").Append(comp != null ? comp.NatureActCount : 0)
					.Append(" natureTicks=").Append(comp != null ? comp.NatureWorkTicks : 0)
					.Append(" felledMem=").Append(comp != null ? string.Join(";", comp.RememberedTreeDefs) : "")
					.Append(" inspect=").Append(((comp != null ? comp.CompInspectStringExtra() : null) ?? "none").Replace('\n', '/'));
			}
			return sb.Length > 0 ? sb.ToString() : "none";
		}

		/// <summary>
		/// Reads the cell's nature sign line: arg = "x,z" or "all".
		/// </summary>
		public static string ProofCellSign(string arg)
		{
			Map map = Find.CurrentMap;
			if (map == null) return "REFUSED: no map";
			RM_MapComponent_UtilitySigns signs = map.GetComponent<RM_MapComponent_UtilitySigns>();
			if (signs == null) return "none";
			if (string.IsNullOrWhiteSpace(arg) || string.Equals(arg.Trim(), "all", StringComparison.OrdinalIgnoreCase))
			{
				var sb = new StringBuilder();
				foreach (KeyValuePair<IntVec3, string> kv in signs.AllActiveSigns())
				{
					if (sb.Length > 0) sb.Append(" | ");
					sb.Append(kv.Key.x).Append(",").Append(kv.Key.z).Append("=").Append(kv.Value);
				}
				return sb.Length > 0 ? sb.ToString() : "none";
			}
			string[] p = arg.Split(',');
			if (p.Length < 2 || !int.TryParse(p[0].Trim(), out int x) || !int.TryParse(p[1].Trim(), out int z))
			{
				return "REFUSED: need x,z or all";
			}
			string line = signs.InspectLineAt(new IntVec3(x, 0, z));
			return string.IsNullOrEmpty(line) ? "none" : line;
		}

		private static Pawn FindPawnById(Map map, int id)
		{
			foreach (Pawn p in map.mapPawns.AllPawnsSpawned)
			{
				if (p.thingIDNumber == id) return p;
			}
			return null;
		}
	}
}
