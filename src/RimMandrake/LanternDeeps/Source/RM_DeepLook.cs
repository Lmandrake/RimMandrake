using UnityEngine;
using Verse;

namespace RimMandrake.LanternDeeps
{
	// The Deep's own ground. Gloamstone's rough floor is a def the game generates from the rock (with the base game's
	// rough-stone picture, tinted); here it gets the cave's own picture. Done at startup because a generated def has no
	// XML to patch. If the picture is absent the game's own stays.
	[StaticConstructorOnStartup]
	public static class RM_DeepLook
	{
		static RM_DeepLook()
		{
			Retex("RM_Gloamstone_Rough", "RM_LanternDeeps/Terrains/GloamstoneRough", new Color32(105, 112, 140, 255));
			// the dug face and the worn floor keep the game's pictures; their tint follows the new floor's brightness
			Retex("RM_Gloamstone_RoughHewn", null, new Color32(88, 96, 122, 255));
			Retex("RM_Gloamstone_Smooth", null, new Color32(84, 92, 120, 255));
		}

		private static void Retex(string defName, string path, Color color)
		{
			TerrainDef def = DefDatabase<TerrainDef>.GetNamedSilentFail(defName);
			if (def == null || (path != null && ContentFinder<Texture2D>.Get(path, false) == null))
			{
				return;
			}
			if (path == null)
			{
				path = def.texturePath;
			}
			def.texturePath = path;
			def.color = color;
			def.graphic = GraphicDatabase.Get<Graphic_Terrain>(path, def.Shader, Vector2.one, def.DrawColor, 2000 + def.renderPrecedence);
			if (def.edgeType == TerrainDef.TerrainEdgeType.FadeRough)
			{
				def.graphic.MatSingle.SetTexture(ShaderPropertyIDs.AlphaAddTex, TexGame.AlphaAddTex);
			}
		}
	}
}
