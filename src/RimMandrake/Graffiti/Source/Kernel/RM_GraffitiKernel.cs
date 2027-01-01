// Verse-free kernel of Graffiti: the social tables (who paints what, who reacts how, what they do), the weighted mark pick and its three eligibility gates, the relation-keyed reaction priority, the
// clan-only veto, scrub protection, the raid-exit gate, the wall-cell candidate gathering, the paint cadence clamp, the breach-lure
// choice and the wall-plane draw (which face, its polygons, the hand). GraffitiPool, ThoughtWorker_ViewedGraffitiMark, AutoCleanProtection, RaidExitTagger, GraffitiJobUtility, JobDriver_PaintGraffiti,
// Filth_Mark and BreachBiasHook call these with the same expressions; SelfTest/GraffitiFuzz.cs compiles this file (and the two plain enum
// files GraffitiForm.cs / GraffitiCategory.cs) alone. Keep it free of Verse/RimWorld/UnityEngine/HarmonyLib (a `using Verse;` here breaks
// the self-test build, which is the guard rail).
using System;
using System.Collections.Generic;

namespace RimMandrake.Graffiti
{
    /// <summary>Which of a mark's reaction ThoughtDefs a viewer gets, in priority order (first match wins).</summary>
    public enum RM_ReactionSlot { Subject, OwnFaction, SameIdeo, HostileMaker, OtherIdeo, Flat }

    /// <summary>What a mark says about somebody or something. None is a plain tag: it says only who was here.</summary>
    public enum RM_Meaning { None, Mockery, Tribute, Memorial, Jest, Beauty, Devotion, Insult }

    /// <summary>What reading a mark does to one pawn.</summary>
    public enum RM_Reaction { None, Humiliated, ShrugsOff, FriendDefends, Gleeful, LostFace, Disapproves, Honored, Jealous, Scoffs, Warmed, Mourning, Amused, Moved, Uplifted, Offended, RivalTag, FriendTag, Uneasy, Defiant, WorkDestroyed }

    /// <summary>What one look at a mark in sight gives a colonist: nothing, its reading, or the sting of a hurt already read.</summary>
    public enum RM_Look { Nothing, Read, Sting }

    /// <summary>What a pawn does about a mark: wipe it, cross it out, paint back at the painter, or go and have it out.</summary>
    public enum RM_Answer { None, Scrub, Deface, Reply, Confront }

    /// <summary>Raider pressure's Mod Setting: a pressured faction's raids come larger, or its return comes sooner.</summary>
    public enum RM_PressureMode { Larger, Sooner }

    /// <summary>The temperament table's answer column: what a person would rather do about a mark than what the answer table says.</summary>
    public enum RM_Lean { None, Scrub, Reply, Nothing }

    /// <summary>One person's temperament toward marks, or one row of the table (Defs/TemperamentDefs_Graffiti.xml). Multipliers default 1.</summary>
    public struct RM_Temper
    {
        public bool numb;
        public float bad, good, fine, ugly, temper, paint, offended;
        public int neat;
        public RM_Lean lean;

        public static RM_Temper Plain => new RM_Temper { bad = 1f, good = 1f, fine = 1f, ugly = 1f, temper = 1f, paint = 1f, offended = 1f };
    }

    /// <summary>A viewer's standing to a mark, read off the pawns by GraffitiSocial.</summary>
    public struct RM_Viewer
    {
        public bool isMaker, isSubject, ownFaction, hostileMaker, loverOfSubject, loverOfMaker;
        public int opinionOfMaker, opinionOfSubject;
        public bool kind, hot, psychopath;
        public bool hasIdeo, makerHasIdeo, sameIdeoAsMaker;
    }

    /// <summary>A plain colour, here where UnityEngine isn't.</summary>
    public struct RM_Rgb
    {
        public float r, g, b;
        public RM_Rgb(float r, float g, float b) { this.r = r; this.g = g; this.b = b; }
    }

    /// <summary>A point of a mark on a wall: screen position in cells, and where on the mark's art it is.</summary>
    public struct RM_PlaneVert
    {
        public float x, z, u, v;
        public RM_PlaneVert(float x, float z, float u = 0f, float v = 0f) { this.x = x; this.z = z; this.u = u; this.v = v; }
        public static RM_PlaneVert Lerp(RM_PlaneVert a, RM_PlaneVert b, float f)
        {
            return new RM_PlaneVert(a.x + (b.x - a.x) * f, a.z + (b.z - a.z) * f, a.u + (b.u - a.u) * f, a.v + (b.v - a.v) * f);
        }
    }

    /// <summary>The part of a mark on one surface of one wall cell, k cells along from its anchor: a convex counter-clockwise polygon, on the face or bent over onto the wall's top.</summary>
    public struct RM_MarkPiece
    {
        public int k;
        public List<RM_PlaneVert> poly;
        public bool onTop;
        public RM_MarkPiece(int k, List<RM_PlaneVert> poly, bool onTop = false) { this.k = k; this.poly = poly; this.onTop = onTop; }
    }

    /// <summary>One scanned wall-adjacent cell for the mark finder: usable (in the map, standable, walled, reservable) and whether it already carries a mark.</summary>
    public struct RM_MarkCell
    {
        public bool usable, marked;
        public RM_MarkCell(bool usable, bool marked) { this.usable = usable; this.marked = marked; }
    }

    public static class RM_GraffitiKernel
    {
        public const int MinPaintInterval = 60;
        public const int MaxPaintInterval = 1000;
        public const int MaxCandidates = 12;

        /// <summary>The spree / joy pool takes the hand-written forms only (not Stencil, Paste, Sigil, Piece).</summary>
        public static bool SpreeForm(GraffitiForm form)
        {
            return form == GraffitiForm.Scrawl || form == GraffitiForm.Tag || form == GraffitiForm.ThrowUp || form == GraffitiForm.Glyph;
        }

        /// <summary>Paint cadence in ticks. The slider stops at 60..1000, but the file can be edited: 0 would divide by zero in IsHashIntervalTick.</summary>
        public static int PaintInterval(int setting) { return setting < MinPaintInterval ? MinPaintInterval : (setting > MaxPaintInterval ? MaxPaintInterval : setting); }

        /// <summary>The joy pool is what a calm hand chooses to make: everything the spree pool has, and the slower, planned forms.</summary>
        public static bool JoyForm(GraffitiForm form)
        {
            return SpreeForm(form) || form == GraffitiForm.Stencil || form == GraffitiForm.Paste || form == GraffitiForm.Sigil || form == GraffitiForm.Piece;
        }

        /// <summary>Ticks of work for one mark at the slider's default pace (250): a scrawl is seconds, a piece an afternoon.</summary>
        public static int PaintTicksBase(GraffitiForm form)
        {
            switch (form)
            {
                case GraffitiForm.Scrawl: return 300;
                case GraffitiForm.Stencil: return 300;
                case GraffitiForm.Paste: return 300;
                case GraffitiForm.Glyph: return 400;
                case GraffitiForm.Tag: return 500;
                case GraffitiForm.ThrowUp: return 1200;
                case GraffitiForm.Sigil: return 1200;
                case GraffitiForm.Piece: return 2800;
                default: return 500;
            }
        }

        /// <summary>Work ticks for one mark: the form's base scaled by the pace setting (clamped).</summary>
        public static int PaintTicks(GraffitiForm form, int paceSetting)
        {
            int t = PaintTicksBase(form) * PaintInterval(paceSetting) / 250;
            return t < 30 ? 30 : t;
        }

        public const int MaxMarksPerJoySitting = 4;
        public const float JoySittingFull = 0.95f;

        /// <summary>A spree job always moves on down the wall; a joy sitting moves on until the pawn is satisfied or has made its few marks.</summary>
        public static bool SittingContinues(int marksMade, bool frenzied, float joyLevel)
        {
            if (frenzied) return true;
            return marksMade < MaxMarksPerJoySitting && joyLevel < JoySittingFull;
        }

        /// <summary>A mark with no requiresAnyMeme is ungated; otherwise the placer needs an ideo that holds at least one of them.</summary>
        public static bool MemeGate(bool hasRequirement, bool placerHasIdeo, bool ideoHoldsAny)
        {
            if (!hasRequirement) return true;
            return placerHasIdeo && ideoHoldsAny;
        }

        /// <summary>minArtistic 0 = ungated; a placer with no skill record counts as failing a real requirement.</summary>
        public static bool SkillGate(int minArtistic, bool hasSkillRecord, int level)
        {
            if (minArtistic <= 0) return true;
            return hasSkillRecord && level >= minArtistic;
        }

        /// <summary>
        /// "requires hostile to faction F": open when unnamed, when F's def is unknown or no such faction exists in the game (no Royalty, no
        /// Empire); closed for a placer with no faction or one that IS the target; else the placer's faction must be hostile to it.
        /// </summary>
        public static bool HostilityGate(bool named, bool targetDefExists, bool targetFactionExists, bool placerHasFaction, bool placerIsTarget, bool placerHostileToTarget)
        {
            if (!named) return true;
            if (!targetDefExists) return true;
            if (!targetFactionExists) return true;
            if (!placerHasFaction) return false;
            if (placerIsTarget) return false;
            return placerHostileToTarget;
        }

        /// <summary>A candidate joins the pool when all gates allow it and its weight is positive.</summary>
        public static bool InPool(bool memeOk, bool skillOk, bool hostileOk, float poolWeight)
        {
            return memeOk && skillOk && hostileOk && poolWeight > 0f;
        }

        /// <summary>
        /// Weighted pick by a roll in [0, total]: the first positive-weight entry whose running sum reaches the roll; the last positive entry when float rounding
        /// leaves the roll just above the final sum. -1 for an empty pool or no positive total.
        /// </summary>
        public static int PickIndex(IList<float> weights, float roll)
        {
            float total = Total(weights);
            if (total <= 0f) return -1;
            float cursor = 0f;
            int last = -1;
            for (int i = 0; i < weights.Count; i++)
            {
                if (weights[i] <= 0f) continue;          // a zero or negative weight can never be picked (roll 0 would otherwise land on a leading zero)
                cursor += weights[i];
                last = i;
                if (roll <= cursor) return i;
            }
            return last;
        }

        /// <summary>Sum of the positive weights (the range a roll is drawn from).</summary>
        public static float Total(IList<float> weights)
        {
            float t = 0f;
            for (int i = 0; i < weights.Count; i++) if (weights[i] > 0f) t += weights[i];
            return t;
        }

        /// <summary>
        /// Which reaction a viewer gets from a mark: subject beats own faction beats same ideo beats a hostile maker beats a different ideo,
        /// and the flat reaction is the fallback (also the only one for a mark with no provenance). Each slot needs its own ThoughtDef set.
        /// </summary>
        public static RM_ReactionSlot ReactionSlot(bool hasProvenance,
            bool hasSubjectThought, bool viewerIsSubject,
            bool hasOwnFactionThought, bool makerFactionIsViewerFaction,
            bool hasSameIdeoThought, bool makerIdeoIsViewerIdeo,
            bool hasHostileThought, bool makerFactionHostileToViewer,
            bool hasOtherIdeoThought, bool makerIdeoDiffersFromViewer)
        {
            if (hasProvenance)
            {
                if (hasSubjectThought && viewerIsSubject) return RM_ReactionSlot.Subject;
                if (hasOwnFactionThought && makerFactionIsViewerFaction) return RM_ReactionSlot.OwnFaction;
                if (hasSameIdeoThought && makerIdeoIsViewerIdeo) return RM_ReactionSlot.SameIdeo;
                if (hasHostileThought && makerFactionHostileToViewer) return RM_ReactionSlot.HostileMaker;
                if (hasOtherIdeoThought && makerIdeoDiffersFromViewer) return RM_ReactionSlot.OtherIdeo;
            }
            return RM_ReactionSlot.Flat;
        }

        /// <summary>A clan-only mark withholds its reaction from anyone outside the player's faction.</summary>
        public static bool ClanOnlyBlocks(bool clanOnly, bool viewerIsPlayerFaction) { return clanOnly && !viewerIsPlayerFaction; }

        /// <summary>Do both rooms have to match for a cell to count as "in the viewer's room"? Only when both resolve.</summary>
        public static bool SameRoomOrUnknown(bool viewerRoomKnown, bool cellRoomKnown, bool sameRoom) { return !(viewerRoomKnown && cellRoomKnown && !sameRoom); }

        /// <summary>The situational thought is active only with the setting on, a spawned viewer on a map, and a matching mark nearby.</summary>
        public static bool ThoughtActive(bool settingOn, bool onMap, bool spawned, bool markFound) { return settingOn && onMap && spawned && markFound; }

        /// <summary>
        /// Does the ambient clean scan skip this filth? Never for a forced (player) clean, never with the setting off, never for non-marks or marks
        /// with no extension; else when the extension flags it, its maker was the player's faction, or it is Devotional.
        /// </summary>
        public static bool ProtectsFromAutoClean(bool forced, bool settingOn, bool isMark, bool hasExt, bool flagged, bool ownFaction, bool devotional)
        {
            if (forced || !settingOn) return false;
            if (!isMark || !hasExt) return false;
            return flagged || ownFaction || devotional;
        }

        /// <summary>A departing pawn tags the wall only for a hostile non-player faction, with painting and exit-tagging both on.</summary>
        public static bool RaidExitTags(bool paintingOn, bool exitTaggingOn, bool factionKnown, bool factionIsPlayer, bool hostileToPlayer)
        {
            if (!paintingOn || !exitTaggingOn) return false;
            return factionKnown && !factionIsPlayer && hostileToPlayer;
        }

        // ── raider pressure (RIMMANDRAKE_BUILD_GRAFFITI_RAIDER_PRESSURE_BLIND_FOUND_ZERO_HITS; owner's card pick "Sooner or bigger raid") ──
        // While a hostile faction's mark stands on the colony's walls, its raids come larger (points × push) or its return comes sooner
        // (SoonerBaseDays / push). One mark is enough and more never stack: the push is the setting's, capped at PushMax.

        /// <summary>The push slider's range (Mod Settings) and its shipped value; PushMax is the cap no number of marks gets past.</summary>
        public const float PushMin = 1.1f, PushMax = 3f, PushDefault = 1.5f;

        /// <summary>Sooner mode: a pressured faction returns within this many days at push 1 (a quadrum), divided by the push.</summary>
        public const int SoonerBaseDays = 15;

        // ── the dream (HanSolo run 2): faction memory, raider lures, luminous marks, second looks ──

        /// <summary>How much colder a faction that remembers an insult stays while it stands, in goodwill; and how long the coldness takes to
        /// ease to nothing once the insult is gone.</summary>
        public const int MemoryColdDrop = 15;
        public const int MemoryEaseDays = 3;

        /// <summary>The coldness now: nothing with the switch off or nothing remembered; the full drop while an insult to them stands; after it
        /// goes (goneTicks since, negative while it stands) it eases in a straight line to nothing over easeTicks.</summary>
        public static int MemoryDropNow(bool on, bool remembered, int goneTicks, int easeTicks)
        {
            if (!on || !remembered) return 0;
            if (goneTicks < 0) return MemoryColdDrop;
            if (easeTicks <= 0 || goneTicks >= easeTicks) return 0;
            return (int)Math.Ceiling(MemoryColdDrop * (1.0 - goneTicks / (double)easeTicks));
        }

        /// <summary>Is the memory over: the insult gone for the whole easing time (or the feature off)?</summary>
        public static bool MemoryOver(bool on, int goneTicks, int easeTicks) { return !on || (goneTicks >= 0 && goneTicks >= easeTicks); }

        /// <summary>The ceiling on a faction's goodwill while it is `drop` colder than its base goodwill. Never a ceiling that by itself turns
        /// a faction hostile (the game's line is -75): a story, not a war. 100 (no ceiling) with no drop.</summary>
        public static int MemoryMaxGoodwill(int baseGoodwill, int drop)
        {
            if (drop <= 0) return 100;
            int max = baseGoodwill - drop;
            if (baseGoodwill > -70 && max < -70) max = -70;
            if (baseGoodwill <= -70) max = baseGoodwill;
            return max > 100 ? 100 : (max < -100 ? -100 : max);
        }

        /// <summary>Does a departing raid leave a lure? Only hostile raiders, with painting, exit tagging and lures all on, when that faction has
        /// no lure standing on this map yet, and on the roll.</summary>
        public const float LureChance = 0.5f;
        public static bool LeavesLure(bool paintingOn, bool exitTaggingOn, bool luresOn, bool hostileRaider, int lureStandingOfFaction, float roll)
        {
            return paintingOn && exitTaggingOn && luresOn && hostileRaider && lureStandingOfFaction <= 0 && roll < LureChance;
        }

