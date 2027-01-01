// BESKAR_ARMORER_QUEST_1 L3: offline proof of the kernel rules. Run: python3 src/RimMandrake/Utils/selftest_beskar_armorer.py
using System;
using System.Collections.Generic;

namespace RimMandrake.Utinni.BeskarArmorer.SelfTest
{
    internal static class Program
    {
        private static int fails, checks;
        private static void Eq(object want, object got, string what)
        {
            checks++;
            if (!Equals(want, got)) { fails++; Console.WriteLine("FAIL " + what + ": want " + want + " got " + got); }
        }
        private static KeyValuePair<bool, int> C(bool b, int n) { return new KeyValuePair<bool, int>(b, n); }

        private static ClaimStep Ask(int standing = 12, bool on = true, bool refused = false, bool shot = false, int held = 0, int laid = 0, int back = 0,
            int asked = 60, int left = 1000, bool carrying = false, ClaimPhase phase = ClaimPhase.Asking)
        {
            return BeskarClaimKernel.Decide(phase, new ClaimReading { on = on, standing = standing, refused = refused, shotAt = shot, held = held,
                laid = laid, back = back, asked = asked, ticksLeft = left, carrying = carrying });
        }

        private static ClaimStep Who(bool answered = false, bool refused = false, bool shot = false, int left = 1000, int clan = 3, ClaimPhase phase = ClaimPhase.Asking)
        {
            return BeskarClaimKernel.Decide(phase, new ClaimReading { on = true, standing = 12, asksWho = true, answered = answered, refused = refused,
                shotAt = shot, ticksLeft = left, clanStanding = clan });
        }

