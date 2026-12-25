using System.Collections.Generic;
using System.Linq;
using RimMandrake.CreatureBehaviors;
using RimWorld;
using RimWorld.Planet;
using UnityEngine;
using Verse;
using Verse.AI;

namespace RimMandrake.Stillsand
{
    // ════════════════════════════════════════════════════════════════════
    // STILLSAND_EVENT_CREATURES_1 — the sand leviathan incident: one worker,
    // two consumers, all data.
    //
    //   RM_MuurrokEmergence (this mod, RM tier)  — the free tier's leviathan.
    //   RUT_KraytAttack (mandrake.rut.patches)   — the krayt attack, by XML only;
    //                                               this assembly never names a krayt.
    //
    // Design: design/Jawa/worldbuilding/biomes/stillsand_turn3_development_2026-09-30.md
    // §2.5 ("the krayt attack, beat by beat"; "the muurrok, drafted fresh"), turn-4
    // rulings in stillsand_bedazzle_cast_2026-09-30.md §0 (krayts STAY WILD; the
    // attack is on top).
    //
    // Beats:
    //   1. The warning. A letter ("Something vast is moving under the sand.") and a
    //      rumble that grows for warningTicks: camera shake and dust at the edge
    //      cell it will come from (the Listening's sound bed is
    //      STILLSAND_SAND_SWIM_REMAINDER_1 §6, not built yet).
    //   2. The wake. It arrives at the map edge nearest whatever is loudest (a
    //      powered deep drill first, else the colony) and swims in on the sand-swim
    //      kit (RM_CompSandSwim: submerged, dust wake, breach).
    //   3. The breach. Every surfacing throws a dust column and staggers pawns in
    //      breachRingRadius (the kit staggers only the swimmer itself).
    //   4. The hunt. surfaceFighter (the krayt) goes manhunter and fights on the
    //      surface. appraise (the muurrok) picks the wettest body (hydration × body
    //      size), fires its mirror beam (RM_Verb_MirrorBeam) when it can, and strikes
    //      from under for one take.
    //   5. The dive. Once fed, on fire, after hardGroundGiveUpTicks off the sand, or
    //      after maxStayTicks. A fed leviathan takes the body down: a drag line to a
    //      disturbed-sand funnel (the kit already laid the funnel and the letter that
    //      names the taken). The dive itself leaves a funnel and a message, never a
    //      silent vanish (owner, 2026-09-29: no animal vanishes without a sign).
    //
    // Gating: biomes by defName in RM_SandLeviathanExtension.biomes (the Sarlacc
    // RSW_SwimmerRoadExtension pattern, so a consumer in another tier needs no
    // cross-reference to RM_Stillsand), and a per-incident toggle and odds slider
    // in RM_StillsandEventsSettings. Odds are weighted up by vibration (powered deep
    // drills).
    // ════════════════════════════════════════════════════════════════════

    public class RM_SandLeviathanExtension : DefModExtension
    {
        /// <summary>BiomeDef defNames the incident can fire on.</summary>
        public List<string> biomes = new List<string>();

        /// <summary>The leviathan's PawnKindDef, by name (it may live in another tier's mod).</summary>
        public string pawnKind;

        /// <summary>Rumble/warning time between the letter and the arrival.</summary>
        public int warningTicks = 1500;

        /// <summary>It gives up and dives after this long on the map.</summary>
        public int maxStayTicks = 30000;

        /// <summary>It dives after this many ticks off swim ground.</summary>
        public int hardGroundGiveUpTicks = 900;

        /// <summary>Krayt: manhunter, fights on the surface.</summary>
        public bool surfaceFighter;

        /// <summary>Muurrok: appraises the wettest body and hunts only that one.</summary>
        public bool appraise;

        /// <summary>0.2.0, a one-arc swimmer: it circles its mark at this distance before it commits (0 = no circling).</summary>
        public float circleRadius = 0f;

        /// <summary>How long it circles before the first pass.</summary>
        public int circleTicks = 1500;

        /// <summary>Cells around a breach whose pawns stagger.</summary>
        public float breachRingRadius = 3.9f;

        public int breachStaggerTicks = 90;

        /// <summary>Odds multiplier per powered deep drill on the map (vibration).</summary>
        public float vibrationFactorPerDrill = 0.5f;

        public float maxVibrationFactor = 3f;

        /// <summary>Minimum ticks between two beams (muurrok).</summary>
        public int beamCooldownTicks = 600;

        public override IEnumerable<string> ConfigErrors()
        {
            foreach (string e in base.ConfigErrors())
            {
                yield return e;
            }
            if (pawnKind.NullOrEmpty())
            {
                yield return "RM_SandLeviathanExtension: pawnKind is empty";
            }
            if (biomes.NullOrEmpty())
            {
                yield return "RM_SandLeviathanExtension: biomes is empty, the incident can never fire";
            }
        }
    }

