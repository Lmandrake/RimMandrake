using System;

namespace RimMandrake.FlowWorks.Machinery
{
	/// <summary>
	/// works_on_approved_footprints (FlowWorks 0.2.0):
	/// Approved footprints, turning rules, port geometry per rotation, rebuild-over-ruin matching, and player-facing
	/// "Refurbished" naming check for the four industrial liquid works:
	///   - Pumping station:    3x3, fixed facing (rotatable=false), reach 6
	///   - Tar refinery:       4x2 (long side south), rotatable=true
	///   - Desalination plant: 4x3, rotatable=true
	///   - Detox works:        3x3, fixed facing (rotatable=false)
	/// Verse-free: compiled into Source/SelfTest (WorksFootprintChecks.cs).
	/// </summary>
	public static class RM_WorksFootprintMath
	{
		public struct WorksSpec
		{
			public string BaseName;
			public int Width;
			public int Height;
			public bool Rotatable;
			public int Reach;
		}

		public static readonly WorksSpec[] ApprovedSpecs =
		{
			new WorksSpec { BaseName = "RM_PumpingStation", Width = 3, Height = 3, Rotatable = false, Reach = 6 },
			new WorksSpec { BaseName = "RM_TarRefinery",    Width = 4, Height = 2, Rotatable = true,  Reach = 0 },
			new WorksSpec { BaseName = "RM_DesalPlant",     Width = 4, Height = 3, Rotatable = true,  Reach = 0 },
			new WorksSpec { BaseName = "RM_DetoxWorks",     Width = 3, Height = 3, Rotatable = false, Reach = 0 },
		};

		public static bool TrySpec(string baseName, out WorksSpec spec)
		{
			for (int i = 0; i < ApprovedSpecs.Length; i++)
			{
				if (ApprovedSpecs[i].BaseName == baseName)
				{
					spec = ApprovedSpecs[i];
					return true;
				}
			}
			spec = default;
			return false;
		}

		/// <summary>Footprint (w, h) after turning by Rot4 int (0 N, 1 E, 2 S, 3 W).</summary>
		public static void RotatedSize(int baseW, int baseH, int rot, out int w, out int h)
		{
			int r = ((rot % 4) + 4) % 4;
			if (r == 1 || r == 3)
			{
				w = baseH;
				h = baseW;
			}
			else
			{
				w = baseW;
				h = baseH;
			}
		}

		/// <summary>Occupied footprint min corner (minX, minZ) matching RimWorld GenAdj.OccupiedRect(center, rot, size).</summary>
		public static void OccupiedMin(int posX, int posZ, int baseW, int baseH, int rot, out int minX, out int minZ, out int w, out int h)
		{
			int r = ((rot % 4) + 4) % 4;
			RotatedSize(baseW, baseH, r, out w, out h);
			int cx = posX;
			int cz = posZ;
			if (r == 1 && (h & 1) == 0) cz--;
			else if (r == 2)
			{
				if ((w & 1) == 0) cx--;
				if ((h & 1) == 0) cz--;
			}
			else if (r == 3 && (w & 1) == 0) cx--;
			minX = cx - (w - 1) / 2;
			minZ = cz - (h - 1) / 2;
		}

		/// <summary>May a rebuilt tier at (newX, newZ, newRot) be placed over its ruin at (ruinX, ruinZ, ruinRot)?
		/// Non-rotatable (square) works match on Position; rotatable non-square works must match both Position and facing axis
		/// (exact rotation for asymmetric art, or same occupied cell set) so the rebuild fits the old cells.</summary>
		public static bool CanRestoreOver(int ruinX, int ruinZ, int ruinRot, int newX, int newZ, int newRot, bool rotatable)
		{
			if (ruinX != newX || ruinZ != newZ)
			{
				return false;
			}
			if (!rotatable)
			{
				return true;
			}
			int rr = ((ruinRot % 4) + 4) % 4;
			int nr = ((newRot % 4) + 4) % 4;
			return rr == nr;
		}

		/// <summary>Whether a player-facing label or description avoids the retired word "Repaired" (must use "Refurbished").</summary>
		public static bool NoRepairedInPlayerText(string text)
		{
			if (string.IsNullOrEmpty(text)) return true;
			return text.IndexOf("repaired", StringComparison.OrdinalIgnoreCase) < 0;
		}
	}
}