        /// <summary>Does this lure draw this raid? The lures switch on, the mark still on its wall (a crossed-out lure still draws: the owner,
        /// 2026-11-07, "a raider wouldn't be fooled because someone crossed out instructions"), and the raid of the faction that painted it.</summary>
        public static bool LureDraws(bool luresOn, bool markOnWall, bool crossedOut, bool sameFaction)
        {
            return luresOn && markOnWall && sameFaction;
        }

        /// <summary>The edge cell a lured raid arrives by: of the candidates (squared distances to the lure's wall), the nearest; ties by the
        /// lower tie-break. -1 with none.</summary>
        public static int NearestIndex(IList<long> distSq, IList<int> ties)
        {
            int best = -1;
            for (int i = 0; i < distSq.Count; i++)
            {
                if (best < 0 || distSq[i] < distSq[best] || (distSq[i] == distSq[best] && ties[i] < ties[best])) best = i;
            }
            return best;
        }

        /// <summary>Luminous pigment a mark takes, and the Artistic level a hand needs to work with it.</summary>
        public const int LuminousPigmentPerMark = 3;
        public const int LuminousMinArtistic = 6;

        /// <summary>May this mark be luminous? The switch on, a colonist's own hand (never a raider's, never a visitor's), skilled enough, and
        /// the pigment in hand.</summary>
        public static bool LuminousAllowed(bool on, bool makerIsColonist, int artistic, int pigmentInHand)
        {
            return on && makerIsColonist && artistic >= LuminousMinArtistic && pigmentInHand >= LuminousPigmentPerMark;
        }

        /// <summary>A luminous mark's beauty from the same mark's in plain paint: always at least LuminousBeautyBonus more, and fine work doubles.
        /// "Luminous, shimmering, and much more beautiful" (the owner, 2026-11-07).</summary>
        public const float LuminousBeautyBonus = 8f;
        public static float LuminousBeauty(float plain) { return plain + LuminousBeautyBonus + (plain > 0f ? plain : 0f); }

        /// <summary>Which of a def's pictures a mark shows: its own, or with second looks off one of the pictures 0.1.0 shipped
        /// (originals = how many those were; 0 or less: every picture is an original).</summary>
        public static int LookShown(int variant, int pictures, int originals, bool secondLooksOn)
        {
            if (pictures <= 0) return 0;
            int v = variant < 0 ? 0 : variant % pictures;
            if (secondLooksOn || originals <= 0 || originals >= pictures) return v;
            return v % originals;
        }

        /// <summary>How many pictures a new mark may choose from.</summary>
        public static int LooksOffered(int pictures, int originals, bool secondLooksOn)
        {
            return secondLooksOn || originals <= 0 || originals >= pictures ? pictures : originals;
        }

        /// <summary>The shimmer of a luminous mark's glint: 0..1, a slow breath with a quick sparkle on top, each glint on its own phase.</summary>
        public static float Shimmer(double seconds, int seed)
        {
            uint h = (uint)seed * 2654435761u + 12345u;
            double phase = (h & 1023) / 1023.0 * 6.283185307;
            double period = 2.2 + ((h >> 10) & 255) / 255.0 * 1.8;
            double breath = 0.5 + 0.5 * Math.Sin(seconds * 6.283185307 / period + phase);
            double spark = Math.Pow(0.5 + 0.5 * Math.Sin(seconds * 6.283185307 / (period * 0.37) + phase * 1.7), 6);
            double v = 0.25 + 0.45 * breath + 0.3 * spark;
            return (float)(v < 0 ? 0 : (v > 1 ? 1 : v));
        }

        /// <summary>0.2.0: the room a neighbouring paint order leaves a mark `cellsApart` away, when the neighbour's mark will be
        /// `neighbourWidth` wide: twice the gap from this mark's middle to the neighbour's near edge. Two marks painted to this never
        /// overlap by WallMarksOverlap's own rule.</summary>
        public static float OrderRoom(int cellsApart, float neighbourWidth)
        {
            float room = 2f * (Math.Abs(cellsApart) - neighbourWidth / 2f);
            return room < 0f ? 0f : room;
        }

        /// <summary>0.2.2 (review C-F1): the work giver offers a paint order to a hand unless it is a named mark this hand may not paint.</summary>
        public static bool GiverOffers(bool namedOrder, bool painterMayPaint)
        {
            return !namedOrder || painterMayPaint;
        }

        /// <summary>0.2.2 (review C-F1): an order whose painter reached the wall and found no mark to paint there. A named order the hand
        /// may not paint waits for one who may (the giver never offers it to this one again). An "Any mark" order with no room left beside
        /// its neighbours is spent and the player told: kept, the giver offered it again at once and the job ended at once, ten times a tick.</summary>
        public static bool SpendOrderWithoutMark(bool namedOrder)
        {
            return !namedOrder;
        }

        /// <summary>0.3.6: a standing paint order is withdrawn when its cell no longer faces a wall front in view (the wall taken down,
        /// breached or cut to a stub), unless that wall is being rebuilt in place (a blueprint or frame stands): then it waits.</summary>
        public static bool WithdrawOrderNoFace(bool frontFaceInView, bool wallBeingRebuilt)
        {
            return !frontFaceInView && !wallBeingRebuilt;
        }

        /// <summary>0.3.7 (review 036 R2): a lure's blood has weathered away. The band's claim is gone only if no other lure of theirs
        /// stands on the map. No numbers (the owner's lure rule).</summary>
        public static string BloodGoneText(string band, int otherLuresStanding)
        {
            string head = "The blood " + (string.IsNullOrEmpty(band) ? "the raiders" : band) + " left on our wall has weathered away.";
            return otherLuresStanding > 0 ? head + " Their other marks still stand: their claim on this place holds." : head + " Their claim on this place is gone.";
        }

        /// <summary>0.3.7 (review 036 R3, R4): the one message for the orders a sweep withdrew: `gone` lost their wall, `stub` still have a
        /// wall cell but too short a face (under two cells) to take paint. Null with nothing withdrawn.</summary>
        public const string StubRefusal = "Too little wall here: paint needs at least two wall cells side by side.";
        public static string WithdrawnOrdersText(int gone, int stub)
        {
            if (gone < 0) gone = 0;
            if (stub < 0) stub = 0;
            int n = gone + stub;
            if (n == 0) return null;
            if (stub == 0)
                return n == 1 ? "The wall a paint order was placed on is gone: nothing there can be painted. The order was withdrawn."
                    : "The walls " + n + " paint orders were placed on are gone: nothing there can be painted. The orders were withdrawn.";
            if (gone == 0)
                return n == 1 ? "Too little wall is left where a paint order was placed: paint needs at least two wall cells side by side. The order was withdrawn."
                    : "Too little wall is left where " + n + " paint orders were placed: paint needs at least two wall cells side by side. The orders were withdrawn.";
            return n + " paint orders were withdrawn: their walls are gone, or cut too short to paint on.";
        }

        /// <summary>0.3.6: a gravship lifts. A mark on one of its walls flies with it only if the mark's own floor cell is on the ship;
        /// paint on the hull's outer face stands on ground left behind and goes with its wall.</summary>
        public static bool MarkFliesWithShip(bool wallOnShip, bool markCellOnShip) { return wallOnShip && markCellOnShip; }

        /// <summary>0.3.6: a gravship has landed, maybe turned. A mark stays only on a wall front still in view (the wall now north of it).</summary>
        public static bool LandedMarkStays(bool north, bool east, bool south, bool west, bool faceRunOk)
        {
            return FaceOfSide(WallSide(north, east, south, west)) == FaceFront && faceRunOk;
        }

        /// <summary>0.2.0: a confrontation starts only with a painter who can answer: not downed, not in a mental state, not drafted, awake.</summary>
        public static bool ConfrontCanStart(bool painterDowned, bool painterMental, bool painterDrafted, bool painterAsleep)
        {
            return !painterDowned && !painterMental && !painterDrafted && !painterAsleep;
        }

        /// <summary>0.2.0: a push read from a hand-edited config. NaN, an infinity or anything outside the slider's range would reach raid
        /// points and the return day; it comes back as the shipped value (not a number) or the nearest end of the range.</summary>
        public static float SanePush(float push)
        {
            if (float.IsNaN(push) || float.IsInfinity(push)) return PushDefault;
            return Clamp(push, PushMin, PushMax);
        }

        /// <summary>0.2.0: the painting pace from a config, held to the slider's range.</summary>
        public static int SanePaintInterval(int ticks) { return ticks < 60 ? 60 : (ticks > 1000 ? 1000 : ticks); }

        /// <summary>0.2.0: what weather does to a mark's beauty. Fine work loses worth as it fades (to 40% when nearly gone); ugly work stays
        /// as ugly as it was painted, because a faded smear is still a smear. Before, fading shrank every number toward 0, and since a scrawl
        /// weathers faster than a tally an aged scrawl inspected as prettier than an aged tally by the same hand.</summary>
        public static float WornBeauty(float made, float fade)
        {
            if (float.IsNaN(fade) || fade < 0f) fade = 0f;
            if (fade > 1f) fade = 1f;
            return made <= 0f ? made : made * (1f - 0.6f * fade);
        }

        /// <summary>The raid factor for a faction: exactly 1 with the switch off or no standing mark, else the push clamped to [1, PushMax].</summary>
        public static float PressureFactor(bool on, int standingMarks, float push)
        {
            if (!on || standingMarks <= 0) return 1f;
            if (float.IsNaN(push) || float.IsInfinity(push)) return PushDefault;
            return Clamp(push, 1f, PushMax);
        }

        /// <summary>A raid's points under pressure: scaled by the factor in Larger mode, untouched in Sooner mode.</summary>
        public static float PressurePoints(float points, bool on, RM_PressureMode mode, int standingMarks, float push)
        {
            return mode == RM_PressureMode.Larger ? points * PressureFactor(on, standingMarks, push) : points;
        }

        /// <summary>Sooner mode: ticks from the pressure's start to the faction's return raid; -1 when no return is owed.</summary>
        public static int PressureReturnTicks(int ticksPerDay, bool on, RM_PressureMode mode, int standingMarks, float push)
        {
            if (!on || standingMarks <= 0 || mode != RM_PressureMode.Sooner) return -1;
            return (int)Math.Round(SoonerBaseDays * ticksPerDay / (double)PressureFactor(on, standingMarks, push));
        }

        /// <summary>The record's transition: +1 the pressure starts (one letter), -1 it lifts (one message), 0 nothing changes.</summary>
        public static int PressureChange(bool wasPressured, int standingMarks, bool on)
        {
            bool now = on && standingMarks > 0;
            return now && !wasPressured ? 1 : !now && wasPressured ? -1 : 0;
        }

        /// <summary>A raid turns to leave when its lord moves from a toil that was not leaving onto one that is (GRAFFITI_V1_LIVE_PROOF_1):
        /// once per departure, never for a lord already leaving that switches between leaving toils.</summary>
        public static bool TurnsToLeave(bool wasLeaving, bool nowLeaving) { return nowLeaving && !wasLeaving; }

        /// <summary>A raid-exit tag goes only on an EXTERIOR face (GRAFFITI_V1_LIVE_PROOF_1 A2): the standing cell is unroofed and its
        /// room is known and psychologically outdoors, so a raider who turned to leave from inside the base never tags an interior wall.</summary>
        public static bool ExteriorFace(bool roofed, bool roomKnown, bool outdoors) { return !roofed && roomKnown && outdoors; }

        /// <summary>Going over: a different mark already on the cell is destroyed first; the same def is thickened, not replaced.</summary>
        public static bool IsRival(bool isMark, bool sameDef) { return isMark && !sameDef; }

        /// <summary>
        /// Candidate gathering for the wall-mark finder, in scan order: bare cells (no mark yet) up to MaxCandidates stop the scan; already-marked
        /// cells are kept only as a fallback, up to MaxCandidates. Returns the indexes of the pool to pick from: the bare ones when there are
        /// any, else the marked ones.
        /// </summary>
        public static List<int> Gather(IList<RM_MarkCell> cells)
        {
            var bare = new List<int>();
            var any = new List<int>();
            for (int i = 0; i < cells.Count; i++)
            {
                if (!cells[i].usable) continue;
                if (!cells[i].marked)
                {
                    bare.Add(i);
                    if (bare.Count >= MaxCandidates) break;
                }
                else if (any.Count < MaxCandidates)
                {
                    any.Add(i);
                }
            }
            return bare.Count > 0 ? bare : any;
        }

        /// <summary>An idle colonist reaches for the can on one think in this many: a few times a day for someone with truly nothing to do.</summary>
        public const float IdleTagChance = 0.02f;

        public static bool IdleHandTags(float roll) { return roll < IdleTagChance; }

        /// <summary>A hand's own pull toward the brush, by its Artistic passion (0 none, 1 minor, 2 burning; a modded passion past 2 counts as
        /// burning) and level. Live 2026-11-07, before this: the two weakest hands in an 8-pawn colony made 7 of its 8 marks, all ugly, and the
        /// level-15 artist none, because who painted was blind to art. Now the colony's walls are mostly written by the people who care.</summary>
        /// <summary>A mourner who hasn't yet painted their dead reaches for the brush this much more often.</summary>
        public const float GriefUrge = 1.75f;

        public static float HandUrge(int passion, int level)
        {
            float p = passion <= 0 ? 0.4f : (passion == 1 ? 1f : 1.6f);
            return p + 0.04f * Clamp(level, 0, 20);
        }

        /// <summary>Has a room its share of a calm painter's marks? One, and one more for every 15 cells of floor.</summary>
        public static bool RoomHoldsEnough(int marks, int floorCells) { return marks >= 1 + floorCells / 15; }

        /// <summary>Open ground (outdoors, or a room bigger than any building's) is capped by stretch of wall, not by room: two marks within
        /// StretchRadius cells, so an outer wall reads as written on with bare wall between, not painted solid.</summary>
        public static bool StretchHoldsEnough(int marksNear) { return marksNear >= 2; }

        public const float StretchRadius = 4.5f;
        public const int OpenGroundCells = 400;

        /// <summary>Feelings that come again with every mark of the kind (a rival's tags, a friend's pieces, a creed, a memorial): logged once a day
        /// per reader and painter. Events about someone (a mockery, a tribute, a faction insult) log every time.</summary>
        public static bool LogsOncePerDay(RM_Reaction r)
        {
            return r == RM_Reaction.RivalTag || r == RM_Reaction.Moved || r == RM_Reaction.Offended || r == RM_Reaction.Mourning;
        }

        /// <summary>Two marks on one line of wall, centres `distance` cells apart with half-widths a and b, cover each other.</summary>
        public static bool WallMarksOverlap(float distance, float halfWidthA, float halfWidthB)
        {
            return Math.Abs(distance) < halfWidthA + halfWidthB - 0.15f;
        }

        // ---------------------------------------------------------------- the wall plane
        // Owner, 2026-11-07: "Make the art look like it's on the WALLS in perspective correctly". A wall tile is a fake box, read off
        // the atlases (art_source/wallgeom.py is the offline twin of this, same numbers): a dark cap; a front face at the cell's south
        // edge when no wall stands south; a side face at the east or west edge when no wall stands there; mitred where they meet. No
        // north face exists: seen from this camera, the side of a wall away from us is simply not there to paint.
        // A mark stays on the floor cell where the painter stood and records the side its wall is on. Sides are Rot4 integers:
        // 0 north (+z), 1 east (+x), 2 south (-z), 3 west (-x).

        public const int NoWall = -1;
        public const int LinkN = 1, LinkE = 2, LinkS = 4, LinkW = 8;    // MaterialAtlasPool's bits
        public const int FaceNone = -1, FaceFront = 0, FaceEast = 1, FaceWest = 2, FaceHidden = 3;

        /// <summary>A wall's height in cells, on the wall's own plane: the visible band of a face is this tall foreshortened. It
        /// sets how squashed a mark is: at a 0.4-cell band a square mark comes out half as tall as it is wide.</summary>
        public const float WallWorldHeight = 0.8f;
        /// <summary>Owner's option D, 2026-11-07: a full-size mark is this many world cells tall, its whole face and then over the crease onto the wall's top.</summary>
        public const float ClimbHeight = 1.2f;
        /// <summary>A wall's top faces the camera, so a world cell of it is a screen cell. The face is foreshortened, the top is not: that kink at the crease is the bend.</summary>
        public const float TopRate = 1f;
        /// <summary>Bare wall top the paint leaves at the far edge, screen cells; bare face under the lowest mark, world cells.</summary>
        public const float TopLip = 0.08f, MarkFoot = 0.04f;
        /// <summary>Atlas outline: the art stops this far short of the cell's edge.</summary>
        public const float RimX = 0.03f, RimZ = 0.02f;
        /// <summary>The Core atlases measured (crease 0.40, side 0.22), for a wall whose atlas can't be read.</summary>
        public const float DefaultCrease = 0.40f, DefaultSideWidth = 0.22f;

