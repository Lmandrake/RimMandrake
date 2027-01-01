using System;
using System.Collections.Generic;
using System.Linq;
using HarmonyLib;
using RimWorld;
using RimWorld.Planet;
using UnityEngine;
using Verse;
using Verse.AI;
using Verse.AI.Group;

namespace RimMandrake.Graffiti
{
    // ════════════════════════════════════════════════════════════════════════════════════════════════════════════
    // Run 2 (HanSolo), the dream. Four things the owner chose on 2026-12-16, each with its own switch in Mod Settings
    // (RM_GraffitiSettings.factionMemoryEnabled, raiderLuresEnabled, luminousEnabled, secondLooksEnabled), each of
    // which off gives 0.1.0's behaviour. The rules are in RM_GraffitiKernel ("the dream"); this file is where the
    // game meets them.
    // ════════════════════════════════════════════════════════════════════════════════════════════════════════════

    public static class RM_GraffitiDream
    {
        /// <summary>Reprint every mark on every map (a looks switch changed).</summary>
        public static void RedrawAllMarks()
        {
            if (Current.Game == null) return;
            foreach (Map map in Find.Maps)
            {
                MapComponent_GraffitiSocial comp = MapComponent_GraffitiSocial.For(map);
                if (comp == null) continue;
                foreach (Filth_Mark m in comp.marks)
                {
                    if (!m.Spawned) continue;
                    m.LooksChanged();
                    map.mapDrawer.MapMeshDirty(m.Position, MapMeshFlagDefOf.Things);
                }
            }
        }
    }

    // ──────────────────────────────────────────── factions remember insults ────────────────────────────────────────────
    // 0.1.0: a visitor reads an insult to their faction, goodwill drops once, and that mark never matters to them again.
    // Now the faction remembers. While an insult to it stands on a colony wall (uncrossed), its goodwill is held
    // MemoryColdDrop under where it stood before the insult (0.3.5, the owner; 0.3.9: or under the base now, once that has risen above it): a ceiling (Faction.GoodwillWith = min(base, GoodwillSituationManager max)),
    // so nothing is taken that does not come back (0.3.7: the read itself no longer charges the base of a faction that remembers). The Factions tab names the reason. Later visitors remark on it. When
    // the last such insult goes (scrubbed, crossed out, weathered, its wall gone) the ceiling eases off over
    // MemoryEaseDays and the memory ends. A story, never a permanent tax.

    public class RM_InsultMemory : IExposable
    {
        public Faction faction;
        public int since = -1;
        public int goneSince = -1;          // -1 while an insult to them stands
        public int lastRemark = -999999;
        public int lastDrop;
        public int lastBase = int.MinValue;     // 0.3.9 (Q1): not saved; the ceiling follows a base that rises, so the tab is refreshed when it moves
        // 0.3.5 (owner, question 8): the faction's base goodwill when the insult was first read, before its one-time charge
        public int levelBefore = RM_GraffitiKernel.NoLevelKept;
        // 0.3.7 (review 036 R1): false on a record loaded from 0.3.6 or before, whose read also charged the base (given back once: Refresh)
        public bool noBaseCharge;

        public void ExposeData()
        {
            Scribe_References.Look(ref faction, "faction");
            Scribe_Values.Look(ref since, "since", -1);
            Scribe_Values.Look(ref goneSince, "goneSince", -1);
            Scribe_Values.Look(ref lastRemark, "lastRemark", -999999);
            Scribe_Values.Look(ref lastDrop, "lastDrop");
            Scribe_Values.Look(ref levelBefore, "levelBefore", RM_GraffitiKernel.NoLevelKept);
            Scribe_Values.Look(ref noBaseCharge, "noBaseCharge", false);
        }
    }

    public class GameComponent_GraffitiMemory : GameComponent
    {
        private List<RM_InsultMemory> memories = new List<RM_InsultMemory>();

        /// <summary>For proofs: what was last told to the player, and how often.</summary>
        public string lastLetter, lastEase;
        public string lastOff;
        public int lettersSent, easesSent, remarks, offCharges;

        public GameComponent_GraffitiMemory(Game game)
        {
            RaiderLure.ResetForGame();     // 0.3.4 (N4): built once per new game and per load
        }

        public static GameComponent_GraffitiMemory Get => Current.Game?.GetComponent<GameComponent_GraffitiMemory>();

        public static int EaseTicks => RM_GraffitiKernel.MemoryEaseDays * GenDate.TicksPerDay;

        public RM_InsultMemory Of(Faction f)
        {
            if (f == null) return null;
            for (int i = 0; i < memories.Count; i++) if (memories[i].faction == f) return memories[i];
            return null;
        }

        /// <summary>The colony's own uncrossed insults to this faction, standing on a home map.</summary>
        public static List<Filth_Mark> StandingInsults(Faction f)
        {
            var found = new List<Filth_Mark>();
            if (f == null || Faction.OfPlayerSilentFail == null) return found;
            foreach (Map map in Find.Maps)
            {
                if (!map.IsPlayerHome) continue;
                MapComponent_GraffitiSocial comp = MapComponent_GraffitiSocial.For(map);
                if (comp == null) continue;
                foreach (Filth_Mark m in comp.marks)
                {
                    if (m.Spawned && !m.defaced && m.targetFaction == f && m.makerFaction == Faction.OfPlayer && m.Meaning == RM_Meaning.Insult) found.Add(m);
                }
            }
            return found;
        }

        /// <summary>How much colder this faction is held right now.</summary>
        public int DropFor(Faction f)
        {
            RM_InsultMemory mem = Of(f);
            if (mem == null) return 0;
            int now = Find.TickManager.TicksGame;
            return RM_GraffitiKernel.MemoryDropNow(RM_GraffitiSettings.factionMemoryEnabled, true, mem.goneSince < 0 ? -1 : now - mem.goneSince, EaseTicks);
        }

        /// <summary>0.3.8 (review 037 N1): what the memory really holds off this faction's goodwill now (see the kernel).</summary>
        public int HeldFor(Faction f)
        {
            RM_InsultMemory mem = Of(f);
            if (mem == null) return 0;
            return RM_GraffitiKernel.MemoryHeldNow(mem.levelBefore, Faction.OfPlayer.BaseGoodwillWith(f), DropFor(f));
        }

        /// <summary>A visitor of this faction has read an insult to it: from now the faction knows. True when this read began the memory
        /// (its letter went out).</summary>
        public bool Remember(Faction f, Filth_Mark mark)
        {
            if (!RM_GraffitiSettings.factionMemoryEnabled || f == null || f.IsPlayer || !f.HasGoodwill) return false;
            int now = Find.TickManager.TicksGame;
            RM_InsultMemory mem = Of(f);
            if (mem != null)
            {
                mem.goneSince = -1;     // painted again while they still smarted: no second letter
                Recalculate();
                return false;
            }
            // 0.3.5 (question 8): called before the visit's charge lands, so this is where goodwill stood before the insult
            memories.Add(new RM_InsultMemory { faction = f, since = now, lastRemark = now, levelBefore = Faction.OfPlayer.BaseGoodwillWith(f), noBaseCharge = true });
            Recalculate();
            // 0.3.8 (N1): the letter says what is really held: a faction near hostility is held less than the drop, or not at all
            int held = HeldFor(f);
            lastLetter = RM_GraffitiKernel.MemoryLetterText(f.Name, held);
            lettersSent++;
            GraffitiSocial.Trace(f.Name + " remembers the insult" + (mark != null ? " @" + mark.Position : "") + " (held " + held + ")");
            Find.LetterStack.ReceiveLetter("An insult remembered", lastLetter, held > 0 ? LetterDefOf.NegativeEvent : LetterDefOf.NeutralEvent,
                mark != null && mark.Spawned ? GraffitiSocial.WallTargetOf(mark) : LookTargets.Invalid, f);
            return true;
        }

        /// <summary>A later visitor of a faction that remembers sees the insult still up: a remark, once a visit. No goodwill moves; the ceiling already says it.</summary>
        public bool RemarkDue(Faction f)
        {
            if (!RM_GraffitiSettings.factionMemoryEnabled) return false;
            RM_InsultMemory mem = Of(f);
            return mem != null && mem.goneSince < 0 && Find.TickManager.TicksGame - mem.lastRemark > RM_GraffitiKernel.VisitTicks;
        }

        public void Remarked(Faction f, Pawn visitor, Filth_Mark mark)
        {
            RM_InsultMemory mem = Of(f);
            if (mem == null) return;
            mem.lastRemark = Find.TickManager.TicksGame;
            remarks++;
            GraffitiSocial.Trace(visitor.LabelShort + " of " + f.Name + " sees the insult still standing @" + mark.Position + " (remembered since " + mem.since + ")");
            GraffitiSocial.SayAngry(visitor, "Still up there. We haven't forgotten.");
        }

