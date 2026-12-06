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
}
