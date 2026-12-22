using System.Collections.Generic;
using System.Linq;
using RimWorld;
using UnityEngine;
using Verse;
using RimMandrake.Shared;
using Verse.AI;
using HarmonyLib;

namespace RimMandrake.LanternDeeps
{
    // ════════════════════════════════════════════════════════════════════
    // LANTERNDEEPS_HYDROCARBON_WAVE3_BUILD_1 (split from LANTERNDEEPS_HYDROCARBON_FAUNA_BUILD_1): hush,
    // tapper, pooler (the sipper is a plain animal). Concepts: design/Jawa/worldbuilding/biomes/rosters/lantern_deeps_repopulation_proposals.md
    // §1, §4, §6, §7 (owner: all twelve admitted, every one hydrocarbon).
    //
    //  RM_CompHush            the hush is unseen on an unlit cell: it carries vanilla HediffComp_Invisibility
    //                         (RM_HushUnseen, the Revenant machinery: undrawn AND untargetable) and is made visible
    //                         when the ground under it is lit (GroundGlowAt >= litThreshold), when hurt (vanilla
    //                         disruption), or when it strikes. From unlit natural ground it lunges at anything that
    //                         walks within lungeRange (vanilla AttackMelee). No Harmony: the proposal's "Harmony on
    //                         draw + targeting" is exactly what HediffComp_Invisibility already does, and every DLC
    //                         is assumed present. Placed 1-2 per new Deep by RM_GenStep_Hush, never rostered.
    //  RM_CompTapper          wild: seeks the nearest charged CompPowerBattery and drains it (DrawPower) while
    //                         beside it. Tame: never drains; builds a charge of its own slowly and pours it into
    //                         any battery beside it (AddEnergy).
    //  RM_CompPooler          seeks the warmest thing: a loose fire, else the hottest working heater, else a
    //                         warm-blooded pawn. Beside a fire: Fire.Destroy. Beside a fuelled heater: the fuel is
    //                         spent at once (it goes out flat); beside a powered heater: CompHeatPusher.enabled is held
    //                         false while it stays (restored when it leaves or dies). The vanilla electric heater
    //                         (Building_Heater) has no CompHeatPusher: it heats in its own TickRare, so it is seen by
    //                         its CompTempControl and held off by Patch_BuildingHeater_TickRare (idles at low power).
    //                         Any electric heater counts only while powered and switched on. Beside a warm pawn:
    //                         Hypothermia climbs fast. A tame pooler only hunts fires (the fire brigade). Fire never
    //                         hurts it (Flame/Burn absorbed, attached fire put out). Hurt, it lets go for a while.
    // ════════════════════════════════════════════════════════════════════

    internal static class Wave3Util
    {
        public static bool IsHydrocarbon(ThingDef d)
        {
            return d?.modExtensions != null && d.modExtensions.Any(e => e != null && e.GetType().Name == "RM_HydrocarbonBloodExtension");
        }

        // A standable (and, when pawn is given, reachable) cell at or beside c, for walking up to a building or a fire.
        public static IntVec3 Approach(Map map, IntVec3 c, IntVec3 from, Pawn pawn = null)
        {
            return Approach(map, new Wave3Kernel.Rect2(c.x, c.z, c.x, c.z), from, pawn);
        }

        // A standable (and, when pawn is given, reachable) cell beside target's full OccupiedRect().
        public static IntVec3 Approach(Map map, Thing target, IntVec3 from, Pawn pawn = null)
        {
            CellRect rect = target.OccupiedRect();
            return Approach(map, new Wave3Kernel.Rect2(rect.minX, rect.minZ, rect.maxX, rect.maxZ), from, pawn);
        }

        private static IntVec3 Approach(Map map, Wave3Kernel.Rect2 rect, IntVec3 from, Pawn pawn)
        {
            if (Wave3Kernel.TryApproach(rect, from.x, from.z, (x, z) =>
            {
                IntVec3 a = new IntVec3(x, 0, z);
                return a.InBounds(map) && a.Standable(map) && (pawn == null || pawn.CanReach(a, PathEndMode.OnCell, Danger.Deadly));
            }, out int bx, out int bz))
            {
                return new IntVec3(bx, 0, bz);
            }
            return IntVec3.Invalid;
        }

