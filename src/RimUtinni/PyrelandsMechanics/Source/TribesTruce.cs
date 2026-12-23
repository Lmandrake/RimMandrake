using System.Collections.Generic;
using System.Linq;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI.Group;

namespace RimMandrake.Utinni.PyrelandsMechanics
{
    /// <summary>
    /// The sacred truce's memory, one per game.
    ///
    /// The Tribes stay hostile; a party on the Pyrelands walks under a truce. An open attack on a party breaks it:
    /// the party turns and fights, a raid follows within days and perhaps another later, and until the grudge has run
    /// out no rite and no visit comes (the Pyre burns without them).
    /// </summary>
    public class GameComponent_RUT_TribesTruce : GameComponent
    {
        public const int GrudgeDays = 15;
        public const float SecondRaidChance = 0.5f;

        private int grudgeUntilTick = -1;
        private int trucesBroken;

        public GameComponent_RUT_TribesTruce(Game game)
        {
        }

        public static GameComponent_RUT_TribesTruce Instance => Current.Game?.GetComponent<GameComponent_RUT_TribesTruce>();

        public bool GrudgeHeld => grudgeUntilTick > Find.TickManager.TicksGame;

        public int GrudgeUntilTick => grudgeUntilTick;

        public int TrucesBroken => trucesBroken;

        public override void ExposeData()
        {
            Scribe_Values.Look(ref grudgeUntilTick, "grudgeUntilTick", -1);
            Scribe_Values.Look(ref trucesBroken, "trucesBroken", 0);
        }

        public override void FinalizeInit()
        {
            EnforceHostility();
            DropLostPartyMembers();
            MaskExistingTribes();
        }

        /// <summary>A party on a map when the cast changed (the Star Wars Races mod added to or taken from a running save)
        /// cannot be restored: its kind and weapons were the other cast's defs, the base game fails to spawn such pawns
        /// and only the party's lord still names them. They are let go, and a lord left empty is ended, so nothing
        /// waits forever on people who are not there.</summary>
        internal static int DropLostPartyMembers()
        {
            int dropped = 0;
            List<Map> maps = Find.Maps;
            for (int m = 0; m < maps.Count; m++)
            {
                List<Lord> lords = maps[m].lordManager.lords.ToList();
                for (int i = 0; i < lords.Count; i++)
                {
                    Lord lord = lords[i];
                    if (!(lord.LordJob is LordJob_RUT_FireRite)) continue;
                    dropped += lord.ownedPawns.RemoveAll(p => p == null || p.kindDef == null);
                    if (lord.ownedPawns.Count == 0) maps[m].lordManager.RemoveLord(lord);
                }
            }
            if (dropped > 0) Log.Warning("[Deep Desert Tribes] " + dropped + " party members were saved under the other cast and could not be restored: they are gone.");
            return dropped;
        }

        /// <summary>A save made before this mod (the canon world has 9 Tribes settlements) holds Tribes people generated
        /// with ordinary faces and clothes, and so does one made under the other cast. They are given the loaded cast's xenotype
        /// (TribesCast); in the Tusken cast their borrowed clothes are removed,
        /// once per load: no member of the Tribes is ever unmasked.</summary>
        internal static int MaskExistingTribes()
        {
            XenotypeDef tusken = TribesCast.Xenotype;
            if (tusken == null || !ModsConfig.BiotechActive) return 0;
            bool masked = TribesCast.IsTusken;
            int changed = 0;
            foreach (Pawn p in PawnsFinder.AllMapsWorldAndTemporary_AliveOrDead)
            {
                if (p?.Faction == null || p.genes == null || !p.RaceProps.Humanlike) continue;
                FactionDef fd = p.Faction.def;
                if (fd != PyrelandsMechanicsDefOf.TribeCivil && fd != PyrelandsMechanicsDefOf.RUT_TribesTruceBound) continue;
                // A party saved under the other cast comes back without its kind (that cast's defs are not loaded).
                if (p.kindDef == null && TribesCast.HarvesterKind != null) p.kindDef = TribesCast.HarvesterKind;
                if (p.genes.Xenotype == tusken) continue;
                p.genes.SetXenotype(tusken);
                // The Tusken cast wears nothing over its wraps and has the mask for a head; impids keep their clothes and faces.
                if (masked) p.apparel?.DestroyAll();
                if (masked && p.story != null) p.story.TryGetRandomHeadFromSet(DefDatabase<HeadTypeDef>.AllDefs.Where(h => h.defName == "RUT_TuskenMaskHead"));
                p.Drawer?.renderer?.SetAllGraphicsDirty();
                changed++;
            }
            if (changed > 0) Log.Message("[Deep Desert Tribes] " + (masked ? "masked " : "made fire-callers of ") + changed + " Tribes people this save held from before.");
            return changed;
        }

        public override void GameComponentTick()
        {
            if (Find.TickManager.TicksGame % 2500 == 1250) EnforceHostility();
        }