        /// <summary>The wall a mark is painted on, from which cardinal neighbours are walls. North first (the face the camera sees
        /// whole), then east, west (the side faces), and south last: only an old save's mark ever gets that one.</summary>
        public static int WallSide(bool north, bool east, bool south, bool west)
        {
            if (north) return 0;
            if (east) return 1;
            if (west) return 3;
            if (south) return 2;
            return NoWall;
        }

        /// <summary>Which face of its wall a mark on `side` lies on. A wall to the floor's north shows its front to the camera.</summary>
        public static int FaceOfSide(int side)
        {
            switch (side)
            {
                case 0: return FaceFront;
                case 1: return FaceWest;
                case 3: return FaceEast;
                case 2: return FaceHidden;
                default: return FaceNone;
            }
        }

        /// <summary>A painter can't be seen to have painted the far side of a wall, so nobody chooses it.</summary>
        public static bool SidePaintable(int side) { return side == 0 || side == 1 || side == 3; }

        /// <summary>A wall seen edge-on: the camera shows only the strip of its top, and a mark there is drawn turned along it.</summary>
        public static bool EdgeOn(int face) { return face == FaceEast || face == FaceWest; }

        /// <summary>Does anything go on a wall seen edge-on? No. Turned along the strip of its top, a picture became a blot (live pass 14: a fist, a
        /// mockery and a memorial read as blood or mould), and pass 16's blind judge read the tags and tallies still allowed there as "rust or blood
        /// runs" and "moss". Option D's "a side face stays a scrap" ends here at the owner's other honest answer: nothing.</summary>
        public static bool PaintsEdgeOn(int face) { return !EdgeOn(face); }

        /// <summary>The widest mark a face may carry: a side face is a sliver, three cells of piece would be a stripe.</summary>
        public static float MaxWidthOnFace(int face) { return face == FaceFront ? float.MaxValue : 2f; }

        /// <summary>Where the walk along a wall goes for each cell of `s`, the painter's right: x, z.</summary>
        public static void AlongOf(int face, out int dx, out int dz)
        {
            dx = face == FaceFront ? 1 : 0;
            dz = face == FaceEast ? 1 : (face == FaceWest ? -1 : 0);
        }

        /// <summary>Does a wall cell with these links show this face?</summary>
        public static bool FaceExists(int links, int face)
        {
            if (links < 0) return false;
            switch (face)
            {
                case FaceFront: return (links & LinkS) == 0;
                case FaceEast: return (links & LinkE) == 0;
                case FaceWest: return (links & LinkW) == 0;
                default: return false;
            }
        }

        /// <summary>The face's outline in cell coordinates (x east, z north, 0..1), convex and counter-clockwise; null if not shown.</summary>
        public static List<RM_PlaneVert> FacePoly(int links, int face, float crease, float sideW)
        {
            if (!FaceExists(links, face)) return null;
            var p = new List<RM_PlaneVert>(4);
            if (face == FaceFront)
            {
                bool w = (links & LinkW) != 0, e = (links & LinkE) != 0;
                p.Add(new RM_PlaneVert(w ? 0f : RimX, RimZ));
                p.Add(new RM_PlaneVert(e ? 1f : 1f - RimX, RimZ));
                p.Add(new RM_PlaneVert(e ? 1f : 1f - sideW, crease));
                p.Add(new RM_PlaneVert(w ? 0f : sideW, crease));
                return p;
            }
            bool south = (links & LinkS) != 0;
            float top = (links & LinkN) != 0 ? 1f : 1f - RimX - RimZ;
            float footOut = south ? 0f : RimZ, footIn = south ? 0f : crease;
            if (face == FaceEast)
            {
                p.Add(new RM_PlaneVert(1f - RimX, footOut));
                p.Add(new RM_PlaneVert(1f - RimX, top));
                p.Add(new RM_PlaneVert(1f - sideW, top));
                p.Add(new RM_PlaneVert(1f - sideW, footIn));
            }
            else
            {
                p.Add(new RM_PlaneVert(sideW, footIn));
                p.Add(new RM_PlaneVert(sideW, top));
                p.Add(new RM_PlaneVert(RimX, top));
                p.Add(new RM_PlaneVert(RimX, footOut));
            }
            return p;
        }

        /// <summary>The wall's plane (s along the wall to the painter's right from the anchor cell's centre, t up from the wall's foot,
        /// both in world cells) -> screen cell coordinates relative to the anchor cell.</summary>
        public static void PlaneToCell(int face, float s, float t, float crease, float sideW, out float x, out float z)
        {
            if (face == FaceFront)
            {
                x = 0.5f + s;
                z = RimZ + t * (crease - RimZ) / WallWorldHeight;
            }
            else if (face == FaceEast)
            {
                x = 1f - RimX - t * (sideW - RimX) / WallWorldHeight;
                z = 0.5f + s;
            }
            else
            {
                x = RimX + t * (sideW - RimX) / WallWorldHeight;
                z = 0.5f - s;
            }
        }

        /// <summary>Sutherland-Hodgman: `subject` clipped to the convex counter-clockwise `edge`, keeping u and v interpolated.</summary>
        public static List<RM_PlaneVert> ClipConvex(List<RM_PlaneVert> subject, List<RM_PlaneVert> edge)
        {
            List<RM_PlaneVert> output = subject;
            for (int i = 0; i < edge.Count && output.Count > 0; i++)
            {
                RM_PlaneVert a = edge[i], b = edge[(i + 1) % edge.Count];
                List<RM_PlaneVert> input = output;
                output = new List<RM_PlaneVert>(input.Count + 2);
                for (int j = 0; j < input.Count; j++)
                {
                    RM_PlaneVert p = input[j], q = input[(j + input.Count - 1) % input.Count];
                    float sp = (b.x - a.x) * (p.z - a.z) - (b.z - a.z) * (p.x - a.x);
                    float sq = (b.x - a.x) * (q.z - a.z) - (b.z - a.z) * (q.x - a.x);
                    if ((sp >= 0f) != (sq >= 0f))
                    {
                        output.Add(RM_PlaneVert.Lerp(q, p, sq / (sq - sp)));
                    }
                    if (sp >= 0f)
                    {
                        output.Add(p);
                    }
                }
            }
            return output;
        }

        /// <summary>The top of a wall cell in cell coordinates, convex and counter-clockwise: above the crease (the whole depth where
        /// no front shows), inside the side faces, to the far edge where the wall runs on north. Null with no wall.</summary>
        public static List<RM_PlaneVert> TopPoly(int links, float crease, float sideW)
        {
            if (links < 0) return null;
            float x0 = (links & LinkW) != 0 ? 0f : sideW;
            float x1 = (links & LinkE) != 0 ? 1f : 1f - sideW;
            float z0 = (links & LinkS) != 0 ? 0f : crease;
            float z1 = (links & LinkN) != 0 ? 1f : 1f - RimX - RimZ;
            return new List<RM_PlaneVert> { new RM_PlaneVert(x0, z0), new RM_PlaneVert(x1, z0), new RM_PlaneVert(x1, z1), new RM_PlaneVert(x0, z1) };
        }

        /// <summary>How high a mark can reach in world cells: its whole face, then the top up to the lip. A side face is a bevel the camera
        /// sees almost edge-on, so a mark there is painted high, over the edge, and carried most of the way across the top: that is the
        /// only way it reads (owner, 2026-11-07: "A side face stays a scrap unless you find better"; measured offline and live, a side
        /// mark kept to its bevel and half the cap was about 20 px across at play zoom, carried across the top about 38).</summary>
        public static float ClimbMax(int face, float crease, float sideW)
        {
            float over = face == FaceFront ? 1f - RimX - RimZ - TopLip - crease : 1f - 2f * sideW - SideTopLip;
            return WallWorldHeight + over / TopRate;
        }

        /// <summary>Of a side face's mark, this much (world cells) is on the bevel; the rest is on the top. Bare top a side mark leaves at the far edge.</summary>
        public const float SideFaceShare = 0.22f, SideTopLip = 0.05f;

        /// <summary>The lowest a mark's paint starts on this face, world cells up from the foot.</summary>
        public static float FootOf(int face) { return face == FaceFront ? MarkFoot : WallWorldHeight - SideFaceShare; }

        /// <summary>The wall's plane -> screen cell coordinates: below the crease on the foreshortened face (PlaneToCell), above it on the top.</summary>
        public static void BentToCell(int face, float s, float t, float crease, float sideW, out float x, out float z)
        {
            if (t <= WallWorldHeight)
            {
                PlaneToCell(face, s, t, crease, sideW, out x, out z);
                return;
            }
            float over = (t - WallWorldHeight) * TopRate;
            if (face == FaceFront) { x = 0.5f + s; z = crease + over; }
            else if (face == FaceEast) { x = 1f - sideW - over; z = 0.5f + s; }
            else { x = sideW + over; z = 0.5f - s; }
        }

        /// <summary>Where a mark's middle sits on the wall's plane (world cells up from the foot) for its size and hand. A sigil's emblem and
        /// a caricature's head are placed against this so they stay inside their frame.</summary>
        public static float MarkCenterT(int face, float crease, float sideW, float width, float height, float slope, float lift)
        {
            float room = Math.Abs(slope) * width / 2f;
            float top = ClimbMax(face, crease, sideW);
            float foot = FootOf(face);
            float hh = Math.Min(height, top - foot - 2f * room);
            return foot + room + hh / 2f + (top - foot - hh - 2f * room) * lift;
        }

        /// <summary>One mark laid in its wall's plane, bent at the crease onto the wall's top, and cut to what the wall shows, cell by cell.
        /// `linksAt(k)` gives the links of the wall k cells along from the anchor (negative for no wall). The walk stops at the first cell
        /// without this face, so a corner, door or wall end ends the mark there, on the face and on the top alike. Polygon coordinates are
        /// relative to the anchor cell's south-west corner. `slope` shears the baseline (rise per cell along the wall): the hand's tilt,
        /// which leaves every run hanging straight down. `centerT` places the middle of the mark: negative for the hand's own lift.</summary>
        public static List<RM_MarkPiece> MarkPieces(Func<int, int> linksAt, int face, float crease, float sideW, float width, float height, float slide, float slope, float lift, bool flip, float centerT = -1f)
        {
            var pieces = new List<RM_MarkPiece>();
            if (face != FaceFront && face != FaceEast && face != FaceWest) return pieces;
            AlongOf(face, out int ax, out int az);
            float halfW = width / 2f;
            float room = Math.Abs(slope) * halfW;
            float top = ClimbMax(face, crease, sideW);
            float hh = Math.Min(height, top - FootOf(face) - 2f * room);
            float tc = centerT >= 0f ? centerT : MarkCenterT(face, crease, sideW, width, height, slope, lift);
            // In the plane: x = s, z = t. Cut at the crease there, where the map from plane to screen bends.
            var plane = new List<RM_PlaneVert>(4);
            foreach (float[] c in QuadCorners)
            {
                float s = slide + (c[0] - 0.5f) * width;
                plane.Add(new RM_PlaneVert(s, tc + (c[1] - 0.5f) * hh + slope * (s - slide), flip ? 1f - c[0] : c[0], c[1]));
            }
            List<RM_PlaneVert> below = ToScreen(ClipT(plane, WallWorldHeight, true), face, crease, sideW);
            List<RM_PlaneVert> above = ToScreen(ClipT(plane, WallWorldHeight, false), face, crease, sideW);
            foreach (int dir in new[] { 1, -1 })
            {
                for (int k = dir > 0 ? 0 : -1; Math.Abs(k) <= MaxReachCells; k += dir)
                {
                    float s0 = k - 0.5f;
                    if (s0 + 1f < slide - halfW || s0 > slide + halfW) break;
                    int links = linksAt(k);
                    List<RM_PlaneVert> edge = FacePoly(links, face, crease, sideW);
                    if (edge == null) break;
                    if (below.Count >= 3)
                    {
                        List<RM_PlaneVert> poly = ClipConvex(below, Shifted(edge, ax * k, az * k));
                        if (poly.Count >= 3) pieces.Add(new RM_MarkPiece(k, poly));
                    }
                    if (above.Count >= 3)
                    {
                        List<RM_PlaneVert> poly = ClipConvex(above, Shifted(TopPoly(links, crease, sideW), ax * k, az * k));
                        if (poly.Count >= 3) pieces.Add(new RM_MarkPiece(k, poly, true));
                    }
                }
            }
            return pieces;
        }

        private static List<RM_PlaneVert> Shifted(List<RM_PlaneVert> poly, int dx, int dz)
        {
            var shifted = new List<RM_PlaneVert>(poly.Count);
            foreach (RM_PlaneVert e in poly) shifted.Add(new RM_PlaneVert(e.x + dx, e.z + dz));
            return shifted;
        }

        /// <summary>A polygon whose z is the plane's t, cut at t = limit: the part below it, or the part above it.</summary>
        private static List<RM_PlaneVert> ClipT(List<RM_PlaneVert> poly, float limit, bool keepBelow)
        {
            var output = new List<RM_PlaneVert>(poly.Count + 2);
            for (int j = 0; j < poly.Count; j++)
            {
                RM_PlaneVert p = poly[j], q = poly[(j + poly.Count - 1) % poly.Count];
                bool pIn = keepBelow ? p.z <= limit : p.z > limit;
                bool qIn = keepBelow ? q.z <= limit : q.z > limit;
                if (pIn != qIn) output.Add(RM_PlaneVert.Lerp(q, p, (limit - q.z) / (p.z - q.z)));
                if (pIn) output.Add(p);
            }
            return output;
        }

        /// <summary>Plane polygon -> screen, kept counter-clockwise: a side face runs its plane mirrored.</summary>
        private static List<RM_PlaneVert> ToScreen(List<RM_PlaneVert> poly, int face, float crease, float sideW)
        {
            var output = new List<RM_PlaneVert>(poly.Count);
            float area = 0f;
            foreach (RM_PlaneVert v in poly)
            {
                // A point exactly on the crease belongs to either map: both give the same screen point.
                BentToCell(face, v.x, v.z, crease, sideW, out float x, out float z);
                output.Add(new RM_PlaneVert(x, z, v.u, v.v));
            }
            for (int i = 0; i < output.Count; i++)
            {
                RM_PlaneVert a = output[i], b = output[(i + 1) % output.Count];
                area += a.x * b.z - b.x * a.z;
            }
            if (area < 0f) output.Reverse();
            return output;
        }

        private const int MaxReachCells = 5;
        private static readonly float[][] QuadCorners = { new[] { 0f, 0f }, new[] { 1f, 0f }, new[] { 1f, 1f }, new[] { 0f, 1f } };

        /// <summary>Where a profile running from a tile's cap toward its face crosses two thirds of the way from the cap's value to the
        /// face's own (face taken as the median of [faceLo, faceHi)): the crease, not the cap's soft border or the tile's outline.
        /// Index of the crossing, -1 with none.</summary>
        public static int CreaseCrossing(float[] profile, int capAt, int faceLo, int faceHi)
        {
            int n = faceHi - faceLo;
            if (n <= 0 || capAt < 0 || capAt >= profile.Length || faceLo < 0 || faceHi > profile.Length) return -1;
            var sorted = new float[n];
            Array.Copy(profile, faceLo, sorted, 0, n);
            Array.Sort(sorted);
            float face = sorted[n / 2], cap = profile[capAt];
            for (int i = capAt; i < profile.Length; i++)
            {
                if (Math.Abs(profile[i] - cap) >= Math.Abs(face - cap) * 2f / 3f && Math.Abs(face - cap) > 4f) return i;
            }
            return -1;
        }

        /// <summary>A measured crease or side width, or the default if it's outside anything a wall draws (rock's torn edge and odd atlases).</summary>
        public static float SaneOr(float measured, float lo, float hi, float fallback)
        {
            return measured >= lo && measured <= hi ? measured : (measured > hi ? hi : fallback);
        }