        public static void GoTo(Pawn pawn, IntVec3 cell)
        {
            if (!cell.IsValid || pawn.Position == cell) return;
            if (pawn.CurJobDef == JobDefOf.Goto && pawn.CurJob.targetA.Cell == cell) return;
            if (!pawn.CanReach(cell, PathEndMode.OnCell, Danger.Deadly)) return;
            Job job = JobMaker.MakeJob(JobDefOf.Goto, cell);
            job.expiryInterval = 1200;
            pawn.jobs.StartJob(job, JobCondition.InterruptOptional, resumeCurJobAfterwards: false);
        }

        public static bool Busy(Pawn pawn)
        {
            return pawn.Downed || pawn.Dead || !pawn.Awake() || pawn.InMentalState || pawn.CurJobDef == JobDefOf.AttackMelee
                || pawn.CurJobDef == JobDefOf.PredatorHunt || pawn.CurJobDef == JobDefOf.Ingest;
        }
    }

    // ── Hush ─────────────────────────────────────────────────────────────

    public class RM_CompProperties_Hush : CompProperties
    {
        public HediffDef unseenHediff;
        public float litThreshold = 0.3f;
        public float lungeRange = 2f;
        public int checkInterval = 30;
        public int lungeCooldownTicks = 900;

        public RM_CompProperties_Hush() { compClass = typeof(RM_CompHush); }
    }

    public class RM_CompHush : ThingComp
    {
        private int lastLungeTick = -999999;
        private RM_CompProperties_Hush Props => (RM_CompProperties_Hush)props;
        private Pawn Pawn => parent as Pawn;

        public override void PostExposeData()
        {
            base.PostExposeData();
            Scribe_Values.Look(ref lastLungeTick, "lastLungeTick", -999999);
        }

        public override void CompTick()
        {
            Pawn p = Pawn;
            if (p == null || !p.Spawned || p.Dead || !p.IsHashIntervalTick(Props.checkInterval)) return;
            Evaluate(p);
        }

        public bool Lit(Pawn p)
        {
            return p.Map.glowGrid.GroundGlowAt(p.Position) >= Props.litThreshold;
        }

        // Natural ground (no built floor) counts as the fungal floor of the Deep.
        public static bool NaturalGround(Map map, IntVec3 c)
        {
            TerrainDef t = c.GetTerrain(map);
            return t != null && !t.layerable && !t.BuildableByPlayer;
        }

        /// <summary>One look: returns "hidden", "visible" or "lunge".</summary>
        public string Evaluate(Pawn p)
        {
            if (!LanternDeepsSettings.hushHidingEnabled || p.Downed || p.Faction == Faction.OfPlayer)
            {
                SetHidden(p, false);
                return "visible";
            }
            bool dark = !Lit(p);
            if (dark && NaturalGround(p.Map, p.Position) && Find.TickManager.TicksGame - lastLungeTick >= Props.lungeCooldownTicks)
            {
                Pawn prey = FindPrey(p);
                if (prey != null)
                {
                    SetHidden(p, false);
                    lastLungeTick = Find.TickManager.TicksGame;
                    Job job = JobMaker.MakeJob(JobDefOf.AttackMelee, prey);
                    job.locomotionUrgency = LocomotionUrgency.Sprint;
                    job.expiryInterval = 600;
                    job.killIncappedTarget = false;
                    p.jobs.StartJob(job, JobCondition.InterruptForced, resumeCurJobAfterwards: false, cancelBusyStances: true);
                    return "lunge";
                }
            }
            bool striking = p.CurJobDef == JobDefOf.AttackMelee;
            SetHidden(p, dark && !striking);
            return dark && !striking ? "hidden" : "visible";
        }

