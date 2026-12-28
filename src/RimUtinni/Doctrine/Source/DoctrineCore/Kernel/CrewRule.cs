namespace RimMandrake.Utinni.Doctrine
{
    /// <summary>What the rule needs to know about somebody who is about to join the clan.</summary>
    public struct CrewPerson
    {
        /// <summary>A person of flesh. False for a droid, a beast, a machine and the walking dead: the rule does not speak about them.</summary>
        public bool isPerson;
        public bool isJawa;
        /// <summary>A parent is a Jawa or is crew.</summary>
        public bool isClanChild;
        /// <summary>Crew already: a founder, or somebody who joined while the rule let them.</summary>
        public bool isCrew;
        /// <summary>The guest of a quest that still runs (a lodger, a freed captive who fights beside the clan for a day).</summary>
        public bool isVisitor;
        public bool isBaby;
    }

    /// <summary>The way by which a person comes.</summary>
    public enum CrewRoute
    {
        Other,
        /// <summary>The game's own recruiting (warden, taming of a wild man, a rescue).</summary>
        Recruit,
        /// <summary>A quest hands the person over.</summary>
        Quest,
        /// <summary>The player bought the person.</summary>
        Trade,
        /// <summary>The game is making the person a slave of the clan at this moment.</summary>
        Enslaving
    }

    public enum CrewAnswer
    {
        /// <summary>The base game goes on unchanged.</summary>
        Allow,
        /// <summary>The person comes aboard as a slave.</summary>
        Slave,
        /// <summary>The person waits, and a letter asks the player: take them as a slave, or send them on.</summary>
        Ask,
        /// <summary>Nothing changes: a prisoner stays a prisoner.</summary>
        Refuse
    }

    public enum CrewRuleState { Holds, SwitchedOff, NoGame, NotTheCampaign, NoJawas }

    /// <summary>
    /// Only Jawas are crew; any other person aboard is a slave (the design's CREW.md, bar 1). Pure decisions, no game
    /// types: SelfTest/ proves them offline.
    /// </summary>
    public static class CrewRule
    {
        public static CrewRuleState State(bool switchOn, bool gameRuns, bool campaign, bool jawasLoaded)
        {
            if (!switchOn) return CrewRuleState.SwitchedOff;
            if (!gameRuns) return CrewRuleState.NoGame;
            if (!campaign) return CrewRuleState.NotTheCampaign;
            return jawasLoaded ? CrewRuleState.Holds : CrewRuleState.NoJawas;
        }

        /// <summary>May this one live aboard as neither slave nor prisoner?</summary>
        public static bool MayBeCrew(bool ruleHolds, CrewPerson p)
        {
            return !ruleHolds || !p.isPerson || p.isJawa || p.isClanChild || p.isCrew || p.isVisitor || p.isBaby;
        }

        public static CrewAnswer Join(bool ruleHolds, CrewPerson p, CrewRoute route, bool isPrisoner, bool isOnMap)
        {
            if (route == CrewRoute.Enslaving || MayBeCrew(ruleHolds, p)) return CrewAnswer.Allow;
            if (route == CrewRoute.Quest || route == CrewRoute.Trade) return CrewAnswer.Slave;
            if (route == CrewRoute.Recruit && isPrisoner) return CrewAnswer.Refuse;
            return isOnMap ? CrewAnswer.Ask : CrewAnswer.Slave;
        }

        /// <summary>The game's recruiting makes a lodger crew for good, so the lodger's pass ends there.</summary>
        public static CrewAnswer JoinForGood(bool ruleHolds, CrewPerson p, CrewRoute route, bool isPrisoner, bool isOnMap)
        {
            p.isVisitor = false;
            return Join(ruleHolds, p, route, isPrisoner, isOnMap);
        }

        /// <summary>Somebody whom the game makes straight into the clan (the man in black, the new wanderers after a lost colony).</summary>
        public static bool MakeAsJawa(bool ruleHolds, bool humanBody, bool newborn, bool peopleIsNamed)
        {
            return ruleHolds && humanBody && !newborn && !peopleIsNamed;
        }
    }
}
