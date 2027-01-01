using System;
using System.Collections.Generic;
using HarmonyLib;
using UnityEngine;
using Verse;

namespace RimMandrake.CreatureBehaviors
{
    /// <summary>
    /// The shadow of a mod's animal drawn on 2.4 squares or more, and of the game's own from 4.9 (RM_LargeShadowMath.Takes). The game gives each animal one box of at most a square at the middle
    /// of its picture, and a flier one dot of 0.75 square: under a beast of ten squares that is a small grey box above its back,
    /// and a dot beside it in the air. Here the shadow comes from the picture itself: it lies at the feet, as wide as they stand,
    /// and under the whole body in flight, so a size that a def changes needs no new shadow numbers.
    /// A creature that hangs aloft has the floating shadow (RM_Floating.cs); a floater that stands on the ground, by the switch or
    /// stranded, has this one. A race with specialShadowData keeps it.
    /// </summary>
    [StaticConstructorOnStartup]
    public static class RM_LargeShadowPatch
    {
        /// <summary>By the picture's mask, so each picture is measured once.</summary>
        private static readonly Dictionary<RM_SilMask, RM_LargeShape> shapes = new Dictionary<RM_SilMask, RM_LargeShape>();
        private const float FlightLift = 0.6f;   // Pawn_DrawTracker.FlyingOffset

        static RM_LargeShadowPatch()
        {
            try
            {
                new Harmony("mandrake.rm.creaturebehaviors.largeshadow").Patch(
                    AccessTools.Method(typeof(PawnRenderer), "DrawShadowInternal"),
                    new HarmonyMethod(typeof(RM_LargeShadowPatch), nameof(Prefix)));
            }
            catch (Exception e)
            {
                Log.Warning("[RM CreatureBehaviors] the shadow of large beasts could not be placed: " + e.Message);
            }
        }

        /// <summary>Last: a prefix that refuses the shadow (a dug cell, a deck) is asked first, and Harmony then skips this one.</summary>
        [HarmonyPriority(Priority.Last)]
        public static bool Prefix(Pawn ___pawn, Vector3 drawLoc)
        {
            Pawn pawn = ___pawn;
            if (!RM_CreatureBehaviorsSettings.largeShadowEnabled || !pawn.Spawned || pawn.RaceProps.Humanlike) return true;
            Graphic body = pawn.Drawer.renderer.BodyGraphic;
            if (body == null || !RM_LargeShadowMath.Takes(body.drawSize.x, pawn.def.modContentPack?.IsOfficialMod ?? false) || RM_Floating.OwnsShadow(pawn)
                || pawn.def.race.specialShadowData != null) return true;
            bool flying = pawn.Flying;
            // The game's own cases with no shadow.
            if (!flying && (pawn.Swimming || pawn.DrawNonHumanlikeSwimmingGraphic || pawn.Position.Roofed(pawn.Map))) return true;
            if (pawn.Map.Biome.disableShadows || !DebugViewSettings.drawShadows) return true;

            Rot4 rot = pawn.Rotation;
            bool flip = rot == Rot4.West && body.WestFlipped || rot == Rot4.East && body.EastFlipped;
            float flight = flying ? pawn.flight.PositionOffsetFactor : 0f;
            RM_SilMask mask = RM_SilhouetteMasks.Of(body.MatAt(rot, pawn)?.mainTexture);
            if (!shapes.TryGetValue(mask, out RM_LargeShape shape))
                shapes[mask] = shape = RM_LargeShadowMath.Read(mask.levels[0], RM_SilMask.N);
            RM_LargeShadow s = RM_LargeShadowMath.Of(shape, body.drawSize.x, flip, FlightLift * flight, flight);
            RM_Floating.DrawDisc(new Vector3(drawLoc.x + s.x, 0f, drawLoc.z + s.z), s.wide, s.deep, s.alpha);
            return false;
        }
    }
}