        private Pawn FindPrey(Pawn p)
        {
            IReadOnlyList<Pawn> all = p.Map.mapPawns.AllPawnsSpawned;
            Pawn best = null;
            float bestSq = Props.lungeRange * Props.lungeRange + 0.01f;
            for (int i = 0; i < all.Count; i++)
            {
                Pawn c = all[i];
                if (c == p || c.Dead || c.Downed || c.def == p.def || c.RaceProps.IsMechanoid || !c.RaceProps.IsFlesh) continue;
                float d = (c.Position - p.Position).LengthHorizontalSquared;
                if (d <= bestSq) { bestSq = d; best = c; }
            }
            return best;
        }

        public void SetHidden(Pawn p, bool hidden)
        {
            if (Props.unseenHediff == null) return;
            Hediff h = p.health.hediffSet.GetFirstHediffOfDef(Props.unseenHediff);
            if (hidden && h == null)
            {
                p.health.AddHediff(Props.unseenHediff);   // HediffComp_Invisibility.CompPostPostAdd -> BecomeInvisible(instant)
            }
            else if (!hidden && h != null)
            {
                p.GetInvisibilityComp()?.BecomeVisible(instant: true);
                p.health.RemoveHediff(h);
            }
        }

        public bool Hidden => Pawn != null && Props.unseenHediff != null && Pawn.health.hediffSet.HasHediff(Props.unseenHediff);
    }

    public class RM_GenStep_Hush : GenStep
    {
        public PawnKindDef kind;
        public IntRange count = new IntRange(1, 2);

        public override int SeedPart => 518236011;

        public override void Generate(Map map, GenStepParams parms)
        {
            if (LanternDeepsSettings.hushHidingEnabled) Place(map, kind, count.RandomInRange);
        }

        // Unlit natural ground, away from the edge; prefer cells with a plant on them (the fungal floor).
        public static string Place(Map map, PawnKindDef kind, int n)
        {
            if (kind == null) return "no kind";
            int placed = 0;
            for (int k = 0; k < n; k++)
            {
                IntVec3 best = IntVec3.Invalid;
                for (int i = 0; i < 400; i++)
                {
                    IntVec3 c = CellFinder.RandomCell(map);
                    if (!c.Standable(map) || c.DistanceToEdge(map) < 6 || !RM_CompHush.NaturalGround(map, c)) continue;
                    if (map.glowGrid.GroundGlowAt(c) >= 0.3f) continue;
                    best = c;
                    if (c.GetPlant(map) != null) break;
                }
                if (!best.IsValid) continue;
                GenSpawn.Spawn(PawnGenerator.GeneratePawn(kind), best, map);
                placed++;
            }
            return "placed hush " + placed + "/" + n;
        }
    }

    // ── Tapper ───────────────────────────────────────────────────────────

    public class RM_CompProperties_Tapper : CompProperties
    {
        public float seekRadius = 40f;
        public float drainPerDay = 600f;       // Wd per wild tapper beside a battery
        public float chargePerDay = 100f;      // Wd a tame tapper builds up on its own
        public float capacity = 300f;          // Wd a tame tapper can hold
        public int checkInterval = 250;

        public RM_CompProperties_Tapper() { compClass = typeof(RM_CompTapper); }
    }

    public class RM_CompTapper : ThingComp
    {
        public float charge;
        private RM_CompProperties_Tapper Props => (RM_CompProperties_Tapper)props;

        public override void PostExposeData()
        {
            base.PostExposeData();
            Scribe_Values.Look(ref charge, "charge", 0f);
        }

        public override string CompInspectStringExtra()
        {
            Pawn p = parent as Pawn;
            if (p == null || p.Faction != Faction.OfPlayer) return null;
            return "Stored charge: " + charge.ToString("0") + " / " + Props.capacity.ToString("0") + " Wd";
        }

        public override void CompTick()
        {
            Pawn p = parent as Pawn;
            if (p == null || !p.Spawned || p.Dead || !p.IsHashIntervalTick(Props.checkInterval)) return;
            if (!LanternDeepsSettings.tapperEnabled) return;
            Tick(p, Props.checkInterval);
        }

