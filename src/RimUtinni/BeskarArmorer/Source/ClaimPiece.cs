// The Mandalorian answer to stolen beskar, part 1: what each piece remembers, and where a piece is now.
using System.Collections.Generic;
using RimWorld;
using RimWorld.Planet;
using Verse;

namespace RimMandrake.Utinni.BeskarArmorer
{
    public class CompProperties_BeskarPiece : CompProperties
    {
        public CompProperties_BeskarPiece() { compClass = typeof(CompBeskarPiece); }
    }

    /// <summary>Put on every def that can hold beskar (ClaimStartup). The marks are on the piece itself, so they live as long as it does.</summary>
    public class CompBeskarPiece : ThingComp
    {
        public bool forged;      // the Armorer made it for the clan: nobody comes for it
        public bool taken;       // the clan had it in hand, or in its store
        public bool fell;        // it fell with its owner, and nobody touched it since
        public int seenTick = -1;      // somebody who talks noticed it then; his word may still be on its way
        public bool known;       // the Mandalorians know that the clan has it

        /// <summary>It is not in the hands of the clan any more.</summary>
        public void LeftTheClan()
        {
            taken = known = false;
            seenTick = -1;
        }

        /// <summary>The pieces that lie on a map. Static, so RM_BeskarClaim empties it when a game is made or loaded.</summary>
        public static readonly HashSet<CompBeskarPiece> Lying = new HashSet<CompBeskarPiece>();

        public override void PostSpawnSetup(bool respawningAfterLoad)
        {
            base.PostSpawnSetup(respawningAfterLoad);
            if (BeskarUtil.Carries(parent)) Lying.Add(this);
        }

        public override void PostDeSpawn(Map map, DestroyMode mode = DestroyMode.Vanish)
        {
            base.PostDeSpawn(map, mode);
            Lying.Remove(this);
        }

        public override void Notify_RecipeProduced(Pawn pawn)
        {
            base.Notify_RecipeProduced(pawn);
            if (pawn != null && pawn.health.hediffSet.HasHediff(ArmorerDefOf.RUT_ArmorerOfTheTribe)) forged = true;
        }

        public override bool AllowStackWith(Thing other) { return (other.TryGetComp<CompBeskarPiece>()?.forged ?? false) == forged; }

        public override void PreAbsorbStack(Thing otherStack, int count)
        {
            base.PreAbsorbStack(otherStack, count);
            CompBeskarPiece o = otherStack.TryGetComp<CompBeskarPiece>();
            if (o == null) return;
            taken |= o.taken;
            fell &= o.fell;
            known |= o.known;
            if (seenTick < 0 || (o.seenTick >= 0 && o.seenTick < seenTick)) seenTick = o.seenTick;
        }

        public override void PostSplitOff(Thing piece)
        {
            base.PostSplitOff(piece);
            CompBeskarPiece o = piece.TryGetComp<CompBeskarPiece>();
            if (o == null || o == this) return;
            o.forged = forged;
            o.taken = taken;
            o.fell = fell;
            o.known = known;
            o.seenTick = seenTick;
        }

        public override string CompInspectStringExtra()
        {
            if (!BeskarUtil.Carries(parent)) return null;
            if (forged) return "The Armorer made this for the clan.";
            return known && RM_BeskarClaim.On ? "The Mandalorians want this back." : null;
        }

        public override void PostExposeData()
        {
            base.PostExposeData();
            Scribe_Values.Look(ref forged, "beskarForged");
            Scribe_Values.Look(ref taken, "beskarTaken");
            Scribe_Values.Look(ref fell, "beskarFell");
            Scribe_Values.Look(ref known, "beskarKnown");
            Scribe_Values.Look(ref seenTick, "beskarSeenTick", -1);
        }
    }

    public enum PieceAt { Gone, OnMap, WithCaravan, OnTheWay, WithGroup, WithOthers }

    public static class ClaimPieces
    {
        public static CompBeskarPiece Mark(Thing t) { return (t as ThingWithComps)?.GetComp<CompBeskarPiece>(); }

        /// <summary>A guest of a quest wears what is his own, and so does the Mandalorian whom the clan breaks out.</summary>
        public static bool Exempt(Pawn p)
        {
            if (p.IsQuestLodger()) return true;
            List<Quest> quests = Find.QuestManager.QuestsListForReading;
            for (int i = 0; i < quests.Count; i++)
            {
                if (quests[i].Historical || quests[i].root != ArmorerDefOf.RUT_Quest_ImperialPrisonBreak) continue;
                foreach (QuestPart part in quests[i].PartsListForReading)
                    if (part is RM_QuestPart_Breakout b && b.detainee == p) return true;
            }
            return false;
        }

        public static bool OfTheClan(Pawn p) { return p.Faction == Faction.OfPlayer && !Exempt(p); }