    public class RM_IncidentWorker_SandLeviathan : IncidentWorker
    {
        public RM_SandLeviathanExtension Ext => def.GetModExtension<RM_SandLeviathanExtension>();

        public PawnKindDef Kind => Ext == null ? null : DefDatabase<PawnKindDef>.GetNamedSilentFail(Ext.pawnKind);

        public override float BaseChanceThisGame => base.BaseChanceThisGame * RM_StillsandEventsSettings.OddsFor(def);

        public override float ChanceFactorNow(IIncidentTarget target)
        {
            float f = base.ChanceFactorNow(target);
            if (target is Map map && Ext != null)
            {
                int drills = RM_SandLeviathanUtility.PoweredDrills(map).Count();
                f *= RM_LeviathanKernel.VibrationFactor(drills, Ext.vibrationFactorPerDrill, Ext.maxVibrationFactor);
            }
            return f;
        }

        protected override bool CanFireNowSub(IncidentParms parms)
        {
            if (!base.CanFireNowSub(parms))
            {
                return false;
            }
            Map map = parms.target as Map;
            RM_SandLeviathanExtension ext = Ext;
            if (map == null || ext == null || Kind == null || !RM_StillsandEventsSettings.EnabledFor(def))
            {
                return false;
            }
            if (!RM_SandLeviathanUtility.BiomeAllowed(map, ext))
            {
                return false;
            }
            RM_MapComponent_SandLeviathans comp = RM_MapComponent_SandLeviathans.For(map);
            if (comp == null || comp.HasVisitFrom(def))
            {
                return false;
            }
            return RM_SandLeviathanUtility.TryFindEntryCell(map, RM_SandLeviathanUtility.LoudestCell(map), out _);
        }

        protected override bool TryExecuteWorker(IncidentParms parms)
        {
            Map map = (Map)parms.target;
            RM_MapComponent_SandLeviathans comp = RM_MapComponent_SandLeviathans.For(map);
            IntVec3 draw = RM_SandLeviathanUtility.LoudestCell(map);
            // The biome gate again: a dev "execute incident" can reach TryExecute without
            // CanFireNowSub, and a leviathan must still refuse a biome it does not belong to.
            if (Ext == null || !RM_SandLeviathanUtility.BiomeAllowed(map, Ext))
            {
                return false;
            }
            if (comp == null || Kind == null || !RM_SandLeviathanUtility.TryFindEntryCell(map, draw, out IntVec3 entry))
            {
                return false;
            }
            comp.Enqueue(def, Kind, entry, Find.TickManager.TicksGame + Mathf.Max(0, Ext.warningTicks));
            SendStandardLetter(parms, new LookTargets(new TargetInfo(entry, map)));
            Find.TickManager.slower.SignalForceNormalSpeedShort();
            return true;
        }
    }

    public static class RM_SandLeviathanUtility
    {
        public static bool BiomeAllowed(Map map, RM_SandLeviathanExtension ext)
        {
            string biome = map?.Biome?.defName;
            return biome != null && ext?.biomes != null && ext.biomes.Contains(biome);
        }

        /// <summary>Vibration: deep drills that are powered and on.</summary>
        public static IEnumerable<Thing> PoweredDrills(Map map)
        {
            if (map == null)
            {
                yield break;
            }
            foreach (Building b in map.listerBuildings.allBuildingsColonist)
            {
                if (b.TryGetComp<CompDeepDrill>() == null)
                {
                    continue;
                }
                CompPowerTrader power = b.TryGetComp<CompPowerTrader>();
                if (power == null || power.PowerOn)
                {
                    yield return b;
                }
            }
        }

        public static Thing ChargedThumper(Map map)
        {
            foreach (Building b in map.listerBuildings.allBuildingsColonist)
            {
                RM_CompThumper c = b.TryGetComp<RM_CompThumper>();
                // A thumper switched off in Mod Settings does not beat, so it must not draw either.
                if (c != null && c.Charged && RM_SandSwimRemSettings.thumperEnabled)
                {
                    return b;
                }
            }
            return null;
        }

        /// <summary>The thing it swims toward: a working drill first, else a charged thumper, else a ship, else the colony.</summary>
        public static IntVec3 LoudestCell(Map map)
        {
            Thing drill = PoweredDrills(map).FirstOrDefault();
            if (drill != null)
            {
                return drill.Position;
            }
            Thing thumper = ChargedThumper(map);
            if (thumper != null)
            {
                return thumper.Position; // STILLSAND_EVENT_CREATURES_REMAINDER_1 §4: a charged thumper is a drum
            }
            Thing loud = RM_LoudDraws.First(map);
            if (loud != null)
            {
                return loud.Position; // a landing or landed ship
            }
            Pawn colonist = map.mapPawns.FreeColonistsSpawned.FirstOrDefault();
            if (colonist != null)
            {
                return colonist.Position;
            }
            return map.Center;
        }