        public static IEnumerable<CompPowerBattery> Batteries(Map map)
        {
            List<Building> b = map.listerBuildings.allBuildingsColonist;
            for (int i = 0; i < b.Count; i++)
            {
                CompPowerBattery bat = b[i].TryGetComp<CompPowerBattery>();
                if (bat != null) yield return bat;
            }
        }

        private static CompPowerBattery Beside(Pawn p, System.Func<CompPowerBattery, bool> usable = null)
        {
            return Wave3Kernel.PickBeside(Batteries(p.Map), p.Position.x, p.Position.z, b =>
            {
                CellRect r = b.parent.OccupiedRect();
                return new Wave3Kernel.Rect2(r.minX, r.minZ, r.maxX, r.maxZ);
            }, usable);
        }

        /// <summary>One pass over `ticks`: returns what happened, for the proof.</summary>
        public string Tick(Pawn p, int ticks)
        {
            Map map = p.Map;
            if (p.Faction == Faction.OfPlayer)
            {
                charge = Mathf.Min(Props.capacity, charge + Props.chargePerDay * ticks / 60000f);
                CompPowerBattery bat = Beside(p, b => b.AmountCanAccept > 0f);
                if (bat != null && charge > 0f)
                {
                    float give = Mathf.Min(charge, bat.AmountCanAccept);
                    if (give > 0f) { bat.AddEnergy(give); charge -= give; return "gave " + give.ToString("0.0"); }
                }
                return "tame charge=" + charge.ToString("0.0");
            }
            if (p.Faction != null || Wave3Util.Busy(p)) return "busy";
            CompPowerBattery here = Beside(p, b => b.StoredEnergy > 0f);
            if (here != null)
            {
                float take = Mathf.Min(here.StoredEnergy, Props.drainPerDay * ticks / 60000f);
                here.DrawPower(take);
                return "drained " + take.ToString("0.00");
            }
            CompPowerBattery target = null;
            float best = Props.seekRadius * Props.seekRadius;
            foreach (CompPowerBattery bat in Batteries(map))
            {
                if (bat.StoredEnergy <= 1f) continue;
                float d = (bat.parent.Position - p.Position).LengthHorizontalSquared;
                if (d < best) { best = d; target = bat; }
            }
            if (target == null) return "nothing to drink";
            Wave3Util.GoTo(p, Wave3Util.Approach(map, target.parent, p.Position, p));
            return "seeking " + target.parent.LabelShort;
        }
    }

    // ── Pooler ───────────────────────────────────────────────────────────

    public class RM_CompProperties_Pooler : CompProperties
    {
        public float seekRadius = 40f;
        public float pawnSeekRadius = 14f;
        public float hypothermiaPerCheck = 0.03f;
        public int letGoTicks = 2500;
        public int checkInterval = 250;

        public RM_CompProperties_Pooler() { compClass = typeof(RM_CompPooler); }
    }

    public class RM_CompPooler : ThingComp
    {
        private Thing smothered;              // a powered heater held off while it sits there
        private int letGoUntil = -1;
        private RM_CompProperties_Pooler Props => (RM_CompProperties_Pooler)props;

        public override void PostExposeData()
        {
            base.PostExposeData();
            Scribe_References.Look(ref smothered, "smothered");
            Scribe_Values.Look(ref letGoUntil, "letGoUntil", -1);
            if (Scribe.mode == LoadSaveMode.PostLoadInit && smothered is Building_Heater)
            {
                SmotheredByNow[smothered] = this;
            }
        }

        public override void PostPreApplyDamage(ref DamageInfo dinfo, out bool absorbed)
        {
            absorbed = dinfo.Def == DamageDefOf.Flame || dinfo.Def == DamageDefOf.Burn;
            if (!absorbed && dinfo.Amount > 0f)
            {
                letGoUntil = Find.TickManager.TicksGame + Props.letGoTicks;   // pushed off
                Release();
            }
        }

        public override void PostDeSpawn(Map map, DestroyMode mode = DestroyMode.Vanish)
        {
            base.PostDeSpawn(map, mode);
            Release();
        }

