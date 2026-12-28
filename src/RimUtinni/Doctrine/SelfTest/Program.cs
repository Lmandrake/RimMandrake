// The rule "only Jawas are crew; any other person aboard is a slave" (design: Peoples/CREW.md), decided offline.
// Run: python3 src/RimUtinni/Doctrine/selftest_crew_gate.py
using System;
using RimMandrake.Utinni.Doctrine;

internal static class Program
{
    private static int fails, checks;

    private static void Eq(object want, object got, string what)
    {
        checks++;
        if (!Equals(want, got)) { fails++; Console.WriteLine("FAIL " + what + ": want " + want + " got " + got); }
    }

    private static CrewPerson Wookiee() { return new CrewPerson { isPerson = true }; }
    private static CrewPerson Jawa() { return new CrewPerson { isPerson = true, isJawa = true }; }

    private static int Main()
    {
        // each way in, for a person of another people
        Eq(CrewAnswer.Refuse, CrewRule.Join(true, Wookiee(), CrewRoute.Recruit, true, true), "a prisoner is not recruited and stays a prisoner");
        Eq(CrewAnswer.Slave, CrewRule.Join(true, Wookiee(), CrewRoute.Quest, false, false), "a quest's person comes as a slave");
        Eq(CrewAnswer.Slave, CrewRule.Join(true, Wookiee(), CrewRoute.Quest, true, true), "a quest that turns a held prisoner into crew gives a slave");
        Eq(CrewAnswer.Slave, CrewRule.Join(true, Wookiee(), CrewRoute.Trade, false, true), "a bought person is a slave");
        Eq(CrewAnswer.Ask, CrewRule.Join(true, Wookiee(), CrewRoute.Other, false, true), "a fallen stranger who asks to stay: the player answers");
        Eq(CrewAnswer.Ask, CrewRule.Join(true, Wookiee(), CrewRoute.Recruit, false, true), "a wild man who is won over: the player answers");
        Eq(CrewAnswer.Slave, CrewRule.Join(true, Wookiee(), CrewRoute.Other, false, false), "a person who is on no map cannot wait for an answer: slave");
        Eq(CrewAnswer.Allow, CrewRule.Join(true, Wookiee(), CrewRoute.Enslaving, false, true), "the game's own enslaving is never stopped");

        foreach (CrewRoute r in Enum.GetValues(typeof(CrewRoute)))
            foreach (bool prisoner in new[] { false, true })
                foreach (bool onMap in new[] { false, true })
                {
                    string at = " by " + r + (prisoner ? ", prisoner" : "") + (onMap ? ", on a map" : "");
                    Eq(CrewAnswer.Allow, CrewRule.Join(true, Jawa(), r, prisoner, onMap), "a Jawa joins" + at);
                    Eq(CrewAnswer.Allow, CrewRule.Join(false, Wookiee(), r, prisoner, onMap), "rule off: the base game's joining" + at);
                    Eq(CrewAnswer.Allow, CrewRule.Join(true, new CrewPerson(), r, prisoner, onMap), "a droid, a beast or a machine is no person" + at);
                    Eq(CrewAnswer.Allow, CrewRule.Join(true, new CrewPerson { isPerson = true, isVisitor = true }, r, prisoner, onMap), "a quest's lodger is a guest, not crew" + at);
                    Eq(CrewAnswer.Allow, CrewRule.Join(true, new CrewPerson { isPerson = true, isCrew = true }, r, prisoner, onMap), "one who is crew already stays crew" + at);
                    Eq(CrewAnswer.Allow, CrewRule.Join(true, new CrewPerson { isPerson = true, isClanChild = true }, r, prisoner, onMap), "a child of the clan is crew" + at);
                    if (r != CrewRoute.Enslaving)
                        Eq(false, CrewRule.Join(true, Wookiee(), r, prisoner, onMap) == CrewAnswer.Allow, "no way in is open" + at);
                }

        // a lodger who becomes crew for good is no lodger any more
        var lodger = new CrewPerson { isPerson = true, isVisitor = true };
        Eq(CrewAnswer.Slave, CrewRule.JoinForGood(true, lodger, CrewRoute.Quest, false, true), "a refugee who asks to stay for good becomes a slave");
        Eq(CrewAnswer.Allow, CrewRule.JoinForGood(false, lodger, CrewRoute.Quest, false, true), "rule off: the refugee joins");

        // babies: no crew and no slave until they grow
        var baby = new CrewPerson { isPerson = true, isBaby = true };
        Eq(CrewAnswer.Allow, CrewRule.Join(true, baby, CrewRoute.Other, false, true), "a baby is taken in");
        Eq(CrewAnswer.Allow, CrewRule.JoinForGood(true, baby, CrewRoute.Quest, false, true), "a quest can hand over a baby without making it a slave");
        Eq(false, CrewRule.MayBeCrew(true, Wookiee()), "the same child, grown, is no crew");

        // people that the game makes straight into the clan
        Eq(true, CrewRule.MakeAsJawa(true, true, false, false), "a person made straight into the clan is made a Jawa");
        Eq(false, CrewRule.MakeAsJawa(false, true, false, false), "rule off: made as the base game makes them");
        Eq(false, CrewRule.MakeAsJawa(true, false, false, false), "a droid or a beast is not made a Jawa");
        Eq(false, CrewRule.MakeAsJawa(true, true, true, false), "a newborn keeps the blood of the parents");
        Eq(false, CrewRule.MakeAsJawa(true, true, false, true), "a maker that names the people is obeyed");

        // where the rule holds
        Eq(CrewRuleState.Holds, CrewRule.State(true, true, true, true), "campaign, switch on");
        Eq(CrewRuleState.SwitchedOff, CrewRule.State(false, true, true, true), "switch off");
        Eq(CrewRuleState.NoGame, CrewRule.State(true, false, true, true), "no game loaded");
        Eq(CrewRuleState.NotTheCampaign, CrewRule.State(true, true, false, true), "another scenario");
        Eq(CrewRuleState.NoJawas, CrewRule.State(true, true, true, false), "the Jawa people is not loaded");

        Console.WriteLine(fails == 0 ? "PASS " + checks + " checks" : "FAILED " + fails + " of " + checks);
        return fails == 0 ? 0 : 1;
    }
}
