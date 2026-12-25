using System;
using System.Collections.Generic;
using System.Linq;
using HarmonyLib;
using RimMandrake.CreatureBehaviors;
using RimWorld;
using Verse;
using Verse.AI;

namespace RimMandrake.Stillsand
{
    // ════════════════════════════════════════════════════════════════════
    // The Stillsand's own rules on top of CreatureBehaviors' sand swim (the engine is used as it is):
    //
    //  Bar 4  Rock is a harbour. A Stillsand swimmer feels only what stands on sand: it never takes as prey, and
    //         drops any attack on, a pawn standing on rock, gravel or a built floor. (The swimmers are also
    //         confinedToSwimTerrain in their defs, so they never walk out onto the rock.)
    //  Bar 6  A droid has no water in it. The engine drops a droid only while the swimmer is submerged; here the
    //         attack is dropped surfaced too, so a mechanoid is never fought.
    //  Bar 5  A take leaves a drag line and a funnel. The engine leaves one funnel where the victim fell. Here the
    //         body is pulled a few cells across the sand, each cell scored with the swimmer's drag mark, and the
    //         funnel closes over the place it stopped. The body stays (it is the swimmer's meal): nothing vanishes.
    // ════════════════════════════════════════════════════════════════════
    [StaticConstructorOnStartup]
    public static class RM_StillsandSwimRules
    {
        public static string Armed = "";
        public static int dropsRock, dropsDroid, preyRefusedRock, preyRefusedPool, drags, takenUnder;
        public static string lastDrag = "none";

        static RM_StillsandSwimRules()
        {
            Harmony h = new Harmony("mandrake.rm.stillsand.swimrules");
            Try(h, AccessTools.Method(typeof(RM_CompSandSwim), nameof(RM_CompSandSwim.CompTick)), nameof(TickPrefix), null, "drop");
            Try(h, AccessTools.Method(typeof(FoodUtility), nameof(FoodUtility.IsAcceptablePreyFor)), null, nameof(PreyPostfix), "prey");
            Try(h, AccessTools.Method(typeof(RM_CompSandSwim), nameof(RM_CompSandSwim.Notify_SwimmerKilled)), null, nameof(KilledPostfix), "drag");
        }

        private static void Try(Harmony h, System.Reflection.MethodBase target, string prefix, string postfix, string name)
        {
            try
            {
                if (target == null) { Log.Warning("[Stillsand] swim rule '" + name + "': target not found."); return; }
                h.Patch(target,
                    prefix == null ? null : new HarmonyMethod(typeof(RM_StillsandSwimRules), prefix),
                    postfix == null ? null : new HarmonyMethod(typeof(RM_StillsandSwimRules), postfix));
                Armed += " " + name;
            }
            catch (Exception e) { Log.Warning("[Stillsand] swim rule '" + name + "' not armed: " + e.Message); }
        }

        private static bool Active(Pawn swimmer)
        {
            return swimmer != null && RM_StillsandScope.Swimmers && RM_StillsandScope.Ours(swimmer.def)
                && RM_CreatureBehaviorsSettings.sandSwimEnabled;
        }

        public static bool OnSand(Pawn swimmer, Thing t)
        {
            RM_CompSandSwim comp = swimmer.TryGetComp<RM_CompSandSwim>();
            if (comp?.Ext == null || t == null || !t.Spawned) return true;
            return RM_SandSwimUtility.IsSwimTerrain(t.Position, t.Map, comp.Ext);
        }

        public static void TickPrefix(ThingComp __instance)
        {
            Pawn pawn = __instance.parent as Pawn;
            if (pawn == null || !pawn.Spawned || !pawn.IsHashIntervalTick(30) || !Active(pawn)) return;
            bool keeper = InItsDen(pawn, __instance as RM_CompSandSwim); // the cave's keeper lies on rock and fights on rock
            if (!keeper && RM_StillsandScope.FirmSandSafe && !pawn.Downed && !pawn.Dead) BackToDeepSand(pawn, __instance as RM_CompSandSwim);
            Job job = pawn.CurJob;
            if (job == null || (job.def != JobDefOf.AttackMelee && job.def != JobDefOf.PredatorHunt)) return;
            Pawn target = job.targetA.Thing as Pawn;
            if (target == null || !target.Spawned || target.Dead) return;
            if (!keeper && !OnSand(pawn, target))
            {
                dropsRock++;
                pawn.jobs.EndCurrentJob(JobCondition.Incompletable);
                return;
            }
            if (RM_StillsandScope.SwimmersIgnoreDroids && RM_CreatureBehaviorsSettings.sandSwimDroidImmunity
                && !RM_SandSwimUtility.HasWaterInIt(target))
            {
                dropsDroid++;
                pawn.jobs.EndCurrentJob(JobCondition.Incompletable);
            }
        }