        private void Release()
        {
            if (smothered != null)
            {
                CompHeatPusher h = smothered.TryGetComp<CompHeatPusher>();
                if (h != null) h.enabled = true;
                SmotheredByNow.Remove(smothered);
                smothered = null;
            }
        }

        // Vanilla heaters held off, read by Patch_BuildingHeater_TickRare. Each entry is re-checked against its pooler
        // (IsSmothering); poolers re-register on load and each check. Static, so it would outlive the game it was filled
        // in and keep that whole Map reachable (nothing despawns on a load): SmotheredByNow empties it on a game change.
        private static readonly Dictionary<Thing, RM_CompPooler> SmotheredBy = new Dictionary<Thing, RM_CompPooler>();
        private static Game smotheredGame;

        internal static Dictionary<Thing, RM_CompPooler> SmotheredByNow
        {
            get
            {
                if (smotheredGame != Current.Game)
                {
                    SmotheredBy.Clear();
                    smotheredGame = Current.Game;
                }
                return SmotheredBy;
            }
        }

        internal bool IsSmothering(Thing t)
        {
            return t != null && smothered == t && parent.Spawned && LanternDeepsSettings.poolerSmotherEnabled;
        }

        private void HoldOff(Building heater)
        {
            if (smothered != heater) { Release(); smothered = heater; }
            CompHeatPusher h = heater.TryGetComp<CompHeatPusher>();
            if (h != null) h.enabled = false;
            if (heater is Building_Heater) SmotheredByNow[heater] = this;
        }

        // Switched on and, if it takes power, powered. A held CompHeatPusher heater fails ShouldPushHeatNow (enabled is
        // false), so this is what keeps it counting only while it would otherwise run.
        private static bool PoweredAndOn(Thing t)
        {
            CompPowerTrader power = t.TryGetComp<CompPowerTrader>();
            return FlickUtility.WantsToBeOn(t) && (power == null || power.PowerOn);
        }

        // How hot a colony building runs, or 0 if it is not a working heater now.
        private float HeatOf(Building b)
        {
            CompHeatPusher h = b.TryGetComp<CompHeatPusher>();
            if (h != null && h.Props.heatPerSecond > 0f)
            {
                bool working = b == smothered ? PoweredAndOn(b) : h.ShouldPushHeatNow;
                return working ? h.Props.heatPerSecond : 0f;
            }
            // vanilla electric heater: heats only while compPowerTrader.PowerOn (power + flick), Building_Heater.TickRare
            if (b is Building_Heater bh && bh.compTempControl != null && bh.compTempControl.Props.energyPerSecond > 0f
                && bh.compPowerTrader != null && bh.compPowerTrader.PowerOn)
            {
                return bh.compTempControl.Props.energyPerSecond;
            }
            return 0f;
        }

        public override void CompTick()
        {
            Pawn p = parent as Pawn;
            if (p == null || !p.Spawned || p.Dead) return;
            if (p.IsHashIntervalTick(60) && p.IsBurning())
            {
                p.GetAttachment(ThingDefOf.Fire)?.Destroy();
            }
            if (!p.IsHashIntervalTick(Props.checkInterval)) return;
            if (!LanternDeepsSettings.poolerSmotherEnabled) { Release(); return; }
            Tick(p);
        }

        private static bool WarmBlooded(Pawn c, Pawn self)
        {
            return c != self && !c.Dead && c.RaceProps.IsFlesh && !Wave3Util.IsHydrocarbon(c.def);
        }

