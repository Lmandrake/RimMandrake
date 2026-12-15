using System;
using System.Reflection;
using HarmonyLib;
using UnityEngine;
using Verse;

namespace RimMandrake.CreatureBehaviors
{
    // ════════════════════════════════════════════════════════════════════
    // LONGSHADE_BEDAZZLE_MECHANICS_1 part 1 — pinned shadow OPACITY.
    //
    // SkyManager.SkyManagerUpdate (RimSage, 1.6) writes the sun-shadow vector
    // as Vector4(vec.x, 0, vec.y, GenCelestial.CurShadowStrength(map)). The
    // vector itself is pinned by RM_WeatherEvent_PinnedSun's
    // OverrideShadowVector, but the w component still follows the REAL
    // turning sun — CurShadowStrength is 0 whenever real sun glow crosses
    // 0.6, so a pinned-sun map's shadows would fade out twice a day.
    //
    // Postfix on SkyManagerUpdate (a large method — no inlining risk, unlike
    // a patch on the tiny GenCelestial.CurShadowStrength), current map only,
    // same condition vanilla uses: re-write the global with the pinned
    // vector and the extension's own shadowStrength. Inert on every map whose
    // biome carries no RM_PinnedSunExtension, and whenever the pin is off.
    //
    // RIMMANDRAKE_DIRECTSUN_THIS_VERSION_DRAW_THE_REAL_SHADE_FOR (his card of
    // 2026-12-15): on a map that pins the shadow only (the shade grid casts
    // along a fixed sun, "Draw the real shade" on) the same postfix writes the
    // grid's vector at full opacity, because the fixed sun does not set at the
    // clock's dusk. And SectionLayer_SunShadows (the base game's building
    // shadows, the stubs that turned with the clock) is not drawn there: the
    // shade grid's drawn layer shows the lee of those same buildings where the
    // grid casts it (RM_ShadeOverlayDrawers), so one kind of shadow is drawn.
    // ════════════════════════════════════════════════════════════════════
    [StaticConstructorOnStartup]
    public static class RM_PinnedSunPatches
    {
        static RM_PinnedSunPatches()
        {
            try
            {
                Harmony harmony = new Harmony("mandrake.rm.creaturebehaviors.pinnedsun");
                MethodInfo target = AccessTools.Method(typeof(SkyManager), nameof(SkyManager.SkyManagerUpdate));
                if (target == null)
                {
                    Log.Warning("[RM CreatureBehaviors] pinned sun: SkyManager.SkyManagerUpdate not found; "
                        + "pinned shadows will fade with the real sun (sky and vector still pinned).");
                    return;
                }
                harmony.Patch(target, postfix: new HarmonyMethod(typeof(RM_PinnedSunPatches), nameof(Postfix_SkyManagerUpdate)));
            }
            catch (Exception e)
            {
                Log.Error("[RM CreatureBehaviors] pinned sun: patch failed; shadows follow the real sun's opacity: " + e);
            }
            try
            {
                Harmony harmony = new Harmony("mandrake.rm.creaturebehaviors.drawnshade");
                Type layer = AccessTools.TypeByName("Verse.SectionLayer_SunShadows");
                MethodInfo visible = layer == null ? null : AccessTools.PropertyGetter(layer, "Visible");
                if (visible == null)
                {
                    Log.Warning("[RM CreatureBehaviors] drawn shade: SectionLayer_SunShadows.Visible not found; the base "
                        + "game's building shadows stay drawn beside the real shade.");
                    return;
                }
                harmony.Patch(visible, postfix: new HarmonyMethod(typeof(RM_PinnedSunPatches), nameof(Postfix_SunShadowsVisible)));
            }
            catch (Exception e)
            {
                Log.Error("[RM CreatureBehaviors] drawn shade: patch failed; the base game's building shadows stay drawn: " + e);
            }
        }

        public static void Postfix_SkyManagerUpdate(Map ___map)
        {
            try
            {
                if (___map == null || ___map != Find.CurrentMap || ___map.gameConditionManager.IsAlwaysDarkOutside)
                {
                    return;
                }
                RM_MapComponent_PinnedSun pin = RM_MapComponent_PinnedSun.For(___map);
                if (pin == null || !pin.PinsShadow)
                {
                    return;
                }
                Vector2 v = pin.RenderedShadowVector;
                float strength = pin.IsActive ? Mathf.Clamp01(pin.Extension.shadowStrength) : 1f;
                Shader.SetGlobalVector(ShaderPropertyIDs.MapSunLightDirection, new Vector4(v.x, 0f, v.y, strength));
            }
            catch (Exception e)
            {
                Log.ErrorOnce("[RM CreatureBehaviors] pinned sun postfix: " + e, 0x5E1A7);
            }
        }

        // One answer per map per frame: Visible is asked by every section of the map every frame.
        private static int hideFrame = -1;
        private static Map hideMap;
        private static bool hideAnswer;

        /// <summary>The base game's building shadows are not drawn on a map that draws the real shade.</summary>
        public static void Postfix_SunShadowsVisible(ref bool __result, Map ___map)
        {
            if (!__result || ___map == null)
            {
                return;
            }
            try
            {
                if (hideFrame != Time.frameCount || hideMap != ___map)
                {
                    hideFrame = Time.frameCount;
                    hideMap = ___map;
                    RM_MapComponent_ShadeGrid grid = RM_MapComponent_ShadeGrid.For(___map);
                    hideAnswer = grid != null && grid.DrawsRealShade;
                }
                if (hideAnswer)
                {
                    __result = false;
                }
            }
            catch (Exception e)
            {
                Log.ErrorOnce("[RM CreatureBehaviors] drawn shade: building shadow hide: " + e, 0x5E1A8);
            }
        }
    }
}
