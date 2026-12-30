using RimWorld;
using Verse;

namespace RimMandrake.LanternDeeps
{
	// A vein of one mineral in the walls of a Deep, always where the cave cuts across it, so a crew that walks past sees
	// it. The lumps are the game's own (GenStep_ScatterLumpsMineable); only the start cell is choosier.
	public class GenStep_DeepVein : GenStep_ScatterLumpsMineable
	{
		// By name, not by def: the mineral may belong to a mod that is not loaded, and then this step does nothing.
		public string vein;
		public IntRange lumps = new IntRange(1, 1);

		public override int SeedPart => 1237834913;

		public override void Generate(Map map, GenStepParams parms)
		{
			ThingDef mineral = vein.NullOrEmpty() ? null : DefDatabase<ThingDef>.GetNamedSilentFail(vein);
			if (mineral == null || !DeepFloraPlanter.IsDeep(map))
			{
				return;
			}
			forcedDefToScatter = mineral;
			count = lumps.RandomInRange;
			base.Generate(map, parms);
		}

		protected override bool CanScatterAt(IntVec3 c, Map map)
		{
			if (!base.CanScatterAt(c, map))
			{
				return false;
			}
			foreach (IntVec3 d in GenAdj.CardinalDirections)
			{
				IntVec3 n = c + d;
				if (n.InBounds(map) && n.Standable(map))
				{
					return true;
				}
			}
			return false;
		}
	}
}