        /// <summary>
        /// Every hand is different: from a mark's id, a stable baseline slope, size, slide along the wall, height on the face and
        /// which way round. A wide mark stays nearly level and at full size (it is planned, and it needs its wall).
        /// </summary>
        public static void HandOf(int id, float width, out float slope, out float scale, out float slide, out float lift, out bool flip)
        {
            uint h = (uint)id * 2654435761u;
            float a = ((h >> 4) & 255) / 255f, b = ((h >> 12) & 255) / 255f, c = ((h >> 20) & 255) / 255f;
            uint h2 = h * 2654435761u + 40503u;
            bool wide = width > 1.01f;
            slope = (a - 0.5f) * (wide ? 0.05f : 0.12f);
            scale = wide ? 1f : 0.82f + 0.18f * b;
            slide = wide ? 0f : (c - 0.5f) * 0.2f;
            lift = ((h2 >> 6) & 255) / 255f;
            flip = ((h2 >> 17) & 1) == 1;
        }

        /// <summary>Pigments a tag can be written in (multiplied onto a pale drawing): dull colours a colony could mix, none neon. Pass 17: the fifth was
        /// an olive green, and a green tag on a wall read to a blind judge as moss (pass 16); it is a dusty pink now, which nothing on a wall grows.
        /// Pass 19: the first was a rust red and the last a burnt orange, and in a dim room or worn pale a judge read them, pass after pass, as
        /// "a rust run or dried blood", "a mud or rust splat", "a water stain" (passes 17, 18): those are the hues of rust, mud and blood. The red
        /// is a can's crimson now, which wears to pink, and the orange a turquoise, which nothing on a wall turns.</summary>
        public static readonly RM_Rgb[] Pigments =
        {
            new RM_Rgb(0.80f, 0.17f, 0.27f), new RM_Rgb(0.82f, 0.60f, 0.27f), new RM_Rgb(0.92f, 0.90f, 0.83f), new RM_Rgb(0.20f, 0.19f, 0.19f),
            new RM_Rgb(0.84f, 0.45f, 0.60f), new RM_Rgb(0.36f, 0.48f, 0.58f), new RM_Rgb(0.54f, 0.37f, 0.56f), new RM_Rgb(0.24f, 0.64f, 0.64f),
        };

        /// <summary>The first pigment from `start` on that reads on this wall and stands off the mark it signs (its paint's mean colour): a red tag on
        /// a red fist read as a smudge on its forearm (live pass 17). -1 if none.</summary>
        public static int ContrastingPigment(int start, float markR, float markG, float markB, float wallR, float wallG, float wallB)
        {
            for (int k = 0; k < Pigments.Length; k++)
            {
                int p = (Math.Abs(start) + k) % Pigments.Length;
                RM_Rgb c = Pigments[p];
                float dr = c.r - markR, dg = c.g - markG, db = c.b - markB;
                if (PigmentReads(p, wallR, wallG, wallB) && dr * dr + dg * dg + db * db >= 0.12f) return p;
            }
            return -1;
        }
        public static int PigmentCount => Pigments.Length;
        public static RM_Rgb PigmentColor(int index) { return Pigments[Math.Abs(index) % Pigments.Length]; }

        /// <summary>Does this pigment stand off a wall face of this colour? By colour, not value: rust reads on grey stone as well as chalk does.
        /// But soot reads only on a pale wall: the face the camera sees is darker than its stuff's tint (shade, the atlas's own grey, night), and
        /// live pass 15 a soot tally on a grey stone face was "almost invisible" to a blind judge, though by colour it stood off.</summary>
        public static bool PigmentReads(int index, float wallR, float wallG, float wallB)
        {
            RM_Rgb p = PigmentColor(index);
            float dr = p.r - wallR, dg = p.g - wallG, db = p.b - wallB;
            if (Luma(p.r, p.g, p.b) < DarkPigment && Luma(wallR, wallG, wallB) < PaleWallForSoot) return false;
            return dr * dr + dg * dg + db * db >= 0.09f;
        }

        public const float DarkPigment = 0.3f, PaleWallForSoot = 0.58f;
        public static float Luma(float r, float g, float b) { return r * 0.3f + g * 0.59f + b * 0.11f; }

        /// <summary>What an inspecting player reads off a mark's Beauty, so the stat and the picture can be held side by side.</summary>
        public static string BeautyWord(float beauty)
        {
            if (beauty <= -12f) return "a filthy eyesore";
            if (beauty <= -6f) return "ugly scrawl";
            if (beauty < 0f) return "rough, but somebody meant it";
            if (beauty < 1f) return "just a mark";
            if (beauty < 6f) return "decent work";
            if (beauty < 15f) return "real craft";
            if (beauty < 25f) return "a fine piece of work";
            return "a masterpiece, on a wall";
        }

        /// <summary>Picks from `count` choices one that `taken` doesn't hold, as evenly as a roll in 0..1 goes; with all taken, any.</summary>
        public static int PickFree(int count, ICollection<int> taken, float roll)
        {
            if (count <= 0) return 0;
            var free = new List<int>(count);
            for (int i = 0; i < count; i++)
            {
                if (!taken.Contains(i)) free.Add(i);
            }
            if (free.Count == 0) return Math.Min(count - 1, (int)(roll * count));
            return free[Math.Min(free.Count - 1, (int)(roll * free.Count))];
        }

        /// <summary>The pool's weight for a mark already on this stretch of wall: posters and tags rarely repeat side by side.</summary>
        public const float NearbySameMarkWeight = 0.08f;

        /// <summary>
        /// Which luring building the raid heads for: the nearest to the plain pick (squared distance), ties by the lowest key. -1 for none.
        /// (The first version took whichever mark the map's thing list happened to yield first.)
        /// </summary>
        public static int ChooseLure(IList<long> distSqToFallback, IList<int> tieKey)
        {
            int best = -1;
            for (int i = 0; i < distSqToFallback.Count; i++)
            {
                if (best < 0 || distSqToFallback[i] < distSqToFallback[best] || (distSqToFallback[i] == distSqToFallback[best] && tieKey[i] < tieKey[best])) best = i;
            }
            return best;
        }

        // ---------------------------------------------------------------- what a mark does between people
        // Owner, 2026-11-07: "did you test the social implications of the mod? It's more than just art display." Every decision the social
        // layer takes is here as a table, so it can be fuzzed without the game. GraffitiSocial.cs reads the pawns and acts on the answers.

        public const int SightRadiusSq = 49;
        /// <summary>Owner, card 2026-11-07: "Seeing the same mark repeatedly SHOULD repeatedly affect you, but no more than once per day."
        /// A pawn reads a standing mark again after a day. Mood comes again; opinion and grudges only came the first time.</summary>
        public const int ReadAgainTicks = 60000;
        /// <summary>A mark read again is an old sting, not a new one: its mood comes back at this share of the first reading. A memory
        /// still running at full strength is left alone (GraffitiTemperament.Give keeps the stronger), so a standing mockery is a
        /// steady reminder once the shock has worn off, not a permanent first-day blow.</summary>
        public const float RereadFactor = 0.6f;

        /// <summary>Owner at his walk, 2026-12-06: "I Drafted a colonist next to a mark that should offend him, and I did not see any offense.
        /// I released him, and still did not see any offense. That's a fix. Drafted pawns should still be affected by insults." The hurt of a
        /// mark showed only at its first reading; a look within the day of a reading showed nothing at all. A mark that hurts its reader stings
        /// again each time they see it, drafted or not: a line over them, and the Social log once a day. Mood and opinion keep their own once-a-day
        /// and once-ever rules. This long between two stings of one pawn, so a wall of insults is never a stream (one in-game hour).</summary>
        public const int StingTicks = 2500;

        /// <summary>A reaction that hurts: what stings again when the mark is seen again. Not the pleasant ones, not a mild judgment of the
        /// painter, and not an enemy's mark (its own unease is the situational thought, there while they're near it).</summary>
        public static bool Stings(RM_Reaction r)
        {
            return r == RM_Reaction.Humiliated || r == RM_Reaction.FriendDefends || r == RM_Reaction.Offended || r == RM_Reaction.Jealous || r == RM_Reaction.RivalTag;
        }

        /// <summary>Is a sting due for a pawn whose last sting was at `lastSting` (-1: none since the game loaded)? A clock that ran backwards
        /// (a time-set tool) counts as due.</summary>
        public static bool StingDue(int lastSting, int now)
        {
            return lastSting < 0 || lastSting > now || now - lastSting >= StingTicks;
        }

        /// <summary>One look of a colonist at a mark in sight: Read when its reading is due (the first, or a day after the last), else Sting
        /// when the mark hurts this reader and no sting of theirs is within StingTicks, else Nothing. Being drafted is no input.</summary>
        public static RM_Look LookOf(bool readingDue, RM_Reaction reaction, int lastSting, int now)
        {
            if (readingDue) return RM_Look.Read;
            return Stings(reaction) && StingDue(lastSting, now) ? RM_Look.Sting : RM_Look.Nothing;
        }

        /// <summary>A pawn answers one mark at a time, and has cooled off this long before taking on another.</summary>
        public const int AnswerCooldownTicks = 60000;
        /// <summary>A grudge not answered in this long is borne.</summary>
        public const int GrudgeExpiryTicks = 120000;

        public const int EnemyOpinion = -15, FriendOpinion = 20, CloseOpinion = 50, HatedOpinion = -30, HeldDearOpinion = 40;

        /// <summary>What a pawn's hand wants to say when it picks up the brush.</summary>
        public static RM_Meaning WantsToPaint(bool spree, bool kind, int worstOpinion, bool hasEnemy, bool hasBeloved, bool hasMourned, float roll)
        {
            float mock = 0f, mourn = 0f, love = 0f;
            if (hasEnemy && worstOpinion <= EnemyOpinion && !kind)
            {
                mock = spree ? 0.65f : (worstOpinion <= HatedOpinion ? 0.4f : 0.2f);
            }
            // Live 2026-11-07: at 0.35 Lark, whose lover had died, painted once in two days and it was tallies. Grief that reaches for the
            // brush mostly says the one thing.
            if (hasMourned) mourn = spree ? 0.15f : 0.6f;
            if (hasBeloved && !spree) love = 0.2f;
            if (roll < mock) return RM_Meaning.Mockery;
            if (roll < mock + mourn) return RM_Meaning.Memorial;
            if (roll < mock + mourn + love) return RM_Meaning.Tribute;
            return RM_Meaning.None;
        }

        /// <summary>A kind hand won't paint cruelty, ordered or not.</summary>
        public static bool RefusesToPaint(RM_Meaning meaning, bool kind) { return kind && (meaning == RM_Meaning.Mockery || meaning == RM_Meaning.Insult); }

        /// <summary>What this viewer feels on reading this mark. First match wins, top to bottom.</summary>
        public static RM_Reaction ReactionOf(RM_Meaning meaning, RM_Viewer v)
        {
            if (v.isMaker) return RM_Reaction.None;
            if (v.hostileMaker)
            {
                return v.hot ? RM_Reaction.Defiant : RM_Reaction.Uneasy;
            }
            switch (meaning)
            {
                case RM_Meaning.Mockery:
                    if (v.isSubject) return v.kind ? RM_Reaction.ShrugsOff : RM_Reaction.Humiliated;
                    if (v.loverOfSubject || v.opinionOfSubject >= FriendOpinion) return RM_Reaction.FriendDefends;
                    if (v.opinionOfSubject <= EnemyOpinion) return RM_Reaction.Gleeful;
                    if (v.kind) return RM_Reaction.Disapproves;
                    return RM_Reaction.LostFace;
                case RM_Meaning.Tribute:
                    if (v.isSubject) return RM_Reaction.Honored;
                    if (v.loverOfMaker) return RM_Reaction.Jealous;
                    // the subject's enemy is the mod's own enemy line, as for a mockery's Gleeful: a vanilla rival (-20) scoffs
                    if (v.opinionOfSubject <= EnemyOpinion) return RM_Reaction.Scoffs;
                    return v.opinionOfSubject >= FriendOpinion ? RM_Reaction.Warmed : RM_Reaction.None;
                case RM_Meaning.Memorial:
                    if (v.psychopath) return RM_Reaction.None;
                    return v.loverOfSubject || v.opinionOfSubject >= FriendOpinion ? RM_Reaction.Mourning : RM_Reaction.None;
                case RM_Meaning.Jest:
                    if (v.psychopath || v.opinionOfMaker <= HatedOpinion) return RM_Reaction.None;
                    return RM_Reaction.Amused;
                case RM_Meaning.Beauty:
                    return v.psychopath ? RM_Reaction.None : RM_Reaction.Moved;
                case RM_Meaning.Devotion:
                    if (!v.hasIdeo || !v.makerHasIdeo) return RM_Reaction.None;
                    return v.sameIdeoAsMaker ? RM_Reaction.Uplifted : RM_Reaction.Offended;
                case RM_Meaning.Insult:
                    return v.kind ? RM_Reaction.Disapproves : RM_Reaction.Gleeful;
                default:
                    if (!v.ownFaction) return RM_Reaction.None;
                    if (v.opinionOfMaker <= HatedOpinion) return RM_Reaction.RivalTag;
                    return v.loverOfMaker || v.opinionOfMaker >= HeldDearOpinion ? RM_Reaction.FriendTag : RM_Reaction.None;
            }
        }

        /// <summary>What they do about it. The roll is in 0..1. A hot head goes for the painter; a good hand answers in paint; anyone can wipe a
        /// wall. The bands don't overlap, so a skilled hothead can still answer in paint (the first version's confront band hid the reply).
        /// `lean` is the temperament table's: a Kind or Neurotic hand would rather scrub than shout, a tortured artist answers in paint,
        /// and Nothing is somebody who lets it go.</summary>
        public static RM_Answer AnswerOf(RM_Reaction reaction, bool hot, bool canFight, bool makerHere, bool goodHand, float roll, RM_Lean lean = RM_Lean.None)
        {
            RM_Answer a = BaseAnswer(reaction, hot, canFight && makerHere, goodHand && makerHere, roll);
            if (a == RM_Answer.None || lean == RM_Lean.None) return a;
            if (lean == RM_Lean.Nothing) return RM_Answer.None;
            if (lean == RM_Lean.Scrub && (a == RM_Answer.Confront || a == RM_Answer.Deface || a == RM_Answer.Reply)) return ScrubbableReaction(reaction) ? RM_Answer.Scrub : RM_Answer.None;
            if (lean == RM_Lean.Reply && goodHand && makerHere && (a == RM_Answer.Confront || a == RM_Answer.Deface)) return RM_Answer.Reply;
            return a;
        }

        private static RM_Answer BaseAnswer(RM_Reaction reaction, bool hot, bool confront, bool reply, float roll)
        {
            switch (reaction)
            {
                case RM_Reaction.Humiliated:
                    if (hot && confront && roll < 0.4f) return RM_Answer.Confront;
                    if (reply && roll < 0.65f) return RM_Answer.Reply;
                    if (!hot && confront && roll < 0.2f) return RM_Answer.Confront;
                    return roll < 0.85f ? RM_Answer.Scrub : RM_Answer.Deface;
                case RM_Reaction.FriendDefends:
                    if (hot && confront && roll < 0.25f) return RM_Answer.Confront;
                    return roll < 0.45f ? RM_Answer.Scrub : (roll < 0.65f ? RM_Answer.Deface : RM_Answer.None);
                case RM_Reaction.Defiant:
                    return roll < 0.6f ? RM_Answer.Deface : RM_Answer.Scrub;
                case RM_Reaction.Uneasy:
                    return roll < 0.2f ? RM_Answer.Scrub : RM_Answer.None;
                case RM_Reaction.RivalTag:
                    if (hot && confront && roll < 0.2f) return RM_Answer.Confront;
                    return roll < 0.4f ? RM_Answer.Deface : RM_Answer.None;
                case RM_Reaction.WorkDestroyed:
                    // Nothing left to cross out: the work is under someone else's paint.
                    if (hot && confront && roll < 0.3f) return RM_Answer.Confront;
                    if (reply && roll < 0.6f) return RM_Answer.Reply;
                    return RM_Answer.None;
                case RM_Reaction.Offended:
                    return hot && roll < 0.35f ? RM_Answer.Deface : RM_Answer.None;
                default:
                    return RM_Answer.None;
            }
        }

        /// <summary>Is there still a mark to wipe? Work painted over is gone already.</summary>
        private static bool ScrubbableReaction(RM_Reaction reaction) { return reaction != RM_Reaction.WorkDestroyed; }

        /// <summary>Owner's pick, 2026-11-07: an answer waits its turn. Hungry, tired, with enemies about or the target across the map, it waits.</summary>
        public static bool AnswerWaits(bool hungry, bool tired, bool enemiesNear, float distance)
        {
            return hungry || tired || enemiesNear || distance > AnswerReach;
        }

