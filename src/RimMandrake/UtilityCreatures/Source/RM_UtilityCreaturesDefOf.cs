using RimWorld;
using Verse;

namespace RimMandrake.UtilityCreatures
{
	[DefOf]
	public static class RM_UtilityCreaturesDefOf
	{
		public static StatDef RM_UtilityWorkSpeed;

		public static TrainableDef RM_Train_DigPit;
		public static TrainableDef RM_Train_ClearTrees;

		public static JobDef RM_FellTreeAnimal;
		public static JobDef RM_DigPitAnimal;
		public static JobDef RM_MineRockAnimal;
		public static JobDef RM_RefillPitAnimal;
		public static JobDef RM_PlantSaplingAnimal;

		public static ThingDef RM_UtilityDigger;
		public static ThingDef RM_UtilityFeller;

		static RM_UtilityCreaturesDefOf()
		{
			DefOfHelper.EnsureInitializedInCtor(typeof(RM_UtilityCreaturesDefOf));
		}
	}

	/// <summary>
	/// What the feller fells and replants: a tree, never a stump. RimWorld's chopped and smashed stumps carry
	/// plant.IsTree with plant.isStump set; vanilla's chop-wood order skips them (Designator_PlantsHarvestWood).
	/// </summary>
	public static class RM_TreeRule
	{
		public static bool IsFellableTree(ThingDef def)
		{
			return def?.plant != null && def.plant.IsTree && !def.plant.isStump;
		}
	}
}
