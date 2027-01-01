// Approach B for Graffiti: seeded fuzz over the Verse-free kernel the mod calls (../Kernel/RM_GraffitiKernel.cs) and the two plain enum files:
//   pick    the weighted pick: in range, monotone in the roll, boundary rolls (0, each running sum, total, just over the total), zero / negative weights never picked,
//           observed frequencies match the weights
//   gates   meme / skill / hostility gates and the pool-membership rule exhaustively against independent truth tables
//   react   the relation-keyed reaction priority over all 2^11 flag combinations against an ordered-rule spec
//   misc    scrub protection, raid-exit gate, clan-only veto, room rule, thought-active, going-over, paint cadence clamp, spree forms
//   cells   wall-cell candidate gathering against a sort-then-take oracle (cap, bare before marked, scan order)
//   lure    the breach-lure choice: nearest wins, ties by key, order does not matter
//   wall    the wall-face draw: side priority over all 16 neighbour masks, offset onto that wall, angle facing it
//   weather the fade curve: roofed life > open for every form and craft, alpha 1 to 60% of life, 0 at its end, monotone; planted mutants must go red
//   beauty  a same-hand scrawl inspects uglier than a tally at every craft, fresh or crossed out; craft counts in every form; mutants go red
//   pressure a raider faction's standing marks: no mark or switch off -> 1.0 exactly, one mark -> the push (capped, never stacked), larger vs sooner, letter/lift; mutants go red
//   kernel6 six lane-1-only rules (RIMMANDRAKE_EXTEND_GRAFFITI_FUZZ_SIX_RULES_LANE_ONE_CAUGHT): mood budget conserved, visit cap never
//           recharges, a numb temperament zeroes good too, CraftBeauty(Normal) is 0, a scrawl's craft ceiling never passes Poor, no
//           confront fight chance from a zero vanilla factor or zero temper
//   sting   a look at a mark: a due reading is read; a hurt seen again within the day shows its sting, at most once per StingTicks; no
//           pleasant reaction stings (RIMMANDRAKE_FIX_GRAFFITI_INSULT_SHOWS_NO_OFFENSE_AT_HIS_WALK)
// A failing case is printed as `family seed N: message | detail`; --fuzz-seed N replays it.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;

namespace RimMandrake.Graffiti.SelfTest
{
    internal static class GraffitiFuzz
    {
        // The cure is named when the advice says both ways to lift the push, scrub and cross out, in any wording (the text pass of 2026-12-26 reworded it).
        static bool NamesCure(string s) { string t = s.ToLowerInvariant(); return t.Contains("scrub") && t.Contains("cross"); }
        public static long Cases, Steps, Picks, ZeroFirst, Capped, Fallbacks, Ties;
        private static void Check(bool ok, string msg) { if (!ok) throw new Exception(msg); }

        private static List<string> Loop(string name, int n, int seed, Action<Random> one)
        {
            var fails = new List<string>();
            for (int i = 0; i < n; i++)
            {
                Cases++;
                try { one(new Random(seed + i)); } catch (Exception e) { fails.Add($"{name} seed {seed + i}: {e.Message}"); if (fails.Count >= 3) break; }
            }
            return fails;
        }

        // ════════════════════════ social ════════════════════════
        // Reading a mark and answering it: every viewer standing against what the tables promise.
        private static List<string> Social(int n, int seed)
        {
            return Loop("social", n, seed, r =>
            {
                Steps++;
                var v = new RM_Viewer
                {
                    isMaker = r.Next(4) == 0, isSubject = r.Next(3) == 0, ownFaction = r.Next(2) == 0, hostileMaker = r.Next(4) == 0,
                    loverOfSubject = r.Next(4) == 0, loverOfMaker = r.Next(4) == 0, opinionOfMaker = r.Next(-100, 101), opinionOfSubject = r.Next(-100, 101),
                    kind = r.Next(3) == 0, hot = r.Next(3) == 0, psychopath = r.Next(4) == 0, hasIdeo = r.Next(2) == 0, makerHasIdeo = r.Next(2) == 0, sameIdeoAsMaker = r.Next(2) == 0,
                };
                var meaning = (RM_Meaning)r.Next(8);
                RM_Reaction react = RM_GraffitiKernel.ReactionOf(meaning, v);
                if (v.isMaker) Check(react == RM_Reaction.None, "a painter doesn't react to their own mark");
                if (!v.isMaker && v.hostileMaker) Check(react == RM_Reaction.Uneasy || react == RM_Reaction.Defiant, "an enemy's mark is an enemy's mark, whatever it says");
                if (!v.isMaker && !v.hostileMaker)
                {
                    if (meaning == RM_Meaning.Mockery && v.isSubject) Check(react == (v.kind ? RM_Reaction.ShrugsOff : RM_Reaction.Humiliated), "the subject of a mockery");
                    if (meaning == RM_Meaning.Mockery && !v.isSubject && v.opinionOfSubject >= 20) Check(react == RM_Reaction.FriendDefends, "a friend of the mocked");
                    if (meaning == RM_Meaning.Tribute && v.isSubject) Check(react == RM_Reaction.Honored, "the subject of a tribute");
                    if (meaning == RM_Meaning.Devotion) Check(react != RM_Reaction.Offended || (v.hasIdeo && v.makerHasIdeo && !v.sameIdeoAsMaker), "only another creed offends");
                    if (meaning == RM_Meaning.Memorial && v.psychopath) Check(react == RM_Reaction.None, "a psychopath mourns nobody");
                }
                if (meaning == RM_Meaning.None && !v.isMaker && !v.hostileMaker && !v.ownFaction) Check(react == RM_Reaction.None, "a stranger's plain tag means nothing");
                bool canFight = r.Next(2) == 0, here = r.Next(2) == 0, good = r.Next(2) == 0;
                float roll = (float)r.NextDouble();
                var reaction = (RM_Reaction)r.Next(21);
                RM_Answer answer = RM_GraffitiKernel.AnswerOf(reaction, v.hot, canFight, here, good, roll);
                if (answer == RM_Answer.Confront) Check(canFight && here, "nobody confronts a painter who isn't here, or who can't fight");
                if (answer == RM_Answer.Reply) Check(good && here, "a reply needs a good hand and someone to reply to");
                bool gentle = reaction == RM_Reaction.Amused || reaction == RM_Reaction.Moved || reaction == RM_Reaction.Honored || reaction == RM_Reaction.Uplifted || reaction == RM_Reaction.Warmed || reaction == RM_Reaction.Gleeful;
                if (gentle) Check(answer == RM_Answer.None, "nobody answers a mark they enjoyed");
                int worst = r.Next(-100, 101);
                bool enemy = r.Next(2) == 0, spree = r.Next(2) == 0, kind = r.Next(2) == 0, beloved = r.Next(2) == 0, mourned = r.Next(2) == 0;
                RM_Meaning wants = RM_GraffitiKernel.WantsToPaint(spree, kind, worst, enemy, beloved, mourned, roll);
                if (wants == RM_Meaning.Mockery) Check(!kind && enemy && worst <= RM_GraffitiKernel.EnemyOpinion, "cruelty needs an enemy and an unkind hand");
                if (wants == RM_Meaning.Tribute) Check(beloved && !spree, "a broken hand paints no valentines");
                if (wants == RM_Meaning.Memorial) Check(mourned, "a memorial needs someone mourned");
                if (!enemy && !beloved && !mourned) Check(wants == RM_Meaning.None, "a colony at peace paints nothing about anyone");
                Check(RM_GraffitiKernel.RefusesToPaint(RM_Meaning.Mockery, true) && !RM_GraffitiKernel.RefusesToPaint(RM_Meaning.Mockery, false) && !RM_GraffitiKernel.RefusesToPaint(RM_Meaning.Tribute, true), "who refuses what");
                int id = r.Next(), count = r.Next(1, 12);
                int hand = RM_GraffitiKernel.HandChoice(id, count, 3);
                Check(hand >= 0 && hand < count && hand == RM_GraffitiKernel.HandChoice(id, count, 3), "a painter's hand is stable and in range");
                Check(RM_GraffitiKernel.TerritoryStage(0) == -1 && RM_GraffitiKernel.TerritoryStage(1) == 0 && RM_GraffitiKernel.TerritoryStage(3) == 1 && RM_GraffitiKernel.TerritoryStage(9) == 2, "territory stages");
                Check(RM_GraffitiKernel.GoodwillOf(RM_Meaning.Insult, true, false, false) < RM_GraffitiKernel.GoodwillOf(RM_Meaning.Insult, false, true, false), "a named insult costs more than a taunt");
                Check(RM_GraffitiKernel.GoodwillOf(RM_Meaning.Insult, false, r.Next(2) == 0, r.Next(2) == 0) == 0, "someone else's insult costs a visitor's faction nothing");
                int q = r.Next(0, 7);
                RM_GraffitiKernel.IconCopy(q, out float drift, out float drips, out int bucket);
                RM_GraffitiKernel.IconCopy(RM_GraffitiKernel.Normal, out float normalDrift, out _, out _);
                Check(drift >= 0.012f && drift <= 0.09f && bucket >= 0 && bucket <= 3 && drips >= 0f && drips <= 1f, "a copied sign stays a copy of the sign");
                Check(q < RM_GraffitiKernel.Normal ? drift > normalDrift && drips > 0f : q > RM_GraffitiKernel.Normal ? drift < normalDrift && drips == 0f : drips == 0f, "a clumsy copy wanders and runs, a good one holds");
                // A memorial softens grief and never turns it into a gain: every ease about one dead pawn, in order, adds up to at most half the grief.
                float grief = (float)(r.NextDouble() * 30.0), before = 0f;
                int eases = r.Next(0, 5);
                for (int i = 0; i < eases; i++)
                {
                    float raw = (float)(r.NextDouble() * 8.0), share = RM_GraffitiKernel.EaseShare(grief, raw, before);
                    Check(share >= 0f && share <= raw + 1e-5f, "an ease is never more than itself");
                    before += share;
                }
                Check(before <= grief * RM_GraffitiKernel.GriefEaseShare + 1e-4f, $"eases {before} outweigh half the grief {grief}");
                Check(RM_GraffitiKernel.EaseShare(0f, 4f, 0f) == 0f, "no grief, no relief");
                Check(RM_GraffitiKernel.AmbientMoodBudget < RM_GraffitiKernel.GoodMoodBudget, "wall pleasure about nobody is a share of the good budget");
                float warm = (float)(r.NextDouble() * 1.5);
                Check(RM_GraffitiKernel.AmbientBudget(warm) <= RM_GraffitiKernel.AmbientMoodBudget + 1e-5f, $"ordinary wall art past +3 for good {warm}");
            });
        }

        // ════════════════════════ pick ════════════════════════
        private static List<string> Pick(int n, int seed)
        {
            return Loop("pick", n, seed, r =>
            {
                Steps++;
                int count = r.Next(0, 9);
                float[] pool = { 0f, 0.5f, 1f, 1f, 1f, 2f, 3f, 10f, -1f };
                var w = Enumerable.Range(0, count).Select(_ => pool[r.Next(pool.Length)]).ToList();
                if (count > 0 && r.Next(6) == 0) w[0] = 0f;                       // a leading zero: roll 0 must not land on it
                float total = RM_GraffitiKernel.Total(w);
                Check(Math.Abs(total - w.Where(x => x > 0f).Sum()) < 1e-4f, "Total is not the sum of the positive weights");
                if (count == 0 || total <= 0f)
                {
                    Check(RM_GraffitiKernel.PickIndex(w, 0f) == -1 && RM_GraffitiKernel.PickIndex(w, 5f) == -1, "a pick from an empty / weightless pool");
                    return;
                }
                int prev = -1;
                for (int k = 0; k <= 40; k++)
                {
                    float roll = total * k / 40f;
                    int idx = RM_GraffitiKernel.PickIndex(w, roll);
                    Check(idx >= 0 && idx < count, $"index {idx} out of range for {count} weights");
                    Check(w[idx] > 0f, $"picked index {idx} with weight {w[idx]} at roll {roll} (weights {string.Join(",", w)})");
                    Check(idx >= prev, "the pick moved backwards as the roll rose");
                    prev = idx;
                }
                { float run = 0f; for (int i = 0; i < count; i++) { if (w[i] <= 0f) continue; run += w[i]; Check(RM_GraffitiKernel.PickIndex(w, run) == i, $"a roll exactly on the running sum {run} picked {RM_GraffitiKernel.PickIndex(w, run)}, not entry {i} (a boundary roll belongs to the entry it completes)"); } }
                int firstPos = w.FindIndex(x => x > 0f), lastPos = w.FindLastIndex(x => x > 0f);
                Check(RM_GraffitiKernel.PickIndex(w, 0f) == firstPos, $"roll 0 picked {RM_GraffitiKernel.PickIndex(w, 0f)}, the first positive weight is {firstPos}");
                if (w[0] <= 0f) ZeroFirst++;
                Check(RM_GraffitiKernel.PickIndex(w, total) == lastPos, $"roll = total picked {RM_GraffitiKernel.PickIndex(w, total)}, the last positive weight is {lastPos}");
                Check(RM_GraffitiKernel.PickIndex(w, total * 1.0001f + 0.001f) == lastPos, "a roll just over the total did not fall back to the last entry");
                if (RM_GraffitiKernel.PickIndex(w, total * 1.0001f + 0.001f) == lastPos) Fallbacks++;
                // frequencies
                var hits = new int[count];
                const int draws = 4000;
                for (int d = 0; d < draws; d++) hits[RM_GraffitiKernel.PickIndex(w, (float)(r.NextDouble() * total))]++;
                Picks += draws;
                for (int i = 0; i < count; i++)
                {
                    double p = Math.Max(0f, w[i]) / total, exp = p * draws, sd = Math.Sqrt(draws * p * (1 - p)) + 1;
                    Check(Math.Abs(hits[i] - exp) <= 6 * sd, $"entry {i} (weight {w[i]}/{total}) drawn {hits[i]} of {draws}, expected {exp:F0}");
                }
            });
        }

        // ════════════════════════ gates ════════════════════════
        private static List<string> Gates()
        {
            var fails = new List<string>();
            Cases++;
            try
            {
                for (int m = 0; m < 8; m++)
                {
                    bool req = (m & 1) != 0, ideo = (m & 2) != 0, holds = (m & 4) != 0; Steps++;
                    bool want = !req || (ideo && holds);
                    Check(RM_GraffitiKernel.MemeGate(req, ideo, holds) == want, $"MemeGate({req},{ideo},{holds})");
                }
                foreach (int min in new[] { -2, 0, 1, 6, 12 })
                    foreach (bool has in new[] { false, true })
                        foreach (int lvl in new[] { 0, 5, 6, 7, 20 })
                        {
                            Steps++;
                            bool want = min <= 0 || (has && lvl >= min);
                            Check(RM_GraffitiKernel.SkillGate(min, has, lvl) == want, $"SkillGate({min},{has},{lvl})");
                        }
                for (int m = 0; m < 64; m++)
                {
                    bool named = (m & 1) != 0, defOk = (m & 2) != 0, facOk = (m & 4) != 0, placerF = (m & 8) != 0, isTarget = (m & 16) != 0, hostile = (m & 32) != 0; Steps++;
                    bool want = !named || !defOk || !facOk || (placerF && !isTarget && hostile);
                    Check(RM_GraffitiKernel.HostilityGate(named, defOk, facOk, placerF, isTarget, hostile) == want, $"HostilityGate({named},{defOk},{facOk},{placerF},{isTarget},{hostile})");
                }
                for (int m = 0; m < 16; m++)
                {
                    bool a = (m & 1) != 0, b = (m & 2) != 0, c = (m & 4) != 0; float wgt = (m & 8) != 0 ? 1f : 0f; Steps++;
                    Check(RM_GraffitiKernel.InPool(a, b, c, wgt) == (a && b && c && wgt > 0f), $"InPool({a},{b},{c},{wgt})");
                }
                Check(!RM_GraffitiKernel.InPool(true, true, true, -1f), "a negative weight is in the pool");
            }
            catch (Exception e) { fails.Add("gates seed 0: " + e.Message); }
            return fails;
        }

        // ════════════════════════ react ════════════════════════
        private static List<string> React()
        {
            var fails = new List<string>();
            try
            {
                var seen = new HashSet<RM_ReactionSlot>();
                for (int m = 0; m < 4096; m++)
                {
                    Cases++; Steps++;
                    bool[] f = Enumerable.Range(0, 11).Select(i => (m >> i & 1) == 1).ToArray();
                    var got = RM_GraffitiKernel.ReactionSlot(f[0], f[1], f[2], f[3], f[4], f[5], f[6], f[7], f[8], f[9], f[10]);
                    // spec: an ordered list of (slot, applies)
                    var rules = new (RM_ReactionSlot s, bool on)[]
                    {
                        (RM_ReactionSlot.Subject, f[1] && f[2]), (RM_ReactionSlot.OwnFaction, f[3] && f[4]), (RM_ReactionSlot.SameIdeo, f[5] && f[6]),
                        (RM_ReactionSlot.HostileMaker, f[7] && f[8]), (RM_ReactionSlot.OtherIdeo, f[9] && f[10]),
                    };
                    RM_ReactionSlot want = RM_ReactionSlot.Flat;
                    if (f[0]) foreach (var rule in rules) if (rule.on) { want = rule.s; break; }
                    if (got != want) { fails.Add($"react seed {m}: flags {string.Join("", f.Select(x => x ? 1 : 0))} got {got} want {want}"); if (fails.Count > 2) return fails; }
                    seen.Add(got);
                }
                if (seen.Count != 6) fails.Add("react seed 0: only " + seen.Count + " of 6 slots reachable");
            }
            catch (Exception e) { fails.Add("react seed 0: " + e.Message); }
            return fails;
        }

        // ════════════════════════ misc ════════════════════════
        private static List<string> Misc(int n, int seed)
        {
            var fails = new List<string>();
            fails.AddRange(Loop("misc", 1, 1, _ =>
            {
                for (int m = 0; m < 128; m++)
                {
                    Steps++;
                    bool[] f = Enumerable.Range(0, 7).Select(i => (m >> i & 1) == 1).ToArray();
                    bool prot = RM_GraffitiKernel.ProtectsFromAutoClean(f[0], f[1], f[2], f[3], f[4], f[5], f[6]);
                    bool want = !f[0] && f[1] && f[2] && f[3] && (f[4] || f[5] || f[6]);
                    Check(prot == want, $"ProtectsFromAutoClean({string.Join(",", f)}) = {prot}");
                    if (f[0]) Check(!prot, "a forced clean was blocked (the player's override must always work)");
                }
                for (int m = 0; m < 32; m++)
                {
                    Steps++;
                    bool a = (m & 1) != 0, b = (m & 2) != 0, c = (m & 4) != 0, d = (m & 8) != 0, e = (m & 16) != 0;
                    Check(RM_GraffitiKernel.RaidExitTags(a, b, c, d, e) == (a && b && c && !d && e), $"RaidExitTags({a},{b},{c},{d},{e})");
                }
                for (int m = 0; m < 4; m++)
                {
                    Steps++;
                    bool was = (m & 1) != 0, now = (m & 2) != 0;
                    Check(RM_GraffitiKernel.TurnsToLeave(was, now) == (now && !was), $"TurnsToLeave({was},{now})");
                }
                for (int m = 0; m < 8; m++)
                {
                    Steps++;
                    bool roofed = (m & 1) != 0, known = (m & 2) != 0, outdoors = (m & 4) != 0;
                    Check(RM_GraffitiKernel.ExteriorFace(roofed, known, outdoors) == (!roofed && known && outdoors), $"ExteriorFace({roofed},{known},{outdoors})");
                    if (roofed) Check(!RM_GraffitiKernel.ExteriorFace(roofed, known, outdoors), "a roofed cell counted as an exterior face");
                }
                for (int m = 0; m < 4; m++)
                {
                    Steps++;
                    bool clan = (m & 1) != 0, own = (m & 2) != 0;
                    Check(RM_GraffitiKernel.ClanOnlyBlocks(clan, own) == (clan && !own), $"ClanOnlyBlocks({clan},{own})");
                }
                for (int m = 0; m < 8; m++)
                {
                    Steps++;
                    bool a = (m & 1) != 0, b = (m & 2) != 0, c = (m & 4) != 0;
                    Check(RM_GraffitiKernel.SameRoomOrUnknown(a, b, c) == (!a || !b || c), $"SameRoomOrUnknown({a},{b},{c})");
                }
                for (int m = 0; m < 16; m++)
                {
                    Steps++;
                    bool a = (m & 1) != 0, b = (m & 2) != 0, c = (m & 4) != 0, d = (m & 8) != 0;
                    Check(RM_GraffitiKernel.ThoughtActive(a, b, c, d) == (a && b && c && d), "ThoughtActive");
                }
                Check(RM_GraffitiKernel.IsRival(true, false) && !RM_GraffitiKernel.IsRival(true, true) && !RM_GraffitiKernel.IsRival(false, false) && !RM_GraffitiKernel.IsRival(false, true), "IsRival table");
                foreach (int v in new[] { int.MinValue, -1, 0, 1, 59, 60, 250, 1000, 1001, int.MaxValue })
                {
                    int c = RM_GraffitiKernel.PaintInterval(v);
                    Check(c >= 60 && c <= 1000 && c > 0, $"PaintInterval({v}) = {c}");
                    if (v >= 60 && v <= 1000) Check(c == v, "an in-range paint interval was changed: " + v);
                }
                var spree = Enum.GetValues(typeof(GraffitiForm)).Cast<GraffitiForm>().Where(RM_GraffitiKernel.SpreeForm).ToList();
                Check(spree.Count == 4 && spree.Contains(GraffitiForm.Scrawl) && spree.Contains(GraffitiForm.Tag) && spree.Contains(GraffitiForm.ThrowUp) && spree.Contains(GraffitiForm.Glyph), "spree forms are not exactly Scrawl/Tag/ThrowUp/Glyph: " + string.Join(",", spree));
                Check(Enum.GetValues(typeof(GraffitiForm)).Length == 8, "GraffitiForm gained / lost a value: add it to the spree table decision");
                Check(Enum.GetValues(typeof(GraffitiCategory)).Length == 6, "GraffitiCategory gained / lost a value");
            }));
            return fails;
        }