        /// <summary>Cells a pawn will walk to answer a mark.</summary>
        public const float AnswerReach = 45f;
        /// <summary>An answer that couldn't be started (blocked, unreachable) is tried again after this, not dropped.</summary>
        public const int AnswerRetryTicks = 2500;

        // ---------------------------------------------------------------- temperament (personality pass, owner by card 2026-11-07)

        /// <summary>Owner's pick, "Scale it with temper": the chance a confrontation over a mark comes to blows. `vanilla` is the confronter's own
        /// chance of a fight over an insult, the game's whole formula (his opinion of the painter, his traits, capacities, age gap, both pawns'
        /// genes); `temper` is the table's column for him. Three insults' worth, because a named slur on a wall is more than an insult.</summary>
        public static float ConfrontFightChance(float vanilla, float temper)
        {
            float t = Clamp(temper, 0f, 4f);
            float c = Clamp(vanilla, 0f, 1f);
            return Math.Min(ConfrontFightCap, ConfrontInsults * c * t);
        }

        public const float ConfrontInsults = 3f, ConfrontFightCap = 0.85f;
        /// <summary>At most one fight the walls caused in this long, for the whole game: a confrontation always happens as a row, a fight is rare.</summary>
        public const int FightCooldownTicks = 15 * 60000;

        /// <summary>A painter's next mockery of the same person waits this long, whatever brings it on (GameComponent_Graffiti.MockeryDue).</summary>
        public const int MockeryCooldownTicks = 6 * 60000;
        /// <summary>At most one Graffiti break (spree or compulsive cleaning) in this long, for the whole game.</summary>
        public const int BreakCooldownTicks = 15 * 60000;

        /// <summary>A hot head: whose temper, times the game's own social-fight factors on his traits and genes, is half again an ordinary man's.</summary>
        public static bool IsHot(float temper, float vanillaFactors) { return temper * vanillaFactors >= 1.5f; }

        /// <summary>One person's temperament, multiplied up from the table's rows (Defs/TemperamentDefs_Graffiti.xml) and clamped.</summary>
        public static RM_Temper Combine(IList<RM_Temper> rows)
        {
            RM_Temper t = RM_Temper.Plain;
            foreach (RM_Temper r in rows)
            {
                t.numb |= r.numb;
                t.bad *= r.bad; t.good *= r.good; t.fine *= r.fine; t.ugly *= r.ugly;
                t.temper *= r.temper; t.paint *= r.paint; t.offended *= r.offended;
                if (r.neat > t.neat) t.neat = r.neat;
                if (r.lean != RM_Lean.None) t.lean = r.lean;
            }
            t.bad = Clamp(t.bad, 0f, 1.5f); t.good = Clamp(t.good, 0f, 1.5f); t.fine = Clamp(t.fine, 0f, 1.5f); t.ugly = Clamp(t.ugly, 0f, 1.5f);
            t.temper = Clamp(t.temper, 0f, 4f); t.paint = Clamp(t.paint, 0f, 2f); t.offended = Clamp(t.offended, 0f, 1.5f);
            if (t.numb)
            {
                t.bad = t.good = t.fine = t.ugly = t.offended = 0f;
                t.lean = RM_Lean.Nothing;
                t.neat = 0;
            }
            return t;
        }

        /// <summary>A memory's strength after the pawn's own budget for Graffiti feelings of that sign: `already` is what Graffiti memories of that
        /// sign already add up to (absolute), `offset` the new one at full strength (absolute), `budget` the most they may add up to. Positives
        /// never pay for negatives. Returns the factor (0..1) the new memory keeps.</summary>
        public static float FitBudget(float already, float offset, float budget)
        {
            if (offset <= 0f) return 1f;
            float room = budget - already;
            if (room <= 0.05f) return 0f;
            return room >= offset ? 1f : room / offset;
        }

        /// <summary>Mood budgets (each times the pawn's bad or good): what Graffiti memories may add up to; the named victim of a mockery more.</summary>
        public const float BadMoodBudget = 8f, VictimMoodBudget = 12f, GoodMoodBudget = 6f;
        /// <summary>Inside the good budget, what walls about nobody in particular may add up to: a funny doodle, good work, our sign, a friend's
        /// tag, having left a mark. Owner, card 2026-11-07, after the +4 to +6 most pawns took from ordinary wall art: "Graffiti is flavour, not a
        /// mood engine ... about +2 to +3 total and cap it." The cap is absolute: a sensitive pawn feels each mark more and so reaches it sooner,
        /// but never passes it; a cold one stops lower (AmbientBudget). A tribute painted to you, a memorial and a mockery are stories about
        /// someone, not ordinary wall art, and stand outside it under the good budget.</summary>
        public const float AmbientMoodBudget = 3f;

        /// <summary>The ambient budget for a pawn whose good is `good`: times the pawn's good up to the owner's absolute +3.</summary>
        public static float AmbientBudget(float good)
        {
            float b = AmbientMoodBudget * (good > 0.5f ? good : 0.5f);
            return b < AmbientMoodBudget ? b : AmbientMoodBudget;
        }
        /// <summary>A memorial softens grief and never turns it into a gain (owner, card 2026-11-07): everything the walls give a pawn about one
        /// dead pawn adds up to at most this share of the grief that pawn still feels for them.</summary>
        public const float GriefEaseShare = 0.5f;

        /// <summary>How much of `raw` (a grief-easing memory at full strength) stands, when the grief it eases is `grief` (absolute) and the eases
        /// before it about the same dead pawn already take `before`.</summary>
        public static float EaseShare(float grief, float raw, float before)
        {
            float room = grief * GriefEaseShare - before;
            if (room <= 0f || raw <= 0f) return 0f;
            return raw < room ? raw : room;
        }
        /// <summary>Opinion caps for Graffiti's social memories of one pawn about another; the named victim's of the painter more.</summary>
        public const float BadOpinionCap = 30f, VictimOpinionCap = 45f, GoodOpinionCap = 30f;

        // ---------------------------------------------------------------- art skill (owner, 2026-11-07)
        // "A poor artist will paint such a bad graffiti mark that it is ugly, harms a room's beauty, and gives mood debuffs. But a highly
        // skilled artist is actually making art." Quality as the game's QualityCategory: 0 Awful .. 6 Legendary.

        public const int Awful = 0, Poor = 1, Normal = 2, Good = 3, Excellent = 4, Masterwork = 5, Legendary = 6;

        /// <summary>The most a form can be worth as art. Live 2026-11-07: a level-15 hand rolled "excellent" scratches worth +8 Beauty, which no
        /// player would believe. A tally or a scratch is a tally however good the hand; a tag can have style; a throw-up can be very good;
        /// a stencil, a poster, a sigil or a piece can be a masterwork. A scrawl is never better than poor work: it is the ugliest thing on the
        /// wall, so it is drawn smeared and muddy and its Beauty is below a tally's whoever holds the can (pass 9: a scrawl by a steady hand had
        /// been worth 0, the same as a tally, while its picture was the loudest on the wall; the cap alone still tied them for an awful or poor
        /// hand, so MarkBeauty adds ScrawlVandalism).</summary>
        public static int CraftCeiling(GraffitiForm form)
        {
            switch (form)
            {
                case GraffitiForm.Scrawl: return Poor;
                case GraffitiForm.Glyph: return Normal;
                case GraffitiForm.Tag: return Good;
                case GraffitiForm.ThrowUp: return Excellent;
                default: return Legendary;
            }
        }

        /// <summary>How much a hand of this Artistic level favours a form when it picks what to paint: beginners tally, scratch and tag; artists
        /// paint throw-ups, stencils, posters and pieces. Multiplies the def's poolWeight.</summary>
        public static float FormAffinity(GraffitiForm form, int level)
        {
            int l = level < 0 ? 0 : (level > 20 ? 20 : level);
            switch (form)
            {
                case GraffitiForm.Glyph: return l < 8 ? 1f : 0.35f;
                case GraffitiForm.Tag: return l < 12 ? 1f : 0.6f;
                case GraffitiForm.ThrowUp: return 0.6f + 0.06f * l;
                case GraffitiForm.Stencil:
                case GraffitiForm.Paste: return 0.5f + 0.05f * l;
                case GraffitiForm.Piece: return l < 6 ? 0.1f : 0.15f * l;
                default: return 1f;
            }
        }

        /// <summary>A mark's net beauty in its cell by craft, wherever it is (Filth_Mark.GetBeauty undoes the roof's 0.3 on filth).</summary>
        public static float CraftBeauty(int quality)
        {
            switch (quality)
            {
                case Awful: return -6f;
                case Poor: return -2.5f;
                case Normal: return 0f;
                case Good: return 3f;
                case Excellent: return 8f;
                case Masterwork: return 18f;
                default: return quality > Masterwork ? 30f : -6f;
            }
        }

        /// <summary>What a scrawl's vandalism costs on top of its painter's craft. Owner by card 2026-11-16 ("Look and stat agree"): a scrawl looks
        /// worse than a tally and inspects as uglier when the same hand made both. With its craft capped at poor and a tally's at normal, the
        /// craft alone tied them for an awful or a poor hand (and for any hand once both were crossed out); this keeps every scrawl below the
        /// same hand's tally while a steadier hand's scrawl stays less ugly than a shaky one's.</summary>
        public const float ScrawlVandalism = 3.5f;

        /// <summary>A painted mark's net beauty in its cell: its painter's craft, and for a scrawl the vandalism on top
        /// (T_UGLINESS_OFFLINE, the kernel fuzz harness's beauty family).</summary>
        public static float MarkBeauty(GraffitiForm form, int quality)
        {
            float b = CraftBeauty(quality);
            return form == GraffitiForm.Scrawl ? b - ScrawlVandalism : b;
        }

        /// <summary>How far a mark's meaning reaches, by craft: a clumsy insult is laughed off and a great one sticks.</summary>
        public static float CraftReach(int quality)
        {
            switch (quality)
            {
                case Awful: return 0.75f;
                case Poor: return 0.85f;
                case Normal: return 1f;
                case Good: return 1.1f;
                case Excellent: return 1.2f;
                case Masterwork: return 1.35f;
                default: return quality > Masterwork ? 1.5f : 0.75f;
            }
        }

        /// <summary>The craft thought a reader takes from it: -1 none, else the stage of RM_Graffiti_UglyMark (ugly true) or RM_Graffiti_FineArt.</summary>
        public static int CraftStage(int quality, out bool ugly)
        {
            ugly = quality <= Poor;
            if (quality == Awful) return 1;
            if (quality == Poor) return 0;
            if (quality <= Normal) return -1;
            return Math.Min(quality, Legendary) - Good;
        }

        /// <summary>How the craft shows on the wall. through: more of the wall shows through a thin, patchy coat; wobble: a shaky hand's tilt;
        /// mud: how far the pigment slides toward the muddy brown of a cheap mix. Live pass 15, a blind judge at play zoom: even at 0.4 an awful
        /// hand's paint read as "moss or mould", a poor one's as "soot or scorch". Ugly is clumsy, not the colour of growth: no mud now; an
        /// awful hand shows in its wobble, its slipped second go (CraftSmear) and its thin coat, in the paint's own colour.</summary>
        /// Pass 17: no thin coat either. GPT's lead on the pass-16 judge's "the weak ones read as stains": the wall drawn back over a weak mark ate its
        /// edges. A clumsy hand is a full coat with the clumsiness in its shape: the wobble, the slipped first go and the runs (CraftDrips).
        public static void CraftLook(int quality, out float through, out float wobble, out float mud)
        {
            switch (quality)
            {
                case Awful: through = 0f; wobble = 3f; mud = 0f; return;
                case Poor: through = 0f; wobble = 2f; mud = 0f; return;
                case Good: through = -0.04f; wobble = 0.8f; mud = 0f; return;
                case Excellent: through = -0.08f; wobble = 0.6f; mud = 0f; return;
                case Masterwork: through = -0.12f; wobble = 0.4f; mud = 0f; return;
                case Legendary: through = -0.15f; wobble = 0.3f; mud = 0f; return;
                default: through = 0f; wobble = 1f; mud = 0f; return;
            }
        }

        /// <summary>Pass 13's mud, kept only so a proof can put the old look beside the new on one wall (RM_GraffitiStage.smearOver). Live 2026-11-08:
        /// at 0.65 an awful mark's pigment went the brown of the ground, and the ugliest marks read as grime, not as paint.</summary>
        public static void CraftLookBefore(int quality, ref float mud)
        {
            if (quality == Awful) mud = 0.65f;
            else if (quality == Poor) mud = 0.35f;
        }

        /// <summary>Pass 16's thin coat under a clumsy mark, for RM_GraffitiStage.oldWeather's side-by-side.</summary>
        public static float CraftThroughPass16(int quality) { return quality == Awful ? 0.2f : quality == Poor ? 0.1f : 0f; }

        /// <summary>The coat of a clumsy hand's first go, as a share of the paint's opacity. Pass 16's 0.28 lay under the mark as a film, and a film
        /// on a wall is a stain (GPT: "a translucent second attempt reads as rubbed material"); the first go is paint too.</summary>
        public const float SmearAlpha = 0.28f, SmearAlphaFull = 0.9f;

        /// <summary>Does its writer put their tag at its foot? A stencil, a sigil, a sprayed portrait or a believer's emblem is one cut shape sprayed
        /// alone, and alone it reads as a stamp: pass 16's blind judge saw every fist as "a clean emoji-style fist icon", the sigils as badges and
        /// decals, the mockeries and the crowned tribute as emblems and clip-art. GPT's lead: register comes from composition more than from
        /// roughness, a symbol with a scrawl beside it reads as somebody's street work. A tag, a throw-up, a piece and a scrawl are already a hand.</summary>
        public static bool Signed(GraffitiForm form, bool hasSubject, bool forAMeme)
        {
            return form == GraffitiForm.Stencil || form == GraffitiForm.Sigil || form == GraffitiForm.Paste || hasSubject || forAMeme;
        }

        /// <summary>How a writer copies their faith's sign (WallPlane.PaintedIcon): how far the lines wander, as a share of the sign's size, and how
        /// much the paint runs. Pass 17's blind judge: every sign "looks equally clean, so no skill reads in them", and the same sign twice on a
        /// wall read "as a repeated stamp". The bucket keys the cache: awful, poor, normal, good and up.</summary>
        public static void IconCopy(int quality, out float drift, out float drips, out int bucket)
        {
            CraftLook(quality, out _, out float wobble, out _);
            drift = Clamp(0.035f * wobble, 0.012f, 0.09f);
            drips = CraftDrips(quality);
            bucket = quality <= Normal ? quality : 3;
        }

        /// <summary>Does a mark of this quality show its def's own awful drawing (ModExtension_Graffiti.awfulTexPath)? Running and doubling a
        /// master's drawing left it a master's drawing: an awful piece looked nearly as good as a masterwork (cold reader, 2026-12-31).</summary>
        public static bool AwfulDrawing(int quality, bool hasAwfulDrawings)
        {
            return hasAwfulDrawings && quality == Awful;
        }

        /// <summary>How much a clumsy hand's paint runs (WallPlane.Dripped): an awful hand floods it, a poor one lets some go, anyone who can paint
        /// controls it.</summary>
        public static float CraftDrips(int quality)
        {
            return quality == Awful ? 1f : quality == Poor ? 0.5f : 0f;
        }

        /// <summary>How far a clumsy hand slipped and went over its own mark again, off true: 0 for anyone who can paint. Live 2026-11-07: an
        /// awful piece and a legendary one side by side differed only by which drawing each was, so the owner's "a poor artist will paint
        /// such a bad graffiti mark that it is ugly" wasn't on the wall.</summary>
        /// Pass 19: a poor hand no longer goes over its mark again. On a drawing a cell wide its half-offset second coat filled every gap, and the
        /// blob read to a blind judge as "a blood splash", "a red rose", "a mud or rust splat" (passes 17, 18: rude little men, a gear, a fist, all
        /// poor). A poor mark shows its hand by its runs and its wobble; only an awful one is a ruined, gone-over mess.
        public static float CraftSmear(int quality)
        {
            return quality == Awful ? 1f : 0f;
        }

        /// <summary>What a writer who can paint adds that a beginner doesn't: the piece's 3D block, its letters' shadow cast down and along
        /// the wall, deeper the better the hand (drop in world cells, in `steps` coats so it reads as a solid block, not a ghost); and from
        /// masterwork, the white shine glints a finished piece carries. Live, pass 11: a masterwork and a normal piece side by side differed
        /// by a little show-through, so the owner's "a highly skilled artist is actually making art" wasn't on the wall.</summary>
        public static void CraftDepth(int quality, out float drop, out int steps, out int glints)
        {
            switch (quality)
            {
                case Good: drop = 0.03f; steps = 1; glints = 0; return;
                case Excellent: drop = 0.045f; steps = 2; glints = 0; return;
                case Masterwork: drop = 0.06f; steps = 3; glints = 2; return;
                case Legendary: drop = 0.075f; steps = 3; glints = 3; return;
                default: drop = 0f; steps = 0; glints = 0; return;
            }
        }