        /// <summary>An edge cell near the draw, preferring swim ground. Sampled, nearest wins.</summary>
        public static bool TryFindEntryCell(Map map, IntVec3 draw, out IntVec3 entry)
        {
            entry = IntVec3.Invalid;
            float best = float.MaxValue;
            bool bestOnSand = false;
            if (RM_StillsandScope.FirmSandSafe && RM_StillsandScope.DeepSand != null)
            {
                // 0.2.0: firm sand is safe from below, so it cannot swim in from the edge. It rises in the deep sand
                // nearest the draw, a circle's width away where the pool is wide enough; with no deep sand it does not come.
                TerrainDef deep = RM_StillsandScope.DeepSand;
                float bestNear = float.MaxValue;
                IntVec3 near = IntVec3.Invalid;
                foreach (IntVec3 c in map.AllCells)
                {
                    if (map.terrainGrid.TerrainAt(c) != deep || !c.Standable(map) || c.Fogged(map)) continue;
                    float d = (c - draw).LengthHorizontalSquared;
                    if (d < bestNear) { bestNear = d; near = c; }
                    if (d >= 100f && d < best) { best = d; entry = c; }
                }
                // a far pool is no entry when a near one exists: it could not cross the firm sand between
                if (!entry.IsValid || best > bestNear + 30f * 30f) entry = near;
                return entry.IsValid;
            }
            for (int i = 0; i < 60; i++)
            {
                if (!CellFinder.TryFindRandomEdgeCellWith(c => c.Standable(map) && !c.Fogged(map), map, 0f, out IntVec3 c2))
                {
                    continue;
                }
                bool sand = IsSand(c2, map);
                float d = (c2 - draw).LengthHorizontalSquared;
                if (RM_LeviathanKernel.BetterEntry(sand, bestOnSand, d, best))
                {
                    entry = c2;
                    best = d;
                    bestOnSand = sand;
                }
            }
            return entry.IsValid;
        }

        public static bool IsSand(IntVec3 c, Map map)
        {
            if (RM_StillsandScope.FirmSandSafe && RM_StillsandScope.DeepSand != null)
            {
                return c.InBounds(map) && c.GetTerrain(map) == RM_StillsandScope.DeepSand;
            }
            return RM_SandSwimUtility.IsSwimTerrain(c, map, null);
        }

        public static bool IsSand(IntVec3 c, Map map, Pawn swimmer)
        {
            return RM_SandSwimUtility.IsSwimTerrain(c, map, swimmer?.def.GetModExtension<RM_SandSwimExtension>());
        }

        /// <summary>§4 of the turn-3 doc, the water appraisal: hydration × body size. Hydration
        /// is any need whose defName names thirst or hydration (Dubs Bad Hygiene and kin), by
        /// soft lookup; without one every body counts as fully watered.</summary>
        public static float WaterScore(Pawn p)
        {
            bool hasHydration = false;
            float hydrationPercent = 1f;
            List<Need> needs = p.needs?.AllNeeds;
            if (needs != null)
            {
                for (int i = 0; i < needs.Count; i++)
                {
                    string n = needs[i].def.defName;
                    if (n.IndexOf("Thirst", System.StringComparison.OrdinalIgnoreCase) >= 0
                        || n.IndexOf("Hydration", System.StringComparison.OrdinalIgnoreCase) >= 0)
                    {
                        hasHydration = true;
                        hydrationPercent = needs[i].CurLevelPercentage;
                        break;
                    }
                }
            }
            return RM_LeviathanKernel.WaterScore(p.BodySize, hasHydration, hydrationPercent);
        }

        /// <summary>The body it marks. 0.2.0, firm sand safe: a body that stands on its own sand comes before one that it
        /// cannot reach (it marked a colonist 93 cells off on firm sand while three stood in its pool, walk of 2026-12-24).
        /// Among equals it keeps the mark it has, else takes the nearest.</summary>
        public static Pawn WettestBody(Pawn hunter, Pawn current = null)
        {
            Map map = hunter.Map;
            Pawn best = null;
            float bestScore = 0f;
            bool bestPlayer = false;
            bool bestOnSand = false;
            float bestDist = 0f;
            IReadOnlyList<Pawn> pawns = map.mapPawns.AllPawnsSpawned;
            for (int i = 0; i < pawns.Count; i++)
            {
                Pawn p = pawns[i];
                if (p == hunter || p.Dead || !RM_SandSwimUtility.HasWaterInIt(p) || p.Position.Fogged(map)
                    || p.def == hunter.def)
                {
                    continue;
                }
                bool player = p.Faction == Faction.OfPlayer;
                float s = WaterScore(p);
                // on its sand AND in its own pool: a body in another pool of deep sand is as far out of reach as one on rock
                bool onSand = IsSand(p.Position, map, hunter) && RM_MapComponent_SwimGroundPaths.SamePool(hunter, hunter.Position, p.Position);
                float d = p == current ? -1f : (p.Position - hunter.Position).LengthHorizontalSquared;
                bool better;
                if (best == null || onSand == bestOnSand)
                {
                    better = RM_LeviathanKernel.BeatsBest(player, bestPlayer, s, bestScore)
                             || (best != null && player == bestPlayer && Mathf.Abs(s - bestScore) < 0.0001f && d < bestDist);
                }
                else
                {
                    better = onSand && s > 0f;
                }
                if (better)
                {
                    best = p;
                    bestScore = s;
                    bestPlayer = player;
                    bestOnSand = onSand;
                    bestDist = d;
                }
            }
            return best;
        }

