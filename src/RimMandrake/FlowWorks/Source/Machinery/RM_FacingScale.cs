using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.FlowWorks.Machinery
{
	/// <summary>Per-facing uniform draw scale (and optional west-edge UV crop for stray border pixels) applied on top of
	/// owner-kept Graphic_Multi textures without modifying texture bytes (ART_VERSION_WRANGLING_1).</summary>
	public class RM_FacingScaleExtension : DefModExtension
	{
		public float scaleNorth = 1f;
		public float scaleEast = 1f;
		public float scaleSouth = 1f;
		public float scaleWest = 1f;
		public float westCropMinU = 0f;

		public float ScaleFor(Rot4 rot)
		{
			if (rot == Rot4.North) return scaleNorth;
			if (rot == Rot4.East) return scaleEast;
			if (rot == Rot4.South) return scaleSouth;
			if (rot == Rot4.West) return scaleWest;
			return 1f;
		}
	}

	[HarmonyPatch(typeof(Graphic), nameof(Graphic.Print))]
	internal static class Patch_Graphic_Print_FacingScale
	{
		private static bool Prefix(Graphic __instance, SectionLayer layer, Thing thing, float extraRotation)
		{
			if (!(thing is Building) || __instance == null)
			{
				return true;
			}
			RM_FacingScaleExtension ext = thing.def?.GetModExtension<RM_FacingScaleExtension>();
			if (ext == null)
			{
				return true;
			}
			Rot4 rot = thing.Rotation;
			float scale = ext.ScaleFor(rot);
			float cropMinU = rot == Rot4.West ? ext.westCropMinU : 0f;
			if (Mathf.Abs(scale - 1f) < 1e-4f && cropMinU <= 0f)
			{
				return true;
			}
			Material mat = __instance.MatAt(rot, thing);
			if (mat == null)
			{
				return true;
			}
			Vector2 size = __instance.drawSize * scale;
			Vector3 center = GenThing.TrueCenter(thing.Position, rot, thing.def.size, thing.def.Altitude) + __instance.DrawOffset(rot);
			bool flipUv = !__instance.ShouldDrawRotated && ((rot == Rot4.West && __instance.WestFlipped) || (rot == Rot4.East && __instance.EastFlipped));
			float rotAngle = (__instance.ShouldDrawRotated ? rot.AsAngle + __instance.DrawRotatedExtraAngleOffset : 0f) + extraRotation;
			Vector2[] uvs = null;
			if (cropMinU > 0f && cropMinU < 0.9f && !flipUv && Mathf.Abs(rotAngle) < 0.01f)
			{
				center.x += size.x * cropMinU * 0.5f;
				size.x *= 1f - cropMinU;
				uvs = new[]
				{
					new Vector2(cropMinU, 0f),
					new Vector2(cropMinU, 1f),
					new Vector2(1f, 1f),
					new Vector2(1f, 0f),
				};
			}
			Printer_Plane.PrintPlane(layer, center, size, mat, rotAngle, flipUv, uvs, null, 0.01f);
			__instance.ShadowGraphic?.Print(layer, thing, extraRotation);
			return false;
		}
	}
}