        /// <summary>A point of the drawing (u across, v up, 0..1 of the texture) as it lies on the wall's plane: s along the wall, t up it,
        /// for the mark MarkPieces would lay with the same arguments. Lets a glint or a head be put on the paint, not beside it.</summary>
        public static void MarkPoint(int face, float crease, float sideW, float width, float height, float slide, float slope, float lift, bool flip, float u, float v, out float s, out float t)
        {
            float halfW = width / 2f;
            float room = Math.Abs(slope) * halfW;
            float top = ClimbMax(face, crease, sideW);
            float hh = Math.Min(height, top - FootOf(face) - 2f * room);
            float tc = MarkCenterT(face, crease, sideW, width, height, slope, lift);
            float c0 = flip ? 1f - u : u;
            s = slide + (c0 - 0.5f) * width;
            t = tc + (v - 0.5f) * hh + slope * (s - slide);
        }

        /// <summary>Where shine glints go on a drawing: cells of an alpha grid (cols x rows, row 0 at the bottom, values 0..1) that are solid
        /// paint with open wall right above them, the top edges of letters where a writer puts his highlights. Spread across the width, picked
        /// by seed; fewer than `n` if the drawing has fewer edges. Each point is (u, v) at the cell's middle.</summary>
        public static List<float[]> ShinePoints(float[] alpha, int cols, int rows, int n, int seed)
        {
            var found = new List<float[]>();
            if (n <= 0 || alpha == null || alpha.Length < cols * rows) return found;
            uint h = (uint)seed * 2654435761u + 977u;
            for (int band = 0; band < n; band++)
            {
                int c0 = cols * band / n, c1 = cols * (band + 1) / n;
                var candidates = new List<int>();
                for (int c = Math.Max(c0, 1); c < Math.Min(c1, cols - 1); c++)
                {
                    for (int r = rows / 3; r < rows - 2; r++)
                    {
                        float here = alpha[r * cols + c];
                        float below = alpha[(r - 1) * cols + c];
                        float left = alpha[r * cols + c - 1], right = alpha[r * cols + c + 1];
                        float above = alpha[(r + 2) * cols + c];
                        if (here > 0.6f && below > 0.6f && left > 0.45f && right > 0.45f && above < 0.25f) candidates.Add(r * cols + c);
                    }
                }
                if (candidates.Count == 0) continue;
                h = h * 2654435761u + 40503u;
                int pick = candidates[(int)((h >> 8) % (uint)candidates.Count)];
                found.Add(new[] { (pick % cols + 0.5f) / cols, (pick / cols + 0.5f) / rows });
            }
            return found;
        }

        // ---------------------------------------------------------------- weather

        /// <summary>Days a mark lasts on its wall before it has weathered away. Live, pass 12: Ashgate's walls reached their caps on day 11 and
        /// nobody painted again for the next three and a half days, because nothing but the player or an answer ever took our own marks down.
        /// Paint weathers: out in the rain twice as fast, paper posters fastest, a gouge slowest, a good writer's paint longer than a beginner's.
        /// The owner's later Luminous Pigments make a mark permanent (Filth_Mark.permanent), so ordinary paint isn't. Each mark +-25% by id.</summary>
        public static float WeatherDays(GraffitiForm form, int craft, bool outdoors, int id)
        {
            float days = outdoors ? 22f : 44f;
            if (form == GraffitiForm.Paste) days *= 0.5f;
            else if (form == GraffitiForm.Stencil) days *= 1.3f;
            else if (form == GraffitiForm.Scrawl) days *= 0.8f;
            days *= craft <= Awful ? 0.75f : craft == Poor ? 0.85f : craft == Normal ? 1f : craft == Good ? 1.1f : craft == Excellent ? 1.2f : 1.35f;
            uint h = (uint)id * 2246822519u + 3266489917u;
            return days * (0.75f + 0.5f * ((h >> 9) & 1023) / 1023f);
        }

        /// <summary>How far gone a mark is, 0 fresh to 1 gone: nothing shows for the first 60% of its life, then it fades steadily.</summary>
        public static float WeatherFade(float ageDays, float lifeDays)
        {
            if (lifeDays <= 0f) return 0f;
            if (ageDays >= lifeDays) return 1f;
            float f = (ageDays / lifeDays - 0.6f) / 0.4f;
            return f < 0f ? 0f : (f > 1f ? 1f : f);
        }

        /// <summary>The fade as a few steps, so a mark's mesh is rebuilt a handful of times in its life, not every check.</summary>
        public static int WeatherStep(float fade) { return fade <= 0f ? 0 : (int)Math.Ceiling(fade * 4f); }

        /// <summary>The muddy brown a cheap, overmixed paint goes.</summary>
        public static readonly RM_Rgb Mud = new RM_Rgb(0.36f, 0.30f, 0.24f);

        // ---------------------------------------------------------------- visitors

        /// <summary>A visit, for goodwill: one faction's party on the map within this long of its first read is one visit.</summary>
        public const int VisitTicks = 3 * 60000;
        /// <summary>Most goodwill one visit can lose or gain off the walls.</summary>
        public const int VisitLossCap = 12, VisitGainCap = 3;

        /// <summary>What a visitor's read may still move, given what this visit has already moved: the delta clipped to the caps.</summary>
        public static int VisitCharge(int delta, int lostSoFar, int gainedSoFar)
        {
            if (delta < 0) return -Math.Min(-delta, Math.Max(0, VisitLossCap - lostSoFar));
            if (delta > 0) return Math.Min(delta, Math.Max(0, VisitGainCap - gainedSoFar));
            return 0;
        }

        private static float Clamp(float v, float lo, float hi) { return v < lo ? lo : (v > hi ? hi : v); }

        /// <summary>Is this reaction said out loud, so the player's told? The ones that start something between people.</summary>
        public static bool Announces(RM_Reaction reaction)
        {
            return reaction == RM_Reaction.Humiliated || reaction == RM_Reaction.Honored || reaction == RM_Reaction.Mourning || reaction == RM_Reaction.Jealous || reaction == RM_Reaction.WorkDestroyed;
        }

        /// <summary>Stage of the colony's unease at enemy marks standing on its walls: none, then -1, -2, -4 by how many.</summary>
        public static int TerritoryStage(int standing) { return standing <= 0 ? -1 : (standing <= 2 ? 0 : (standing <= 5 ? 1 : 2)); }

        /// <summary>A crossed-out mark has lost its power: only its maker still cares.</summary>
        public static bool StillSpeaks(bool defaced, bool viewerIsMaker) { return !defaced || viewerIsMaker; }

        /// <summary>A visitor reads a mark on a host's wall: the faction's goodwill moves by this much. The named insult is the lever the player pulls on purpose.</summary>
        public static int GoodwillOf(RM_Meaning meaning, bool namesViewersFaction, bool isTaunt, bool sameIdeo)
        {
            // An insult is about the faction it names: live pass 13, a Berro Pact visitor lost goodwill over the insult to Hatlencaora,
            // through the taunt rule below. Someone else's insult is no business of theirs.
            if (meaning == RM_Meaning.Insult) return namesViewersFaction ? -12 : 0;
            if (isTaunt) return -1;
            if (meaning == RM_Meaning.Devotion && sameIdeo) return 1;
            return 0;
        }

        /// <summary>A painter's own tag: the same drawing and pigment each time, from the pawn's id, so a wall shows whose hand is whose.</summary>
        public static int HandChoice(int id, int count, int salt)
        {
            if (count <= 0) return 0;
            uint h = ((uint)id + (uint)salt * 40503u) * 2654435761u;
            return (int)((h >> 11) % (uint)count);
        }
            // ════════════════════════ 0.2.3 (HanSolo review fixes): every decision the review found wrong, Verse-free so the fuzz reads it ════════════════════════

        /// <summary>F1: the room an "Any mark" order has, from what stands on the wall. `bareWithOwn` is GraffitiJobUtility.BareRoom (0 with a
        /// mark on the order's own cell and face, else twice the gap to the nearest neighbour's near edge plus 0.3, negative when a wide neighbour
        /// reaches over the order's cell); `bareBesideOwn` the same with the order's own cell left out; `widthOnOwnCell` the widest mark on the
        /// order's own cell, 0 with none. An order on an old mark goes over that one mark; never over a neighbour.</summary>
        public static float AnyOrderRoom(float bareWithOwn, float bareBesideOwn, float widthOnOwnCell)
        {
            if (widthOnOwnCell > 0f) return Math.Min(widthOnOwnCell, Math.Max(0f, bareBesideOwn));
            return Math.Max(0f, bareWithOwn);
        }

        /// <summary>The room BareRoom gives beside a mark `cellsApart` away that is `width` wide (its own formula, for the fuzz).</summary>
        public static float BareRoomBeside(int cellsApart, float width)
        {
            return 2f * (Math.Abs(cellsApart) - width / 2f) + 0.3f;
        }

        /// <summary>C6: a named order `cellsApart` from a standing mark would paint over it (the order's mark `orderWidth` wide, the standing one
        /// `markWidth`), and the player must be refused because it is luminous. The order's own cell it goes over on purpose.</summary>
        public static bool OrderCoversLuminous(int cellsApart, float orderWidth, float markWidth, bool luminous)
        {
            return cellsApart != 0 && luminous && WallMarksOverlap(cellsApart, orderWidth / 2f, markWidth / 2f);
        }

        /// <summary>F2: which arrival mode prices a raid (IncidentWorker_Raid.AdjustedRaidPoints): the one the storyteller rolled, even when a lure
        /// turned the arrival into an edge walk-in or drop. True: price by the rolled mode.</summary>
        public static bool PriceByRolledMode(bool inRaidInfo, bool lured, bool askedIsLuredMode)
        {
            return inRaidInfo && lured && askedIsLuredMode;
        }

        /// <summary>P2-1: what a lure does to an arrival worker (by its type name). Keep: the worker uses a spawn centre, set it first; Skip: the
        /// worker overwrites the centre, so set it and skip the worker; SwapWalk / SwapDrop: no single centre, become an edge walk-in / drop.</summary>
        public const int LureNone = 0, LureKeep = 1, LureSkip = 2, LureSwapWalk = 3, LureSwapDrop = 4;
        public static int LureActionOf(string worker)
        {
            switch (worker)
            {
                case "PawnsArrivalModeWorker_EdgeWalkIn": case "PawnsArrivalModeWorker_EdgeDrop": return LureKeep;
                case "PawnsArrivalModeWorker_EdgeWalkInDarkness": return LureSkip;
                case "PawnsArrivalModeWorker_EmergeFromWater": return LureSwapWalk;
                case "PawnsArrivalModeWorker_EdgeWalkInGroups": case "PawnsArrivalModeWorker_EdgeWalkInDistributed": case "PawnsArrivalModeWorker_EdgeWalkInDistributedGroups": return LureSwapWalk;
                case "PawnsArrivalModeWorker_EdgeDropGroups": case "PawnsArrivalModeWorker_RandomDrop": case "PawnsArrivalModeWorker_CenterDrop": return LureSwapDrop;
                default: return LureNone;
            }
        }

        /// <summary>F3: a lure says it is one (inspect line, exit taggers keeping off it) only while lures are on; off, it is a plain raider mark.</summary>
        public static bool LureShown(bool luresOn, bool isLure)
        {
            return luresOn && isLure;
        }

        /// <summary>F4: a mark is permanent now: painted permanent, and if that was luminous pigment, only while the luminous switch is on.</summary>
        public static bool PermanentNow(bool permanent, bool luminous, bool luminousOn)
        {
            return permanent && (!luminous || luminousOn);
        }

        /// <summary>F5: a visitor reading an insult to its faction is remembered, the switch on, whether or not the faction read it before.</summary>
        public static bool RemembersAtRead(bool memoryOn, bool insultToThem, bool defaced, bool playerMade, bool firstRead)
        {
            return memoryOn && insultToThem && !defaced && playerMade;
        }

        /// <summary>F6: what a mural means to a viewer: beauty (moving them) only if it was made at least Normal; a poor or awful one means nothing.</summary>
        public static RM_Meaning MuralMeaning(bool hasCraft, int craft)
        {
            return !hasCraft || craft >= Normal ? RM_Meaning.Beauty : RM_Meaning.None;
        }

        /// <summary>P2-2: a reply in paint is a mockery, so it waits on the same cooldown. 0 paint it, 1 cross the mark out instead, 2 let it go.</summary>
        public const int ReplyPaint = 0, ReplyDeface = 1, ReplySettle = 2;
        public static int ReplyNow(bool mockeryDue, bool markStanding, bool mayClean)
        {
            return mockeryDue ? ReplyPaint : (markStanding && mayClean ? ReplyDeface : ReplySettle);
        }

        /// <summary>C2: a grudge's scrub or cross-out is cleaning work: never for a pawn who can't clean or whose Cleaning is set to 0.</summary>
        public static bool GrudgeCleanAllowed(bool cleaningDisabled, bool hasWorkSettings, bool cleaningActive)
        {
            return !cleaningDisabled && (!hasWorkSettings || cleaningActive);
        }

        /// <summary>Lead (bar 7): a leaving raid paints a lure only on a player's home map.</summary>
        public static bool LureMapAllowed(bool playerHome)
        {
            return playerHome;
        }

        /// <summary>Lead (bar 3): a grudge against a painter is dropped when they are gone for good or spawned on another map; carried or in
        /// a container (unspawned), they are still owed it.</summary>
        public static bool GrudgePainterGone(bool missing, bool dead, bool destroyed, bool spawned, bool sameMap)
        {
            return missing || dead || destroyed || (spawned && !sameMap);
        }

        /// <summary>How many render queues each layer of a painted mark lies under its drawing. Equal queues leave the order to the engine, and
        /// every wall print lays a wall overlay one queue above its own paint, so the head (or the emblem) is two under.</summary>
        public const int HeadUnder = 2;

        /// <summary>A clumsy hand's first coat, and a skilled hand's block shadow: under the head.</summary>
        public const int CoatUnder = 3;

        /// <summary>The luminous aura: under everything else of the mark.</summary>
        public const int AuraUnder = 4;

        /// <summary>The widest mark that takes the small signature. 1.25 left out the faction insult and the sigils, 1.3 wide: a signature
        /// 0.83 wide lay over their lower half (seen live 2026-12-31).</summary>
        public const float SmallMark = 1.35f;

        /// <summary>C1: the painter's signature width on a mark this wide.</summary>
        public static float SignatureWidth(float markWidth)
        {
            // a tag, bubble, sigil or insult got a signature 0.64 of it, "nearly as big as the mark" (review C1): 0.4 there, the 0.2.2 size wider
            return markWidth <= SmallMark ? markWidth * 0.4f : Math.Min(markWidth * 0.64f, 0.85f);
        }

        /// <summary>C5: marks held off a wall that is being rebuilt. 0 keep holding, 1 put them back on the new wall, 2 they are lost.</summary>
        public const int HoldKeep = 0, HoldRestore = 1, HoldLost = 2;
        public const int RebuildGraceTicks = 60000;
        public static int HeldMarkFate(bool wallStands, bool rebuildStands, int heldTicks)
        {
            if (heldTicks > RebuildGraceTicks) return HoldLost;
            if (wallStands) return HoldRestore;
            return rebuildStands ? HoldKeep : HoldLost;
        }

        /// <summary>C4: the two raider switches, whose names must not both say "lure".</summary>
        public const string BreachSwitchLabel = "Raiders breach toward warning glyphs and taunt marks";
        public const string LureSwitchLabel = "Raiders paint lures";

        /// <summary>C3: the advice of the pressure letter: scrub or cross out lifts the push, but never claims a crossed-out lure stops drawing.</summary>
        public static string PressureAdvice(bool anyLure)
        {
            return " Once every mark of theirs is scrubbed away, crossed out, or weathered off the wall, the threat lifts."
                + (anyLure ? " A lure is different: crossing it out won't stop their next raid coming to it; scrub it or paint over it." : "");
        }
            // ════════════ 0.2.4: what a review of 0.2.3 found. Each rule carries its 0.2.3 decision under GRAFFITI_RED_023, so the v024 fuzz
        // family reads RED built with that symbol and GREEN without it. ════════════