        private static HediffDef denSleep;

        /// <summary>A cave's keeper (RM_PreciousCaves lays a drazzik on the cave floor): off its swim ground and at home there.
        /// It is not sent to the deep sand, and the rule "no strike at what stands on rock" is not for it.</summary>
        private static bool InItsDen(Pawn pawn, RM_CompSandSwim comp)
        {
            if (comp?.Ext == null) return false;
            Map map = pawn.Map;
            if (denSleep == null) denSleep = DefDatabase<HediffDef>.GetNamedSilentFail("RM_CaveDormant");
            return RM_GuardKernel.DenKeeper(RM_SandSwimUtility.IsSwimTerrain(pawn.Position, map, comp.Ext),
                map.GetComponent<RM_MapComponent_PreciousCave>()?.denGuards.Contains(pawn) == true, denSleep != null && pawn.health.hediffSet.HasHediff(denSleep));
        }

        // where there is no deep sand within reach, the wide search is not made again for an hour of the game
        private static readonly Dictionary<int, int> noDeepSand = new Dictionary<int, int>();
        private const int SearchAgainTicks = 2500;

        /// <summary>Forgets what belongs to the game that was running (a load, a new game).</summary>
        public static void ResetAll() { noDeepSand.Clear(); }

        public static int movedToDeep;
        public static string lastMoved = "none";

        /// <summary>Firm sand is safe from below: a swimmer that stands off its swim ground (it came in at the map's
        /// edge, or the switch was just turned) is put in the nearest deep sand, under it. No swimmer leaves the sand.</summary>
        private static void BackToDeepSand(Pawn pawn, RM_CompSandSwim comp)
        {
            if (comp?.Ext == null || comp.ActRunning || !comp.Ext.confinedToSwimTerrain) return;
            Map map = pawn.Map;
            if (RM_SandSwimUtility.IsSwimTerrain(pawn.Position, map, comp.Ext)) return;
            if (pawn.Faction != null && pawn.Faction.IsPlayer) return; // a tamed one is the player's to place
            int now = Find.TickManager.TicksGame;
            if (noDeepSand.TryGetValue(pawn.thingIDNumber, out int looked) && RM_GuardKernel.Fresh(now, looked, SearchAgainTicks)) return;
            IntVec3 best = IntVec3.Invalid;
            foreach (IntVec3 c in GenRadial.RadialCellsAround(pawn.Position, 55f, false))
            {
                if (c.InBounds(map) && RM_SandSwimUtility.IsSwimTerrain(c, map, comp.Ext) && c.Standable(map)
                    && c.GetEdifice(map) == null && c.GetFirstPawn(map) == null)
                {
                    best = c;
                    break;
                }
            }
            if (!best.IsValid) { noDeepSand[pawn.thingIDNumber] = now; return; }
            noDeepSand.Remove(pawn.thingIDNumber);
            pawn.jobs?.StopAll();
            pawn.Position = best;
            pawn.Notify_Teleported(true, true);
            movedToDeep++;
            lastMoved = pawn.LabelShort + " -> " + best + " tick=" + Find.TickManager.TicksGame;
        }

        public static void PreyPostfix(Pawn predator, Pawn prey, ref bool __result)
        {
            if (!__result || prey == null || !Active(predator) || predator.TryGetComp<RM_CompSandSwim>() == null) return;
            if (!OnSand(predator, prey)) { __result = false; preyRefusedRock++; }
            // prey in another pool of its ground: it cannot swim there (0.2.0, firm sand is safe)
            else if (RM_StillsandScope.FirmSandSafe && predator.Spawned && prey.Spawned
                && !RM_MapComponent_SwimGroundPaths.SamePool(predator, predator.Position, prey.Position)) { __result = false; preyRefusedPool++; }
            // The drazzik does not swim to its prey: it takes what steps to its pit, nothing farther.
            else if (predator.TryGetComp<RM_CompSandSwim>().Ext?.staysPut == true && predator.Spawned && prey.Spawned
                && (prey.Position - predator.Position).LengthHorizontalSquared > 9) { __result = false; }
        }