        public static void ThrowBreachColumn(Pawn pawn, RM_SandLeviathanExtension ext)
        {
            Map map = pawn.Map;
            Vector3 loc = pawn.DrawPos;
            for (int i = 0; i < 6; i++)
            {
                FleckMaker.ThrowDustPuffThick(loc + new Vector3(Rand.Range(-0.8f, 0.8f), 0f, Rand.Range(-0.3f, 1.6f)),
                    map, 2f + 0.15f * pawn.BodySize, new Color(0.78f, 0.69f, 0.52f, 0.95f));
            }
            if (ext.breachRingRadius <= 0f || ext.breachStaggerTicks <= 0)
            {
                return;
            }
            foreach (Thing t in GenRadial.RadialDistinctThingsAround(pawn.Position, map, ext.breachRingRadius, true))
            {
                if (t is Pawn p && p != pawn && !p.Dead)
                {
                    p.stances?.stagger?.StaggerFor(ext.breachStaggerTicks);
                }
            }
        }
    }

    /// <summary>One leviathan's visit: pending (rumbling at the edge) or on the map.</summary>
    public class RM_LeviathanVisit : IExposable
    {
        public IncidentDef incident;
        public PawnKindDef kind;
        public IntVec3 entryCell = IntVec3.Invalid;
        public int arriveTick;
        public Pawn pawn;
        public int killsAtArrival;
        public int hardGroundTicks;
        public bool diving;
        public int diveStartTick = -1;
        public bool wasSubmerged;
        // Set once the pawn is spawned: an arrived visit whose pawn reference is lost on load is
        // over, never a second arrival.
        public bool arrived;
        public int lastBeamTick = -999999;
        public Pawn target;
        // 0.2.0: the one-arc hunter circles its mark before it commits. 0 = not begun.
        public int circleUntil;
        public bool committed;

        public RM_SandLeviathanExtension Ext => incident?.GetModExtension<RM_SandLeviathanExtension>();

        public void ExposeData()
        {
            Scribe_Defs.Look(ref incident, "incident");
            Scribe_Defs.Look(ref kind, "kind");
            Scribe_Values.Look(ref entryCell, "entryCell", IntVec3.Invalid);
            Scribe_Values.Look(ref arriveTick, "arriveTick");
            Scribe_References.Look(ref pawn, "pawn");
            Scribe_Values.Look(ref killsAtArrival, "killsAtArrival");
            Scribe_Values.Look(ref hardGroundTicks, "hardGroundTicks");
            Scribe_Values.Look(ref diving, "diving");
            Scribe_Values.Look(ref diveStartTick, "diveStartTick", -1);
            Scribe_Values.Look(ref wasSubmerged, "wasSubmerged");
            Scribe_Values.Look(ref arrived, "arrived");
            Scribe_Values.Look(ref lastBeamTick, "lastBeamTick", -999999);
            Scribe_References.Look(ref target, "target");
            Scribe_Values.Look(ref circleUntil, "circleUntil");
            Scribe_Values.Look(ref committed, "committed");
        }
    }

    public class RM_MapComponent_SandLeviathans : MapComponent
    {
        private const int Interval = RM_LeviathanKernel.Interval;

        private List<RM_LeviathanVisit> visits = new List<RM_LeviathanVisit>();

        public RM_MapComponent_SandLeviathans(Map map) : base(map)
        {
        }

        public static RM_MapComponent_SandLeviathans For(Map map) => map?.GetComponent<RM_MapComponent_SandLeviathans>();

        public IReadOnlyList<RM_LeviathanVisit> Visits => visits;

        public bool HasVisitFrom(IncidentDef incident) => visits.Any(v => v.incident == incident);

        public void Enqueue(IncidentDef incident, PawnKindDef kind, IntVec3 entry, int arriveTick)
        {
            visits.Add(new RM_LeviathanVisit { incident = incident, kind = kind, entryCell = entry, arriveTick = arriveTick });
        }

