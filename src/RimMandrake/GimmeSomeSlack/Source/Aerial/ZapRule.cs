// Verse-free (compiled by both RimMandrake_GimmeSomeSlack and SelfTest): shared body-aware zap rules and player
// messages for every live source in Gimme Some Slack 0.4.0 (bars zap_reads_the_body, zap_tells_the_player).
using System;

namespace RimMandrake.GimmeSomeSlack.Aerial
{
    /// <summary>Body classes read by the shared zap rule: humanoid, animal (split by body size), or mechanical
    /// (mechanoids and any future droid race with non-flesh / mechanical race flags).</summary>
    public enum ZapBodyKind { Humanoid = 0, Animal = 1, Mechanical = 2 }

    /// <summary>Outcome of a live-wire, shock-floor or electrified-liquid zap.</summary>
    public enum ZapOutcome
    {
        None = 0,
        KnockbackAndKnockout = 1,
        StaggerAndBurn = 2,
        EmpStun = 3,
        HeartAttackDeath = 4,
    }

    /// <summary>Concrete effects produced by one zap evaluation.</summary>
    public struct ZapDecision
    {
        public ZapOutcome Outcome;
        public bool Knockback;
        public bool Knockout;
        public bool FatalHeartAttack;
        public float BurnDamage;
        public int StunTicks;
        public bool EmpSparks;
        public bool ThrowsSparks;
        public bool PlaysCrack;
    }

    /// <summary>
    /// GSS 0.4.0 (bars zap_reads_the_body, zap_tells_the_player): one shared zap rule for fallen wires, sparking floor
    /// ends, dropped cords, shock floors and electrified liquid. Only the body decides the outcome; map and faction are
    /// deliberately not inputs so they can never change the result.
    /// </summary>
    public static class ZapRule
    {
        /// <summary>Animals at or above this RimWorld BodySize (e.g. elephant 4.0, thrumbo 4.0, rhinoceros 3.5) are too
        /// massive to knock out: they are staggered and lightly burned instead. Humans (1.0) and animals up to about a
        /// person's size or a bit larger (wolf 0.85, warg 1.0, muffalo 2.1, bear 2.15) are thrown back and knocked out.
        /// Derived from bar zap_reads_the_body ("person or an animal of about a person's size" vs "very large animal").</summary>
        public const double LargeAnimalBodySize = 2.5;

        /// <summary>Small crude electrical burn on flesh bodies (non-lethal on a healthy pawn). Derived from bar
        /// zap_reads_the_body and owner's 2026-10-08 ruling ("Death should be rare").</summary>
        public const float SmallBurnDamage = 4f;

        /// <summary>Brief stagger stun duration (ticks, 1.5 s) for very large animals.</summary>
        public const int LargeAnimalStaggerTicks = 90;

        /// <summary>EMP stun impulse for mechanical bodies (ticks, 2.5 s before vanilla EMP adaptation).</summary>
        public const int MechEmpStunTicks = 150;

        /// <summary>Classify a pawn's body from RimWorld RaceProps flags. Any mechanoid or non-flesh race (including
        /// future droid races) takes the mechanical row without special-casing mod defs.</summary>
        public static ZapBodyKind ClassifyBody(bool isFlesh, bool isHumanlike, bool isMechanoid)
        {
            if (isMechanoid || !isFlesh) return ZapBodyKind.Mechanical;
            return isHumanlike ? ZapBodyKind.Humanoid : ZapBodyKind.Animal;
        }

        /// <summary>Evaluate what a zap does to this body. Map and faction are not inputs and never alter the result.</summary>
        public static ZapDecision Evaluate(ZapBodyKind body, double bodySize, bool weakHeart, bool dead, bool alreadyOut)
        {
            if (dead || alreadyOut)
                return new ZapDecision { Outcome = ZapOutcome.None };

            if (body == ZapBodyKind.Mechanical)
            {
                return new ZapDecision
                {
                    Outcome = ZapOutcome.EmpStun,
                    StunTicks = MechEmpStunTicks,
                    EmpSparks = true,
                    ThrowsSparks = true,
                    PlaysCrack = true,
                };
            }

            if (weakHeart)
            {
                return new ZapDecision
                {
                    Outcome = ZapOutcome.HeartAttackDeath,
                    FatalHeartAttack = true,
                    ThrowsSparks = true,
                    PlaysCrack = true,
                };
            }

            if (body == ZapBodyKind.Animal && bodySize >= LargeAnimalBodySize)
            {
                return new ZapDecision
                {
                    Outcome = ZapOutcome.StaggerAndBurn,
                    StunTicks = LargeAnimalStaggerTicks,
                    BurnDamage = SmallBurnDamage,
                    ThrowsSparks = true,
                    PlaysCrack = true,
                };
            }

            return new ZapDecision
            {
                Outcome = ZapOutcome.KnockbackAndKnockout,
                Knockback = true,
                Knockout = true,
                BurnDamage = SmallBurnDamage,
                ThrowsSparks = true,
                PlaysCrack = true,
            };
        }

        /// <summary>A zap of the player's own pawn or animal sends a player message naming who, by what, and what it did.</summary>
        public static bool ShouldNotifyPlayer(bool isPlayerFaction, ZapOutcome outcome) =>
            isPlayerFaction && outcome != ZapOutcome.None;

        /// <summary>Format the player notification message for a zap outcome: always names victim, source, and outcome.</summary>
        public static string FormatMessage(string pawnName, string source, ZapOutcome outcome, string possessive = "their")
        {
            string who = string.IsNullOrEmpty(pawnName) ? "A pawn" : pawnName;
            string by = string.IsNullOrEmpty(source) ? "a live wire" : source;
            string poss = string.IsNullOrEmpty(possessive) ? "their" : possessive;
            switch (outcome)
            {
                case ZapOutcome.HeartAttackDeath:
                    return who + " touched " + by + ", and " + poss + " weak heart gave out.";
                case ZapOutcome.KnockbackAndKnockout:
                    return who + " was thrown back, lightly burned, and knocked out by " + by + ".";
                case ZapOutcome.StaggerAndBurn:
                    return who + " was staggered and lightly burned by " + by + ".";
                case ZapOutcome.EmpStun:
                    return who + " was EMP-stunned by " + by + ".";
                default:
                    return "";
            }
        }
    }
}
