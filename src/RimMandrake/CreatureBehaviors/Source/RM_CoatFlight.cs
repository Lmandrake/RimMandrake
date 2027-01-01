using System;
using System.Collections.Generic;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.CreatureBehaviors
{
    /// <summary>
    /// A flier keeps its own coat in the air. The game gives every coat of a kind (alternateGraphics) the kind's one flip-book,
    /// so an animal in a second coat changed to the first coat as it took off. Here a coat with flight frames of its own plays
    /// those: the pictures &lt;coat texPath&gt;_Flying_&lt;n&gt;_&lt;east|north|south&gt;, n = 1 to the kind's flyingAnimationFrameCount.
    /// No def names them: the files are enough. Size, timing and tint are the kind's own. A coat that lacks even one of the
    /// pictures keeps the game's behaviour. Which coats lack them: src/RimMandrake/Utils/art/flier_coats.py.
    /// </summary>
    [StaticConstructorOnStartup]
    public static class RM_CoatFlight
    {
        public const string Suffix = "_Flying_";
        private static readonly string[] Facings = { "_east", "_north", "_south" };
        private static readonly AccessTools.FieldRef<AlternateGraphic, string> TexPath =
            AccessTools.FieldRefAccess<AlternateGraphic, string>("texPath");

        /// <summary>The kind's animation to the same animation in each coat, by the coat's place in alternateGraphics (null: none).</summary>
        private static readonly Dictionary<AnimationDef, AnimationDef[]> byGameAnimation = new Dictionary<AnimationDef, AnimationDef[]>();

        static RM_CoatFlight()
        {
            try
            {
                foreach (PawnKindDef kind in DefDatabase<PawnKindDef>.AllDefsListForReading) Dress(kind);
                if (byGameAnimation.Count == 0) return;
                new Harmony("mandrake.rm.creaturebehaviors.coatflight").Patch(
                    AccessTools.Method(typeof(Pawn_FlightTracker), nameof(Pawn_FlightTracker.GetBestFlyAnimation)),
                    postfix: new HarmonyMethod(typeof(RM_CoatFlight), nameof(Postfix)));
            }
            catch (Exception e)
            {
                Log.Warning("[RM CreatureBehaviors] the fliers' second coats could not be given their own flight pictures: " + e.Message);
            }
        }

        public static void Postfix(Pawn pawn, ref AnimationDef __result)
        {
            if (__result == null || !RM_CreatureBehaviorsSettings.coatFlightEnabled
                || !byGameAnimation.TryGetValue(__result, out AnimationDef[] coats)) return;
            if (pawn.TryGetAlternate(out _, out int coat) && coat < coats.Length && coats[coat] != null) __result = coats[coat];
        }

        private static void Dress(PawnKindDef kind)
        {
            if (kind.flyingAnimationFramePathPrefix.NullOrEmpty() || kind.alternateGraphics.NullOrEmpty() || kind.lifeStages == null) return;
            for (int coat = 0; coat < kind.alternateGraphics.Count; coat++)
            {
                string tex = TexPath(kind.alternateGraphics[coat]);
                if (tex.NullOrEmpty() || !HasFrames(tex + Suffix, kind.flyingAnimationFrameCount)) continue;
                foreach (PawnKindLifeStage stage in kind.lifeStages)
                {
                    // A female in a second coat wears that coat, so her animations lead to the same frames.
                    Add(kind, coat, tex, stage.flyingAnimationEast, 0);
                    Add(kind, coat, tex, stage.flyingAnimationNorth, 1);
                    Add(kind, coat, tex, stage.flyingAnimationSouth, 2);
                    Add(kind, coat, tex, stage.flyingAnimationEastFemale, 0);
                    Add(kind, coat, tex, stage.flyingAnimationNorthFemale, 1);
                    Add(kind, coat, tex, stage.flyingAnimationSouthFemale, 2);
                }
            }
        }

        private static bool HasFrames(string prefix, int count)
        {
            for (int n = 1; n <= count; n++)
                foreach (string facing in Facings)
                    if (ContentFinder<Texture2D>.Get(prefix + n + facing, false) == null) return false;
            return count > 0;
        }

        private static void Add(PawnKindDef kind, int coat, string tex, AnimationDef game, int facing)
        {
            if (game == null) return;
            if (!byGameAnimation.TryGetValue(game, out AnimationDef[] coats))
                byGameAnimation[game] = coats = new AnimationDef[kind.alternateGraphics.Count];
            if (coats[coat] == null) coats[coat] = InCoat(game, tex + Suffix, Facings[facing], "_Coat" + coat);
        }

        /// <summary>The game's animation with other pictures. It joins the database, because a save names the animation that plays.</summary>
        private static AnimationDef InCoat(AnimationDef game, string prefix, string facing, string nameEnd)
        {
            AnimationDef mine = new AnimationDef
            {
                defName = game.defName + nameEnd,
                durationTicks = game.durationTicks,
                startOnRandomTick = game.startOnRandomTick,
                playWhenDowned = game.playWhenDowned,
                posRotScale = game.posRotScale,
                loopMode = game.loopMode,
                keyframeParts = new Dictionary<PawnRenderNodeTagDef, KeyframeAnimationPart>(),
                modContentPack = game.modContentPack,
            };
            foreach (KeyValuePair<PawnRenderNodeTagDef, KeyframeAnimationPart> part in game.keyframeParts)
            {
                KeyframeAnimationPart copy = Gen.MemberwiseClone(part.Value);
                copy.keyframes = new List<Verse.Keyframe>(part.Value.keyframes.Count);
                for (int i = 0; i < part.Value.keyframes.Count; i++)
                {
                    Verse.Keyframe frame = Gen.MemberwiseClone(part.Value.keyframes[i]);
                    if (frame.graphicState != null)
                    {
                        GraphicData data = new GraphicData();
                        data.CopyFrom(frame.graphicState.defaultGraphicData);
                        data.texPath = prefix + (i + 1) + facing;
                        frame.graphicState = new GraphicStateDef
                        {
                            defName = mine.defName + "_" + i,       // the game's own form: <animation>_<frame>
                            applySkinColorTint = frame.graphicState.applySkinColorTint,
                            defaultGraphicData = data,
                            modContentPack = game.modContentPack,
                        };
                        DefDatabase<GraphicStateDef>.Add(frame.graphicState);
                    }
                    copy.keyframes.Add(frame);
                }
                mine.keyframeParts[part.Key] = copy;
            }
            DefDatabase<AnimationDef>.Add(mine);
            return mine;
        }
    }
}