        public string Tick(Pawn p)
        {
            Map map = p.Map;
            bool tame = p.Faction == Faction.OfPlayer;
            // a tame pooler never holds a heater: one tamed while smothering lets go at once, not when it next walks off
            if (smothered != null && (tame || !smothered.Spawned || !smothered.OccupiedRect().ExpandedBy(1).Contains(p.Position))) Release();
            if (Find.TickManager.TicksGame < letGoUntil || Wave3Util.Busy(p)) return "resting";

            // 1. loose fires (a tame one only ever hunts these)
            Fire fire = null;
            float best = Props.seekRadius * Props.seekRadius;
            List<Thing> fires = map.listerThings.ThingsOfDef(ThingDefOf.Fire);
            for (int i = 0; i < fires.Count; i++)
            {
                if (!(fires[i] is Fire f) || f.parent != null) continue;
                float d = (f.Position - p.Position).LengthHorizontalSquared;
                if (d < best) { best = d; fire = f; }
            }
            if (fire != null)
            {
                if (p.Position.InHorDistOf(fire.Position, 1.5f)) { fire.Destroy(); return "put out a fire"; }
                Wave3Util.GoTo(p, Wave3Util.Approach(map, fire.Position, p.Position, p));
                return "seeking fire";
            }
            if (tame) return "no fire";

            // 2. the hottest working heater
            Building heater = null;
            float hottest = 0f;
            List<Building> bld = map.listerBuildings.allBuildingsColonist;
            for (int i = 0; i < bld.Count; i++)
            {
                if (!bld[i].Position.InHorDistOf(p.Position, Props.seekRadius)) continue;
                float heat = HeatOf(bld[i]);
                if (heat <= 0f) continue;
                float score = heat - bld[i].Position.DistanceTo(p.Position) * 0.01f;
                if (score > hottest) { hottest = score; heater = bld[i]; }
            }
            if (heater != null)
            {
                if (heater.OccupiedRect().ExpandedBy(1).Contains(p.Position))
                {
                    CompRefuelable fuel = heater.TryGetComp<CompRefuelable>();
                    if (fuel != null && fuel.HasFuel)
                    {
                        fuel.ConsumeFuel(fuel.Fuel);
                        return "drowned " + heater.LabelShort;
                    }
                    HoldOff(heater);
                    return "smothering " + heater.LabelShort;
                }
                Wave3Util.GoTo(p, Wave3Util.Approach(map, heater, p.Position, p));
                return "seeking " + heater.LabelShort;
            }

            // 3. a warm-blooded pawn
            Pawn warm = null;
            float bestP = Props.pawnSeekRadius * Props.pawnSeekRadius;
            IReadOnlyList<Pawn> all = map.mapPawns.AllPawnsSpawned;
            for (int i = 0; i < all.Count; i++)
            {
                if (!WarmBlooded(all[i], p)) continue;
                float d = (all[i].Position - p.Position).LengthHorizontalSquared;
                if (d < bestP) { bestP = d; warm = all[i]; }
            }
            if (warm == null) return "nothing warm";
            if (p.Position.InHorDistOf(warm.Position, 1.5f))
            {
                HealthUtility.AdjustSeverity(warm, HediffDefOf.Hypothermia, Props.hypothermiaPerCheck);
                return "chilling " + warm.LabelShort;
            }
            Wave3Util.GoTo(p, warm.Position);
            return "seeking " + warm.LabelShort;
        }
    }

    // A pooler beside a vanilla electric heater holds it off: the heater skips its heating pass and idles at its
    // low-power draw (what Building_Heater.TickRare itself sets when it has nothing to do).
    [HarmonyPatch(typeof(Building_Heater), nameof(Building_Heater.TickRare))]
    public static class Patch_BuildingHeater_TickRare
    {
        public static bool Prefix(Building_Heater __instance)
        {
            if (RM_CompPooler.SmotheredByNow.Count == 0 || !RM_CompPooler.SmotheredByNow.TryGetValue(__instance, out RM_CompPooler pooler))
            {
                return true;
            }
            if (!pooler.IsSmothering(__instance))
            {
                RM_CompPooler.SmotheredByNow.Remove(__instance);
                return true;
            }
            CompPowerTrader power = __instance.compPowerTrader;
            if (power != null && power.PowerOn && __instance.compTempControl != null)
            {
                power.PowerOutput = -power.Props.PowerConsumption * __instance.compTempControl.Props.lowPowerConsumptionFactor;
                __instance.compTempControl.operatingAtHighPower = false;
            }
            return false;
        }
    }

    // ── jawa/static_call proofs (validation.py, hydrocarbon_wave3) ───────────