        public override void MapComponentTick()
        {
            int now = Find.TickManager.TicksGame;
            if (!RM_LeviathanKernel.ShouldProcess(visits.Count, now))
            {
                return;
            }
            for (int i = visits.Count - 1; i >= 0; i--)
            {
                RM_LeviathanVisit v = visits[i];
                RM_VisitClass what = RM_LeviathanKernel.Classify(v.Ext == null, v.kind == null, v.pawn != null || v.arrived,
                    v.pawn == null || (v.pawn.Destroyed || v.pawn.Dead || !v.pawn.Spawned || v.pawn.Map != map), now, v.arriveTick);
                if (what == RM_VisitClass.Drop)
                {
                    // No def left, or killed (its corpse stays: the skeleton landmark is §3's), or already gone.
                    visits.RemoveAt(i);
                    continue;
                }
                RM_SwitchedOff off = RM_LeviathanKernel.OnSwitch(RM_StillsandScope.Leviathans, what, v.diving);
                if (off == RM_SwitchedOff.TurnBack)
                {
                    TurnedBack(v);
                    visits.RemoveAt(i);
                    continue;
                }
                if (off == RM_SwitchedOff.GoDown)
                {
                    StartDive(v, now, "switched off");
                }
                if (what == RM_VisitClass.Rumble)
                {
                    Rumble(v, now);
                    continue;
                }
                if (what == RM_VisitClass.Arrive)
                {
                    if (!Arrive(v))
                    {
                        visits.RemoveAt(i);
                    }
                    continue;
                }
                if (Tick(v, now))
                {
                    visits.RemoveAt(i);
                }
            }
        }

        /// <summary>Beat 1: the rumble on the horizon, growing toward the arrival.</summary>
        private void Rumble(RM_LeviathanVisit v, int now)
        {
            float t = RM_LeviathanKernel.RumbleT(v.arriveTick, now, v.Ext.warningTicks);
            if (map == Find.CurrentMap)
            {
                Find.CameraDriver?.shaker?.DoShake(RM_LeviathanKernel.RumbleShake(t)); // CameraShaker clamps at 0.2 × prefs
            }
            if (v.entryCell.IsValid && Rand.Chance(RM_LeviathanKernel.RumbleDustChance(t)))
            {
                FleckMaker.ThrowDustPuffThick(v.entryCell.ToVector3Shifted(), map, RM_LeviathanKernel.RumbleDustSize(t),
                    new Color(0.78f, 0.69f, 0.52f, 0.8f));
            }
        }

        /// <summary>The letter promised a muurrok; never let it vanish without a sign (RM_LeviathanKernel.EndNeedsSign).</summary>
        private void TurnedBack(RM_LeviathanVisit v)
        {
            Messages.Message("The rumble under the sand dies away. Whatever was coming has turned back.",
                new LookTargets(new TargetInfo(v.entryCell.IsValid ? v.entryCell : map.Center, map)), MessageTypeDefOf.NeutralEvent);
        }

        /// <summary>Beat 2: it comes in under the sand at the entry cell.</summary>
        private bool Arrive(RM_LeviathanVisit v)
        {
            IntVec3 cell = v.entryCell;
            bool entryUsable = cell.IsValid && cell.Standable(map);
            if (!entryUsable)
            {
                bool found = RM_SandLeviathanUtility.TryFindEntryCell(map, RM_SandLeviathanUtility.LoudestCell(map), out cell);
                if (RM_LeviathanKernel.ResolveArrival(false, false, found) == RM_ArriveCell.Fail)
                {
                    TurnedBack(v);
                    return false;
                }
            }
            Pawn p = PawnGenerator.GeneratePawn(v.kind);
            GenSpawn.Spawn(p, cell, map);
            v.pawn = p;
            v.arrived = true;
            v.killsAtArrival = p.records?.GetAsInt(RecordDefOf.Kills) ?? 0;
            v.arriveTick = Find.TickManager.TicksGame;
            if (v.Ext.surfaceFighter)
            {
                p.mindState?.mentalStateHandler?.TryStartMentalState(MentalStateDefOf.ManhunterPermanent, forced: true);
            }
            return true;
        }