        // ════════════════════════ cells ════════════════════════
        private static List<string> Cells(int n, int seed)
        {
            return Loop("cells", n, seed, r =>
            {
                Steps++;
                int count = r.Next(0, 80);
                double pu = r.NextDouble(), pm = r.NextDouble();
                var cells = Enumerable.Range(0, count).Select(_ => { bool u = r.NextDouble() < pu; return new RM_MarkCell(u, u && r.NextDouble() < pm); }).ToList();
                List<int> got = RM_GraffitiKernel.Gather(cells);
                var bare = Enumerable.Range(0, count).Where(i => cells[i].usable && !cells[i].marked).ToList();
                var marked = Enumerable.Range(0, count).Where(i => cells[i].usable && cells[i].marked).ToList();
                var want = (bare.Count > 0 ? bare : marked).Take(12).ToList();
                Check(got.SequenceEqual(want), $"pool [{string.Join(",", got)}], oracle [{string.Join(",", want)}]");
                Check(got.Count <= 12, "pool above the cap");
                if (bare.Count > 12 || marked.Count > 12) Capped++;
                Check(got.All(i => cells[i].usable), "an unusable cell in the pool");
                if (bare.Count > 0) Check(got.All(i => !cells[i].marked), "a marked cell offered while a bare one exists (the spree would repaint one wall)");
                else if (marked.Count > 0) Check(got.All(i => cells[i].marked), "fallback pool is not the marked cells");
                else Check(got.Count == 0, "a pool from no usable cell");
                // the scan stops at the 12th bare cell: nothing after it may change the answer
                var trimmed = cells.Take(bare.Count >= 12 ? bare[11] + 1 : count).ToList();
                Check(RM_GraffitiKernel.Gather(trimmed).SequenceEqual(got), "cells after the 12th bare cell changed the pool (the scan should have stopped)");
            });
        }

        // ════════════════════════ lure ════════════════════════
        private static List<string> Lure(int n, int seed)
        {
            return Loop("lure", n, seed, r =>
            {
                Steps++;
                int count = r.Next(0, 10);
                var d = Enumerable.Range(0, count).Select(_ => (long)r.Next(0, 6) * (r.Next(8) == 0 ? 100000000L : 1L)).ToList();
                var key = Enumerable.Range(0, count).Select(i => 1000 + i).OrderBy(_ => r.Next()).ToList();
                int best = RM_GraffitiKernel.ChooseLure(d, key);
                if (count == 0) { Check(best == -1, "a lure from nothing"); return; }
                long min = d.Min();
                Check(d[best] == min, $"lure {best} at {d[best]} is not the nearest ({min})");
                var tied = Enumerable.Range(0, count).Where(i => d[i] == min).ToList();
                if (tied.Count > 1) Ties++;
                Check(key[best] == tied.Min(i => key[i]), "a tie was not broken by the lowest key");
                var perm = Enumerable.Range(0, count).OrderBy(_ => r.Next()).ToList();
                int pbest = RM_GraffitiKernel.ChooseLure(perm.Select(i => d[i]).ToList(), perm.Select(i => key[i]).ToList());
                Check(perm[pbest] == best, "the lure depends on the order of the marks");
            });
        }