        public override void GameComponentTick()
        {
            if (Find.TickManager.TicksGame % GenTicks.TickRareInterval == 7) Refresh();
            if (Find.TickManager.TicksGame % GenTicks.TickRareInterval == 131) RaiderLure.TickOwed();     // 0.3.5 (F2)
        }

        public void Refresh()
        {
            if (memories.Count == 0) return;
            int now = Find.TickManager.TicksGame;
            bool on = RM_GraffitiSettings.factionMemoryEnabled;
            bool changed = false;
            for (int i = memories.Count - 1; i >= 0; i--)
            {
                RM_InsultMemory mem = memories[i];
                if (mem.faction == null || mem.faction.defeated) { memories.RemoveAt(i); changed = true; continue; }
                if (RM_GraffitiKernel.OldRefundDue(on, mem.noBaseCharge))     // 0.3.8 (N5): not with the switch off
                {
                    // 0.3.7 (R1): a memory from 0.3.6 or before had its read charged to the base too, which never came back. Give it back
                    // once; the ceiling keeps the number where it is while the insult stands, and the easing then shows.
                    mem.noBaseCharge = true;
                    int back = RM_GraffitiKernel.OldMemoryRefund(mem.levelBefore, Faction.OfPlayer.BaseGoodwillWith(mem.faction));
                    if (back > 0)
                    {
                        // set, not TryAffectGoodwillWith: the game scales a change by a quarter toward the natural level, and this is a return, not an event
                        SetBase(mem.faction, Math.Min(100, Faction.OfPlayer.BaseGoodwillWith(mem.faction) + back));
                        GraffitiSocial.Trace(mem.faction.Name + ": an old memory's one-time charge given back to the base (" + back + ")");
                        changed = true;
                    }
                }
                bool stands = StandingInsults(mem.faction).Count > 0;
                if (stands && mem.goneSince >= 0) mem.goneSince = -1;
                else if (!stands && mem.goneSince < 0)
                {
                    int heldThen = on ? HeldFor(mem.faction) : 0;
                    mem.goneSince = now;
                    if (on)
                    {
                        lastEase = RM_GraffitiKernel.MemoryEaseText(mem.faction.Name, heldThen);     // 0.3.8 (N1): no comeback promised when nothing was held
                        easesSent++;
                        GraffitiSocial.Tell(lastEase, LookTargets.Invalid, heldThen > 0 ? MessageTypeDefOf.PositiveEvent : MessageTypeDefOf.NeutralEvent);
                    }
                }
                if (!on)
                {
                    // 0.3.8 (review 037 N5): switched off with the insult still up. The setting promises "a visit costs goodwill once": a
                    // 0.3.7 memory took nothing at its read, so what it was holding is charged to the base now, once. The number in the
                    // Factions tab stays where it was; only the reason line goes (0.3.9, Q1: also when goodwill was earned meanwhile,
                    // since the ceiling follows the base up and what is held is never more than the drop).
                    int baseNow = Faction.OfPlayer.BaseGoodwillWith(mem.faction);
                    int charge = RM_GraffitiKernel.MemoryOffCharge(mem.noBaseCharge, mem.goneSince < 0,
                        RM_GraffitiKernel.MemoryHeldNow(mem.levelBefore, baseNow, RM_GraffitiKernel.MemoryColdDrop));
                    if (charge > 0)
                    {
                        SetBase(mem.faction, Math.Max(-100, baseNow - charge));
                        // 0.3.9 (code lead 10 of review 038): a loss for good belongs in the Factions tab's "Recent events", as the
                        // 0.1.0 read charge is (the game's own goodwill call writes this line; SetBase alone left none)
                        Find.HistoryEventsManager.RecordEvent(new HistoryEvent(RMGraffitiDefOf.RM_Graffiti_WallInsult,
                            mem.faction.Named(HistoryEventArgsNames.AffectedFaction), (-charge).Named(HistoryEventArgsNames.CustomGoodwill)));
                        offCharges++;
                        lastOff = RM_GraffitiKernel.MemoryOffText(mem.faction.Name, charge);
                        GraffitiSocial.Trace(mem.faction.Name + ": memory switched off with the insult standing, " + charge + " charged to the base once");
                        GraffitiSocial.Tell(lastOff, LookTargets.Invalid, MessageTypeDefOf.NeutralEvent);
                    }
                }
                // Fix pass A-F9: with the switch off nothing is remembered, old records included (before, an old record charged again when switched on).
                if (RM_GraffitiKernel.MemoryOver(on, mem.goneSince < 0 ? -1 : now - mem.goneSince, EaseTicks))
                {
                    GraffitiSocial.Trace(mem.faction.Name + " lets the insult go");
                    memories.RemoveAt(i);
                    changed = true;
                    continue;
                }
                int drop = DropFor(mem.faction);
                if (drop != mem.lastDrop) { mem.lastDrop = drop; changed = true; }
                int baseSeen = Faction.OfPlayer.BaseGoodwillWith(mem.faction);     // 0.3.9 (Q1): the game recalculates ceilings only every 1000 ticks
                if (baseSeen != mem.lastBase) { mem.lastBase = baseSeen; changed = true; }
            }
            if (changed) Recalculate();
        }

        /// <summary>The base goodwill between the colony and this faction, written on both relations (no event, no scaling).</summary>
        private static void SetBase(Faction f, int to)
        {
            FactionRelation theirs = f.RelationWith(Faction.OfPlayer, allowNull: true), ours = Faction.OfPlayer.RelationWith(f, allowNull: true);
            if (theirs != null) theirs.baseGoodwill = to;
            if (ours != null) ours.baseGoodwill = to;
        }