        /// <summary>Beats 3-5. Returns true when the visit is over.</summary>
        private bool Tick(RM_LeviathanVisit v, int now)
        {
            Pawn p = v.pawn;
            RM_SandLeviathanExtension ext = v.Ext;

            RM_CompSandSwim swim = p.GetComp<RM_CompSandSwim>();
            bool submerged = swim != null && swim.Submerged;
            if (RM_LeviathanKernel.IsBreach(v.wasSubmerged, submerged, p.Downed))
            {
                RM_SandLeviathanUtility.ThrowBreachColumn(p, ext); // beat 3
            }
            v.wasSubmerged = submerged;

            if (p.Downed)
            {
                return false; // there for the killing
            }
            if (swim != null && swim.ActRunning)
            {
                return false; // in its arc: it finishes it, then the visit decides
            }

            bool onSand = RM_SandLeviathanUtility.IsSand(p.Position, map, p);

            if (!v.diving)
            {
                int kills = p.records?.GetAsInt(RecordDefOf.Kills) ?? 0;
                int hardGround = v.hardGroundTicks;
                RM_DiveReason why = RM_LeviathanKernel.DecideDive(kills, v.killsAtArrival, p.IsBurning(), now, v.arriveTick,
                    ext.maxStayTicks, onSand, ext.hardGroundGiveUpTicks, ref hardGround);
                v.hardGroundTicks = hardGround;
                if (why == RM_DiveReason.Fed && !OneArc(swim))
                {
                    // The one-arc hunter lets the body fall: the swim rules drag it and leave it (canon: it takes
                    // one victim and goes back under). The older take, where the body goes down, is the krayt's.
                    TakeTheBody(v);
                }
                if (why != RM_DiveReason.None)
                {
                    StartDive(v, now, why.ToString());
                }
            }

            if (v.diving)
            {
                RM_DiveStep step = RM_LeviathanKernel.DiveStep(onSand, now, v.diveStartTick, p.CurJob != null && p.CurJob.def == JobDefOf.Goto);
                if (step == RM_DiveStep.Dive)
                {
                    Dive(v);
                    return true;
                }
                if (step == RM_DiveStep.SeekSand)
                {
                    if (CellFinder.TryFindRandomCellNear(p.Position, map, 25,
                            c => RM_SandLeviathanUtility.IsSand(c, map, p) && c.Standable(map)
                                 && p.CanReach(c, PathEndMode.OnCell, Danger.Deadly), out IntVec3 sand))
                    {
                        Job go = JobMaker.MakeJob(JobDefOf.Goto, sand);
                        go.locomotionUrgency = LocomotionUrgency.Sprint;
                        p.jobs.StartJob(go, JobCondition.InterruptForced);
                    }
                }
                return false;
            }

            if (ext.appraise)
            {
                Hunt(v, now);
            }
            else if (ext.surfaceFighter && !p.InMentalState)
            {
                p.mindState?.mentalStateHandler?.TryStartMentalState(MentalStateDefOf.ManhunterPermanent, forced: true);
            }
            return false;
        }

        /// <summary>The muurrok: the wettest body, the beam when it can, then the strike from under.</summary>
        private void Hunt(RM_LeviathanVisit v, int now)
        {
            Pawn p = v.pawn;
            if (RM_LeviathanKernel.ShouldRetarget(v.target == null || v.target.Dead || !v.target.Spawned || v.target.Map != map, now))
            {
                Pawn had = v.target != null && !v.target.Dead && v.target.Spawned && v.target.Map == map ? v.target : null;
                v.target = RM_SandLeviathanUtility.WettestBody(p, had);
            }
            if (v.target == null)
            {
                return;
            }
            RM_CompSandSwim swim = p.GetComp<RM_CompSandSwim>();
            bool oneArc = OneArc(swim) && v.Ext.circleRadius > 0f;
            if (oneArc)
            {
                if (v.circleUntil == 0)
                {
                    v.circleUntil = now + v.Ext.circleTicks;
                }
                // It circles before the first pass, and again while it lies deep after an arc that took nobody.
                // A mark that stands on firm ground is circled for as long as it stays there.
                bool reachable = RM_SandLeviathanUtility.IsSand(v.target.Position, map, p);
                if (now < v.circleUntil || swim.Resting || !reachable)
                {
                    v.committed = false;
                    Circle(v, now);
                    return;
                }
                v.committed = true;
            }
            RM_Verb_MirrorBeam beam = p.verbTracker?.AllVerbs?.OfType<RM_Verb_MirrorBeam>().FirstOrDefault();
            if (beam != null && (beam.CasterIsInCastJob || beam.state == VerbState.Bursting))
            {
                // MUURROK_BEAM_NO_DAMAGE_1: the beam is warming up or sweeping. Starting the
                // strike job now would end the cast job and cancel its warmup; let it finish.
                return;
            }
            if (RM_LeviathanKernel.BeamGate(RM_StillsandEventsSettings.mirrorBeamEnabled, now, v.lastBeamTick, v.Ext.beamCooldownTicks,
                    p.stances != null, p.stances != null && p.stances.FullBodyBusy))
            {
                if (beam != null && beam.state == VerbState.Idle && beam.Available()
                    && (v.target.Position - p.Position).LengthHorizontal >= beam.verbProps.minRange
                    && beam.CanHitTarget(v.target) && beam.TryStartCastOn(v.target))
                {
                    v.lastBeamTick = now;
                    return;
                }
            }
            Job cur = p.CurJob;
            if (RM_LeviathanKernel.NeedsStrikeJob(cur != null, cur != null && cur.def == JobDefOf.AttackMelee, cur != null && cur.targetA.Thing == v.target))
            {
                Job strike = JobMaker.MakeJob(JobDefOf.AttackMelee, v.target);
                strike.killIncappedTarget = true;
                strike.expiryInterval = 2000;
                if (oneArc)
                {
                    strike.locomotionUrgency = LocomotionUrgency.Sprint; // committed: straight in, faster
                }
                p.jobs.StartJob(strike, JobCondition.InterruptForced);
            }
        }

