using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.CreatureBehaviors
{
    /// <summary>
    /// SOLAR_HEAT_EXPOSURE_1 §6 — the sun-load bar (design §6.1 "Show the
    /// budget"). Because sun heat feeds vanilla heat, the load IS the pawn's
    /// Heatstroke severity: the bar fills with it, and the line under it says
    /// what the sun is adding where the pawn stands right now (or that it is
    /// in shade). Shown for a single selected pawn on a sun-heat map.
    /// </summary>
    [StaticConstructorOnStartup]
    public class RM_Gizmo_SunLoad : Gizmo
    {
        private static readonly Texture2D FillTex = SolidColorMaterials.NewSolidColorTexture(new Color(0.85f, 0.45f, 0.15f));
        private static readonly Texture2D EmptyTex = SolidColorMaterials.NewSolidColorTexture(new Color(0.15f, 0.12f, 0.10f));

        private readonly Pawn pawn;
        private readonly RM_MapComponent_ShadeGrid grid;

        public RM_Gizmo_SunLoad(Pawn pawn, RM_MapComponent_ShadeGrid grid)
        {
            this.pawn = pawn;
            this.grid = grid;
            Order = -90f;
        }

        public override float GetWidth(float maxWidth)
        {
            return Mathf.Min(140f, maxWidth);
        }

        public override GizmoResult GizmoOnGUI(Vector2 topLeft, float maxWidth, GizmoRenderParms parms)
        {
            Rect rect = new Rect(topLeft.x, topLeft.y, GetWidth(maxWidth), 75f);
            Widgets.DrawWindowBackground(rect);
            Rect inner = rect.ContractedBy(6f);

            Hediff heat = pawn.health?.hediffSet?.GetFirstHediffOfDef(HediffDefOf.Heatstroke);
            float load = heat?.Severity ?? 0f;
            float offset = grid != null ? RM_SunHeatPatches.SunOffsetFor(pawn, grid) : 0f;

            Text.Font = GameFont.Tiny;
            Text.Anchor = TextAnchor.UpperLeft;
            Widgets.Label(new Rect(inner.x, inner.y, inner.width, 18f), "Sun load");

            Rect bar = new Rect(inner.x, inner.y + 20f, inner.width, 18f);
            Widgets.FillableBar(bar, Mathf.Clamp01(load), FillTex, EmptyTex, true);
            Text.Anchor = TextAnchor.MiddleCenter;
            Widgets.Label(bar, load.ToStringPercent());

            Text.Anchor = TextAnchor.UpperLeft;
            // TREE_SHADE_BUILD_CROWNS_ON_STILTS §5: the line names what shades the pawn (roof, a species' canopy, lee,
            // parasol). A worn parasol is the pawn's own cover, read before the cell's.
            string cause = null;
            if (grid != null)
            {
                RM_ShadeGear.WornCover(pawn, out Apparel worn);
                cause = worn != null ? "parasol" : grid.ShadeCauseAt(pawn.Position);
            }
            string now = offset > 0.5f
                ? "In sun: +" + offset.ToString("0") + "°C" + (cause != null ? " (part " + cause + ")" : "")
                : "In shade" + (cause != null ? ": " + cause : "");
            // Stillsand review 005 SR5-6: a worn robe is the best defence on a sun map and nothing named it
            float ward = Mathf.Min(RM_SunWard.WornWard(pawn), RM_DirectSun.MaxSunWard);
            string wardNames = ward > 0f ? RM_SunWard.WornWardNames(pawn) : null;
            if (wardNames != null && offset > 0.5f)
            {
                now = "In sun: +" + offset.ToString("0") + "°C (" + wardNames + ")";
            }
            Widgets.Label(new Rect(inner.x, inner.y + 42f, inner.width, 18f), now);
            Text.Font = GameFont.Small;

            if (Mouse.IsOver(rect))
            {
                Widgets.DrawHighlight(rect);
                float elev = grid?.SunElevationDegrees ?? float.NaN;
                string sun = float.IsNaN(elev) || elev <= 0f ? ""
                    : elev >= 60f
                        ? "Here the sun stands high: it is strong, and shadows are short. A roof or a parasol protects."
                        : elev >= 30f
                            ? "Here roofs, parasols and the shadows of walls and rock protect."
                            : "Here the sun is low: it is weaker, and walls, rock and trees throw long shadows. A roof or a parasol also protects.";
                TooltipHandler.TipRegion(rect, "Sun load is this creature's heatstroke. Standing in Direct Sun adds "
                    + "to the temperature it feels, and the smaller it is, the faster it heats. " + sun
                    + (wardNames != null ? "\n\nWorn: " + wardNames + " ward off " + ward.ToStringPercent() + " of the sun's heat." : ""));
            }
            return new GizmoResult(GizmoState.Clear);
        }
    }
}