        /// <summary>Armour on a dead man is not in the hands of the clan, also when a Jawa carries the body: only the hands themselves count.</summary>
        public static void InHandsOf(Pawn p, List<Thing> outPieces)
        {
            if (p.apparel != null) foreach (Apparel a in p.apparel.WornApparel) if (BeskarUtil.Carries(a)) outPieces.Add(a);
            if (p.equipment != null) foreach (ThingWithComps e in p.equipment.AllEquipmentListForReading) if (BeskarUtil.Carries(e)) outPieces.Add(e);
            if (p.inventory != null) foreach (Thing t in p.inventory.innerContainer) if (BeskarUtil.Carries(t)) outPieces.Add(t);
            Thing carried = p.carryTracker?.CarriedThing;
            if (carried != null && BeskarUtil.Carries(carried)) outPieces.Add(carried);
        }

        /// <summary>Worn, in the hand, or on the ground: whoever stands near sees it.</summary>
        public static bool Open(Thing t)
        {
            return t.Spawned || t.ParentHolder is Pawn_ApparelTracker || t.ParentHolder is Pawn_EquipmentTracker || t.ParentHolder is Pawn_CarryTracker;
        }

        /// <summary>"Mos Eisley has it." Of a piece that the clan holds no longer.</summary>
        public static string WhoHas(Thing t)
        {
            if (t == null || t.Destroyed) return "It is gone.";
            if (t.Spawned) return "It lies at " + t.Map.Parent.Label + ".";
            for (IThingHolder h = t.ParentHolder; h != null; h = h.ParentHolder)
            {
                if (h is Pawn p) return (p.Faction != null && !string.IsNullOrEmpty(p.Faction.Name) ? p.LabelShortCap + " of " + p.Faction.Name : p.LabelShortCap) + " has it.";
                if (h is PassingShip ship) return ship.FullTitle.CapitalizeFirst() + " has it.";
                if (h is Settlement_TraderTracker town) return town.settlement.LabelCap + " has it.";
                if (h is WorldObject o) return o.LabelCap + " has it.";
            }
            return "It is gone.";
        }

        public static bool InClanStore(Thing t)
        {
            if (!t.Spawned) return false;
            ISlotGroupParent store = t.GetSlotGroup()?.parent;
            return store != null && (!(store is Thing building) || building.Faction == Faction.OfPlayer);
        }

        /// <summary>Where a piece is. root is the thing on the map that a pawn walks to: the piece itself, its wearer, its chest.</summary>
        public static PieceAt Find_(Thing t, List<Pawn> group, out Map map, out Caravan caravan, out Thing root)
        {
            map = null;
            caravan = null;
            root = null;
            if (t == null || t.Destroyed) return PieceAt.Gone;
            if (t.Spawned) { map = t.Map; root = t; return PieceAt.OnMap; }
            for (IThingHolder h = t.ParentHolder; h != null; h = h.ParentHolder)
            {
                if (h is Pawn p && !p.Dead)
                {
                    if (group.Contains(p)) { root = p; return PieceAt.WithGroup; }
                    if (!OfTheClan(p)) return PieceAt.WithOthers;
                }
                if (h is PassingShip || h is Settlement_TraderTracker || h is WorldPawns) return PieceAt.WithOthers;
                if (h is Caravan c)
                {
                    caravan = c;
                    return c.IsPlayerControlled ? PieceAt.WithCaravan : PieceAt.WithOthers;
                }
                if (root == null && h is Thing holder && holder.Spawned) root = holder;
                if (h is Map m) { map = m; return PieceAt.OnMap; }
            }
            return PieceAt.OnTheWay;      // in a pod, a shuttle or the ship between two places
        }

        /// <summary>A cave or a pit belongs to the map above it: the group stands there.</summary>
        public static Map Above(Map m) { return m != null && m.IsPocketMap ? m.PocketMapParent?.sourceMap ?? m : m; }

        /// <summary>Takes the piece out of whatever holds it: the ground, a wearer, a hand, a pack, a chest, a body.</summary>
        public static bool Move(Thing t, ThingOwner to)
        {
            if (t == null || t.Destroyed) return false;
            if (t.Spawned) t.DeSpawn();
            else if (t is Apparel a && a.Wearer != null) a.Wearer.apparel.Remove(a);
            else if (t is ThingWithComps e && t.ParentHolder is Pawn_EquipmentTracker eq) eq.Remove(e);
            else t.holdingOwner?.Remove(t);
            return to.TryAdd(t, canMergeWithExistingStacks: false);
        }

        /// <summary>"Mandalorian helmet, Beskar x40"</summary>
        public static string Names(List<Thing> pieces)
        {
            List<string> order = new List<string>();
            Dictionary<string, int> counts = new Dictionary<string, int>();
            foreach (Thing t in pieces)
            {
                string n = t.LabelCapNoCount;
                if (!counts.ContainsKey(n)) { counts[n] = 0; order.Add(n); }
                counts[n] += t.stackCount;
            }
            const int most = 6;
            List<string> lines = new List<string>();
            for (int i = 0; i < order.Count && i < most; i++) lines.Add(counts[order[i]] > 1 ? order[i] + " x" + counts[order[i]] : order[i]);
            if (order.Count > most) lines.Add("and more");
            return string.Join(", ", lines);
        }
    }
}