        private static bool OneArc(RM_CompSandSwim swim)
        {
            return swim?.Ext != null && swim.Ext.fightKind == RM_SwimFight.OneArc && RM_StillsandScope.Swimmers;
        }

        public static int circleLegs, circleNoCell;

        /// <summary>One leg of the circle: a walk to a point on the ring round the mark, a sixth of a turn on.
        /// The ring shrinks or the step grows where the ring leaves the sand, so it turns along a rock's edge.</summary>
        private void Circle(RM_LeviathanVisit v, int now)
        {
            Pawn p = v.pawn;
            Job cur = p.CurJob;
            if (cur != null && cur.def == JobDefOf.Goto && cur.targetA.Cell.IsValid
                && (cur.targetA.Cell - p.Position).LengthHorizontalSquared > 9 && p.pather != null && p.pather.Moving)
            {
                return; // on its leg
            }
            RM_SandLeviathanExtension ext = v.Ext;
            Vector3 c = v.target.Position.ToVector3Shifted();
            Vector3 d = p.Position.ToVector3Shifted() - c;
            float ang = d.sqrMagnitude < 0.01f ? 0f : Mathf.Atan2(d.z, d.x);
            float sign = (v.arriveTick & 1) == 0 ? 1f : -1f;
            for (int k = 0; k < 10; k++)
            {
                float a = ang + sign * (Mathf.PI / 3f) * (1f + 0.5f * (k / 2));
                float r = ext.circleRadius * ((k & 1) == 0 ? 1f : 0.72f);
                IntVec3 want = new IntVec3(Mathf.RoundToInt(c.x - 0.5f + Mathf.Cos(a) * r), 0, Mathf.RoundToInt(c.z - 0.5f + Mathf.Sin(a) * r));
                if (!want.InBounds(map))
                {
                    continue;
                }
                if (CellFinder.TryFindRandomCellNear(want, map, 3,
                        x => RM_SandLeviathanUtility.IsSand(x, map, p) && x.Standable(map)
                             && (x - v.target.Position).LengthHorizontalSquared > 36
                             && p.CanReach(x, PathEndMode.OnCell, Danger.Deadly), out IntVec3 leg))
                {
                    Job go = JobMaker.MakeJob(JobDefOf.Goto, leg);
                    go.locomotionUrgency = LocomotionUrgency.Jog;
                    go.expiryInterval = 1200;
                    p.jobs.StartJob(go, JobCondition.InterruptForced);
                    circleLegs++;
                    return;
                }
            }
            circleNoCell++;
        }

        /// <summary>Beat 5, the take: a drag line from the body to the leviathan, and the body
        /// goes down. Only on sand: a kill on hard ground is an ordinary kill and the body stays.
        /// The funnel and the letter naming the taken are the sand-swim kit's (RM_CompSandSwim.
        /// Notify_SwimmerKilled), laid at the moment of the kill.</summary>
        private void TakeTheBody(RM_LeviathanVisit v)
        {
            Pawn p = v.pawn;
            Corpse corpse = null;
            if (v.target != null && v.target.Dead)
            {
                corpse = v.target.Corpse;
            }
            if (corpse == null && p.mindState != null && p.mindState.lastAttackedTarget.Thing is Pawn last && last.Dead)
            {
                // Its own last victim, not just any fresh corpse nearby (that could be someone else's kill).
                corpse = last.Corpse;
            }
            if (corpse == null || !corpse.Spawned || !RM_SandLeviathanUtility.IsSand(corpse.Position, map, p))
            {
                return;
            }
            ThingDef drag = DefDatabase<ThingDef>.GetNamedSilentFail("RM_Filth_DragMark");
            if (drag != null)
            {
                foreach (IntVec3 c in GenSight.PointsOnLineOfSight(corpse.Position, p.Position))
                {
                    if (c.InBounds(map) && RM_SandLeviathanUtility.IsSand(c, map, p))
                    {
                        RM_SandMarks.Place(map, c, drag);
                    }
                }
            }
            ThingDef funnel = DefDatabase<ThingDef>.GetNamedSilentFail("RM_Filth_StillsandFunnel")
                              ?? DefDatabase<ThingDef>.GetNamedSilentFail("RM_Filth_DisturbedSand");
            if (funnel != null)
            {
                RM_SandMarks.Place(map, corpse.Position, funnel);
            }
            corpse.Destroy(DestroyMode.Vanish);
        }

        private void StartDive(RM_LeviathanVisit v, int now, string why)
        {
            v.diving = true;
            v.diveStartTick = now;
            Pawn p = v.pawn;
            p.mindState?.mentalStateHandler?.Reset();
            p.jobs?.StopAll();
        }