        /// <summary>0.2.4 F1: the wall cells near a leaving raider where the owed lure fits: room for its narrowest fit and no lure within
        /// reach. Bare cells first, marked ones only when no bare cell fits. Before, the one cell picked for any mark was tried and, at a
        /// wall's end (room 1), the lure was dropped.</summary>
        public static List<int> LureCells(IList<float> rooms, IList<bool> marked, IList<bool> lureNear, float need)
        {
            var bare = new List<int>();
            var any = new List<int>();
#if GRAFFITI_RED_023
            int only = rooms.Count > 0 ? 0 : -1;     // 0.2.3: the finder's one cell, and nothing else
            if (only >= 0 && rooms[only] >= need && !lureNear[only]) bare.Add(only);
            return bare;
#else
            for (int i = 0; i < rooms.Count; i++)
            {
                if (lureNear[i] || rooms[i] < need) continue;
                (marked[i] ? any : bare).Add(i);
            }
            return bare.Count > 0 ? bare : any;
#endif
        }

        /// <summary>0.2.4 F2: a player's "crossed-out tag" order on a cell that holds a mark crosses that mark out (it stays, defaced, and a
        /// lure keeps drawing: owner 2026-11-07, "Crossing out a lure shouldn't stop it") instead of painting a new mark over it.</summary>
        public static bool CrossOutOrderActs(bool orderIsCrossOut, bool markThere)
        {
#if GRAFFITI_RED_023
            return false;
#else
            return orderIsCrossOut && markThere;
#endif
        }

        /// <summary>0.2.4 F3: a mark's worn share of its life after this look. While it is permanent it holds (0 if never reckoned), so a
        /// luminous mark whose switch goes off starts plain weathering from that moment; a permanent-painted mark never reckoned starts at 0,
        /// not at its whole age.</summary>
        public static float WearNow(bool permanentNow, bool permanentPaint, float wear, bool reckoned, float ageDays, float sinceDays, float life)
        {
            if (life <= 0f) return 0f;
#if GRAFFITI_RED_023
            if (permanentNow) return wear;     // 0.2.3: not kept while permanent
            if (wear < 0f || !reckoned) return ageDays / life;
            return wear + sinceDays / life;
#else
            bool fresh = wear < 0f || !reckoned;
            if (permanentNow) return fresh ? 0f : wear;
            if (fresh) return permanentPaint ? 0f : ageDays / life;
            return wear + sinceDays / life;
#endif
        }

        /// <summary>0.2.4 F4: a luminous order is worked only with the luminous switch on; off, it waits unpainted (before: painted plain by anyone).</summary>
        public static bool LuminousOrderWorked(bool switchOn, bool luminousOrder)
        {
#if GRAFFITI_RED_023
            return true;
#else
            return switchOn || !luminousOrder;
#endif
        }

        /// <summary>0.2.4 F5: nobody paints the player's mark about themselves (a self-mockery, a self-tribute).</summary>
        public static bool GiverOffersAbout(bool painterIsSubject)
        {
#if GRAFFITI_RED_023
            return true;
#else
            return !painterIsSubject;
#endif
        }

        /// <summary>0.2.4 F7: a raider's lure (lures on) is left by everything but the player's own order: the cleaning rounds, a clean room,
        /// a cleaning fit. Owner 2026-11-07: "totally cleaning it would [stop it]", the colony's choice, not its cleaners'.</summary>
        public static bool LureKept(bool playerOrder, bool luresOn, bool isLure)
        {
#if GRAFFITI_RED_023
            return false;
#else
            return !playerOrder && LureShown(luresOn, isLure);
#endif
        }

        /// <summary>0.2.4 F7: the ambient clean's protection with the lure: kept by LureKept whatever the own/devotional switch, else as before.</summary>
        public static bool ProtectsFromAutoClean(bool forced, bool settingOn, bool isMark, bool hasExt, bool flagged, bool ownFaction, bool devotional, bool luresOn, bool isLure)
        {
            if (isMark && hasExt && LureKept(forced, luresOn, isLure)) return true;
            return ProtectsFromAutoClean(forced, settingOn, isMark, hasExt, flagged, ownFaction, devotional);
        }

        /// <summary>0.2.4 F6 and F7: a grudge's answer, given who it is against and what it is about. A colonist doesn't walk out to confront
        /// a hostile painter: they scrub that painter's mark if it stands, else let it go. A lure is never scrubbed on a grudge (F7): it is crossed out.</summary>
        public static RM_Answer GrudgeAnswer(RM_Answer answer, bool againstHostile, bool markStanding, bool markKept)
        {
#if GRAFFITI_RED_023
            return answer;
#else
            if (againstHostile && answer == RM_Answer.Confront) answer = markStanding ? RM_Answer.Scrub : RM_Answer.None;
            if (answer == RM_Answer.Scrub && markKept) answer = RM_Answer.Deface;
            return answer;
#endif
        }

        /// <summary>0.2.4 F9: a mark is in its painter's own hand (the same picture and colour each time) only if it is a signature tag: a Tag
        /// form drawn in pigment. A mockery, tribute, memorial or cross-out is a picture of its own, chosen as any mark's is.</summary>
        public static bool HandSigned(bool formIsTag, bool pigmented)
        {
#if GRAFFITI_RED_023
            return formIsTag;
#else
            return formIsTag && pigmented;
#endif
        }

        /// <summary>0.2.4 F10: the pressure letter speaks of a lure only while lures are on (LureShown).</summary>
        public static string PressureAdviceFor(bool luresOn, bool anyLure)
        {
#if GRAFFITI_RED_023
            return PressureAdvice(anyLure);
#else
            return PressureAdvice(LureShown(luresOn, anyLure));
#endif
        }
            // ════════════════════════ 0.3.0: the blood lure (the owner's lure design, 2026-12-18, and its addendum on mild words) ════════════════════════
        // A raider's lure is written in the blood of the band's victims. It is a trade-off, not a beacon: scrubbing it off costs the cleaner
        // (kind and squeamish hands most, a psychopath or a bloodlust hand nothing); leaving it makes that band's raids more likely and draws
        // them to that wall. The blood weathers over days, faster in rain; its pull fades with it. Painting the colony's own mark over it ends it
        // with no trauma, but the band may take its claim answered as a grudge. Player-facing words never carry a number (LureLookWords).

        /// <summary>Days a lure's blood lasts in dry weather, from fresh to gone.</summary>
        public const float LureBloodDays = 10f;

        /// <summary>How many times faster the blood goes now: 1 dry or under a roof; rain washes it (up to 4x at full rain); a harsh rain
        /// (black or acid) half as fast again.</summary>
        public static float LureRainMult(float rainRate, bool harsh, bool roofed)
        {
            if (roofed || !(rainRate > 0f)) return 1f;
            float r = rainRate > 1f ? 1f : rainRate;
            float m = 1f + 3f * r;
            return harsh ? m * 1.5f : m;
        }

        /// <summary>The blood left after this many days at this rate, 0..1. NaN or a negative span changes nothing.</summary>
        public static float LureBloodAfter(float blood, float days, float mult)
        {
            if (!(blood > 0f)) return 0f;
            if (blood > 1f) blood = 1f;
            if (!(days > 0f) || !(mult > 0f)) return blood;
            float b = blood - days * mult / LureBloodDays;
            return b > 0f ? b : 0f;
        }

        /// <summary>A lure counts as going fast for this long after rain last washed it.</summary>
        public const int LureRapidTicks = 30000;

        /// <summary>How a colonist would judge the blood by eye: 0 fresh and dark, 1 still plain, 2 fading, 3 fading rapidly (washed lately),
        /// 4 barely visible.</summary>
        public static int LureLook(float blood, bool washedLately)
        {
            if (!(blood >= 0.2f)) return 4;
            if (blood >= 0.75f) return 0;
            if (washedLately) return 3;
            return blood >= 0.45f ? 1 : 2;
        }

        public static readonly string[] LureLookWords = { "fresh and dark", "still plain to see", "seems to be fading", "seems to be fading rapidly", "barely visible now" };

        /// <summary>The band's claim, as a colonist would read it off the wall. No number, no countdown.</summary>
        public static string LureClaimWords(float blood)
        {
            if (blood >= 0.45f) return "The band seems to have marked this place as their prey.";
            if (blood >= 0.2f) return "The band's claim on this place seems to be wearing thin.";
            return "Their claim on this place is barely there any more.";
        }

        /// <summary>The mood a colonist takes for scrubbing the blood off: -1 none, 0 the plain memory, 1 the heavy one. A psychopath or a
        /// bloodlust hand takes none; a kind or squeamish hand the heavy one. Blood barely visible any more spares the plain hand and eases
        /// the heavy one.</summary>
        public static int ScrubTraumaStage(bool unmoved, bool sensitive, float blood)
        {
            if (unmoved) return -1;
            bool faint = !(blood >= 0.2f);
            if (sensitive) return faint ? 0 : 1;
            return faint ? -1 : 0;
        }

        /// <summary>When a raid's band is left for the storyteller to pick, the chance a lure's band is picked, by its blood.</summary>
        public static float LureBandPickChance(bool luresOn, float blood)
        {
            if (!luresOn || !(blood > 0f)) return 0f;
            return 0.6f * (blood > 1f ? 1f : blood);
        }

        /// <summary>The chance, checked once a day, that a lure's band comes back of its own accord, by its blood.</summary>
        public const float LureRaidChanceMax = 0.25f;
        public static float LureRaidChancePerDay(bool luresOn, bool bigThreatsAllowed, float blood)
        {
            if (!luresOn || !bigThreatsAllowed || !(blood > 0f)) return 0f;
            return LureRaidChanceMax * (blood > 1f ? 1f : blood);
        }

        /// <summary>A lure's own call on its band waits this many days after the last raid it brought, or its band's last raid here.</summary>
        public const float LureRaidGapDays = 4f;
        public static bool LureRaidMayCome(float daysSinceBandRaid)
        {
            return !(daysSinceBandRaid < LureRaidGapDays);
        }

        /// <summary>Painting the colony's mark over a lure: the band takes the claim answered as a grudge on this roll (goodwill LurePaintOverGoodwill).</summary>
        public const float LurePaintOverGrudgeChance = 0.5f;
        public const int LurePaintOverGoodwill = -10;

        /// <summary>A band with a grudge over its answered claim comes harder for this long: its raids on that map at LureGrudgeFactor.</summary>
        public const float LureGrudgeDays = 12f;
        public const float LureGrudgeFactor = 1.25f;
        public static float LureGrudgePoints(float points, bool luresOn, bool grudgeActive)
        {
            if (!luresOn || !grudgeActive || float.IsNaN(points) || float.IsInfinity(points) || points <= 0f) return points;
            return points * LureGrudgeFactor;
        }
        public static bool LurePaintOverGrudge(bool luresOn, bool byColonist, bool bandHostile, float roll)
        {
            return luresOn && byColonist && bandHostile && roll < LurePaintOverGrudgeChance;
        }
            // ════════════ 0.3.1: what a review of 0.3.0 found (inbox 20261219T030002Z_findings_review_030.md) ════════════

        /// <summary>0.3.1 (R2): the step a blood lure is drawn at, 0 fresh to 4 nearly gone, graded with the words a colonist reads
        /// (LureLook): step 0 is "fresh and dark", steps 3 and 4 are "barely visible now". Before, the paint weathering step drew it,
        /// and blood the words called barely visible was still plain to see.</summary>
        public static int LureStep(float blood)
        {
            if (!(blood >= 0.1f)) return 4;
            if (blood < 0.2f) return 3;
            if (blood < 0.45f) return 2;
            if (blood < 0.75f) return 1;
            return 0;
        }

        /// <summary>0.3.1 (R1, R2): how solid a blood lure is drawn at its step, never quite gone while it stands.</summary>
        public static readonly float[] LureInkAlpha = { 1f, 0.8f, 0.55f, 0.32f, 0.18f };
        public static float LureAlpha(int step) { return LureInkAlpha[step < 0 ? 0 : (step > 4 ? 4 : step)]; }

        /// <summary>0.3.1 (R1): the tint over a blood lure's whole picture: blood red going to dried brown with its step. Its pale parts
        /// read as blood, not paint; no paint colour is added (no sign-off, no pigment).</summary>
        public static RM_Rgb LureInk(int step)
        {
            float t = (step < 0 ? 0 : (step > 4 ? 4 : step)) / 4f;
            return new RM_Rgb(0.95f - 0.35f * t, 0.42f - 0.12f * t, 0.38f - 0.12f * t);
        }

        /// <summary>0.3.1 (R3): what one standing mark weighs in its faction's raid pressure: a paint mark all of it, a blood lure as much
        /// blood as is left (design point 3: its raid pressure fades with it). With lures off a lure is a plain mark.</summary>
        public static float MarkPressureWeight(bool lureShown, float blood)
        {
            if (!lureShown) return 1f;
            if (!(blood >= 0f)) return blood < 0f ? 1f : 0f;     // -1: not yet reckoned (fresh); NaN: nothing
            return blood > 1f ? 1f : blood;
        }

        /// <summary>0.3.1 (R3): the raid factor at a strength (the heaviest standing mark's weight): the push in full at 1, none at 0,
        /// in between in proportion.</summary>
        public static float PressureFactorAt(bool on, float strength, float push)
        {
            if (!on || !(strength > 0f)) return 1f;
            float full = PressureFactor(true, 1, push);
            return 1f + (full - 1f) * (strength > 1f ? 1f : strength);
        }

        /// <summary>0.3.1 (R4): a crossed-out mark no longer presses, but a crossed-out blood lure is still a claim (the owner's ruling):
        /// it presses until scrubbed, painted over or weathered away, as its letter says.</summary>
        public static bool PressureStands(bool defaced, bool lureShown) { return !defaced || lureShown; }

        /// <summary>0.3.1 (R4): the pressure letter speaks only when it says something the lure letter has not: no letter or message when
        /// the same departure's lure letter just went out, or when every mark of theirs is a lure (its own letter said they will come back).</summary>
        public static bool PressureNoticeDue(bool luresOn, bool letteredLately, bool allLures)
        {
            return !(LureShown(luresOn, allLures) || (luresOn && letteredLately));
        }

        /// <summary>0.3.1 (R4): the pressure letter in mild words: no number, no countdown, and advice that agrees with the lure's own.</summary>
        public static string PressureLetterText(string faction, bool oneMark, bool sooner, bool lureAmong)
        {
            return faction + " left " + (oneMark ? "its mark" : "their marks") + " on the walls, a promise to come back. "
                + (sooner ? "So long as any mark of theirs remains, they will not wait long before returning." : "If their claim is left standing, they will arrive in greater force.")
                + (lureAmong
                    ? " Their painted marks lose their hold once scrubbed or crossed out. A mark in blood is less obliging. Crossing it out changes nothing, and it holds until it is scrubbed, painted over, or weathered away."
                    : " Once every mark of theirs is scrubbed away, crossed out, or weathered off the wall, the threat lifts.");
        }

        // ════════════ 0.3.2: what a review of 0.3.1 found (inbox 20261219T043020Z_findings_review_031.md) ════════════

        /// <summary>0.3.2 (N3): the chance a lure draws its band's raid to its wall, by its blood: a fresh lure always, a ghost of blood
        /// hardly ever (design point 3: its pull fades with it). -1 (not yet reckoned) is fresh; NaN is nothing.</summary>
        public static float LureDrawChance(bool luresOn, float blood)
        {
            if (!luresOn) return 0f;
            if (blood < 0f) return 1f;
            if (!(blood > 0f)) return 0f;
            return blood > 1f ? 1f : blood;
        }

        /// <summary>0.3.2 (N3): does this lure draw this raid, on this roll (one roll per raid and lure, so every hook of one raid agrees)?</summary>
        public static bool LureDrawsNow(bool luresOn, bool markOnWall, bool crossedOut, bool sameFaction, float blood, float roll)
        {
            return LureDraws(luresOn, markOnWall, crossedOut, sameFaction) && roll < LureDrawChance(luresOn, blood);
        }

        /// <summary>0.3.2 (N1): "Took our wall back" for answering an enemy's mark, but not for scrubbing or crossing out a blood lure: that
        /// is a grim chore with its own memory (painting over a lure goes by another path and is not touched).</summary>
        public static bool ReclaimedFor(bool enemyMark, bool lureShown) { return enemyMark && !lureShown; }

        /// <summary>0.3.2 (N1): the scrub warning on a lure's inspect line, graded as ScrubTraumaStage grades the cost: faint blood spares
        /// a plain hand and troubles only the softer-hearted.</summary>
        public static string LureScrubWarning(float blood)
        {
            if (blood >= 0.2f) return "Whoever scrubs it off will be troubled by it.";
            return "Scrubbing it off now would trouble only the softer-hearted.";
        }