        public static void KilledPostfix(ThingComp __instance, Pawn victim)
        {
            Pawn pawn = __instance.parent as Pawn;
            if (victim == null || !Active(pawn)) return;
            Map map = victim.MapHeld ?? pawn.MapHeld;
            RM_CompSandSwim comp = __instance as RM_CompSandSwim;
            if (map == null || comp?.Ext == null) return;
            IntVec3 at = victim.PositionHeld;
            if (!RM_SandSwimUtility.IsSwimTerrain(at, map, comp.Ext)) return;
            map.GetComponent<RM_MapComponent_TakeMarks>()?.Queue(victim, pawn, at);
        }
    }

    /// <summary>Does the drag one tick after the kill, when the corpse lies on the map.</summary>
    public class RM_MapComponent_TakeMarks : MapComponent
    {
        private struct Pending { public Pawn victim; public Pawn swimmer; public IntVec3 at; public int due; }
        private readonly List<Pending> pending = new List<Pending>();

        public RM_MapComponent_TakeMarks(Map map) : base(map) { }

        public void Queue(Pawn victim, Pawn swimmer, IntVec3 at)
        {
            pending.Add(new Pending { victim = victim, swimmer = swimmer, at = at, due = Find.TickManager.TicksGame + 1 });
        }

        public override void MapComponentTick()
        {
            if (pending.Count == 0) return;
            int now = Find.TickManager.TicksGame;
            for (int i = pending.Count - 1; i >= 0; i--)
            {
                Pending p = pending[i];
                if (now < p.due) continue;
                pending.RemoveAt(i);
                try { Drag(p.victim, p.swimmer, p.at); }
                catch (Exception e) { Log.Warning("[Stillsand] take drag skipped: " + e.Message); }
            }
        }

        private void Drag(Pawn victim, Pawn swimmer, IntVec3 at)
        {
            RM_SandSwimExtension ext = swimmer?.def.GetModExtension<RM_SandSwimExtension>();
            Corpse corpse = victim?.Corpse;
            if (ext == null || corpse == null || !corpse.Spawned || corpse.Map != map) return;
            IntVec3 from = corpse.Position;
            // away from the swimmer's side if it is beside the body, else any of the eight lines; the longest clear run wins
            List<IntVec3> best = null;
            foreach (IntVec3 dir in GenAdj.AdjacentCells.InRandomOrder())
            {
                List<IntVec3> run = new List<IntVec3>();
                int want = Rand.RangeInclusive(4, 7);
                IntVec3 c = from;
                for (int k = 0; k < want; k++)
                {
                    c += dir;
                    if (!c.InBounds(map) || !RM_SandSwimUtility.IsSwimTerrain(c, map, ext) || !c.Standable(map) || c.GetEdifice(map) != null) break;
                    run.Add(c);
                }
                if (best == null || run.Count > best.Count) best = run;
                if (best.Count >= 4) break;
            }
            if (best == null || best.Count < 2)
            {
                // no room to drag: the funnel still closes where the body lies (deep sand refuses ordinary filth)
                if (ext.takeFilth != null) RM_SandMarks.Place(map, from, ext.takeFilth);
                RM_StillsandSwimRules.lastDrag = "no room at " + from;
                if (ext.fightKind == RM_SwimFight.OneArc) Under(corpse, victim, swimmer, from);
                return;
            }
            IntVec3 end = best[best.Count - 1];
            ThingDef drag = ext.dragFilth;
            if (drag != null)
            {
                RM_SandMarks.Place(map, from, drag);
                for (int k = 0; k < best.Count - 1; k++) RM_SandMarks.Place(map, best[k], drag);
            }
            ThingDef funnel = ext.takeFilth;
            if (funnel != null)
            {
                Thing old = from.GetFirstThing(map, funnel);
                if (old != null && !old.Destroyed) old.Destroy();
                Thing old2 = at.GetFirstThing(map, funnel);
                if (old2 != null && !old2.Destroyed) old2.Destroy();
                RM_SandMarks.Place(map, end, funnel);
            }
            RM_StillsandSwimRules.drags++;
            RM_StillsandSwimRules.lastDrag = victim.LabelShort + " " + from + " -> " + end + " cells=" + best.Count + " tick=" + Find.TickManager.TicksGame;
            if (ext.fightKind == RM_SwimFight.OneArc)
            {
                Under(corpse, victim, swimmer, end);
                return;
            }
            corpse.DeSpawn();
            GenSpawn.Spawn(corpse, end, map);
        }