        /// <summary>It goes down where it stands: a funnel and a message, never a silent vanish.</summary>
        private void Dive(RM_LeviathanVisit v)
        {
            Pawn p = v.pawn;
            IntVec3 at = p.Position;
            // 0.2.0: this biome's own funnel mark, once (3.2 cells wide, sand-coloured). The shared one is drawn for orange
            // sand: nine of them lay as an orange block on the pale sand where the muurrok went under (film of 2026-12-24).
            ThingDef own = DefDatabase<ThingDef>.GetNamedSilentFail("RM_Filth_StillsandFunnel");
            ThingDef funnel = DefDatabase<ThingDef>.GetNamedSilentFail("RM_Filth_DisturbedSand")
                              ?? DefDatabase<ThingDef>.GetNamedSilentFail("Filth_Sand");
            if (own != null)
            {
                RM_SandMarks.Place(map, at, own);
            }
            else if (funnel != null)
            {
                foreach (IntVec3 c in GenRadial.RadialCellsAround(at, 1.5f, true))
                {
                    if (c.InBounds(map))
                    {
                        RM_SandMarks.Place(map, c, funnel);
                    }
                }
            }
            for (int i = 0; i < 4; i++)
            {
                FleckMaker.ThrowDustPuffThick(p.DrawPos, map, 2.5f, new Color(0.78f, 0.69f, 0.52f, 0.9f));
            }
            Messages.Message("The " + p.KindLabel + " has gone down into the sand. A collapsed funnel marks where it went.",
                new LookTargets(new TargetInfo(at, map)), MessageTypeDefOf.NeutralEvent);
            p.DeSpawn(DestroyMode.Vanish);
            if (!p.Destroyed && !Find.WorldPawns.Contains(p))
            {
                Find.WorldPawns.PassToWorld(p, PawnDiscardDecideMode.Decide);
            }
        }

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Collections.Look(ref visits, "rmSandLeviathanVisits", LookMode.Deep);
            if (Scribe.mode == LoadSaveMode.PostLoadInit)
            {
                visits = visits ?? new List<RM_LeviathanVisit>();
                visits.RemoveAll(v => v == null);
            }
        }
    }
}

namespace RimMandrake.Stillsand
{
    /// <summary>Bridge probe (test and walk staging): bring the muurrok, read its visit.</summary>
    public static class RM_LeviathanProbe
    {
        /// <summary>"x,z[,delayTicks]": a muurrok comes in at that cell after the delay (default 60), with no letter.</summary>
        public static string Come(string arg)
        {
            Verse.Map map = Verse.Find.CurrentMap;
            if (map == null) return "no map";
            if (!RM_StillsandScope.Leviathans) return "ERR the muurrok switch is off";
            string[] a = (arg ?? "").Split(',');
            if (a.Length < 2 || !int.TryParse(a[0], out int x) || !int.TryParse(a[1], out int z)) return "ERR want x,z[,delay]";
            int delay = a.Length > 2 && int.TryParse(a[2], out int d) ? d : 60;
            RimWorld.IncidentDef inc = Verse.DefDatabase<RimWorld.IncidentDef>.GetNamedSilentFail("RM_MuurrokEmergence");
            Verse.PawnKindDef kind = Verse.DefDatabase<Verse.PawnKindDef>.GetNamedSilentFail("RM_Muurrok");
            RM_MapComponent_SandLeviathans comp = RM_MapComponent_SandLeviathans.For(map);
            if (inc == null || kind == null || comp == null) return "ERR no incident, kind or component";
            Verse.IntVec3 c = new Verse.IntVec3(x, 0, z);
            if (!Verse.GenGrid.InBounds(c, map)) return "ERR out of bounds";
            comp.Enqueue(inc, kind, c, Verse.Find.TickManager.TicksGame + delay);
            return "coming at " + c + " in " + delay;
        }

        public static string State(string _)
        {
            Verse.Map map = Verse.Find.CurrentMap;
            RM_MapComponent_SandLeviathans comp = RM_MapComponent_SandLeviathans.For(map);
            if (comp == null) return "no map";
            System.Text.StringBuilder sb = new System.Text.StringBuilder();
            sb.Append("visits=").Append(comp.Visits.Count).Append(" legs=").Append(RM_MapComponent_SandLeviathans.circleLegs)
                .Append(" noCell=").Append(RM_MapComponent_SandLeviathans.circleNoCell).Append(" tick=").Append(Verse.Find.TickManager.TicksGame);
            foreach (RM_LeviathanVisit v in comp.Visits)
            {
                sb.Append("\n").Append(v.pawn == null ? "not arrived, due " + v.arriveTick : v.pawn.ThingID + " at " + v.pawn.Position
                    + " job=" + (v.pawn.CurJobDef?.defName ?? "none") + " target=" + (v.target?.LabelShort ?? "none")
                    + (v.target != null && v.target.Spawned ? " dist=" + (v.target.Position - v.pawn.Position).LengthHorizontal.ToString("0.0") : "")
                    + " circleUntil=" + v.circleUntil + " committed=" + v.committed + " diving=" + v.diving
                    + " lastBeam=" + v.lastBeamTick);
            }
            return sb.ToString();
        }
    }
}
