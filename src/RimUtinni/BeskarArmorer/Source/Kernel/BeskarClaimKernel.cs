// The Mandalorian answer to stolen beskar: the pure rules, no Verse, so the selftest runs them with no game.
// The words behind it: design/truestore/factions.md, "The Blackstar Company".
using System;

namespace RimMandrake.Utinni.BeskarArmorer
{
    public enum ClaimPhase { Quiet, Asking, Attacking, Leaving }

    /// <summary>What the group does next. Even: they have what they came for, or nothing here is left to take, and they go.
    /// Lost: none of them stands on the map any more.</summary>
    public enum ClaimStep { Stay, Attack, Even, Lost }

    /// <summary>One look at the map. Beskar is counted by its mass (BeskarUtil.Mass), so a stack that is split or joined stays the same.</summary>
    public struct ClaimReading
    {
        public bool on, refused, shotAt, carrying;
        public int standing, held, laid, back, asked, ticksLeft;

        /// <summary>The clan had none of what the word named when they came: they ask who has it now.</summary>
        public bool asksWho, answered;
        public int clanStanding;
    }

    /// <summary>Why they attack: what the letter says.</summary>
    public enum ClaimCause { ClanShot, ClanRefused, AllGone, SomeGone, TimeOver }

    public static class BeskarClaimKernel
    {
        /// <summary>A quest lodger's hands are not the clan's (ClaimPieces.Exempt): sent out with a piece, the lodger would take it
        /// out of the claim.</summary>
        public static bool MayBeSent(bool exempt) { return !exempt; }

        /// <summary>The reason of an attack, in the order in which Decide finds it.</summary>
        public static ClaimCause Cause(ClaimReading r)
        {
            if (r.shotAt) return ClaimCause.ClanShot;
            if (r.refused) return ClaimCause.ClanRefused;
            if (r.held + r.laid + r.back < r.asked) return r.held + r.laid == 0 ? ClaimCause.AllGone : ClaimCause.SomeGone;
            return ClaimCause.TimeOver;
        }

        /// <summary>How long past their time they still wait while a Jawa is on the way with a piece.</summary>
        public const int CarryGraceTicks = 5000;

        /// <summary>All of them: the towns of the Blackstar times the Mandalorians of one town, and never fewer than the least. The
        /// wealth of the clan is not asked.</summary>
        public static int Full(int towns, int perTown, int least) { return Math.Max(Math.Max(1, least), Math.Max(0, towns) * Math.Max(0, perTown)); }

        /// <summary>The fallen are replaced: from none to all in the given days.</summary>
        public static float Refill(float ready, int full, int ticks, float days)
        {
            if (days <= 0f) return full;
            return Math.Min(full, Math.Max(0f, ready) + (float)((double)full * ticks / (days * 60000.0)));
        }

        /// <summary>Only a word brings them. held: the clan has a piece that they know of. unanswered: the word named a piece, and
        /// they have not been here about it. onTheWay: a piece that they know of is between two places, and they wait until it lands.</summary>
        public static bool MayCome(bool on, bool held, bool unanswered, bool onTheWay, int now, int notBefore, float ready)
        {
            return on && (held || (unanswered && !onTheWay)) && now >= notBefore && ready >= 1f;
        }

        /// <summary>What they ask for: a piece that the word named, or one that they see now. In a pack or a chest they do not see it.</summary>
        public static bool Known(bool named, bool open, bool inSight) { return named || (open && inSight); }

        /// <summary>A piece counts when the clan had it in hand once, or when it lies in the clan's store. A piece that fell there with
        /// its owner and that nobody touched does not, and what the Armorer forged for the clan never does.</summary>
        public static bool Held(bool forgedByHer, bool taken, bool inStore, bool fellHere) { return !forgedByHer && (taken || (inStore && !fellHere)); }

        public static ClaimStep Decide(ClaimPhase phase, ClaimReading r)
        {
            if (r.standing <= 0) return ClaimStep.Lost;
            if (phase == ClaimPhase.Attacking)
            {
                if (!r.on) return ClaimStep.Even;
                if (r.held + r.laid > 0) return ClaimStep.Stay;
                return r.asksWho && r.clanStanding > 0 ? ClaimStep.Stay : ClaimStep.Even;      // no metal to take: they fight the clan itself
            }
            if (phase != ClaimPhase.Asking) return ClaimStep.Stay;
            if (!r.on) return ClaimStep.Even;
            if (r.refused || r.shotAt) return ClaimStep.Attack;
            if (r.asksWho) return r.answered ? ClaimStep.Even : r.ticksLeft > 0 ? ClaimStep.Stay : ClaimStep.Attack;
            if (r.held + r.laid + r.back < r.asked) return ClaimStep.Attack;      // destroyed, smelted or sent away
            if (r.held == 0) return r.laid > 0 ? ClaimStep.Stay : ClaimStep.Even;
            if (r.ticksLeft > 0) return ClaimStep.Stay;
            return r.carrying && r.ticksLeft > -CarryGraceTicks ? ClaimStep.Stay : ClaimStep.Attack;
        }
    }
}