        // ════════════════════════ wall (GRAFFITI_WALLFACE) ════════════════════════
        // All 16 neighbour masks against an independent spec: north beats east beats west beats south; the offset is exactly one
        // unit step of the given length onto that wall; the angle turns the mark's top into the wall (Rot4.AsAngle) except on a south wall, where the mark stays upright (0); no wall draws
        // as the old upright floor mark.
        private static List<string> Wall()
        {
            return Loop("wall", 1, 1, r =>
            {
                int[] stepX = { 0, 1, 0, -1 }, stepZ = { 1, 0, -1, 0 };   // Rot4 0..3 FacingCell
                int[] priority = { 0, 1, 3, 2 };
                for (int mask = 0; mask < 16; mask++)
                {
                    Steps++;
                    bool[] has = { (mask & 1) != 0, (mask & 2) != 0, (mask & 4) != 0, (mask & 8) != 0 };   // n, e, s, w
                    int want = RM_GraffitiKernel.NoWall;
                    foreach (int p in priority) { if (has[p]) { want = p; break; } }
                    int side = RM_GraffitiKernel.WallSide(has[0], has[1], has[2], has[3]);
                    Check(side == want, $"mask {mask}: WallSide {side}, want {want}");
                    Check(side == RM_GraffitiKernel.NoWall || has[side], $"mask {mask}: side {side} has no wall");
                    Check(side == RM_GraffitiKernel.NoWall || RM_GraffitiKernel.FaceOfSide(side) != RM_GraffitiKernel.FaceNone, $"mask {mask}: side {side} has no face");
                }
                foreach (int bad in new[] { -2, 4, 99 })
                {
                    Check(RM_GraffitiKernel.FaceOfSide(bad) == RM_GraffitiKernel.FaceNone, $"out-of-range side {bad} has a face");
                }
                Check(RM_GraffitiKernel.FaceOfSide(0) == RM_GraffitiKernel.FaceFront && !RM_GraffitiKernel.SidePaintable(2), "a wall north of the floor shows its front; a wall south of it shows nothing");
                // RIMMANDRAKE_REFUSE_HIDDEN_FACE_PAINT_ORDER_OUTLIVED_ITS_WALL: an order placed between a north and a south wall, whose north wall then
                // goes. The brush (Filth_Mark.MakeMark, JobDriver_PaintGraffiti.ChooseMark) paints only a front face in view; over all 16 masks,
                // that face is never the hidden one nor one seen edge-on, and losing the north wall leaves no front for the order to paint.
                for (int mask = 0; mask < 16; mask++)
                {
                    Steps++;
                    int side = RM_GraffitiKernel.WallSide((mask & 1) != 0, (mask & 2) != 0, (mask & 4) != 0, (mask & 8) != 0);
                    int face = RM_GraffitiKernel.FaceOfSide(side);
                    if (face == RM_GraffitiKernel.FaceFront)
                    {
                        Check(RM_GraffitiKernel.SidePaintable(side) && RM_GraffitiKernel.PaintsEdgeOn(face), $"mask {mask}: a front face the brush takes is unpaintable");
                    }
                    if ((mask & 1) == 0)
                    {
                        Check(face != RM_GraffitiKernel.FaceFront, $"mask {mask}: no north wall, yet a front face for the brush");
                    }
                }
                int placed = RM_GraffitiKernel.WallSide(true, false, true, false), outlived = RM_GraffitiKernel.WallSide(false, false, true, false);
                Check(RM_GraffitiKernel.FaceOfSide(placed) == RM_GraffitiKernel.FaceFront, $"north+south walls: side {placed}, want the north front");
                Check(outlived == 2 && RM_GraffitiKernel.FaceOfSide(outlived) == RM_GraffitiKernel.FaceHidden && !RM_GraffitiKernel.SidePaintable(outlived),
                    $"north wall gone, south stands: side {outlived}, want 2 (FaceHidden, unpaintable)");
                // Every mark, every link set, every face, every width: inside its face, and its art's map stays affine.
                float[][] geoms = { new[] { 0.40f, 0.22f }, new[] { 0.30f, 0.20f }, new[] { 0.45f, 0.30f } };
                foreach (float[] g in geoms)
                {
                    foreach (int face in new[] { RM_GraffitiKernel.FaceFront, RM_GraffitiKernel.FaceEast, RM_GraffitiKernel.FaceWest })
                    {
                        RM_GraffitiKernel.AlongOf(face, out int ax, out int az);
                        for (int linksA = 0; linksA < 16; linksA++)
                        {
                            for (int linksB = 0; linksB < 16; linksB++)
                            {
                                foreach (float width in new[] { 0.6f, 1f, 2f, 3f })
                                {
                                    foreach (float slope in new[] { -0.06f, 0f, 0.06f })
                                    {
                                        foreach (float lift in new[] { 0f, 0.5f, 1f })
                                        {
                                            Cases++; Steps++;
                                            int la = linksA, lb = linksB;
                                            Func<int, int> linksAt = k => k == 0 ? la : (k > 0 ? lb : (la & 8) != 0 ? 10 : -1);
                                            List<RM_MarkPiece> pieces = RM_GraffitiKernel.MarkPieces(linksAt, face, g[0], g[1], width, RM_GraffitiKernel.ClimbHeight, 0f, slope, lift, false);
                                            if (RM_GraffitiKernel.FaceExists(la, face))
                                            {
                                                Check(pieces.Exists(p => p.k == 0 && !p.onTop) && pieces.Exists(p => p.k == 0 && p.onTop), $"face {face} links {la}: a full mark must lie on its face and climb onto the top");
                                            }
                                            if (!RM_GraffitiKernel.FaceExists(la, face))
                                            {
                                                Check(pieces.Count == 0 || pieces.TrueForAll(p => p.k != 0), $"face {face} links {la}: drew on a cell with no such face");
                                            }
                                            foreach (RM_MarkPiece p in pieces)
                                            {
                                                List<RM_PlaneVert> edge = p.onTop ? RM_GraffitiKernel.TopPoly(linksAt(p.k), g[0], g[1]) : RM_GraffitiKernel.FacePoly(linksAt(p.k), face, g[0], g[1]);
                                                Check(edge != null && RM_GraffitiKernel.FaceExists(linksAt(p.k), face), $"face {face}: a piece on a cell with no face");
                                                if (edge == null) continue;
                                                foreach (RM_PlaneVert v in p.poly)
                                                {
                                                    float x = v.x - ax * p.k, z = v.z - az * p.k;
                                                    Check(x >= -1e-3f && x <= 1.001f && z >= -1e-3f && z <= 1.001f, $"face {face} links {linksAt(p.k)}: vertex ({x},{z}) leaves the wall cell");
                                                    for (int e = 0; e < edge.Count; e++)
                                                    {
                                                        RM_PlaneVert a = edge[e], b = edge[(e + 1) % edge.Count];
                                                        Check((b.x - a.x) * (z - a.z) - (b.z - a.z) * (x - a.x) >= -1e-3f, $"face {face} links {linksAt(p.k)}: vertex ({x},{z}) outside the face");
                                                    }
                                                    Check(v.u >= -1e-3f && v.u <= 1.001f && v.v >= -1e-3f && v.v <= 1.001f, "uv left the art");
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
                // Measuring the crease: an outline at the tile's edge must not be taken for it.
                float[] prof = { 100, 100, 100, 100, 104, 104, 200, 240, 240, 240, 0, 0 };
                Check(RM_GraffitiKernel.CreaseCrossing(prof, 1, 7, 10) == 6, "crease crossing misread");
                Check(RM_GraffitiKernel.CreaseCrossing(new float[] { 90, 90, 90, 90 }, 0, 2, 4) == -1, "a flat tile has no crease");
            });
        }

        // The hand, the pace and the wall's manners: a mark may tilt and shrink but never grow out of its wall cell, every form takes
        // real time, overlap is symmetric, and a room's share grows with the room.
        private static List<string> Paint()
        {
            return Loop("paint", 1, 1, r =>
            {
                foreach (GraffitiForm form in Enum.GetValues(typeof(GraffitiForm)))
                {
                    foreach (int pace in new[] { int.MinValue, 0, 60, 250, 1000, int.MaxValue })
                    {
                        Cases++; Steps++;
                        int t = RM_GraffitiKernel.PaintTicks(form, pace);
                        Check(t >= 30 && t <= RM_GraffitiKernel.PaintTicksBase(form) * 4, $"{form} at pace {pace}: {t} ticks");
                    }
                    Check(RM_GraffitiKernel.JoyForm(form) || !RM_GraffitiKernel.SpreeForm(form), $"{form}: in the spree pool but not the joy pool");
                }
                for (int id = -2000; id < 200000; id += 37)
                {
                    foreach (float width in new[] { 1f, 2f, 3f })
                    {
                        Cases++; Steps++;
                        RM_GraffitiKernel.HandOf(id, width, out float slope, out float scale, out float slide, out float lift, out bool flip);
                        Check(scale > 0.5f && scale <= 1f, $"id {id}: scale {scale} grows out of the wall");
                        Check(Math.Abs(slope) <= 0.0601f && Math.Abs(slide) <= 0.1f && lift >= 0f && lift <= 1f, $"id {id}: slope {slope}, slide {slide}, lift {lift}");
                        RM_GraffitiKernel.HandOf(id, width, out float slope2, out float scale2, out float slide2, out float lift2, out bool flip2);
                        Check(slope == slope2 && scale == scale2 && slide == slide2 && lift == lift2 && flip == flip2, $"id {id}: the hand is not stable across redraws");
                    }
                }
                Check(RM_GraffitiKernel.WallMarksOverlap(0f, 0.5f, 0.5f) && !RM_GraffitiKernel.WallMarksOverlap(1f, 0.5f, 0.5f), "one-cell neighbours must not count as overlapping");
                Check(RM_GraffitiKernel.WallMarksOverlap(1f, 1.5f, 0.5f) && RM_GraffitiKernel.WallMarksOverlap(-1f, 1.5f, 0.5f), "a tag beside a piece's middle lies under it");
                Check(!RM_GraffitiKernel.RoomHoldsEnough(0, 1) && RM_GraffitiKernel.RoomHoldsEnough(1, 1), "a closet takes one mark");
                Check(!RM_GraffitiKernel.RoomHoldsEnough(4, 160) && RM_GraffitiKernel.RoomHoldsEnough(11, 160), "a hall takes more than a closet");
                Check(RM_GraffitiKernel.IdleHandTags(0f) && !RM_GraffitiKernel.IdleHandTags(RM_GraffitiKernel.IdleTagChance) && !RM_GraffitiKernel.IdleHandTags(1f), "the idle tag is a low chance, not a certainty");
                Check(RM_GraffitiKernel.SittingContinues(100, true, 1f), "a spree does not stop for joy");
                Check(!RM_GraffitiKernel.SittingContinues(RM_GraffitiKernel.MaxMarksPerJoySitting, false, 0f) && !RM_GraffitiKernel.SittingContinues(0, false, 1f) && RM_GraffitiKernel.SittingContinues(0, false, 0f), "a joy sitting ends when satisfied or after its few marks");
            });
        }

        // ════════════════════════ weather ════════════════════════
        // The fade curve (T_WEATHER_OFFLINE, RIMMANDRAKE_PIN_GRAFFITI_WEATHER_FADE_CURVE_OFFLINE): a roof always keeps a mark longer, for
        // every form and craft; nothing shows for the first 60% of a life, the mark is gone at its end, and the fade only ever goes one way.
        // Alpha is 1 - WeatherFade. The checks take the formulas as arguments so the same checks also run on planted mutants, each of which
        // must go red: a check that passes a mutant is blind, and that is a failure of this family.
        private static void WeatherOne(Random r, Func<GraffitiForm, int, bool, int, float> days, Func<float, float, float> fade, Func<float, int> step)
        {
            int[] edgeIds = { 0, 1, -1, int.MaxValue, int.MinValue };
            int id = r.Next(8) == 0 ? edgeIds[r.Next(edgeIds.Length)] : r.Next(int.MinValue, int.MaxValue);
            foreach (GraffitiForm form in Enum.GetValues(typeof(GraffitiForm)))
            {
                for (int craft = RM_GraffitiKernel.Awful; craft <= RM_GraffitiKernel.Legendary; craft++)
                {
                    float roofed = days(form, craft, false, id), open = days(form, craft, true, id);
                    Check(!float.IsNaN(open) && !float.IsInfinity(roofed) && open > 0f, $"a mark has a finite, positive life ({form} craft {craft} id {id}: open {open}, roofed {roofed})");
                    Check(roofed > open, $"a roof keeps a mark longer than the rain does ({form} craft {craft} id {id}: roofed {roofed} <= open {open})");
                    // the life it really gets: alpha 1 to 60% of it, then down to 0 at its end
                    float life = r.Next(2) == 0 ? roofed : open;
                    float early = life * 0.6f * (float)r.NextDouble() * 0.999f;
                    Check(fade(0f, life) == 0f && fade(early, life) == 0f, $"alpha 1 before 60% of its life ({form} craft {craft}: fade at {early:F3} of {life:F3} days is {fade(early, life)})");
                    float midFade = fade(life * 0.8f, life);
                    Check(midFade > 0f && midFade < 1f, $"a mark fades before it goes ({form} craft {craft}: fade at 80% is {midFade})");
                    float end = fade(life, life), after = fade(life * (1.01f + (float)r.NextDouble()), life);
                    Check(end == 1f && step(end) == 4, $"alpha 0 at its end ({form} craft {craft}: fade {end}, step {step(end)})");
                    Check(after == 1f && step(after) == 4, $"gone stays gone after its end (fade {after})");
                }
            }
            // monotone: sorted ages over 0..1.5 lives, any life
            float l = 0.05f + (float)r.NextDouble() * 200f;
            var ages = new float[64];
            for (int i = 0; i < ages.Length; i++) ages[i] = (float)r.NextDouble() * 1.5f * l;
            ages[0] = 0.6f * l; ages[1] = l; ages[2] = 0f;
            Array.Sort(ages);
            float last = -1f; int lastStep = -1;
            foreach (float a in ages)
            {
                float f = fade(a, l);
                Check(f >= 0f && f <= 1f, $"fade in 0..1 (age {a} of {l}: {f})");
                Check(f >= last, $"the fade never comes back (age {a} of {l}: {f} after {last})");
                Check(step(f) >= lastStep && step(f) >= 0 && step(f) <= 4, $"the drawn step never comes back (age {a} of {l}: step {step(f)} after {lastStep})");
                last = f; lastStep = step(f);
            }
        }

        private static List<string> Weather(int n, int seed)
        {
            Func<GraffitiForm, int, bool, int, float> days = RM_GraffitiKernel.WeatherDays;
            Func<float, float, float> fade = RM_GraffitiKernel.WeatherFade;
            Func<float, int> step = RM_GraffitiKernel.WeatherStep;
            var fails = Loop("weather", n, seed, r => { Steps++; WeatherOne(r, days, fade, step); });
            float Clamp01(float x) { return x < 0f ? 0f : (x > 1f ? 1f : x); }
            var mutants = new (string name, Func<GraffitiForm, int, bool, int, float> d, Func<float, float, float> f)[]
            {
                ("roof and rain swapped", (fo, c, o, i) => days(fo, c, !o, i), fade),
                ("a paste ignores its roof", (fo, c, o, i) => days(fo, c, o || fo == GraffitiForm.Paste, i), fade),
                ("a legendary hand ignores its roof", (fo, c, o, i) => days(fo, c, o || c == RM_GraffitiKernel.Legendary, i), fade),
                ("fade shows from 50%", days, (a, li) => li <= 0f ? 0f : Clamp01((a / li - 0.5f) / 0.5f)),
                ("disappears without fading", days, (a, li) => a < li ? 0f : 1f),
                ("never quite gone", days, (a, li) => Math.Min(fade(a, li), 0.9f)),
                ("comes back after its end", days, (a, li) => a > li * 1.2f ? 0.5f : fade(a, li)),
            };
            foreach (var m in mutants)
            {
                var hit = Loop("weather mutant", Math.Max(n, 1), seed, r => WeatherOne(r, m.d, m.f, step));
                Console.WriteLine($"  weather mutant '{m.name}': {(hit.Count > 0 ? "RED (caught)" : "GREEN (survived)")}");
                if (hit.Count == 0) fails.Add($"weather mutant '{m.name}' survived every check: the family is blind to it");
            }
            return fails;
        }

        // ════════════════════════ beauty ════════════════════════
        // T_UGLINESS_OFFLINE (RIMMANDRAKE_REPIN_GRAFFITI_UGLINESS_BAR_STAT_NOBODY_INSPECTS; owner by card 2026-11-16, "Look and stat agree"): a
        // vandal scrawl inspects uglier than a tally when the same hand made both, at every craft the hand can roll, fresh or crossed out, and
        // craft still counts inside each form. Exhaustive over the seven crafts. The hand's roll is capped by the form as Filth_Mark.MakeMark
        // caps it. Planted mutants must go red; "craft alone" is the formula before this item (it ties at awful and poor).
        private static readonly string[] CraftNames = { "awful", "poor", "normal", "good", "excellent", "masterwork", "legendary" };

        private static List<string> BeautyFails(Func<GraffitiForm, int, float> beauty)
        {
            var fails = new List<string>();
            float crossed = RM_GraffitiKernel.CraftBeauty(RM_GraffitiKernel.Poor);
            for (int q = RM_GraffitiKernel.Awful; q <= RM_GraffitiKernel.Legendary; q++)
            {
                Cases++;
                int sc = Math.Min(q, RM_GraffitiKernel.CraftCeiling(GraffitiForm.Scrawl)), tc = Math.Min(q, RM_GraffitiKernel.CraftCeiling(GraffitiForm.Glyph));
                float s = beauty(GraffitiForm.Scrawl, sc), g = beauty(GraffitiForm.Glyph, tc);
                if (!(s < g)) fails.Add($"beauty {CraftNames[q]} hand: scrawl {s} is not uglier than tally {g}");
                else if (!(Math.Min(s, crossed) < Math.Min(g, crossed))) fails.Add($"beauty {CraftNames[q]} hand, both crossed out: scrawl {Math.Min(s, crossed)} is not uglier than tally {Math.Min(g, crossed)}");
            }
            foreach (GraffitiForm form in Enum.GetValues(typeof(GraffitiForm)))
            {
                Cases++;
                int top = RM_GraffitiKernel.CraftCeiling(form);
                for (int q = RM_GraffitiKernel.Awful; q < top; q++)
                    if (beauty(form, q + 1) < beauty(form, q)) fails.Add($"beauty {form}: a {CraftNames[q + 1]} hand ({beauty(form, q + 1)}) is uglier than a {CraftNames[q]} one ({beauty(form, q)})");
                if (top > RM_GraffitiKernel.Awful && !(beauty(form, RM_GraffitiKernel.Awful) < beauty(form, top)))
                    fails.Add($"beauty {form}: craft does not count, awful {beauty(form, RM_GraffitiKernel.Awful)} vs {CraftNames[top]} {beauty(form, top)}");
                for (int q = RM_GraffitiKernel.Awful; q <= RM_GraffitiKernel.Legendary; q++)
                    if (float.IsNaN(beauty(form, q)) || float.IsInfinity(beauty(form, q))) fails.Add($"beauty {form} {CraftNames[q]}: not a number");
            }
            return fails;
        }

        private static List<string> Beauty()
        {
            Func<GraffitiForm, int, float> real = RM_GraffitiKernel.MarkBeauty;
            var fails = BeautyFails(real);
            Steps++;
            var mutants = new (string name, Func<GraffitiForm, int, float> b)[]
            {
                ("craft alone (the formula before this item)", (f, q) => RM_GraffitiKernel.CraftBeauty(q)),
                ("a scrawl ignores its hand", (f, q) => f == GraffitiForm.Scrawl ? real(f, RM_GraffitiKernel.Awful) : real(f, q)),
                ("a scrawl's vandalism only at an awful hand", (f, q) => f == GraffitiForm.Scrawl && q > RM_GraffitiKernel.Awful ? RM_GraffitiKernel.CraftBeauty(q) : real(f, q)),
                ("a tally as ugly as a scrawl", (f, q) => f == GraffitiForm.Glyph ? real(GraffitiForm.Scrawl, Math.Min(q, RM_GraffitiKernel.Poor)) : real(f, q)),
            };
            foreach (var m in mutants)
            {
                var hit = BeautyFails(m.b);
                Console.WriteLine($"  beauty mutant '{m.name}': {(hit.Count > 0 ? "RED (caught): " + string.Join("; ", hit) : "GREEN (survived)")}");
                if (hit.Count == 0) fails.Add($"beauty mutant '{m.name}' survived every check: the family is blind to it");
            }
            return fails;
        }

        // ════════════════════════ pressure ════════════════════════
        // RIMMANDRAKE_BUILD_GRAFFITI_RAIDER_PRESSURE_BLIND_FOUND_ZERO_HITS: a raider faction's standing marks push its raids. No mark -> 1.0
        // exactly; switch off -> 1.0 exactly; one mark -> the setting's push (clamped to [1, PushMax]); more marks never stack past it.
        // Larger mode scales points and never schedules a return; sooner mode keeps points and brings the return forward by the push.
        // The start/lift transition sends one letter on start and one message on lift, nothing while it holds. Planted mutants must go red.
        private static List<string> Pressure(int n, int seed)
        {
            var fails = Loop("pressure", n, seed, r => PressureOne(r, RM_GraffitiKernel.PressureFactor, RM_GraffitiKernel.PressurePoints, RM_GraffitiKernel.PressureReturnTicks));
            if (n <= 1) return fails;
            Func<bool, int, float, float> f = RM_GraffitiKernel.PressureFactor;
            Func<float, bool, RM_PressureMode, int, float, float> pts = RM_GraffitiKernel.PressurePoints;
            Func<int, bool, RM_PressureMode, int, float, int> ret = RM_GraffitiKernel.PressureReturnTicks;
            var mutants = new (string name, Func<bool, int, float, float> f, Func<float, bool, RM_PressureMode, int, float, float> p, Func<int, bool, RM_PressureMode, int, float, int> t)[]
            {
                ("stacks per mark", (on, k, push) => on && k > 0 ? (float)Math.Pow(Math.Max(1f, push), k) : 1f, pts, ret),
                ("ignores the switch", (on, k, push) => f(true, k, push), pts, ret),
                ("pushes with no mark", (on, k, push) => on ? Math.Max(1f, push) : 1f, pts, ret),
                ("uncapped", (on, k, push) => on && k > 0 ? Math.Max(1f, push) : 1f, pts, ret),
                ("larger also in sooner", f, (p, on, m, k, push) => p * f(on, k, push), ret),
                ("sooner never comes", f, pts, (tpd, on, m, k, push) => -1),
            };
            foreach (var m in mutants)
            {
                var hit = Loop("pressure mutant", Math.Max(n, 1), seed, r => PressureOne(r, m.f, m.p, m.t));
                Console.WriteLine($"  pressure mutant '{m.name}': {(hit.Count > 0 ? "RED (caught)" : "GREEN (survived)")}");
                if (hit.Count == 0) fails.Add($"pressure mutant '{m.name}' survived every check: the family is blind to it");
            }
            return fails;
        }

        private static void PressureOne(Random r, Func<bool, int, float, float> factor, Func<float, bool, RM_PressureMode, int, float, float> points,
            Func<int, bool, RM_PressureMode, int, float, int> returnTicks)
        {
            Steps++;
            bool on = r.Next(4) != 0;
            int marks = r.Next(4) == 0 ? 0 : r.Next(1, 12);
            // pushes across and beyond the slider, the edges included
            float push = r.Next(6) switch { 0 => RM_GraffitiKernel.PushMin, 1 => RM_GraffitiKernel.PushMax, 2 => RM_GraffitiKernel.PushMax * 2f, 3 => 0.5f, _ => (float)(1 + r.NextDouble() * 3) };
            var mode = (RM_PressureMode)r.Next(2);
            float basePts = (float)(35 + r.NextDouble() * 10000);
            const int Tpd = 60000;
            float fac = factor(on, marks, push);
            float want = !on || marks <= 0 ? 1f : Math.Min(Math.Max(push, 1f), RM_GraffitiKernel.PushMax);
            Check(fac == want, $"factor(on={on}, marks={marks}, push={push}) = {fac}, want {want}");
            Check(factor(on, 0, push) == 1f, "no standing mark must be exactly vanilla (1.0)");
            Check(factor(false, marks, push) == 1f, "switch off must be exactly vanilla (1.0)");
            if (marks > 0) Check(factor(on, marks, push) == factor(on, 1, push), "more marks never stack past one mark's push");
            float p = points(basePts, on, mode, marks, push);
            float wantP = mode == RM_PressureMode.Larger ? basePts * want : basePts;
            Check(Math.Abs(p - wantP) <= 1e-3f * Math.Max(1f, wantP), $"points({basePts}, on={on}, {mode}, marks={marks}, push={push}) = {p}, want {wantP}");
            int t = returnTicks(Tpd, on, mode, marks, push);
            if (!on || marks <= 0 || mode != RM_PressureMode.Sooner) Check(t == -1, $"return scheduled ({t}) with on={on}, marks={marks}, {mode}");
            else
            {
                int wantT = (int)Math.Round(RM_GraffitiKernel.SoonerBaseDays * Tpd / (double)want);
                Check(t == wantT, $"return ticks {t}, want {wantT} (push {push})");
                Check(t > 0 && t <= RM_GraffitiKernel.SoonerBaseDays * Tpd, "a sooner return comes within the base days");
            }
            // the start/lift transition: a letter once on start, a message once on lift, nothing while it holds or with the switch off
            bool was = r.Next(2) == 0;
            int ch = RM_GraffitiKernel.PressureChange(was, marks, on);
            bool now = on && marks > 0;
            Check(ch == (now && !was ? 1 : !now && was ? -1 : 0), $"PressureChange(was={was}, marks={marks}, on={on}) = {ch}");
        }

        // ════════════════════════ sting ════════════════════════
        // RIMMANDRAKE_FIX_GRAFFITI_INSULT_SHOWS_NO_OFFENSE_AT_HIS_WALK. Owner at his walk, 2026-12-06: "I Drafted a colonist next to a mark that
        // should offend him, and I did not see any offense. I released him, and still did not see any offense. [...] Drafted pawns should still
        // be affected by insults." Live on his walk save the colonist had read the mockery 9335 ticks before, and a look within the day of a
        // reading gave Nothing: the hurt showed only at the first reading. The rule: a look at a mark whose reading is due reads it; any other
        // look at a mark that hurts this viewer shows the sting, at most once per StingTicks per viewer; a pleasant or empty reaction shows
        // nothing. The look takes no drafted input at all: a drafted pawn looks like any other.
        private static readonly RM_Reaction[] Hurts = { RM_Reaction.Humiliated, RM_Reaction.FriendDefends, RM_Reaction.Offended, RM_Reaction.Jealous, RM_Reaction.RivalTag };

        private static List<string> Sting(int n, int seed)
        {
            var fails = Loop("sting", 1, 1, _ =>
            {
                Steps++;
                // his look: the subject of a mockery read it earlier in the day, never stung since, now stands at it
                Check(RM_GraffitiKernel.LookOf(false, RM_Reaction.Humiliated, -1, 10003) == RM_Look.Sting,
                    "a colonist who read a mockery about them earlier in the day, standing at it again, shows nothing (his walk: 'I did not see any offense')");
                Check(RM_GraffitiKernel.LookOf(false, RM_Reaction.FriendDefends, -1, 10003) == RM_Look.Sting, "the mocked one's friend, standing at it again, shows nothing");
                foreach (RM_Reaction h in Hurts) Check(RM_GraffitiKernel.Stings(h), h + " is a hurt that should sting again");
                foreach (RM_Reaction p in new[] { RM_Reaction.None, RM_Reaction.ShrugsOff, RM_Reaction.Gleeful, RM_Reaction.Honored, RM_Reaction.Warmed, RM_Reaction.Mourning,
                    RM_Reaction.Amused, RM_Reaction.Moved, RM_Reaction.Uplifted, RM_Reaction.FriendTag })
                {
                    Check(!RM_GraffitiKernel.Stings(p), p + " is no hurt: it must not sting");
                }
                Check(RM_GraffitiKernel.StingTicks > 0 && RM_GraffitiKernel.StingTicks < RM_GraffitiKernel.ReadAgainTicks, "a sting comes back sooner than a reading, and never every tick");
            });
            fails.AddRange(Loop("sting", n, seed, r =>
            {
                Steps++;
                var react = (RM_Reaction)r.Next(Enum.GetValues(typeof(RM_Reaction)).Length);
                int now = r.Next(0, 5_000_000);
                int last = r.Next(4) == 0 ? -1 : now - r.Next(-200, 3 * RM_GraffitiKernel.StingTicks);
                bool due = r.Next(2) == 0;
                RM_Look look = RM_GraffitiKernel.LookOf(due, react, last, now);
                bool stingDue = last < 0 || last > now || now - last >= RM_GraffitiKernel.StingTicks;
                if (due) Check(look == RM_Look.Read, $"a reading that is due is read ({react}, last {last}, now {now})");
                else if (RM_GraffitiKernel.Stings(react) && stingDue) Check(look == RM_Look.Sting, $"{react} seen again with no sting for {now - last} ticks shows nothing");
                else Check(look == RM_Look.Nothing, $"{react}: a sting {now - last} ticks after the last one, or of no hurt, shows {look} (never a stream)");
                if (!due && last >= 0 && last <= now && now - last < RM_GraffitiKernel.StingTicks) Check(look == RM_Look.Nothing, "a second sting inside StingTicks");
            }));
            return fails;
        }

        // ════════════════════════ kernel6 ════════════════════════
        // RIMMANDRAKE_EXTEND_GRAFFITI_FUZZ_SIX_RULES_LANE_ONE_CAUGHT: six kernel rules blind lane 1 catches (lane1_rows.jsonl) that no builder
        // offline suite pinned before this item. Each check below mirrors one lane-1 oracle row by name:
        //   mood_budget_conserved        FitBudget never lets one sign's memories sum past its budget (PF_K_BUDGET_UNBOUNDED)
        //   visit_goodwill_capped        a visit's loss never recharges past VisitLossCap once reached (PF_K_VISIT_CAP_RECHARGES)
        //   temper_psycho_sensitive_ordinary  numb (a psychopath) zeroes every multiplier, including good (PF_K_PSYCHO_FEELS_GOOD)
        //   craft_beauty_both_ways       CraftBeauty(Normal) is exactly 0, the control (PF_K_CRAFT_NORMAL_NONZERO)
        //   craft_ceiling_scrawl_poor    a scrawl's craft ceiling never rises past Poor (PF_K_SCRAWL_CEILING_GOOD)
        //   fight_chance_bounded         no confront fight chance when either vanilla or temper is zero (PF_K_FIGHT_FROM_NOTHING)
        private static List<string> KernelSix(int n, int seed)
        {
            return Loop("kernel6", n, seed, r =>
            {
                Steps++;
                // mood_budget_conserved
                float budget = new[] { RM_GraffitiKernel.BadMoodBudget, RM_GraffitiKernel.VictimMoodBudget, RM_GraffitiKernel.GoodMoodBudget, RM_GraffitiKernel.AmbientMoodBudget }[r.Next(4)] * (0.5f + (float)r.NextDouble());
                float already = 0f;
                int reps = 1 + r.Next(30);
                for (int i = 0; i < reps; i++)
                {
                    float offset = (float)r.NextDouble() * 8f;
                    float k = RM_GraffitiKernel.FitBudget(already, offset, budget);
                    Check(k >= 0f && k <= 1f, $"FitBudget factor {k} out of [0,1] (already {already}, offset {offset}, budget {budget})");
                    already += offset * k;
                }
                Check(already <= budget + 1e-3f, $"FitBudget let a sign's memories sum to {already}, past its budget {budget}");

                // visit_goodwill_capped
                int lost = 0, gained = 0;
                int reads = 1 + r.Next(20);
                for (int i = 0; i < reads; i++)
                {
                    int delta = r.Next(-10, 11);
                    int c = RM_GraffitiKernel.VisitCharge(delta, lost, gained);
                    Check(Math.Abs(c) <= Math.Abs(delta), "a visit charge exceeded the read it came from");
                    if (c < 0) lost -= c; else gained += c;
                    Check(lost <= RM_GraffitiKernel.VisitLossCap, $"visit loss {lost} recharged past the cap {RM_GraffitiKernel.VisitLossCap}");
                    Check(gained <= RM_GraffitiKernel.VisitGainCap, $"visit gain {gained} past the cap {RM_GraffitiKernel.VisitGainCap}");
                }
                Check(RM_GraffitiKernel.VisitCharge(-5, RM_GraffitiKernel.VisitLossCap, 0) == 0, "a visit already at the loss cap took more loss (recharged past the cap)");

                // temper_psycho_sensitive_ordinary
                var numb = RM_Temper.Plain; numb.numb = true;
                var combined = RM_GraffitiKernel.Combine(new List<RM_Temper> { numb });
                Check(combined.good == 0f, $"a numb (psychopath) temperament kept its good multiplier at {combined.good}");
                Check(combined.bad == 0f && combined.fine == 0f && combined.ugly == 0f && combined.offended == 0f && combined.lean == RM_Lean.Nothing,
                    "numb did not zero every multiplier / force lean Nothing");

                // craft_beauty_both_ways (the Normal control)
                float normalBeauty = RM_GraffitiKernel.CraftBeauty(RM_GraffitiKernel.Normal);
                Check(normalBeauty == 0f, $"CraftBeauty(Normal) is {normalBeauty}, not 0 (a forced-Normal mark must give equal beauty for every mark)");

                // craft_ceiling_scrawl_poor
                int scrawlCeiling = RM_GraffitiKernel.CraftCeiling(GraffitiForm.Scrawl);
                Check(scrawlCeiling <= RM_GraffitiKernel.Poor, $"a scrawl's craft ceiling is {scrawlCeiling}, above Poor (it is the ugliest thing on the wall)");

                // fight_chance_bounded
                float vRand = (float)r.NextDouble(), tRand = (float)(r.NextDouble() * 4);
                Check(RM_GraffitiKernel.ConfrontFightChance(0f, tRand) == 0f, "a fight chance from zero vanilla factor (a fight from nothing)");
                Check(RM_GraffitiKernel.ConfrontFightChance(vRand, 0f) == 0f, "a fight chance from zero temper (a fight from nothing)");
                float chance = RM_GraffitiKernel.ConfrontFightChance(vRand, tRand);
                Check(chance >= 0f && chance <= RM_GraffitiKernel.ConfrontFightCap + 1e-6f, $"fight chance {chance} out of [0, cap]");
            });
        }

        // ════════════════════════ dream (HanSolo run 2: faction memory, lures, luminous, second looks) ════════════════════════
        // The checks take the rules as arguments so they also run on planted mutants, each of which must go red.
        private static void DreamOne(Random r, Func<bool, bool, int, int, int> dropNow, Func<int, int, int> maxGood,
            Func<bool, bool, bool, bool, int, float, bool> leaves, Func<bool, bool, bool, bool, bool> draws,
            Func<bool, bool, int, int, bool> lumOk, Func<float, float> lumBeauty, Func<int, int, int, bool, int> shown, Func<int, int, bool, int> offered)
        {
            Steps++;
            int ease = RM_GraffitiKernel.MemoryEaseDays * 60000;
            // bar 6: colder while it stands, eases when gone, ends; off = nothing
            int gone = r.Next(-5, ease + 5000);
            int d = dropNow(true, true, gone, ease);
            Check(dropNow(false, true, gone, ease) == 0, "memory switch off still drops goodwill");
            Check(dropNow(true, false, gone, ease) == 0, "a faction that remembers nothing is colder");
            Check(dropNow(true, true, -1, ease) == RM_GraffitiKernel.MemoryColdDrop && RM_GraffitiKernel.MemoryColdDrop > 0, "an insult that stands does not hold the full drop");
            Check(d >= 0 && d <= RM_GraffitiKernel.MemoryColdDrop, $"drop {d} out of range at gone {gone}");
            if (gone >= 0)
            {
                int later = gone + r.Next(0, 20000);
                Check(dropNow(true, true, later, ease) <= d, $"coldness grew after the insult went ({gone} -> {later})");
                Check(dropNow(true, true, ease + r.Next(0, 1000), ease) == 0, "coldness never ends");
                if (gone > 0 && gone < ease / 2) Check(d > 0, $"coldness gone at once (gone {gone})");
                if (gone > ease / 2 && gone < ease) Check(d < RM_GraffitiKernel.MemoryColdDrop, $"no easing by half way (gone {gone}, drop {d})");
            }
            Check(RM_GraffitiKernel.MemoryOver(true, gone, ease) == (gone >= ease), "MemoryOver disagrees with the easing time");
            int bg = r.Next(-100, 101);
            int max = maxGood(bg, d);
            if (d == 0) Check(max >= 100, "a ceiling with no drop");
            else
            {
                Check(max <= bg, $"ceiling {max} above base {bg}");
                Check(max >= bg - RM_GraffitiKernel.MemoryColdDrop, $"ceiling {max} takes more than the drop from {bg}");
                Check(max >= -100, "ceiling under -100");
                if (bg > -75) Check(max > -75, $"the ceiling alone turns a faction hostile (base {bg}, max {max})");
                if (bg >= -55) Check(max == bg - d, $"ceiling {max} is not base {bg} less drop {d}");
            }
            // bar 7
            bool pOn = r.Next(4) > 0, tOn = r.Next(4) > 0, lOn = r.Next(4) > 0, hostile = r.Next(4) > 0;
            int standing = r.Next(3) == 0 ? r.Next(1, 3) : 0;
            float roll = (float)r.NextDouble();
            bool lv = leaves(pOn, tOn, lOn, hostile, standing, roll);
            if (!pOn || !tOn || !lOn || !hostile || standing > 0) Check(!lv, "a lure left with a switch off, by a non-hostile hand, or beside a standing lure of that faction");
            if (pOn && tOn && lOn && hostile && standing == 0) Check(lv == (roll < RM_GraffitiKernel.LureChance), "the lure roll is not honoured");
            bool on = r.Next(4) > 0, onWall = r.Next(4) > 0, crossed = r.Next(2) == 0, same = r.Next(3) > 0;
            bool dr = draws(on, onWall, crossed, same);
            if (!on || !onWall || !same) Check(!dr, "a lure draws with the switch off, off its wall (scrubbed or painted over), or another faction's raid");
            else Check(dr, crossed ? "crossing a lure out stopped it (the owner: it must not)" : "a standing lure does not draw its faction");
            // nearest edge cell
            int n = r.Next(0, 9);
            var ds = new List<long>(); var ts = new List<int>();
            for (int i = 0; i < n; i++) { ds.Add(r.Next(0, 6)); ts.Add(r.Next(0, 4)); }
            int best = RM_GraffitiKernel.NearestIndex(ds, ts);
            Check((best < 0) == (n == 0), "NearestIndex none/some");
            for (int i = 0; i < n && best >= 0; i++) Check(ds[best] < ds[i] || (ds[best] == ds[i] && ts[best] <= ts[i]), "NearestIndex is not the nearest");
            // bar 8
            bool lumOn = r.Next(4) > 0, colonist = r.Next(4) > 0; int art = r.Next(0, 21), pig = r.Next(0, 8);
            bool ok = lumOk(lumOn, colonist, art, pig);
            if (!colonist) Check(!ok, "a raider's or stranger's mark may be luminous");
            if (!lumOn) Check(!ok, "luminous with the switch off");
            if (art < RM_GraffitiKernel.LuminousMinArtistic || pig < RM_GraffitiKernel.LuminousPigmentPerMark) Check(!ok, "luminous without the skill or the pigment");
            if (lumOn && colonist && art >= RM_GraffitiKernel.LuminousMinArtistic && pig >= RM_GraffitiKernel.LuminousPigmentPerMark) Check(ok, "a trained colonist with pigment refused");
            float plain = (float)(r.NextDouble() * 60 - 20);
            float lb = lumBeauty(plain);
            Check(lb >= plain + 5f, $"luminous {lb} is not much more beautiful than plain {plain}");
            if (plain >= 4f) Check(lb >= plain * 1.5f, $"fine luminous work {lb} is not much more than plain {plain}");
            float plain2 = plain + (float)r.NextDouble() * 5f;
            Check(lumBeauty(plain2) >= lb, "luminous beauty not monotone in the plain mark's");
            // bars 9 and 11
            int pics = r.Next(1, 7), orig = r.Next(0, 5), variant = r.Next(-1, 9);
            foreach (bool sl in new[] { true, false })
            {
                int sh = shown(variant, pics, orig, sl);
                Check(sh >= 0 && sh < pics, $"look {sh} of {pics} does not exist");
                int of = offered(pics, orig, sl);
                Check(of >= 1 && of <= pics, $"offered {of} of {pics}");
                if (!sl && orig > 0 && orig < pics) { Check(sh < orig, "second looks off shows a second look"); Check(of == orig, "second looks off offers a second look"); }
                if (sl) { Check(of == pics, "second looks on does not offer every picture"); if (variant >= 0 && variant < pics) Check(sh == variant, "second looks on shows another picture than the mark's own"); }
                if (variant >= 0 && variant < Math.Min(pics, orig > 0 ? orig : pics)) Check(sh == variant, "an original look changed with the switch");
            }
            float shim = RM_GraffitiKernel.Shimmer(r.NextDouble() * 5000, r.Next());
            Check(shim >= 0f && shim <= 1f && !float.IsNaN(shim), $"shimmer {shim}");
        }

        private static List<string> Dream(int n, int seed)
        {
            Func<bool, bool, int, int, int> dn = RM_GraffitiKernel.MemoryDropNow;
            Func<int, int, int> mg = RM_GraffitiKernel.MemoryMaxGoodwill;
            Func<bool, bool, bool, bool, int, float, bool> lv = RM_GraffitiKernel.LeavesLure;
            Func<bool, bool, bool, bool, bool> dr = RM_GraffitiKernel.LureDraws;
            Func<bool, bool, int, int, bool> lo = RM_GraffitiKernel.LuminousAllowed;
            Func<float, float> lb = RM_GraffitiKernel.LuminousBeauty;
            Func<int, int, int, bool, int> sh = RM_GraffitiKernel.LookShown;
            Func<int, int, bool, int> of = RM_GraffitiKernel.LooksOffered;
            var fails = Loop("dream", Math.Max(n, 1), seed, r => DreamOne(r, dn, mg, lv, dr, lo, lb, sh, of));
            // the shimmer must move: over ten seconds a glint is both dim and bright
            for (int g = 0; g < 50; g++)
            {
                float lo2 = 1f, hi2 = 0f;
                for (int i = 0; i < 400; i++) { float v = RM_GraffitiKernel.Shimmer(i * 0.025, g * 7919); lo2 = Math.Min(lo2, v); hi2 = Math.Max(hi2, v); }
                if (hi2 - lo2 < 0.4f) fails.Add($"glint {g} does not shimmer (range {lo2}..{hi2})");
            }
            var mutants = new (string name, Action<Random> run)[]
            {
                ("memory never eases", r => DreamOne(r, (a, b, c, e) => a && b ? RM_GraffitiKernel.MemoryColdDrop : 0, mg, lv, dr, lo, lb, sh, of)),
                ("memory ignores its switch", r => DreamOne(r, (a, b, c, e) => dn(true, b, c, e), mg, lv, dr, lo, lb, sh, of)),
                ("memory forgotten the moment it goes", r => DreamOne(r, (a, b, c, e) => c >= 0 ? 0 : dn(a, b, c, e), mg, lv, dr, lo, lb, sh, of)),
                ("ceiling can turn them hostile", r => DreamOne(r, dn, (b, d) => d <= 0 ? 100 : Math.Max(-100, b - d), lv, dr, lo, lb, sh, of)),
                ("ceiling takes double", r => DreamOne(r, dn, (b, d) => d <= 0 ? 100 : mg(b, d) - d, lv, dr, lo, lb, sh, of)),
                ("lure beside a standing lure", r => DreamOne(r, dn, mg, (a, b, c, d, e, f) => lv(a, b, c, d, 0, f), dr, lo, lb, sh, of)),
                ("lure with lures off", r => DreamOne(r, dn, mg, (a, b, c, d, e, f) => lv(a, b, true, d, e, f), dr, lo, lb, sh, of)),
                ("crossing out stops a lure", r => DreamOne(r, dn, mg, lv, (a, b, c, d) => a && b && !c && d, lo, lb, sh, of)),
                ("a scrubbed lure still draws", r => DreamOne(r, dn, mg, lv, (a, b, c, d) => a && d, lo, lb, sh, of)),
                ("any faction's lure draws", r => DreamOne(r, dn, mg, lv, (a, b, c, d) => a && b, lo, lb, sh, of)),
                ("raiders paint luminous", r => DreamOne(r, dn, mg, lv, dr, (a, b, c, d) => lo(a, true, c, d), lb, sh, of)),
                ("luminous without pigment", r => DreamOne(r, dn, mg, lv, dr, (a, b, c, d) => lo(a, b, c, 99), lb, sh, of)),
                ("luminous is no more beautiful", r => DreamOne(r, dn, mg, lv, dr, lo, p => p + 1f, sh, of)),
                ("second looks ignore their switch", r => DreamOne(r, dn, mg, lv, dr, lo, lb, (v, p, o, s) => sh(v, p, o, true), of)),
                ("second looks offered when off", r => DreamOne(r, dn, mg, lv, dr, lo, lb, sh, (p, o, s) => p)),
            };
            foreach (var m in mutants)
            {
                var hit = Loop("dream mutant", Math.Max(n / 4, 1), seed, m.run);
                Console.WriteLine($"  dream mutant '{m.name}': {(hit.Count > 0 ? "RED (caught)" : "GREEN (survived)")}");
                if (hit.Count == 0 && n >= 1000) fails.Add($"dream mutant '{m.name}' survived every check: the family is blind to it");
            }
            return fails;
        }

        // ════════════════════════ v020 (HanSolo run 2: the 0.2.0 repairs) ════════════════════════
        private static List<string> V020(int n, int seed)
        {
            return Loop("v020", Math.Max(n, 1), seed, r =>
            {
                Steps++;
                // bar 5: no push, however bad, makes a raid's size or timing NaN, infinite or out of range
                float[] bad = { float.NaN, float.PositiveInfinity, float.NegativeInfinity, -1f, 0f, 1e30f, (float)(r.NextDouble() * 10 - 3) };
                foreach (float b in bad)
                {
                    float sane = RM_GraffitiKernel.SanePush(b);
                    Check(sane >= RM_GraffitiKernel.PushMin && sane <= RM_GraffitiKernel.PushMax, $"SanePush({b}) = {sane} is outside the slider");
                    int marks = r.Next(1, 5);
                    float f = RM_GraffitiKernel.PressureFactor(true, marks, b);
                    Check(!float.IsNaN(f) && f >= 1f && f <= RM_GraffitiKernel.PushMax, $"PressureFactor(push {b}) = {f}");
                    float pts = RM_GraffitiKernel.PressurePoints(1000f, true, RM_PressureMode.Larger, marks, b);
                    Check(!float.IsNaN(pts) && pts >= 1000f && pts <= 1000f * RM_GraffitiKernel.PushMax + 0.01f, $"raid points with push {b} = {pts}");
                    int t = RM_GraffitiKernel.PressureReturnTicks(60000, true, RM_PressureMode.Sooner, marks, b);
                    Check(t > 0 && t <= RM_GraffitiKernel.SoonerBaseDays * 60000, $"return ticks with push {b} = {t}");
                }
                Check(RM_GraffitiKernel.SanePush(float.NaN) == RM_GraffitiKernel.PushDefault, "a NaN push comes back as the shipped push");
                int iv = RM_GraffitiKernel.SanePaintInterval(r.Next(-5000, 5000));
                Check(iv >= 60 && iv <= 1000, "paint interval out of the slider");

                // bar 2: at any two ages, a scrawl never inspects as prettier than a tally of the same craft; and fading never makes ugly work prettier
                int craft = r.Next(0, 7);
                float fs = (float)r.NextDouble(), ft = (float)r.NextDouble();
                if (r.Next(4) == 0) fs = 1f; if (r.Next(4) == 0) ft = 0f;
                int cs = Math.Min(craft, RM_GraffitiKernel.CraftCeiling(GraffitiForm.Scrawl)), ct = Math.Min(craft, RM_GraffitiKernel.CraftCeiling(GraffitiForm.Glyph));
                float scrawl = RM_GraffitiKernel.WornBeauty(RM_GraffitiKernel.MarkBeauty(GraffitiForm.Scrawl, cs), fs);
                float tally = RM_GraffitiKernel.WornBeauty(RM_GraffitiKernel.MarkBeauty(GraffitiForm.Glyph, ct), ft);
                Check(Math.Round(scrawl) < Math.Round(tally), $"craft {craft}: scrawl faded {fs} inspects {scrawl}, tally faded {ft} inspects {tally}");
                float made = (float)(r.NextDouble() * 40 - 12), f1 = (float)r.NextDouble(), f2 = (float)r.NextDouble();
                float w1 = RM_GraffitiKernel.WornBeauty(made, Math.Min(f1, f2)), w2 = RM_GraffitiKernel.WornBeauty(made, Math.Max(f1, f2));
                Check(w2 <= w1 + 1e-5f, $"beauty {made} rose with wear: {w1} -> {w2}");
                Check(RM_GraffitiKernel.WornBeauty(made, 0f) == made, "fresh paint is worth what it was made");
                Check(!float.IsNaN(RM_GraffitiKernel.WornBeauty(made, float.NaN)), "NaN fade");

                // bar 1: two marks each painted no wider than OrderRoom leaves them never overlap
                int apart = r.Next(1, 7);
                float wa = 1f + r.Next(0, 5) * 0.5f, wb = 1f + r.Next(0, 5) * 0.5f;       // what each order expects of the other (named width, or 1 for Any)
                float roomA = RM_GraffitiKernel.OrderRoom(apart, wb), roomB = RM_GraffitiKernel.OrderRoom(apart, wa);
                float paintedA = Math.Min(wa, roomA), paintedB = Math.Min(wb, roomB);
                // the neighbour is painted no wider than it was expected to be, so A within roomA clears it
                Check(!RM_GraffitiKernel.WallMarksOverlap(apart, paintedA / 2f, wb / 2f) || paintedA <= 0f, $"orders {apart} apart: A {paintedA} wide lies over B {wb} wide");
                Check(!RM_GraffitiKernel.WallMarksOverlap(apart, paintedB / 2f, paintedA / 2f) || paintedA <= 0f || paintedB <= 0f, "both painted to their room still overlap");
                Check(RM_GraffitiKernel.OrderRoom(1, 1f) >= 1f, "two Any orders side by side must each have room for a one-cell mark");

                // review C-F1 (0.2.2): a job the giver offers never ends with the order unchanged (it would be offered again at once, ten times a tick)
                bool named = r.Next(2) == 0, may = r.Next(2) == 0, fits = r.Next(2) == 0;
                bool noMark = named ? !may : !fits;
                if (RM_GraffitiKernel.GiverOffers(named, may) && noMark)
                    Check(RM_GraffitiKernel.SpendOrderWithoutMark(named), $"an offered order (named {named}, hand may {may}, a mark fits {fits}) found no mark and was kept: the job loops");
                if (named && !may) Check(!RM_GraffitiKernel.GiverOffers(named, may), "a named order is offered to a hand that may not paint it");

                // bar 3: a confrontation starts only with a painter who can answer
                bool d = r.Next(2) == 0, m = r.Next(2) == 0, dr = r.Next(2) == 0, a = r.Next(2) == 0;
                Check(RM_GraffitiKernel.ConfrontCanStart(d, m, dr, a) == !(d || m || dr || a), "ConfrontCanStart");
            });
        }

        // ════════════════════════ v023 (HanSolo review of 0.2.2: every fault it found, read as a bar) ════════════════════════
        // Facts from the 1.7.5028 decompile (PawnsArrivalModeWorker_*.cs, RaidStrategies.xml): worker, used by a raid strategy, Arrive reads
        // parms.spawnCenter, TryResolveRaidSpawnCenter overwrites it.
        private static readonly (string worker, bool raid, bool arriveUsesCentre, bool resolveOverwrites)[] ArrivalFacts =
        {
            ("PawnsArrivalModeWorker_EdgeWalkIn", true, true, false),
            ("PawnsArrivalModeWorker_EdgeDrop", true, true, false),
            ("PawnsArrivalModeWorker_EdgeWalkInGroups", true, false, false),
            ("PawnsArrivalModeWorker_EdgeDropGroups", true, false, false),
            ("PawnsArrivalModeWorker_CenterDrop", true, false, false),
            ("PawnsArrivalModeWorker_RandomDrop", true, false, false),
            ("PawnsArrivalModeWorker_EmergeFromWater", true, false, true),
            ("PawnsArrivalModeWorker_EdgeWalkInDarkness", true, true, true),
            ("PawnsArrivalModeWorker_EdgeWalkInDistributed", true, false, false),
            ("PawnsArrivalModeWorker_EdgeWalkInDistributedGroups", true, false, false),
            ("PawnsArrivalModeWorker_EdgeWalkInHateChanters", false, false, false),
            ("PawnsArrivalModeWorker_ClusterDrop", false, false, false),
            ("PawnsArrivalModeWorker_SpecificLocationDrop", false, false, false),
        };

        // Points factor curves of the vanilla modes (Core PawnsArrivalModes.xml, Anomaly), as (points, factor) pairs; none = 1.
        private static float CurveOf(string worker, float pts)
        {
            float Lerp(float x0, float y0, float x1, float y1) { float t = Math.Max(0f, Math.Min(1f, (pts - x0) / (x1 - x0))); return y0 + (y1 - y0) * t; }
            switch (worker)
            {
                case "PawnsArrivalModeWorker_EdgeWalkInGroups": case "PawnsArrivalModeWorker_EdgeDropGroups": return 0.9f;
                case "PawnsArrivalModeWorker_CenterDrop": return Lerp(0, 0.5f, 5000, 0.3f);
                case "PawnsArrivalModeWorker_RandomDrop": return Lerp(0, 0.7f, 5000, 0.45f);
                default: return 1f;
            }
        }

        private static readonly (string id, Action<Random> one)[] V023Items =
        {
            // F1, bar 1 (no mark goes over a neighbour's unordered): an Any order beside standing marks, painted to its room, never overlaps one.
            ("F1", r =>
            {
                {
                    int k = r.Next(-4, 5); if (k == 0 && r.Next(2) == 0) k = r.Next(1, 4);
                    float w = 1f + r.Next(0, 7) * 0.5f;                 // the neighbour's width: 1..4 cells (Piece is 3)
                    bool own = r.Next(3) == 0; float ownW = 1f + r.Next(0, 3) * 0.5f;
                    if (k == 0) own = false;                             // the neighbour is the mark on the own cell then: tested as `own`
                    float beside = RM_GraffitiKernel.BareRoomBeside(k, w);
                    float withOwn = own ? 0f : beside;
                    float room = RM_GraffitiKernel.AnyOrderRoom(withOwn, beside, own ? ownW : 0f);
                    Check(!float.IsNaN(room) && room >= 0f, $"F1: room {room}");
                    // what is painted: a mark no wider than the room (FitFor squeezes to it, never wider: the pick's narrowest fit must fit)
                    float painted = room;
                    if (painted > 0.01f)
                        Check(!RM_GraffitiKernel.WallMarksOverlap(k, painted / 2f, w / 2f), $"F1: Any order {k} cells from a {w}-wide mark (own mark {own}) painted {painted} wide covers it (room {room}, bare {beside})");
                }
            }),
            // C6: a named order is refused when its mark would reach a luminous mark beside it; one on the luminous mark's own cell goes over on purpose
            ("C6", r =>
            {
                {
                    int k = r.Next(-4, 5); float ow = 1f + r.Next(0, 7) * 0.5f, mw = 1f + r.Next(0, 5) * 0.5f; bool lum = r.Next(2) == 0;
                    bool refused = RM_GraffitiKernel.OrderCoversLuminous(k, ow, mw, lum);
                    bool covers = k != 0 && RM_GraffitiKernel.WallMarksOverlap(k, ow / 2f, mw / 2f);
                    Check(refused == (lum && covers), $"C6: order {ow} wide {k} cells from a {(lum ? "luminous" : "plain")} {mw}-wide mark: refused {refused}, covers {covers}");
                }
            }),
            // F2, bar 7 side effect: a lure moves a raid, never resizes it. Priced by the rolled mode whenever the lure swapped it.
            ("F2", r =>
            {
                {
                    var f = ArrivalFacts[r.Next(ArrivalFacts.Length)];
                    int act = RM_GraffitiKernel.LureActionOf(f.worker);
                    bool swapped = act == RM_GraffitiKernel.LureSwapWalk || act == RM_GraffitiKernel.LureSwapDrop;
                    string to = act == RM_GraffitiKernel.LureSwapWalk ? "PawnsArrivalModeWorker_EdgeWalkIn" : "PawnsArrivalModeWorker_EdgeDrop";
                    float pts = (float)(r.NextDouble() * 9000 + 35);
                    bool inRaid = r.Next(5) != 0;
                    bool rolled = RM_GraffitiKernel.PriceByRolledMode(inRaid, swapped, true);
                    float unlured = pts * CurveOf(f.worker, pts);
                    float lured = pts * CurveOf(swapped ? (rolled ? f.worker : to) : f.worker, pts);
                    if (inRaid) Check(Math.Abs(lured - unlured) < 0.01f, $"F2: {f.worker} at {pts:0} points: lured raid priced {lured:0}, unlured {unlured:0}");
                    // never outside a raid's own pricing, nor for a raid no lure swapped (a quest pricing an edge drop is an edge drop)
                    Check(!RM_GraffitiKernel.PriceByRolledMode(false, true, true), "F2: a lured price outlived its raid");
                    Check(!RM_GraffitiKernel.PriceByRolledMode(true, false, true), "F2: an unlured raid priced as if lured");
                    Check(!RM_GraffitiKernel.PriceByRolledMode(true, true, false), "F2: a price asked for another mode was changed");
                }
            }),
            // P21, bar 7: every arrival a raid strategy can roll is drawn by a lure, the right way for how its worker reads the centre
            ("P2-1", r =>
            {
                foreach (var f in ArrivalFacts)
                {
                    int act = RM_GraffitiKernel.LureActionOf(f.worker);
                    if (!f.raid) continue;
                    int want = !f.arriveUsesCentre ? -1 : (f.resolveOverwrites ? RM_GraffitiKernel.LureSkip : RM_GraffitiKernel.LureKeep);
                    if (want == -1) Check(act == RM_GraffitiKernel.LureSwapWalk || act == RM_GraffitiKernel.LureSwapDrop, $"P2-1: {f.worker} ignores a centre but a lure does {act}");
                    else Check(act == want, $"P2-1: {f.worker}: lure action {act}, wants {want}");
                    bool drop = f.worker.Contains("Drop");
                    if (want == -1) Check((act == RM_GraffitiKernel.LureSwapDrop) == drop, $"P2-1: {f.worker} swapped to the wrong kind ({act})");
                }
            }),
            // F3, bar 11 (off means off): with lures off, a lure is not called one
            ("F3", r =>
            {
                {
                    bool on = r.Next(2) == 0, isLure = r.Next(2) == 0;
                    Check(RM_GraffitiKernel.LureShown(on, isLure) == (on && isLure), $"F3: lures {on}, a lure {isLure}: shown {RM_GraffitiKernel.LureShown(on, isLure)}");
                }
            }),
            // F4, bar 11: with luminous off a luminous mark weathers like plain paint; a plain permanent mark (none made today) stays so
            ("F4", r =>
            {
                {
                    bool perm = r.Next(2) == 0, lum = r.Next(2) == 0, on = r.Next(2) == 0;
                    bool want = perm && (!lum || on);
                    Check(RM_GraffitiKernel.PermanentNow(perm, lum, on) == want, $"F4: permanent {perm} luminous {lum} switch {on}: permanent now {!want}");
                }
            }),
            // F5, bar 6: an insult to a faction that its visitors read while memory is on is remembered, whether or not they read it before
            ("F5", r =>
            {
                {
                    bool on = r.Next(2) == 0, them = r.Next(2) == 0, def = r.Next(2) == 0, ours = r.Next(2) == 0, first = r.Next(2) == 0;
                    Check(RM_GraffitiKernel.RemembersAtRead(on, them, def, ours, first) == (on && them && !def && ours), $"F5: on {on} theirs {them} defaced {def} ours {ours} first {first}");
                }
            }),
            // F6, 0.1.0 bar art_skill: a poor or awful mural moves nobody; Normal or better does
            ("F6", r =>
            {
                {
                    int craft = r.Next(0, 7); bool has = r.Next(4) != 0;
                    RM_Meaning m = RM_GraffitiKernel.MuralMeaning(has, craft);
                    bool moving = m == RM_Meaning.Beauty;
                    Check(moving == (!has || craft >= RM_GraffitiKernel.Normal), $"F6: mural craft {craft} (has {has}) means {m}");
                    if (has && craft < RM_GraffitiKernel.Normal)
                    {
                        RM_Viewer v = new RM_Viewer { kind = r.Next(2) == 0, opinionOfMaker = r.Next(-100, 101) };
                        Check(RM_GraffitiKernel.ReactionOf(m, v) != RM_Reaction.Moved, $"F6: an awful mural moved a viewer (craft {craft})");
                    }
                }
            }),
            // P2-2: one mockery of one person per cooldown, a reply in paint included
            ("P2-2", r =>
            {
                {
                    bool due = r.Next(2) == 0, standing = r.Next(2) == 0, clean = r.Next(2) == 0;
                    int act = RM_GraffitiKernel.ReplyNow(due, standing, clean);
                    if (!due) Check(act != RM_GraffitiKernel.ReplyPaint, "P2-2: a reply painted inside the mockery cooldown");
                    else Check(act == RM_GraffitiKernel.ReplyPaint, "P2-2: a due reply was not painted");
                    if (act == RM_GraffitiKernel.ReplyDeface) Check(standing && clean, "P2-2: crossed out a mark that is gone, or by a hand that won't clean");
                }
            }),
            // C2: a grudge's rag or brush is cleaning work, and keeps the player's work settings
            ("C2", r =>
            {
                {
                    bool dis = r.Next(2) == 0, ws = r.Next(4) != 0, active = r.Next(2) == 0;
                    Check(RM_GraffitiKernel.GrudgeCleanAllowed(dis, ws, active) == (!dis && (!ws || active)), $"C2: disabled {dis} settings {ws} active {active}");
                }
            }),
            // home, bar 7: lures only on a player's home
            ("home", r =>
            {
                {
                    bool home = r.Next(2) == 0;
                    Check(RM_GraffitiKernel.LureMapAllowed(home) == home, $"lead: lure painted on a map that is home {home}");
                }
            }),
            // unspawned, bar 3: a confrontation waits for a painter carried off or in a pod; drops for one dead, destroyed, missing or on another map
            ("unspawned", r =>
            {
                {
                    bool miss = r.Next(5) == 0, dead = r.Next(4) == 0, gone = r.Next(6) == 0, spawned = r.Next(2) == 0, same = r.Next(3) != 0;
                    bool want = miss || dead || gone || (spawned && !same);
                    Check(RM_GraffitiKernel.GrudgePainterGone(miss, dead, gone, spawned, same) == want, $"lead: painter missing {miss} dead {dead} destroyed {gone} spawned {spawned} same map {same}");
                }
            }),
            // C1, bar 10 (reads at play zoom): on a mark 1.35 wide or less (every tag, glyph, sigil and faction insult) the signature is at most 0.4 of the mark (the review: "nearly as big as
            // the mark"), and stays legible (0.3 cell, our own floor); wider marks keep the 0.2.2 signature; never larger on a narrower mark
            ("C1", r =>
            {
                {
                    float w = (float)(r.NextDouble() * 4 + 0.5);
                    float s = RM_GraffitiKernel.SignatureWidth(w);
                    if (w <= 1.35f) Check(s <= 0.4f * w + 1e-4f && s >= Math.Min(0.3f, 0.4f * w) - 1e-4f, $"C1: signature {s:0.00} on a {w:0.00}-wide mark");
                    else Check(Math.Abs(s - Math.Min(w * 0.64f, 0.85f)) < 1e-4f, $"C1: signature on a wide mark changed: {s}");
                    float w2 = w + (float)r.NextDouble();
                    Check(RM_GraffitiKernel.SignatureWidth(w2) >= s - 1e-4f, $"C1: signature shrank on the wider mark {w2}");
                }
            }),
            // an awful mark whose def has its own awful drawings shows one of those, and no better hand ever does
            ("AWFUL", r =>
            {
                for (int q = RM_GraffitiKernel.Awful; q <= RM_GraffitiKernel.Legendary; q++)
                {
                    Check(!RM_GraffitiKernel.AwfulDrawing(q, false), $"AWFUL: quality {q} with no awful drawings asked for one");
                    Check(RM_GraffitiKernel.AwfulDrawing(q, true) == (q == 0), $"AWFUL: quality {q} shows the wrong kind of drawing");
                }
            }),
            // C5: a wall rebuilt in place keeps its marks; a wall gone for good, or not rebuilt in the grace, takes them
            ("C5", r =>
            {
                {
                    int t = r.Next(0, 3 * RM_GraffitiKernel.RebuildGraceTicks);
                    bool wall = r.Next(3) == 0, rebuild = r.Next(2) == 0;
                    int fate = RM_GraffitiKernel.HeldMarkFate(wall, rebuild, t);
                    int want = t > RM_GraffitiKernel.RebuildGraceTicks ? RM_GraffitiKernel.HoldLost : wall ? RM_GraffitiKernel.HoldRestore : rebuild ? RM_GraffitiKernel.HoldKeep : RM_GraffitiKernel.HoldLost;
                    Check(fate == want, $"C5: wall {wall} rebuild {rebuild} held {t}: fate {fate}, wants {want}");
                }
            }),
        };

        private static List<string> V023(int n, int seed)
        {
            var fails = new List<string>();
            foreach (var it in V023Items)
            {
                var f = Loop("v023 " + it.id, Math.Max(n / V023Items.Length, 1), seed, r => { Steps++; it.one(r); });
                Console.WriteLine($"  v023 {it.id}: {Math.Max(n / V023Items.Length, 1)} cases, {(f.Count == 0 ? "GREEN" : "RED")}");
                fails.AddRange(f);
            }
            // C4: the two raider switches say different things: only the lure switch says "lure"
            if (RM_GraffitiKernel.BreachSwitchLabel.ToLowerInvariant().Contains("lure")) fails.Add($"C4: the breach switch '{RM_GraffitiKernel.BreachSwitchLabel}' says lure beside '{RM_GraffitiKernel.LureSwitchLabel}'");
            // C3: with a lure among the marks, the letter must not leave "cross out" as the whole cure
            string withLure = RM_GraffitiKernel.PressureAdvice(true), without = RM_GraffitiKernel.PressureAdvice(false);
            if (!withLure.Contains("lure") || !withLure.Contains("crossing it out won't")) fails.Add("C3: pressure advice with a lure standing says cross out lifts the threat, no word on the lure: " + withLure);
            if (without.Contains("lure")) fails.Add("C3: advice speaks of a lure where there is none");
            if (!NamesCure(without)) fails.Add("C3: the push is lifted by scrub or cross-out; the advice lost it");
            Console.WriteLine($"  v023 worst: checked {ArrivalFacts.Length} arrival workers per case");
            return fails;
        }

        // ════════════════════════ v024: the review of 0.2.3 (F1-F7, F9, F10). Built with GRAFFITI_RED_023 the kernel decides as 0.2.3 did,
        // and each item reads RED; without it, GREEN. Worst values are printed per item. ════════════════════════
        private static double v024Worst;
        private static string v024WorstWhat = "-";
        private static void V024Worst(double v, string what) { if (v > v024Worst) { v024Worst = v; v024WorstWhat = what; } }

        private static readonly (string id, Action<Random> one)[] V024Items =
        {
            // F1, bar 7 (a forced lure goes up): among the raider's nearby wall cells, if any fits the lure (room >= its narrowest fit, 1.5 x
            // MinFit 0.8 = 1.2; WallRoom gives 1, 2 on a side face, 3, 5, 7) with no lure within reach, a cell is found, and every cell offered fits.
            ("F1", r =>
            {
                int n = r.Next(1, 30);
                float need = 1.5f * 0.8f;
                float[] roomsOf = { 1f, 1f, 2f, 3f, 5f, 7f };
                var rooms = new List<float>(); var marked = new List<bool>(); var near = new List<bool>();
                for (int i = 0; i < n; i++) { rooms.Add(roomsOf[r.Next(roomsOf.Length)]); marked.Add(r.Next(3) == 0); near.Add(r.Next(5) == 0); }
                if (r.Next(2) == 0) { rooms[0] = 1f; }                  // the finder's first cell a wall's end: the 0.2.3 loss
                var pool = RM_GraffitiKernel.LureCells(rooms, marked, near, need);
                bool any = false, anyBare = false;
                for (int i = 0; i < n; i++) if (rooms[i] >= need && !near[i]) { any = true; if (!marked[i]) anyBare = true; }
                Check(pool.Count > 0 == any, $"F1: {n} wall cells, one fits {any}, offered {pool.Count}: the owed lure dropped");
                foreach (int i in pool)
                {
                    Check(rooms[i] >= need && !near[i], $"F1: offered a cell of room {rooms[i]} (needs {need}) or by a lure ({near[i]})");
                    if (anyBare) Check(!marked[i], "F1: a marked cell offered while a bare one fits");
                }
                V024Worst(0, "F1");
            }),
            // F2, bar 7 and owner 2026-11-07 ("Crossing out a lure shouldn't stop it"): the player's cross-out order on a mark crosses it out,
            // and the crossed-out lure still draws.
            ("F2", r =>
            {
                bool cross = r.Next(2) == 0, there = r.Next(2) == 0;
                bool acts = RM_GraffitiKernel.CrossOutOrderActs(cross, there);
                Check(acts == (cross && there), $"F2: cross-out order {cross} on a mark {there}: crosses it out {acts}");
                if (acts) Check(RM_GraffitiKernel.LureDraws(true, true, true, true), "F2: a crossed-out lure stopped drawing");
            }),
            // F3, the tooltip's word "weather like plain paint" from the switch going off: a luminous mark of any age, looked at while on any
            // number of times, then off: its wear d days after is d/life (to float error), never its whole age.
            ("F3", r =>
            {
                float life = 2f + (float)r.NextDouble() * 60f;
                float age = (float)r.NextDouble() * life * 12f;          // up to twelve plain lives old when the switch goes off
                int looksOn = r.Next(0, 6);
                float wear = -1f; bool reckoned = false; float t = 0f;
                for (int i = 0; i < looksOn; i++)
                {
                    float step = age * (float)r.NextDouble() / Math.Max(looksOn, 1);
                    t += step;
                    wear = RM_GraffitiKernel.WearNow(true, true, wear, reckoned, t, reckoned ? step : 0f, life);
                    reckoned = true;
                }
                // off: a look at the moment, then d days on
                float lag = (float)r.NextDouble() * 0.2f * life;          // the first look after off comes up to a fifth of a life late
                float atOff = age;
                wear = RM_GraffitiKernel.WearNow(true, true, wear, reckoned, atOff, reckoned ? atOff - t : 0f, life);     // the last look while on
                reckoned = true;
                wear = RM_GraffitiKernel.WearNow(false, true, wear, reckoned, atOff + lag, lag, life);
                double err = Math.Abs(wear - lag / life);
                V024Worst(err, $"F3 life {life:F1} age {age:F1}");
                Check(err < 1e-4, $"F3: a luminous mark {age:F1} days old (life {life:F1}) worn {wear:F3} a {lag:F1}-day look after the switch went off; wants {lag / life:F3}");
                // a plain mark is untouched: first look, its whole age
                float plain = RM_GraffitiKernel.WearNow(false, false, -1f, false, age, 0f, life);
                Check(Math.Abs(plain - age / life) < 1e-4, $"F3: a plain mark's first wear {plain} is not its age {age / life}");
                // a 0.2.3 save's luminous mark (never reckoned) found with the switch already off starts at 0, not its age
                float saved = RM_GraffitiKernel.WearNow(false, true, -1f, false, age, 0f, life);
                Check(saved == 0f, $"F3: a luminous mark from a 0.2.3 save, switch off, starts worn {saved}");
            }),
            // F4: a luminous order with the switch off is not worked; any other order is.
            ("F4", r =>
            {
                bool on = r.Next(2) == 0, lum = r.Next(2) == 0;
                bool worked = RM_GraffitiKernel.LuminousOrderWorked(on, lum);
                Check(worked == (on || !lum), $"F4: switch on {on}, luminous order {lum}: worked {worked}");
            }),
            // F5: nobody paints the player's mark about themselves; anyone else may.
            ("F5", r =>
            {
                bool self = r.Next(2) == 0;
                Check(RM_GraffitiKernel.GiverOffersAbout(self) == !self, $"F5: painter is the subject {self}: offered {RM_GraffitiKernel.GiverOffersAbout(self)}");
            }),
            // F6 (raid_mark_troubles) and F7: no grudge walks out to a hostile painter; against one it scrubs their standing mark; a lure is
            // never scrubbed on a grudge; a friendly painter's grudge is as before.
            ("F6", r =>
            {
                var a = (RM_Answer)r.Next(5); bool hostile = r.Next(2) == 0, standing = r.Next(2) == 0, kept = standing && r.Next(2) == 0;
                RM_Answer got = RM_GraffitiKernel.GrudgeAnswer(a, hostile, standing, kept);
                if (hostile) Check(got != RM_Answer.Confront, $"F6: {a} against a hostile painter stays a confrontation");
                if (hostile && a == RM_Answer.Confront) Check(standing ? got != RM_Answer.None : got == RM_Answer.None, $"F6: confront of a hostile, mark standing {standing}: {got}");
                if (kept) Check(got != RM_Answer.Scrub, $"F7: a grudge scrubs a lure ({a} -> {got})");
                if (!hostile && !kept) Check(got == a, $"F6: a grudge against a friend changed {a} -> {got}");
            }),
            // F7: a lure (lures on) is kept from every clean but the player's own order, whatever the own/devotional switch; lures off, or not
            // a lure, the 0.2.3 protection stands.
            ("F7", r =>
            {
                bool[] f = new bool[9];
                for (int i = 0; i < 9; i++) f[i] = r.Next(2) == 0;
                f[2] = f[3] = f[2] || r.Next(3) > 0;                     // mostly real marks with an extension
                bool prot = RM_GraffitiKernel.ProtectsFromAutoClean(f[0], f[1], f[2], f[3], f[4], f[5], f[6], f[7], f[8]);
                bool old = RM_GraffitiKernel.ProtectsFromAutoClean(f[0], f[1], f[2], f[3], f[4], f[5], f[6]);
                bool lure = f[2] && f[3] && f[7] && f[8];
                Check(prot == (lure ? !f[0] : old), $"F7: ProtectsFromAutoClean({string.Join(",", f)}) = {prot}");
                if (f[0]) Check(!prot, "F7: the player's forced clean was blocked");
                Check(RM_GraffitiKernel.LureKept(false, true, true) && !RM_GraffitiKernel.LureKept(true, true, true) && !RM_GraffitiKernel.LureKept(false, false, true),
                    "F7: a lure is kept from the rounds and a fit, not from the player's order, and not with lures off");
            }),
            // F9, bar 9: only a signature tag is in the painter's fixed hand; a mockery, tribute, memorial or cross-out (Tag form, unpigmented)
            // is chosen as any mark is. With PickFree, a wall of k such marks by one painter shows min(k, looks) different pictures.
            ("F9", r =>
            {
                bool tagForm = r.Next(2) == 0, pig = r.Next(2) == 0;
                bool signed = RM_GraffitiKernel.HandSigned(tagForm, pig);
                Check(signed == (tagForm && pig), $"F9: form Tag {tagForm}, pigmented {pig}: in the fixed hand {signed}");
                int looks = r.Next(2, 5), k = r.Next(2, 9), id = r.Next(1, 100000);
                var used = new HashSet<int>();
                for (int i = 0; i < k; i++)
                    used.Add(RM_GraffitiKernel.HandSigned(true, false) ? RM_GraffitiKernel.HandChoice(id, looks, 1) : RM_GraffitiKernel.PickFree(looks, used, (float)r.NextDouble()));
                Check(used.Count == Math.Min(k, looks), $"F9: {k} mockeries by one painter show {used.Count} of {looks} pictures");
            }),
            // F10: the letter names a lure only while lures are on.
            ("F10", r =>
            {
                bool on = r.Next(2) == 0, any = r.Next(2) == 0;
                string s = RM_GraffitiKernel.PressureAdviceFor(on, any);
                Check(s.Contains("lure") == (on && any), $"F10: lures on {on}, a lure standing {any}: advice '{s}'");
                Check(NamesCure(s), "F10: the advice lost its cure");
            }),
        };

        private static List<string> V024(int n, int seed)
        {
            var fails = new List<string>();
            v024Worst = 0; v024WorstWhat = "-";
            foreach (var it in V024Items)
            {
                int each = Math.Max(n / V024Items.Length, 1);
                var f = Loop("v024 " + it.id, each, seed, r => { Steps++; it.one(r); });
                Console.WriteLine($"  v024 {it.id}: {each} cases, {(f.Count == 0 ? "GREEN" : "RED " + f.Count)}");
                fails.AddRange(f);
            }
            Console.WriteLine($"  v024 worst F3 wear error {v024Worst:E2} (limit 1e-4) at {v024WorstWhat}");
            return fails;
        }

        // ════════════════════════ v030: the blood lure (the owner's lure design 2026-12-18 and its addendum: mild words, no numbers) ════════════════════════
        private static bool HasDigit(string s) { foreach (char c in s) if (char.IsDigit(c)) return true; return false; }
        private static float RndF(Random r, float lo, float hi) { return lo + (float)r.NextDouble() * (hi - lo); }

        private static readonly (string id, Action<Random> one)[] V030Items =
        {
            // B1 the blood weathers: stays in 0..1, never grows, rain on an open wall eats it faster, a roof keeps rain off, nine dry days take it all.
            ("B1", r =>
            {
                float b = RndF(r, -0.2f, 1.2f), d = r.Next(8) == 0 ? float.NaN : RndF(r, -1f, 12f), rain = RndF(r, 0f, 1.5f);
                bool harsh = r.Next(2) == 0, roofed = r.Next(3) == 0;
                float m = RM_GraffitiKernel.LureRainMult(rain, harsh, roofed);
                Check(m >= 1f && m <= 6f, $"B1: rain mult {m} out of 1..6");
                if (roofed) Check(m == 1f, "B1: rain reached a roofed lure");
                if (!roofed && rain > 0f) Check(m > 1f, "B1: rain on an open wall did nothing");
                if (!roofed && rain > 0f && harsh) Check(m > RM_GraffitiKernel.LureRainMult(rain, false, false), "B1: harsh rain no harsher");
                float after = RM_GraffitiKernel.LureBloodAfter(b, d, m);
                float clamped = b < 0f ? 0f : (b > 1f ? 1f : b);
                Check(after >= 0f && after <= 1f && !float.IsNaN(after), $"B1: blood {b} after {d} days at x{m} = {after}");
                Check(after <= clamped + 1e-6f, $"B1: blood grew {clamped} -> {after}");
                if (d > 0f && clamped > 0f) Check(RM_GraffitiKernel.LureBloodAfter(b, d, m * 2f) <= after + 1e-6f, "B1: faster rate left more blood");
                if (clamped > 0f && d > 0f && !roofed && rain > 0.05f && RM_GraffitiKernel.LureBloodAfter(b, d, 1f) > 0f)
                    Check(after < RM_GraffitiKernel.LureBloodAfter(b, d, 1f), "B1: rain left as much as dry");
                Check(RM_GraffitiKernel.LureBloodAfter(1f, RM_GraffitiKernel.LureBloodDays, 1f) == 0f, "B1: a lifetime of dry days left blood");
                Check(Math.Abs(RM_GraffitiKernel.LureBloodAfter(1f, 1f, 1f) - (1f - 1f / RM_GraffitiKernel.LureBloodDays)) < 1e-5f, "B1: one dry day is not one lifetime share");
                // gathered hour by hour equals all at once (the Weather pass looks every hour)
                float stepB = clamped, total = 0f; int hours = r.Next(1, 200);
                for (int i = 0; i < hours; i++) { stepB = RM_GraffitiKernel.LureBloodAfter(stepB, 1f / 24f, m); total += 1f / 24f; }
                Check(Math.Abs(stepB - RM_GraffitiKernel.LureBloodAfter(clamped, total, m)) < 1e-4f, $"B1: hourly {stepB} vs at once {RM_GraffitiKernel.LureBloodAfter(clamped, total, m)}");
            }),
            // B2 the words: a look for every blood, graded by blood (fresher never reads more faded), rain only turns "fading" into "fading
            // rapidly", and no player-facing word carries a number.
            ("B2", r =>
            {
                float b = r.Next(10) == 0 ? float.NaN : RndF(r, -0.1f, 1.1f), b2 = RndF(r, -0.1f, 1.1f);
                bool wet = r.Next(2) == 0;
                int look = RM_GraffitiKernel.LureLook(b, wet);
                Check(look >= 0 && look < RM_GraffitiKernel.LureLookWords.Length, $"B2: look {look} for blood {b}");
                int dry = RM_GraffitiKernel.LureLook(b, false);
                Check(dry != 3, "B2: 'fading rapidly' without rain");
                if (wet && dry != look) Check(look == 3 && (dry == 1 || dry == 2), $"B2: rain changed look {dry} to {look}");
                if (!float.IsNaN(b))
                {
                    int dry2 = RM_GraffitiKernel.LureLook(b2, false);
                    int rank(int l) { return l == 3 ? 2 : l; }
                    if (b2 > b) Check(rank(dry2) <= rank(dry), $"B2: blood {b2} reads more faded ({dry2}) than {b} ({dry})");
                    if (b >= 0.75f) Check(look == 0, "B2: fresh blood not 'fresh and dark'");
                    if (b < 0.2f) Check(look == 4, "B2: faint blood not 'barely visible'");
                }
                foreach (string w in RM_GraffitiKernel.LureLookWords) Check(!HasDigit(w), "B2: a number in '" + w + "'");
                string claim = RM_GraffitiKernel.LureClaimWords(b);
                Check(!HasDigit(claim) && !claim.Contains("%") && !claim.Contains("day"), "B2: a number or countdown in '" + claim + "'");
            }),
            // B3 the cleaner: a psychopath or bloodlust hand takes nothing; a kind or squeamish hand never takes less than a plain one; barely
            // visible blood spares the plain hand and eases the heavy one.
            ("B3", r =>
            {
                bool unmoved = r.Next(2) == 0, sensitive = r.Next(2) == 0;
                float b = RndF(r, 0f, 1f);
                int st = RM_GraffitiKernel.ScrubTraumaStage(unmoved, sensitive, b);
                Check(st >= -1 && st <= 1, $"B3: stage {st}");
                if (unmoved) Check(st == -1, "B3: an unmoved hand was hurt");
                if (!unmoved) Check(RM_GraffitiKernel.ScrubTraumaStage(false, true, b) >= RM_GraffitiKernel.ScrubTraumaStage(false, false, b), "B3: the kind hand took less than the plain one");
                if (!unmoved && b >= 0.2f) Check(st == (sensitive ? 1 : 0), $"B3: visible blood, sensitive {sensitive}: stage {st}");
                if (!unmoved && b < 0.2f) Check(st == (sensitive ? 0 : -1), $"B3: faint blood, sensitive {sensitive}: stage {st}");
            }),
            // B4 the pull: none with lures off, threats off or no blood; it grows with the blood and stays modest; the lure's own call waits
            // its gap.
            ("B4", r =>
            {
                bool on = r.Next(4) != 0, big = r.Next(4) != 0;
                float b = RndF(r, -0.2f, 1.2f), b2 = RndF(r, -0.2f, 1.2f);
                float day = RM_GraffitiKernel.LureRaidChancePerDay(on, big, b), pick = RM_GraffitiKernel.LureBandPickChance(on, b);
                Check(day >= 0f && day <= RM_GraffitiKernel.LureRaidChanceMax + 1e-6f && pick >= 0f && pick <= 0.6f + 1e-6f, $"B4: day {day}, pick {pick}");
                if (!on || b <= 0f) Check(day == 0f && pick == 0f, "B4: a pull with lures off or no blood");
                if (!big) Check(day == 0f, "B4: a call with big threats off");
                if (b2 > b) Check(RM_GraffitiKernel.LureRaidChancePerDay(on, big, b2) >= day && RM_GraffitiKernel.LureBandPickChance(on, b2) >= pick, "B4: more blood pulled less");
                float since = RndF(r, -1f, 10f);
                Check(RM_GraffitiKernel.LureRaidMayCome(since) == (since >= RM_GraffitiKernel.LureRaidGapDays), $"B4: gap {since}");
            }),
            // B5 paint over: a grudge only by a colonist's brush, over a hostile band's lure, lures on, and on about half the rolls.
            ("B5", r =>
            {
                bool on = r.Next(2) == 0, col = r.Next(2) == 0, hostile = r.Next(2) == 0; float roll = (float)r.NextDouble();
                bool g = RM_GraffitiKernel.LurePaintOverGrudge(on, col, hostile, roll);
                Check(g == (on && col && hostile && roll < RM_GraffitiKernel.LurePaintOverGrudgeChance), $"B5: grudge {g}");
                Check(RM_GraffitiKernel.LurePaintOverGoodwill < 0, "B5: the grudge costs nothing");
                float pts = r.Next(6) == 0 ? float.NaN : RndF(r, -100f, 5000f); bool act = r.Next(2) == 0;
                float got = RM_GraffitiKernel.LureGrudgePoints(pts, on, act);
                if (on && act && pts > 0f) Check(Math.Abs(got - pts * RM_GraffitiKernel.LureGrudgeFactor) < 1e-2f && got > pts, $"B5: grudge raid {pts} -> {got}");
                else Check(got.Equals(pts), $"B5: no grudge, yet {pts} -> {got}");
            }),
        };

        // B6, the trade-off in sum: a fresh lure left alone in dry weather brings its band back of its own accord about once in two or three
        // lures over its life (expected 0.2..0.9), and in steady rain less often; never more than LureBloodDays / gap + 1 times.
        private static List<string> V030Sum(int n, int seed)
        {
            var fails = new List<string>();
            foreach (float rain in new[] { 0f, 1f })
            {
                var r = new Random(seed); double calls = 0; int most = 0;
                for (int k = 0; k < n; k++)
                {
                    float b = 1f; float since = 0f; int c = 0;
                    for (int day = 1; day <= 30 && b > 0f; day++)
                    {
                        b = RM_GraffitiKernel.LureBloodAfter(b, 1f, RM_GraffitiKernel.LureRainMult(rain, false, false));
                        since += 1f;
                        if (b <= 0f) break;
                        if (RM_GraffitiKernel.LureRaidMayCome(since) && r.NextDouble() < RM_GraffitiKernel.LureRaidChancePerDay(true, true, b)) { c++; since = 0f; }
                    }
                    calls += c; if (c > most) most = c;
                }
                double mean = calls / n;
                Console.WriteLine($"  v030 B6 rain {rain}: {mean:F3} calls per lure on average, at most {most}");
                Cases += n;
                if (rain == 0f && (mean < 0.2 || mean > 0.9)) fails.Add($"B6: dry lure brings {mean:F3} calls on average (want 0.2..0.9)");
                if (rain == 1f && mean > 0.2) fails.Add($"B6: a rained-on lure still brings {mean:F3}");
                if (most > (int)(RM_GraffitiKernel.LureBloodDays / RM_GraffitiKernel.LureRaidGapDays) + 1) fails.Add($"B6: {most} calls from one lure");
            }
            return fails;
        }

        private static List<string> V030(int n, int seed)
        {
            var fails = new List<string>();
            foreach (var it in V030Items)
            {
                int each = Math.Max(n / V030Items.Length, 1);
                var f = Loop("v030 " + it.id, each, seed, r => { Steps++; it.one(r); });
                Console.WriteLine($"  v030 {it.id}: {each} cases, {(f.Count == 0 ? "GREEN" : "RED " + f.Count)}");
                fails.AddRange(f);
            }
            fails.AddRange(V030Sum(Math.Max(n / 4, 1), seed));
            return fails;
        }

        // ════════════════════════ v031: what a review of 0.3.0 found (R1-R5) ════════════════════════
        private static readonly (string id, Action<Random> one)[] V031Items =
        {
            // C1 (R2) the picture agrees with the words: fresh is step 0, "barely visible" is step 3 or 4, fresher never draws more faded,
            // and the ink thins with the step but never vanishes while it stands.
            ("C1", r =>
            {
                float b = r.Next(10) == 0 ? float.NaN : RndF(r, -0.2f, 1.2f), b2 = RndF(r, -0.2f, 1.2f);
                int st = RM_GraffitiKernel.LureStep(b), look = RM_GraffitiKernel.LureLook(b, false);
                Check(st >= 0 && st <= 4, $"C1: step {st}");
                Check((look == 0) == (st == 0), $"C1: blood {b} reads look {look} but draws step {st}");
                Check((look == 4) == (st >= 3), $"C1: blood {b} reads look {look} but draws step {st}");
                if (!float.IsNaN(b) && b2 > b) Check(RM_GraffitiKernel.LureStep(b2) <= st, $"C1: fresher blood {b2} drawn more faded than {b}");
                for (int k = 0; k < 4; k++) Check(RM_GraffitiKernel.LureAlpha(k + 1) < RM_GraffitiKernel.LureAlpha(k), $"C1: alpha does not thin at step {k + 1}");
                float a = RM_GraffitiKernel.LureAlpha(st);
                Check(a >= 0.15f && a <= 1f, $"C1: alpha {a}");
                Check(RM_GraffitiKernel.LureAlpha(4) <= 0.2f, "C1: 'barely visible' still drawn solid");
            }),
            // C2 (R1) the ink is blood: red over green and blue at every step, darker as it dries, no step drawn as paint white.
            ("C2", r =>
            {
                int st = r.Next(-1, 6);
                RM_Rgb c = RM_GraffitiKernel.LureInk(st);
                Check(c.r > c.g + 0.2f && c.r > c.b + 0.2f, $"C2: ink {c.r},{c.g},{c.b} at {st} is not red");
                Check(c.r <= 1f && c.g >= 0f && c.b >= 0f, "C2: ink out of range");
                if (st > 0 && st <= 4) Check(RM_GraffitiKernel.LureInk(st).r < RM_GraffitiKernel.LureInk(st - 1).r, "C2: dried blood no darker");
            }),
            // C3 (R3) the raid pressure fades with the blood: a paint mark presses in full, a lure by its blood; the factor stays between 1
            // and the full push, grows with strength, and is the old factor at full strength.
            ("C3", r =>
            {
                bool shown = r.Next(2) == 0, on = r.Next(5) != 0;
                float b = r.Next(10) == 0 ? float.NaN : RndF(r, -1.2f, 1.2f), push = r.Next(10) == 0 ? float.NaN : RndF(r, -2f, 5f);
                float w = RM_GraffitiKernel.MarkPressureWeight(shown, b);
                Check(w >= 0f && w <= 1f && !float.IsNaN(w), $"C3: weight {w}");
                if (!shown) Check(w == 1f, "C3: a paint mark pressed less than in full");
                if (shown && b >= 0f && b <= 1f) Check(w == b, $"C3: lure at blood {b} weighs {w}");
                float s1 = RndF(r, -0.5f, 1.5f), s2 = RndF(r, -0.5f, 1.5f);
                float f1 = RM_GraffitiKernel.PressureFactorAt(on, s1, push), f2 = RM_GraffitiKernel.PressureFactorAt(on, s2, push);
                float full = RM_GraffitiKernel.PressureFactor(on, 1, push);
                Check(f1 >= 1f && f1 <= full + 1e-5f && !float.IsNaN(f1), $"C3: factor {f1} outside 1..{full}");
                if (s2 > s1) Check(f2 >= f1 - 1e-6f, "C3: more blood pressed less");
                Check(Math.Abs(RM_GraffitiKernel.PressureFactorAt(on, 1f, push) - full) < 1e-6f, "C3: full strength is not the old factor");
                Check(RM_GraffitiKernel.PressureFactorAt(on, 0f, push) == 1f, "C3: no blood still pressed");
                if (on && full > 1f && s1 > 0.01f && s1 < 0.99f) Check(f1 > 1f && f1 < full, $"C3: blood {s1} did not press in part ({f1})");
            }),
            // C4 (R4) the pressure words: no number, no countdown, no advice that a lure can be crossed out, no second notice beside a lure's letter.
            ("C4", r =>
            {
                bool one = r.Next(2) == 0, sooner = r.Next(2) == 0, lure = r.Next(2) == 0;
                string t = RM_GraffitiKernel.PressureLetterText("Band of the Ash", one, sooner, lure);
                Check(!HasDigit(t) && !t.Contains("times") && !t.Contains("%") && !t.Contains(" days"), "C4: a number in '" + t + "'");
                if (lure) Check(!t.Contains("every one of their marks"), "C4: tells the player to cross out a lure");
                bool on = r.Next(2) == 0, lately = r.Next(2) == 0, all = r.Next(2) == 0;
                bool due = RM_GraffitiKernel.PressureNoticeDue(on, lately, all);
                if (on && (lately || all)) Check(!due, "C4: a pressure notice beside the lure letter");
                if (!on || (!lately && !all)) Check(due, "C4: a plain mark's pressure went unannounced");
                Check(RM_GraffitiKernel.PressureStands(false, r.Next(2) == 0), "C4: a standing mark not standing");
                Check(RM_GraffitiKernel.PressureStands(true, true) && !RM_GraffitiKernel.PressureStands(true, false), "C4: cross-out rule");
            }),
        };

        private static List<string> V031(int n, int seed)
        {
            var fails = new List<string>();
            foreach (var it in V031Items)
            {
                int each = Math.Max(n / V031Items.Length, 1);
                var f = Loop("v031 " + it.id, each, seed, r => { Steps++; it.one(r); });
                Console.WriteLine($"  v031 {it.id}: {each} cases, {(f.Count == 0 ? "GREEN" : "RED " + f.Count)}");
                fails.AddRange(f);
            }
            return fails;
        }

        // ════════════════════════ v032: what a review of 0.3.1 found (N1-N4, the letter) ════════════════════════
        private static readonly (string id, Action<Random> one)[] V032Items =
        {
            // D1 (N3) the draw fades with the blood: a fresh lure always draws, no blood never, the chance never rises as blood goes,
            // and the old gates (switch, wall, band) still hold; a crossed-out lure draws as before.
            ("D1", r =>
            {
                bool on = r.Next(5) != 0, wall = r.Next(5) != 0, cross = r.Next(2) == 0, same = r.Next(5) != 0;
                float b = r.Next(10) == 0 ? float.NaN : RndF(r, -0.3f, 1.3f), b2 = RndF(r, 0f, 1.2f), roll = (float)r.NextDouble();
                float c = RM_GraffitiKernel.LureDrawChance(on, b);
                Check(c >= 0f && c <= 1f && !float.IsNaN(c), $"D1: chance {c}");
                if (!on) Check(c == 0f, "D1: lures off still draw");
                if (on && b >= 1f) Check(c == 1f, "D1: fresh blood did not always draw");
                if (on && b >= 0f && b <= 1f) Check(c == b, $"D1: blood {b} draws at {c}");
                if (float.IsNaN(b) || b == 0f) Check(c == 0f, "D1: no blood still drew");
                if (on && !float.IsNaN(b) && b >= 0f && b2 > b) Check(RM_GraffitiKernel.LureDrawChance(true, b2) >= c, "D1: fresher blood drew less");
                bool d = RM_GraffitiKernel.LureDrawsNow(on, wall, cross, same, b, roll);
                if (d) Check(on && wall && same, "D1: drew past a gate");
                if (on && wall && same && roll < c) Check(d, "D1: a lure whose roll came in did not draw");
                if (on && wall && same && !(roll < c)) Check(!d, "D1: a lure drew past its roll");
                if (on && wall && same && b >= 1f) Check(RM_GraffitiKernel.LureDrawsNow(true, true, true, true, b, roll), "D1: a crossed-out fresh lure stopped drawing");
                Check(!RM_GraffitiKernel.LureDrawsNow(true, true, cross, true, 0.03f, 0.5f), "D1: a ghost of blood drew on an even roll");
            }),
            // D2 (N1) no "Took our wall back" for a blood lure; still for a plain enemy mark; the warning agrees with the scrub cost
            // (when a plain hand would be spared, it does not say "whoever"), with no number.
            ("D2", r =>
            {
                bool enemy = r.Next(2) == 0, lure = r.Next(2) == 0;
                bool rec = RM_GraffitiKernel.ReclaimedFor(enemy, lure);
                Check(rec == (enemy && !lure), $"D2: reclaimed {rec} for enemy {enemy} lure {lure}");
                float b = r.Next(10) == 0 ? float.NaN : RndF(r, -0.2f, 1.2f);
                string w = RM_GraffitiKernel.LureScrubWarning(b);
                Check(!HasDigit(w), "D2: a number in '" + w + "'");
                bool plainSpared = RM_GraffitiKernel.ScrubTraumaStage(false, false, b) < 0;
                Check(plainSpared == !w.StartsWith("Whoever"), $"D2: blood {b}: plain spared {plainSpared} but warning '{w}'");
                Check(RM_GraffitiKernel.ScrubTraumaStage(false, true, b) >= 0, "D2: the softer-hearted spared");
            }),
            // D3 (N2) a blood lure is never beautiful, is ugliest fresh, and its drawn step is all that sets it (no craft roll).
            ("D3", r =>
            {
                float b = r.Next(10) == 0 ? float.NaN : RndF(r, -0.2f, 1.2f), b2 = RndF(r, -0.2f, 1.2f);
                int st = RM_GraffitiKernel.LureStep(b);
                float v = RM_GraffitiKernel.LureBeauty(st);
                Check(v < 0f, $"D3: a lure at step {st} has beauty {v}");
                Check(v >= RM_GraffitiKernel.CraftBeauty(RM_GraffitiKernel.Awful), $"D3: beauty {v} below awful");
                if (!float.IsNaN(b) && b2 > b) Check(RM_GraffitiKernel.LureBeauty(RM_GraffitiKernel.LureStep(b2)) <= v, "D3: fresher blood less ugly");
                Check(RM_GraffitiKernel.LureBeauty(0) == RM_GraffitiKernel.CraftBeauty(RM_GraffitiKernel.Awful), "D3: fresh blood not awful");
                Check(RM_GraffitiKernel.LureBeauty(r.Next(-3, 9)) < 0f, "D3: an out-of-range step was beautiful");
            }),
            // D4 (observation) whose blood: nobody of ours fell, nobody can say; else a name, never a number, never "nobody can say".
            ("D4", r =>
            {
                string[] pool = { "Missy", "Diver", "Ole", "Camel", "Kuthu Jr" };
                int n = r.Next(0, 5);
                var fallen = new List<string>();
                for (int i = 0; i < n; i++) fallen.Add(pool[(i + r.Next(5)) % 5]);
                string t = RM_GraffitiKernel.LureWhoseBlood(n == 0 && r.Next(2) == 0 ? null : fallen);
                Check(!HasDigit(t), "D4: a number in '" + t + "'");
                if (n == 0) Check(t.Contains("nobody can say"), "D4: no fallen but a name");
                if (n > 0 && t.Contains("nobody can say")) Check(false, "D4: a colonist fell but nobody can say");
                if (n > 0 && !t.Contains("nobody")) Check(t.Contains(fallen[0] + "'s"), "D4: the fallen not named: " + t);
                bool ours = r.Next(2) == 0, hum = r.Next(2) == 0; int age = r.Next(-100, 200000);
                bool band = r.Next(2) == 0;
                bool f = RM_GraffitiKernel.FallenToThisRaid(ours, hum, age, band);
                Check(f == (ours && hum && band && age >= 0 && age <= RM_GraffitiKernel.LureFallenTicks), "D4: fallen rule");
            }),
        };

        // ════════════════════════ v033: what a review of 0.3.2 found (F1-F4) ════════════════════════
        private static readonly (string id, Action<Random> one)[] V033Items =
        {
            // E1 (F2) one roll per raid: a band is drawn exactly when the roll comes in under its strongest lure's chance, to that lure
            // (the newer on a tie); more faint lures never raise the pull above the freshest; one lure is the 0.3.2 rule.
            ("E1", r =>
            {
                bool on = r.Next(6) != 0;
                int n = r.Next(0, 7);
                var bl = new List<float>(); var el = new List<bool>();
                for (int i = 0; i < n; i++) { bl.Add(r.Next(12) == 0 ? float.NaN : (r.Next(4) == 0 ? (float)Math.Round(RndF(r, 0f, 1f), 1) : RndF(r, -0.2f, 1.2f))); el.Add(r.Next(5) != 0); }
                float roll = (float)r.NextDouble();
                int k = RM_GraffitiKernel.LureBandPick(on, el, bl, roll);
                float best = 0f;
                for (int i = 0; i < n; i++) if (el[i]) best = Math.Max(best, RM_GraffitiKernel.LureDrawChance(true, bl[i]));
                if (!on) Check(k == -1, "E1: lures off but drawn");
                if (on) Check((k >= 0) == (roll < best), $"E1: drawn {k >= 0} with roll {roll} and strongest {best}");
                if (k >= 0)
                {
                    Check(el[k], "E1: an ineligible lure drew");
                    Check(RM_GraffitiKernel.LureDrawChance(true, bl[k]) == best, "E1: not the strongest lure drew");
                    for (int i = k + 1; i < n; i++) if (el[i]) Check(RM_GraffitiKernel.LureDrawChance(true, bl[i]) < best, "E1: a tie went to the older lure");
                }
                if (on && n > 0 && el[0])
                {
                    bool single = RM_GraffitiKernel.LureBandPick(true, new[] { true }, new[] { bl[0] }, roll) == 0;
                    Check(single == RM_GraffitiKernel.LureDrawsNow(true, true, false, true, bl[0], roll), "E1: one lure differs from the 0.3.2 rule");
                }
                // a wall of four faint lures pulls no harder than one: over rolls, the drawn share is the faint chance
                float faint = RndF(r, 0.05f, 0.6f);
                int hits = 0;
                for (int t = 0; t < 400; t++) if (RM_GraffitiKernel.LureBandPick(true, null, new[] { faint, faint, faint, faint }, t / 400f) >= 0) hits++;
                Check(Math.Abs(hits / 400f - faint) <= 0.01f, $"E1: four lures at {faint} drew {hits} of 400");
            }),
            // E2 (F1) no craft thought for a blood lure while lures are on; the 0.1.0 rule otherwise. Its beauty word is blood's, never kind.
            ("E2", r =>
            {
                bool c = r.Next(2) == 0, own = r.Next(2) == 0, def = r.Next(2) == 0, lure = r.Next(2) == 0;
                Check(RM_GraffitiKernel.CraftThoughtFor(c, own, def, lure) == (c && !own && !def && !lure), "E2: craft thought rule");
                Check(!RM_GraffitiKernel.CraftThoughtFor(c, own, def, true), "E2: a blood lure judged as paint");
                float b = RM_GraffitiKernel.LureBeauty(r.Next(-2, 8));
                string w = RM_GraffitiKernel.LureBeautyWord(b);
                Check(w.Contains("blood") && !HasDigit(w), "E2: lure beauty word '" + w + "'");
                foreach (string kind in new[] { "meant", "craft", "decent", "fine", "masterpiece", "paint" }) Check(!w.Contains(kind), "E2: kind word in '" + w + "'");
            }),
            // E3 (F3) with lures off a lure is labelled a raiders' mark, never a lure or blood; on, or not a lure, the def's label stands.
            ("E3", r =>
            {
                bool on = r.Next(2) == 0, isLure = r.Next(2) == 0;
                string d = isLure ? "raiders' blood lure" : "tag " + r.Next(100);
                string l = RM_GraffitiKernel.LureLabel(on, isLure, d);
                if (isLure && !on) Check(l == RM_GraffitiKernel.RaidersMarkLabel && !l.Contains("lure") && !l.Contains("blood"), "E3: off still a lure: " + l);
                else Check(l == d, "E3: label changed: " + l);
            }),
        };

        // ════════════════════════ v034: what a review of 0.3.3 found (N1-N4) ════════════════════════
        private static int Count(string s, string w) { int n = 0, i = 0; while ((i = s.IndexOf(w, i, StringComparison.OrdinalIgnoreCase)) >= 0) { n++; i += w.Length; } return n; }
        private static readonly string[] V034Words = { "Ale", "Sam O'Neil", "Colcamgo", "", "Lesod", "Raiders' blood lure", "raiders' mark", "Tag.", "x..", "blood" };
        private static readonly (string id, Action<Random> one)[] V034Items =
        {
            // G1 (N1) "as they left" only when the band truly leaves; a kidnap/steal turn says it smeared the mark, no more.
            ("G1", r =>
            {
                string a = V034Words[r.Next(V034Words.Length)], b = V034Words[r.Next(V034Words.Length)];
                bool leaving = r.Next(2) == 0;
                string o = RM_GraffitiKernel.LureLetterOpening(a, b, leaving);
                Check(o.StartsWith(a + " of " + b + " smeared a mark on the colony's wall in blood"), "G1: opening '" + o + "'");
                Check(o.EndsWith("as they left.") == leaving, "G1: left said " + !leaving + ": '" + o + "'");
                if (!leaving) Check(!o.Substring(a.Length + b.Length).Contains("left") && o.EndsWith("in blood."), "G1: kidnap turn '" + o + "'");
            }),
            // G2 (N2) a lure's story head says blood once when its label says it; ", in blood" only for a label without the word.
            ("G2", r =>
            {
                string label = r.Next(3) == 0 ? V034Words[r.Next(V034Words.Length)] : "Raiders' blood lure";
                string look = RM_GraffitiKernel.LureLookWords[r.Next(RM_GraffitiKernel.LureLookWords.Length)];
                string h = RM_GraffitiKernel.LureStoryHead(label, look);
                Check(h.StartsWith(label) && h.EndsWith(look), "G2: head '" + h + "'");
                int want = Math.Max(Count(label, "blood"), 1) + Count(look, "blood");
                Check(Count(h, "blood") == want, "G2: blood " + Count(h, "blood") + " times in '" + h + "'");
                Check(!h.Contains(",,") && !h.Contains(", ,"), "G2: doubled comma '" + h + "'");
                // 0.3.6: a verb-phrase look never follows a bare comma, and the letter's sentence never says "is seems"
                bool verb = RM_GraffitiKernel.LureLookIsVerb(look);
                Check(verb == look.StartsWith("seems"), "G2: verb look '" + look + "'");
                Check(!h.Contains(", seems") && (!verb || h.Contains(" that " + look)), "G2: verb phrase with no subject '" + h + "'");
                string sen = RM_GraffitiKernel.LureBloodSentence(look);
                Check(sen.StartsWith("The blood ") && sen.EndsWith(look + ".") && !sen.Contains("is seems") && sen.Contains(" is ") != verb, "G2: sentence '" + sen + "'");
            }),
            // G3 (N3) the wall pane joins a story and its beauty with one full stop, whatever the story ends in.
            ("G3", r =>
            {
                string story = V034Words[r.Next(V034Words.Length)] + new string('.', r.Next(0, 4)) + (r.Next(4) == 0 ? " " : "");
                string bp = "Beauty " + r.Next(-10, 15) + ": a word";
                string l = RM_GraffitiKernel.WallPaneLine(story, bp);
                Check(!l.Contains("..") && !l.Contains(". ."), "G3: '" + l + "'");
                Check(l.EndsWith(". " + bp), "G3: beauty not joined '" + l + "'");
                Check(l.StartsWith(story.TrimEnd().TrimEnd('.')), "G3: story lost '" + l + "'");
            }),
            // G4 (N4) a hurt names a band only if it came within the window before the death; never after it.
            ("G4", r =>
            {
                int death = r.Next(0, 10000000), hurt = death - r.Next(-200000, 400000);
                bool c = RM_GraffitiKernel.HurtCountsForDeath(hurt, death);
                Check(c == (death - hurt >= 0 && death - hurt <= RM_GraffitiKernel.LureHurtWindowTicks), "G4: window " + (death - hurt));
                Check(RM_GraffitiKernel.HurtCountsForDeath(death, death), "G4: a killing blow not counted");
                Check(!RM_GraffitiKernel.HurtCountsForDeath(death - 7 * 60000, death), "G4: a week-old wound counted");
            }),
        };

        // ════════════════════════ v035: the owner's fix pass on review 034 (F1, F2, questions 7 and 8) ════════════════════════
        private static readonly (string id, Action<Random> one)[] V035Items =
        {
            // H1 (F1) a cross-out order strikes a mark its drawing lies on, a lure before any other, then the nearest, then the widest.
            ("H1", r =>
            {
                int n = r.Next(0, 5);
                var off = new List<int>(); var w = new List<float>(); var lure = new List<bool>();
                for (int i = 0; i < n; i++) { off.Add(r.Next(0, 4)); w.Add(0.5f + (float)r.NextDouble() * 3f); lure.Add(r.Next(3) == 0); }
                int k = RM_GraffitiKernel.CrossOutStrikes(off, w, lure);
                Check((k < 0) == (n == 0), "H1: struck " + k + " of " + n);
                if (k < 0) return;
                for (int i = 0; i < n; i++)
                {
                    if (lure[i] && !lure[k]) Check(false, "H1: a lure passed over for a plain mark");
                    if (lure[i] == lure[k] && off[i] < off[k]) Check(false, "H1: a nearer mark passed over");
                    if (lure[i] == lure[k] && off[i] == off[k] && w[i] > w[k]) Check(false, "H1: a wider mark at the same distance passed over");
                }
            }),
            // H2 (F2) an owed lure stays owed while the band is on the map, has no lure here, lures are on and the time is not up.
            ("H2", r =>
            {
                bool on = r.Next(4) > 0, onMap = r.Next(4) > 0; int t = r.Next(-100, 2 * RM_GraffitiKernel.LureOwedTicks); int st = r.Next(0, 3) == 0 ? 1 : 0;
                bool o = RM_GraffitiKernel.LureStillOwed(on, onMap, t, st);
                Check(o == (on && onMap && t >= 0 && t <= RM_GraffitiKernel.LureOwedTicks && st == 0), "H2: owed " + o + " on=" + on + " map=" + onMap + " t=" + t + " st=" + st);
                Check(RM_GraffitiKernel.LureOwedTicks >= 2500 * 4, "H2: an owed lure gives up before a band can walk out");
            }),
            // H3 (question 7) a called raid makes for its lure whenever the lure stands and the call is fresh; a raid fired a day after the call counts.
            ("H3", r =>
            {
                bool on = r.Next(4) > 0, stands = r.Next(4) > 0, same = r.Next(4) > 0; int t = r.Next(-100, 4 * 60000);
                bool m = RM_GraffitiKernel.CalledRaidMakesForLure(on, stands, same, t);
                Check(m == (on && stands && same && t >= 0 && t <= RM_GraffitiKernel.LureCallWindowTicks), "H3: " + m + " t=" + t);
                Check(RM_GraffitiKernel.CalledRaidMakesForLure(true, true, true, 2 * 60000), "H3: a raid the queue fired late (a day plus its retry day) went elsewhere");
            }),
            // H4 (question 8) the ceiling sits 15 under the level before the insult; the charge and the ceiling sting by 15 together.
            ("H4", r =>
            {
                int before = r.Next(-60, 101), charge = r.Next(0, RM_GraffitiKernel.MemoryColdDrop + 1), now = Math.Min(100, before - charge + r.Next(-10, 30));
                int max = RM_GraffitiKernel.MemoryMaxGoodwill(RM_GraffitiKernel.MemoryCeilingFrom(before, now), RM_GraffitiKernel.MemoryColdDrop);
                Check(max == Math.Max(Math.Max(before, now) - RM_GraffitiKernel.MemoryColdDrop, -70), "H4: ceiling " + max + " from before " + before + " now " + now);     // 0.3.9 (Q1): a base that rose carries the ceiling up
                int shownAfterCharge = Math.Min(before - charge, max);
                Check(before - shownAfterCharge <= RM_GraffitiKernel.MemoryColdDrop || before - RM_GraffitiKernel.MemoryColdDrop < -70, "H4: total sting " + (before - shownAfterCharge));
                Check(RM_GraffitiKernel.MemoryCeilingFrom(RM_GraffitiKernel.NoLevelKept, now) == now, "H4: an old memory has no level");
            }),
        };

        // ════════════════════════ v036: the fix round before the walk (order with no wall, gravship marks, lure words) ════════════════════════
        private static readonly (string id, Action<Random> one)[] V036Items =
        {
            // K1 an order with no front face in view is withdrawn, unless its wall is being rebuilt; an order on a face is never withdrawn.
            ("K1", r =>
            {
                bool face = r.Next(2) == 0, rebuild = r.Next(2) == 0;
                bool w = RM_GraffitiKernel.WithdrawOrderNoFace(face, rebuild);
                Check(!(face && w), "K1: an order on a face in view withdrawn");
                Check(!(rebuild && w), "K1: an order withdrawn while its wall is rebuilt");
                Check(face || rebuild || w, "K1: an order facing nothing kept");
            }),
            // K2 a ship's mark flies only with its own floor on the ship; landed and turned by q quarter turns it stays only on a front in view.
            ("K2", r =>
            {
                bool wallOn = r.Next(2) == 0, cellOn = r.Next(2) == 0;
                Check(RM_GraffitiKernel.MarkFliesWithShip(wallOn, cellOn) == (wallOn && cellOn), "K2: flies " + wallOn + "/" + cellOn);
                bool[] w = { r.Next(2) == 0, r.Next(2) == 0, r.Next(2) == 0, r.Next(2) == 0 };     // walls north, east, south, west of the mark's cell
                int q = r.Next(4);
                bool[] t = new bool[4];
                for (int i = 0; i < 4; i++) t[(i + q) % 4] = w[i];                                 // a clockwise quarter turn carries north to east
                bool run = r.Next(5) > 0;
                bool stays = RM_GraffitiKernel.LandedMarkStays(t[0], t[1], t[2], t[3], run);
                Check(stays == (t[0] && run), "K2: turned " + q + ", north wall " + t[0] + ", run " + run + ": stays " + stays);
                if (w[0] && !w[1] && !w[2] && !w[3] && q != 0) Check(!stays, "K2: a mark on a wall turned out of view kept (turn " + q + ")");
                if (w[0] && q == 0 && run) Check(stays, "K2: a mark lost on a landing that did not turn");
            }),
            // K3 the lure's words: every look makes a sentence for the letter and a phrase for the line; no verb phrase after a bare comma.
            ("K3", r =>
            {
                string look = RM_GraffitiKernel.LureLookWords[r.Next(RM_GraffitiKernel.LureLookWords.Length)];
                string head = RM_GraffitiKernel.LureStoryHead("Raiders' blood lure", look) + ", by Trado";
                string sen = RM_GraffitiKernel.LureBloodSentence(look);
                Check(!head.Contains(", seems") && !sen.Contains("is seems") && !HasDigit(head) && !HasDigit(sen), "K3: '" + head + "' / '" + sen + "'");
                Check(head.Contains(look) && sen.Contains(look), "K3: the owner's words dropped from '" + head + "'");
            }),
        };

        private static List<string> V036(int n, int seed)
        {
            var fails = new List<string>();
            foreach (var it in V036Items)
            {
                int each = Math.Max(n / V036Items.Length, 1);
                var f = Loop("v036 " + it.id, each, seed, r => { Steps++; it.one(r); });
                Console.WriteLine($"  v036 {it.id}: {each} cases, {(f.Count == 0 ? "GREEN" : "RED " + f.Count)}");
                fails.AddRange(f);
            }
            return fails;
        }

        // ════════════════════════ v037: review 036 (the insult's sting eases in view, the claim message, withdrawal words) ════════════════════════
        private static readonly (string id, Action<Random> one)[] V037Items =
        {
            // R1 (bar 6): from the read to three days after the insult goes, the goodwill the player sees drops by the cold drop and comes all the way back.
            ("R1", r =>
            {
                int D = RM_GraffitiKernel.MemoryColdDrop, ease = RM_GraffitiKernel.MemoryEaseDays * 60000;
                int before = r.Next(-60, 101), delta = -r.Next(1, 16);
                Check(RM_GraffitiKernel.ReadChargeOf(true, delta) == 0, "R1: a remembered insult charged the base " + delta);
                Check(RM_GraffitiKernel.ReadChargeOf(false, delta) == delta, "R1: with no memory the read charges once");
                int gain = r.Next(1, 20);
                Check(RM_GraffitiKernel.ReadChargeOf(r.Next(2) == 0, gain) == gain, "R1: a shared sign still gains");
                int baseNow = before + RM_GraffitiKernel.ReadChargeOf(true, delta);
                Func<int, int> shown = gone => Math.Min(baseNow, RM_GraffitiKernel.MemoryMaxGoodwill(RM_GraffitiKernel.MemoryCeilingFrom(before, baseNow),
                    RM_GraffitiKernel.MemoryDropNow(true, true, gone, ease)));
                int standing = shown(-1);
                Check(standing == Math.Max(before - D, Math.Min(before, -70)), "R1: standing " + standing + " from " + before);
                int last = standing;
                for (int t = 0; t <= ease; t += r.Next(1, 9000))
                {
                    int s = shown(t);
                    Check(s >= last, "R1: the easing went down, " + last + " -> " + s + " at " + t);
                    last = s;
                }
                Check(shown(ease) == before, "R1: after the easing goodwill reads " + shown(ease) + ", before the insult " + before);
                if (before - D > -70) Check(shown(ease / 2) > standing && shown(ease / 2) < before, "R1: half way the number has not moved: " + shown(ease / 2));
                // a memory made by 0.3.5/0.3.6: the base charge given back once, never past the level before, never more than the drop
                int lost = r.Next(-10, 40);
                int back = RM_GraffitiKernel.OldMemoryRefund(before, before - lost);
                Check(back == Math.Max(0, Math.Min(D, lost)), "R1: refund " + back + " for a base that lost " + lost);
                Check(RM_GraffitiKernel.OldMemoryRefund(RM_GraffitiKernel.NoLevelKept, r.Next(-100, 101)) == 0, "R1: no level kept, nothing to give back");
            }),
            // R2: "their claim is gone" only when no other lure of the band stands; never a number in lure text.
            ("R2", r =>
            {
                int others = r.Next(0, 6); string band = r.Next(5) == 0 ? null : "Band" + r.Next(100, 999) + "x";
                string t = RM_GraffitiKernel.BloodGoneText(band, others);
                Check(t.Contains("claim on this place is gone") == (others == 0), "R2: " + others + " others: " + t);
                Check(others == 0 || t.Contains("still stand"), "R2: other marks not named: " + t);
                Check(t.StartsWith("The blood " + (band ?? "the raiders") + " left on our wall has weathered away."), "R2: head: " + t);
                string rest = band == null ? t : t.Replace(band, "");
                Check(!rest.Any(char.IsDigit), "R2: a number in lure text: " + t);
            }),
            // R3, R4: one message for a sweep, in the words of why each order went.
            ("R34", r =>
            {
                int gone = r.Next(0, 12), stub = r.Next(0, 12);
                string t = RM_GraffitiKernel.WithdrawnOrdersText(gone, stub);
                if (gone + stub == 0) { Check(t == null, "R3: a message for nothing withdrawn"); return; }
                Check(t != null && t.Contains("withdrawn"), "R3: " + t);
                Check(gone + stub == 1 || t.Contains((gone + stub).ToString()), "R3: the count is missing: " + t);
                Check(gone + stub != 1 || !t.Any(char.IsDigit), "R3: one order needs no count: " + t);
                if (gone == 0) Check(!t.Contains("gone") && t.Contains("Too little wall"), "R4: a standing wall called gone: " + t);
                if (stub == 0) Check(t.Contains("gone") && !t.Contains("Too little") && !t.Contains("too short"), "R4: " + t);
                if (gone > 0 && stub > 0) Check(t.Contains("gone") && t.Contains("too short"), "R4: mixed: " + t);
                Check(RM_GraffitiKernel.WithdrawnOrdersText(-r.Next(1, 5), 0) == null, "R3: negative counts");
            }),
        };

        // ════════════════════════ v038: review 037 (what an insult really holds, the switch off mid-memory, cross-out order words) ════════════════════════
        private static readonly (string id, Action<Random> one)[] V038Items =
        {
            // N1: the letter and the trace say what the ceiling really holds; never a number the Factions tab does not show.
            ("N1", r =>
            {
                int D = RM_GraffitiKernel.MemoryColdDrop;
                int before = r.Next(-100, 101);
                int shown = Math.Min(before, RM_GraffitiKernel.MemoryMaxGoodwill(RM_GraffitiKernel.MemoryCeilingFrom(before, before), D));
                int held = RM_GraffitiKernel.MemoryHeldNow(before, before, D);
                Check(held == before - shown, "N1: held " + held + " but the tab shows " + before + " -> " + shown);
                Check(held >= 0 && held <= D, "N1: held out of range " + held);
                Check((held == D) == (before >= -70 + D), "N1: full hold at " + before + "? " + held);
                Check((held == 0) == (before <= -70), "N1: nothing held at " + before + "? " + held);
                Check(shown > -75 || shown == before, "N1: the insult alone would turn them hostile: " + before + " -> " + shown);
                string f = "Fac" + r.Next(100, 999) + "x";
                string t = RM_GraffitiKernel.MemoryLetterText(f, held);
                string rest = t.Replace(f, "");
                var nums = System.Text.RegularExpressions.Regex.Matches(rest, @"\d+").Cast<System.Text.RegularExpressions.Match>().Select(m => int.Parse(m.Value)).ToList();
                if (held > 0) Check(nums.Count == 2 && nums[0] == held && nums[1] == RM_GraffitiKernel.MemoryEaseDays && t.Contains("held " + held + " lower"), "N1: letter numbers for held " + held + ": " + t);
                else Check(nums.Count == 1 && nums[0] == RM_GraffitiKernel.MemoryEaseDays && t.Contains("takes nothing off their goodwill") && !t.Contains("lower"), "N1: letter for nothing held: " + t);
                Check((held > 0 && held < D) == t.Contains("never turns a faction hostile"), "N1: the partial hold's reason: " + t);
                Check(t.Contains("Factions tab"), "N1: " + t);
                string e = RM_GraffitiKernel.MemoryEaseText(f, held);
                Check(e.Contains("come back") == (held > 0) && e.StartsWith("The insult to " + f + " is off our walls."), "N1: ease text for held " + held + ": " + e);
                Check(RM_GraffitiKernel.MemoryHeldNow(before, before, 0) == 0, "N1: no drop, something held");
                // easing: what is held never grows after the insult goes
                int ease = RM_GraffitiKernel.MemoryEaseDays * 60000, last = held;
                for (int g = 0; g <= ease; g += r.Next(1, 20000))
                {
                    int h = RM_GraffitiKernel.MemoryHeldNow(before, before, RM_GraffitiKernel.MemoryDropNow(true, true, g, ease));
                    Check(h <= last, "N1: held grew while easing " + last + " -> " + h);
                    last = h;
                }
            }),
            // N5: switched off mid-memory: what was held is charged once (never more than the drop, never a second charge, never to hostility);
            // an old record is neither refunded nor charged again.
            ("N5", r =>
            {
                int D = RM_GraffitiKernel.MemoryColdDrop;
                int before = r.Next(-100, 101), rose = r.Next(3) == 0 ? r.Next(0, 40) : 0;
                int baseNow = Math.Min(100, before + rose);
                bool stands = r.Next(4) != 0, fresh = r.Next(4) != 0;
                int held = RM_GraffitiKernel.MemoryHeldNow(before, baseNow, D);
                int shownOn = Math.Min(baseNow, RM_GraffitiKernel.MemoryMaxGoodwill(RM_GraffitiKernel.MemoryCeilingFrom(before, baseNow), D));
                int c = RM_GraffitiKernel.MemoryOffCharge(fresh, stands, held);
                Check(c >= 0 && c <= D, "N5: charge " + c);
                if (!fresh || !stands) Check(c == 0, "N5: charged " + c + " (fresh " + fresh + ", stands " + stands + ")");
                else Check(c == Math.Min(held, D), "N5: charge " + c + " for held " + held);
                if (fresh && stands) Check(baseNow - c == shownOn,     // 0.3.9 (Q1): also when the base rose meanwhile
                     "N5: the number moved at the switch: shown " + shownOn + ", base after " + (baseNow - c));
                Check(baseNow - c >= shownOn, "N5: the switch made the number worse than it was shown: " + shownOn + " -> " + (baseNow - c));
                Check(!RM_GraffitiKernel.OldRefundDue(false, r.Next(2) == 0), "N5: a refund with the switch off");
                Check(RM_GraffitiKernel.OldRefundDue(true, false) && !RM_GraffitiKernel.OldRefundDue(true, true), "N5: refund due only for an old record, on");
                Check(RM_GraffitiKernel.MemoryOver(false, stands ? -1 : r.Next(0, 1000), 180000), "N5: off, the record goes");
                if (c > 0) { string t = RM_GraffitiKernel.MemoryOffText("Band", c); Check(t.Contains(" " + c + " goodwill") && t.Contains("once"), "N5: " + t); }
            }),
            // N3, N4, lead 6: the words for a finished cross-out order.
            ("N34", r =>
            {
                int apart = r.Next(0, 5); float w = new[] { 1f, 2f, 3f }[r.Next(3)];
                bool beside = RM_GraffitiKernel.CrossOutWentBeside(apart, w);
                Check(beside == (apart > w / 2f), "N4: apart " + apart + " width " + w);
                Check(!RM_GraffitiKernel.CrossOutWentBeside(0, w), "N4: on its own cell called beside");
                Check(!RM_GraffitiKernel.CrossOutWentBeside(1, 3f) && RM_GraffitiKernel.CrossOutWentBeside(1, 1f) && RM_GraffitiKernel.CrossOutWentBeside(2, 3f), "N4: the reviewer's case");
                bool already = r.Next(3) == 0, lure = r.Next(3) == 0;
                string t = RM_GraffitiKernel.CrossOutOrderText("Narda", already, beside, lure);
                if (already) Check(t != null && t.Contains("already crossed out") && t.Contains("dropped") && !t.Contains("beside"), "N3: " + t);
                else if (!beside) Check(t == null, "N4: a message for a mark under the order: " + t);
                else Check(t != null && t.Contains("beside the order") && (lure == t.Contains("still draws")) && t.StartsWith("Narda crossed out"), "N4/L6: " + t);
            }),
            // own: the lure's edge cell is the nearest that can reach the colony, however long the cut-off stretch before it.
            ("EDGE", r =>
            {
                int n = r.Next(1, 400);
                var d = new List<long>(); var t = new List<int>(); var g = new List<int>(); var ok = new List<bool>();
                int groupSize = r.Next(1, 14), blockedTo = r.Next(0, n + 1);
                bool honest = r.Next(4) != 0;       // groups that say the truth for all their cells, as regions do
                for (int i = 0; i < n; i++)
                {
                    d.Add(r.Next(0, 5) == 0 && i > 0 ? d[i - 1] : (i == 0 ? r.Next(0, 9) : d[i - 1] + r.Next(1, 9)));
                    t.Add(r.Next(0, 1000000));
                    g.Add(r.Next(20) == 0 ? -1 : i / groupSize);
                }
                // the cells nearer than blockedTo cannot reach; with honest groups a whole group shares its answer
                for (int i = 0; i < n; i++) ok.Add(honest ? (i / groupSize) * groupSize >= blockedTo : i >= blockedTo);
                int asks = 0;
                int got = RM_GraffitiKernel.NearestReachable(d, t, g, i => { asks++; return ok[i]; }, RM_GraffitiKernel.LureEdgeAsks);
                int want = -1;
                for (int i = 0; i < n; i++) if (ok[i] && (want < 0 || d[i] < d[want] || (d[i] == d[want] && t[i] < t[want]))) want = i;
                Check(asks <= RM_GraffitiKernel.LureEdgeAsks, "EDGE: asked " + asks);
                if (got >= 0) Check(ok[got], "EDGE: an unreachable cell chosen");
                if (honest && g.TrueForAll(x => x >= 0) && groupSize >= 4)
                    Check(got >= 0 == (want >= 0) && (got < 0 || (d[got] == d[want] && t[got] == t[want])), "EDGE: got " + got + " want " + want + " of " + n + " blocked " + blockedTo + " group " + groupSize);
                if (blockedTo == 0) Check(got == want && asks == 1, "EDGE: open map, " + asks + " asks, got " + got + " want " + want);
                Check(RM_GraffitiKernel.NearestReachable(new List<long>(), new List<int>(), new List<int>(), i => true, 5) == -1, "EDGE: empty");
            }),
        };

        // ════════════════════════ v039: review 038 (goodwill gained under a remembered insult shows; the cross-out picks the uncrossed mark) ════════════════════════
        private static readonly (string id, Action<Random> one)[] V039Items =
        {
            // Q1: whatever the base did since the read, what the tab shows is the base less what is held, what is held is never more than
            // the drop, and ending the memory by the switch never moves the number.
            ("Q1", r =>
            {
                int D = RM_GraffitiKernel.MemoryColdDrop;
                int before = r.Next(-100, 101), moved = r.Next(3) == 0 ? 0 : r.Next(-40, 61);
                int baseNow = Math.Max(-100, Math.Min(100, before + moved));
                Func<int, int> shownAt = b => Math.Min(b, RM_GraffitiKernel.MemoryMaxGoodwill(RM_GraffitiKernel.MemoryCeilingFrom(before, b), D));
                int shown = shownAt(baseNow), held = RM_GraffitiKernel.MemoryHeldNow(before, baseNow, D);
                Check(held == baseNow - shown, "Q1: held " + held + ", but base " + baseNow + " shows " + shown);
                Check(held >= 0 && held <= D, "Q1: held " + held + " (before " + before + ", base " + baseNow + ")");
                if (baseNow >= before && baseNow - D >= -70) Check(shown == baseNow - D, "Q1: a gain hidden: before " + before + ", base " + baseNow + ", shown " + shown);
                if (baseNow <= before) Check(shown == Math.Min(baseNow, before <= -70 ? before : Math.Max(before - D, -70)), "Q1 (question 8): a base that fell is held twice: before " + before + ", base " + baseNow + ", shown " + shown);
                Check(shown > -75 || shown == baseNow, "Q1: the insult alone turns them hostile: base " + baseNow + " shown " + shown);
                if (baseNow < 100) Check(shownAt(baseNow + 1) >= shown, "Q1: more goodwill shows less at base " + baseNow);
                int c = RM_GraffitiKernel.MemoryOffCharge(true, true, held);
                Check(baseNow - c == shown, "Q1: the number jumps at the switch: shown " + shown + ", after " + (baseNow - c));
                Check(RM_GraffitiKernel.MemoryCeilingFrom(RM_GraffitiKernel.NoLevelKept, baseNow) == baseNow, "Q1: an old memory has no level");
                // the easing, with the base where it is: never down, all the way back
                int ease = RM_GraffitiKernel.MemoryEaseDays * 60000, last = shown;
                for (int g = 0; g <= ease; g += r.Next(1, 20000))
                {
                    int sh = Math.Min(baseNow, RM_GraffitiKernel.MemoryMaxGoodwill(RM_GraffitiKernel.MemoryCeilingFrom(before, baseNow), RM_GraffitiKernel.MemoryDropNow(true, true, g, ease)));
                    Check(sh >= last && sh <= baseNow, "Q1: easing " + last + " -> " + sh);
                    last = sh;
                }
            }),
            // L3: a cross-out order strikes an uncrossed mark if one lies under it; among those, the old order (lure, nearest, widest).
            ("L3", r =>
            {
                int n = r.Next(0, 6);
                var off = new List<int>(); var w = new List<float>(); var lu = new List<bool>(); var cr = new List<bool>();
                for (int i = 0; i < n; i++) { off.Add(r.Next(0, 4)); w.Add(new[] { 1f, 2f, 3f }[r.Next(3)]); lu.Add(r.Next(3) == 0); cr.Add(r.Next(2) == 0); }
                int k = RM_GraffitiKernel.CrossOutStrikes(off, w, lu, cr);
                Check((k < 0) == (n == 0), "L3: " + k + " of " + n);
                if (n == 0) return;
                bool anyOpen = cr.Contains(false);
                Check(!anyOpen || !cr[k], "L3: a crossed-out mark struck while an uncrossed one lies under the order");
                var idx = Enumerable.Range(0, n).Where(i => cr[i] == cr[k]).ToList();
                int k2 = RM_GraffitiKernel.CrossOutStrikes(idx.Select(i => off[i]).ToList(), idx.Select(i => w[i]).ToList(), idx.Select(i => lu[i]).ToList());
                Check(idx[k2] == k, "L3: among equals the old pick changed: " + k + " vs " + idx[k2]);
                Check(RM_GraffitiKernel.CrossOutStrikes(off, w, lu, null) == RM_GraffitiKernel.CrossOutStrikes(off, w, lu), "L3: no crossed list");
                // the reviewer's case: a crossed-out lure (always first before) and a fresh tag
                Check(RM_GraffitiKernel.CrossOutStrikes(new[] { 1, 0 }, new[] { 3f, 1f }, new[] { true, false }, new[] { true, false }) == 1, "L3: the crossed lure wins over the fresh tag");
                Check(RM_GraffitiKernel.CrossOutStrikes(new[] { 1, 0 }, new[] { 3f, 1f }, new[] { true, false }, new[] { false, false }) == 0, "L3: a fresh lure no longer first");
            }),
        };

        private static List<string> V039(int n, int seed)
        {
            var fails = new List<string>();
            foreach (var it in V039Items)
            {
                int each = Math.Max(n / V039Items.Length, 1);
                var f = Loop("v039 " + it.id, each, seed, r => { Steps++; it.one(r); });
                Console.WriteLine($"  v039 {it.id}: {each} cases, {(f.Count == 0 ? "GREEN" : "RED " + f.Count)}");
                fails.AddRange(f);
            }
            return fails;
        }

        private static List<string> V038(int n, int seed)
        {
            var fails = new List<string>();
            foreach (var it in V038Items)
            {
                int each = Math.Max(n / V038Items.Length, 1);
                var f = Loop("v038 " + it.id, each, seed, r => { Steps++; it.one(r); });
                Console.WriteLine($"  v038 {it.id}: {each} cases, {(f.Count == 0 ? "GREEN" : "RED " + f.Count)}");
                fails.AddRange(f);
            }
            return fails;
        }

        private static List<string> V037(int n, int seed)
        {
            var fails = new List<string>();
            foreach (var it in V037Items)
            {
                int each = Math.Max(n / V037Items.Length, 1);
                var f = Loop("v037 " + it.id, each, seed, r => { Steps++; it.one(r); });
                Console.WriteLine($"  v037 {it.id}: {each} cases, {(f.Count == 0 ? "GREEN" : "RED " + f.Count)}");
                fails.AddRange(f);
            }
            return fails;
        }

        private static List<string> V035(int n, int seed)
        {
            var fails = new List<string>();
            foreach (var it in V035Items)
            {
                int each = Math.Max(n / V035Items.Length, 1);
                var f = Loop("v035 " + it.id, each, seed, r => { Steps++; it.one(r); });
                Console.WriteLine($"  v035 {it.id}: {each} cases, {(f.Count == 0 ? "GREEN" : "RED " + f.Count)}");
                fails.AddRange(f);
            }
            return fails;
        }

        private static List<string> V034(int n, int seed)
        {
            var fails = new List<string>();
            foreach (var it in V034Items)
            {
                int each = Math.Max(n / V034Items.Length, 1);
                var f = Loop("v034 " + it.id, each, seed, r => { Steps++; it.one(r); });
                Console.WriteLine($"  v034 {it.id}: {each} cases, {(f.Count == 0 ? "GREEN" : "RED " + f.Count)}");
                fails.AddRange(f);
            }
            return fails;
        }

        private static List<string> V033(int n, int seed)
        {
            var fails = new List<string>();
            foreach (var it in V033Items)
            {
                int each = Math.Max(n / V033Items.Length, 1);
                var f = Loop("v033 " + it.id, each, seed, r => { Steps++; it.one(r); });
                Console.WriteLine($"  v033 {it.id}: {each} cases, {(f.Count == 0 ? "GREEN" : "RED " + f.Count)}");
                fails.AddRange(f);
            }
            return fails;
        }

        private static List<string> V032(int n, int seed)
        {
            var fails = new List<string>();
            foreach (var it in V032Items)
            {
                int each = Math.Max(n / V032Items.Length, 1);
                var f = Loop("v032 " + it.id, each, seed, r => { Steps++; it.one(r); });
                Console.WriteLine($"  v032 {it.id}: {each} cases, {(f.Count == 0 ? "GREEN" : "RED " + f.Count)}");
                fails.AddRange(f);
            }
            return fails;
        }

        public static bool Run(double scale, int? oneSeed, string only)
        {
            var sw = Stopwatch.StartNew();
            bool ok = true;
            int N(int n) { return oneSeed.HasValue ? 1 : (int)(n * scale); }
            int S(int baseSeed) { return oneSeed ?? baseSeed; }
            var fam = new (string name, Func<List<string>> run)[]
            {
                ("social", () => Social(N(20000), S(1))),
                ("pick", () => Pick(N(3000), S(1))),
                ("gates", () => Gates()),
                ("react", () => React()),
                ("misc", () => Misc(1, 1)),
                ("cells", () => Cells(N(6000), S(1))),
                ("lure", () => Lure(N(4000), S(1))),
                ("wall", () => Wall()),
                ("paint", () => Paint()),
                ("weather", () => Weather(N(400), S(1))),
                ("beauty", () => Beauty()),
                ("pressure", () => Pressure(N(4000), S(1))),
                ("kernel6", () => KernelSix(N(2000), S(1))),
                ("sting", () => Sting(N(20000), S(1))),
                ("v020", () => V020(N(20000), S(1))),
                ("dream", () => Dream(N(20000), S(1))),
                ("v023", () => V023(N(20000), S(1))),
                ("v024", () => V024(N(20000), S(1))),
                ("v030", () => V030(N(20000), S(1))),
                ("v031", () => V031(N(20000), S(1))),
                ("v032", () => V032(N(20000), S(1))),
                ("v033", () => V033(N(6000), S(1))),
                ("v034", () => V034(N(8000), S(1))),
                ("v035", () => V035(N(8000), S(1))),
                ("v036", () => V036(N(6000), S(1))),
                ("v037", () => V037(N(6000), S(1))),
                ("v038", () => V038(N(6000), S(1))),
                ("v039", () => V039(N(6000), S(1))),
            };
            foreach (var f in fam)
            {
                if (only != null && f.name != only) continue;
                long c0 = Cases, s0 = Steps; var t = Stopwatch.StartNew();
                var fails = f.run();
                Console.WriteLine($"fuzz {f.name}: {Cases - c0} cases, {Steps - s0} steps, {t.Elapsed.TotalSeconds:F2}s, {(fails.Count == 0 ? "0 failures" : fails.Count + " FAILURES")}");
                foreach (var m in fails) Console.WriteLine("FAIL " + m);
                if (fails.Count > 0) ok = false;
            }
            if (only != null && !fam.Any(f => f.name == only)) { Console.WriteLine("FAIL unknown --fuzz-only family: " + only); return false; }
            if (Cases == 0) { Console.WriteLine("FAIL no cases ran (--fuzz-scale too small?); a fuzz that checked nothing is not a pass"); return false; }
            if (only == null && !oneSeed.HasValue && scale >= 1)
            {
                Console.WriteLine($"reached: picks {Picks}, leading-zero pools {ZeroFirst}, fall-backs to last {Fallbacks}, capped pools {Capped}, tied lures {Ties}");
                if (Picks == 0 || ZeroFirst == 0 || Fallbacks == 0 || Capped == 0 || Ties == 0) { Console.WriteLine("FAIL fuzz never reached picks / leading zero / fall-back / cap / tie (blind)"); ok = false; }
            }
            Console.WriteLine($"graffiti fuzz: {Cases} cases, {Steps} steps, {sw.Elapsed.TotalSeconds:F2}s total -> {(ok ? "OK" : "FAILED")}");
            return ok;
        }
    }
}