        /// <summary>The Mandalorian answer to stolen beskar: who comes, when, and what ends it.</summary>
        private static void Claim()
        {
            // how many: the towns of the Blackstar, never the wealth of the clan
            Eq(20, BeskarClaimKernel.Full(4, 5, 4), "four towns of five send twenty");
            Eq(5, BeskarClaimKernel.Full(1, 5, 4), "one town left sends five");
            Eq(4, BeskarClaimKernel.Full(0, 5, 4), "no town left: the few that have no town");
            Eq(6, BeskarClaimKernel.Full(1, 2, 6), "never fewer than the least");
            // new ones come after a defeat, and never more than all
            Eq(10f, BeskarClaimKernel.Refill(0f, 20, 450000, 15f), "half of fifteen days brings half back");
            Eq(20f, BeskarClaimKernel.Refill(15f, 20, 9000000, 15f), "never more than all");
            Eq(5f, BeskarClaimKernel.Refill(20f, 5, 60, 15f), "a lost town takes its own away");
            Eq(20f, BeskarClaimKernel.Refill(0f, 20, 1, 0f), "zero days: full at once");
            // when
            Eq(true, BeskarClaimKernel.MayCome(true, true, true, false, 100, 0, 20f), "the clan holds what the word named");
            Eq(false, BeskarClaimKernel.MayCome(true, false, false, false, 100, 0, 20f), "no word: nobody comes, whatever the clan holds");
            Eq(true, BeskarClaimKernel.MayCome(true, false, true, false, 100, 0, 20f), "the clan holds it no longer: they come and ask who has it");
            Eq(false, BeskarClaimKernel.MayCome(true, false, true, true, 100, 0, 20f), "it is on its way in a pod: they wait until it lands");
            Eq(false, BeskarClaimKernel.MayCome(false, true, true, false, 100, 0, 20f), "switched off");
            Eq(false, BeskarClaimKernel.MayCome(true, true, true, false, 100, 101, 20f), "beaten: not before their day");
            Eq(true, BeskarClaimKernel.MayCome(true, true, false, false, 101, 101, 20f), "beaten: again on their day, with no new word");
            Eq(false, BeskarClaimKernel.MayCome(true, true, true, false, 100, 0, 0.9f), "nobody left to send");
            // what they ask for
            Eq(true, BeskarClaimKernel.Known(true, false, false), "named, and now in a chest");
            Eq(true, BeskarClaimKernel.Known(false, true, true), "worn before their eyes");
            Eq(false, BeskarClaimKernel.Known(false, true, false), "worn behind a wall");
            Eq(false, BeskarClaimKernel.Known(false, false, true), "in the pack of one who stands before them");
            // what counts as held
            Eq(true, BeskarClaimKernel.Held(false, true, false, false), "had in hand");
            Eq(true, BeskarClaimKernel.Held(false, false, true, false), "in the clan's store");
            Eq(false, BeskarClaimKernel.Held(false, false, false, false), "lies untouched");
            Eq(false, BeskarClaimKernel.Held(false, false, true, true), "fell with its owner inside a store: untouched");
            Eq(true, BeskarClaimKernel.Held(false, true, true, true), "fell there, then taken");
            foreach (bool a in new[] { false, true }) foreach (bool b in new[] { false, true }) foreach (bool c in new[] { false, true })
                Eq(false, BeskarClaimKernel.Held(true, a, b, c), "the Armorer's work is the clan's own");
            // they ask first
            Eq(ClaimStep.Stay, Ask(held: 60), "they wait");
            Eq(ClaimStep.Attack, Ask(held: 60, refused: true), "refused");
            Eq(ClaimStep.Attack, Ask(held: 60, shot: true), "shot at");
            Eq(ClaimStep.Attack, Ask(held: 60, left: 0), "the time ran out");
            Eq(ClaimStep.Stay, Ask(held: 60, left: -1, carrying: true), "a Jawa is on the way with it");
            Eq(ClaimStep.Attack, Ask(held: 60, left: -BeskarClaimKernel.CarryGraceTicks, carrying: true), "and not for ever");
            Eq(ClaimStep.Stay, Ask(laid: 60, left: -5000), "all is set down: they pick it up, late or not");
            Eq(ClaimStep.Even, Ask(back: 60), "they have all of it: even");
            Eq(ClaimStep.Stay, Ask(held: 30, back: 30), "half is not all");
            Eq(ClaimStep.Attack, Ask(back: 30), "a piece was destroyed or sent away");
            Eq(ClaimStep.Attack, Ask(held: 20, back: 30), "a piece was destroyed while others stay");
            Eq(ClaimStep.Attack, Ask(back: 60, shot: true), "shot in the back while they leave with it");
            Eq(ClaimStep.Lost, Ask(standing: 0, held: 60), "none of them stands");
            Eq(ClaimStep.Even, Ask(on: false, held: 60), "switched off while they wait: they go");
            // the clan has it no longer: who has it?
            Eq(ClaimStep.Stay, Who(), "they wait for the answer");
            Eq(ClaimStep.Even, Who(answered: true), "answered: they go");
            Eq(ClaimStep.Attack, Who(refused: true), "the clan will not say");
            Eq(ClaimStep.Attack, Who(left: 0), "no answer in time");
            Eq(ClaimStep.Attack, Who(shot: true, answered: true), "shot at, answer or not");
            Eq(ClaimStep.Stay, Who(phase: ClaimPhase.Attacking), "they fight the clan itself");
            Eq(ClaimStep.Even, Who(phase: ClaimPhase.Attacking, clan: 0), "nobody of the clan stands: they go");
            // or else
            Eq(ClaimStep.Stay, Ask(held: 60, phase: ClaimPhase.Attacking), "they fight on while the clan holds a piece");
            Eq(ClaimStep.Stay, Ask(laid: 60, phase: ClaimPhase.Attacking), "a piece on the ground is still to be taken");
            Eq(ClaimStep.Even, Ask(back: 60, phase: ClaimPhase.Attacking), "they have all: they go");
            Eq(ClaimStep.Even, Ask(back: 30, phase: ClaimPhase.Attacking), "nothing left here to take: they go");
            Eq(ClaimStep.Lost, Ask(standing: 0, held: 60, phase: ClaimPhase.Attacking), "the clan won");
            Eq(ClaimStep.Lost, Ask(standing: 0, back: 60, phase: ClaimPhase.Leaving), "the last one left or fell");
            Eq(ClaimStep.Stay, Ask(held: 60, phase: ClaimPhase.Leaving), "they are on their way");
        }

        private static ClaimCause Why(int held, int laid, int back, int left, bool refused = false, bool shot = false)
        {
            return BeskarClaimKernel.Cause(new ClaimReading { held = held, laid = laid, back = back, asked = 60, ticksLeft = left, refused = refused, shotAt = shot });
        }

        private static void ClaimRepairs()
        {
            // a lodger's hands do not count as the clan's, so a lodger who carries a piece out would lose it from the claim
            Eq(false, BeskarClaimKernel.MayBeSent(true), "a quest lodger is never sent with a piece");
            Eq(true, BeskarClaimKernel.MayBeSent(false), "one of the clan is");
            Eq(ClaimCause.SomeGone, Why(30, 0, 0, 5000), "one piece consumed, hours remain: not the time");
            Eq(ClaimCause.SomeGone, Why(0, 30, 0, 5000), "one piece consumed, the rest set down");
            Eq(ClaimCause.AllGone, Why(0, 0, 0, 5000), "all gone");
            Eq(ClaimCause.TimeOver, Why(60, 0, 0, 0), "the time ran out");
            Eq(ClaimCause.ClanShot, Why(30, 0, 0, 5000, shot: true), "shot first");
            Eq(ClaimCause.ClanRefused, Why(60, 0, 0, 5000, refused: true), "refused");
            // who the covert takes back with its map: never one whom the clan has taken away
            Eq(true, ArmorerKernel.StaysBehind(false, false, false), "the cast stays with the covert");
            Eq(false, ArmorerKernel.StaysBehind(true, false, false), "the dead are left");
            Eq(false, ArmorerKernel.StaysBehind(false, true, false), "a prisoner of the clan aboard is not reset or passed to the world");
            Eq(false, ArmorerKernel.StaysBehind(false, false, true), "one who joined the clan neither");
        }