        /// <summary>"Hostile and dangerous to any on the roads or in the desert sands" (owner, 2026-12-18). The canon
        /// world's Tribes and a generated world's gentle tribe are both made what the ruling says.</summary>
        internal static void EnforceHostility()
        {
            if (!PyrelandsMechanicsSettings.tribesHostileEnabled) return;
            Faction tribes = PyrelandsFactions.TribesOrNull();
            Faction player = Faction.OfPlayerSilentFail;
            if (tribes == null || player == null) return;
            // TribeCivil keeps goodwill, so hostility is held through goodwill (SetRelationDirect is refused for such a
            // faction): pushed to the floor whenever natural drift or a gift has lifted it.
            if (tribes.HasGoodwill)
            {
                if (tribes.GoodwillWith(player) > -90 || tribes.RelationKindWith(player) != FactionRelationKind.Hostile)
                {
                    tribes.TryAffectGoodwillWith(player, -200, canSendMessage: false, canSendHostilityLetter: false);
                }
            }
            else if (tribes.RelationKindWith(player) != FactionRelationKind.Hostile)
            {
                tribes.SetRelationDirect(player, FactionRelationKind.Hostile, canSendHostilityLetter: false);
            }
        }

        /// <summary>The truce is broken on this map by an open attack on a party. Called from the party's lord job, outside
        /// any lord signal.</summary>
        internal void Break(Map map, List<Pawn> party, Thing attacker, bool sacrilege = false)
        {
            Faction tribes = PyrelandsFactions.TribesOrNull();
            if (tribes == null || map == null) return;

            List<Pawn> fighters = new List<Pawn>();
            for (int i = 0; i < party.Count; i++)
            {
                Pawn p = party[i];
                if (p == null || p.Dead || !p.Spawned) continue;
                p.SetFaction(tribes);
                if (!p.Downed) fighters.Add(p);
            }
            if (fighters.Count > 0)
            {
                LordMaker.MakeNewLord(tribes, new LordJob_AssaultColony(tribes, canKidnap: true, canTimeoutOrFlee: true, sappers: false, useAvoidGridSmart: false, canSteal: false), map, fighters);
            }

            trucesBroken++;
            int now = Find.TickManager.TicksGame;
            grudgeUntilTick = now + GrudgeDays * GenDate.TicksPerDay;

            int first = now + Rand.RangeInclusive(GenDate.TicksPerDay, 3 * GenDate.TicksPerDay);
            QueueRaid(map, tribes, first);
            bool second = Rand.Chance(SecondRaidChance);
            if (second) QueueRaid(map, tribes, first + Rand.RangeInclusive(4 * GenDate.TicksPerDay, 9 * GenDate.TicksPerDay));

            LookTargets look = fighters.Count > 0 ? new LookTargets(fighters) : (attacker != null ? new LookTargets(attacker) : LookTargets.Invalid);
            Find.LetterStack.ReceiveLetter("RUT_TruceBrokenLabel".Translate(), (sacrilege ? "RUT_TruceBrokenCairnText" : "RUT_TruceBrokenText").Translate(tribes.Name), LetterDefOf.ThreatBig, look, tribes);
            Log.Message("[Deep Desert Tribes] truce broken on map " + map.uniqueID + ": " + fighters.Count + " fight; raid at tick " + first + (second ? " and a second later" : "") + "; grudge until " + grudgeUntilTick);
        }

        /// <summary>The colony destroyed a burn cairn. With a party on the map that is an open attack on them (the party
        /// turns, Break does the rest). With nobody there the Tribes learn of it all the same: a grudge, and one raid.</summary>
        internal void CairnThrownDown(Map map, Thing attacker)
        {
            Faction tribes = PyrelandsFactions.TribesOrNull();
            if (tribes == null || map == null) return;
            List<Lord> lords = map.lordManager.lords;
            for (int i = 0; i < lords.Count; i++)
            {
                if (lords[i].LordJob is LordJob_RUT_FireRite rite)
                {
                    rite.NoteSacrilege(attacker);
                    return;
                }
            }
            trucesBroken++;
            int now = Find.TickManager.TicksGame;
            grudgeUntilTick = Mathf.Max(grudgeUntilTick, now + GrudgeDays * GenDate.TicksPerDay);
            int first = now + Rand.RangeInclusive(GenDate.TicksPerDay, 3 * GenDate.TicksPerDay);
            QueueRaid(map, tribes, first);
            Find.LetterStack.ReceiveLetter("RUT_CairnThrownDownLabel".Translate(), "RUT_CairnThrownDownText".Translate(tribes.Name), LetterDefOf.ThreatSmall,
                attacker != null && attacker.Spawned ? new LookTargets(attacker) : LookTargets.Invalid, tribes);
            Log.Message("[Deep Desert Tribes] burn cairn thrown down on map " + map.uniqueID + ": raid at tick " + first + "; grudge until " + grudgeUntilTick);
        }

        private static void QueueRaid(Map map, Faction tribes, int fireTick)
        {
            IncidentParms parms = StorytellerUtility.DefaultParmsNow(IncidentCategoryDefOf.ThreatBig, map);
            parms.faction = tribes;
            parms.forced = true;
            parms.points = Mathf.Max(parms.points, 300f);
            Find.Storyteller.incidentQueue.Add(IncidentDefOf.RaidEnemy, fireTick, parms);
        }
    }
}