        /// <summary>0.3.2 (N2): a blood lure's beauty, whoever smeared it: never beautiful, ugliest fresh, still ugly as it dries.
        /// By its drawn step (LureStep): -6 fresh (the awful craft value) to -2 barely visible.</summary>
        public static readonly float[] LureBeautyByStep = { -6f, -5f, -4f, -3f, -2f };
        public static float LureBeauty(int step) { return LureBeautyByStep[step < 0 ? 0 : (step > 4 ? 4 : step)]; }

        /// <summary>0.3.2 (observation): whose blood the letter guesses at. Nobody of ours fell: nobody can say. One or two: "It may be X's"
        /// (or Y's). More: the first two and "or another of ours". No number.</summary>
        public static string LureWhoseBlood(IList<string> fallen)
        {
            int n = fallen == null ? 0 : fallen.Count;
            if (n == 0) return "Whose blood, nobody can say.";
            if (n == 1) return "It may be " + fallen[0] + "'s.";
            if (n == 2) return "It may be " + fallen[0] + "'s, or " + fallen[1] + "'s.";
            return "It may be " + fallen[0] + "'s, or " + fallen[1] + "'s, or that of another of the household.";
        }

        /// <summary>0.3.2 (observation): a colonist whose body lies on the map counts as fallen to this raid if they died within this long.</summary>
        public const int LureFallenTicks = 60000;
        /// <summary>0.3.3 (F4): ...and only if the last harm they took was this band's (they killed or downed them). A colonist dead of
        /// disease, an animal or another band is not offered as the blood's source.</summary>
        public static bool FallenToThisRaid(bool ours, bool humanlike, int ticksSinceDeath, bool lastHurtByThisBand)
        {
            return ours && humanlike && lastHurtByThisBand && ticksSinceDeath >= 0 && ticksSinceDeath <= LureFallenTicks;
        }

        /// <summary>0.3.3 (F2): which of a band's lures draws its raid, with ONE roll per raid. Of the lures that may draw (`eligible`, the
        /// LureDraws gates), the one with the strongest pull (LureDrawChance of its blood; ties to the later, i.e. newer, one) is the
        /// candidate, and the raid is drawn to it if `roll` comes in under that chance. So a wall of faint lures pulls no harder than its
        /// freshest one. -1 when none draws.</summary>
        public static int LureBandPick(bool luresOn, IList<bool> eligible, IList<float> bloods, float roll)
        {
            if (!luresOn || bloods == null) return -1;
            int best = -1;
            float bestChance = 0f;
            for (int i = 0; i < bloods.Count; i++)
            {
                if (eligible != null && i < eligible.Count && !eligible[i]) continue;
                float c = LureDrawChance(true, bloods[i]);
                if (c > 0f && c >= bestChance) { best = i; bestChance = c; }
            }
            return best >= 0 && roll < bestChance ? best : -1;
        }

        /// <summary>0.3.3 (F1): the craft thought (a fine piece / hideous paint) for reading a mark. Not for one's own, not when crossed out,
        /// and not for a blood lure while lures are on: a smear of blood is not judged as paint (its unease comes from the enemy-mark thoughts).</summary>
        public static bool CraftThoughtFor(bool hasCraft, bool own, bool defaced, bool lureShown)
        {
            return hasCraft && !own && !defaced && !lureShown;
        }

        /// <summary>0.3.3 (F1, cosmetic): the inspect word for a blood lure's beauty, in blood's terms; never kind.</summary>
        public static string LureBeautyWord(float beauty)
        {
            return beauty <= -5f ? "a smear of blood" : "a stain of old blood";
        }

        /// <summary>0.3.3 (F3): a lure's label. With lures off it is a raiders' mark like any other (bar 11: off is the 0.1.0 behaviour).</summary>
        public const string RaidersMarkLabel = "raiders' mark";
        public static string LureLabel(bool luresOn, bool isLure, string defLabel)
        {
            return isLure && !luresOn ? RaidersMarkLabel : defLabel;
        }
    
        // ════════ 0.3.4: what a review of 0.3.3 found (N1-N4) ════════

        /// <summary>0.3.4 (N1): the letter's first sentence. "as they left" only when the band truly turns to go (an exit or a flight);
        /// a band that turns to kidnap or steal sprays its lure while the fight goes on, so the letter does not say it left.</summary>
        public static string LureLetterOpening(string raider, string band, bool leaving)
        {
            return raider + " of " + band + " smeared a mark on the colony's wall in blood" + (leaving ? " as they left." : ".");
        }

        /// <summary>0.3.4 (N2): a lure's story head. Its label already says blood ("Raiders' blood lure"): then only the look follows;
        /// a label without the word (a modded or renamed def) keeps ", in blood".</summary>
        public static string LureStoryHead(string label, string look)
        {
            label = label ?? "";
            bool saysBlood = label.IndexOf("blood", System.StringComparison.OrdinalIgnoreCase) >= 0;
            // 0.3.6: two of the looks are verb phrases ("seems to be fading rapidly"); after a comma they had no subject. They hang on "that".
            if (LureLookIsVerb(look)) return label + (saysBlood ? " that " : ", in blood that ") + look;
            return label + (saysBlood ? ", " : ", in blood, ") + look;
        }

        /// <summary>0.3.6: is this look a verb phrase ("seems to be fading"), not an adjective ("fresh and dark")?</summary>
        public static bool LureLookIsVerb(string look) { return look != null && look.StartsWith("seems "); }

        /// <summary>0.3.6: the letter's sentence on the blood: "The blood is fresh and dark." or "The blood seems to be fading rapidly."
        /// (it read "The blood is seems to be fading" after rain).</summary>
        public static string LureBloodSentence(string look) { return "The blood " + (LureLookIsVerb(look) ? "" : "is ") + look + "."; }

        /// <summary>0.3.4 (N3): the wall's own card: a mark's story, one full stop, then its beauty. A story that already ends a sentence
        /// (a lure's scrub warning) is not given a second stop.</summary>
        public static string WallPaneLine(string story, string beautyPart)
        {
            story = (story ?? "").TrimEnd();
            while (story.EndsWith(".")) story = story.Substring(0, story.Length - 1);
            return story + ". " + beautyPart;
        }

        /// <summary>0.3.4 (N4): a colonist's last hurt counts as this band's for the whose-blood line only if it came within this long
        /// before the death. A wound weeks old does not name a band for a later death of illness.</summary>
        public const int LureHurtWindowTicks = 60000;
        public static bool HurtCountsForDeath(int hurtTick, int deathTick)
        {
            int d = deathTick - hurtTick;
            return d >= 0 && d <= LureHurtWindowTicks;
        }

        // ──────────── 0.3.5: the owner's fix pass on review 034 ────────────

        /// <summary>0.3.5 (F1): which of the marks a cross-out order's drawing would lie on it strikes (index, -1 with none): a lure first (the
        /// claim the player sees and means), then the nearest to the order cell, then the widest. A cross-out order never paints over a mark.</summary>
        public static int CrossOutStrikes(IList<int> offsets, IList<float> widths, IList<bool> lures) { return CrossOutStrikes(offsets, widths, lures, null); }

        /// <summary>0.3.9 (code lead 3 of review 038): a mark already crossed out is struck only if nothing else lies under the cross-out:
        /// an uncrossed mark first, then as before. So "already crossed out" is said only when every mark the order touches is.</summary>
        public static int CrossOutStrikes(IList<int> offsets, IList<float> widths, IList<bool> lures, IList<bool> crossed)
        {
            int best = -1;
            for (int i = 0; i < offsets.Count; i++)
            {
                if (best < 0) { best = i; continue; }
                if (crossed != null && crossed[i] != crossed[best]) { if (!crossed[i]) best = i; continue; }
                if (lures[i] != lures[best]) { if (lures[i]) best = i; continue; }
                if (offsets[i] != offsets[best]) { if (offsets[i] < offsets[best]) best = i; continue; }
                if (widths[i] > widths[best]) best = i;
            }
            return best;
        }

        /// <summary>0.3.5 (F2): a lure the band owes (its roll said yes at the turn, but no raider stood within reach of a colony wall) stays owed
        /// while its lord still has raiders on the map, at most this long; the first raider to pass within reach of a wall sprays it.</summary>
        public const int LureOwedTicks = 30000;
        public static bool LureStillOwed(bool luresOn, bool lordOnMap, int ticksSinceTurn, int lureStandingOfFaction)
        {
            return luresOn && lordOnMap && ticksSinceTurn >= 0 && ticksSinceTurn <= LureOwedTicks && lureStandingOfFaction <= 0;
        }

        /// <summary>0.3.5 (owner, question 7: "Always come to the lure"): a raid a lure's own daily call brought makes for that lure, with no
        /// second roll, if the lure still stands (crossed out or not: crossing out never stops it) and the raid comes within its window.</summary>
        public const int LureCallWindowTicks = 2 * 60000 + 6 * 2500;
        public static bool CalledRaidMakesForLure(bool luresOn, bool lureStands, bool sameFaction, int ticksSinceCall)
        {
            return luresOn && lureStands && sameFaction && ticksSinceCall >= 0 && ticksSinceCall <= LureCallWindowTicks;
        }

        /// <summary>0.3.5 (owner, question 8: "15 under the old level"): the remembered insult holds goodwill MemoryColdDrop under where it stood
        /// before the insult was read, so the one-time charge and the ceiling together sting by that much, not twice. A memory from before
        /// 0.3.5 (no level kept: NoLevelKept) is measured from the level now.</summary>
        public const int NoLevelKept = -9999;

        /// <summary>0.3.7 (review 036 R1, bar 6: "it eases when the insult goes"): an insult the faction remembers takes nothing from the
        /// base goodwill at the read; the whole sting is the ceiling, which eases off when the insult goes, so the number in the Factions
        /// tab comes back. With memory off (or a faction that cannot remember) the read charges once, as in 0.1.0.</summary>
        public static int ReadChargeOf(bool remembered, int delta) { return remembered && delta < 0 ? 0 : delta; }

        /// <summary>0.3.7: a memory made by 0.3.5 or 0.3.6 took its one-time charge off the base as well. What to give back to the base, once,
        /// so that memory too eases in view: what the base lost since the read, at most the cold drop, nothing for a base that did not fall.</summary>
        public static int OldMemoryRefund(int levelBefore, int baseNow)
        {
            if (levelBefore == NoLevelKept) return 0;
            int lost = levelBefore - baseNow;
            return lost <= 0 ? 0 : (lost > MemoryColdDrop ? MemoryColdDrop : lost);
        }
        /// <summary>0.3.9 (review 038 Q1): the level the ceiling is measured from is the level before the insult, or the base now if that
        /// has risen above it since. Goodwill earned while the insult stands shows (always held the drop under what they would feel
        /// without it), so what is held is never more than the drop and the number cannot jump when the memory ends or is switched off.
        /// A base that fell since is not held a second time: the ceiling stays the drop under the level before (question 8).</summary>
        public static int MemoryCeilingFrom(int levelBefore, int levelNow) { return levelBefore == NoLevelKept || levelNow > levelBefore ? levelNow : levelBefore; }

        // ──────────── 0.3.8: the steward's fix pass on review 037 ────────────

        /// <summary>0.3.8 (review 037 N1): what the remembered insult really holds off this faction's goodwill now: the base less the
        /// ceiling. Less than the drop for a faction near hostility (the ceiling never goes under -70), nothing at or under -70.</summary>
        public static int MemoryHeldNow(int levelBefore, int baseNow, int drop)
        {
            if (drop <= 0) return 0;
            int held = baseNow - MemoryMaxGoodwill(MemoryCeilingFrom(levelBefore, baseNow), drop);
            return held < 0 ? 0 : held;
        }

        /// <summary>0.3.8 (N1): the "An insult remembered" letter, written from the amount really held.</summary>
        public static string MemoryLetterText(string faction, int held)
        {
            string head = faction + " will remember the insult painted on these walls. ";
            if (held <= 0)
                return head + "They are already too cold for this to cost more: it takes nothing off their goodwill now. An insult alone will not turn them hostile. While the mark stands, their goodwill cannot rise (the Factions tab says why). Once the paint is cleaned off, struck through, or lost to the weather, they will let the slight go over "
                    + MemoryEaseDays + " days.";
            return head + "While it stands, they will keep their distance. Their standing is held " + held + " lower, as recorded in the Factions tab"
                + (held < MemoryColdDrop ? ". They go no colder, for an insult alone never turns a faction hostile" : "")
                + ". Once the insult is scrubbed, crossed out or weathered away, their goodwill returns over " + MemoryEaseDays + " days.";
        }

        /// <summary>0.3.8 (N1): the message when the last insult to a remembering faction goes. No comeback is promised when nothing was held.</summary>
        public static string MemoryEaseText(string faction, int held)
        {
            string head = "The insult to " + faction + " is off our walls. ";
            return held > 0
                ? head + "Their coldness will ease over the next " + MemoryEaseDays + " days: watch their goodwill come back."
                : head + "It was holding nothing off their goodwill; they let it go over the next " + MemoryEaseDays + " days.";
        }

        /// <summary>0.3.8 (N5): "Factions remember insults" switched off while an insult stands remembered: the setting's promise is "a
        /// visit costs goodwill once". A 0.3.7 memory charged nothing at its read, so what it holds is charged to the base once (never more
        /// than the cold drop); a memory whose read was charged already (0.3.6 or before), or whose insult is gone, is let go free.</summary>
        public static int MemoryOffCharge(bool noBaseCharge, bool insultStands, int heldNow)
        {
            if (!noBaseCharge || !insultStands || heldNow <= 0) return 0;
            return heldNow > MemoryColdDrop ? MemoryColdDrop : heldNow;
        }

        /// <summary>0.3.8 (N5): the old memory's charge is given back only while the feature is on (off, the 0.1.0 rule stands: it cost once).</summary>
        public static bool OldRefundDue(bool on, bool noBaseCharge) { return on && !noBaseCharge; }

        public static string MemoryOffText(string faction, int charge)
        {
            return "Factions no longer remember insults (Mod Settings). The insult to " + faction + " still stands, so the " + charge
                + " goodwill it was holding is taken once, for good.";
        }

        /// <summary>0.3.8 (N4): a cross-out order struck a mark that is not centred on the order's cell. It went "beside the order" only if
        /// the order's cell lies outside that mark's span on the wall; a wide mark centred on a neighbour covers the order's cell.</summary>
        public static bool CrossOutWentBeside(int cellsApart, float struckWidth)
        {
            return Math.Abs(cellsApart) > struckWidth / 2f;
        }

        /// <summary>0.3.8 (N3, N4, lead 6): what the player is told when a cross-out order is done; null for nothing (the mark under the
        /// order was struck, as ordered).</summary>
        public static string CrossOutOrderText(string who, bool alreadyCrossed, bool beside, bool lure)
        {
            if (alreadyCrossed) return who + " found the mark at the cross-out order already crossed out: the order was dropped.";
            if (!beside) return null;
            return lure
                ? who + " crossed out the raiders' mark beside the order. Crossed out, it still draws them: scrub it or paint over it to end it."
                : who + " crossed out the mark beside the order: a cross-out goes on the mark it touches.";
        }
        public const string AlreadyCrossedRefusal = "The mark here is already crossed out.";

        /// <summary>0.3.8 (own check: fix037 R5 failed on a map whose nearest edge stretch could not reach the colony): the edge cell a lured
        /// raid arrives by is the nearest that can walk to the colony. Before, only the 40 nearest were asked, and those are one unbroken
        /// stretch of one edge: a cut-off pocket that long and the lure drew nothing, silently. Now a cell whose group (its region) has
        /// already failed is passed over without asking, so the asks reach along the whole edge. -1 with none, or after maxAsks asks.</summary>
        public const int LureEdgeAsks = 120;
        public static int NearestReachable(IList<long> distSq, IList<int> ties, IList<int> groups, Func<int, bool> reaches, int maxAsks)
        {
            var order = new List<int>(distSq.Count);
            for (int i = 0; i < distSq.Count; i++) order.Add(i);
            order.Sort((x, y) => distSq[x] != distSq[y] ? distSq[x].CompareTo(distSq[y]) : (ties[x] != ties[y] ? ties[x].CompareTo(ties[y]) : x.CompareTo(y)));
            var failed = new HashSet<int>();
            int asks = 0;
            foreach (int i in order)
            {
                int g = groups[i];
                if (g >= 0 && failed.Contains(g)) continue;
                if (asks++ >= maxAsks) break;
                if (reaches(i)) return i;
                if (g >= 0) failed.Add(g);
            }
            return -1;
        }
}
}