        private static int Main()
        {
            // beskar mass
            Eq(7, ArmorerKernel.BeskarMass(true, 7, null, false, 0), "a stack of beskar is its count");
            Eq(30, ArmorerKernel.BeskarMass(false, 1, new[] { C(true, 30), C(false, 50) }, false, 0), "only beskar cost lines count");
            Eq(60, ArmorerKernel.BeskarMass(false, 1, null, true, 60), "made of beskar: its stuff count");
            Eq(0, ArmorerKernel.BeskarMass(false, 1, new[] { C(false, 50) }, false, 60), "no beskar, stuff count ignored");
            // melt
            int r = 0;
            Eq(40, ArmorerKernel.MeltIngots(50, 5, ref r), "melt 50 keeps 1 in 5"); Eq(0, r, "melt 50 leaves no remainder");
            for (int mass = 1; mass <= 400; mass++)
            {
                r = 0;
                Eq(mass * 4 / 5, ArmorerKernel.MeltIngots(mass, 5, ref r), "melt x0.8 floor at " + mass);
                Eq(mass * 4 % 5, r, "melt remainder at " + mass);
            }
            r = 0; int got = 0;
            for (int i = 0; i < 5; i++) got += ArmorerKernel.MeltIngots(1, 5, ref r);
            Eq(4, got, "five single units give exactly four ingots"); Eq(0, r, "and nothing owed");
            r = 0; Eq(0, ArmorerKernel.MeltIngots(0, 5, ref r), "no mass no ingots");
            // smelt
            float third = 1f / 3f;
            for (int n = 1; n <= 300; n++)
            {
                Eq((n + 2) / 3, ArmorerKernel.SmeltSteel(n, third), "steel ceil(n/3) at " + n);
                Eq(1, ArmorerKernel.SmeltSlag(n), "one slag at " + n);
            }
            Eq(0, ArmorerKernel.SmeltSteel(0, third), "no beskar no steel"); Eq(0, ArmorerKernel.SmeltSlag(0), "no beskar no slag");
            // bill gate: every combination against an independent statement of the rule
            foreach (bool on in new[] { false, true }) foreach (bool bes in new[] { false, true })
            foreach (bool forge in new[] { false, true }) foreach (bool smelt in new[] { false, true })
                Eq(!(on && bes && !forge && !smelt), ArmorerKernel.BillMayConsume(on, bes, forge, smelt), "gate " + on + bes + forge + smelt);
            Eq(false, ArmorerKernel.MayWorkForge(true, true, false), "colonist refused at forge");
            Eq(true, ArmorerKernel.MayWorkForge(true, true, true), "she works it");
            Eq(true, ArmorerKernel.MayWorkForge(true, false, false), "other benches are not her business");
            Eq(true, ArmorerKernel.RouteOneFires(true, true, true, true, false, false, false), "route 1 fires");
            foreach (int i in new[] { 0, 1, 2, 3, 4, 5, 6 })
            {
                bool[] a = { true, true, true, true, false, false, false }; a[i] = !a[i];
                Eq(false, ArmorerKernel.RouteOneFires(a[0], a[1], a[2], a[3], a[4], a[5], a[6]), "route 1 refuses with flag " + i + " wrong");
            }
            Eq(false, ArmorerKernel.RouteTwoOffers(true, 29.9f, 30f, false, false, false), "route 2 not before day 30");
            Eq(true, ArmorerKernel.RouteTwoOffers(true, 30f, 30f, false, false, false), "route 2 from day 30");
            Eq(false, ArmorerKernel.RouteTwoOffers(true, 40f, 30f, true, false, false), "route 2 never while revealed");
            Eq(false, ArmorerKernel.RouteTwoOffers(true, 40f, 30f, false, true, false), "route 2 never while lost");
            Claim();
            ClaimRepairs();
            Console.WriteLine(fails == 0 ? "PASS " + checks + " checks" : "FAIL " + fails + " of " + checks);
            return fails == 0 ? 0 : 1;
        }
    }
}
