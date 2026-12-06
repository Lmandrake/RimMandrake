using System.Collections.Generic;
using Verse;

namespace RimMandrake.UtilityCreatures
{
	/// <summary>
	/// MapComponent storing recent unordered nature traces keyed by cell index (R_SIGN_BOTH_WAYS).
	/// Each entry records which animal changed the cell and what it did, expires after SignLifetimeDays
	/// game days, and survives save/load cleanly.
	/// </summary>
	public class RM_MapComponent_UtilitySigns : MapComponent
	{
		/// <summary>R_SIGN_BOTH_WAYS: "for some days" = 5 game days (300,000 ticks).</summary>
		public const int SignLifetimeTicks = 300000;

		private Dictionary<int, string> signTextByCell = new Dictionary<int, string>();
		private Dictionary<int, int> signTickByCell = new Dictionary<int, int>();

		private List<int> saveTextKeys;
		private List<string> saveTextValues;
		private List<int> saveTickKeys;
		private List<int> saveTickValues;

		public RM_MapComponent_UtilitySigns(Map map) : base(map)
		{
		}

		public int ActiveSignCount => signTextByCell.Count;

		public void Record(IntVec3 c, Pawn animal, RM_NatureActKind act)
		{
			if (!c.InBounds(map) || act == RM_NatureActKind.None)
			{
				return;
			}
			string label = animal != null ? animal.LabelShortCap : "Utility creature";
			string text = RM_NatureKernel.FormatSignText(act, label);
			if (string.IsNullOrEmpty(text))
			{
				return;
			}
			int idx = map.cellIndices.CellToIndex(c);
			signTextByCell[idx] = text;
			signTickByCell[idx] = Find.TickManager != null ? Find.TickManager.TicksGame : 0;
		}

		public string InspectLineAt(IntVec3 c)
		{
			if (!c.InBounds(map))
			{
				return null;
			}
			int idx = map.cellIndices.CellToIndex(c);
			if (!signTextByCell.TryGetValue(idx, out string text))
			{
				return null;
			}
			int now = Find.TickManager != null ? Find.TickManager.TicksGame : 0;
			if (signTickByCell.TryGetValue(idx, out int recordedTick) && (now - recordedTick) > SignLifetimeTicks)
			{
				signTextByCell.Remove(idx);
				signTickByCell.Remove(idx);
				return null;
			}
			return text;
		}

		public IEnumerable<KeyValuePair<IntVec3, string>> AllActiveSigns()
		{
			int now = Find.TickManager != null ? Find.TickManager.TicksGame : 0;
			foreach (KeyValuePair<int, string> kv in signTextByCell)
			{
				if (signTickByCell.TryGetValue(kv.Key, out int t) && (now - t) > SignLifetimeTicks)
				{
					continue;
				}
				yield return new KeyValuePair<IntVec3, string>(map.cellIndices.IndexToCell(kv.Key), kv.Value);
			}
		}

		public override void ExposeData()
		{
			base.ExposeData();
			Scribe_Collections.Look(ref signTextByCell, "rmUtilitySignText", LookMode.Value, LookMode.Value, ref saveTextKeys, ref saveTextValues);
			Scribe_Collections.Look(ref signTickByCell, "rmUtilitySignTick", LookMode.Value, LookMode.Value, ref saveTickKeys, ref saveTickValues);
			if (signTextByCell == null) signTextByCell = new Dictionary<int, string>();
			if (signTickByCell == null) signTickByCell = new Dictionary<int, int>();
		}
	}
}
