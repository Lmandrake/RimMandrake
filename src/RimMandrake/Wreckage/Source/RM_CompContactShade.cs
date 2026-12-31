using System.Collections.Generic;
using RimMandrake.CreatureBehaviors;
using UnityEngine;
using Verse;

namespace RimMandrake.Wreckage
{
    /// <summary>The shade under a wreck: its own picture, dark and soft, laid on the ground a little lower than the wreck. The
    /// game's own shadow of a thing (graphicData.shadowData) is a hard black box; on bright sand the box showed through the
    /// ribs of a wreck and past its corners. Printed once into the map's mesh, as the wreck itself is.</summary>
    public class RM_CompContactShade : ThingComp
    {
        private const int Pad = 10;               // texels round the picture (RM_SilMask.N a side), so the soft edge ends inside the quad
        private const float Softness = 2.9f;      // texels
        private const float Strength = 0.6f;      // darkness under the solid part
        private const float Drop = 0.035f;        // share of the picture's height that the shade lies lower

        private static readonly Dictionary<RM_SilMask, Material> mats = new Dictionary<RM_SilMask, Material>();

        public override void PostPrintOnto(SectionLayer layer)
        {
            base.PostPrintOnto(layer);
            if (!RM_WreckageSettings.wreckShade || !RM_SilhouetteMasks.CanRead || !RM_SilhouetteMasks.TryBuilding(parent, out RM_SilCast c))
            {
                return;
            }
            float ground = Mathf.Min(AltitudeLayer.Shadows.AltitudeFor(), parent.def.Altitude - Altitudes.AltInc);
            var center = new Vector3(c.quadX + c.sizeX / 2f, ground, c.quadZ + c.sizeZ * (0.5f - Drop));
            float grow = 1f + 2f * Pad / RM_SilMask.N;
            Printer_Plane.PrintPlane(layer, center, new Vector2(c.sizeX, c.sizeZ) * grow, MatFor(c.mask),
                parent.Graphic.ShouldDrawRotated ? parent.Rotation.AsAngle : 0f, c.flip, topVerticesAltitudeBias: 0f);
        }

        private static Material MatFor(RM_SilMask mask)
        {
            if (mats.TryGetValue(mask, out Material m)) return m;
            const int side = RM_SilMask.N + 2 * Pad;
            byte[] dark = RM_WreckageKernel.ContactShade(mask.levels[0], RM_SilMask.N, Pad, Softness, Strength);
            var px = new Color32[side * side];
            for (int i = 0; i < px.Length; i++) px[i] = new Color32(0, 0, 0, dark[i]);
            var tex = new Texture2D(side, side, TextureFormat.RGBA32, false) { name = "RM_WreckShade", wrapMode = TextureWrapMode.Clamp, filterMode = FilterMode.Bilinear };
            tex.SetPixels32(px);
            tex.Apply(false, true);
            return mats[mask] = MaterialPool.MatFrom(new MaterialRequest(tex, ShaderDatabase.Transparent));
        }
    }
}