    public static class RM_HydrocarbonWave3Proof
    {
        private static Pawn SpawnAt(string kind, IntVec3 c, Map map, Faction f = null)
        {
            PawnKindDef k = DefDatabase<PawnKindDef>.GetNamedSilentFail(kind);
            if (k == null) return null;
            Pawn p = PawnGenerator.GeneratePawn(new PawnGenerationRequest(k, f));
            GenSpawn.Spawn(p, c, map);
            return p;
        }

        private static IntVec3 OpenCell(Map map, System.Func<IntVec3, bool> extra = null)
        {
            CellFinder.TryFindRandomCellNear(map.Center, map, 30, c => c.Standable(map) && c.GetFirstPawn(map) == null && (extra == null || extra(c)), out IntVec3 cell);
            return cell;
        }

        // Spawns a hush on an unlit cell, reports hidden-or-not, then a pawn beside it and reports lunge.
        public static string ProofHush(string unused)
        {
            Map map = Find.CurrentMap;
            if (map == null) return "no map";
            IntVec3 c = OpenCell(map, x => map.glowGrid.GroundGlowAt(x) < 0.3f && RM_CompHush.NaturalGround(map, x));
            if (!c.IsValid) return "no unlit natural cell";
            Pawn h = SpawnAt("RM_Hush", c, map);
            var comp = h?.TryGetComp<RM_CompHush>();
            if (comp == null) return "no hush";
            string first = comp.Evaluate(h);
            bool hidden = comp.Hidden;
            IntVec3 near = GenAdj.CellsAdjacent8Way(h).FirstOrDefault(x => x.InBounds(map) && x.Standable(map));
            Pawn prey = near.IsValid ? SpawnAt("Muffalo", near, map) : null;
            string second = prey == null ? "no prey cell" : comp.Evaluate(h);
            return "first=" + first + " hidden=" + hidden + " second=" + second + " job=" + h.CurJobDef?.defName;
        }

        // Spawns a wild tapper beside the first colony battery and runs a day's worth of one pass.
        public static string ProofTapper(string unused)
        {
            Map map = Find.CurrentMap;
            if (map == null) return "no map";
            CompPowerBattery bat = RM_CompTapper.Batteries(map).FirstOrDefault();
            if (bat == null) return "no colony battery";
            IntVec3 c = Wave3Util.Approach(map, bat.parent, bat.parent.Position + IntVec3.South * 2);
            if (!c.IsValid) return "no cell beside battery";
            Pawn t = SpawnAt("RM_Tapper", c, map);
            var comp = t?.TryGetComp<RM_CompTapper>();
            if (comp == null) return "no tapper";
            float before = bat.StoredEnergy;
            string r = comp.Tick(t, 60000);
            return "result=" + r + " before=" + before.ToString("0.0") + " after=" + bat.StoredEnergy.ToString("0.0");
        }

        // Starts a fire, spawns a pooler beside it, runs one pass; reports whether the fire is gone and the pooler unburnt.
        public static string ProofPooler(string unused)
        {
            Map map = Find.CurrentMap;
            if (map == null) return "no map";
            IntVec3 c = OpenCell(map);
            if (!c.IsValid) return "no cell";
            FireUtility.TryStartFireIn(c, map, 0.5f, null);
            Fire f = c.GetFirstThing<Fire>(map);
            IntVec3 near = GenAdj.CellsAdjacent8Way(new TargetInfo(c, map)).FirstOrDefault(x => x.InBounds(map) && x.Standable(map));
            Pawn p = SpawnAt("RM_Pooler", near, map);
            var comp = p?.TryGetComp<RM_CompPooler>();
            if (comp == null) return "no pooler";
            string r = comp.Tick(p);
            float hp = p.health.summaryHealth.SummaryHealthPercent;
            p.TakeDamage(new DamageInfo(DamageDefOf.Flame, 10f));
            return "fireStarted=" + (f != null) + " result=" + r + " fireLeft=" + (c.GetFirstThing<Fire>(map) != null)
                + " flameHurt=" + (p.health.summaryHealth.SummaryHealthPercent < hp - 0.001f);
        }
    }
}