        private static void Recalculate()
        {
            if (Current.ProgramState == ProgramState.Playing) Find.GoodwillSituationManager?.RecalculateAll(canSendHostilityChangedLetter: false);
        }

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Collections.Look(ref memories, "rmInsultMemories", LookMode.Deep);
            RaiderLure.ExposeHurts();     // 0.3.4 (N4)
            RaiderLure.ExposeOwed();      // 0.3.5 (F2)
            RaiderLure.ExposeCalls();     // 0.3.5 (question 7)
            RaiderLure.ExposeDecided();   // 0.3.6 (a load mid-arrival keeps its lure)
            if (Scribe.mode == LoadSaveMode.PostLoadInit)
            {
                if (memories == null) memories = new List<RM_InsultMemory>();
                memories.RemoveAll(m => m == null || m.faction == null);
            }
        }
    }

    public class GoodwillSituationWorker_RememberedInsult : GoodwillSituationWorker
    {
        public override int GetMaxGoodwill(Faction other)
        {
            if (Current.ProgramState == ProgramState.Entry || other == null || Faction.OfPlayerSilentFail == null) return 100;
            GameComponent_GraffitiMemory comp = GameComponent_GraffitiMemory.Get;
            if (comp == null) return 100;
            int drop = comp.DropFor(other);
            if (drop <= 0) return 100;
            RM_InsultMemory mem = comp.Of(other);
            return RM_GraffitiKernel.MemoryMaxGoodwill(RM_GraffitiKernel.MemoryCeilingFrom(mem?.levelBefore ?? RM_GraffitiKernel.NoLevelKept, Faction.OfPlayer.BaseGoodwillWith(other)), drop);
        }
    }

    // ──────────────────────────────────────────── raiders paint lures ────────────────────────────────────────────
    // After a raid, one of the leaving raiders may spray a lure (RM_Graffiti_RaiderLure) on an outer wall of the colony.
    // That faction's next raid is drawn to that wall, both ways (the open point, decided here): an edge arrival comes in
    // at the map-edge cell nearest the wall, and a breaching raid breaks in at it (BreachBiasHook reads raiderLure
    // marks as breach lures). The colony answers: scrubbing it or painting over it removes the mark and ends it;
    // crossing it out does not (the owner, 2026-11-07).

    public static class RaiderLure
    {
        /// <summary>Proof control: the next leaving raid leaves a lure whatever the roll says (1), never does (-1), or rolls (0).</summary>
        public static int ProbeForce;

        /// <summary>Proof control (0.3.7): TryDraw only reads where a raid would arrive; no call consumed, no decision kept, no message.</summary>
        public static bool ProbeQuiet;

        /// <summary>For proofs: the last raid a lure drew, in words.</summary>
        public static string LastDraw = "-";
        public static int Draws, Painted;
        public static string LastLetter = "-";

        // 0.3.0: when each band's last "Marked as prey" letter went out (not saved: it only folds the same departure's pressure letter)
        private static readonly Dictionary<int, int> letterTick = new Dictionary<int, int>();
        public static bool LetteredLately(Faction f)
        {
            return f != null && letterTick.TryGetValue(f.loadID, out int t) && Find.TickManager.TicksGame - t >= 0 && Find.TickManager.TicksGame - t < GenDate.TicksPerHour * 2;
        }

        public static bool IsLure(Filth_Mark m) { return m != null && m.def.GetModExtension<ModExtension_Graffiti>()?.raiderLure == true; }

        /// <summary>This faction's lures on this map's walls, crossed out or not, oldest first.</summary>
        public static List<Filth_Mark> Standing(Map map, Faction f)
        {
            var found = new List<Filth_Mark>();
            MapComponent_GraffitiSocial comp = MapComponent_GraffitiSocial.For(map);
            if (comp == null || f == null) return found;
            foreach (Filth_Mark m in comp.marks)
            {
                if (m.Spawned && !m.Destroyed && m.makerFaction == f && IsLure(m)) found.Add(m);
            }
            found.Sort((a, b) => a.placedTick != b.placedTick ? a.placedTick.CompareTo(b.placedTick) : a.thingIDNumber.CompareTo(b.thingIDNumber));
            return found;
        }

        /// <summary>The lure that draws this faction's raid on this map now, or null.</summary>
        public static Filth_Mark Drawing(Map map, Faction f) { return Pick(map, f, Find.TickManager.TicksGame); }

        /// <summary>0.3.3 (F2): the band's lure that draws a raid, by ONE roll per raid (RM_GraffitiKernel.LureBandPick): the roll is against
        /// the band's strongest blood and the raid makes for that lure, so a wall of faint lures pulls no harder than its freshest one.
        /// The roll is seeded by the band and `seed` (the tick, or the breaching lord), so the hooks one raid passes through agree.</summary>
        public static Filth_Mark Pick(Map map, Faction f, int seed)
        {
            if (map == null || f == null) return null;
            List<Filth_Mark> all = Standing(map, f);
            if (all.Count == 0) return null;
            var eligible = new List<bool>(all.Count);
            var bloods = new List<float>(all.Count);
            foreach (Filth_Mark m in all)
            {
                eligible.Add(RM_GraffitiKernel.LureDraws(RM_GraffitiSettings.raiderLuresEnabled, m.Spawned, m.defaced, m.makerFaction == f));
                bloods.Add(m.BloodNow());
            }
            int k = RM_GraffitiKernel.LureBandPick(RM_GraffitiSettings.raiderLuresEnabled, eligible, bloods, BandRoll(f, seed));
            return k >= 0 ? all[k] : null;
        }

        // 0.3.2 (N3): each band's last arrival decision while it had a lure here: when, and which lure drew it (-1 none). The breach of the
        // same raid follows it, so a raid that walked in elsewhere does not then break in at the lure's wall. Saved since 0.3.6 (a load in
        // the middle of an arrival let the breach roll again and pick another lure or none); decisions over a day old are not kept.
        private static readonly Dictionary<int, (int tick, int lure)> decided = new Dictionary<int, (int tick, int lure)>();

        internal static void ExposeDecided()
        {
            List<int> fs = null, lures = null, ticks = null;
            if (Scribe.mode == LoadSaveMode.Saving)
            {
                int now = Find.TickManager.TicksGame;
                fs = decided.Keys.Where(k => now - decided[k].tick <= GenDate.TicksPerDay).ToList();
                lures = fs.Select(k => decided[k].lure).ToList(); ticks = fs.Select(k => decided[k].tick).ToList();
            }
            Scribe_Collections.Look(ref fs, "rmLureDecidedFactions", LookMode.Value);
            Scribe_Collections.Look(ref lures, "rmLureDecidedLures", LookMode.Value);
            Scribe_Collections.Look(ref ticks, "rmLureDecidedTicks", LookMode.Value);
            if (Scribe.mode == LoadSaveMode.LoadingVars)
            {
                decided.Clear();
                if (fs != null && lures != null && ticks != null)
                    for (int i = 0; i < fs.Count && i < lures.Count && i < ticks.Count; i++) decided[fs[i]] = (ticks[i], lures[i]);
            }
        }

        /// <summary>Proof read-out: "faction loadID:lure id@tick" for each arrival decision kept.</summary>
        public static string DecidedRead() { return decided.Count == 0 ? "none" : string.Join(",", decided.Select(kv => kv.Key + ":" + kv.Value.lure + "@" + kv.Value.tick)); }

        /// <summary>0.3.2 (N3): does this lure draw this raid's breach? The raid's own arrival decision if made within a day, else its own roll.</summary>
        public static bool DrawsBreach(Filth_Mark m, Faction raid, int lordId)
        {
            if (raid != null && decided.TryGetValue(raid.loadID, out var d))
            {
                int age = Find.TickManager.TicksGame - d.tick;
                if (age >= 0 && age <= GenDate.TicksPerDay) return d.lure == m.thingIDNumber;
            }
            return m != null && m.Spawned && Pick(m.Map, raid, lordId) == m;     // 0.3.3 (F2): the band's one roll, by its lord
        }

        /// <summary>Proof control (not saved): force (1) or forbid (-1) the draw's roll; 0 rolls.</summary>
        public static int ProbeDraw, ProbeSeedShift;
        /// <summary>Proof read-out: the lure the last drawn raid made for.</summary>
        public static Filth_Mark LastDrawnLure;

        /// <summary>0.3.2 (N3): the draw's roll for this lure, fixed by a seed so that every hook of one raid (or one breach grid) reads the same.</summary>
        public static float BandRoll(Faction f, int seed)
        {
            if (ProbeDraw > 0) return 0f;
            if (ProbeDraw < 0) return 1f;
            return Rand.ValueSeeded(Gen.HashCombineInt(f.loadID * 7 + 0x4c75, (seed + ProbeSeedShift) ^ 0x4c757265));
        }

        /// <summary>Would a mark painted at this cell go over a lure? Leaving raiders don't tag over a lure (their own band's or a rival's:
        /// live 2026-12-16, a second band's exit tag went straight over the first band's lure).</summary>
        public static bool LureNear(IntVec3 cell, Map map)
        {
            MapComponent_GraffitiSocial comp = MapComponent_GraffitiSocial.For(map);
            if (comp == null) return false;
            foreach (Filth_Mark m in comp.marks)
            {
                if (m.Spawned && RM_GraffitiKernel.LureShown(RM_GraffitiSettings.raiderLuresEnabled, IsLure(m)) && (m.Position - cell).LengthHorizontalSquared <= 9) return true;
            }
            return false;
        }

        /// <summary>A leaving raider sprays the lure near where they stand. True if it went up.</summary>
        internal static bool TryPaint(Pawn raider, bool leaving = true)
        {
            Map map = raider.Map;
            if (map == null || !RM_GraffitiKernel.LureMapAllowed(map.IsPlayerHome)) return false;
            ThingDef def = RMGraffitiDefOf.RM_Graffiti_RaiderLure;
            if (!GraffitiJobUtility.TryFindLureCellNear(raider.Position, map, GraffitiPool.FitWidthOf(def), out IntVec3 cell)) return false;     // 0.2.4 (F1)
            float room = GraffitiJobUtility.WallRoom(cell, map);
            if (GraffitiPool.FitWidthOf(def) > room) return false;
            Filth_Mark made = Filth_Mark.MakeMark(cell, map, def, raider, fit: GraffitiPool.FitFor(def, room));
            if (made == null) return false;
            Painted++;
            GraffitiSocial.Trace(raider.LabelShort + " of " + raider.Faction?.Name + " leaves a lure @" + cell);
            // 0.3.0: a letter, the claim in plain words (the owner: "the band has marked the colony as prey", no countdown)
            LastLetter = LetterText(raider, made, leaving);
            if (raider.Faction != null) letterTick[raider.Faction.loadID] = Find.TickManager.TicksGame;
            Find.LetterStack.ReceiveLetter("Marked as prey", LastLetter, LetterDefOf.NegativeEvent, GraffitiSocial.WallTargetOf(made), raider.Faction);
            return true;
        }

        // 0.3.5 (review 034 F2): lures a band owes: its lord (loadID), the tick it turned, and its faction. Saved with the game.
        private static readonly List<(int lord, int tick, int faction)> owed = new List<(int lord, int tick, int faction)>();
        public static int OwedPainted;
        public static int OwedCount => owed.Count;

        internal static void Owe(Lord lord)
        {
            if (lord == null || lord.faction == null) return;
            owed.RemoveAll(o => o.lord == lord.loadID);
            owed.Add((lord.loadID, Find.TickManager.TicksGame, lord.faction.loadID));
            GraffitiSocial.Trace(lord.faction.Name + " owes a lure: nobody stood by a wall at the turn");
        }

        private static Lord LordById(int id)
        {
            foreach (Map map in Find.Maps)
                foreach (Lord l in map.lordManager.lords)
                    if (l.loadID == id) return l;
            return null;
        }

        /// <summary>Every 250 ticks: each owed lure, sprayed by the first raider of its band within reach of a colony wall; dropped once the band
        /// is gone, has a lure here after all, or LureOwedTicks have passed.</summary>
        internal static void TickOwed()
        {
            if (owed.Count == 0) return;
            int now = Find.TickManager.TicksGame;
            for (int i = owed.Count - 1; i >= 0; i--)
            {
                var o = owed[i];
                Lord lord = LordById(o.lord);
                bool onMap = lord != null && lord.Map != null && lord.faction != null && lord.ownedPawns.Any(p => p != null && p.Spawned && p.Map == lord.Map);
                if (!RM_GraffitiKernel.LureStillOwed(RM_GraffitiSettings.raiderLuresEnabled && RM_GraffitiSettings.paintingEnabled && RM_GraffitiSettings.raidExitTaggingEnabled,
                    onMap, now - o.tick, onMap ? Standing(lord.Map, lord.faction).Count : 0))
                {
                    GraffitiSocial.Trace("an owed lure is dropped: " + (!onMap ? "the band is off the map" : now - o.tick > RM_GraffitiKernel.LureOwedTicks ? "no raider passed a wall in time" : "a lure of theirs stands, or lures are off"));
                    owed.RemoveAt(i);
                    continue;
                }
                if (!RaidExitTaggerMod.IsLeavingToil(lord.CurLordToil)) continue;
                bool leaving = !(lord.CurLordToil is LordToil_DoOpportunisticTaskOrCover);
                foreach (Pawn pawn in lord.ownedPawns.ToArray())
                {
                    if (pawn == null || !pawn.Spawned || pawn.Map != lord.Map || pawn.Downed || pawn.Dead || pawn.RaceProps == null || !pawn.RaceProps.Humanlike) continue;
                    if (TryPaint(pawn, leaving))
                    {
                        OwedPainted++;
                        owed.RemoveAt(i);
                        break;
                    }
                }
            }
        }

        internal static void ExposeOwed()
        {
            List<int> lords = null, ticks = null, factions = null;
            if (Scribe.mode == LoadSaveMode.Saving)
            {
                lords = owed.Select(o => o.lord).ToList(); ticks = owed.Select(o => o.tick).ToList(); factions = owed.Select(o => o.faction).ToList();
            }
            Scribe_Collections.Look(ref lords, "rmLureOwedLords", LookMode.Value);
            Scribe_Collections.Look(ref ticks, "rmLureOwedTicks", LookMode.Value);
            Scribe_Collections.Look(ref factions, "rmLureOwedFactions", LookMode.Value);
            if (Scribe.mode == LoadSaveMode.LoadingVars)
            {
                owed.Clear();
                if (lords != null && ticks != null && factions != null)
                    for (int i = 0; i < lords.Count && i < ticks.Count && i < factions.Count; i++) owed.Add((lords[i], ticks[i], factions[i]));
            }
        }

        // 0.3.5 (owner, question 7): the lure whose own daily call brought a raid, per band (faction loadID -> lure thingID, tick of the call).
        // The raid it brought makes for it without a second roll. Saved with the game.
        private static readonly Dictionary<int, (int lure, int tick)> calledBy = new Dictionary<int, (int lure, int tick)>();
        public static int CalledArrivals;

        internal static void ExposeCalls()
        {
            List<int> fs = null, lures = null, ticks = null;
            if (Scribe.mode == LoadSaveMode.Saving)
            {
                fs = calledBy.Keys.ToList(); lures = fs.Select(k => calledBy[k].lure).ToList(); ticks = fs.Select(k => calledBy[k].tick).ToList();
            }
            Scribe_Collections.Look(ref fs, "rmLureCallFactions", LookMode.Value);
            Scribe_Collections.Look(ref lures, "rmLureCallLures", LookMode.Value);
            Scribe_Collections.Look(ref ticks, "rmLureCallTicks", LookMode.Value);
            if (Scribe.mode == LoadSaveMode.LoadingVars)
            {
                calledBy.Clear();
                if (fs != null && lures != null && ticks != null)
                    for (int i = 0; i < fs.Count && i < lures.Count && i < ticks.Count; i++) calledBy[fs[i]] = (lures[i], ticks[i]);
            }
        }

        /// <summary>0.3.5 (question 7): the standing lure of this band that called this raid, or null (none called, gone, or the call is stale).</summary>
        private static Filth_Mark CalledLure(Map map, Faction f)
        {
            if (f == null || !calledBy.TryGetValue(f.loadID, out var c)) return null;
            Filth_Mark lure = Standing(map, f).FirstOrDefault(m => m.thingIDNumber == c.lure);
            if (!RM_GraffitiKernel.CalledRaidMakesForLure(RM_GraffitiSettings.raiderLuresEnabled, lure != null, lure != null && lure.makerFaction == f, Find.TickManager.TicksGame - c.tick))
            {
                if (lure == null || Find.TickManager.TicksGame - c.tick > RM_GraffitiKernel.LureCallWindowTicks) calledBy.Remove(f.loadID);
                return null;
            }
            return lure;
        }

        /// <summary>The edge cell a raid drawn by this lure walks in by: the walkable, unfogged edge cell nearest the lure's wall that can
        /// reach the colony. Invalid if there is none.</summary>
        public static IntVec3 EdgeCellFor(Filth_Mark lure, Map map)
        {
            var cells = new List<IntVec3>();
            var distSq = new List<long>();
            var ties = new List<int>();
            var groups = new List<int>();
            foreach (IntVec3 c in CellRect.WholeMap(map).EdgeCells)
            {
                if (!c.Walkable(map) || c.Fogged(map)) continue;
                if (!map.TileInfo.AllowRoofedEdgeWalkIn && map.roofGrid.Roofed(c)) continue;
                IntVec3 d = c - lure.Position;
                cells.Add(c);
                distSq.Add((long)d.x * d.x + (long)d.z * d.z);
                ties.Add(c.x * 100000 + c.z);
                groups.Add(c.GetRegion(map)?.id ?? -1);
            }
            // nearest first, and the first that can walk to the colony wins. 0.3.8: a region that cannot reach is asked once, so a cut-off
            // stretch of edge (before: 40 cells of it and the lure drew nothing) is passed over and the next reachable cell is found.
            EdgeAsks = 0;
            int best = RM_GraffitiKernel.NearestReachable(distSq, ties, groups, i => { EdgeAsks++; return map.reachability.CanReachColony(cells[i]); }, RM_GraffitiKernel.LureEdgeAsks);
            return best >= 0 ? cells[best] : IntVec3.Invalid;
        }

        /// <summary>For proofs: how many edge cells the last EdgeCellFor asked the map about.</summary>
        public static int EdgeAsks;

        // ── 0.3.0: the blood lure's trade-off ──

        /// <summary>Proof controls (not saved): force (1) or forbid (-1) the band pick, the daily call and the paint-over grudge; 0 rolls.</summary>
        public static int ProbePick, ProbeCall, ProbeGrudge;
        public static int Scrubs, Grudges, Calls, Picks, Faded;
        public static string LastScrub = "-", LastGrudge = "-", LastCall = "-", LastPick = "-";

        /// <summary>A rain that eats blood faster than water does: black or acid rain, toxic weather.</summary>
        public static bool HarshRain(Map map)
        {
            string n = map?.weatherManager?.curWeather?.defName;
            return n != null && (n.Contains("Black") || n.Contains("Acid") || n.Contains("Toxic"));
        }

        private static TraitDef nerves;
        /// <summary>A hand the blood troubles most (kind, a wimp, nervous or volatile), or one it doesn't touch (psychopath, bloodlust).</summary>
        public static void HandOf(Pawn p, out bool unmoved, out bool sensitive)
        {
            TraitSet t = p?.story?.traits;
            unmoved = t != null && (t.HasTrait(TraitDefOf.Psychopath) || t.HasTrait(TraitDefOf.Bloodlust));
            if (nerves == null) nerves = DefDatabase<TraitDef>.GetNamedSilentFail("Nerves");
            sensitive = t != null && (t.HasTrait(TraitDefOf.Kind) || t.HasTrait(TraitDefOf.Wimp) || (nerves != null && t.DegreeOfTrait(nerves) < 0));
        }

        /// <summary>A colonist scrubbed this lure off (the player's scrub order or a forced clean): the blood costs them, by their hand.</summary>
        internal static void Scrubbed(Filth_Mark mark, Pawn by)
        {
            if (!IsLure(mark) || !RM_GraffitiSettings.raiderLuresEnabled || by == null || by.Faction != Faction.OfPlayer) return;
            float b = mark.Spawned ? mark.BloodNow() : System.Math.Max(mark.blood, 0f);
            HandOf(by, out bool unmoved, out bool sensitive);
            int stage = RM_GraffitiKernel.ScrubTraumaStage(unmoved, sensitive, b);
            Scrubs++;
            LastScrub = by.LabelShort + " scrubbed " + (mark.makerFaction?.Name ?? "-") + "'s lure (blood " + b.ToString("0.00") + "): stage " + stage;
            GraffitiSocial.Trace(LastScrub);
            if (stage < 0 || by.needs?.mood?.thoughts?.memories == null) return;
            by.needs.mood.thoughts.memories.TryGainMemory(ThoughtMaker.MakeThought(RMGraffitiDefOf.RM_Graffiti_ScrubbedBlood, stage));
        }

        /// <summary>A colonist painted the colony's own mark over this lure: it ends with nobody scrubbing blood, and the band may take its
        /// claim answered as a grudge.</summary>
        internal static void PaintedOver(Filth_Mark lure, Pawn painter, Filth_Mark ours)
        {
            if (!IsLure(lure) || !RM_GraffitiSettings.raiderLuresEnabled || painter == null || painter.Faction != Faction.OfPlayer) return;
            Faction band = lure.makerFaction;
            float roll = ProbeGrudge > 0 ? 0f : (ProbeGrudge < 0 ? 1f : Rand.Value);
            bool grudge = RM_GraffitiKernel.LurePaintOverGrudge(true, true, band != null && !band.IsPlayer && band.HostileTo(Faction.OfPlayer), roll);
            string who = band?.Name ?? "The raiders";
            if (grudge)
            {
                // a goodwill cost where the band keeps goodwill at all (a pirate band does not), and for every band its raids here come harder
                // for a while (RM_GraffitiKernel.LureGrudgePoints)
                if (band.CanChangeGoodwillFor(Faction.OfPlayer, RM_GraffitiKernel.LurePaintOverGoodwill))
                    band.TryAffectGoodwillWith(Faction.OfPlayer, RM_GraffitiKernel.LurePaintOverGoodwill, canSendMessage: false, canSendHostilityLetter: false);
                MapComponent_GraffitiSocial comp = MapComponent_GraffitiSocial.For(lure.Map);
                if (comp != null) comp.answeredUntil[band.loadID] = Find.TickManager.TicksGame + (int)(RM_GraffitiKernel.LureGrudgeDays * GenDate.TicksPerDay);
                Grudges++;
            }
            LastGrudge = painter.LabelShort + " painted over " + who + "'s lure: grudge " + grudge;
            GraffitiSocial.Trace(LastGrudge);
            GraffitiSocial.Tell(painter.LabelShort + " painted over the bloody claim " + who + " left on our wall." + (grudge ? " They will hold a grudge over it, and their raids here will come larger for a while." : ""),
                ours != null && ours.Spawned ? GraffitiSocial.WallTargetOf(ours) : new LookTargets(painter), MessageTypeDefOf.NeutralEvent);
        }

        /// <summary>Is this band's grudge over its answered claim still burning on this map?</summary>
        public static bool GrudgeActive(Map map, Faction f)
        {
            MapComponent_GraffitiSocial comp = MapComponent_GraffitiSocial.For(map);
            return comp != null && f != null && comp.answeredUntil.TryGetValue(f.loadID, out int until) && Find.TickManager.TicksGame < until;
        }

        /// <summary>The blood weathered away: the claim is gone of itself.</summary>
        public static string LastGone = "-";
        internal static void BloodGone(Filth_Mark lure)
        {
            Faded++;
            // 0.3.7 (review 036 R2): the claim is gone only when no other lure of this band stands on this map (crossed out or not, they still draw)
            int others = 0;
            if (lure.Map != null && lure.makerFaction != null)
                foreach (Filth_Mark m in Standing(lure.Map, lure.makerFaction)) if (m != lure) others++;
            LastGone = RM_GraffitiKernel.BloodGoneText(lure.makerFaction?.Name, others);
            GraffitiSocial.Tell(LastGone, new LookTargets(lure.Position, lure.Map), others > 0 ? MessageTypeDefOf.NeutralEvent : MessageTypeDefOf.PositiveEvent);
        }

        /// <summary>Once a day: each band with a lure on this home map may come back of its own accord, more likely the fresher its blood
        /// (RM_GraffitiKernel.LureRaidChancePerDay), never within LureRaidGapDays of its last raid here.</summary>
        internal static void DailyCall(Map map)
        {
            if (!RM_GraffitiSettings.raiderLuresEnabled || map == null || !map.IsPlayerHome) return;
            MapComponent_GraffitiSocial comp = MapComponent_GraffitiSocial.For(map);
            if (comp == null) return;
            int now = Find.TickManager.TicksGame;
            // per band: its freshest lure, and the latest of its raids here that any of its lures saw (painted after one, or brought one)
            var best = new Dictionary<Faction, Filth_Mark>();
            var last = new Dictionary<Faction, int>();
            foreach (Filth_Mark m in comp.marks.ToList())
            {
                Faction f = m.makerFaction;
                if (!m.Spawned || !IsLure(m) || f == null || f.IsPlayer) continue;
                int t = System.Math.Max(m.placedTick, m.calledTick);
                last[f] = last.TryGetValue(f, out int l) ? System.Math.Max(l, t) : t;
                if (!best.TryGetValue(f, out Filth_Mark b0) || m.BloodNow() > b0.BloodNow()) best[f] = m;
            }
            foreach (KeyValuePair<Faction, Filth_Mark> kv in best)
            {
                Faction f = kv.Key;
                Filth_Mark m = kv.Value;
                if (!f.HostileTo(Faction.OfPlayer) || f.defeated || f.deactivated) continue;
                float b = m.BloodNow();
                if (!RM_GraffitiKernel.LureRaidMayCome((now - last[f]) / (float)GenDate.TicksPerDay)) continue;
                float chance = RM_GraffitiKernel.LureRaidChancePerDay(true, Find.Storyteller?.difficulty?.allowBigThreats ?? true, b);
                bool comes = ProbeCall > 0 || (ProbeCall == 0 && Rand.Chance(chance));
                if (!comes) continue;
                IncidentParms parms = StorytellerUtility.DefaultParmsNow(IncidentCategoryDefOf.ThreatBig, map);
                parms.faction = f;
                float least = f.def.MinPointsToGeneratePawnGroup(PawnGroupKindDefOf.Combat);
                if (parms.points < least) parms.points = least;
                parms.forced = true;
                int fire = now + (ProbeCall > 0 ? 60 : Rand.RangeInclusive(GenDate.TicksPerHour * 6, GenDate.TicksPerDay));
                if (!Find.Storyteller.incidentQueue.Add(IncidentDefOf.RaidEnemy, fire, parms, GenDate.TicksPerDay)) continue;
                m.calledTick = now;
                calledBy[f.loadID] = (m.thingIDNumber, now);     // 0.3.5 (question 7): the raid it brought comes to it
                Calls++;
                LastCall = f.Name + " called back by its lure @" + m.Position + " (blood " + b.ToString("0.00") + ", chance " + chance.ToString("0.000") + "), raid at tick " + fire;
                GraffitiSocial.Trace(LastCall);
            }
        }

        /// <summary>When the storyteller leaves a raid's band to chance: a band with blood on our wall is the likelier pick
        /// (RM_GraffitiKernel.LureBandPickChance), if it can send a raid here at all.</summary>
        internal static void PickBand(IncidentWorker_RaidEnemy worker, IncidentParms parms)
        {
            if (parms == null || parms.faction != null || !(parms.target is Map map) || !map.IsPlayerHome || !RM_GraffitiSettings.raiderLuresEnabled) return;
            MapComponent_GraffitiSocial comp = MapComponent_GraffitiSocial.For(map);
            if (comp == null) return;
            Filth_Mark best = null;
            float bestBlood = 0f;
            foreach (Filth_Mark m in comp.marks)
            {
                Faction f = m.makerFaction;
                if (!m.Spawned || !IsLure(m) || f == null || f.IsPlayer || !f.HostileTo(Faction.OfPlayer)) continue;
                float b = m.BloodNow();
                if (b <= bestBlood || !worker.FactionCanBeGroupSource(f, parms)) continue;
                best = m;
                bestBlood = b;
            }
            if (best == null) return;
            float chance = RM_GraffitiKernel.LureBandPickChance(true, bestBlood);
            if (!(ProbePick > 0 || (ProbePick == 0 && Rand.Chance(chance)))) return;
            parms.faction = best.makerFaction;
            Picks++;
            LastPick = "raid band picked by its lure: " + best.makerFaction.Name + " (blood " + bestBlood.ToString("0.00") + ", chance " + chance.ToString("0.00") + ")";
            GraffitiSocial.Trace(LastPick);
        }

        /// <summary>0.3.2 (observation): our people whose bodies lie on this map, dead within the raid's span (RM_GraffitiKernel.FallenToThisRaid),
        /// latest first: the letter guesses whose blood it is.</summary>
        public static List<string> FallenHere(Map map, Faction band)
        {
            var found = new List<(int age, string name)>();
            if (map == null) return new List<string>();
            int now = Find.TickManager.TicksGame;
            foreach (Thing t in map.listerThings.ThingsInGroup(ThingRequestGroup.Corpse))
            {
                if (!(t is Corpse c) || c.InnerPawn == null) continue;
                Pawn p = c.InnerPawn;
                if (RM_GraffitiKernel.FallenToThisRaid(p.Faction == Faction.OfPlayer, p.RaceProps?.Humanlike == true, now - c.timeOfDeath, band != null && LastHurtBy(p, c.timeOfDeath) == band.loadID))
                    found.Add((now - c.timeOfDeath, p.LabelShort));
            }
            found.Sort((a, b) => a.age.CompareTo(b.age));
            return found.Select(f => f.name).ToList();
        }

        // 0.3.3 (F4): the faction (loadID; -1 none, e.g. a wild animal) whose hand last hurt each of our people, recorded as damage lands
        // and at death. 0.3.4 (N4): with the tick of the hurt (it counts only within RM_GraffitiKernel.HurtCountsForDeath's window of the
        // death), cleared for each new game or load, and saved with the game (GameComponent_GraffitiMemory).
        private static readonly Dictionary<int, (int faction, int tick)> lastHurtBy = new Dictionary<int, (int faction, int tick)>();
        public static int LastHurtBy(Pawn p, int deathTick)
        {
            return p != null && lastHurtBy.TryGetValue(p.thingIDNumber, out var h) && RM_GraffitiKernel.HurtCountsForDeath(h.tick, deathTick) ? h.faction : -2;
        }
        internal static void NoteHurt(Pawn p, DamageInfo dinfo)
        {
            if (p == null || p.Faction != Faction.OfPlayer || p.RaceProps?.Humanlike != true) return;
            if (dinfo.Def != null && !dinfo.Def.harmsHealth) return;
            lastHurtBy[p.thingIDNumber] = (dinfo.Instigator?.Faction?.loadID ?? -1, Find.TickManager.TicksGame);
        }
        /// <summary>0.3.4 (N4): a new game or a load starts with no remembered hurts, letters or draw decisions of another game.</summary>
        internal static void ResetForGame()
        {
            lastHurtBy.Clear();
            letterTick.Clear();
            decided.Clear();
            owed.Clear();
            calledBy.Clear();
        }
        internal static void ExposeHurts()
        {
            List<int> ids = null, factions = null, ticks = null;
            if (Scribe.mode == LoadSaveMode.Saving)
            {
                ids = new List<int>(); factions = new List<int>(); ticks = new List<int>();
                int now = Find.TickManager.TicksGame;
                foreach (var kv in lastHurtBy)
                {
                    if (now - kv.Value.tick > RM_GraffitiKernel.LureHurtWindowTicks + RM_GraffitiKernel.LureFallenTicks) continue;     // too old to name anyone
                    ids.Add(kv.Key); factions.Add(kv.Value.faction); ticks.Add(kv.Value.tick);
                }
            }
            Scribe_Collections.Look(ref ids, "rmLureHurtIds", LookMode.Value);
            Scribe_Collections.Look(ref factions, "rmLureHurtFactions", LookMode.Value);
            Scribe_Collections.Look(ref ticks, "rmLureHurtTicks", LookMode.Value);
            if (Scribe.mode == LoadSaveMode.LoadingVars)
            {
                lastHurtBy.Clear();
                if (ids != null && factions != null && ticks != null)
                    for (int i = 0; i < ids.Count && i < factions.Count && i < ticks.Count; i++) lastHurtBy[ids[i]] = (factions[i], ticks[i]);
            }
        }

        /// <summary>The letter a fresh lure brings. Mild, plain words: what a colonist sees on the wall, never a number.</summary>
        public static string LetterText(Pawn raider, Filth_Mark made, bool leaving = true)
        {
            string band = raider.Faction?.Name ?? "an unknown band";
            return RM_GraffitiKernel.LureLetterOpening(raider.LabelShort, band, leaving) + " " + RM_GraffitiKernel.LureWhoseBlood(FallenHere(raider.Map, raider.Faction)) + " "
                + RM_GraffitiKernel.LureClaimWords(1f) + " While the blood can be seen they are more likely to come back, and they will make for that wall."
                + "\n\n" + RM_GraffitiKernel.LureBloodSentence(RM_GraffitiKernel.LureLookWords[RM_GraffitiKernel.LureLook(made.Spawned ? made.BloodNow() : 1f, made.WashedLately)]) + " Blood weathers in time, faster where rain reaches it.\n\nThe cleaners leave it alone. Whoever is sent to scrub it off will be troubled by it, the kind, the timid and the nervous most. Only the unfeeling, or those with a taste for blood, think nothing of it. Painting a new mark over it ends the claim without scrubbing blood, though the band may hold a grudge and return in greater force. Crossing it out fools nobody.";
        }

        /// <summary>Called before a raid picks where to arrive: a lure of its faction sets the place. True if it did.</summary>
        public static bool TryDraw(IncidentParms parms, bool edgeWalk)
        {
            if (parms == null || parms.spawnCenter.IsValid || !(parms.target is Map map) || parms.faction == null || !map.IsPlayerHome) return false;
            if (!parms.attackTargets.NullOrEmpty()) return false;       // a raid sent at a named target goes for that
            if (!RM_GraffitiSettings.raiderLuresEnabled || !parms.faction.HostileTo(Faction.OfPlayer)) return false;
            Filth_Mark called = CalledLure(map, parms.faction);
            Filth_Mark lure = called ?? Drawing(map, parms.faction);
            if (ProbeQuiet)
            {
                // 0.3.7 (review 036 R5): a staging read of where the raid would land: nothing is consumed, decided, dated or said
                IntVec3 at = lure != null ? EdgeCellFor(lure, map) : IntVec3.Invalid;
                if (!at.IsValid) { LastDraw = parms.faction.Name + ": no lure would draw this raid (quiet read)"; return false; }
                parms.spawnCenter = at;
                Draws++;
                LastDraw = parms.faction.Name + " would be drawn to lure @" + lure.Position + " -> " + at + " (quiet read)";
                return true;
            }
            if (called != null) { calledBy.Remove(parms.faction.loadID); CalledArrivals++; }
            if (Standing(map, parms.faction).Count > 0) decided[parms.faction.loadID] = (Find.TickManager.TicksGame, lure?.thingIDNumber ?? -1);
            if (lure == null) { LastDraw = parms.faction.Name + ": no lure drew this raid"; return false; }
            IntVec3 edge = EdgeCellFor(lure, map);
            if (!edge.IsValid)
            {
                // 0.3.8: never silently: the trace says why this lure drew nothing
                LastDraw = parms.faction.Name + ": lure @" + lure.Position + " drew nothing, no map edge cell can walk to the colony";
                GraffitiSocial.Trace(LastDraw);
                return false;
            }
            parms.spawnCenter = edge;
            LastDrawnLure = lure;
            lure.calledTick = Find.TickManager.TicksGame;     // 0.3.0: the band is here; its lure's own call waits LureRaidGapDays
            Draws++;
            LastDraw = parms.faction.Name + " drawn to lure @" + lure.Position + (lure.defaced ? " (crossed out)" : "") + " (blood " + lure.BloodNow().ToString("0.00") + ") -> arrives at " + edge;
            GraffitiSocial.Trace(LastDraw);
            if (RM_GraffitiSettings.socialMessagesEnabled)
            {
                GraffitiSocial.Tell("Raiders of " + parms.faction.Name + " are making for the wall they marked.", GraffitiSocial.WallTargetOf(lure), MessageTypeDefOf.ThreatSmall);
            }
            return true;
        }
    }

    [StaticConstructorOnStartup]
    public static class RaiderLureMod
    {
        static RaiderLureMod()
        {
            var harmony = new Harmony("mandrake.rm.graffiti.raiderlure");
            int n = 0;
            foreach (System.Type t in new[] { typeof(PawnsArrivalModeWorker_EdgeWalkIn), typeof(PawnsArrivalModeWorker_EdgeDrop) })
            {
                var m = AccessTools.DeclaredMethod(t, nameof(PawnsArrivalModeWorker.TryResolveRaidSpawnCenter), new[] { typeof(IncidentParms) });
                if (m == null) { Log.Warning("[Graffiti] raider lures: " + t.Name + ".TryResolveRaidSpawnCenter not found; lures will not draw that arrival"); continue; }
                harmony.Patch(m, prefix: new HarmonyMethod(typeof(RaiderLureMod), nameof(Prefix)));
                n++;
            }
            // Fix pass B-F4: the arrival modes that ignore a spawn centre (walk-in groups and distributed, drop groups, random and centre
            // drops) are most mid-game raids. When a lure draws such a raid it comes in by the plain edge walk-in or edge drop instead,
            // at the lure's edge cell; with no lure drawing it, the mode is left as rolled.
            foreach (string name in new[] { "PawnsArrivalModeWorker_EdgeWalkInGroups", "PawnsArrivalModeWorker_EdgeWalkInDistributed", "PawnsArrivalModeWorker_EdgeWalkInDistributedGroups",
                                            "PawnsArrivalModeWorker_EdgeDropGroups", "PawnsArrivalModeWorker_RandomDrop", "PawnsArrivalModeWorker_CenterDrop",
                                            "PawnsArrivalModeWorker_EmergeFromWater" })
            {
                System.Type t = AccessTools.TypeByName("RimWorld." + name);
                var m = t == null ? null : AccessTools.DeclaredMethod(t, nameof(PawnsArrivalModeWorker.TryResolveRaidSpawnCenter), new[] { typeof(IncidentParms) });
                if (m == null) { Log.Warning("[Graffiti] raider lures: " + name + ".TryResolveRaidSpawnCenter not found; lures will not draw that arrival"); continue; }
                harmony.Patch(m, prefix: new HarmonyMethod(typeof(RaiderLureMod), nameof(SwapPrefix)));
                n++;
            }
            // 0.2.3 (P2-1): the dark walk-in (Anomaly) overwrites the centre, so a lure sets it and skips the worker
            {
                System.Type t = AccessTools.TypeByName("RimWorld.PawnsArrivalModeWorker_EdgeWalkInDarkness");
                var m = t == null ? null : AccessTools.DeclaredMethod(t, nameof(PawnsArrivalModeWorker.TryResolveRaidSpawnCenter), new[] { typeof(IncidentParms) });
                if (m == null) Log.Warning("[Graffiti] raider lures: PawnsArrivalModeWorker_EdgeWalkInDarkness.TryResolveRaidSpawnCenter not found; lures will not draw that arrival");
                else { harmony.Patch(m, prefix: new HarmonyMethod(typeof(RaiderLureMod), nameof(SkipPrefix))); n++; }
            }
            // 0.2.3 (F2): a lured raid is priced by the mode the storyteller rolled, not the edge mode the lure swapped in
            var adj = AccessTools.Method(typeof(IncidentWorker_Raid), nameof(IncidentWorker_Raid.AdjustedRaidPoints));
            var info = AccessTools.Method(typeof(IncidentWorker_Raid), "TryGenerateRaidInfo");
            if (adj == null || info == null) Log.Warning("[Graffiti] raider lures: raid pricing not found; a lured raid is priced by its lured arrival");
            else
            {
                harmony.Patch(adj, prefix: new HarmonyMethod(typeof(RaiderLureMod), nameof(PricePrefix)), postfix: new HarmonyMethod(typeof(RaiderLureMod), nameof(GrudgePostfix)));
                harmony.Patch(info, prefix: new HarmonyMethod(typeof(RaiderLureMod), nameof(InfoBegin)), finalizer: new HarmonyMethod(typeof(RaiderLureMod), nameof(InfoEnd)));
            }
            // 0.3.0: a band with blood on our wall is the likelier pick when the storyteller leaves a raid's band to chance
            var pick = AccessTools.DeclaredMethod(typeof(IncidentWorker_RaidEnemy), "TryResolveRaidFaction", new[] { typeof(IncidentParms) });
            if (pick == null) Log.Warning("[Graffiti] raider lures: IncidentWorker_RaidEnemy.TryResolveRaidFaction not found; a lure will not make its band the likelier pick");
            else harmony.Patch(pick, prefix: new HarmonyMethod(typeof(RaiderLureMod), nameof(PickPrefix)));
            // 0.3.3 (F4): whose hand last hurt each of our people, for the letter's "It may be X's"
            var hurt = AccessTools.DeclaredMethod(typeof(Pawn), nameof(Pawn.PostApplyDamage), new[] { typeof(DamageInfo), typeof(float) });
            var kill = AccessTools.DeclaredMethod(typeof(Pawn), nameof(Pawn.Kill), new[] { typeof(DamageInfo?), typeof(Hediff) });
            if (hurt == null || kill == null) Log.Warning("[Graffiti] raider lures: Pawn.PostApplyDamage/Kill not found; the lure letter will not guess whose blood");
            else
            {
                harmony.Patch(hurt, postfix: new HarmonyMethod(typeof(RaiderLureMod), nameof(HurtPostfix)));
                harmony.Patch(kill, prefix: new HarmonyMethod(typeof(RaiderLureMod), nameof(KillPrefix)));
            }
            Log.Message("[Graffiti] raider lures: " + n + " arrival methods patched");
        }

        public static void HurtPostfix(Pawn __instance, DamageInfo dinfo) { try { RaiderLure.NoteHurt(__instance, dinfo); } catch (System.Exception) { } }
        public static void KillPrefix(Pawn __instance, DamageInfo? dinfo) { try { if (dinfo.HasValue) RaiderLure.NoteHurt(__instance, dinfo.Value); } catch (System.Exception) { } }

        /// <summary>For arrival modes with no single spawn centre: a lure of this raid's faction turns it into an edge walk-in (walk-in modes) or an
        /// edge drop (drop modes) at the lure's edge cell. Skips the original when it does.</summary>
        [System.ThreadStatic] private static PawnsArrivalModeDef luredFrom, luredTo;
        [System.ThreadStatic] private static int raidInfoDepth;

        public static void InfoBegin() { raidInfoDepth++; luredFrom = luredTo = null; }
        public static System.Exception InfoEnd(System.Exception __exception) { if (raidInfoDepth > 0) raidInfoDepth--; luredFrom = luredTo = null; return __exception; }

        public static void PricePrefix(ref PawnsArrivalModeDef raidArrivalMode)
        {
            if (RM_GraffitiKernel.PriceByRolledMode(raidInfoDepth > 0, luredFrom != null, raidArrivalMode != null && raidArrivalMode == luredTo))
            {
                raidArrivalMode = luredFrom;
                luredFrom = luredTo = null;
            }
        }

        /// <summary>0.2.3 (P2-1): the dark walk-in picks its own centre among dark edge cells; a lure of this raid's faction sets it to the lure's
        /// edge cell and skips the worker (its Arrive walks the raid in near that centre).</summary>
        public static bool SkipPrefix(IncidentParms parms, ref bool __result)
        {
            try
            {
                if (!(parms?.target is Map map) || !RaiderLure.TryDraw(parms, true)) return true;
                parms.spawnRotation = Rot4.FromAngleFlat((map.Center - parms.spawnCenter).AngleFlat);
                __result = true;
                return false;
            }
            catch (System.Exception e) { Log.ErrorOnce("[Graffiti] raider lure draw failed: " + e, 0x4c555247); return true; }
        }

        public static bool SwapPrefix(PawnsArrivalModeWorker __instance, IncidentParms parms, ref bool __result)
        {
            try
            {
                bool walk = RM_GraffitiKernel.LureActionOf(__instance.GetType().Name) == RM_GraffitiKernel.LureSwapWalk;
                PawnsArrivalModeDef to = walk ? PawnsArrivalModeDefOf.EdgeWalkIn : PawnsArrivalModeDefOf.EdgeDrop;
                if (to == null || !(parms?.target is Map map)) return true;
                string from = parms.raidArrivalMode?.defName ?? __instance.GetType().Name;
                if (!RaiderLure.TryDraw(parms, walk)) return true;
                if (raidInfoDepth > 0) { luredFrom = parms.raidArrivalMode; luredTo = to; }
                parms.raidArrivalMode = to;
                parms.spawnRotation = walk ? Rot4.FromAngleFlat((map.Center - parms.spawnCenter).AngleFlat) : Rot4.Random;
                RaiderLure.LastDraw += " (" + from + " -> " + to.defName + ")";
                GraffitiSocial.Trace("lure turned arrival " + from + " into " + to.defName);
                __result = true;
                return false;
            }
            catch (System.Exception e) { Log.ErrorOnce("[Graffiti] raider lure draw failed: " + e, 0x4c555246); return true; }
        }

        public static void GrudgePostfix(Faction faction, IIncidentTarget target, ref float __result)
        {
            if (faction == null || !(target is Map map) || !map.IsPlayerHome) return;
            __result = RM_GraffitiKernel.LureGrudgePoints(__result, RM_GraffitiSettings.raiderLuresEnabled, RaiderLure.GrudgeActive(map, faction));
        }

        public static void PickPrefix(IncidentWorker_RaidEnemy __instance, IncidentParms parms)
        {
            try { RaiderLure.PickBand(__instance, parms); }
            catch (System.Exception e) { Log.ErrorOnce("[Graffiti] raider lure band pick failed: " + e, 0x4c555248); }
        }

        public static void Prefix(PawnsArrivalModeWorker __instance, IncidentParms parms)
        {
            try { RaiderLure.TryDraw(parms, __instance is PawnsArrivalModeWorker_EdgeWalkIn); }
            catch (System.Exception e) { Log.ErrorOnce("[Graffiti] raider lure draw failed: " + e, 0x4c555245); }
        }
    }

    // ──────────────────────────────────────────── luminous marks ────────────────────────────────────────────
    // "Luminous, shimmering, and much more beautiful... and permanent" (the owner, 2026-11-07). The player's order only
    // (Designator_PaintLuminousMark): the painter fetches LuminousPigmentPerMark of pigment (the Luminous Pigment mod's
    // deepfire when that mod is there, this mod's luminous paint always), needs Artistic LuminousMinArtistic, and the mark
    // made is luminous: beauty by RM_GraffitiKernel.LuminousBeauty, never weathers (Filth_Mark.permanent), glows a little by
    // night and carries glints that shimmer (LuminousDraw, drawn each frame over the printed mark). It still dies with its
    // wall, and can be scrubbed, crossed out or painted over. A raider's mark is never luminous: only this order makes one,
    // only a colonist takes the order, and Filth_Mark clears the flag on any mark whose maker is not the colony's.

    public static class Luminous
    {
        private static List<ThingDef> pigments;

        /// <summary>What counts as luminous pigment in this game: this mod's paint, and deepfire when Luminous Pigment is loaded.</summary>
        public static List<ThingDef> Pigments
        {
            get
            {
                if (pigments != null) return pigments;
                pigments = new List<ThingDef>();
                foreach (string name in new[] { "RM_Deepfire", "RM_Graffiti_LuminousPaint" })
                {
                    ThingDef d = DefDatabase<ThingDef>.GetNamedSilentFail(name);
                    if (d != null) pigments.Add(d);
                }
                return pigments;
            }
        }

        public static bool IsPigment(Thing t) { return t != null && Pigments.Contains(t.def); }

        public static int ArtisticOf(Pawn p) { return p?.skills?.GetSkill(SkillDefOf.Artistic)?.Level ?? 0; }

        public static bool HandIsTrained(Pawn p)
        {
            return p != null && !p.WorkTagIsDisabled(WorkTags.Artistic) && ArtisticOf(p) >= RM_GraffitiKernel.LuminousMinArtistic;
        }

        /// <summary>The nearest stack of pigment this pawn can reserve and reach with enough for one mark, or null.</summary>
        public static Thing FindPigment(Pawn pawn, bool forced = false)
        {
            Thing best = null;
            float bestDist = float.MaxValue;
            foreach (ThingDef def in Pigments)
            {
                foreach (Thing t in pawn.Map.listerThings.ThingsOfDef(def))
                {
                    if (!t.Spawned || t.IsForbidden(pawn) || t.stackCount < RM_GraffitiKernel.LuminousPigmentPerMark) continue;
                    float d = (t.Position - pawn.Position).LengthHorizontalSquared;
                    if (d >= bestDist) continue;
                    if (!pawn.CanReserveAndReach(t, PathEndMode.ClosestTouch, forced ? Danger.Deadly : pawn.NormalMaxDanger(), 10, RM_GraffitiKernel.LuminousPigmentPerMark)) continue;
                    best = t;
                    bestDist = d;
                }
            }
            return best;
        }

        /// <summary>Pigment in this pawn's hands now.</summary>
        public static int Carried(Pawn pawn)
        {
            Thing c = pawn?.carryTracker?.CarriedThing;
            return IsPigment(c) ? c.stackCount : 0;
        }

        /// <summary>Use up one mark's worth from the pawn's hands. True if it had enough.</summary>
        public static bool Spend(Pawn pawn)
        {
            Thing c = pawn?.carryTracker?.CarriedThing;
            if (!IsPigment(c) || c.stackCount < RM_GraffitiKernel.LuminousPigmentPerMark) return false;
            if (c.stackCount == RM_GraffitiKernel.LuminousPigmentPerMark) c.Destroy();
            else c.SplitOff(RM_GraffitiKernel.LuminousPigmentPerMark).Destroy();
            return true;
        }
    }

    /// <summary>The second order: the same marks, in luminous pigment. Hidden with the switch off.</summary>
    public class Designator_PaintLuminousMark : Designator_PaintGraffitiMark
    {
        public Designator_PaintLuminousMark()
        {
            defaultLabel = "Paint luminous graffiti";
            defaultDesc = "Mark a floor cell south of a wall for a mark in luminous pigment: it glows and shimmers, is much more beautiful than plain paint, and never weathers. Needs a colonist with Artistic " + RM_GraffitiKernel.LuminousMinArtistic + " or more and " + RM_GraffitiKernel.LuminousPigmentPerMark
                + " luminous pigment in reach (luminous paint, or deepfire with the Luminous Pigment mod).";
            defaultIconColor = new Color(0.55f, 1f, 0.85f);
            hotKey = null;
            luminousOrder = true;
        }

        public override bool Visible => RM_GraffitiSettings.luminousEnabled && base.Visible;

        public override AcceptanceReport CanDesignateCell(IntVec3 loc)
        {
            if (!RM_GraffitiSettings.luminousEnabled) return "Luminous marks are switched off in Mod Settings.";
            return base.CanDesignateCell(loc);
        }
    }

    /// <summary>The glow and the glints of luminous marks, drawn every frame over the printed marks of the map in view.</summary>
    [StaticConstructorOnStartup]
    public static class LuminousDraw
    {
        private const int AlphaSteps = 8;
        private static Material[] glintMats;
        private static readonly Dictionary<long, Material> glowMats = new Dictionary<long, Material>();
        public static int LastDrawn, FramesDrawn;

        private static Material GlintMat(float a)
        {
            if (glintMats == null)
            {
                glintMats = new Material[AlphaSteps + 1];
                for (int i = 0; i <= AlphaSteps; i++)
                {
                    glintMats[i] = MaterialPool.MatFrom(new MaterialRequest(WallPlane.GlintTexture(), ShaderDatabase.MoteGlow, new Color(0.82f, 1f, 0.93f, i / (float)AlphaSteps)));
                }
            }
            return glintMats[Mathf.Clamp(Mathf.RoundToInt(a * AlphaSteps), 0, AlphaSteps)];
        }

        private static Material GlowMat(Texture2D tex, Color paint, float a)
        {
            int step = Mathf.Clamp(Mathf.RoundToInt(a * AlphaSteps), 0, AlphaSteps);
            // the paint's own colour, lit: lifted toward the pigment's pale green so a dark paint still glows
            Color c = Color.Lerp(paint, new Color(0.62f, 1f, 0.86f), 0.4f);
            Color32 c32 = c;
            long key = ((long)tex.GetInstanceID() << 32) ^ ((long)c32.r << 24) ^ ((long)c32.g << 16) ^ ((long)c32.b << 8) ^ (uint)step;
            if (glowMats.TryGetValue(key, out Material m) && m != null) return m;
            m = MaterialPool.MatFrom(new MaterialRequest(tex, ShaderDatabase.MoteGlow, new Color(c.r, c.g, c.b, step / (float)AlphaSteps)));
            glowMats[key] = m;
            return m;
        }

        public static void Draw(Map map, List<Filth_Mark> marks)
        {
            if (!RM_GraffitiSettings.luminousEnabled || map != Find.CurrentMap || WorldRendererUtility.WorldRendered) return;
            CellRect view = Find.CameraDriver.CurrentViewRect.ExpandedBy(3);
            double secs = Time.realtimeSinceStartup;
            // The glow shows as the light goes: nothing at noon, strongest in the dark.
            float dark = Mathf.Clamp01(1f - map.skyManager.CurSkyGlow);
            float yGlow = AltitudeLayer.MoteOverheadLow.AltitudeFor();
            float yGlint = AltitudeLayer.MetaOverlays.AltitudeFor();
            int drawn = 0;
            for (int i = 0; i < marks.Count; i++)
            {
                Filth_Mark m = marks[i];
                if (!m.luminous || !m.Spawned || !view.Contains(m.Position) || m.Position.Fogged(map)) continue;
                drawn++;
                if (m.glowMesh == null && m.glowVerts != null && m.glowVerts.Count >= 3) m.BuildGlowMesh();
                float breath = 0.75f + 0.25f * RM_GraffitiKernel.Shimmer(secs * 0.5, m.thingIDNumber);
                // locals: a reprint (which may run off this thread) swaps these out whole
                Mesh glow = m.glowMesh;
                Texture2D glowTex = m.glowTex;
                List<Vector3> glints = m.glints;
                if (glow != null && glowTex != null)
                {
                    float a = (0.25f + 0.45f * dark) * breath;
                    Graphics.DrawMesh(glow, new Vector3(0f, yGlow, 0f), Quaternion.identity, GlowMat(glowTex, m.glowColor, a), 0);
                }
                if (glints == null) continue;
                for (int k = 0; k < glints.Count; k++)
                {
                    float s = RM_GraffitiKernel.Shimmer(secs, m.thingIDNumber * 31 + k * 977);
                    if (s < 0.3f) continue;
                    float size = 0.16f + 0.2f * s;
                    Vector3 p = glints[k];
                    p.y = yGlint;
                    Matrix4x4 mx = Matrix4x4.TRS(p, Quaternion.identity, new Vector3(size, 1f, size));
                    Graphics.DrawMesh(MeshPool.plane10, mx, GlintMat(s), 0);
                }
            }
            LastDrawn = drawn;
            if (drawn > 0) FramesDrawn++;
        }
    }
}