        /// <summary>The muurrok's one victim is gone under the sand (the owner at the walk of 2026-12-24: "vanish under
        /// the sand is awesome and frightening"). What stays: whatever the victim dropped where it fell, the furrow,
        /// the closed funnel at its end, and these words.</summary>
        private void Under(Corpse corpse, Pawn victim, Pawn swimmer, IntVec3 at)
        {
            bool ours = victim.Faction == Faction.OfPlayer || victim.HostFaction == Faction.OfPlayer;
            string name = victim.LabelShort;
            // what the hands held stays on the sand by the funnel; what was worn and carried goes under with the body
            try { corpse.InnerPawn?.equipment?.DropAllEquipment(corpse.Position, false); }
            catch (Exception e) { Log.Warning("[Stillsand] the taken one's weapon was not dropped: " + e.Message); }
            corpse.Destroy(DestroyMode.Vanish);
            RM_StillsandSwimRules.takenUnder++;
            RM_StillsandSwimRules.lastDrag += " under";
            if (ours || map == Find.CurrentMap)
            {
                Messages.Message("The " + swimmer.KindLabel + " has pulled " + name + " under. A furrow runs across the sand to a closed funnel, and stops.",
                    new LookTargets(new TargetInfo(at, map)), ours ? MessageTypeDefOf.NegativeEvent : MessageTypeDefOf.NeutralEvent, historical: ours);
            }
        }
    }

    /// <summary>Lays a mark on sand. FlowWorks' deep sand accepts no filth at all (filthAcceptanceMask None), so
    /// where FilthMaker refuses, the mark is spawned directly: a take on deep sand must not be markless.</summary>
    public static class RM_SandMarks
    {
        public static bool Place(Map map, IntVec3 c, ThingDef def)
        {
            if (map == null || def == null || !c.InBounds(map)) return false;
            if (c.GetFirstThing(map, def) != null) return true;
            if (FilthMaker.TryMakeFilth(c, map, def, 1)) return true;
            if (c.GetEdifice(map) != null || c.GetTerrain(map) != RM_StillsandScope.DeepSand) return false; // water and floors keep refusing
            try
            {
                Filth f = (Filth)ThingMaker.MakeThing(def);
                GenSpawn.Spawn(f, c, map);
                return f.Spawned;
            }
            catch (Exception e) { Log.Warning("[Stillsand] mark not placed at " + c + ": " + e.Message); return false; }
        }
    }

    public static class RM_SwimRulesProbe
    {
        public static string State(string _)
        {
            return "armed:" + RM_StillsandSwimRules.Armed + " dropsRock=" + RM_StillsandSwimRules.dropsRock + " dropsDroid=" + RM_StillsandSwimRules.dropsDroid
                + " takenUnder=" + RM_StillsandSwimRules.takenUnder + " preyRefusedRock=" + RM_StillsandSwimRules.preyRefusedRock + " movedToDeep=" + RM_StillsandSwimRules.movedToDeep + " lastMoved=" + RM_StillsandSwimRules.lastMoved + " swimGroundDefs=" + RM_StillsandScope.swimGroundDefs + " circleLegs=" + RM_MapComponent_SandLeviathans.circleLegs + "/" + RM_MapComponent_SandLeviathans.circleNoCell + " preyRefusedPool=" + RM_StillsandSwimRules.preyRefusedPool + " poolPaths=" + RM_SwimGroundPathPatch.Armed + ":" + RM_MapComponent_SwimGroundPaths.served + "/" + RM_MapComponent_SwimGroundPaths.built + " drags=" + RM_StillsandSwimRules.drags + " lastDrag=" + RM_StillsandSwimRules.lastDrag;
        }
    }
}
