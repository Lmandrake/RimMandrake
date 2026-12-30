using System.Collections.Generic;
using RimWorld;
using Verse;
using Verse.Noise;

namespace RimMandrake.LanternDeeps
{
	// The Deep names its own stones: lanternstone for the main part of its ground, gloamstone for the rest, and never
	// what the world would roll.
	//
	// Why this exists: rock types for a map come from World.NaturalRockTypesIn(tile). A pocket map's tile is invalid, so
	// that call refuses every biomeSpecific rock and rolls two or three ordinary stones from a hash that is the same for
	// every pocket map. Adding lanternstone to that roll is not enough: the rock noise has lobes about 200 cells wide and
	// a Deep is 66, so whichever stone wins at one cell wins nearly everywhere, and most caves had no lanternstone at all.
	// With no lanternstone floor there is also no crystal, because RM_LanternstoneFormations stands only on that floor.
	//
	// MapGenerator calls RockNoises.Init once before any GenStep. This step runs at order 190: after the cave digger has
	// filled MapGenerator.Caves and before Underground_RocksFromGrid (200) reads the list. It replaces the list. The cut
	// between the two stones is taken from the noise over this cave's own open cells, so the share holds in every cave.
	// The gloamstone part stays dark: the hush hides there, and a lamp still means something.
	//
	// Loose chunks do not come from this list; the biome's forceRockTypes names them (GenStep_RockChunks).
	public class GenStep_LanternstoneRock : GenStep
	{
		private const string DeepBiomeDefName = "RM_LanternDeeps";
		private const string RockDefName = "RM_LanternstoneWall";
		private const string HostDefName = "RM_Gloamstone";

		// Lobes about 15 cells wide: a chamber or a stretch of gallery at a time.
		private const double LobeFrequency = 0.065;

		public override int SeedPart => 1237834912;

		public override void Generate(Map map, GenStepParams parms)
		{
			if (map.Biome == null || map.Biome.defName != DeepBiomeDefName)
			{
				return;
			}
			ThingDef rock = DefDatabase<ThingDef>.GetNamedSilentFail(RockDefName);
			if (rock == null)
			{
				Log.Error("[LanternDeeps] " + RockDefName + " is not loaded; the Deep will have no lanternstone rock.");
				return;
			}
			if (RockNoises.rockNoises == null)
			{
				Log.Error("[LanternDeeps] RockNoises not initialised before GenStep_LanternstoneRock; is this step ordered before Underground_RocksFromGrid?");
				return;
			}
			ThingDef host = DefDatabase<ThingDef>.GetNamedSilentFail(HostDefName);
			ModuleBase lobes = new Perlin(LobeFrequency, 2.0, 0.5, 4, Rand.Range(0, int.MaxValue), QualityMode.Medium);
			RockNoises.rockNoises.Clear();
			RockNoises.rockNoises.Add(new RockNoises.RockNoise { rockDef = rock, noise = lobes });
			if (host == null)
			{
				return;
			}
			List<float> open = new List<float>();
			MapGenFloatGrid caves = MapGenerator.Caves;
			foreach (IntVec3 c in map.AllCells)
			{
				if (caves[c] > 0f)
				{
					open.Add(lobes.GetValue(c));
				}
			}
			float cut = RM_DeepGroundKernel.ShareThreshold(open.ToArray(), LanternDeepsSettings.lanternstoneGroundShare);
			RockNoises.rockNoises.Add(new RockNoises.RockNoise { rockDef = host, noise = new Const(cut) });
		}
	}
}
